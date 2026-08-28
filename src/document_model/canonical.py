"""Canonical document structure for preview ↔ DOCX comparison."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

_NBSP_RE = re.compile(r"[\u00a0\u202f]")
_WS_RE = re.compile(r"\s+")


@dataclass
class CanonicalBlock:
  kind: str  # heading|para|list|table|toc|blank|hr|npages|code
  text: str = ""
  level: int = 0
  items: list[str] = field(default_factory=list)
  rows: list[list[str]] = field(default_factory=list)
  toc_entries: list[dict[str, Any]] = field(default_factory=list)
  section: str = ""

  def to_dict(self) -> dict[str, Any]:
    out: dict[str, Any] = {"kind": self.kind}
    if self.text:
      out["text"] = self.text
    if self.level:
      out["level"] = self.level
    if self.items:
      out["items"] = list(self.items)
    if self.rows:
      out["rows"] = [list(row) for row in self.rows]
    if self.toc_entries:
      out["toc_entries"] = list(self.toc_entries)
    if self.section:
      out["section"] = self.section
    return out

  @classmethod
  def from_dict(cls, data: dict[str, Any] | None) -> CanonicalBlock | None:
    if not data:
      return None
    return cls(
      kind=str(data.get("kind") or ""),
      text=str(data.get("text") or ""),
      level=int(data.get("level") or 0),
      items=[str(x) for x in (data.get("items") or [])],
      rows=[[str(c) for c in row] for row in (data.get("rows") or [])],
      toc_entries=list(data.get("toc_entries") or []),
      section=str(data.get("section") or ""),
    )


def normalize_text(text: str) -> str:
  """Collapse whitespace and unify non-breaking spaces."""
  if not text:
    return ""
  cleaned = _NBSP_RE.sub(" ", text)
  return _WS_RE.sub(" ", cleaned).strip()


def normalize_toc_entry(entry: dict[str, Any]) -> dict[str, Any]:
  text = normalize_text(str(entry.get("text") or ""))
  level = int(entry.get("level") or 0)
  return {"level": level, "text": text}


def merge_consecutive_toc_blocks(blocks: list[CanonicalBlock]) -> list[CanonicalBlock]:
  """Merge adjacent TOC blocks (build may emit title + entries separately)."""
  out: list[CanonicalBlock] = []
  for block in blocks:
    if block.kind == "toc" and out and out[-1].kind == "toc":
      out[-1].toc_entries.extend(block.toc_entries)
      if block.text and not out[-1].text:
        out[-1].text = block.text
      continue
    out.append(block)
  return out


def compress_blanks(blocks: list[CanonicalBlock]) -> list[CanonicalBlock]:
  """Collapse consecutive blank blocks into one."""
  out: list[CanonicalBlock] = []
  prev_blank = False
  for block in blocks:
    if block.kind == "blank":
      if not prev_blank:
        out.append(block)
      prev_blank = True
    else:
      out.append(block)
      prev_blank = False
  return out


def blocks_equal(left: CanonicalBlock, right: CanonicalBlock) -> bool:
  if left.kind != right.kind:
    return False
  if left.kind == "toc":
    if normalize_text(left.text) != normalize_text(right.text):
      return False
    left_entries = [normalize_toc_entry(e) for e in left.toc_entries]
    right_entries = [normalize_toc_entry(e) for e in right.toc_entries]
    return left_entries == right_entries
  if left.kind == "list":
    return [normalize_text(i) for i in left.items] == [
      normalize_text(i) for i in right.items
    ]
  if left.kind == "table":
    left_rows = [[normalize_text(c) for c in row] for row in left.rows]
    right_rows = [[normalize_text(c) for c in row] for row in right.rows]
    return left_rows == right_rows
  if left.kind == "heading":
    return left.level == right.level and normalize_text(left.text) == normalize_text(
      right.text
    )
  if left.kind in ("para", "code", "hr"):
    return normalize_text(left.text) == normalize_text(right.text)
  if left.kind in ("blank", "npages"):
    return True
  return normalize_text(left.text) == normalize_text(right.text)
