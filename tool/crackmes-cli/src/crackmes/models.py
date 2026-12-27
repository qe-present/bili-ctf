from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True)
class Crackme:
    id: str
    name: str
    url: str
    author: str = ""
    language: str = ""
    arch: str = ""
    difficulty: str = ""
    quality: str = ""
    platform: str = ""
    size: str = ""
    date: str = ""
    downloads: int | None = None
    writeups: int | None = None
    comments: int | None = None
    description: str = ""
    labels: list[str] = field(default_factory=list)


@dataclass(slots=True)
class DownloadResult:
    crackme: Crackme
    archive: Path
    extracted_to: Path | None
    files: list[Path] = field(default_factory=list)
    skipped: list[Path] = field(default_factory=list)
    readme: Path | None = None
