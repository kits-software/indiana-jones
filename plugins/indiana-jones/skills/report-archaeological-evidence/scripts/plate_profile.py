from __future__ import annotations

import math
from collections.abc import Sequence
from numbers import Integral, Real
from typing import TypedDict

import numpy as np
from annotate_evidence import font
from PIL import Image, ImageDraw, ImageFont


class Profile(TypedDict):
    lengthM: float
    distanceM: list[float]
    heightM: list[float]
    changeM: float


def profile(grid: np.ndarray, section: Sequence[Sequence[float]], pixel_m: float) -> Profile:
    """Measure A to B in cell-centre coordinates, with x east and y south."""
    if np.ma.is_masked(grid):
        raise ValueError("Represent no-data elevations with NaN, not a mask")
    grid = np.asarray(grid)
    if grid.ndim != 2 or not grid.size or grid.dtype.kind not in "fiu":
        raise ValueError("Expected a nonempty two-dimensional real elevation grid")
    if (
        isinstance(pixel_m, bool)
        or not isinstance(pixel_m, Real)
        or not math.isfinite(pixel_m)
        or pixel_m <= 0
    ):
        raise ValueError("Pixel size must be a positive finite distance in metres")

    endpoints = np.asarray(section)
    if endpoints.shape != (2, 2) or endpoints.dtype.kind not in "fiu":
        raise ValueError("Expected exactly two [x, y] cell-centre coordinates")
    endpoints = endpoints.astype(float)
    rows, columns = grid.shape
    if (
        not np.isfinite(endpoints).all()
        or (endpoints < 0).any()
        or (endpoints > [columns - 1, rows - 1]).any()
    ):
        raise ValueError("Section endpoints must be inside the grid's cell centres")

    cell_length = math.hypot(*(endpoints[1] - endpoints[0]))
    length = cell_length * float(pixel_m)
    if not math.isfinite(length) or length <= 0:
        raise ValueError("Section must have positive finite length")

    # Half-cell spacing interpolates the original grid, not a display raster.
    count = math.ceil(2 * cell_length) + 1
    x, y = np.linspace(endpoints[0], endpoints[1], count).T
    left = np.floor(x).astype(np.intp)
    top = np.floor(y).astype(np.intp)
    right = np.minimum(left + 1, columns - 1)
    bottom = np.minimum(top + 1, rows - 1)
    dx, dy = x - left, y - top
    weights = np.column_stack(((1 - dx) * (1 - dy), dx * (1 - dy), (1 - dx) * dy, dx * dy))
    values = np.column_stack(
        (grid[top, left], grid[top, right], grid[bottom, left], grid[bottom, right])
    )
    contributes = weights > 0
    if not np.isfinite(values[contributes]).all():
        raise ValueError("Section crosses a no-data elevation")

    # A missing neighbour with zero weight must not poison an exact sample.
    weighted = np.multiply(values, weights, out=np.zeros_like(weights), where=contributes)
    heights = weighted.sum(axis=1)
    change = float(heights[-1]) - float(heights[0])
    if not np.isfinite(heights).all() or not math.isfinite(change):
        raise ValueError("Interpolated elevations and their change must be finite")
    return {
        "lengthM": length,
        "distanceM": np.linspace(0, length, count).tolist(),
        "heightM": heights.tolist(),
        "changeM": change,
    }


PAPER = "#f7f5ee"
INK = "#312d28"
MUTED_INK = "#62594e"
AXIS = "#8d8275"
GUIDE = "#d8cfc0"
OCHRE_WASH = "#f1e9d5"
VERMILION = "#da412b"


def _metre_step(minimum: float) -> int:
    if minimum <= 1:
        return 1
    scale = 10 ** math.floor(math.log10(minimum))
    return next(factor * scale for factor in (1, 2, 5, 10) if factor * scale >= minimum)


def _elevation_ticks(heights: np.ndarray) -> list[int]:
    low, high = float(heights.min()), float(heights.max())
    span = high - low
    if not math.isfinite(span):
        raise ValueError("Elevation range is too large to plot")
    centre = low + span / 2
    # A minimum four-metre window prevents sub-metre relief from looking steep.
    half_span = max(2, 0.57 * span, 2 * math.ulp(centre))
    minimum, maximum = centre - half_span, centre + half_span
    if not math.isfinite(minimum) or not math.isfinite(maximum):
        raise ValueError("Elevation range is too large to plot")
    step = _metre_step(half_span / 2)
    first, last = math.floor(minimum / step), math.ceil(maximum / step)
    return [index * step for index in range(first, last + 1)]


def _distance_label(distance: float) -> str:
    if distance < 1:
        return "<1"
    rounded = round(distance)
    return f"{rounded:,}" if rounded == distance else f"~{rounded:,}"


def _chart_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    selected = font(size, bold=bold)
    if isinstance(selected, ImageFont.FreeTypeFont) and selected.size != size:
        # Recent Pillow releases bundle a scalable sans as the default font.
        return selected.font_variant(size=size)
    return selected


def _label(
    draw: ImageDraw.ImageDraw,
    value: str,
    x: float,
    y: float,
    face: ImageFont.ImageFont,
    horizontal: float = 0.5,
    vertical: float = 0.5,
    fill: str | int = INK,
) -> None:
    left, top, right, bottom = draw.textbbox((0, 0), value, font=face)
    draw.text(
        (
            round(x - left - horizontal * (right - left)),
            round(y - top - vertical * (bottom - top)),
        ),
        value,
        font=face,
        fill=fill,
    )


def _text_width(draw: ImageDraw.ImageDraw, text: str, face: ImageFont.ImageFont) -> int:
    left, _, right, _ = draw.textbbox((0, 0), text, font=face)
    return right - left


def _elevation_label(face: ImageFont.ImageFont) -> Image.Image:
    value = "Elevation (m)"
    left, top, right, bottom = face.getbbox(value)
    mask = Image.new("L", (right - left, bottom - top))
    _label(ImageDraw.Draw(mask), value, 0, 0, face, horizontal=0, vertical=0, fill=255)
    return mask.transpose(Image.Transpose.ROTATE_90)


def plot(series: Profile, width: int, height: int) -> Image.Image:
    """Render the section with explicit horizontal and vertical metre scales."""
    if (
        not isinstance(width, Integral)
        or not isinstance(height, Integral)
        or width < 900
        or height < 280
    ):
        raise ValueError("Profile chart requires at least 900 × 280 pixels")
    length = float(series["lengthM"])
    distances = np.asarray(series["distanceM"], dtype=float)
    heights = np.asarray(series["heightM"], dtype=float)
    if (
        not math.isfinite(length)
        or length <= 0
        or distances.ndim != 1
        or heights.shape != distances.shape
        or distances.size < 2
        or not np.isfinite(heights).all()
        or distances[0] != 0
        or distances[-1] != length
        or not (np.diff(distances) > 0).all()
    ):
        raise ValueError("Profile chart requires finite ordered samples from A to B")

    elevation_ticks = _elevation_ticks(heights)
    tick_labels = [f"{tick:,}" for tick in elevation_ticks]
    # Supersampling affects stroke edges only; the plotted samples are unchanged.
    supersample = 2
    chart = Image.new("RGB", (supersample * width, supersample * height), PAPER)
    draw = ImageDraw.Draw(chart)
    scale = supersample * min(height / 350, width / 1050, 1.5)

    def px(value: float) -> int:
        return round(value * scale)

    tick_face = _chart_font(px(18))
    axis_face = _chart_font(px(20))
    end_face = _chart_font(px(18), bold=True)
    note_face = _chart_font(px(16))
    y_label = _elevation_label(axis_face)
    final_label = _distance_label(length)
    widest_tick = max(_text_width(draw, text, tick_face) for text in tick_labels)
    left = px(26) + y_label.width + widest_tick
    final_label_half_width = _text_width(draw, final_label, tick_face) / 2
    right = chart.width - max(px(24), px(9) + math.ceil(final_label_half_width))
    top, bottom = px(46), chart.height - px(64)
    if right - left < px(80):
        raise ValueError("Profile measurements are too large to label in the chart")

    elevation_span = elevation_ticks[-1] - elevation_ticks[0]
    assert elevation_span > 0 and bottom > top

    def y_at(elevation: float) -> float:
        return bottom - (elevation - elevation_ticks[0]) / elevation_span * (bottom - top)

    def x_at(distance: float) -> float:
        return left + distance / length * (right - left)

    points = [
        (round(x_at(distance)), round(y_at(elevation)))
        for distance, elevation in zip(distances, heights)
    ]
    draw.polygon([*points, (right, bottom), (left, bottom)], fill=OCHRE_WASH)
    for elevation, label in zip(elevation_ticks, tick_labels):
        y = round(y_at(elevation))
        draw.line((left - px(5), y, right, y), fill=GUIDE, width=px(1))
        _label(draw, label, left - px(10), y, tick_face, horizontal=1)
    draw.line([(left, top), (left, bottom), (right, bottom)], fill=AXIS, width=px(1))

    xticks = [(left, "0")]
    previous_end = left + _text_width(draw, "0", tick_face) / 2
    final_start = right - final_label_half_width
    step = _metre_step(length / 6)
    for distance in range(step, math.ceil(length), step):
        label = f"{distance:,}"
        x = round(x_at(distance))
        half_width = _text_width(draw, label, tick_face) / 2
        if x - half_width > previous_end + px(10) and x + half_width < final_start - px(10):
            xticks.append((x, label))
            previous_end = x + half_width
    xticks.append((right, final_label))
    for x, label in xticks:
        draw.line((x, bottom, x, bottom + px(5)), fill=AXIS, width=px(1))
        _label(draw, label, x, bottom + px(11), tick_face, vertical=0)

    draw.line(points, fill=VERMILION, width=px(2.5), joint="curve")
    radius = px(4)
    for (x, y), label in ((points[0], "A"), (points[-1], "B")):
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=VERMILION)
        _label(draw, label, x, y - radius - px(5), end_face, vertical=1)

    chart.paste(INK, (px(7), (top + bottom - y_label.height) // 2), y_label)
    _label(
        draw,
        "Horizontal distance from A (m)",
        (left + right) / 2,
        chart.height - px(15),
        axis_face,
    )
    ratio = (bottom - top) / (right - left) * (length / elevation_span)
    _label(
        draw,
        f"Vertical scale: ~{ratio:.2g}× horizontal",
        right,
        px(12),
        note_face,
        horizontal=1,
        fill=MUTED_INK,
    )
    return chart.resize((width, height), Image.Resampling.LANCZOS)
