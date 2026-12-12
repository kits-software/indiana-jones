"""Sample raw terrain across both arms of a three-point public field-plate trace."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import tempfile
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from annotate_evidence import ManifestError, sha256_file
from plate_inputs import load_inputs
from trace_figure import draw_log
from validate_public_report import scan_path

DEFAULT_MIN_DROP_M = 0.20
FLANK_M = 6
WINDOW_M = 4
OFFSETS_M = tuple(range(-FLANK_M, FLANK_M + 1))
WINDOW = slice(FLANK_M - WINDOW_M, FLANK_M + WINDOW_M + 1)
# At most seven series values and half a run record per station must fit the
# public manifest scanner's 100,000-node limit.
MAX_STATIONS = 10_000
CSV_NAME = "stations.csv"
MANIFEST_NAME = "manifest.json"
CSV_FIELDS = (
    "arm",
    "station_m",
    "x_cell",
    "y_cell",
    "minimum_offset_m",
    "minimum_height_m",
    "minus_flank_height_m",
    "plus_flank_height_m",
    "clearance_m",
    "hit",
    *(f"height_m_at_{offset:+d}m" for offset in OFFSETS_M),
)


def _job_sha256(path: Path) -> str:
    # Mirror the loader's 1 MiB limit before hashing an unvalidated job.
    limit = 1024 * 1024
    try:
        if not path.is_file():
            raise ManifestError("Job must be a regular file")
        with path.open("rb") as handle:
            data = handle.read(limit + 1)
    except OSError:
        raise ManifestError("Cannot read the job file") from None
    if len(data) > limit:
        raise ManifestError("Job JSON exceeds 1 MiB")
    return hashlib.sha256(data).hexdigest()


def _bilinear(grid: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    left = np.floor(x).astype(np.intp)
    top = np.floor(y).astype(np.intp)
    # Only an exact sample on the last cell centre has a missing next neighbour.
    right = np.minimum(left + 1, grid.shape[1] - 1)
    bottom = np.minimum(top + 1, grid.shape[0] - 1)
    dx, dy = x - left, y - top
    upper, lower = grid[top, left].astype(float), grid[bottom, left].astype(float)
    upper += (grid[top, right] - upper) * dx
    lower += (grid[bottom, right] - lower) * dx
    return upper + (lower - upper) * dy


def _zip_same_length(first: Sequence, *others: Sequence) -> zip:
    """Reject length drift before iterating so no rows can be dropped silently."""
    if any(len(other) != len(first) for other in others):
        raise ValueError("Paired series must have the same length")
    return zip(first, *others)


def _hit_runs(hit: np.ndarray) -> list[dict[str, int]]:
    padded = np.concatenate(([False], hit, [False])).astype(np.int8)
    transitions = np.diff(padded)
    starts = np.flatnonzero(transitions == 1).tolist()
    ends = (np.flatnonzero(transitions == -1) - 1).tolist()
    return [
        {
            "firstStationM": first,
            "lastStationM": last,
            "lengthM": last - first,
            "stationCount": last - first + 1,
        }
        for first, last in _zip_same_length(starts, ends)
    ]


def _sample_arm(writer, grid, trace, pixel_m, number, length_m, min_drop_m):
    end_index = (0, 2)[number - 1]
    direction = trace[end_index] - trace[1]
    tangent = direction / math.hypot(*direction)
    normal = np.array([-tangent[1], tangent[0]])
    station = np.arange(math.floor(length_m) + 1)
    centres = trace[1] + (station[:, None] / pixel_m) * tangent
    cross = (np.asarray(OFFSETS_M)[:, None] / pixel_m) * normal
    x, y = (centres[:, None, :] + cross).transpose(2, 0, 1)
    outside = (x < 0) | (y < 0) | (x > grid.shape[1] - 1) | (y > grid.shape[0] - 1)
    if outside.any():
        i, j = np.unravel_index(outside.argmax(), outside.shape)
        raise ManifestError(
            f"Arm {number}, station {station[i]} m, offset {OFFSETS_M[j]:+d} m is outside "
            "the terrain cell-centre domain; the full swath is required"
        )

    heights = _bilinear(grid, x, y)
    window = heights[:, WINDOW]
    index = np.argmin(window, axis=1)
    minimum = window[station, index]
    negative, positive = heights[:, 0], heights[:, -1]
    clearance = np.minimum(negative, positive) - minimum
    # Avoid an arbitrary tie at either window edge becoming an interior hit.
    interior = (minimum < window[:, 0]) & (minimum < window[:, -1])
    hit = interior & (clearance >= min_drop_m)
    series = {
        "stationM": station.tolist(),
        "minimumOffsetM": (index - WINDOW_M).tolist(),
        "minimumHeightM": minimum.tolist(),
        "minusFlankHeightM": negative.tolist(),
        "plusFlankHeightM": positive.tolist(),
        "clearanceM": clearance.tolist(),
        "hit": hit.tolist(),
    }
    rows = _zip_same_length(
        series["stationM"],
        centres.tolist(),
        series["minimumOffsetM"],
        series["minimumHeightM"],
        series["minusFlankHeightM"],
        series["plusFlankHeightM"],
        series["clearanceM"],
        series["hit"],
        heights.tolist(),
    )
    writer.writerows(
        (
            number,
            distance,
            *centre,
            offset,
            z,
            z_negative,
            z_positive,
            drop,
            int(passes),
            *raw,
        )
        for distance, centre, offset, z, z_negative, z_positive, drop, passes, raw in rows
    )
    runs = _hit_runs(hit)
    return {
        "arm": number,
        "originTraceIndex": 1,
        "endTraceIndex": end_index,
        "lengthM": length_m,
        "stationCount": len(station),
        "hitCount": int(hit.sum()),
        "longestRunM": max((run["lengthM"] for run in runs), default=0),
        "hitRuns": runs,
        "series": series,
    }


def export(
    job_path: Path, destination: Path, min_drop_m: float = DEFAULT_MIN_DROP_M
) -> dict:
    """Export a measured, comparable pair of charts and their source samples."""
    if isinstance(min_drop_m, bool) or not math.isfinite(min_drop_m) or min_drop_m <= 0:
        raise ManifestError("Minimum drop must be a positive finite distance in metres")
    if destination.exists() or destination.is_symlink():
        raise ManifestError("Select a new output directory")

    job_hash = _job_sha256(job_path)
    job, photo, grid, comparison = load_inputs(job_path)
    del photo, comparison
    if _job_sha256(job_path) != job_hash:
        raise ManifestError("Job changed during loading")
    if len(job["trace"]) != 3:
        raise ManifestError(
            "Sampling requires exactly three trace points: end, bend, end"
        )

    trace = np.asarray(job["trace"], dtype=float)
    pixel_m = float(job["sources"]["terrain"]["pixelM"])
    lengths = [math.dist(trace[1], trace[end]) * pixel_m for end in (0, 2)]
    if not all(math.isfinite(length) and length > 0 for length in lengths):
        raise ManifestError("Trace arms must have positive finite length in metres")
    if sum(math.floor(length) + 1 for length in lengths) > MAX_STATIONS:
        raise ManifestError(
            f"The two arms exceed the {MAX_STATIONS:,}-station export limit"
        )
    if not math.isfinite(FLANK_M / pixel_m):
        raise ManifestError(
            "The full swath cannot fit on the terrain grid at this pixel size"
        )

    destination.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as stage:
        folder = Path(stage)
        csv_path = folder / CSV_NAME
        with csv_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(CSV_FIELDS)
            arms = [
                _sample_arm(writer, grid, trace, pixel_m, number, length, min_drop_m)
                for number, length in enumerate(lengths, start=1)
            ]
        figure = folder / "comparison.svg"
        figure.write_text(draw_log(job, arms, min_drop_m), encoding="utf-8")
        manifest = {
            "schemaVersion": "1.0",
            "disclosure": "public",
            "sensitivity": "public",
            "inputSha256": job_hash,
            "sources": {
                key: {k: v for k, v in source.items() if k != "file"}
                for key, source in job["sources"].items()
            },
            "traceCell": job["trace"],
            "sampling": {
                "elevationSource": "terrain",
                "interpolation": "Bilinear on the raw elevation grid; no smoothing.",
                "direction": "Arm 1 runs from trace[1] to trace[0]; arm 2 from trace[1] to trace[2].",
                "coordinateConvention": "Terrain cell centres, x east and y south.",
                "crossDirection": "Positive offset along [-t_y, t_x] for each outward unit tangent.",
                "stationStepM": 1,
                "crossStepM": 1,
                "stationCoverage": "Each arm samples integer metres from 0 through floor(lengthM).",
                "offsetsM": list(OFFSETS_M),
                "minimumWindowM": [-WINDOW_M, WINDOW_M],
                "minimumDropM": min_drop_m,
                "clearance": "Lower of the two flank heights minus the window minimum.",
                "hitRule": "All tied minima must be strictly inside the window, and clearance must be at least minimumDropM.",
                "tieBreak": "Record the lowest signed offset on an exact tie.",
                "runLength": "Last hit station minus first hit station; a singleton spans 0 m.",
            },
            "arms": arms,
            "outputs": [
                {
                    "file": CSV_NAME,
                    "role": "raw-cross-sections",
                    "sha256": sha256_file(csv_path),
                },
                {
                    "file": figure.name,
                    "role": "comparison",
                    "sha256": sha256_file(figure),
                },
            ],
            "software": {
                name: sha256_file(Path(__file__).with_name(name))
                for name in ("sample_trace.py", "plate_inputs.py", "trace_figure.py")
            },
            "limitation": "This is a numerical threshold test, not a determination of cause or age.",
        }
        manifest_path = folder / MANIFEST_NAME
        manifest_path.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        issues = sorted({entry["code"] for entry in scan_path(manifest_path)})
        if issues:
            raise ManifestError("Public manifest review failed: " + ", ".join(issues))
        # Claim a new directory without replacing an existing one, including during a race.
        destination.mkdir()
        figure.rename(destination / figure.name)
        csv_path.rename(destination / CSV_NAME)
        manifest_path.rename(destination / MANIFEST_NAME)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument(
        "--min-drop-m",
        type=float,
        default=DEFAULT_MIN_DROP_M,
        help="Required drop below both flanks, in metres (default: %(default).2f)",
    )
    args = parser.parse_args()
    try:
        manifest = export(args.job, args.out_dir, args.min_drop_m)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    count = sum(arm["stationCount"] for arm in manifest["arms"])
    print(f"Sampled {count} stations across two arms.")


if __name__ == "__main__":
    main()
