import json
import os
import re
from dataclasses import asdict
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from crackmes.archive import ArchiveError
from crackmes.client import DEFAULT_PASSWORD, ID_RE, CrackmesClient, CrackmesError

PROJECT_DIR = Path(__file__).resolve().parents[2]
SETTINGS_FILE = PROJECT_DIR / "settings.json"
CATEGORY_RE = re.compile(r"[\w.-]+")


def _load_settings() -> dict:
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_settings(path: Path, download_dir: str, category: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")
    partial.write_text(
        json.dumps(
            {"download_dir": download_dir, "category": category},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    partial.replace(path)


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, static_folder="static", static_url_path="/static")
    default_dir = os.environ.get(
        "CRACKMES_DOWNLOAD_DIR", str(PROJECT_DIR / "downloads" / "web")
    )
    default_category = os.environ.get("CRACKMES_CATEGORY", "reverse")
    app.config.from_mapping(
        DOWNLOAD_DIR=default_dir,
        DOWNLOAD_CATEGORY=default_category,
        DEFAULT_DOWNLOAD_DIR=default_dir,
        DEFAULT_CATEGORY=default_category,
        SETTINGS_FILE=str(SETTINGS_FILE),
        REQUEST_TIMEOUT=30,
    )
    if test_config:
        app.config.update(test_config)
    else:
        # UI 里保存过的设置优先于环境变量默认值
        saved = _load_settings()
        app.config["DOWNLOAD_DIR"] = str(saved.get("download_dir") or default_dir)
        app.config["DOWNLOAD_CATEGORY"] = str(saved.get("category") or default_category)

    def client() -> CrackmesClient:
        return CrackmesClient(timeout=app.config["REQUEST_TIMEOUT"])

    def normalized_output(raw: object, default: str) -> str:
        if raw is None or raw == "":
            return str(Path(default).expanduser())
        if not isinstance(raw, str):
            raise ValueError("解压根目录必须是字符串")
        output = Path(raw).expanduser()
        if not output.is_absolute():
            raise ValueError("解压根目录必须是绝对路径，例如 D:\\CTF")
        return str(output)

    def normalized_category(raw: object, default: str) -> str:
        if raw is None or raw == "":
            return default
        if not isinstance(raw, str):
            raise ValueError("分类目录必须是字符串")
        if not CATEGORY_RE.fullmatch(raw) or raw in {".", ".."}:
            raise ValueError("分类目录只能包含字母、数字、中文、下划线、点和连字符。")
        return raw

    def config_values() -> dict:
        return {
            "download_dir": str(Path(app.config["DOWNLOAD_DIR"]).expanduser().resolve()),
            "category": app.config["DOWNLOAD_CATEGORY"],
        }

    def persist_settings(output: str, category: str) -> None:
        app.config["DOWNLOAD_DIR"] = output
        app.config["DOWNLOAD_CATEGORY"] = category
        try:
            _write_settings(Path(app.config["SETTINGS_FILE"]), output, category)
        except OSError:
            pass  # 设置文件写不进去时只影响记忆，不影响本次下载

    def integer_arg(name: str, default: int, minimum: int, maximum: int | None = None) -> int:
        raw = request.args.get(name)
        if raw is None or raw == "":
            return default
        try:
            value = int(raw)
        except ValueError as exc:
            raise ValueError(f"参数 {name} 必须是整数") from exc
        if value < minimum or (maximum is not None and value > maximum):
            limit = f"{minimum} 到 {maximum}" if maximum is not None else f"大于等于 {minimum}"
            raise ValueError(f"参数 {name} 必须是{limit}的整数")
        return value

    @app.get("/")
    def index() -> str:
        return render_template("index.html")

    @app.get("/api/health")
    def health() -> dict:
        return {"ok": True}

    @app.get("/api/config")
    def config() -> dict:
        return config_values()

    @app.post("/api/settings")
    def save_settings() -> dict:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            raise ValueError("请求体必须是 JSON 对象")
        output = normalized_output(payload.get("output"), app.config["DEFAULT_DOWNLOAD_DIR"])
        category = normalized_category(payload.get("category"), app.config["DEFAULT_CATEGORY"])
        _write_settings(Path(app.config["SETTINGS_FILE"]), output, category)
        app.config["DOWNLOAD_DIR"] = output
        app.config["DOWNLOAD_CATEGORY"] = category
        return config_values()

    @app.post("/api/select-directory")
    def select_directory():
        if request.remote_addr not in {"127.0.0.1", "::1"}:
            return jsonify({"error": "只能在运行 Flask 的本机打开文件夹选择框"}), 403
        try:
            import tkinter as tk
            from tkinter import filedialog
        except ImportError:
            return jsonify({"error": "当前 Python 不支持系统文件夹选择框，请手动输入绝对路径"}), 501
        initial = Path(app.config["DOWNLOAD_DIR"]).expanduser()
        if not initial.is_dir():
            initial = Path.home()
        try:
            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            try:
                selected = filedialog.askdirectory(
                    title="选择解压根目录", initialdir=str(initial)
                )
            finally:
                root.destroy()
        except tk.TclError:
            return jsonify({"error": "无法打开系统文件夹选择框，请手动输入绝对路径"}), 500
        return {"path": selected or None, "cancelled": not bool(selected)}

    @app.get("/api/search")
    def search() -> dict:
        difficulty = (
            integer_arg("difficulty-min", 1, 1, 6),
            integer_arg("difficulty-max", 6, 1, 6),
        )
        quality = (
            integer_arg("quality-min", 1, 1, 6),
            integer_arg("quality-max", 6, 1, 6),
        )
        if difficulty[0] > difficulty[1] or quality[0] > quality[1]:
            raise ValueError("难度或质量的最小值不能大于最大值")
        sort = request.args.get("sort_by", "date")
        order = request.args.get("sort_order", "desc")
        allowed_sorts = {"date", "difficulty", "quality", "size", "downloads", "solutions", "comments"}
        if sort not in allowed_sorts or order not in {"asc", "desc"}:
            raise ValueError("排序参数无效")
        items = client().search(
            name=request.args.get("name", ""),
            author=request.args.get("author", ""),
            difficulty=difficulty,
            quality=quality,
            languages=request.args.getlist("lang"),
            architectures=request.args.getlist("arch"),
            platforms=request.args.getlist("platform"),
            labels=request.args.getlist("labels"),
            sort=sort,
            order=order,
            page=integer_arg("page", 1, 1),
        )
        return {"items": [asdict(item) for item in items], "count": len(items)}

    @app.get("/api/crackmes/<crackme_id>")
    def detail(crackme_id: str) -> dict:
        if not ID_RE.fullmatch(crackme_id):
            raise ValueError("题目 ID 无效")
        return asdict(client().get(crackme_id))

    @app.post("/api/download")
    def download() -> dict:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            raise ValueError("请求体必须是 JSON 对象")
        crackme_id = payload.get("id", "")
        if not isinstance(crackme_id, str) or not ID_RE.fullmatch(crackme_id):
            raise ValueError("题目 ID 无效")
        force = payload.get("force", False)
        if not isinstance(force, bool):
            raise ValueError("force 必须是布尔值")
        category = normalized_category(payload.get("category"), app.config["DOWNLOAD_CATEGORY"])
        raw_output = payload.get("output")
        output = Path(normalized_output(raw_output, app.config["DOWNLOAD_DIR"]))
        result = client().download(
            crackme_id,
            output=output,
            password=DEFAULT_PASSWORD,
            force=force,
            category=category,
        )
        persist_settings(str(output), category)
        files = [str(path.relative_to(result.extracted_to)) for path in result.files]
        skipped = [str(path.relative_to(result.extracted_to)) for path in result.skipped]
        return {
            "crackme": asdict(result.crackme),
            "archive": str(result.archive),
            "directory": str(result.extracted_to),
            "readme": str(result.readme) if result.readme is not None else None,
            "files": files,
            "skipped": skipped,
        }

    @app.errorhandler(ValueError)
    def bad_request(error: ValueError):
        return jsonify({"error": str(error)}), 400

    @app.errorhandler(CrackmesError)
    def upstream_error(error: CrackmesError):
        return jsonify({"error": str(error)}), 502

    @app.errorhandler(ArchiveError)
    def archive_error(error: ArchiveError):
        return jsonify({"error": str(error)}), 422

    return app


def main() -> None:
    app = create_app()
    app.run(
        host=os.environ.get("CRACKMES_HOST", "127.0.0.1"),
        port=int(os.environ.get("CRACKMES_PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG") == "1",
    )


if __name__ == "__main__":
    main()
