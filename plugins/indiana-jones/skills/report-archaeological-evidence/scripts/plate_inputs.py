from __future__ import annotations

import hashlib
import ipaddress
import json
import math
import os
import re
import warnings
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlparse

import numpy as np
from annotate_evidence import ManifestError, is_google_source, require_text
from PIL import Image
from validate_public_report import SENSITIVE_QUERY_KEYS, _unsafe_public_reference

_CAPTIONS = ("question", "observation", "alternative", "interpretation", "nextTest")
_JOB_FIELDS = frozenset(
    (
        "schemaVersion",
        "disclosure",
        "title",
        *_CAPTIONS,
        "focus",
        "radiusM",
        "trace",
        "section",
        "sources",
    )
)
_SOURCE_TEXT = ("provider", "url", "acquiredAt", "license", "credit", "crs")
_SOURCE_FIELDS = frozenset(
    (
        "file",
        "sha256",
        *_SOURCE_TEXT,
        "derivativeUseAuthorized",
        "publicUseAuthorized",
        "role",
        "bounds",
        "size",
        "pixelM",
    )
)
_ROLES = {"photo": "orthophoto", "terrain": "terrain", "comparison": "comparison"}
_GOOGLE_DOMAIN = re.compile(
    r"(?:^|\.)(?:google\.(?:[a-z]{2,3}\.)?[a-z]{2,3}|googleapis\.com|"
    r"googleusercontent\.com|gstatic\.com|goo\.gl|g\.co)$"
)
_DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_PRIVATE_DNS = (".local", ".localhost", ".internal", ".lan", ".home", ".home.arpa")
_AUTH_QUERY = SENSITIVE_QUERY_KEYS | {
    "authkey",
    "authorization",
    "jwt",
    "policy",
    "sas",
    "awsaccesskeyid",
    "key-pair-id",
}
_MAX_JOB_BYTES = 1024 * 1024
_MAX_PIXELS = 20_000_000


@dataclass(frozen=True)
class _Source:
    path: Path
    digest: str
    crs: str
    bounds: tuple[float, float, float, float]
    size: tuple[int, int]
    pixel_m: float


def _object(
    value: Any, required: frozenset[str], field: str, optional: frozenset[str] = frozenset()
) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ManifestError(f"{field} must be an object")
    missing = required - value.keys()
    if missing:
        raise ManifestError(f"{field} is missing: {', '.join(sorted(missing))}")
    if value.keys() - required - optional:
        raise ManifestError(f"{field} has unsupported fields")
    return value


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ManifestError("Job JSON contains a duplicate field")
    return value


def _reject_constant(_value: str) -> None:
    raise ManifestError("Job JSON contains a non-finite number")


def _read_job(path: Path) -> dict[str, Any]:
    try:
        if not path.is_file():
            raise ManifestError("Job must be a regular file")
        with path.open("rb") as handle:
            data = handle.read(_MAX_JOB_BYTES + 1)
        if len(data) > _MAX_JOB_BYTES:
            raise ManifestError("Job JSON exceeds 1 MiB")
        value = json.loads(
            data.decode("utf-8"), object_pairs_hook=_unique_object, parse_constant=_reject_constant
        )
    except ManifestError:
        raise
    except (OSError, ValueError, RecursionError):
        raise ManifestError("Cannot read job as UTF-8 JSON") from None
    return _object(value, _JOB_FIELDS, "job", frozenset(("accuracyNote",)))


def _number(value: Any, field: str) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            result = float(value)
        except OverflowError:
            pass
        else:
            if math.isfinite(result):
                return result
    raise ManifestError(f"{field} must be a finite number")


def _public_url(value: str, provider: str, field: str) -> None:
    message = f"{field} must be a public, unsigned HTTPS URL"
    if any(c.isspace() or not c.isprintable() for c in value) or "\\" in value:
        raise ManifestError(message)
    try:
        parsed = urlparse(value)
        host = (parsed.hostname or "").encode("idna").decode("ascii").removesuffix(".").casefold()
        if (
            parsed.scheme != "https"
            or not host
            or parsed.username is not None
            or parsed.password is not None
            or parsed.port == 0
            or _unsafe_public_reference(value)
        ):
            raise ManifestError(message)
        keys = (key.casefold() for key, _ in parse_qsl(parsed.query, keep_blank_values=True))
        if any(key in _AUTH_QUERY or key.startswith(("x-amz-", "x-goog-")) for key in keys):
            raise ManifestError(message)
        if (
            is_google_source(provider, value)
            or _GOOGLE_DOMAIN.search(host)
            or "streetview" in re.sub(r"[\s_-]+", "", provider.casefold())
        ):
            raise ManifestError(f"{field} cannot reference Google imagery or Street View")
        if not _is_public_host(host):
            raise ManifestError(message)
    except ManifestError:
        raise
    except ValueError:
        raise ManifestError(message) from None


def _is_public_host(host: str) -> bool:
    # Validate locators offline: a syntactically public host is not proof of access.
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        labels = host.split(".")
        return (
            not host.endswith(_PRIVATE_DNS)
            and len(labels) >= 2
            and labels[-1][:1].isalpha()
            and all(_DNS_LABEL.fullmatch(label) for label in labels)
        )
    return address.is_global and not (address.is_multicast or address.is_reserved)


def _projected_crs(value: str, field: str) -> None:
    match = re.fullmatch(r"EPSG:([1-9][0-9]{2,5})", value)
    if not match:
        raise ManifestError(f"{field} must be an EPSG projected metre CRS")
    code = int(match[1])
    if code in {3857, 3395}:
        raise ManifestError(f"{field} cannot use a Mercator basemap CRS for ground distances")
    if (
        code in {2180, 27700}
        or 25828 <= code <= 25837
        or (32601 <= code <= 32660 or 32701 <= code <= 32760)
    ):
        return
    try:
        from pyproj import CRS
        from pyproj.exceptions import CRSError
    except ImportError:
        raise ManifestError(
            f"{field} is not a built-in metre CRS and could not be verified"
        ) from None
    try:
        crs = CRS.from_epsg(code)
    except CRSError:
        raise ManifestError(f"{field} is not a recognized EPSG CRS") from None
    if (
        not crs.is_projected
        or len(crs.axis_info) != 2
        or not all(
            axis.unit_name in {"metre", "meter"} and axis.unit_conversion_factor == 1
            for axis in crs.axis_info
        )
    ):
        raise ManifestError(f"{field} must be a two-dimensional projected metre CRS")


def _local_file(value: Any, base: Path, field: str) -> Path:
    message = f"{field} must name a regular file within the job directory"
    if (
        not isinstance(value, str)
        or not value
        or value != value.strip()
        or value.startswith("~")
        or "\\" in value
        or ":" in value
        or any(not c.isprintable() for c in value)
    ):
        raise ManifestError(message)
    relative = Path(value)
    if relative.is_absolute() or ".." in relative.parts:
        raise ManifestError(message)
    try:
        resolved = (base / relative).resolve(strict=True)
        if resolved.is_relative_to(base) and resolved.is_file():
            return resolved
    except (OSError, RuntimeError, ValueError):
        pass
    raise ManifestError(message)


def _raster_geometry(
    source: dict[str, Any], field: str
) -> tuple[tuple[int, int], tuple[float, float, float, float], float]:
    size = source["size"]
    if (
        not isinstance(size, list)
        or len(size) != 2
        or any(type(length) is not int or not 16 <= length <= 8192 for length in size)
    ):
        raise ManifestError(f"{field}.size must be [width, height] of 16 to 8192 pixels each")
    width, height = size
    if width * height > _MAX_PIXELS:
        raise ManifestError(f"{field}.size exceeds 20 million pixels")
    bounds = source["bounds"]
    if not isinstance(bounds, list) or len(bounds) != 4:
        raise ManifestError(f"{field}.bounds must be [west, south, east, north]")
    west, south, east, north = (_number(value, f"{field}.bounds") for value in bounds)
    dx, dy = east - west, north - south
    pixel_m = _number(source["pixelM"], f"{field}.pixelM")
    # Compare spans in metres; a large origin must not hide a small registration error.
    if not (
        0 < dx < math.inf
        and 0 < dy < math.inf
        and pixel_m > 0
        and math.isclose(dx / width, pixel_m, rel_tol=1e-9)
        and math.isclose(dy / height, pixel_m, rel_tol=1e-9)
    ):
        raise ManifestError(f"{field} must have north-up bounds and square pixels matching pixelM")
    return (width, height), (west, south, east, north), pixel_m


def _validate_source(value: Any, base: Path, key: str) -> _Source:
    field = f"sources.{key}"
    required = _SOURCE_FIELDS | {"verticalDatum"} if key == "terrain" else _SOURCE_FIELDS
    source = _object(value, required, field)
    if source["role"] != _ROLES[key]:
        raise ManifestError(f"{field}.role must be {_ROLES[key]}")
    for name in ("derivativeUseAuthorized", "publicUseAuthorized"):
        if source[name] is not True:
            raise ManifestError(f"{field}.{name} must be true")
    for name in _SOURCE_TEXT:
        source[name] = require_text(source[name], f"{field}.{name}")
    if key == "terrain":
        source["verticalDatum"] = require_text(source["verticalDatum"], f"{field}.verticalDatum")
    acquired_at = source["acquiredAt"]
    if acquired_at != "unknown":
        try:
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", acquired_at):
                raise ValueError
            date.fromisoformat(acquired_at)
        except ValueError:
            raise ManifestError(f"{field}.acquiredAt must be YYYY-MM-DD or unknown") from None
    _public_url(source["url"], source["provider"], f"{field}.url")
    _projected_crs(source["crs"], f"{field}.crs")
    size, bounds, pixel_m = _raster_geometry(source, field)
    digest = source["sha256"]
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
        raise ManifestError(f"{field}.sha256 must be a SHA-256 hexadecimal digest")
    path = _local_file(source["file"], base, f"{field}.file")
    return _Source(path, digest.lower(), source["crs"], bounds, size, pixel_m)


def _point(value: Any, size: tuple[int, int], field: str) -> tuple[float, float]:
    if not isinstance(value, list) or len(value) != 2:
        raise ManifestError(f"{field} must be [x, y]")
    x, y = (_number(component, field) for component in value)
    if not (0 <= x <= size[0] - 1 and 0 <= y <= size[1] - 1):
        raise ManifestError(f"{field} is outside the terrain pixel-centre domain")
    return x, y


def _validate_features(job: dict[str, Any], terrain: _Source) -> None:
    x, y = _point(job["focus"], terrain.size, "focus")
    radius = _number(job["radiusM"], "radiusM")
    west, south, east, north = terrain.bounds
    if not 0 < radius <= min(east - west, north - south) / 2:
        raise ManifestError("radiusM must be positive and no larger than half the smaller map span")
    width, height = terrain.size
    # A pixel centre has half a cell of raster coverage on each side.
    if radius / terrain.pixel_m > min(x + 0.5, width - 0.5 - x, y + 0.5, height - 0.5 - y):
        raise ManifestError("focus lens must fit fully within the map bounds")
    trace = job["trace"]
    if not isinstance(trace, list) or not 2 <= len(trace) <= 1000:
        raise ManifestError("trace must contain 2 to 1000 points")
    previous = None
    for index, value in enumerate(trace):
        point = _point(value, terrain.size, f"trace[{index}]")
        if point == previous:
            raise ManifestError("trace cannot contain consecutive duplicate points")
        previous = point
    section = job["section"]
    if not isinstance(section, list) or len(section) != 2:
        raise ManifestError("section must contain exactly two points")
    start = _point(section[0], terrain.size, "section[0]")
    end = _point(section[1], terrain.size, "section[1]")
    if math.dist(start, end) < 4:
        raise ManifestError("section must be at least four terrain cells long")


def _load_image(source: _Source, field: str) -> Image.Image:
    try:
        with source.path.open("rb") as handle:
            before = os.fstat(handle.fileno())
            digest = hashlib.sha256()
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
            if digest.hexdigest() != source.digest:
                raise ManifestError(f"{field}.sha256 does not match the source bytes")
            handle.seek(0)
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(handle, formats=("PNG", "JPEG")) as image:
                    if (
                        image.size != source.size
                        or image.mode != "RGB"
                        or getattr(image, "n_frames", 1) != 1
                        or "transparency" in image.info
                        or image.getexif().get(274, 1) != 1
                    ):
                        raise ManifestError(
                            f"{field} must be a single north-up RGB image matching size"
                        )
                    result = image.copy()
                    result.info.clear()
            after = os.fstat(handle.fileno())
            if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                after.st_size,
                after.st_mtime_ns,
                after.st_ctime_ns,
            ):
                raise ManifestError(f"{field} changed during loading")
    except ManifestError:
        raise
    except (
        OSError,
        ValueError,
        SyntaxError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ):
        raise ManifestError(f"{field} cannot be decoded as PNG or JPEG") from None
    return result


def _load_grid(source: _Source) -> np.ndarray:
    width, height = source.size
    expected_bytes = width * height * 4
    try:
        with source.path.open("rb") as handle:
            data = handle.read(expected_bytes + 1)
    except OSError:
        raise ManifestError("sources.terrain cannot be read") from None
    if len(data) != expected_bytes:
        raise ManifestError(
            "sources.terrain must contain exactly width × height little-endian Float32 values"
        )
    if hashlib.sha256(data).hexdigest() != source.digest:
        raise ManifestError("sources.terrain.sha256 does not match the source bytes")
    grid = np.frombuffer(data, dtype="<f4").reshape(height, width)
    # NumPy's ordinary extrema propagate NaN, unlike nanmin/nanmax.
    if not (-500 <= grid.min() and grid.max() <= 9000):
        raise ManifestError(
            "sources.terrain must contain finite elevations from -500 to 9000 metres"
        )
    return grid.astype(np.float32, copy=False)


def load_inputs(
    job_path: Path,
) -> tuple[dict[str, Any], Image.Image, np.ndarray, Image.Image | None]:
    """Validate the public job and load detached RGB pixels and row-major terrain."""
    job = _read_job(job_path)
    if job["schemaVersion"] != "1.0" or job["disclosure"] != "public":
        raise ManifestError("Job schemaVersion must be 1.0 and disclosure must be public")
    for name in ("title", *_CAPTIONS, *(("accuracyNote",) if "accuracyNote" in job else ())):
        limit = 80 if name == "title" else 360
        job[name] = require_text(job[name], name)
        if len(job[name]) > limit:
            raise ManifestError(f"{name} must be no more than {limit} characters")
    sources = _object(
        job["sources"], frozenset(("photo", "terrain")), "sources", frozenset(("comparison",))
    )
    try:
        base = job_path.parent.resolve(strict=True)
    except (OSError, RuntimeError, ValueError):
        raise ManifestError("Cannot resolve job directory") from None
    inputs = {key: _validate_source(value, base, key) for key, value in sources.items()}
    terrain = inputs["terrain"]
    for key, source in inputs.items():
        if source.crs != terrain.crs or source.bounds != terrain.bounds:
            raise ManifestError(f"sources.{key} must have the same CRS and bounds as terrain")
    _validate_features(job, terrain)
    grid = _load_grid(terrain)
    photo = _load_image(inputs["photo"], "sources.photo")
    comparison = (
        _load_image(inputs["comparison"], "sources.comparison") if "comparison" in inputs else None
    )
    return job, photo, grid, comparison
