from __future__ import annotations

import argparse
import json
import unicodedata
from itertools import chain
from pathlib import Path
from typing import TextIO, TypedDict

EDGE_PUNCTUATION = frozenset(",:;!\"'‘’“”")
BRACKETS = {"[": "]", "⟦": "⟧", "<": ">", "⟨": "⟩", "(": ")", "{": "}"}
CLOSING_BRACKETS = frozenset(BRACKETS.values())
DOT_BELOW = "\N{COMBINING DOT BELOW}"


class VerseEdges(TypedDict):
    line: int
    original: str
    first: str | None
    last: str | None


def edge_letter(verse: str, *, from_end: bool = False) -> str | None:
    # Skip only punctuation that cannot be mistaken for a gap or restoration.
    step = -1 if from_end else 1
    position = len(verse) - 1 if from_end else 0
    while 0 <= position < len(verse):
        character = verse[position]
        if not (character.isspace() or character in EDGE_PUNCTUATION):
            break
        position += step

    start, end = position, position + 1
    if from_end:
        while start >= 0 and unicodedata.category(verse[start]).startswith("M"):
            start -= 1
    else:
        while end < len(verse) and unicodedata.category(verse[end]).startswith("M"):
            end += 1

    if not 0 <= start < len(verse) or not verse[start].isalpha():
        return None

    letter = verse[start:end]
    if DOT_BELOW in unicodedata.normalize("NFD", letter):
        return None
    if from_end and verse[:start].rstrip().endswith("?"):
        return None
    if not from_end and verse[end:].lstrip().startswith("?"):
        return None
    return letter


def read_poems(source: TextIO) -> list[list[VerseEdges]]:
    poems: list[list[VerseEdges]] = []
    poem: list[VerseEdges] = []
    open_brackets: list[tuple[str, int]] = []

    # The final empty record closes the last poem through the same path as a blank line.
    for line_number, raw_line in enumerate(chain(source, ("\n",)), start=1):
        original = raw_line.removesuffix("\n")
        if any(
            char != "\t" and unicodedata.category(char) in {"Cc", "Zl", "Zp"}
            for char in original
        ):
            raise ValueError(
                f"line {line_number} contains a control character or line separator"
            )

        if not original.strip():
            if open_brackets:
                closer, opening_line = open_brackets[-1]
                raise ValueError(
                    f"bracket opened on line {opening_line} needs {closer!r} within its poem"
                )
            if poem:
                poems.append(poem)
                poem = []
            continue

        first = None if open_brackets else edge_letter(original)
        for character in original:
            if character in BRACKETS:
                open_brackets.append((BRACKETS[character], line_number))
            elif character in CLOSING_BRACKETS:
                if not open_brackets or open_brackets[-1][0] != character:
                    raise ValueError(
                        f"line {line_number} has unexpected closing bracket {character!r}"
                    )
                open_brackets.pop()

        last = None if open_brackets else edge_letter(original, from_end=True)
        poem.append(
            {"line": line_number, "original": original, "first": first, "last": last}
        )

    if not poems:
        raise ValueError("input has no verses")
    return poems


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Read first and last letters from a verified UTF-8 verse transcription.",
        epilog=(
            "Use one verse per line and blank lines between poems. Omit headings and numbering. "
            "Use [...] for a lost verse. Balance editorial brackets within each poem. "
            "The JSON uses null for unknown edges. An edge dot, question mark, "
            "or underdotted letter is treated as uncertain."
        ),
    )
    parser.add_argument("path", type=Path, help="plain-text transcription")
    args = parser.parse_args()

    try:
        with args.path.open(encoding="utf-8-sig") as source:
            poems = read_poems(source)
    except (OSError, ValueError) as error:
        parser.error(f"could not read {args.path} ({error})")

    print(
        json.dumps({"poems": [{"lines": poem} for poem in poems]}, ensure_ascii=False)
    )


if __name__ == "__main__":
    main()
