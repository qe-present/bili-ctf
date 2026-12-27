import stat
import zipfile
from pathlib import Path, PurePosixPath, PureWindowsPath

import pyzipper


class ArchiveError(Exception):
    pass


class UnsafeArchiveError(ArchiveError):
    pass


# 内层 ZIP 的最大递归解压深度，避免压缩包炸弹
MAX_NESTED_DEPTH = 5


def _safe_parts(name: str) -> tuple[str, ...]:
    normalized = name.replace("\\", "/")
    path = PurePosixPath(normalized)
    windows = PureWindowsPath(normalized)
    if (
        not normalized
        or "\x00" in normalized
        or path.is_absolute()
        or windows.drive
        or ".." in path.parts
    ):
        raise UnsafeArchiveError(f"压缩包包含不安全路径：{name!r}")
    return tuple(part for part in path.parts if part not in {"", "."})


def _extract_one(
    archive: Path,
    destination: Path,
    password: str,
    overwrite: bool,
    extracted: list[Path],
    skipped: list[Path],
) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    try:
        with pyzipper.AESZipFile(archive) as source:
            source.setpassword(password.encode("utf-8"))
            for info in source.infolist():
                parts = _safe_parts(info.filename)
                if not parts:
                    continue
                target = destination.joinpath(*parts)
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                if stat.S_ISLNK(info.external_attr >> 16):
                    raise UnsafeArchiveError(f"压缩包包含不支持的符号链接：{info.filename!r}")
                if target.exists() and not overwrite:
                    skipped.append(target)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                partial = target.with_name(target.name + ".part")
                try:
                    with source.open(info) as src, partial.open("wb") as dst:
                        while chunk := src.read(1024 * 256):
                            dst.write(chunk)
                    partial.replace(target)
                finally:
                    partial.unlink(missing_ok=True)
                extracted.append(target)
    except UnsafeArchiveError:
        raise
    except (
        RuntimeError,
        NotImplementedError,
        EOFError,
        zipfile.BadZipFile,
        pyzipper.zipfile.BadZipFile,
    ) as exc:
        raise ArchiveError(f"解压失败，可能是密码错误、ZIP 损坏或格式不受支持：{exc}") from exc


def _extract_nested(
    extracted: list[Path], skipped: list[Path], overwrite: bool, depth: int = 0
) -> None:
    """递归解压本次解出的、无密码的内层 ZIP。

    加密、损坏或包含不安全路径的内层 ZIP 保留原样，不中断整体解压。
    """
    if depth >= MAX_NESTED_DEPTH:
        return
    for nested in list(extracted):
        if not (nested.is_file() and nested.suffix.casefold() == ".zip"):
            continue
        target = nested.with_name(nested.stem or f"{nested.name}-extracted")
        if target.exists() and (not overwrite or not target.is_dir()):
            continue
        nested_files: list[Path] = []
        nested_skipped: list[Path] = []
        try:
            # 内层 ZIP 按约定不带密码，空密码即可；如需密码会在读取时报错并被跳过
            _extract_one(nested, target, "", overwrite, nested_files, nested_skipped)
        except ArchiveError:
            # 解压失败（需要密码、损坏、不安全路径）时清掉刚建的空目录，保留原 ZIP
            try:
                target.rmdir()
            except OSError:
                pass
            continue
        extracted.extend(nested_files)
        skipped.extend(nested_skipped)
        _extract_nested(nested_files, skipped, overwrite, depth + 1)


def extract_zip(
    archive: Path, destination: Path, password: str, overwrite: bool = False
) -> tuple[list[Path], list[Path]]:
    """解压 ZIP 到 destination，并自动递归解压其中无密码的内层 ZIP。

    返回 (解出的全部文件, 因已存在而跳过的文件)。
    """
    extracted: list[Path] = []
    skipped: list[Path] = []
    _extract_one(archive, destination, password, overwrite, extracted, skipped)
    _extract_nested(extracted, skipped, overwrite)
    return extracted, skipped
