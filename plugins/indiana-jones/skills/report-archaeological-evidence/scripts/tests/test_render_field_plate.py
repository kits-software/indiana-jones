from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import render_field_plate as renderer


class FieldPlateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        job = json.loads((SCRIPTS.parent / "assets/field-plate-template.json").read_text())
        self.job_path = self.root / "job.json"
        y, x = np.indices((200, 240))
        grid = (102 - x * 0.1 - y * 0.2).astype("<f4")
        grid.tofile(self.root / "elevation.f32")
        Image.new("RGB", (960, 800), (48, 90, 81)).save(self.root / "ortho.png")
        for src in job["sources"].values():
            src.update(
                publicUseAuthorized=True,
                derivativeUseAuthorized=True,
                sha256=hashlib.sha256((self.root / src["file"]).read_bytes()).hexdigest(),
            )
        job["section"] = [[95, 96], [165, 96]]
        job["sources"]["comparison"] = {
            **job["sources"]["photo"],
            "role": "comparison",
            "file": "other.png",
        }
        Image.new("RGB", (960, 800), (145, 130, 92)).save(self.root / "other.png")
        job["sources"]["comparison"]["sha256"] = hashlib.sha256(
            (self.root / "other.png").read_bytes()
        ).hexdigest()
        self.job_path.write_text(json.dumps(job))
        self.output = self.root / "plate"

    def test_comparison_has_matching_metric_extent_and_unaltered_source(self):
        manifest = renderer.export(self.job_path, self.output)
        files = manifest["outputs"]
        self.assertEqual(len(files), 7)
        self.assertEqual(files[1]["frame"], files[2]["frame"])
        for record in files[3:]:
            self.assertEqual(record["frame"], files[3]["frame"])
        for record in files:
            path = self.output / record["file"]
            self.assertEqual(record["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual([], renderer.scan_path(path))
        with Image.open(self.output / "02-photo.jpg") as image:
            self.assertLessEqual(np.abs(np.asarray(image).astype(int) - [48, 90, 81]).max(), 2)
        self.assertEqual(manifest["profile"]["lengthM"], 70)
        self.assertAlmostEqual(manifest["profile"]["changeM"], -7, 4)
        self.assertEqual(json.loads((self.output / "manifest.json").read_text()), manifest)
        with self.assertRaises(ValueError):
            renderer.export(self.job_path, self.output)

    def test_public_failure_does_not_leave_partial_exports(self):
        scanner = patch.object(renderer, "scan_path", return_value=[{"code": "unsafe"}])
        with scanner, self.assertRaisesRegex(ValueError, "unsafe"):
            renderer.export(self.job_path, self.output)
        self.assertFalse(self.output.exists())

    def test_centres_and_box_mean_are_not_shifted(self):
        self.assertEqual(renderer.project((2, 3, 7, 8), (50, 50), (2, 3)), (5, 5))
        grid = np.zeros((19, 21), dtype=np.float32)
        grid[12, 7] = 1
        mean = renderer.smooth(grid, 2)
        expected = np.zeros_like(grid)
        expected[10:15, 5:10] = 1 / 25
        np.testing.assert_allclose(mean, expected)

    def test_flat_level_does_not_turn_into_contour_fill(self):
        grid = np.full((60, 60), 98, dtype=np.float32)
        mask = renderer.contours(grid, (120, 120), (0, 0, 60, 60), 1)
        self.assertIsNone(mask.getbbox())
        for interval in [0, float("nan"), -1]:
            with self.assertRaisesRegex(ValueError, "interval"):
                renderer.export(self.job_path, self.output, interval)
