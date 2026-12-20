# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import json
import math
from functools import wraps

LIMIT = 16 * 1024**2


class GeoIOError(ValueError):
    """Unsupported, invalid or oversized input."""


def require(condition, message):
    if not condition:
        raise GeoIOError(message)


def bounded(data):
    require(isinstance(data, bytes) and len(data) <= LIMIT, "Expected at most 16 MiB of bytes")
    return data


def codec(fn):
    @wraps(fn)
    def checked(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except GeoIOError:
            raise
        except ImportError as exc:
            raise ImportError("Install kor-travel-common[geo]") from exc
        except Exception as exc:
            # XML, ZIP, DBF and CRS libraries raise different format errors.
            raise GeoIOError(f"{fn.__name__}: invalid data") from exc

    return checked


def position(p):
    require(
        isinstance(p, list)
        and len(p) in (2, 3)
        and all(type(v) in (float, int) and math.isfinite(v) for v in p)
        and abs(p[0]) <= 180
        and abs(p[1]) <= 90,
        "Invalid WGS84 position",
    )
    return p


def coordinates(kind, c):
    if kind == "Point":
        return position(c)
    child = {
        "MultiPoint": "Point",
        "LineString": "Point",
        "MultiLineString": "LineString",
        "Polygon": "LineString",
        "MultiPolygon": "Polygon",
    }[kind]
    require(isinstance(c, list) and c, "Empty geometry")
    if kind == "LineString":
        require(len(c) >= 2, "Short line")
    for part in c:
        coordinates(child, part)
        if kind == "Polygon":
            require(len(part) >= 4 and part[0] == part[-1], "Invalid polygon ring")


def collection(features):
    return {"type": "FeatureCollection", "features": features}


def feature(kind, c, props):
    return {"type": "Feature", "geometry": {"type": kind, "coordinates": c}, "properties": props}


def validate(obj):
    if obj["type"] == "Feature":
        obj = collection([obj])
    require(
        obj["type"] == "FeatureCollection"
        and isinstance(obj["features"], list)
        and "crs" not in obj,
        "Expected WGS84 FeatureCollection",
    )
    for item in obj["features"]:
        geom = item["geometry"]
        require(
            item["type"] == "Feature"
            and isinstance(item["properties"], dict)
            and "crs" not in item
            and "crs" not in geom,
            "Invalid feature",
        )
        coordinates(geom["type"], geom["coordinates"])
    return obj


@codec
def write_geojson(collection: dict) -> bytes:
    return bounded(
        json.dumps(
            validate(collection), ensure_ascii=False, separators=(",", ":"), allow_nan=False
        ).encode()
    )


@codec
def read_geojson(data: bytes) -> dict:
    obj = validate(json.loads(bounded(data).decode("utf-8-sig")))
    write_geojson(obj)  # also reject non-finite properties and oversized normalized output
    return obj
