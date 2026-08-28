"""Mistune (v3) → internal Block/Inline AST for md_to_ooxml."""

from __future__ import annotations

import re
from typing import Any

import mistune

from document_model.ast import Block, Inline
from document_model.parser import (
    _BLOCK_END,
    _BLOCK_START,
    _HTML_COMMENT,
    _STYLE_END,
    _STYLE_START,
    _parse_html_attrs,
    _parse_style_attrs,
    parse_inlines,
)

_IMG_HTML = re.compile(r"<img\b([^>]*)/?>", re.I)


def _directive_from_html(raw: str) -> Block | None:
    text = (raw or "").strip()
    cm = _HTML_COMMENT.match(text)
    if not cm:
        # mistune may leave trailing newline
        cm = _HTML_COMMENT.match(text.split("\n", 1)[0].strip())
    if not cm:
        return None
    body = cm.group(1).strip()
    low = body.lower()
    if low == "pagebreak":
        return Block("pagebreak")
    if low == "toc":
        return Block("toc")
    if low == "numpages":
        return Block("npages")
    sm = _STYLE_START.match(body)
    if sm:
        return Block("style_start", attrs=_parse_style_attrs(sm.group(1)))
    if _STYLE_END.match(body):
        return Block("style_end")
    bm = _BLOCK_START.match(body)
    if bm:
        attrs = _parse_style_attrs(bm.group(2) or "")
        return Block("sect_start", section=bm.group(1).lower(), attrs=attrs)
    bem = _BLOCK_END.match(body)
    if bem:
        return Block("sect_end", section=bem.group(1).lower())
    return None


def _inline_text(children: list | None) -> str:
    parts: list[str] = []
    for ch in children or []:
        t = ch.get("type")
        if t == "text":
            parts.append(ch.get("raw") or "")
        elif t == "softbreak":
            parts.append("\n")
        elif t == "linebreak":
            parts.append("<br>")
        elif t == "codespan":
            parts.append(f"`{ch.get('raw') or ''}`")
        elif t == "image":
            alt = _inline_text(ch.get("children"))
            url = (ch.get("attrs") or {}).get("url") or ""
            parts.append(f"![{alt}]({url})")
        elif t == "link":
            label = _inline_text(ch.get("children"))
            url = (ch.get("attrs") or {}).get("url") or ""
            parts.append(f"[{label}]({url})")
        elif t == "strong":
            parts.append(f"**{_inline_text(ch.get('children'))}**")
        elif t == "emphasis":
            parts.append(f"*{_inline_text(ch.get('children'))}*")
        elif t == "strikethrough":
            parts.append(_inline_text(ch.get("children")))
        elif t == "inline_html":
            parts.append(ch.get("raw") or "")
        elif "children" in ch:
            parts.append(_inline_text(ch.get("children")))
    return "".join(parts)


def _convert_inlines(children: list[dict[str, Any]] | None) -> list[Inline]:
    """Prefer re-parse via parse_inlines for math / img HTML consistency."""
    text = _inline_text(children)
    if not text:
        return []
    return parse_inlines(text)


def _list_item_block(item: dict[str, Any]) -> Block:
    """A list item becomes an ``li`` Block with inlines (and nested lists)."""
    inlines: list[Inline] = []
    nested: list[Block] = []
    for ch in item.get("children") or []:
        t = ch.get("type")
        if t in ("block_text", "paragraph"):
            if inlines:
                inlines.append(Inline("break"))
            inlines.extend(_convert_inlines(ch.get("children")))
        elif t == "list":
            nested.append(_convert_block(ch))  # type: ignore[arg-type]
        elif t == "block_html":
            d = _directive_from_html(ch.get("raw") or "")
            if d:
                nested.append(d)
    return Block("li", inlines=inlines, items=[b for b in nested if b is not None])


def _convert_block(token: dict[str, Any]) -> Block | None:
    t = token.get("type")
    if t == "blank_line":
        return None
    if t == "heading":
        level = int((token.get("attrs") or {}).get("level") or 1)
        return Block("heading", level=level, inlines=_convert_inlines(token.get("children")))
    if t == "paragraph":
        return Block("para", inlines=_convert_inlines(token.get("children")))
    if t == "thematic_break":
        return Block("hr")
    if t == "block_code":
        return Block(
            "code",
            text=token.get("raw") or "",
            lang=(token.get("attrs") or {}).get("info") or "",
        )
    if t == "block_html":
        raw = token.get("raw") or ""
        d = _directive_from_html(raw)
        if d:
            return d
        m = _IMG_HTML.search(raw)
        if m:
            attrs = _parse_html_attrs(m.group(1))
            return Block(
                "para",
                inlines=[
                    Inline(
                        "html_img",
                        src=attrs.get("src", ""),
                        alt=attrs.get("alt", ""),
                        style=attrs.get("style", ""),
                    )
                ],
            )
        return Block("para", inlines=[Inline("text", text=raw.strip())])
    if t == "list":
        ordered = bool((token.get("attrs") or {}).get("ordered"))
        items = [
            _list_item_block(ch)
            for ch in token.get("children") or []
            if ch.get("type") == "list_item"
        ]
        return Block("ol" if ordered else "ul", items=items, tight=bool(token.get("tight", True)))
    if t == "table":
        rows: list[list[list[Inline]]] = []
        for section in token.get("children") or []:
            st = section.get("type")
            if st == "table_head":
                rows.append(
                    [_convert_inlines(c.get("children")) for c in section.get("children") or []]
                )
            elif st == "table_body":
                for row_tok in section.get("children") or []:
                    rows.append(
                        [
                            _convert_inlines(c.get("children"))
                            for c in row_tok.get("children") or []
                        ]
                    )
        return Block("table", rows=rows, header=True)
    if t == "block_quote":
        parts: list[str] = []
        for ch in token.get("children") or []:
            if ch.get("type") == "paragraph":
                parts.append(_inline_text(ch.get("children")))
        joined = " ".join(parts)
        return Block("para", inlines=parse_inlines(joined) if joined else [])
    return None


_md = mistune.create_markdown(
    renderer=None,
    plugins=["table", "strikethrough", "url", "task_lists"],
)


def parse_markdown_mistune(src: str) -> list[Block]:
    tokens = _md(src.replace("\r\n", "\n").replace("\r", "\n"))
    if not isinstance(tokens, list):
        return []
    blocks: list[Block] = []
    for tok in tokens:
        if not isinstance(tok, dict):
            continue
        b = _convert_block(tok)
        if b is not None:
            blocks.append(b)
    return blocks
