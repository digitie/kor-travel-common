# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
from decimal import Decimal
from uuid import UUID

import pytest

from kortravelcommon.feature import (
    FeatureIdentityRefError,
    GeoPoint,
    feature_uuid_from_legacy,
    make_feature_id,
    make_feature_uuid,
    validate_feature_ref,
)


def test_existing_address_and_identity() -> None:
    alias = make_feature_id(
        bjd_code="1168010100",
        kind="place",
        category="PLACE_RESTAURANT",
        source_type="krex_rest_area",
        source_natural_key="RA00012",
    )
    assert alias == "f_1168010100_p_5e5e9954c7b19d9e"
    assert feature_uuid_from_legacy(alias) == UUID("51e0a250-9a75-5ad0-bafe-e4b3823365b4")
    assert make_feature_uuid().version == 7


def test_geographic_bounds() -> None:
    p = GeoPoint(lon=Decimal("127.1"), lat=43)
    assert p.in_bounds(west=127.1, east=128, south=42, north=43)
    assert not p.in_bounds(west=128, east=127, south=42, north=43)
    assert not p.in_bounds(west=float("nan"), east=127, south=42, north=43)
    assert not p.in_bounds(west=-180, east=180, south=-90, north=42)
    assert GeoPoint(lon=180, lat=-90).in_bounds(west=-180, east=180, south=-90, north=90)


@pytest.mark.parametrize(
    "bad",
    [
        None,
        True,
        "37",
        float("nan"),
        float("-inf"),
        Decimal("sNaN"),
        181,
        10**500,
        Decimal("180.00000000000001"),
    ],
)
def test_reject_bad_degree_values(bad: object) -> None:
    with pytest.raises(ValueError):
        GeoPoint(lon=bad, lat=0)
    with pytest.raises(ValueError):
        GeoPoint(lon=0, lat=bad)


def test_legacy_alias_fixture() -> None:
    alias = "f_1168010100_p_3c0c2820e96d28d3"
    canonical = "4232803d-a8a7-57c2-b80b-e13ca8fa1a2a"
    assert str(feature_uuid_from_legacy(alias)) == canonical
    for value in [alias, canonical, "feature:레거시-한글-id", "x" * 256]:
        assert validate_feature_ref(value) == value
    for bad in ["", " abc", "abc ", "x" * 257]:
        with pytest.raises(FeatureIdentityRefError):
            validate_feature_ref(bad)


def test_inverted_decimal_bounds() -> None:
    point = GeoPoint(lon=127, lat=37)
    assert not point.in_bounds(west=Decimal("127.000000000000001"), east=127, south=37, north=37)
    assert not point.in_bounds(west=127, east=127, south=Decimal("37.000000000000001"), north=37)
