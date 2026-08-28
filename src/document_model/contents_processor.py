#!/usr/bin/env python3
"""Table of contents processor for the ``contents`` document section."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from document_model.ast import Block

_BLOCK_START_CONTENTS = re.compile(r"^block:start:contents\b", re.I)
_BLOCK_START_ANY = re.compile(r"^block:start:(\w+)", re.I)
_BLOCK_END = re.compile(r"^block:end:(\w+)", re.I)
_HTML_COMMENT = re.compile(r"^<!--\s*(.*?)\s*-->\s*$", re.I | re.S)

NO_NUMBER_SECTIONS = frozenset({"title", "contents"})
TOC_SOURCE_SECTIONS = frozenset({"main", "main_album"})
DEFAULT_TOC_DEPTH = 3
MIN_TOC_DEPTH = 1
MAX_TOC_DEPTH = 6


@dataclass
class TocEntry:
    level: int
    text: str
    section_number: str = ""


@dataclass
class ContentsInfo:
    present: bool
    depth: int
    entries: list[TocEntry] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def markdown(self) -> str:
        return format_toc_markdown(self.entries)


def parse_toc_depth(value: str | int | None, *, default: int = DEFAULT_TOC_DEPTH) -> int:
    """Normalize ``toc_depth`` document variable to 1..6."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return default
    try:
        depth = int(value)
    except (TypeError, ValueError):
        return default
    return max(MIN_TOC_DEPTH, min(depth, MAX_TOC_DEPTH))


def detect_contents_block(text: str) -> bool:
    """Return True when body contains ``<!-- block:start:contents -->``."""
    for line in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        stripped = line.strip()
        if not stripped.startswith("<!--"):
            continue
        m = _HTML_COMMENT.match(stripped)
        if not m:
            continue
        if _BLOCK_START_CONTENTS.match(m.group(1).strip()):
            return True
    return False


def count_contents_blocks(text: str) -> int:
  count = 0
  for line in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
      stripped = line.strip()
      if not stripped.startswith("<!--"):
          continue
      m = _HTML_COMMENT.match(stripped)
      if not m:
          continue
      if _BLOCK_START_CONTENTS.match(m.group(1).strip()):
          count += 1
  return count


def validate_single_contents(text: str) -> list[str]:
    """Return warnings when more than one ``contents`` section is present."""
    count = count_contents_blocks(text)
    if count <= 1:
        return []
    return [
        f"В документе найдено {count} блоков contents; используется только первый."
    ]


def _inline_plain_text(inlines: list) -> str:
    parts: list[str] = []
    for node in inlines or []:
        if getattr(node, "kind", "") == "text":
            parts.append(getattr(node, "text", "") or "")
        elif getattr(node, "children", None):
            parts.append(_inline_plain_text(node.children))
    return "".join(parts)


def heading_plain_text(block: Block) -> str:
    text = (block.text or "").strip()
    if text:
        return text
    return _inline_plain_text(block.inlines).strip()


def assign_section_numbers(blocks: list[Block]) -> dict[int, str]:
    """
    Assign GOST-style section numbers to heading blocks.

    Returns mapping block index → section number string (e.g. ``1.2``).
    """
    counters = [0, 0, 0, 0, 0, 0]
    section = "main"
    numbers: dict[int, str] = {}

    for idx, block in enumerate(blocks):
        if block.kind == "sect_start":
            section = block.section or "main"
            continue
        if block.kind == "sect_end":
            section = "main"
            continue
        if block.kind != "heading":
            continue
        if section in NO_NUMBER_SECTIONS:
            continue
        level = max(1, min(block.level or 1, 6))
        counters[level - 1] += 1
        for i in range(level, 6):
            counters[i] = 0
        parts = [str(n) for n in counters[:level] if n > 0]
        numbers[idx] = ".".join(parts)
    return numbers


def collect_toc_headings(
    blocks: list[Block],
    *,
    max_depth: int = DEFAULT_TOC_DEPTH,
    exclude_sections: frozenset[str] = NO_NUMBER_SECTIONS,
) -> list[TocEntry]:
    """Collect TOC entries from parsed markdown blocks."""
    depth = parse_toc_depth(max_depth)
    section_numbers = assign_section_numbers(blocks)
    section = "main"
    entries: list[TocEntry] = []

    for idx, block in enumerate(blocks):
        if block.kind == "sect_start":
            section = block.section or "main"
            continue
        if block.kind == "sect_end":
            section = "main"
            continue
        if block.kind != "heading":
            continue
        if section in exclude_sections or section not in TOC_SOURCE_SECTIONS:
            continue
        level = block.level or 1
        if level < 1 or level > depth:
            continue
        text = heading_plain_text(block)
        if not text:
            continue
        entries.append(
            TocEntry(
                level=level,
                text=text,
                section_number=section_numbers.get(idx, ""),
            )
        )
    return entries


def format_toc_markdown(entries: list[TocEntry]) -> str:
    """Render TOC entries as an indented markdown bullet list."""
    lines: list[str] = []
    for entry in entries:
        indent = "  " * max(0, entry.level - 1)
        label = entry.text.strip()
        if entry.section_number:
            label = f"{entry.section_number} {label}"
        lines.append(f"{indent}- {label}")
    return "\n".join(lines)


def build_contents_info(
    markdown: str,
    *,
    depth: int = DEFAULT_TOC_DEPTH,
    source_text: str | None = None,
) -> ContentsInfo:
    """Build TOC metadata and entries from substituted markdown."""
    from document_model.parser import parse_markdown

    source = source_text if source_text is not None else markdown
    present = detect_contents_block(source)
    warnings = validate_single_contents(source)
    normalized_depth = parse_toc_depth(depth)
    if not present:
        return ContentsInfo(present=False, depth=normalized_depth, warnings=warnings)

    blocks = parse_markdown(markdown)
    entries = collect_toc_headings(blocks, max_depth=normalized_depth)
    return ContentsInfo(
        present=True,
        depth=normalized_depth,
        entries=entries,
        warnings=warnings,
    )


def toc_preview_block(info: ContentsInfo) -> dict:
    """JSON-serializable preview block for the UI."""
    return {
        "kind": "toc",
        "title": "СОДЕРЖАНИЕ",
        "entries": [
            {
                "level": e.level,
                "text": e.text,
                "number": e.section_number,
            }
            for e in info.entries
        ],
    }
