"""Math delimiter splitting for inline parsing."""

from __future__ import annotations

import re

def split_math_segments(text: str) -> list[tuple[str, str]]:
    """Split text into (kind, payload) where kind is text|math_inline|math_display."""
    out: list[tuple[str, str]] = []
    i = 0
    n = len(text)
    while i < n:
        if text.startswith("$$", i):
            j = text.find("$$", i + 2)
            if j != -1:
                out.append(("math_display", text[i + 2 : j]))
                i = j + 2
                continue
        if text[i] == "$" and (i + 1 < n and text[i + 1] != "$"):
            j = text.find("$", i + 1)
            if j != -1:
                out.append(("math_inline", text[i + 1 : j]))
                i = j + 1
                continue
        j = i + 1
        while j < n:
            if text.startswith("$$", j) or (
                text[j] == "$" and (j + 1 >= n or text[j + 1] != "$")
            ):
                break
            j += 1
        out.append(("text", text[i:j]))
        i = j
    return out
