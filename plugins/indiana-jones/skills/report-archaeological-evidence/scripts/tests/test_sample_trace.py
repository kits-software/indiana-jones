from __future__ import annotations

import copy
import csv
import hashlib
import json
import math
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from annotate_evidence import ManifestError
from plate_inputs import load_inputs
from sample_trace import _zip_same_length, export


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TraceSamplingTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.job_path = self.root / "job.json"
        self.photo_path = self.root / "test-photo.png"
        self.grid_path = self.root / "test-grid.f32"
        self.destination = self.root / "samples"
        self.grid = np.full((40, 40), 100.0)
        Image.new("RGB", (40, 40), (12, 21, 33)).save(self.photo_path)

    def stage(self, trace=None, pixel_m: float = 1) -> dict:
        self.grid_path.write_bytes(self.grid.astype("<f4").tobytes())
        source = {
            "provider": "Synthetic fixtures",
            "url": "https://example.test/fixture",
            "acquiredAt": "unknown",
            "license": "Synthetic test data",
            "credit": "Test suite",
            "derivativeUseAuthorized": True,
            "publicUseAuthorized": True,
            "crs": "EPSG:2180",
            "bounds": [370000, 520000, 370000 + 40 * pixel_m, 520000 + 40 * pixel_m],
            "size": [40, 40],
            "pixelM": pixel_m,
        }
        job = {
            "schemaVersion": "1.0",
            "disclosure": "public",
            "title": "Synthetic swath",
            "question": "Do offsets reproduce the fixture surface?",
            "observation": "Test-only input grid.",
            "alternative": "Test-only input grid.",
            "interpretation": "Test-only input grid.",
            "nextTest": "Compare with the analytic surface.",
            "focus": [20, 20],
            "radiusM": 10 * pixel_m,
            "trace": [[12.2, 20], [20, 20], [29.75, 20]] if trace is None else trace,
            "section": [[8, 8], [16, 16]],
            "sources": {
                "photo": {
                    **source,
                    "role": "orthophoto",
                    "file": self.photo_path.name,
                    "sha256": sha256(self.photo_path),
                },
                "terrain": {
                    **source,
                    "role": "terrain",
                    "verticalDatum": "Synthetic datum",
                    "file": self.grid_path.name,
                    "sha256": sha256(self.grid_path),
                },
            },
        }
        self.write_job(job)
        return job

    def write_job(self, job: dict) -> None:
        self.job_path.write_text(json.dumps(job), encoding="utf-8")

    def csv_rows(self) -> list[dict[str, str]]:
        with (self.destination / "stations.csv").open(
            encoding="utf-8", newline=""
        ) as handle:
            return list(csv.DictReader(handle))

    def test_cli_matches_analytic_bilinear_surface_at_every_offset(self) -> None:
        def surface(x, y):
            return 80 + x / 2 - y / 4 + x * y / 8

        y, x = np.indices(self.grid.shape)
        self.grid = surface(x, y)
        trace = [[13.25, 12.5], [18, 18.75], [22.6, 21.5]]
        cell_m = 2.5
        job = self.stage(trace, cell_m)
        script = Path(__file__).resolve().parents[1] / "sample_trace.py"
        result = subprocess.run(
            [
                sys.executable,
                str(script),
                "--job",
                str(self.job_path),
                "--out-dir",
                str(self.destination),
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

        svg = self.destination / "comparison.svg"
        root = ET.parse(svg).getroot()
        bars = root.findall(
            ".//{http://www.w3.org/2000/svg}g/{http://www.w3.org/2000/svg}rect"
        )
        rows = self.csv_rows()
        self.assertEqual(len(bars), len(rows))
        manifest_path = self.destination / "manifest.json"
        summary = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(summary["outputs"][1]["sha256"], sha256(svg))
        for bar, row in zip(bars, rows):
            self.assertEqual(bar.get("fill") == "#c5371c", row["hit"] == "1")
        self.assertEqual(summary["inputSha256"], sha256(self.job_path))
        self.assertEqual(
            summary["sources"]["terrain"]["sha256"], sha256(self.grid_path)
        )
        self.assertEqual(
            summary["outputs"][0]["sha256"], sha256(self.destination / "stations.csv")
        )
        self.assertEqual(
            summary["sources"]["terrain"]["verticalDatum"], "Synthetic datum"
        )
        self.assertEqual(summary["sampling"]["minimumDropM"], 0.2)
        self.assertEqual(summary["sampling"]["offsetsM"], list(range(-6, 7)))
        self.assertNotIn(str(self.root), manifest_path.read_text(encoding="utf-8"))
        self.assertNotIn(
            job["sources"]["terrain"]["file"], summary["sources"]["terrain"].values()
        )

        self.assertEqual(len(rows), sum(arm["stationCount"] for arm in summary["arms"]))
        for number, end_index in ((1, 0), (2, 2)):
            arm = summary["arms"][number - 1]
            self.assertEqual(
                (arm["arm"], arm["originTraceIndex"], arm["endTraceIndex"]),
                (number, 1, end_index),
            )
            bend, endpoint = trace[1], trace[end_index]
            length = math.dist(bend, endpoint) * cell_m
            bearing = math.atan2(endpoint[1] - bend[1], endpoint[0] - bend[0])
            self.assertEqual(arm["lengthM"], length)
            distances = list(range(math.floor(length) + 1))
            self.assertEqual(arm["series"]["stationM"], distances)
            arm_rows = [row for row in rows if int(row["arm"]) == number]
            self.assertEqual([int(row["station_m"]) for row in arm_rows], distances)
            for distance, row in zip(distances, arm_rows):
                centre = [
                    bend[i] + distance / length * (endpoint[i] - bend[i])
                    for i in (0, 1)
                ]
                self.assertAlmostEqual(float(row["x_cell"]), centre[0], places=12)
                self.assertAlmostEqual(float(row["y_cell"]), centre[1], places=12)
                for offset in range(-6, 7):
                    xx = centre[0] + offset / cell_m * math.cos(bearing + math.pi / 2)
                    yy = centre[1] + offset / cell_m * math.sin(bearing + math.pi / 2)
                    self.assertAlmostEqual(
                        float(row[f"height_m_at_{offset:+d}m"]),
                        surface(xx, yy),
                        places=11,
                    )

    def test_paired_series_reject_mismatched_lengths_before_iteration(self) -> None:
        for first, second in (([1], []), ([], [1])):
            with self.subTest(first=first, second=second):
                with self.assertRaisesRegex(ValueError, "must have the same length"):
                    _zip_same_length(first, second)

    def test_interior_and_two_flank_rule_with_interval_spans(self) -> None:
        self.grid[21, [18, 19, 20, 21, 23, 24, 25, 27, 28]] = 99.75
        self.grid[24, 22] = 99.75  # Only the +4 m window edge is low.
        self.grid[[16, 21], 26] = 99.75  # The -4 m edge ties with an interior minimum.
        self.grid[[17, 24], 17] = 99.75  # The -4 m edge ties on the reversed arm.
        self.grid[[16, 21], 16] = (
            99.75  # The +4 m edge ties, but sorts after the interior.
        )
        self.grid[21, 14] = 99.78125  # The default accepts this, but 0.25 m does not.
        self.grid[25, 27] = 99.5  # A lower +5 m sample is outside the minimum window.
        self.grid[26, 28] = 99.875  # One flank is only 0.125 m above the minimum.
        self.grid[[18, 22], 29] = 99.75  # An interior tie still qualifies.
        self.stage()

        summary = export(self.job_path, self.destination, 0.25)
        first, second = summary["arms"]
        self.assertEqual(summary["sampling"]["minimumDropM"], 0.25)
        self.assertEqual(first["hitCount"], 3)
        self.assertEqual(first["longestRunM"], 2)
        self.assertEqual(first["series"]["minimumOffsetM"][0], -1)
        self.assertEqual(first["series"]["minimumOffsetM"][4], -1)
        self.assertFalse(first["series"]["hit"][4])
        self.assertEqual(second["hitCount"], 7)
        self.assertEqual(second["longestRunM"], 2)
        self.assertEqual(
            second["hitRuns"],
            [
                {
                    "firstStationM": 0,
                    "lastStationM": 1,
                    "lengthM": 1,
                    "stationCount": 2,
                },
                {
                    "firstStationM": 3,
                    "lastStationM": 5,
                    "lengthM": 2,
                    "stationCount": 3,
                },
                {
                    "firstStationM": 7,
                    "lastStationM": 7,
                    "lengthM": 0,
                    "stationCount": 1,
                },
                {
                    "firstStationM": 9,
                    "lastStationM": 9,
                    "lengthM": 0,
                    "stationCount": 1,
                },
            ],
        )
        series = second["series"]
        self.assertEqual(series["minimumOffsetM"][2], 4)
        self.assertEqual(series["minimumOffsetM"][6], -4)
        self.assertEqual(series["minimumOffsetM"][9], -2)
        self.assertEqual(series["clearanceM"][8], 0.125)
        rows = [row for row in self.csv_rows() if row["arm"] == "2"]
        self.assertEqual([bool(int(row["hit"])) for row in rows], series["hit"])
        row = rows[8]
        self.assertEqual(float(row["minus_flank_height_m"]), 100.0)
        self.assertEqual(float(row["plus_flank_height_m"]), 99.875)
        self.assertEqual(float(row["minimum_height_m"]), 99.75)
        self.assertEqual(float(row["clearance_m"]), 0.125)
        default = export(self.job_path, self.root / "default-threshold")
        self.assertTrue(default["arms"][0]["series"]["hit"][6])
        self.assertFalse(first["series"]["hit"][6])
        self.assertEqual(series["minimumHeightM"][7], 99.75)
        stricter = export(self.job_path, self.root / "strict", 0.250000001)
        self.assertTrue(
            all(arm["hitCount"] == 0 and not arm["hitRuns"] for arm in stricter["arms"])
        )

    def test_exact_grid_edges_are_valid_but_one_missing_flank_fails_entire_run(
        self,
    ) -> None:
        y, x = np.indices(self.grid.shape)
        self.grid = 2 * y + x
        self.stage([[4, 6], [12, 6], [39, 6]])
        export(self.job_path, self.destination)
        last = self.csv_rows()[-1]
        self.assertEqual(float(last["x_cell"]), 39)
        self.assertEqual(float(last["height_m_at_-6m"]), 39)
        self.assertEqual(float(last["height_m_at_+6m"]), 63)

        self.stage([[4, 6], [12, 6], [18, 1]])
        failed = self.root / "truncated-swath"
        with self.assertRaisesRegex(
            ManifestError, r"Arm 2, station [1-9] m, offset .*full swath"
        ):
            export(self.job_path, failed)
        self.assertFalse(failed.exists())

    def test_uses_public_rights_hash_and_registration_gates(self) -> None:
        original = self.stage()
        for source, field, value, message in (
            ("terrain", "derivativeUseAuthorized", False, "derivativeUseAuthorized"),
            ("photo", "publicUseAuthorized", False, "publicUseAuthorized"),
            ("terrain", "sha256", "0" * 64, "sources.terrain.sha256"),
            ("photo", "sha256", "0" * 64, "sources.photo.sha256"),
            (
                "photo",
                "bounds",
                [370001, 520000, 370041, 520040],
                "same CRS and bounds",
            ),
        ):
            with self.subTest(field=field, source=source):
                job = copy.deepcopy(original)
                job["sources"][source][field] = value
                self.write_job(job)
                with self.assertRaisesRegex(ManifestError, message):
                    export(self.job_path, self.destination)
                self.assertFalse(self.destination.exists())

        self.grid[0, 0] = math.nan
        self.stage()
        with self.assertRaisesRegex(ManifestError, "finite elevations"):
            export(self.job_path, self.destination)
        self.assertFalse(self.destination.exists())

    def test_rejects_unsupported_shape_threshold_and_unbounded_station_count(
        self,
    ) -> None:
        self.stage([[12, 20], [20, 20]])
        with self.assertRaisesRegex(ManifestError, "exactly three trace points"):
            export(self.job_path, self.destination)
        self.stage(pixel_m=100_000)
        with self.assertRaisesRegex(ManifestError, "station export limit"):
            export(self.job_path, self.destination)
        self.stage()
        for threshold in (0, -0.5, math.nan, math.inf, True):
            with (
                self.subTest(threshold=threshold),
                self.assertRaisesRegex(ManifestError, "positive finite"),
            ):
                export(self.job_path, self.destination, threshold)
        self.assertFalse(self.destination.exists())

    def test_does_not_replace_a_previous_export(self) -> None:
        self.stage()
        export(self.job_path, self.destination)
        original_hash = sha256(self.destination / "manifest.json")
        with self.assertRaisesRegex(ManifestError, "new output directory"):
            export(self.job_path, self.destination, 0.5)
        self.assertEqual(sha256(self.destination / "manifest.json"), original_hash)

    def test_does_not_publish_when_the_job_changes_during_loading(self) -> None:
        job = self.stage()

        def load_then_update(path):
            snapshot = load_inputs(path)
            self.write_job({**job, "title": "Something else"})
            return snapshot

        with (
            patch("sample_trace.load_inputs", side_effect=load_then_update),
            self.assertRaisesRegex(ManifestError, "Job changed during loading"),
        ):
            export(self.job_path, self.destination)
        self.assertFalse(self.destination.exists())


if __name__ == "__main__":
    unittest.main()
