#!/usr/bin/env python3
"""Strip values from a .env file, keeping variable names and comments.

Author: AgentVetter maintainers
Created: 2026-12-10
Scope: Produces a safe-to-share template from a .env file. Variable lines
become ``NAME=`` (value removed), comments and blank lines are kept, and
trailing inline comments are preserved. Values are never written out.

Usage:
    python3 scripts/env_names_only.py [INPUT] [-o OUTPUT]

    INPUT   path to the .env file (default: .env)
    -o      write to OUTPUT instead of stdout
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# KEY=value, optionally prefixed with `export `. KEY follows shell identifier rules.
_ASSIGNMENT = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_.-]*)\s*=(.*)$")


def _split_inline_comment(raw_value: str) -> tuple[str, str]:
    """Return (value_part, comment_part) for the text after '='.

    Quoted values end at their closing quote; anything after it that starts
    with '#' is a comment. Unquoted values end at the first ' #' (whitespace
    then hash), matching common dotenv behaviour.
    """
    stripped = raw_value.lstrip()
    if stripped[:1] in ('"', "'"):
        quote = stripped[0]
        end = stripped.find(quote, 1)
        if end == -1:
            return stripped, ""  # unterminated on this line; caller handles continuation
        remainder = stripped[end + 1 :]
        comment_start = remainder.find("#")
        comment = remainder[comment_start:].strip() if comment_start != -1 else ""
        return stripped[: end + 1], comment
    match = re.search(r"\s#", stripped)
    if match:
        return stripped[: match.start()], stripped[match.start() :].strip()
    return stripped, ""


def _opens_multiline(value: str) -> str | None:
    """Return the quote char if a quoted value opens and does not close on this line."""
    stripped = value.lstrip()
    if stripped[:1] in ('"', "'") and stripped.find(stripped[0], 1) == -1:
        return stripped[0]
    return None


def strip_values(lines: list[str]) -> list[str]:
    """Return the names-and-comments view of the given .env lines."""
    output: list[str] = []
    open_quote: str | None = None

    for line in lines:
        text = line.rstrip("\r\n")

        if open_quote is not None:
            # Inside a multi-line quoted value: skip until the closing quote.
            if open_quote in text:
                open_quote = None
            continue

        if not text.strip():
            output.append("")
            continue

        if text.lstrip().startswith("#"):
            output.append(text.strip())
            continue

        assignment = _ASSIGNMENT.match(text)
        if assignment is None:
            # Not a recognised assignment; keep nothing that could hold a value.
            continue

        name, raw_value = assignment.group(1), assignment.group(2)
        _, comment = _split_inline_comment(raw_value)
        open_quote = _opens_multiline(raw_value)

        output.append(f"{name}=" + (f" {comment}" if comment else ""))

    return output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("input", nargs="?", default=".env", type=Path)
    parser.add_argument("-o", "--output", type=Path, default=None)
    args = parser.parse_args(argv)

    if not args.input.is_file():
        print(f"error: {args.input} not found", file=sys.stderr)
        return 1

    lines = args.input.read_text(encoding="utf-8").splitlines(keepends=True)
    result = strip_values(lines)
    body = "\n".join(result) + "\n"

    if args.output is None:
        sys.stdout.write(body)
    else:
        args.output.write_text(body, encoding="utf-8")
        print(f"wrote {args.output}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
