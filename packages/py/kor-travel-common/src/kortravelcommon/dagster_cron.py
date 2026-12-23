# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""cron 식을 Dagster의 해석기로 한 번 더 읽어 `cron_period`의 계산과 같은지 본다.

최소 간격과 하루 호출 수는 `cron_period`로 계산하고 실행은 Dagster가 한다. 둘이 같은 식을 다르게
읽으면 검사한 것과 다르게 돌고, Dagster가 거절하는 식은 그 앱의 코드 위치를 통째로 멈춘다.

Dagster가 있으면 그것을 쓰고, 없으면 Dagster가 안에 담아 쓰는 것과 같은 `croniter`를 쓴다. Dagster를
설치하지 않은 API는 `kor-travel-common[cron]`으로 설치한다.
"""

from __future__ import annotations

import importlib
import sys
from collections.abc import Callable, Sequence
from datetime import date, timedelta
from functools import cache
from typing import Any

from .cron_period import cron_fields

__all__ = ["CronInterpreterMissing", "cron_interpreter", "reads_like_dagster"]

type _Expand = Callable[[str], tuple[Any, ...]]

_FIRST_DAY = date(2026, 1, 1)
_DAYS = 400


class CronInterpreterMissing(RuntimeError):
    def __init__(self) -> None:
        super().__init__(
            "수집 주기를 바꾸려면 dagster나 croniter가 필요합니다: "
            "pip install 'kor-travel-common[cron]'"
        )


def _from_dagster() -> _Expand:
    schedules = importlib.import_module("dagster._utils.schedules")

    def expand(cron: str) -> tuple[Any, ...]:
        if not schedules.is_valid_cron_string(cron):
            raise ValueError(cron)
        return schedules.CroniterShim.expand(cron)

    return expand


def _from_croniter() -> _Expand:
    croniter = importlib.import_module("croniter").croniter

    def expand(cron: str) -> tuple[Any, ...]:
        # Dagster의 is_valid_cron_string과 같은 검사다. 2월 30일이나 31일만 적은 식은 요일을 함께
        # 적어 도는 날이 있어도 Dagster가 거절하고, croniter는 받는다.
        if not croniter.is_valid(cron):
            raise ValueError(cron)
        expanded = croniter.expand(cron)
        parts = expanded[0]
        if len(parts) != 5 or (parts[3] == [2] and parts[2] in ([30], [31])):
            raise ValueError(cron)
        return expanded

    return expand


@cache
def cron_interpreter() -> _Expand:
    """이미 읽은 Dagster, croniter, Dagster 순으로 고른다. API가 Dagster를 새로 읽지 않게 한다."""
    order = [_from_croniter, _from_dagster]
    if "dagster" in sys.modules:
        order.reverse()
    for build in order:
        try:
            return build()
        except ImportError:
            continue
    raise CronInterpreterMissing


def _values(part: Sequence[Any], low: int, high: int) -> set[int]:
    return set(range(low, high + 1)) if list(part) == ["*"] else {int(value) for value in part}


def reads_like_dagster(cron: str) -> bool:
    """Dagster가 받고, 실행 시각도 `cron_period`와 같게 읽는 cron 하나인지."""
    expand = cron_interpreter()
    try:
        ours = cron_fields(cron)
        parts, nth, *_ = expand(cron)
        if len(parts) != 5 or nth:
            return False
        minutes, hours = _values(parts[0], 0, 59), _values(parts[1], 0, 23)
        days, months = _values(parts[2], 1, 31), _values(parts[3], 1, 12)
        weekdays = {value % 7 for value in _values(parts[4], 0, 6)}
    except ValueError:
        return False
    if minutes != set(ours.minutes) or hours != set(ours.hours):
        return False
    any_day, any_weekday = list(parts[2]) == ["*"], list(parts[4]) == ["*"]

    def theirs(day: date) -> bool:
        by_day, by_weekday = day.day in days, day.isoweekday() % 7 in weekdays
        either = not any_day and not any_weekday
        return day.month in months and (
            by_day or by_weekday if either else by_day and by_weekday
        )

    calendar = [_FIRST_DAY + timedelta(days=offset) for offset in range(_DAYS)]
    return all(theirs(day) == ours.on(day) for day in calendar) and any(map(theirs, calendar))
