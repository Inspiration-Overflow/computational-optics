"""Extract fenced code blocks from the manuscript."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re


FENCE_RE = re.compile(r"```([^\n`]*)\n(.*?)\n```", re.DOTALL)


@dataclass(frozen=True)
class CodeBlock:
    chapter: Path
    index: int
    language: str
    start_line: int
    code: str

    @property
    def chapter_name(self) -> str:
        return self.chapter.name


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def iter_code_blocks(chapters_dir: Path | None = None) -> list[CodeBlock]:
    root = chapters_dir or project_root() / "books" / "en" / "src"
    blocks: list[CodeBlock] = []
    for chapter in sorted(root.glob("*.md")):
        text = chapter.read_text(encoding="utf-8")
        for index, match in enumerate(FENCE_RE.finditer(text), start=1):
            info = match.group(1).strip()
            language = info.split()[0] if info else ""
            start_line = text.count("\n", 0, match.start()) + 1
            blocks.append(
                CodeBlock(
                    chapter=chapter,
                    index=index,
                    language=language,
                    start_line=start_line,
                    code=match.group(2),
                )
            )
    return blocks


def iter_python_blocks(chapters_dir: Path | None = None) -> list[CodeBlock]:
    return [
        block
        for block in iter_code_blocks(chapters_dir)
        if block.language in {"python", "py"}
    ]


def optiland_python_blocks(chapters_dir: Path | None = None) -> list[CodeBlock]:
    markers = (
        "optiland",
        "CookeTriplet",
        "SpotDiagram",
        "RayFan",
        "Wavefront",
        "FFTPSF",
        "FFTMTF",
    )
    return [
        block
        for block in iter_python_blocks(chapters_dir)
        if any(marker in block.code for marker in markers)
    ]
