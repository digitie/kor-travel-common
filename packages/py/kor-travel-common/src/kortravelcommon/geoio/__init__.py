# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Bounded, in-memory WGS84 file interchange."""

from ._core import GeoIOError, read_geojson, write_geojson
from ._gpx import read_gpx, write_gpx
from ._shp import read_shp, write_shp

__all__ = [
    "GeoIOError",
    "read_geojson",
    "write_geojson",
    "read_gpx",
    "write_gpx",
    "read_shp",
    "write_shp",
]
