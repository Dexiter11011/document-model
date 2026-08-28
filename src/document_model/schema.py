"""Versioned JSON serialization for Document AST."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from document_model.ast import Block, Inline

SCHEMA_NAME = "document-model"
SCHEMA_VERSION = "1.0"
SUPPORTED_VERSIONS = frozenset({"1.0"})


def _inline_to_dict(node: Inline) -> dict[str, Any]:
    out: dict[str, Any] = {"type": node.kind}
    if node.text:
        out["value"] = node.text
    if node.href:
        out["href"] = node.href
    if node.alt:
        out["alt"] = node.alt
    if node.src:
        out["src"] = node.src
    if node.style:
        out["style"] = node.style
    if node.display_math:
        out["display_math"] = True
    if node.children:
        out["children"] = [_inline_to_dict(c) for c in node.children]
    return out


def _inline_from_dict(data: dict[str, Any]) -> Inline:
    kind = str(data.get("type") or data.get("kind") or "text")
    return Inline(
        kind,
        text=str(data.get("value") or data.get("text") or ""),
        href=str(data.get("href") or ""),
        alt=str(data.get("alt") or ""),
        src=str(data.get("src") or ""),
        style=str(data.get("style") or ""),
        display_math=bool(data.get("display_math")),
        children=[_inline_from_dict(c) for c in (data.get("children") or [])],
    )


def _block_to_dict(block: Block) -> dict[str, Any]:
    out: dict[str, Any] = {"type": block.kind}
    if block.level:
        out["level"] = block.level
    if block.text:
        out["text"] = block.text
    if block.inlines:
        out["children"] = [_inline_to_dict(i) for i in block.inlines]
    if block.items:
        out["items"] = [_block_to_dict(b) for b in block.items]
    if block.rows:
        out["rows"] = [
            [[_inline_to_dict(i) for i in cell] for cell in row] for row in block.rows
        ]
    if block.header is not True:
        out["header"] = block.header
    if block.lang:
        out["lang"] = block.lang
    if block.tight is not True:
        out["tight"] = block.tight
    if block.attrs:
        out["attrs"] = dict(block.attrs)
    if block.section:
        out["section"] = block.section
    return out


def _block_from_dict(data: dict[str, Any]) -> Block:
    kind = str(data.get("type") or data.get("kind") or "")
    children = data.get("children") or []
    inlines = [_inline_from_dict(c) for c in children if isinstance(c, dict)]
    return Block(
        kind,
        level=int(data.get("level") or 0),
        text=str(data.get("text") or ""),
        inlines=inlines,
        items=[_block_from_dict(b) for b in (data.get("items") or [])],
        rows=[
            [[_inline_from_dict(i) for i in cell] for cell in row]
            for row in (data.get("rows") or [])
        ],
        header=bool(data.get("header", True)),
        lang=str(data.get("lang") or ""),
        tight=bool(data.get("tight", True)),
        attrs=dict(data.get("attrs") or {}),
        section=str(data.get("section") or ""),
    )


def blocks_to_json(blocks: list[Block]) -> dict[str, Any]:
    return {
        "schema": SCHEMA_NAME,
        "version": SCHEMA_VERSION,
        "document": {"children": [_block_to_dict(b) for b in blocks]},
    }


def blocks_from_json(data: dict[str, Any]) -> list[Block]:
    version = str(data.get("version") or "")
    if version and version not in SUPPORTED_VERSIONS:
        raise ValueError(f"Unsupported document-model version: {version}")
    doc = data.get("document") or {}
    children = doc.get("children") or []
    return [_block_from_dict(c) for c in children if isinstance(c, dict)]


def parse_markdown_file(path: Path | str) -> list[Block]:
    from document_model.parser import parse_markdown

    text = Path(path).read_text(encoding="utf-8")
    return parse_markdown(text)
