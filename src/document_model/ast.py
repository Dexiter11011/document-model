"""Document AST node types."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Inline:
    kind: str
    text: str = ""
    children: list["Inline"] = field(default_factory=list)
    href: str = ""
    alt: str = ""
    src: str = ""
    style: str = ""
    display_math: bool = False


@dataclass
class Block:
    kind: str
    level: int = 0
    text: str = ""
    inlines: list[Inline] = field(default_factory=list)
    items: list["Block"] = field(default_factory=list)
    rows: list[list[list[Inline]]] = field(default_factory=list)
    header: bool = True
    lang: str = ""
    tight: bool = True
    attrs: dict[str, str] = field(default_factory=dict)
    section: str = ""
