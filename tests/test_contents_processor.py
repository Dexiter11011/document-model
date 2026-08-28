"""Unit tests for contents_processor."""

from __future__ import annotations

from pathlib import Path

import pytest

from document_model.contents_processor import (
    build_contents_info,
    collect_toc_headings,
    detect_contents_block,
    format_toc_markdown,
    parse_toc_depth,
    validate_single_contents,
)
from document_model.parser import parse_markdown


SAMPLE = """\
<!-- block:start:title -->
# Title page
<!-- block:end:title -->
<!--block:start:contents-->
<!-- block:end:contents -->
<!--block:start:main-->
# First section
## Subsection A
### Deep heading
# Second section
<!-- block:end:main -->
"""


def test_detect_contents_block():
    assert detect_contents_block(SAMPLE) is True
    assert detect_contents_block("# no contents here") is False


def test_validate_single_contents_warns_on_duplicates():
    text = SAMPLE + "\n<!--block:start:contents-->\n<!-- block:end:contents -->"
    warnings = validate_single_contents(text)
    assert warnings
    assert "2" in warnings[0]


def test_parse_toc_depth_clamps():
    assert parse_toc_depth(None) == 3
    assert parse_toc_depth("2") == 2
    assert parse_toc_depth(9) == 6
    assert parse_toc_depth(0) == 1


def test_collect_toc_headings_respects_depth():
    blocks = parse_markdown(SAMPLE)
    entries = collect_toc_headings(blocks, max_depth=2)
    levels = {e.level for e in entries}
    assert 3 not in levels
    assert len(entries) == 3


def test_format_toc_markdown_includes_numbers():
    info = build_contents_info(SAMPLE, depth=3)
    md = format_toc_markdown(info.entries)
    assert "- 1 First section" in md
    assert "  - 1.1 Subsection A" in md


def test_build_contents_info_absent_without_block():
    info = build_contents_info("# Only main\n\n## Heading")
    assert info.present is False
    assert info.entries == []


def test_build_contents_info_present_with_entries():
    info = build_contents_info(SAMPLE, depth=3, source_text=SAMPLE)
    assert info.present is True
    assert len(info.entries) == 4
    assert info.markdown.startswith("- 1 First section")
