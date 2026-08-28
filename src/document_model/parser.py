"""Markdown block and inline parser (GFM subset)."""

from __future__ import annotations

import re
from pathlib import Path

from document_model.ast import Block, Inline
from document_model.math_segments import split_math_segments

# ---------------------------------------------------------------------------

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_FENCE = re.compile(r"^```(\w*)\s*$")
_UL = re.compile(r"^(\s*)([-*+])\s+(.*)$")
_OL = re.compile(r"^(\s*)(\d+)[.)]\s+(.*)$")
_HR = re.compile(r"^(-{3,}|\*{3,}|_{3,})\s*$")
_TABLE_SEP = re.compile(r"^\|?(\s*:?-+:?\s*\|)+\s*:?-+:?\s*\|?\s*$")
_HTML_COMMENT = re.compile(r"^<!--\s*(.*?)\s*-->\s*$", re.I | re.S)
_STYLE_START = re.compile(r"^style:start\s*(.*)$", re.I)
_STYLE_END = re.compile(r"^style:end\s*$", re.I)
_BLOCK_START = re.compile(r"^block:start:(\w+)(?:\s+(.*))?$", re.I)
_BLOCK_END = re.compile(r"^block:end:(\w+)\s*$", re.I)
_IMG_HTML = re.compile(
    r'<img\b([^>]*)/?>',
    re.I,
)
_ATTR_RE = re.compile(r'([\w:-]+)\s*=\s*"([^"]*)"|([\w:-]+)\s*=\s*\'([^\']*)\'')


def _parse_html_attrs(raw: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for m in _ATTR_RE.finditer(raw or ""):
        if m.group(1):
            out[m.group(1).lower()] = m.group(2)
        else:
            out[m.group(3).lower()] = m.group(4)
    return out


def _parse_style_attrs(raw: str) -> dict[str, str]:
    attrs: dict[str, str] = {}
    for m in re.finditer(r'([\w_]+)\s*=\s*"([^"]*)"', raw or ""):
        attrs[m.group(1)] = m.group(2)
    return attrs


def _split_table_row(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in line.split("|")]


def parse_inlines(text: str) -> list[Inline]:
    """Parse a subset of Markdown inline markup into Inline nodes."""

    out: list[Inline] = []

    def parse_chunk(chunk: str) -> None:
        i = 0
        n = len(chunk)

        def take_text(start: int, end: int) -> None:
            if start < end:
                out.append(Inline("text", text=chunk[start:end]))

        while i < n:
            if chunk.startswith("![", i):
                m = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", chunk[i:])
                if m:
                    out.append(Inline("image", alt=m.group(1), src=m.group(2)))
                    i += m.end()
                    continue
            if chunk.startswith("<img", i) or chunk.startswith("<IMG", i):
                m = _IMG_HTML.match(chunk[i:])
                if m:
                    attrs = _parse_html_attrs(m.group(1))
                    out.append(
                        Inline(
                            "html_img",
                            src=attrs.get("src", ""),
                            alt=attrs.get("alt", ""),
                            style=attrs.get("style", ""),
                        )
                    )
                    i += m.end()
                    continue
            if chunk.startswith("[", i):
                m = re.match(r"\[([^\]]+)\]\(([^)]+)\)", chunk[i:])
                if m:
                    out.append(
                        Inline(
                            "link",
                            text=m.group(1),
                            href=m.group(2),
                            children=parse_inlines(m.group(1)),
                        )
                    )
                    i += m.end()
                    continue
            if chunk.startswith("`", i):
                m = re.match(r"`([^`]+)`", chunk[i:])
                if m:
                    out.append(Inline("code", text=m.group(1)))
                    i += m.end()
                    continue
            if chunk.startswith("**", i) or chunk.startswith("__", i):
                delim = chunk[i : i + 2]
                j = chunk.find(delim, i + 2)
                if j != -1:
                    out.append(Inline("bold", children=parse_inlines(chunk[i + 2 : j])))
                    i = j + 2
                    continue
            if chunk[i] in "*_" and (i + 1 >= n or chunk[i + 1] != chunk[i]):
                delim = chunk[i]
                j = chunk.find(delim, i + 1)
                if j != -1 and (j + 1 >= n or chunk[j + 1] != delim):
                    out.append(Inline("italic", children=parse_inlines(chunk[i + 1 : j])))
                    i = j + 1
                    continue
            if chunk.startswith("<br", i):
                m = re.match(r"<br\s*/?>", chunk[i:], re.I)
                if m:
                    out.append(Inline("break"))
                    i += m.end()
                    continue
            j = i + 1
            while j < n and chunk[j] not in "*_`![<\n":
                if chunk.startswith("**", j) or chunk.startswith("__", j):
                    break
                if chunk.startswith("<img", j) or chunk.startswith("<IMG", j):
                    break
                j += 1
            if j == i + 1 and chunk[i] not in "*_`![<":
                while j < n:
                    if chunk[j] in "*_`![<" or chunk.startswith("<img", j):
                        break
                    j += 1
            if j == i:
                out.append(Inline("text", text=chunk[i]))
                i += 1
            else:
                take_text(i, j)
                i = j

    for kind, payload in split_math_segments(text):
        if kind == "text":
            if payload:
                parse_chunk(payload)
        elif kind == "math_inline":
            out.append(Inline("math", text=payload, display_math=False))
        else:
            out.append(Inline("math", text=payload, display_math=True))
    return out


def _indent_level(ws: str) -> int:
    """CommonMark-ish indent: 4 spaces (or one tab) per nesting level."""
    spaces = len(ws.replace("\t", "    "))
    return spaces // 4


def parse_markdown_legacy(src: str) -> list[Block]:
    lines = src.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    blocks: list[Block] = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        if not line.strip():
            i += 1
            continue

        # GOST HTML comment directives (single-line)
        cm = _HTML_COMMENT.match(line.strip())
        if cm:
            body = cm.group(1).strip()
            low = body.lower()
            if low == "pagebreak":
                blocks.append(Block("pagebreak"))
            elif low == "toc":
                blocks.append(Block("toc"))
            elif low == "numpages":
                blocks.append(Block("npages"))
            elif low == "blank":
                blocks.append(Block("blank"))
            else:
                sm = _STYLE_START.match(body)
                if sm:
                    blocks.append(Block("style_start", attrs=_parse_style_attrs(sm.group(1))))
                elif _STYLE_END.match(body):
                    blocks.append(Block("style_end"))
                else:
                    bm = _BLOCK_START.match(body)
                    if bm:
                        attrs = _parse_style_attrs(bm.group(2) or "")
                        blocks.append(
                            Block("sect_start", section=bm.group(1).lower(), attrs=attrs)
                        )
                    else:
                        bem = _BLOCK_END.match(body)
                        if bem:
                            blocks.append(Block("sect_end", section=bem.group(1).lower()))
            i += 1
            continue

        hm = _HEADING.match(line)
        if hm:
            level = len(hm.group(1))
            title = hm.group(2).strip()
            blocks.append(
                Block("heading", level=level, text=title, inlines=parse_inlines(title))
            )
            i += 1
            continue

        fm = _FENCE.match(line)
        if fm:
            lang = fm.group(1)
            i += 1
            code_lines: list[str] = []
            while i < n and not _FENCE.match(lines[i]):
                code_lines.append(lines[i])
                i += 1
            if i < n:
                i += 1
            blocks.append(Block("code", text="\n".join(code_lines), lang=lang))
            continue

        if _HR.match(line.strip()) and not line.strip().startswith("|"):
            blocks.append(Block("hr"))
            i += 1
            continue

        # Table: header + separator + rows
        if "|" in line and i + 1 < n and _TABLE_SEP.match(lines[i + 1].strip()):
            header_cells = _split_table_row(line)
            i += 2
            rows: list[list[list[Inline]]] = [
                [parse_inlines(c) for c in header_cells]
            ]
            while i < n and "|" in lines[i] and lines[i].strip():
                rows.append([parse_inlines(c) for c in _split_table_row(lines[i])])
                i += 1
            blocks.append(Block("table", rows=rows, header=True))
            continue

        # Lists
        um = _UL.match(line)
        om = _OL.match(line)
        if um or om:
            ordered = bool(om)
            m = om or um
            assert m is not None
            list_block = Block("ol" if ordered else "ul", items=[], tight=True)
            while i < n:
                cur = lines[i]
                if not cur.strip():
                    # peek ahead — blank inside list if next is list item
                    j = i + 1
                    while j < n and not lines[j].strip():
                        j += 1
                    if j < n and (_UL.match(lines[j]) or _OL.match(lines[j])):
                        list_block.tight = False
                        i = j
                        continue
                    break
                um2 = _UL.match(cur)
                om2 = _OL.match(cur)
                if not (um2 or om2):
                    # continuation paragraph of last item
                    if list_block.items and cur.startswith("  "):
                        cont = cur.strip()
                        list_block.items[-1].inlines.extend(
                            [Inline("break"), *parse_inlines(cont)]
                        )
                        i += 1
                        continue
                    break
                m2 = om2 or um2
                assert m2 is not None
                item_ordered = bool(om2)
                # nested list: deeper indent than first item → attach to previous
                indent = _indent_level(m2.group(1))
                item_text = m2.group(3)
                item = Block(
                    "li",
                    level=indent,
                    inlines=parse_inlines(item_text),
                    items=[],
                )
                if indent > 0 and list_block.items:
                    # find parent at indent-1
                    parent = list_block.items[-1]
                    while parent.items and parent.items[-1].kind == "li" and parent.items[-1].level >= indent:
                        # shouldn't happen often
                        break
                    # create nested list under previous sibling with lower indent
                    stack_parent = None
                    for cand in reversed(list_block.items):
                        if cand.level < indent:
                            stack_parent = cand
                            break
                    if stack_parent is not None:
                        # ensure nested list container
                        nested_kind = "ol" if item_ordered else "ul"
                        if not stack_parent.items or stack_parent.items[-1].kind != nested_kind:
                            stack_parent.items.append(Block(nested_kind, items=[], level=indent))
                        stack_parent.items[-1].items.append(item)
                        i += 1
                        # consume nested continuations / deeper items handled next loop
                        continue
                list_block.items.append(item)
                i += 1
                # absorb immediately nested items with greater indent that follow
                while i < n:
                    nm = _UL.match(lines[i]) or _OL.match(lines[i])
                    if not nm:
                        break
                    nindent = _indent_level(nm.group(1))
                    if nindent <= indent:
                        break
                    nordered = bool(_OL.match(lines[i]))
                    nitem = Block(
                        "li",
                        level=nindent,
                        inlines=parse_inlines(nm.group(3)),
                        items=[],
                    )
                    nested_kind = "ol" if nordered else "ul"
                    # attach to last top-level item in list_block (or deeper)
                    target = list_block.items[-1]
                    while target.items and target.items[-1].kind in ("ul", "ol"):
                        sub = target.items[-1]
                        if sub.items and sub.items[-1].level < nindent:
                            target = sub.items[-1]
                        else:
                            break
                    if not target.items or target.items[-1].kind != nested_kind:
                        target.items.append(Block(nested_kind, items=[], level=nindent))
                    target.items[-1].items.append(nitem)
                    i += 1
            blocks.append(list_block)
            continue

        # Paragraph: gather until blank / block start
        para_lines = [line.strip()]
        i += 1
        while i < n and lines[i].strip():
            if (
                _HEADING.match(lines[i])
                or _FENCE.match(lines[i])
                or _UL.match(lines[i])
                or _OL.match(lines[i])
                or _HTML_COMMENT.match(lines[i].strip())
                or (
                    "|" in lines[i]
                    and i + 1 < n
                    and _TABLE_SEP.match(lines[i + 1].strip())
                )
            ):
                break
            para_lines.append(lines[i].strip())
            i += 1
        joined = " ".join(para_lines)
        blocks.append(Block("para", text=joined, inlines=parse_inlines(joined)))

    return blocks


def parse_markdown(src: str) -> list[Block]:
    """Parse Markdown: mistune front-end when available, else legacy GFM subset."""
    try:
        from document_model.mistune_ast import parse_markdown_mistune

        return parse_markdown_mistune(src)
    except Exception:
        return parse_markdown_legacy(src)

