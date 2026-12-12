from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image, PngImagePlugin

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from annotate_evidence import ManifestError
from plate_inputs import load_inputs


class PlateInputTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.directory = self.root / "job"
        (self.directory / "inputs").mkdir(parents=True)
        self.job_path = self.directory / "plate.json"
        self.photo_path = self.directory / "inputs" / "photo.png"
        self.terrain_path = self.directory / "inputs" / "elevation.f32"
        self.comparison_path = self.directory / "inputs" / "comparison.jpg"
        self.pixel = (46, 112, 90)
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("SourceFile", str(self.root / "private-cache"))
        Image.new("RGB", (64, 48), self.pixel).save(self.photo_path, pnginfo=metadata)
        Image.new("RGB", (32, 24), self.pixel).save(self.comparison_path)
        self.grid = (534 + np.arange(24 * 32, dtype=np.float32) / 32).reshape(24, 32)
        self.grid[0, 0] = -500
        self.grid[-1, -1] = 9000
        self.terrain_path.write_bytes(self.grid.astype("<f4").tobytes())
        photo = self.source(self.photo_path, "orthophoto", [64, 48], 0.5)
        terrain = self.source(self.terrain_path, "terrain", [32, 24], 1)
        terrain["verticalDatum"] = "Test vertical datum"
        self.job = {
            "schemaVersion": "1.0",
            "disclosure": "public",
            "title": "Reading the low bank",
            "question": "Does the tone follow the bank crest?",
            "observation": "A narrow arc crosses the visible rise.",
            "alternative": "The arc could follow a field boundary.",
            "interpretation": "The relief is compatible with several processes.",
            "nextTest": "Compare a dated independent survey.",
            "focus": [15.5, 11.5],
            "radiusM": 7.25,
            "trace": [[2.25, 4], [12, 12], [20.5, 9.5]],
            "section": [[12.5, 7], [12.5, 18]],
            "sources": {"photo": photo, "terrain": terrain},
        }

    def source(self, path: Path, role: str, size: list[int], pixel_m: float) -> dict:
        return {
            "file": path.relative_to(self.directory).as_posix(),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "provider": "Test mapping agency",
            "url": "https://example.test/exports?product=orthophoto&year=2020",
            "acquiredAt": "2020-02-29",
            "license": "Open test licence",
            "credit": "Test mapping agency",
            "derivativeUseAuthorized": True,
            "publicUseAuthorized": True,
            "role": role,
            "crs": "EPSG:2180",
            "bounds": [370000, 520000, 370032, 520024],
            "size": size,
            "pixelM": pixel_m,
        }

    def load(self, job: dict):
        self.job_path.write_text(json.dumps(job), encoding="utf-8")
        return load_inputs(self.job_path)

    def invalid(self, job: dict, message: str) -> None:
        with self.assertRaisesRegex(ManifestError, message) as caught:
            self.load(job)
        self.assertNotIn(str(self.root), str(caught.exception))
        self.assertIsNone(caught.exception.__cause__)

    def invalid_source(self, key: str, field: str, value, message: str) -> None:
        job = copy.deepcopy(self.job)
        job["sources"][key][field] = value
        self.invalid(job, message)

    def bind_file(self, key: str, path: Path) -> None:
        self.job["sources"][key]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()

    def test_registered_mixed_resolution_sources_return_detached_pixels(self) -> None:
        loaded, image, grid, comparison = self.load(self.job)
        self.assertEqual(self.job, loaded)
        self.assertIsNone(comparison)
        self.assertEqual(
            ("RGB", (64, 48), self.pixel, {}),
            (image.mode, image.size, image.getpixel((1, 1)), image.info),
        )
        self.assertEqual(np.float32, grid.dtype)
        self.assertEqual((24, 32), grid.shape)
        np.testing.assert_array_equal(self.grid, grid)

    def test_optional_jpeg_comparison_accepts_unknown_date_and_separate_resolution(self) -> None:
        source = self.source(self.comparison_path, "comparison", [32, 24], 1)
        source["acquiredAt"] = "unknown"
        source["sha256"] = source["sha256"].upper()
        self.job["sources"]["comparison"] = source
        _, _, _, comparison = self.load(self.job)
        self.assertIsNotNone(comparison)
        self.assertEqual(("RGB", (32, 24)), (comparison.mode, comparison.size))
        self.assertTrue(
            all(abs(a - b) <= 2 for a, b in zip(self.pixel, comparison.getpixel((1, 1))))
        )
        self.invalid_source("comparison", "role", "orthophoto", "comparison.role")
        self.invalid_source(
            "comparison", "bounds", [370001, 520000, 370033, 520024], "same CRS and bounds"
        )

    def test_strict_schema_public_disclosure_and_caption_lengths(self) -> None:
        for field, value, reason in (
            ("schemaVersion", "2.0", "schemaVersion"),
            ("disclosure", "restricted", "disclosure"),
            ("title", "x" * 81, "80 characters"),
            ("observation", "x" * 361, "360 characters"),
            ("alternative", " ", "alternative must be non-empty"),
            ("sources", [], "sources must be an object"),
            (str(self.root / "private-extra-field"), True, "unsupported fields"),
        ):
            with self.subTest(field=field if not field.startswith("/") else "extra field"):
                self.invalid({**self.job, field: value}, reason)
        self.job.pop("nextTest")
        self.invalid(self.job, "missing: nextTest")

    def test_job_io_errors_and_duplicate_keys_do_not_disclose_path(self) -> None:
        for raw, reason in (
            (b"\xff", "UTF-8 JSON"),
            (b'{"/private/key": true, "/private/key": false}', "duplicate field"),
            (b'{"radiusM": NaN}', "non-finite number"),
            (b" " * (1024 * 1024 + 1), "exceeds 1 MiB"),
        ):
            with self.subTest(reason=reason):
                self.job_path.write_bytes(raw)
                with self.assertRaisesRegex(ManifestError, reason) as caught:
                    load_inputs(self.job_path)
                self.assertNotIn("/private/", str(caught.exception))
                self.assertNotIn(str(self.root), str(caught.exception))
        with self.assertRaisesRegex(ManifestError, "regular file") as caught:
            load_inputs(self.directory / "private-missing.json")
        self.assertNotIn("private-missing", str(caught.exception))

    def test_source_roles_exact_fields_explicit_permissions_and_dates(self) -> None:
        for key, field, value in (
            ("terrain", "verticalDatum", ""),
            ("photo", "verticalDatum", "Unknown"),
            ("photo", "role", "terrain"),
            ("photo", "credit", 1),
            ("photo", "license", "  "),
            ("photo", "provider", []),
            ("photo", "derivativeUseAuthorized", 1),
            ("terrain", "publicUseAuthorized", False),
            ("photo", "acquiredAt", "2026-02-29"),
            ("photo", "acquiredAt", "2020-02-29T01:00:00Z"),
        ):
            with self.subTest(key=key, field=field):
                reason = (
                    "unsupported fields" if key == "photo" and field == "verticalDatum" else field
                )
                self.invalid_source(key, field, value, reason)
        del self.job["sources"]["terrain"]["verticalDatum"]
        self.invalid(self.job, "missing: verticalDatum")

    def test_invalid_nonpublic_and_signed_source_locators(self) -> None:
        for url in (
            "http://example.test/item",
            "file:///private/place",
            "/private/place",
            "https://user:pw@example.test/item",
            "https://@example.test/item",
            "https://localhost./item",
            "https://server.internal./item",
            "https://127.0.0.1/item",
            "https://[::1]/item",
            "https://100.64.0.1/item",
            "https://127.1/item",
            "https://0x7f000001/item",
            "https://[nope]/item",
            "https://example.test/item#private",
            "https://example.test:70000/item",
            "https://example.test/item?%74oken=secret",
            "https://example.test/item?signature=",
            "https://example.test/item?X-Amz-Credential=token",
            "https://example.test/item?X-Goog-Signature=token",
        ):
            with self.subTest(locator_case=url.split(":", 1)[0]):
                self.invalid_source("photo", "url", url, "public, unsigned HTTPS")
        for url in (
            "https://earth.google.com/",
            "https://maps.google.pl./",
            "https://maps.app.goo.gl/path",
            "https://streetviewpixels-pa.googleapis.com/",
            "https://www.google。com/maps",
        ):
            self.invalid_source("photo", "url", url, "Google imagery or Street View")
        for provider in ("Google Maps", "Street View", "StreetView", "STREET-VIEW"):
            self.invalid_source("photo", "provider", provider, "Google imagery or Street View")

    def test_relative_paths_cannot_traverse_or_escape_symlinks(self) -> None:
        outside = self.root / "outside.png"
        outside.write_bytes(self.photo_path.read_bytes())
        (self.directory / "external.png").symlink_to(outside)
        (self.directory / "local.png").symlink_to("inputs/photo.png")
        for path in (
            str(outside),
            "../outside.png",
            "inputs/../inputs/photo.png",
            "external.png",
            "missing.png",
            "inputs",
            "~/test.png",
            "C:/outside.png",
            "..\\outside.png",
            "inputs/photo.png\0",
        ):
            self.invalid_source("photo", "file", path, "regular file within the job directory")
        self.job["sources"]["photo"]["file"] = "local.png"
        self.assertEqual(self.pixel, self.load(self.job)[1].getpixel((0, 0)))

    def test_geometry_rejects_mismatched_crs_and_raster_support(self) -> None:
        for field, value, reason in (
            ("crs", "EPSG:4326", "crs"),
            ("crs", "EPSG:3857", "Mercator basemap"),
            ("crs", "EPSG:32634", "same CRS and bounds"),
            ("size", [64, 48.0], "size"),
            ("size", [15, 48], "16 to 8192"),
            ("size", [8193, 48], "16 to 8192"),
            ("size", [5000, 5000], "20 million pixels"),
            ("bounds", [370000, 520024, 370032, 520000], "north-up"),
            ("bounds", [370000, 520000, 370033, 520024], "square pixels"),
            ("bounds", [370001, 520000, 370033, 520024], "same CRS and bounds"),
            ("bounds", [True, 520000, 370032, 520024], "finite number"),
            ("pixelM", 0, "square pixels"),
            ("pixelM", True, "finite number"),
            ("pixelM", 0.50001, "square pixels"),
        ):
            with self.subTest(field=field, value=value):
                self.invalid_source("photo", field, value, reason)

    def test_offline_recognizes_known_metre_crs_and_fails_closed_for_unknown_codes(self) -> None:
        with patch.dict(sys.modules, {"pyproj": None}):
            for crs in ("EPSG:27700", "EPSG:25828", "EPSG:25837", "EPSG:32601", "EPSG:32760"):
                for source in self.job["sources"].values():
                    source["crs"] = crs
                self.assertEqual(crs, self.load(self.job)[0]["sources"]["terrain"]["crs"])
            self.invalid_source("photo", "crs", "EPSG:3035", "could not be verified")
            self.invalid_source("photo", "crs", "EPSG:25838", "could not be verified")

    @unittest.skipUnless(
        importlib.util.find_spec("pyproj") is not None, "Optional pyproj is not installed"
    )
    def test_optional_pyproj_checks_actual_dimensions_and_units(self) -> None:
        for source in self.job["sources"].values():
            source["crs"] = "EPSG:3035"
        self.load(self.job)
        for crs in ("EPSG:4326", "EPSG:4978", "EPSG:2263"):
            self.invalid_source("photo", "crs", crs, "two-dimensional projected metre CRS")

    def test_focus_trace_and_section_validation(self) -> None:
        for field, value, reason in (
            ("focus", [31.01, 11.5], "pixel-centre domain"),
            ("focus", [False, 11.5], "finite number"),
            ("radiusM", 0, "must be positive"),
            ("radiusM", 12.01, "half the smaller map span"),
            ("focus", [0, 0], "lens must fit"),
            ("trace", [[0, 0]], "2 to 1000"),
            ("trace", [[0, 0]] * 1001, "2 to 1000"),
            ("trace", [[0, 0], [1, 1], [1.0, 1.0]], "consecutive duplicate"),
            ("trace", [[0, 0], [0, -0.25]], "pixel-centre domain"),
            ("section", [[1, 1], [2, 2], [3, 3]], "exactly two points"),
            ("section", [[1, 1], [4.999, 1]], "at least four terrain cells"),
            ("section", [[1, 1], [1, 24]], "pixel-centre domain"),
        ):
            with self.subTest(field=field, reason=reason):
                self.invalid({**self.job, field: value}, reason)
        self.job["radiusM"] = 12
        self.load(self.job)
        self.job.update(
            focus=[0, 0], radiusM=0.5, section=[[0, 0], [4, 0]], trace=[[0, 0], [31, 23]] * 500
        )
        self.load(self.job)
        self.invalid({**self.job, "radiusM": 0.500001}, "lens must fit")

    def test_hash_shape_mode_and_decoder_checks_are_independent(self) -> None:
        self.invalid_source("photo", "sha256", "0" * 63, "hexadecimal digest")
        self.invalid_source("photo", "sha256", "0" * 64, "does not match the source bytes")
        self.invalid_source("terrain", "sha256", "0" * 64, "does not match the source bytes")
        for mode, size, file_format, reason in (
            ("RGB", (63, 48), "PNG", "north-up RGB image matching size"),
            ("L", (64, 48), "PNG", "north-up RGB image matching size"),
            ("RGBA", (64, 48), "PNG", "north-up RGB image matching size"),
            ("RGB", (64, 48), "TIFF", "decoded as PNG or JPEG"),
        ):
            Image.new(mode, size).save(self.photo_path, format=file_format)
            self.bind_file("photo", self.photo_path)
            self.invalid(self.job, reason)
        exif = Image.Exif()
        exif[274] = 6
        Image.new("RGB", (64, 48)).save(self.photo_path, format="JPEG", exif=exif)
        self.bind_file("photo", self.photo_path)
        self.invalid(self.job, "north-up RGB image matching size")
        self.photo_path.write_bytes(b"not a PNG or JPEG")
        self.bind_file("photo", self.photo_path)
        self.invalid(self.job, "decoded as PNG or JPEG")

    def test_raw_terrain_requires_exact_length_finite_elevations_and_no_sentinel(self) -> None:
        data = self.terrain_path.read_bytes()
        for damaged in (data[:-1], data + b"\x00", data + b"\x00\x00\x00\x00"):
            self.terrain_path.write_bytes(damaged)
            self.bind_file("terrain", self.terrain_path)
            self.invalid(self.job, "must contain exactly")
        for sample in (float("nan"), float("inf"), -float("inf"), -9999, -500.5, 9000.5):
            with self.subTest(sample=sample):
                grid = self.grid.copy()
                grid[6, 9] = sample
                self.terrain_path.write_bytes(grid.astype("<f4").tobytes())
                self.bind_file("terrain", self.terrain_path)
                self.invalid(self.job, "finite elevations from -500 to 9000 metres")


if __name__ == "__main__":
    unittest.main()
