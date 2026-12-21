# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""WGS84 positions shared by services with different regional coverage."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from math import isfinite


def _degrees(value: float | Decimal, limit: int) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError("Expected numeric degrees")
    if isinstance(value, Decimal) and not value.is_finite():
        raise ValueError("Expected finite degrees")
    if not -limit <= value <= limit or not isfinite(value):
        raise ValueError(f"Expected degrees within ±{limit}")
    return float(value)


@dataclass(frozen=True, slots=True, init=False)
class GeoPoint:
    """Geographic position. Regional constraints belong to service adapters."""

    lon: float
    lat: float

    def __init__(self, *, lon: float | Decimal, lat: float | Decimal) -> None:
        object.__setattr__(self, "lon", _degrees(lon, 180))
        object.__setattr__(self, "lat", _degrees(lat, 90))

    def in_bounds(
        self,
        *,
        west: float | Decimal,
        south: float | Decimal,
        east: float | Decimal,
        north: float | Decimal,
    ) -> bool:
        """Inclusive ordinary bounding box. Reversed or invalid bounds never match."""
        try:
            left, right = _degrees(west, 180), _degrees(east, 180)
            bottom, top = _degrees(south, 90), _degrees(north, 90)
            return (
                west <= east
                and south <= north
                and left <= self.lon <= right
                and bottom <= self.lat <= top
            )
        except ValueError:
            return False
