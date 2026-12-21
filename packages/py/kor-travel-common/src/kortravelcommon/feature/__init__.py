# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Feature identity and coordinates, with optional Pydantic DTOs."""

from .ids import (
    FEATURE_ID_HASH_LENGTH,
    FEATURE_UUID_NAMESPACE,
    feature_uuid_from_legacy,
    make_feature_id,
    make_feature_uuid,
)
from .point import GeoPoint
from .reference import MAX_FEATURE_REF_LENGTH, FeatureIdentityRefError, validate_feature_ref

__all__ = [
    "MAX_FEATURE_REF_LENGTH",
    "FeatureIdentityRefError",
    "validate_feature_ref",
    "FEATURE_ID_HASH_LENGTH",
    "FEATURE_UUID_NAMESPACE",
    "GeoPoint",
    "feature_uuid_from_legacy",
    "make_feature_id",
    "make_feature_uuid",
]
