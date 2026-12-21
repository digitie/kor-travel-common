# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-map@4cbf0770 src/kortravelmap/infra/feature_identity.py
# Modified: 2026-12-21 Common Feature 모듈로 분리하고 의존 경로와 계약을 정리함
"""Validate references before application-owned alias resolution."""

from typing import Final

MAX_FEATURE_REF_LENGTH: Final[int] = 256
"""경계가 수용하는 feature 참조 문자열 최대 길이.

옛 weather batch 경계 상한(256, ADR-105로 제거)에서 이어받은 값 — legacy id는
실측 최대 수십 자, canonical UUID는 36자다.
"""


class FeatureIdentityRefError(ValueError):
    """경계가 받은 feature 참조 문자열이 형식 계약을 위반했다 (HTTP 422 대응)."""


def validate_feature_ref(ref: str) -> str:
    """경계 참조 문자열의 형식 계약 검증 — 위반 시 :class:`FeatureIdentityRefError`.

    alias canonical CHECK(``alias <> '' AND alias = btrim(alias)``)와 같은
    규칙에 길이 상한을 더한다. 통과한 문자열을 그대로 반환한다.
    """
    if not isinstance(ref, str) or not ref:
        raise FeatureIdentityRefError("feature 참조는 비어 있을 수 없습니다.")
    if ref != ref.strip():
        raise FeatureIdentityRefError(
            "feature 참조는 앞뒤 공백 없이 전달해야 합니다 (canonical alias 계약)."
        )
    if len(ref) > MAX_FEATURE_REF_LENGTH:
        raise FeatureIdentityRefError(f"feature 참조는 {MAX_FEATURE_REF_LENGTH}자 이하여야 합니다.")
    return ref
