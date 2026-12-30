#!/usr/bin/env python3
"""Map static TOC entries to printed page numbers by reading a converted PDF."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from pypdf import PdfReader


def normalize(text: str) -> str:
    return re.sub(r"\s+", "", text).strip()


def roman(number: int) -> str:
    values = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
              (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    result = ""
    for value, symbol in values:
        while number >= value:
            result += symbol
            number -= value
    return result


def page_lines(page_text: str) -> list[str]:
    return [normalize(line) for line in page_text.splitlines() if normalize(line)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", required=True)
    parser.add_argument("--entries", default=str(Path(__file__).resolve().parent / "toc_entries.json"))
    parser.add_argument("--output", default=str(Path(__file__).resolve().parent / "toc_pages.json"))
    parser.add_argument(
        "--anchor",
        default="软件系统在持续交付压力下不断修改",
        help="unique sentence on the first body page, used to locate body page 1",
    )
    args = parser.parse_args()
    entries = json.loads(Path(args.entries).read_text(encoding="utf-8"))
    reader = PdfReader(args.pdf)
    pages = [page.extract_text() or "" for page in reader.pages]
    normalized_pages = [normalize(text) for text in pages]
    line_pages = [page_lines(text) for text in pages]
    anchor = normalize(args.anchor)
    body_start = next((index for index, text in enumerate(normalized_pages) if anchor in text), None)
    if body_start is None:
        raise SystemExit(f"body anchor not found in PDF: {args.anchor!r}")
    if body_start < 2:
        raise SystemExit(f"unexpected body start page: {body_start + 1}")
    mapping: dict[str, str] = {}
    previous = body_start
    for entry in entries:
        text = entry["text"]
        target = normalize(text)
        if entry.get("front"):
            start = 1
            end = body_start
        else:
            start = previous
            end = len(pages)
        found = None
        for index in range(start, end):
            if target in line_pages[index]:
                found = index
                break
        if found is None:
            # Some PDF extractors merge a heading with adjacent text.  Fall back
            # to a normalized substring search, still in the expected range.
            for index in range(start, end):
                if target and target in normalized_pages[index]:
                    found = index
                    break
        if found is None:
            raise SystemExit(f"heading not found on any expected page: {text!r}")
        if entry.get("front"):
            mapping[text] = roman(found)  # cover is PDF page 1 and is unnumbered
        else:
            mapping[text] = str(found - body_start + 1)
            previous = found
    output = Path(args.output)
    output.write_text(json.dumps(mapping, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"PDF pages: {len(pages)}; body starts at PDF page {body_start + 1}")
    for entry in entries:
        print(f"{entry['level']}  {entry['text']}  ....  {mapping[entry['text']]}")
    print(f"Wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
