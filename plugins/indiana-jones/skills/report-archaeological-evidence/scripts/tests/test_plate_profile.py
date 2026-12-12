from __future__ import annotations

import json
import math
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from plate_profile import plot, profile


class ProfileTests(unittest.TestCase):
    def test_fractional_diagonal_against_exact_bilinear_surface(self) -> None:
        y, x = np.indices((8, 9))
        grid = 101 + 2 * x - 5 * y + x * y / 2
        a = (1.25, 2.75)
        b = (6.75, 4.0)
        pixel_m = 2.3
        series = profile(grid, [a, b], pixel_m)
        length = math.hypot(b[0] - a[0], b[1] - a[1]) * pixel_m
        self.assertEqual(series["lengthM"], length)
        self.assertEqual(series["distanceM"][0], 0)
        self.assertEqual(series["distanceM"][-1], length)
        self.assertLessEqual(max(np.diff(series["distanceM"])), pixel_m / 2)

        fraction = np.asarray(series["distanceM"]) / length
        x = a[0] + fraction * (b[0] - a[0])
        y = a[1] + fraction * (b[1] - a[1])
        expected = 101 + 2 * x - 5 * y + x * y / 2
        np.testing.assert_allclose(series["heightM"], expected, rtol=0, atol=1e-12)
        self.assertEqual(series["heightM"][0], expected[0])
        self.assertEqual(series["heightM"][-1], expected[-1])
        self.assertEqual(series["changeM"], expected[-1] - expected[0])
        self.assertEqual(json.loads(json.dumps(series, allow_nan=False)), series)

        reversed_series = profile(grid, [b, a], pixel_m)
        self.assertEqual(reversed_series["lengthM"], length)
        self.assertEqual(reversed_series["changeM"], -series["changeM"])
        np.testing.assert_allclose(reversed_series["heightM"], expected[::-1], rtol=0, atol=1e-12)

    def test_exact_grid_edge_does_not_read_no_data_neighbors(self) -> None:
        grid = np.array([[np.nan, np.nan, np.nan], [1, 21, 2]])
        series = profile(grid, [[0, 1], [2, 1]], 1)
        self.assertEqual(series["heightM"], [1, 11, 21, 11.5, 2])
        self.assertEqual(series["changeM"], 1)
        with self.assertRaisesRegex(ValueError, "no-data"):
            profile(grid, [[0, 0.9], [2, 1]], 1)

    def test_a_section_shorter_than_one_cell_still_includes_both_endpoints(self) -> None:
        grid = np.array([[10, 14]])
        self.assertEqual(
            profile(grid, [[0.125, 0], [0.25, 0]], 2),
            {
                "lengthM": 0.25,
                "distanceM": [0, 0.25],
                "heightM": [10.5, 11],
                "changeM": 0.5,
            },
        )

    def test_invalid_measurement_inputs_fail_before_sampling(self) -> None:
        grid = np.ones((3, 5))
        for section in (
            [[0, 0], [0, 0]],
            [[0, 0], [1, 4]],
            [[-0.1, 1], [0, 0]],
            [[0, 0], [np.nan, 0]],
            [[0, 0]],
        ):
            with self.subTest(section=section), self.assertRaises(ValueError):
                profile(grid, section, 1)
        for pixel_m in (0, -1, float("inf"), float("nan"), True):
            with self.subTest(pixel_m=pixel_m), self.assertRaises(ValueError):
                profile(grid, [[0, 0], [1, 0]], pixel_m)

    def test_dimensions_and_label_bounds_for_flat_and_varied_profiles(self) -> None:
        original_text = ImageDraw.ImageDraw.text
        for samples, pixel_m, size in (
            ([[82.75, 82.75]], 0.125, (900, 280)),
            ([[82.75, 82.75]], 120.025, (1832, 350)),
            ([[-12032, 0, 8848, 8846]], 355.25, (900, 500)),
        ):
            seen = []

            def measure(draw, xy, text, *args, seen=seen, **kwargs):
                # Ignore the separately rotated y-axis label mask.
                if draw.mode == "RGB":
                    seen.append((text, draw.textbbox(xy, text, font=kwargs["font"])))
                return original_text(draw, xy, text, *args, **kwargs)

            with (
                self.subTest(size=size, samples=samples),
                patch.object(ImageDraw.ImageDraw, "text", measure),
            ):
                series = profile(np.array(samples), [[0, 0], [len(samples[0]) - 1, 0]], pixel_m)
                image = plot(series, *size)
                self.assertEqual((image.mode, image.size), ("RGB", size))
                self.assertEqual(image.getpixel((0, 0)), (247, 245, 238))
                labels = {label for label, _ in seen}
                self.assertTrue({"A", "B", "Horizontal distance from A (m)"} <= labels)
                self.assertTrue(any(label.startswith("Vertical scale: ~") for label in labels))
                bounds = [box for _, box in seen]
                for index, (left, top, right, bottom) in enumerate(bounds):
                    self.assertTrue(0 <= left < right <= 2 * size[0])
                    self.assertTrue(0 <= top < bottom <= 2 * size[1])
                    for x0, y0, x1, y1 in bounds[index + 1 :]:
                        self.assertTrue(right <= x0 or x1 <= left or bottom <= y0 or y1 <= top)

    def test_plot_rejects_mismatched_distance_and_elevation_samples(self) -> None:
        series = profile(np.ones((2, 2)), [[0, 0], [1, 1]], 1)
        series["distanceM"].pop()
        with self.assertRaisesRegex(ValueError, "ordered samples"):
            plot(series, 900, 280)


if __name__ == "__main__":
    unittest.main()
