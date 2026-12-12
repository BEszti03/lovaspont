#!/usr/bin/env python3
"""Kustomize overlay képének frissítése (tag és/vagy digest)."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

BLOCK = re.compile(r"^images:\n(?:[ \t]+-[^\n]*\n(?:[ \t]+[^\n]*\n)*)", re.MULTILINE)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("overlay", type=Path)
    parser.add_argument("--name", default="lovaspont/api")
    parser.add_argument("--new-name")
    parser.add_argument("--tag")
    parser.add_argument("--digest")
    args = parser.parse_args()
    if not args.tag and not args.digest:
        parser.error("legalább --tag vagy --digest szükséges")

    text = args.overlay.read_text(encoding="utf-8")
    lines = ["images:", f"  - name: {args.name}"]
    if args.new_name and args.new_name != args.name:
        lines.append(f"    newName: {args.new_name}")
    if args.tag:
        lines.append(f"    newTag: {args.tag}")
    if args.digest:
        lines.append(f"    digest: {args.digest}")
    block = "\n".join(lines) + "\n"

    if not BLOCK.search(text):
        raise SystemExit(f"Nincs images blokk: {args.overlay}")
    text = BLOCK.sub(block, text, count=1)
    args.overlay.write_text(text, encoding="utf-8")
    print(f"updated {args.overlay}: name={args.name} tag={args.tag} digest={args.digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
