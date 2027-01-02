import re
import zipfile
from pathlib import Path, PureWindowsPath
from typing import Any, Iterable
from urllib.parse import unquote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from .archive import extract_zip
from .models import Crackme, DownloadResult

BASE_URL = "https://crackmes.one"
DEFAULT_PASSWORD = "crackmes.one"
ID_RE = re.compile(r"^[0-9a-fA-F]{24}$")
README_NAME = "README.md"


class CrackmesError(Exception):
    pass


def _integer(text: str) -> int | None:
    match = re.search(r"\d+", text)
    return int(match.group()) if match else None


def _directory_tree(root: Path, prefix: str = "", skip: str | None = None) -> list[str]:
    """生成 root 的 tree 风格目录树（目录优先、不区分大小写排序）。"""
    try:
        entries = sorted(
            root.iterdir(),
            key=lambda item: (not item.is_dir(), item.name.casefold()),
        )
    except OSError:
        return []
    if prefix == "" and skip:
        entries = [item for item in entries if item.name != skip]
    lines: list[str] = []
    for index, entry in enumerate(entries):
        last = index == len(entries) - 1
        lines.append(
            f"{prefix}{'└── ' if last else '├── '}{entry.name}{'/' if entry.is_dir() else ''}"
        )
        if entry.is_dir():
            lines.extend(_directory_tree(entry, prefix + ("    " if last else "│   ")))
    return lines


def _readme_text(crackme: Crackme, tree: Iterable[str]) -> str:
    fields = [
        ("题目链接", crackme.url),
        ("题目 ID", crackme.id),
        ("作者", crackme.author or "-"),
        ("难度 / 质量", f"{crackme.difficulty or '-'} / {crackme.quality or '-'}"),
        ("平台", crackme.platform or "-"),
        ("上传日期", crackme.date or "-"),
    ]
    lines = [f"# {crackme.name}", ""]
    lines.extend(f"- {key}：{value}" for key, value in fields)
    tree_lines = list(tree)
    lines.extend(("", "## 解压后的目录结构", "", "```text"))
    lines.extend(tree_lines if tree_lines else ["（空目录）"])
    lines.extend(
        (
            "```",
            "",
            "外层 crackmes.one 压缩包的解压密码是 `crackmes.one`；内层 ZIP 会自动依次尝试无密码和外层密码解压。",
            "",
        )
    )
    return "\n".join(lines)


def _download_filename(header: str | None, crackme_id: str) -> str:
    """从 Content-Disposition 取服务器原始文件名，取不到时用 <ID>.zip。"""
    fallback = f"{crackme_id}.zip"
    if header:
        encoded = re.search(r"filename\*\s*=\s*UTF-8''([^;]+)", header, re.IGNORECASE)
        if encoded:
            candidate = unquote(encoded.group(1).strip())
        else:
            plain = re.search(r'filename\s*=\s*"?([^";]+)"?', header, re.IGNORECASE)
            candidate = plain.group(1).strip() if plain else ""
        name = PureWindowsPath(candidate).name
        if name and name not in {".", ".."} and "/" not in name and "\\" not in name:
            return name
    return fallback


class CrackmesClient:
    def __init__(
        self,
        session: requests.Session | None = None,
        base_url: str = BASE_URL,
        timeout: float = 30,
    ) -> None:
        self.base_url = base_url.rstrip("/") + "/"
        self.timeout = timeout
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": "crackmes-cli/0.1.0"})

    def _get(self, path: str, **kwargs: Any) -> requests.Response:
        try:
            response = self.session.get(
                urljoin(self.base_url, path), timeout=self.timeout, **kwargs
            )
            response.raise_for_status()
            return response
        except requests.RequestException as exc:
            raise CrackmesError(f"请求 crackmes.one 失败：{exc}") from exc

    def search(
        self,
        name: str = "",
        author: str = "",
        difficulty: tuple[int, int] = (1, 6),
        quality: tuple[int, int] = (1, 6),
        languages: Iterable[str] = (),
        architectures: Iterable[str] = (),
        platforms: Iterable[str] = (),
        labels: Iterable[str] = (),
        sort: str = "date",
        order: str = "desc",
        page: int = 1,
        show_all: bool = False,
    ) -> list[Crackme]:
        params: list[tuple[str, str | int]] = [
            ("name", name),
            ("author", author),
            ("difficulty-min", difficulty[0]),
            ("difficulty-max", difficulty[1]),
            ("quality-min", quality[0]),
            ("quality-max", quality[1]),
            ("sort_by", sort),
            ("sort_order", order),
        ]
        params.extend(("lang", value) for value in languages)
        params.extend(("arch", value) for value in architectures)
        params.extend(("platform", value) for value in platforms)
        params.extend(("labels", value) for value in labels)
        if show_all:
            params.append(("show_all", 1))
        else:
            params.append(("page", page))
        response = self._get("search", params=params)
        return self._parse_search(response.text)

    def _parse_search(self, html: str) -> list[Crackme]:
        soup = BeautifulSoup(html, "html.parser")
        table = soup.select_one("#search-results")
        if table is None:
            raise CrackmesError("网站页面结构已变化，找不到搜索结果。")
        results = []
        for row in table.find_all("tr", recursive=False):
            cells = row.find_all("td", recursive=False)
            if len(cells) != 12:
                continue
            link = cells[0].find("a", href=True)
            if link is None:
                continue
            match = re.search(r"/crackme/([0-9a-fA-F]{24})", link["href"])
            if match is None:
                continue
            crackme_id = match.group(1)
            results.append(
                Crackme(
                    id=crackme_id,
                    name=cells[0].get_text(" ", strip=True),
                    author=cells[1].get_text(" ", strip=True),
                    language=cells[2].get_text(" ", strip=True),
                    arch=cells[3].get_text(" ", strip=True),
                    difficulty=cells[4].get_text(" ", strip=True),
                    quality=cells[5].get_text(" ", strip=True),
                    platform=cells[6].get_text(" ", strip=True),
                    size=cells[7].get_text(" ", strip=True),
                    date=cells[8].get_text(" ", strip=True),
                    downloads=_integer(cells[9].get_text(" ", strip=True)),
                    writeups=_integer(cells[10].get_text(" ", strip=True)),
                    comments=_integer(cells[11].get_text(" ", strip=True)),
                    url=urljoin(self.base_url, f"crackme/{crackme_id}"),
                )
            )
        return results

    def get(self, reference: str) -> Crackme:
        crackme_id = self._extract_id(reference)
        if crackme_id is None:
            matches = self.search(name=reference, show_all=True)
            exact = [item for item in matches if item.name.casefold() == reference.casefold()]
            if not exact:
                raise CrackmesError("没有找到名称完全匹配的题目，请先用 search 查询并使用题目 ID。")
            if len(exact) > 1:
                ids = "、".join(item.id for item in exact)
                raise CrackmesError(f"有多个同名题目，请使用 ID 下载：{ids}")
            crackme_id = exact[0].id
        response = self._get(f"crackme/{crackme_id}")
        return self._parse_detail(response.text, crackme_id)

    def _extract_id(self, reference: str) -> str | None:
        value = reference.strip()
        if ID_RE.fullmatch(value):
            return value.lower()
        parsed = urlparse(value)
        if parsed.scheme in {"http", "https"}:
            if parsed.hostname not in {"crackmes.one", "www.crackmes.one"}:
                raise CrackmesError("只支持 crackmes.one 的题目或下载链接。")
            match = re.fullmatch(
                r"/(?:download/)?crackme/([0-9a-fA-F]{24})/?", parsed.path
            )
            if match:
                return match.group(1).lower()
            raise CrackmesError("链接中找不到有效的 24 位题目 ID。")
        return None

    def _parse_detail(self, html: str, crackme_id: str) -> Crackme:
        soup = BeautifulSoup(html, "html.parser")
        heading = soup.find("h3")
        download = soup.find("a", href=re.compile(r"/download/crackme/"))
        if heading is None or download is None:
            raise CrackmesError("题目不存在，或网站详情页结构已变化。")
        author_link = heading.find("a")
        author = author_link.get_text(" ", strip=True) if author_link else ""
        name = heading.get_text("", strip=True)
        prefix = f"{author}'s "
        if name.startswith(prefix):
            name = name[len(prefix) :]
        fields: dict[str, str] = {}
        description = ""
        for paragraph in soup.select(".panel-background p"):
            text = paragraph.get_text(" ", strip=True)
            if ":" in text:
                key, value = text.split(":", 1)
                fields[key.strip()] = value.strip()
            bold = paragraph.find("b")
            if bold and bold.get_text(strip=True) == "Description":
                content = paragraph.find_next_sibling("p")
                if content is not None:
                    description = content.get_text("\n", strip=True)
        labels = [
            item.get_text(" ", strip=True)
            for item in soup.select("a.label-chip")
            if item.get_text(strip=True)
        ]
        return Crackme(
            id=crackme_id,
            name=name,
            author=author or fields.get("Author", ""),
            language=fields.get("Language", ""),
            arch=fields.get("Arch", ""),
            difficulty=fields.get("Difficulty", ""),
            quality=fields.get("Quality", ""),
            platform=fields.get("Platform", ""),
            size=fields.get("Size", ""),
            date=fields.get("Upload", ""),
            downloads=_integer(fields.get("Downloads", "")),
            writeups=_integer(fields.get("Writeups", "")),
            comments=_integer(fields.get("Comments", "")),
            description=description,
            labels=labels,
            url=urljoin(self.base_url, f"crackme/{crackme_id}"),
        )

    def download(
        self,
        reference: str,
        output: str | Path = "downloads",
        password: str = DEFAULT_PASSWORD,
        extract: bool = True,
        force: bool = False,
        category: str = "reverse",
    ) -> DownloadResult:
        from datetime import datetime

        if not re.fullmatch(r"[\w.-]+", category) or category in {".", ".."}:
            raise ValueError("分类目录只能包含字母、数字、中文、下划线、点和连字符。")
        crackme = self.get(reference)
        now = datetime.now().astimezone()
        parent = Path(output).expanduser() / category / now.strftime("%Y") / now.strftime("%m")
        parent.mkdir(parents=True, exist_ok=True)
        suffix = 0
        while True:
            day = now.strftime("%d") + (f"-{suffix}" if suffix else "")
            directory = parent / day
            try:
                directory.mkdir()
                break
            except FileExistsError:
                suffix += 1
        partial = directory / f"{crackme.id}.zip.part"
        try:
            with self._get(f"download/crackme/{crackme.id}", stream=True) as response:
                filename = _download_filename(
                    response.headers.get("Content-Disposition"), crackme.id
                )
                archive = directory / filename
                partial = archive.with_name(archive.name + ".part")
                with partial.open("wb") as target:
                    for chunk in response.iter_content(chunk_size=1024 * 256):
                        if chunk:
                            target.write(chunk)
            if not zipfile.is_zipfile(partial):
                raise CrackmesError("下载内容不是有效的 ZIP 文件，请稍后重试。")
            partial.replace(archive)
        finally:
            partial.unlink(missing_ok=True)
        extracted_to = directory if extract else None
        files: list[Path] = []
        skipped: list[Path] = []
        if extracted_to is not None:
            files, skipped = extract_zip(
                archive, extracted_to, password=password, overwrite=force
            )
        tree = _directory_tree(directory, skip=README_NAME)
        readme = directory / README_NAME
        readme.write_text(_readme_text(crackme, tree), encoding="utf-8")
        return DownloadResult(crackme, archive, extracted_to, files, skipped, readme)
