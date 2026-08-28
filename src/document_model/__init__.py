"""document-model: AST, canonical model, JSON schema."""

from document_model.ast import Block, Inline
from document_model.canonical import CanonicalBlock, blocks_equal, normalize_text
from document_model.schema import blocks_from_json, blocks_to_json

__all__ = [
    "Block",
    "Inline",
    "CanonicalBlock",
    "blocks_equal",
    "blocks_from_json",
    "blocks_to_json",
    "normalize_text",
]
