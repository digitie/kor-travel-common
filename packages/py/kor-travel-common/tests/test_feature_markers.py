# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Existing Map state aliases from 4cbf0770, with provider key A1."""

import pytest
from pydantic import ValidationError

from kortravelcommon.feature.category import is_known_category_code
from kortravelcommon.feature.markers import (
    AIRPORT,
    FUEL_STATION,
    HIGHWAY_INCIDENT,
    REST_AREA,
    REST_AREA_FUEL_PRICE,
    WEATHER_LOCATION,
    MarkerSpec,
    WeatherFeatureFields,
)


@pytest.mark.parametrize(
    ("spec", "alias", "kind", "category", "icon", "color"),
    [
        (WEATHER_LOCATION, "f_global_w_f9d6d3b6a142abc6", "weather", "99000000", "weather", "P-01"),
        (FUEL_STATION, "f_global_p_614f12c2cb2ec554", "place", "06020000", "fuel", "P-08"),
        (REST_AREA, "f_global_p_dc76e45c7ff8ba91", "place", "06040101", "fast-food", "P-06"),
        (REST_AREA_FUEL_PRICE, "f_global_p_a638e54acaee5218", "price", "06040101", "fuel", "P-08"),
        (
            HIGHWAY_INCIDENT,
            "f_global_n_c6ee8b389d567d2f",
            "notice",
            "99000000",
            "roadblock",
            "P-13",
        ),
        (AIRPORT, "f_global_p_5e6f86d885930eb3", "place", "06050000", "airport", "P-10"),
    ],
)
def test_legacy_markers(
    spec: MarkerSpec, alias: str, kind: str, category: str, icon: str, color: str
) -> None:
    fields = spec.fields("A1")
    assert fields == dict(
        feature_id=alias, kind=kind, category=category, marker_icon=icon, marker_color=color
    )
    assert spec.matches("A1", {**fields, "extra": None})
    assert not spec.matches("A2", fields)
    assert not spec.matches("bad|key", fields)
    for key in fields:
        assert not spec.matches("A1", {k: v for k, v in fields.items() if k != key})
        assert not spec.matches("A1", {**fields, key: "invalid"})
    assert is_known_category_code(category) == (kind in ("place", "price"))


def test_weather_does_not_include_other_service_fields() -> None:
    fields = WEATHER_LOCATION.fields("A1")
    model = WeatherFeatureFields.model_validate({**fields, "raw_refs": []})
    assert model.model_dump() == fields
    with pytest.raises(ValidationError):
        WeatherFeatureFields.model_validate(HIGHWAY_INCIDENT.fields("A1"))
    with pytest.raises(ValueError):
        WEATHER_LOCATION.fields("  ")
