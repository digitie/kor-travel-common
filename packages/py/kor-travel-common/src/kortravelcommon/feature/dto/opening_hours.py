# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-map@4cbf0770 src/kortravelmap/dto/opening_hours.py
# Modified: 2026-12-21 Common Feature 모듈로 분리하고 의존 경로와 계약을 정리함
"""장소·행사 공용 영업시간. 저장 형식과 시각 판정은 Common에서 관리한다."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime
from typing import Annotated, Literal, TypeAlias

from pydantic import PlainSerializer, ValidationError

from kortravelcommon.opening_hours import (
    FeatureOpeningHours,
    OpeningHours,
    OpeningPeriod,
    OpeningTime,
    SpecialOpeningDay,
    decode_hours,
    encode_hours,
    evaluate_hours,
)

__all__ = [
    "OpeningTime",
    "OpeningPeriod",
    "SpecialOpeningDay",
    "FeatureOpeningHours",
    "OpeningHours",
    "StoredHours",
    "opening_status",
]

# 구형 다섯 필드에는 확장 기본값을 덧붙이지 않고, 확장형은 저장 시 잘리지 않게 한다.
# `type` 문으로 바꾸면 OpenAPI에 StoredHours라는 새 스키마가 생겨 앱 계약이 달라진다.
StoredHours: TypeAlias = Annotated[  # noqa: UP040
    FeatureOpeningHours | OpeningHours, PlainSerializer(encode_hours, when_used="json")
]


def opening_status(
    detail: Mapping[str, object],
    at: datetime,
    *,
    date_classes: Mapping[date, Literal["weekday", "saturday", "sunday", "holiday", "unknown"]]
    | None = None,
) -> Literal["open", "closed", "unknown"]:
    """재정의가 반영된 조회용 detail에서 판정한다. 옛 모순 자료는 원형을 두고 미상으로 본다."""
    value = detail.get("business_hours", detail.get("opening_hours"))
    if value is None:
        return "unknown"
    try:
        hours = decode_hours(value)
    except ValidationError:
        return "unknown"
    return evaluate_hours(hours, at, date_classes=date_classes)
