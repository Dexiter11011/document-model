"""document-model: AST, parsing, canonical model."""

from document_model.ast import Block, Inline
from document_model.canonical import CanonicalBlock, blocks_equal, normalize_text
from document_model.contents_processor import parse_toc_depth
from document_model.parser import parse_inlines, parse_markdown
from document_model.schema import blocks_from_json, blocks_to_json

__all__ = [
    "Block",
    "Inline",
    "CanonicalBlock",
    "blocks_equal",
    "blocks_from_json",
    "blocks_to_json",
    "normalize_text",
    "parse_inlines",
    "parse_markdown",
    "parse_toc_depth",
]
