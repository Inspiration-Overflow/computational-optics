"""Build and validate the complete bilingual GitHub Pages artifact."""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
BOOKS = (ROOT / "books" / "en", ROOT / "books" / "zh")
REQUIRED_MDBOOK_VERSION = "0.4.52"
REQUIRED_KATEX_VERSION = "0.9.4"


class _ReferenceParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.references: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        names = {"href"} if tag == "a" else {"src"} if tag in {"img", "script"} else set()
        self.references.extend(value for name, value in attrs if name in names and value)


def _tool_version(executable: str) -> str:
    completed = subprocess.run(
        [executable, "--version"], check=True, capture_output=True, text=True
    )
    match = re.search(r"\d+\.\d+\.\d+", completed.stdout)
    if match is None:
        raise RuntimeError(f"Could not parse {executable} version: {completed.stdout!r}")
    return match.group(0)


def _prepare_site() -> None:
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir(parents=True)
    shutil.copy2(ROOT / "site-src" / "index.html", SITE / "index.html")
    shutil.copytree(ROOT / "figures", SITE / "figures")
    shutil.copytree(ROOT / "books" / "theme", SITE / "theme")
    (SITE / ".nojekyll").touch()


def _build_books() -> None:
    for book in BOOKS:
        subprocess.run(["mdbook", "build", str(book)], cwd=ROOT, check=True)


def _local_target(page: Path, reference: str) -> Path | None:
    parsed = urlsplit(reference)
    if parsed.scheme or parsed.netloc or reference.startswith(("#", "mailto:", "javascript:")):
        return None
    relative = unquote(parsed.path)
    if not relative:
        return None
    target = SITE / relative.lstrip("/") if relative.startswith("/") else page.parent / relative
    if relative.endswith("/"):
        target /= "index.html"
    return target.resolve()


def _validate_site() -> None:
    required = [
        SITE / "index.html",
        SITE / "en" / "index.html",
        SITE / "zh" / "index.html",
        SITE / "en" / "chapter-18.html",
        SITE / "zh" / "chapter-18.html",
        SITE / "figures" / "chapter_16" / "cooke_chain_opd_psf_mtf.png",
        SITE / "theme" / "katex.min.css",
        SITE / "theme" / "fonts" / "KaTeX_Main-Regular.woff2",
    ]
    missing = [path.relative_to(ROOT).as_posix() for path in required if not path.is_file()]

    broken: list[str] = []
    for page in SITE.rglob("*.html"):
        parser = _ReferenceParser()
        parser.feed(page.read_text(encoding="utf-8"))
        for reference in parser.references:
            target = _local_target(page, reference)
            if target is not None and not target.exists():
                broken.append(f"{page.relative_to(SITE).as_posix()}: {reference}")

    formula_failures: list[str] = []
    for language in ("en", "zh"):
        formula_page = SITE / language / "chapter-11.html"
        content = formula_page.read_text(encoding="utf-8")
        if 'class="katex' not in content:
            formula_failures.append(f"{language}/chapter-11.html has no static KaTeX output")
        if "MathJax" in content or "$$" in content:
            formula_failures.append(f"{language}/chapter-11.html contains client-side or raw math")

    if missing or broken or formula_failures:
        details = []
        if missing:
            details.append(f"missing outputs: {', '.join(missing)}")
        if broken:
            details.append(f"broken local references: {', '.join(broken[:20])}")
        if formula_failures:
            details.append(f"formula rendering failures: {', '.join(formula_failures)}")
        raise RuntimeError("; ".join(details))

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--allow-version-mismatch",
        action="store_true",
        help="build with an mdBook version other than the publication version",
    )
    args = parser.parse_args()

    versions = {
        "mdbook": (REQUIRED_MDBOOK_VERSION, _tool_version("mdbook")),
        "mdbook-katex": (REQUIRED_KATEX_VERSION, _tool_version("mdbook-katex")),
    }
    mismatches = [
        f"{tool} {required} is required; found {actual}"
        for tool, (required, actual) in versions.items()
        if required != actual
    ]
    if mismatches and not args.allow_version_mismatch:
        raise RuntimeError(
            "; ".join(mismatches)
            + ". Pass --allow-version-mismatch only for local compatibility checks."
        )

    _prepare_site()
    _build_books()
    _validate_site()
    print(f"Built bilingual site at {SITE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())