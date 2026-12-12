"""Make a north-up field plate and matching wordless views from registered rasters."""

from __future__ import annotations

import argparse
import json
import math
import tempfile
from pathlib import Path

import numpy as np
from annotate_evidence import ManifestError, sha256_file
from PIL import Image, ImageDraw, ImageFont
from plate_inputs import load_inputs
from plate_profile import plot, profile
from validate_public_report import scan_path

PAPER = "#f7f5ee"
INK = "#272821"
MUTED = "#575a4e"
RED = "#bf3924"
WHITE = "#fffdf2"
LINE = "#c8c6b7"
DELTA = "#fa4023"
WIDTH, PAIR, GAP, MARGIN = 2000, 900, 32, 84


def crop_box(job, ratio, detail):
    """Return terrain pixel edges. Source and contour transforms use this same box."""
    src = job["sources"]["terrain"]
    w, h = src["size"]
    x, y = (v + 0.5 for v in job["focus"])
    if detail:
        points = np.asarray(job["trace"] + job["section"], dtype=float) + 0.5
        a, b = points.min(axis=0)
        c, d = points.max(axis=0)
        width = max((c - a) * 1.28, (d - b) * ratio * 1.32, job["radiusM"] * 2.2 / src["pixelM"])
        x, y = (a + c) / 2, (b + d) / 2
    else:
        width = max(w, h * ratio)
    width = min(width, w, h * ratio)
    height = width / ratio
    left = min(max(0, x - width / 2), w - width)
    top = min(max(0, y - height / 2), h - height)
    return left, top, min(w, left + width), min(h, top + height)


def viewport(job, box, size):
    src = job["sources"]["terrain"]
    west, _, _, north = src["bounds"]
    l, t, r, b = box
    m = src["pixelM"]
    return {
        "size": list(size),
        "terrainPixelEdges": list(box),
        "bounds": [west + l * m, north - b * m, west + r * m, north - t * m],
        "metresPerDisplayPixel": (r - l) * m / size[0],
    }


def project(box, size, point):
    l, t, r, b = box
    return ((point[0] + 0.5 - l) * size[0] / (r - l), (point[1] + 0.5 - t) * size[1] / (b - t))


def extract(image, shape, box, size):
    factor_x, factor_y = image.width / shape[1], image.height / shape[0]
    edges = tuple(a * b for a, b in zip(box, (factor_x, factor_y) * 2))
    how = Image.Resampling.BILINEAR if image.mode == "F" else Image.Resampling.LANCZOS
    return image.resize(size, how, box=edges)


def smooth(grid, radius):
    """Separable running means avoid a grid × kernel temporary array."""
    out = grid.astype(np.float32, copy=False)
    for axis in (0, 1):
        widths = [(0, 0), (0, 0)]
        widths[axis] = (radius + 1, radius)
        sums = np.cumsum(np.pad(out, widths, mode="edge"), axis=axis, dtype=np.float64)
        n = 2 * radius + 1
        diff = sums[n:] - sums[:-n] if not axis else sums[:, n:] - sums[:, :-n]
        out = (diff / n).astype(np.float32)
    return out


def relief(grid, pixel_m):
    radius = min(max(2, round(9 / pixel_m)), min(grid.shape) // 4)
    local = grid - smooth(grid, radius)
    strength = max(0.08, float(np.percentile(abs(local), 92)))
    dy, dx = np.gradient(grid, pixel_m)
    shade = 0.53 + 0.34 * np.tanh(local / strength * 1.6) + 0.19 * np.tanh(3 * dx + 2 * dy)
    shade = np.clip(shade, 0, 1)
    rgb = np.stack([lo + (hi - lo) * shade for lo, hi in [(35, 242), (35, 233), (30, 214)]], axis=2)
    return Image.fromarray(rgb.astype(np.uint8)), radius, strength


def contours(grid, size, box, interval):
    levels = np.asarray(extract(Image.fromarray(grid), grid.shape, box, size))
    dy, dx = np.gradient(levels)
    slope = np.hypot(dx, dy)
    level = np.rint(levels / interval)
    distance = abs(levels - level * interval) / np.maximum(slope, 1e-6)
    major = level % 5 == 0
    weight = size[0] / 1500
    coverage = np.clip(0.5 + weight * np.where(major, 1.35, 0.76) - distance, 0, 1)
    opacity = np.where(major, 0.87, 0.49) * coverage * np.clip(slope * 800, 0, 1)
    return Image.fromarray(np.uint8(255 * opacity))


def trace(image, job, box):
    """Fading red is a reading guide, not a closed wall or a confidence score."""
    w, h = image.size
    points = [project(box, image.size, p) for p in job["trace"]]
    if any(not (0 <= x < w and 0 <= y < h) for x, y in points):
        raise ManifestError(
            "Trace leaves the frame. Use a larger crop or a different aspect ratio."
        )
    mask = Image.new("L", (2 * w, 2 * h))
    draw = ImageDraw.Draw(mask)
    closed = points[0] == points[-1]
    thickness = max(3, round(w * 0.007))
    for k, (a, b) in enumerate(zip(points, points[1:])):
        length = math.dist(a, b)
        count = max(1, math.ceil(length / 2))
        for index in range(count):
            u = index / count
            if closed and (u * length) % (w * 0.018) > w * 0.012:
                continue
            fade = (
                1
                if closed
                else min(1, u * 3 if k == 0 else 1, 3 * (1 - u) if k == len(points) - 2 else 1)
            )
            line = [
                tuple(2 * (p + (q - p) * v) for p, q in zip(a, b)) for v in (u, (index + 1) / count)
            ]
            draw.line(line, fill=round(239 * fade), width=thickness)
    image.paste(DELTA, (0, 0, w, h), mask.resize((w, h), Image.Resampling.LANCZOS))


def font(size, bold=False, serif=False):
    for name in (
        ("Georgia.ttf", "DejaVuSerif.ttf")
        if serif
        else ("Arial Bold.ttf", "DejaVuSans-Bold.ttf")
        if bold
        else ("Arial.ttf", "DejaVuSans.ttf")
    ):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    raise ManifestError("Install DejaVu Sans and DejaVu Serif for the printed plate.")


def label(draw, pos, text, size, width, color=INK, bold=False, serif=False):
    for n in range(size, 17, -1):
        face = font(n, bold, serif)
        if draw.textlength(text, font=face) <= width:
            draw.text(pos, text, fill=color, font=face, anchor="lt")
            return
    raise ManifestError("Shorten the caption or title to fit the plate.")


def wrapped(draw, pos, text, width, size=27, color=INK):
    face = font(size)
    x, y = pos
    line = ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if draw.textlength(trial, font=face) > width:
            if not line or draw.textlength(word, font=face) > width:
                raise ManifestError("An unbroken caption word is too long for the plate.")
            draw.text((x, y), line, font=face, fill=color, anchor="lt")
            y += size + 8
            line = word
        else:
            line = trial
    draw.text((x, y), line, font=face, fill=color, anchor="lt")
    return y + size + 8


def scale_bar(draw, x, y, width, metre_px):
    target = width * 0.24 * metre_px
    power = 10 ** math.floor(math.log10(target))
    metres = max(m * power for m in (1, 2, 5) if m * power <= target)
    pixels = metres / metre_px
    draw.line((x, y, x + pixels, y), fill=INK, width=4)
    for i in range(3):
        at = x + i * pixels / 2
        draw.line((at, y - 7, at, y + 6), fill=INK, width=3)
    draw.text((x + pixels + 15, y), f"{metres:g} m", fill=INK, font=font(23), anchor="lm")


def locator(job, grid, photo, relief_image, size, box, detail):
    result = extract(photo, grid.shape, box, size)
    draw = ImageDraw.Draw(result)
    x, y = project(box, size, job["focus"])
    radius = job["radiusM"] * size[0] / (job["sources"]["terrain"]["pixelM"] * (box[2] - box[0]))
    if radius > min(x, y, size[0] - x, size[1] - y) + 0.01:
        raise ManifestError("The lens would be clipped. Use a smaller radius or broader source.")
    window = (x - radius, y - radius, x + radius, y + radius)
    mask = Image.new("L", size)
    ImageDraw.Draw(mask).ellipse(window, fill=255)
    result.paste(extract(relief_image, grid.shape, box, size), mask=mask)
    draw.ellipse(window, outline=WHITE, width=max(2, size[0] // 600))
    if detail:
        bounds = [project(box, size, (a - 0.5, b - 0.5)) for a, b in (detail[:2], detail[2:])]
        if any(not (0 <= dx <= size[0] and 0 <= dy <= size[1]) for dx, dy in bounds):
            raise ManifestError("The detail crop exceeds the locator. Recenter the focus.")
        draw.rectangle(bounds, outline=WHITE, width=3)
    return result


def section_key(image, job, box):
    a, b = [project(box, image.size, p) for p in job["section"]]
    draw = ImageDraw.Draw(image)
    if math.dist(a, b) < 42:
        raise ManifestError("Section endpoints overlap at print scale. Use a closer crop.")
    draw.line((a, b), fill=INK, width=5)
    draw.line((a, b), fill=WHITE, width=3)
    for (x, y), letter in zip((a, b), "AB"):
        if min(x, y, image.width - x, image.height - y) < 21:
            raise ManifestError("Section label would cross the map edge.")
        draw.ellipse((x - 19, y - 19, x + 19, y + 19), fill=INK, outline=WHITE, width=2)
        draw.text((x, y), letter, fill=WHITE, font=font(23, True), anchor="mm")


def figure(job, grid, photo, hill, other, series, interval):
    # The left figure shows the material source without a line over the clue.
    # A and B on the right panel refer to the profile, not to the interpretation.
    sources = job["sources"]
    cell = sources["terrain"]["pixelM"]
    size = (PAIR, 646)
    box = crop_box(job, size[0] / size[1], True)
    thumb = (575, 416)
    wide = crop_box(job, thumb[0] / thumb[1], False)
    context = locator(job, grid, photo, hill, thumb, wide, box)
    left = extract(photo, grid.shape, box, size)
    right = extract(hill, grid.shape, box, size)
    right.paste(WHITE, (0, 0, *size), contours(grid, size, box, interval))
    trace(right, job, box)
    section_key(right, job, box)
    sheet = Image.new("RGB", (WIDTH, 5100), PAPER)
    pen = ImageDraw.Draw(sheet)
    x = MARGIN
    col = x + PAIR + GAP
    label(pen, (x, 60), "FIELD RECORD     /     LANDSCAPE", 23, 900, RED, True)
    label(
        pen,
        (col, 60),
        f"GRID NORTH   ↑     /     {sources['terrain']['crs']}",
        23,
        PAIR,
        MUTED,
        True,
    )
    pen.line((x, 103, WIDTH - x, 103), fill=LINE, width=2)
    label(pen, (x, 140), job["title"], 70, WIDTH - 2 * x, INK, serif=True)
    y = wrapped(pen, (x, 237), job["question"], WIDTH - 2 * x, 33, MUTED) + 24
    sheet.paste(context, (x, y))
    scale_bar(pen, x, y + thumb[1] + 24, thumb[0], (wide[2] - wide[0]) * cell / thumb[0])
    text_x = x + thumb[0] + 54
    offset = y
    for heading, key in (
        ("01   OBSERVATION", "observation"),
        ("02   OTHER EXPLANATION", "alternative"),
        ("03   INTERPRETATION", "interpretation"),
    ):
        label(pen, (text_x, offset), heading, 22, 1000, RED, True)
        offset = wrapped(pen, (text_x, offset + 37), job[key], WIDTH - x - text_x, 29) + 26
    y = max(offset, y + thumb[1] + 64) + 20
    label(pen, (x, y), "04    Aerial photograph", 35, PAIR, INK, serif=True)
    label(pen, (col, y), "05    Local relief", 35, PAIR, INK, serif=True)
    y += 57
    sheet.paste(left, (x, y))
    sheet.paste(right, (col, y))
    y += size[1] + 32
    for axis in (x, col):
        scale_bar(pen, axis, y, PAIR, (box[2] - box[0]) * cell / PAIR)
    label(pen, (x + 380, y - 11), sources["photo"]["acquiredAt"], 23, 490, MUTED)
    label(
        pen,
        (col + 365, y - 11),
        f"Contours {interval:g} m   /   Red: proposed trace",
        23,
        520,
        MUTED,
    )
    y += 52
    if other is not None:
        pen.line((x, y, WIDTH - x, y), fill=LINE, width=2)
        y += 32
        label(
            pen,
            (x, y),
            "Same ground    /    Photograph comparison",
            35,
            WIDTH - 2 * x,
            INK,
            serif=True,
        )
        y += 56
        for axis, image, key in ((x, photo, "photo"), (col, other, "comparison")):
            sheet.paste(extract(image, grid.shape, box, size), (axis, y))
            scale_bar(pen, axis, y + size[1] + 32, PAIR, (box[2] - box[0]) * cell / PAIR)
            date = sources[key]["acquiredAt"]
            label(pen, (axis + 380, y + size[1] + 21), "Acquired: " + date, 23, 490, MUTED)
        y += size[1] + 86
    pen.line((x, y, WIDTH - x, y), fill=LINE, width=2)
    y += 32
    label(pen, (x, y), "06    Ground profile     A – B", 35, 950, INK, serif=True)
    label(
        pen,
        (col + 125, y + 4),
        f"{series['lengthM']:.1f} m across    /    {series['changeM']:+.2f} m change",
        27,
        760,
        RED,
        True,
    )
    y += 59
    sheet.paste(plot(series, WIDTH - 2 * x, 350), (x, y))
    y += 383
    y = wrapped(pen, (x, y), "Next test: " + job["nextTest"], WIDTH - 2 * x, 28) + 18
    pen.line((x, y, WIDTH - x, y), fill=LINE, width=2)
    y += 25
    for name, src in sources.items():
        caption = f"{name.upper()}    {src['credit']}   /   {src['acquiredAt']}   /   {src['pixelM']:g} m per pixel"
        y = wrapped(pen, (x, y), caption, WIDTH - 2 * x, 22, MUTED) + 4
    note = job.get(
        "accuracyNote", "Shared map bounds do not establish positional or vertical accuracy."
    )
    y = wrapped(pen, (x, y + 4), "ACCURACY   /   " + note, WIDTH - 2 * x, 22, MUTED)
    y = wrapped(
        pen,
        (x, y + 8),
        "PUBLIC   /   Pale areas suggest local highs. The trace is an interpretation, not a confirmed structure. Elevation: "
        + sources["terrain"]["verticalDatum"],
        WIDTH - 2 * x,
        22,
        MUTED,
    )
    if y > sheet.height - 55:
        raise ManifestError("Shorten the captions to fit the page.")
    return sheet.crop((0, 0, WIDTH, y + 55)), box, wide


def export(job_path, destination, interval=1.0):
    """Build in a private staging directory. Never replace a previous run."""
    if not math.isfinite(interval) or not 0.001 <= interval <= 10000:
        raise ManifestError("Contour interval must be between 0.001 and 10000 metres.")
    if destination.exists() or destination.is_symlink():
        raise ManifestError("Select a new output directory.")
    if not job_path.is_file() or job_path.stat().st_size > 1048576:
        raise ManifestError("Supply a regular job file no larger than 1 MiB.")
    job_hash = sha256_file(job_path)
    job, photo, grid, other = load_inputs(job_path)
    if sha256_file(job_path) != job_hash:
        raise ManifestError("Job changed during loading.")
    cell = job["sources"]["terrain"]["pixelM"]
    hill, radius, strength = relief(grid, cell)
    series = profile(grid, job["section"], cell)
    page, panel, locator_box = figure(job, grid, photo, hill, other, series, interval)
    destination.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as stage:
        folder = Path(stage)
        records = []

        def save(image, name, role, box=None):
            data = image.copy()
            data.info.clear()
            file = folder / name
            data.save(file, quality=95, subsampling=0)
            item = {"file": name, "role": role, "sha256": sha256_file(file)}
            if box:
                item["frame"] = viewport(job, box, image.size)
            records.append(item)

        save(page, "plate.png", "analytical-plate")
        size = (1800, 1200)
        wide = crop_box(job, 1.5, False)
        detail = crop_box(job, 1.5, True)
        cover = locator(job, grid, photo, hill, size, wide, None)
        trace(cover, job, wide)
        save(cover, "01-reveal.jpg", "interpretation", wide)
        save(extract(photo, grid.shape, wide, size), "01-source.jpg", "orthophoto", wide)
        left = extract(photo, grid.shape, detail, size)
        save(left, "02-photo.jpg", "orthophoto", detail)
        local = extract(hill, grid.shape, detail, size)
        save(local, "03-relief.jpg", "derived-relief", detail)
        local.paste(WHITE, (0, 0, *size), contours(grid, size, detail, interval))
        trace(local, job, detail)
        save(local, "04-reading.jpg", "interpretation", detail)
        if other is not None:
            save(
                extract(other, grid.shape, detail, size), "05-comparison.jpg", "comparison", detail
            )
        captions = [
            job["title"],
            job["question"],
            "01 · Compare the photo with the circle of local relief at the same scale.",
            "02–03 · " + job["observation"],
            "Other explanation: " + job["alternative"],
            "04 · " + job["interpretation"],
        ]
        if other is not None:
            date = job["sources"]["comparison"]["acquiredAt"]
            captions.append("05 · Same crop, comparison image. Acquisition: " + date + ".")
        captions += [job["nextTest"], "Sources:"] + [
            s["credit"] + " · " + s["acquiredAt"] for s in job["sources"].values()
        ]
        (folder / "captions.txt").write_text("\n\n".join(captions) + "\n", encoding="utf-8")
        manifest = {
            "schemaVersion": "1.0",
            "disclosure": "public",
            "job": job,
            "inputSha256": job_hash,
            "outputs": records,
            "printDetail": viewport(job, panel, (PAIR, 646)),
            "printContext": viewport(job, locator_box, (575, 416)),
            "profile": series,
            "contourIntervalM": interval,
            "method": {
                "orientation": "grid north up",
                "units": "metres",
                "registration": "Shared declared edges. No positional accuracy inferred.",
                "relief": "Grid minus local box mean, shaded from upper left; pale positive.",
                "windowCells": 2 * radius + 1,
                "contrastScaleM": strength,
                "contours": "Grid resampled for display. Every fifth contour emphasized.",
                "section": "Bilinear samples on original grid; no smoothing.",
                "guide": "Fading open trace or dashed closed hypothesis; no probability.",
            },
            "software": {
                f: sha256_file(Path(__file__).with_name(f))
                for f in ("render_field_plate.py", "plate_inputs.py", "plate_profile.py")
            },
        }
        (folder / "manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        issues = [i["code"] for file in folder.iterdir() for i in scan_path(file)]
        if issues:
            raise ManifestError("Review failed: " + ", ".join(sorted(set(issues))))
        if destination.exists():
            raise ManifestError("Output directory already exists.")
        folder.rename(destination)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--interval-m", type=float, default=1)
    args = parser.parse_args()
    try:
        manifest = export(args.job, args.out_dir, args.interval_m)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(
        f"Rendered {len(manifest['outputs'])} images. Check registration and captions before sharing."
    )


if __name__ == "__main__":
    main()
