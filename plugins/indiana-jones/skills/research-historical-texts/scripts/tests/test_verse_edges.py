from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "verse_edges.py"
INVENTED_VERSES = """O CARA DOMVS, SERO VENI
VRBIS AD AEDES VNA VIA
RIDET IN ATRIO PARVA PVELLA
BLANDA CANIT SVB LVCE LVNA
IAM REDEO, FRATER AMATE
CRAS ITERVM TE QVAERO
AD MEA LIMINA, CARA"""


class VerseEdgesTests(unittest.TestCase):
    def run_verse_edges(
        self, transcription: str | bytes
    ) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "verses.txt"
            if isinstance(transcription, str):
                transcription = transcription.encode("utf-8")
            path.write_bytes(transcription)
            return subprocess.run(
                [sys.executable, str(SCRIPT), str(path)],
                check=False,
                capture_output=True,
                encoding="utf-8",
            )

    def read_poems(self, transcription: str) -> list[dict]:
        result = self.run_verse_edges(transcription)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)["poems"]

    def test_reads_o_vrbica_at_true_verse_starts(self) -> None:
        lines = self.read_poems(INVENTED_VERSES)[0]["lines"]

        self.assertEqual([line["first"] for line in lines], list("OVRBICA"))
        self.assertEqual([line["last"] for line in lines], list("IAAAEOA"))
        self.assertEqual(
            [line["original"] for line in lines], INVENTED_VERSES.splitlines()
        )
        self.assertEqual([line["line"] for line in lines], list(range(1, 8)))

    def test_restoration_breaks_the_named_match(self) -> None:
        restored = INVENTED_VERSES.replace("\nVRBIS", "\n[V]RBIS")
        lines = self.read_poems(restored)[0]["lines"]

        self.assertEqual([line["first"] for line in lines], ["O", None, *"RBICA"])
        self.assertEqual(lines[1]["last"], "A")

    def test_blank_lines_split_poems_and_lost_verses_keep_their_positions(self) -> None:
        poems = self.read_poems(
            "\ufeff\r\n  O cara  \r\n[...]\r\nVRBIS\r\n\t \r\n\r\nRidet\r\n"
        )

        line_numbers = [[line["line"] for line in poem["lines"]] for poem in poems]
        self.assertEqual(line_numbers, [[2, 3, 4], [7]])
        self.assertEqual(poems[0]["lines"][0]["original"], "  O cara  ")
        self.assertEqual(
            poems[0]["lines"][1],
            {"line": 3, "original": "[...]", "first": None, "last": None},
        )

    def test_restoration_can_span_verses(self) -> None:
        transcription = "Auditur [versus\ninter saxa\nrestitutus] subito\nRoma ⟦alta⟧"
        lines = self.read_poems(transcription)[0]["lines"]

        self.assertEqual(
            [(line["first"], line["last"]) for line in lines],
            [("A", None), (None, None), (None, "o"), ("R", None)],
        )

    def test_dots_questions_and_underdots_leave_unknown_edges(self) -> None:
        lines = self.read_poems(
            "…urbs alta\nRoma alta.\n?Roma alta\nRoma alta?\nO? domus\nurbs ?A\nV\u0323RBS ROMẠ"
        )[0]["lines"]

        self.assertEqual(
            [line["first"] for line in lines], [None, "R", None, "R", None, "u", None]
        )
        self.assertEqual(
            [line["last"] for line in lines], ["a", None, "a", None, "s", None, None]
        )

    def test_keeps_accents_and_ignores_selected_punctuation(self) -> None:
        original = "  “ Ἄλφα καὶ ω\u0342,” "
        line = self.read_poems(original)[0]["lines"][0]

        self.assertEqual(
            line,
            {"line": 1, "original": original, "first": "Ἄ", "last": "ω\u0342"},
        )

    def test_reports_invalid_input_without_partial_json(self) -> None:
        cases = (
            (b"\xff", "utf-8"),
            ("\n \n", "no verses"),
            ("Roma\nvil\x00la", "line 2 contains a control character"),
            (
                "Roma\u2028Domus",
                "line 1 contains a control character or line separator",
            ),
            ("Roma [alta\n\nDomus]", "bracket opened on line 1"),
            ("Roma [alta", "bracket opened on line 1"),
            ("Roma alta]", "line 1 has unexpected closing bracket"),
        )
        for transcription, message in cases:
            with self.subTest(transcription=transcription):
                result = self.run_verse_edges(transcription)

                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn(message, result.stderr)


if __name__ == "__main__":
    unittest.main()
