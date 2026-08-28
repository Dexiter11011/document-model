"""CLI for document-model."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from document_model.parser import parse_markdown
from document_model.schema import blocks_to_json


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="document-model")
    sub = parser.add_subparsers(dest="command", required=True)

    parse_cmd = sub.add_parser("parse", help="Parse markdown to JSON AST")
    parse_cmd.add_argument("--input", type=Path, required=True)
    parse_cmd.add_argument("--output", type=Path)

    args = parser.parse_args(argv)
    if args.command == "parse":
        text = args.input.read_text(encoding="utf-8")
        blocks = parse_markdown(text)
        payload = blocks_to_json(blocks)
        out = json.dumps(payload, ensure_ascii=False, indent=2)
        if args.output:
            args.output.write_text(out, encoding="utf-8")
        else:
            sys.stdout.write(out + "\n")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
