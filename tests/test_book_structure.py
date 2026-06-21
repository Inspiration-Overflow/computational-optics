from __future__ import annotations

import re
from pathlib import Path

from optics_examples.markdown_code import project_root


IMAGE_RE = re.compile(r"!\[[^]]*\]\(([^)]+)\)")
SUMMARY_LINK_RE = re.compile(r"\[[^]]+\]\(([^)]+\.md)\)")


def _chapters(language: str) -> list[Path]:
    return sorted((project_root() / "books" / language / "src").glob("chapter-*.md"))


def test_both_editions_contain_the_complete_book():
    english = _chapters("en")
    chinese = _chapters("zh")
    expected = [f"chapter-{number:02d}.md" for number in range(1, 19)]

    assert [chapter.name for chapter in english] == expected
    assert [chapter.name for chapter in chinese] == expected
    assert all(chapter.read_text(encoding="utf-8").startswith("# Chapter") for chapter in english)
    assert all(chapter.read_text(encoding="utf-8").startswith("# 第") for chapter in chinese)


def test_summaries_only_reference_existing_markdown():
    root = project_root()
    for language in ("en", "zh"):
        source = root / "books" / language / "src"
        summary = (source / "SUMMARY.md").read_text(encoding="utf-8")
        targets = SUMMARY_LINK_RE.findall(summary)
        assert len(targets) == 21
        assert all((source / target).is_file() for target in targets)


def test_all_manuscript_images_use_shared_existing_assets():
    root = project_root()
    for language in ("en", "zh"):
        for chapter in _chapters(language):
            for target in IMAGE_RE.findall(chapter.read_text(encoding="utf-8")):
                assert target.startswith("../figures/")
                asset = root / target.removeprefix("../")
                assert asset.is_file(), f"{chapter.name}: missing {target}"
                assert asset.stat().st_size > 1000


def test_publication_configuration_is_present():
    root = project_root()
    for language in ("en", "zh"):
        config = (root / "books" / language / "book.toml").read_text(encoding="utf-8")
        assert "mathjax-support = false" in config
        assert "[preprocessor.katex]" in config
        assert "no-css = true" in config
        assert "../theme/katex.min.css" in config
        assert "additional-css" in config
        assert "additional-js" in config
    landing = (root / "site-src" / "index.html").read_text(encoding="utf-8")
    assert '<html lang="en">' in landing
    assert "<h1>Computational Optics</h1>" in landing
    assert 'href="en/"' in landing
    assert 'href="zh/"' in landing
    assert (root / "LICENSE-CONTENT").is_file()
    notices = (root / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    assert "Copyright (c) 2024 Kramer Harrison" in notices
    assert "Copyright (c) 2013-2019 Khan Academy" in notices
    assert len(list((root / "books" / "theme" / "fonts").glob("KaTeX_*"))) == 60