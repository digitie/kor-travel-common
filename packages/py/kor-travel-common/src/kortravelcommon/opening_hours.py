# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-map@db8d4661 src/kortravelmap/dto/opening_hours.py
# Modified: 2026-12-16 — 기존 JSON 계약에 검증과 장소 현지 시각 계산, 원문 보존을 추가했다.
"""장소의 영업시간. 원문과 공급자의 open_now는 판정 근거로 해석하지 않는다.

요일은 일요일 0부터 시작한다. 주간 표시는 월요일부터 정렬한다. 명시한 날짜의
예외는 전날부터 이어진 구간까지 대체하며, 시각 판정은 시작 포함·종료 제외다.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Literal, Self, TypedDict
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator, model_validator

__all__ = [
    "OpeningTime",
    "OpeningPeriod",
    "SpecialOpeningDay",
    "FeatureOpeningHours",
    "OpeningHours",
    "InvalidResearchHours",
    "RESEARCH_HOUR_KEYS",
    "validate_research_hours",
    "decode_hours",
    "encode_hours",
    "from_day_groups",
    "evaluate_hours",
    "weekly_rows",
    "today_summary",
]

_DAY = 1440
_WEEK = 7 * _DAY
_CUTOFF = 6 * 60
_Status = Literal["open", "closed", "unknown"]
_Class = Literal["weekday", "saturday", "holiday", "sunday", "unknown"]
_Classes = Mapping[date, _Class]
_Span = tuple[int, int]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", revalidate_instances="always")


class OpeningTime(_Model):
    """장소의 현지 요일과 HHMM 시각."""

    day: int = Field(strict=True, ge=0, le=6)
    time: str = Field(pattern=r"^([01][0-9]|2[0-3])[0-5][0-9]$")

    @property
    def _minutes(self) -> int:
        return int(self.time[:2]) * 60 + int(self.time[2:])


class OpeningPeriod(_Model):
    """자정 이후 종료는 종료 요일을 명시한다. 끝이 없는 일요일 00시는 연중무휴다."""

    open: OpeningTime
    close: OpeningTime | None = None

    @model_validator(mode="after")
    def _valid_span(self) -> Self:
        if self.close is None:
            if self.open.day != 0 or self.open.time != "0000":
                raise ValueError("종료 생략은 일요일 00:00에 시작하는 24/7만 허용한다")
        elif self.duration_minutes <= 0:
            raise ValueError("같은 요일의 종료는 시작 이후여야 한다")
        return self

    @property
    def duration_minutes(self) -> int:
        if self.close is None:
            return _WEEK
        days = (self.close.day - self.open.day) % 7
        return days * _DAY + self.close._minutes - self.open._minutes


def _check_periods(periods: list[OpeningPeriod]) -> None:
    if not periods:
        return
    spans = sorted((p.open.day * _DAY + p.open._minutes, p.duration_minutes) for p in periods)
    # 토요일에서 일요일로 넘어가는 경우도 첫 구간과 비교한다.
    limit = spans[0][0] + _WEEK
    for start, duration in reversed(spans):
        if start + duration > limit:
            raise ValueError("영업 구간이 겹친다")
        limit = start


def _weekday(on: date) -> int:
    return on.isoweekday() % 7


class SpecialOpeningDay(_Model):
    """일자별 휴무 또는 대체 영업 구간. 예외일의 시작 요일은 해당 날짜와 같아야 한다."""

    date: date
    is_closed: StrictBool = False
    periods: list[OpeningPeriod] | None = None
    exceptional_hours: StrictBool = True

    @field_validator("date", mode="before")
    @classmethod
    def _date_only(cls, value: Any) -> Any:
        if (
            type(value) is date
            or isinstance(value, str)
            and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value)
        ):
            return value
        raise ValueError("예외일에 날짜가 필요하다")

    @model_validator(mode="after")
    def _valid_exception(self) -> Self:
        if self.is_closed == bool(self.periods):
            raise ValueError("휴무에는 구간이 없어야 하며 영업에는 구간이 필요하다")
        for p in self.periods or ():
            if p.open.day != _weekday(self.date) or p.close is None:
                raise ValueError("예외일 당일 시작과 명시적인 종료가 필요하다")
        _check_periods(self.periods or [])
        return self


class FeatureOpeningHours(_Model):
    """Map JSONB와 동일한 다섯 필드. open_now는 공급자가 수집 시점에 알려준 값이다."""

    timezone: str = "Asia/Seoul"
    open_now: StrictBool | None = None
    periods: list[OpeningPeriod] = Field(default_factory=list)
    special_days: list[SpecialOpeningDay] = Field(default_factory=list)
    weekday_text: list[str] = Field(default_factory=list)

    @field_validator("timezone")
    @classmethod
    def _timezone(cls, value: str) -> str:
        # 업체나 모델이 돌려준 값으로 임의 길이의 경로를 탐색하지 않는다.
        if len(value) > 128 or not re.fullmatch(r"[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+){0,4}", value):
            raise ValueError("유효한 장소 시간대가 필요하다")
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError, OSError) as exc:
            raise ValueError("유효한 장소 시간대가 필요하다") from exc
        return value

    @model_validator(mode="after")
    def _valid_schedule(self) -> Self:
        _check_periods(self.periods)
        if len({s.date for s in self.special_days}) != len(self.special_days):
            raise ValueError("같은 날짜에 예외를 여러 번 지정할 수 없다")
        return self


class _DayGroups(_Model):
    weekday_open: str | None = None
    weekday_close: str | None = None
    saturday_open: str | None = None
    saturday_close: str | None = None
    holiday_open: str | None = None
    holiday_close: str | None = None

    def span(self, kind: _Class) -> _Span | None:
        if kind not in ("weekday", "saturday", "holiday"):
            return None
        start = _measured_minutes(getattr(self, f"{kind}_open"))
        end = _measured_minutes(getattr(self, f"{kind}_close"))
        if start is None or end is None or start == _DAY or start == end:
            return None
        return start, end + _DAY if end < start else end


def _measured_minutes(raw: str | None) -> int | None:
    """측정 원문은 별도로 유지한다. 24:00은 종료로만 사용할 수 있다."""
    match = re.fullmatch(r"([01]?[0-9]|2[0-3]):?([0-5][0-9])|24:?00", (raw or "").strip())
    if match is None:
        return None
    if match[1] is None:
        return _DAY
    return int(match[1]) * 60 + int(match[2])


class OpeningHours(FeatureOpeningHours):
    """원문, 일부만 알려진 일정, 날짜 분류별 측정값이 필요한 경우의 확장 저장 형식."""

    source_text: str | None = None
    partial: StrictBool = False
    day_groups: _DayGroups | None = None

    @model_validator(mode="after")
    def _one_schedule(self) -> Self:
        if self.day_groups is not None and self.periods:
            raise ValueError("날짜 분류별 측정값과 주간 구간은 동시에 지정할 수 없다")
        return self


RESEARCH_HOUR_KEYS = frozenset({"timezone", "periods", "special_days", "partial"})


class InvalidResearchHours(ValueError):
    """조사 결과에 필요한 필드가 없거나 저장 전용 필드를 포함한다."""


def validate_research_hours(value: object, *, require_partial: bool) -> dict[str, Any]:
    """모델 기본값을 적용하기 전에 누락을 검사하고 명시한 키만 돌려준다."""
    if (
        not isinstance(value, dict)
        or value.keys() - RESEARCH_HOUR_KEYS
        or (require_partial and "partial" not in value)
        or not value.get("timezone")
        or not (value.get("periods") or value.get("special_days"))
    ):
        raise InvalidResearchHours("영업시간 형식이 올바르지 않습니다.")
    return OpeningHours.model_validate(value).model_dump(mode="json", exclude_unset=True)


def from_day_groups(
    *,
    weekday_open: str | None = None,
    weekday_close: str | None = None,
    saturday_open: str | None = None,
    saturday_close: str | None = None,
    holiday_open: str | None = None,
    holiday_close: str | None = None,
    source_text: str | None = None,
    timezone: str = "Asia/Seoul",
) -> OpeningHours:
    """측정한 시간쌍만 사용한다. 빈 값이나 같은 시작·종료로 휴무나 24시간을 추정하지 않는다."""
    return OpeningHours(
        timezone=timezone,
        source_text=source_text,
        day_groups=_DayGroups(
            weekday_open=weekday_open,
            weekday_close=weekday_close,
            saturday_open=saturday_open,
            saturday_close=saturday_close,
            holiday_open=holiday_open,
            holiday_close=holiday_close,
        ),
    )


def decode_hours(value: object) -> FeatureOpeningHours:
    """JSON 객체를 검증한다. 기존 Map 자료는 확장 필드를 붙이지 않고 되돌린다."""
    if isinstance(value, OpeningHours) or (
        isinstance(value, Mapping) and {"source_text", "partial", "day_groups"}.intersection(value)
    ):
        return OpeningHours.model_validate(value)
    return FeatureOpeningHours.model_validate(value)


def encode_hours(hours: FeatureOpeningHours) -> dict[str, Any]:
    """저장 직전에 다시 검증한다. 표시 문자열과 조회 시점 판정은 저장하지 않는다."""
    return decode_hours(hours).model_dump(mode="json")


@dataclass(frozen=True)
class _Day:
    # 당일 자정 기준 분. 음수 시작은 전날부터 이어진 구간이다.
    spans: list[_Span]
    complete: bool
    uncertain_until: int

    def text(self) -> str:
        parts = []
        for start, end in self.spans:
            if start < 0 and end < _CUTOFF:
                continue
            if end >= 2 * _DAY:
                end = _DAY
            if start <= 0 and end == _DAY:
                return "24시간"
            finish = "익일 " + _clock(end - _DAY) if end > _DAY else _clock(end)
            parts.append(f"{_clock(max(0, start))}~{finish}")
        if parts:
            return " · ".join(parts)
        return "휴무" if self.complete else "정보 없음"


def _clock(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _day(
    hours: FeatureOpeningHours,
    day: int,
    on: date | None = None,
    classes: _Classes | None = None,
) -> _Day:
    """날짜가 없으면 예외를 적용하지 않는 주간 표다. 분류는 날짜별로 독립 적용한다."""
    exceptions = {s.date.toordinal(): s for s in hours.special_days} if on else {}
    ordinal = on.toordinal() if on else 0
    groups = hours.day_groups if isinstance(hours, OpeningHours) else None
    partial = isinstance(hours, OpeningHours) and hours.partial
    complete = bool(hours.periods) and not partial
    spans: list[_Span] = []
    uncertain_until = 0
    for offset in range(7):
        weekday = (day - offset) % 7
        special = exceptions.get(ordinal - offset)
        shift = offset * _DAY
        if special:
            if offset == 0:
                complete = True
            periods = special.periods or []
        elif groups is not None:
            if offset > 1:
                continue
            regular: _Class = (
                "sunday" if weekday == 0 else "saturday" if weekday == 6 else "weekday"
            )
            kind = regular
            if on:
                if ordinal <= offset:
                    continue
                kind = (classes or {}).get(date.fromordinal(ordinal - offset), "unknown")
            pair = groups.span(kind)
            if offset == 0:
                complete = pair is not None and not partial
            elif on and kind != "unknown" and pair is None:
                # 전날의 종료가 불명확하면 오늘 개장 전에도 연장 영업일 수 있다.
                # 알려진 당일 영업 구간이 겹치면 아래 판정에서 영업으로 확정한다.
                uncertain_until = _DAY
            elif on and kind == "unknown":
                # 전날의 날짜 분류가 빠진 경우 가능한 야간 영업이 끝나기 전에는
                # 오늘의 시작 시각만으로 영업 종료를 확정할 수 없다.
                candidates: tuple[_Class, ...] = ("holiday", regular)
                for candidate in candidates:
                    possible = groups.span(candidate)
                    if possible:
                        uncertain_until = max(uncertain_until, possible[1] - _DAY)
                    elif candidate != "sunday" and (
                        getattr(groups, f"{candidate}_open") is not None
                        or getattr(groups, f"{candidate}_close") is not None
                    ):
                        # 일부만 제공된 전날 일정은 야간 영업 가능성을 배제하지 않는다.
                        uncertain_until = _DAY
            if pair and pair[1] > shift:
                spans.append((pair[0] - shift, pair[1] - shift))
            continue
        else:
            periods = hours.periods
        for period in periods:
            if period.close is None:
                if offset == 0:
                    spans.append((0, _DAY))
            elif period.open.day == weekday:
                start = period.open._minutes - shift
                end = start + period.duration_minutes
                if end > 0:
                    spans.append((start, end))
        if special:
            # 대체 일정은 이전에 시작한 영업을 끊는다.
            break

    # 다음 날 예외가 있으면 오늘 표시하는 익일 종료도 자정에서 끊는다.
    if ordinal + 1 in exceptions:
        spans = [(start, min(end, _DAY)) for start, end in spans]
    return _Day(sorted(spans), complete, uncertain_until)


class _Row(TypedDict):
    day: int
    label: str
    text: str


def weekly_rows(hours: FeatureOpeningHours) -> list[_Row]:
    """월~일 기본 일정. 공휴일 측정값은 일요일에 대입하지 않는다."""
    return [
        {"day": day, "label": "일월화수목금토"[day] + "요일", "text": _day(hours, day).text()}
        for day in (1, 2, 3, 4, 5, 6, 0)
    ]


class _Summary(TypedDict):
    date: str
    status: _Status
    text: str
    carry_until: str | None


def today_summary(
    hours: FeatureOpeningHours, at: datetime, *, date_classes: _Classes | None = None
) -> _Summary:
    """현지 오늘의 표시와 실제 상태. 새벽에 이어지는 전날 영업은 carry_until로 구별한다.

    날짜 분류 자료는 해당 현지 날짜의 weekday·saturday·holiday를 호출자가 명시한다.
    sunday·unknown 또는 누락은 미확정이다. 전날부터 이어지면 전날 분류도 필요하다.
    """
    if at.utcoffset() is None:
        raise ValueError("시간대를 포함한 조회 시각이 필요하다")
    local = at.astimezone(ZoneInfo(hours.timezone))
    on = local.date()
    minute = local.hour * 60 + local.minute
    schedule = _day(hours, _weekday(on), on, date_classes)
    known = schedule.complete and minute >= schedule.uncertain_until
    status: _Status = "closed" if known else "unknown"
    carry = None
    for start, end in schedule.spans:
        if start <= minute < end:
            status = "open"
            if start < 0 and end < _CUTOFF:
                carry = _clock(end)
    return {"date": on.isoformat(), "status": status, "text": schedule.text(), "carry_until": carry}


def evaluate_hours(
    hours: FeatureOpeningHours, at: datetime, *, date_classes: _Classes | None = None
) -> _Status:
    """공급자 스냅샷과 독립적으로 조회한 순간의 실제 영업 여부를 계산한다."""
    return today_summary(hours, at, date_classes=date_classes)["status"]
