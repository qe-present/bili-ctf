import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .archive import ArchiveError
from .client import DEFAULT_PASSWORD, CrackmesClient, CrackmesError
from .models import Crackme


def _positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("必须是大于等于 1 的整数")
    return number


def _rating(value: str) -> int:
    number = int(value)
    if not 1 <= number <= 6:
        raise argparse.ArgumentTypeError("必须是 1 到 6 的整数")
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="crackmes", description="查询、下载并解压 crackmes.one 的题目"
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    search = subparsers.add_parser("search", help="搜索题目；不带条件时列出题目")
    search.add_argument("name", nargs="?", default="", help="题目名称关键词")
    search.add_argument("--author", default="", help="作者")
    search.add_argument("--difficulty", nargs=2, type=_rating, default=(1, 6), metavar=("MIN", "MAX"))
    search.add_argument("--quality", nargs=2, type=_rating, default=(1, 6), metavar=("MIN", "MAX"))
    search.add_argument("--language", action="append", default=[], help="语言，可重复")
    search.add_argument("--arch", action="append", default=[], help="架构，可重复")
    search.add_argument("--platform", action="append", default=[], help="平台，可重复")
    search.add_argument("--label", action="append", default=[], help="技术标签，可重复")
    search.add_argument("--sort", choices=("date", "difficulty", "quality", "size", "downloads", "solutions", "comments"), default="date")
    search.add_argument("--order", choices=("asc", "desc"), default="desc")
    search.add_argument("--page", type=_positive_int, default=1, help="结果页码")
    search.add_argument("--all", action="store_true", help="让网站一次返回全部结果")
    search.add_argument("--json", action="store_true", help="输出 JSON")

    info = subparsers.add_parser("info", help="查看题目详情")
    info.add_argument("reference", help="题目 ID、crackmes.one 链接或完整名称")
    info.add_argument("--json", action="store_true", help="输出 JSON")

    download = subparsers.add_parser("download", aliases=["dl"], help="下载并自动解压")
    download.add_argument("reference", help="题目 ID、crackmes.one 链接或完整名称")
    download.add_argument("-o", "--output", type=Path, default=Path("downloads"), help="保存根目录")
    download.add_argument("--category", default="reverse", help="分类目录，默认 reverse")
    download.add_argument("--password", default=DEFAULT_PASSWORD, help=argparse.SUPPRESS)
    download.add_argument("--no-extract", action="store_true", help="只下载 ZIP，不解压")
    download.add_argument("--force", action="store_true", help=argparse.SUPPRESS)
    return parser


def _print_table(items: list[Crackme]) -> None:
    headers = ("ID", "名称", "作者", "难度", "质量", "平台", "大小")
    rows = [
        (item.id, item.name, item.author, item.difficulty, item.quality, item.platform, item.size)
        for item in items
    ]
    widths = [len(header) for header in headers]
    for row in rows:
        for index, value in enumerate(row):
            widths[index] = max(widths[index], min(len(value), 42))
    print("  ".join(header.ljust(widths[index]) for index, header in enumerate(headers)))
    print("  ".join("-" * width for width in widths))
    for row in rows:
        values = [value if len(value) <= 42 else value[:39] + "..." for value in row]
        print("  ".join(value.ljust(widths[index]) for index, value in enumerate(values)))
    print(f"\n共 {len(items)} 个结果。使用 crackmes info <ID> 查看详情，crackmes download <ID> 下载。")


def _print_info(item: Crackme) -> None:
    print(f"{item.name}  [{item.id}]")
    print(f"链接：{item.url}")
    print(f"作者：{item.author or '-'}")
    print(f"语言：{item.language or '-'}    架构：{item.arch or '-'}    平台：{item.platform or '-'}")
    print(f"难度：{item.difficulty or '-'}    质量：{item.quality or '-'}    大小：{item.size or '-'}")
    print(f"上传：{item.date or '-'}    下载：{item.downloads if item.downloads is not None else '-'}")
    print(f"Writeups：{item.writeups if item.writeups is not None else '-'}    评论：{item.comments if item.comments is not None else '-'}")
    if item.labels:
        print("标签：" + "、".join(item.labels))
    if item.description:
        print("\n说明：\n" + item.description)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    client = CrackmesClient()
    try:
        if args.command == "search":
            items = client.search(
                name=args.name,
                author=args.author,
                difficulty=tuple(args.difficulty),
                quality=tuple(args.quality),
                languages=args.language,
                architectures=args.arch,
                platforms=args.platform,
                labels=args.label,
                sort=args.sort,
                order=args.order,
                page=args.page,
                show_all=args.all,
            )
            if args.json:
                print(json.dumps([asdict(item) for item in items], ensure_ascii=False, indent=2))
            elif items:
                _print_table(items)
            else:
                print("没有找到符合条件的题目。")
        elif args.command == "info":
            item = client.get(args.reference)
            if args.json:
                print(json.dumps(asdict(item), ensure_ascii=False, indent=2))
            else:
                _print_info(item)
        elif args.command in {"download", "dl"}:
            result = client.download(
                args.reference,
                output=args.output,
                password=args.password,
                extract=not args.no_extract,
                force=args.force,
                category=args.category,
            )
            print(f"题目：{result.crackme.name} [{result.crackme.id}]")
            print(f"ZIP：{result.archive.resolve()}")
            if result.readme is not None:
                print(f"说明文件：{result.readme.resolve()}")
            if result.extracted_to is not None:
                print(f"解压目录：{result.extracted_to.resolve()}")
                print(f"本次解压 {len(result.files)} 个文件，跳过 {len(result.skipped)} 个已存在文件。")
                for path in result.files:
                    print(f"  {path.relative_to(result.extracted_to)}")
            print("下载和解压完成。请勿直接运行来源不明的可执行文件。")
        return 0
    except (CrackmesError, ArchiveError, ValueError, OSError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\n已取消。", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
