# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Public marker projections. Service location keys are distinct from feature aliases."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict

from .category import PlaceCategoryCode
from .dto import FeatureKind
from .ids import make_feature_id


@dataclass(frozen=True, slots=True)
class MarkerSpec:
    """Stable marker identity independent of coordinates or administrative boundaries."""

    kind: FeatureKind
    category: str
    source_type: str
    marker_icon: str
    marker_color: str

    def feature_id(self, natural_key: str) -> str:
        if not isinstance(natural_key, str) or not natural_key.strip():
            raise ValueError("A nonempty provider key is required")
        return make_feature_id(
            bjd_code=None,
            kind=self.kind.value,
            category=self.category,
            source_type=self.source_type,
            source_natural_key=natural_key,
        )

    def fields(self, natural_key: str) -> dict[str, str]:
        """Project only marker fields. Never expose provider metadata implicitly."""
        return {
            "feature_id": self.feature_id(natural_key),
            "kind": self.kind.value,
            "category": self.category,
            "marker_icon": self.marker_icon,
            "marker_color": self.marker_color,
        }

    def matches(self, natural_key: str, mapping: Mapping[str, object]) -> bool:
        """Check the entire projection, while allowing service-specific fields."""
        try:
            expected = self.fields(natural_key)
        except ValueError:
            return False
        return all(mapping.get(key) == value for key, value in expected.items())


# A legacy state-layer discriminator, never a selectable place category.
_STATE_CATEGORY: Final = "99000000"
WEATHER_LOCATION: Final = MarkerSpec(
    FeatureKind.WEATHER, _STATE_CATEGORY, "kor-travel-weather:locations", "weather", "P-01"
)
FUEL_STATION: Final = MarkerSpec(
    FeatureKind.PLACE,
    PlaceCategoryCode.TRANSPORT_FUEL.value,
    "kor-travel-transport:transport_fuel_stations",
    "fuel",
    "P-08",
)
REST_AREA: Final = MarkerSpec(
    FeatureKind.PLACE,
    PlaceCategoryCode.TRANSPORT_REST_AREA_HIGHWAY_EX.value,
    "kor-travel-transport:transport_rest_areas",
    "fast-food",
    "P-06",
)
REST_AREA_FUEL_PRICE: Final = MarkerSpec(
    FeatureKind.PRICE,
    REST_AREA.category,
    "kor-travel-transport:transport_rest_area_fuel_prices",
    "fuel",
    "P-08",
)
AIRPORT: Final = MarkerSpec(
    FeatureKind.PLACE,
    PlaceCategoryCode.TRANSPORT_AIRPORT.value,
    "kor-travel-transport:transport_airports",
    "airport",
    "P-10",
)
HIGHWAY_INCIDENT: Final = MarkerSpec(
    FeatureKind.NOTICE,
    _STATE_CATEGORY,
    "kor-travel-transport:transport_highway_incidents",
    "roadblock",
    "P-01",
)


class WeatherFeatureFields(BaseModel):
    """Weather marker fields. Validate the provider key separately with WEATHER_LOCATION.matches."""

    model_config = ConfigDict(extra="ignore")

    feature_id: str
    kind: Literal["weather"]
    category: str
    marker_icon: str
    marker_color: str
