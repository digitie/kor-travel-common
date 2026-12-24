# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""cron 식을 관리 화면에 보일 한국어로 바꾼다(표준 라이브러리만).

자주 쓰는 모양만 풀어 쓴다. 그 밖의 식은 틀리게 설명하지 않고 식을 그대로 보인다.
"""

from __future__ import annotations

from .cron_period import _DOW_NAMES, _MONTH_NAMES, _parse_field, cron_expressions, cron_period

__all__ = ["describe_cron", "describe_seasons"]

_WEEKDAYS = ("일", "월", "화", "수", "목", "금", "토")


def _every(minutes: list[int]) -> str:
    """한 시간을 고르게 나누면 ``5분마다``. 아니면 빈 글자다."""
    steps = {b - a for a, b in zip(minutes, minutes[1:], strict=False)}
    if len(steps) != 1 or 60 % (step := steps.pop()) or len(minutes) != 60 // step:
        return ""
    return f"{step}분마다" + (f", {minutes[0]}분부터" if minutes[0] else "")


def _hours(hours: list[int]) -> str:
    """셋 이상 이어진 시는 ``8~20시``로 줄인다."""
    runs: list[list[int]] = []
    for hour in hours:
        if runs and hour == runs[-1][-1] + 1:
            runs[-1].append(hour)
        else:
            runs.append([hour])
    return ", ".join(
        f"{run[0]}~{run[-1]}시" if len(run) > 2 else ", ".join(f"{h}시" for h in run)
        for run in runs
    )


def _times(minutes: list[int], hours: list[int]) -> str:
    if len(hours) == 24:
        if len(minutes) == 1:
            return "매시 정각" if minutes[0] == 0 else f"매시 {minutes[0]}분"
        if every := _every(minutes):
            return every
        if len(minutes) > 3 and (every := _every(minutes[:-1])):
            return f"{every}, {minutes[-1]}분에 한 번 더"
        return "매시 " + "·".join(f"{m}분" for m in minutes)
    if len(minutes) != 1:
        if len(minutes) > 2 and (every := _every(minutes)):
            return f"{_hours(hours)}에 {every}"
        names = ["정각" if m == 0 else f"{m}분" for m in minutes]
        if len(names) == 2:
            return f"{_hours(hours)}의 {names[0]}과 {names[1]}"
        return f"{_hours(hours)}의 {', '.join(names)}"
    minute = minutes[0]
    if len(hours) == 1:
        return f"{hours[0]:02d}:{minute:02d}"
    steps = {b - a for a, b in zip(hours, hours[1:], strict=False)}
    tail = "" if minute == 0 else f", {minute}분"
    if len(steps) == 1 and len(hours) > 3:
        step = steps.pop()
        if 24 % step == 0 and len(hours) == 24 // step:
            return f"{hours[0]}시부터 {step}시간마다{tail}"
    return f"하루 {len(hours)}번, " + "·".join(f"{h}시" for h in hours) + tail


def _month_text(months: set[int]) -> str:
    """이어진 달은 ``5~10월``, 해를 넘기면 ``11~4월``로 적는다."""
    ordered = sorted(months)
    starts = [m for m in ordered if (m - 2) % 12 + 1 not in months]
    if len(starts) != 1:
        return "·".join(f"{m}월" for m in ordered)
    last = (starts[0] + len(ordered) - 2) % 12 + 1
    return f"{starts[0]}월" if len(ordered) == 1 else f"{starts[0]}~{last}월"


def describe_seasons(cron: str) -> list[tuple[frozenset[int], str]]:
    """달을 나눠 주기가 다른 일정이면 (달, 말) 목록을, 아니면 빈 목록을 돌려준다.

    달이 겹치는 목록은 계절별 주기가 아니므로 빈 목록이다.
    """
    if cron_period(cron) is None or len(parts := cron_expressions(cron)) < 2:
        return []
    found, seen = [], set()
    for part in parts:
        fields = part.split()
        if len(fields) != 5:
            return []
        months = _parse_field(fields[3], 1, 12, _MONTH_NAMES)
        said = describe_cron(" ".join([*fields[:3], "*", fields[4]]))
        if months & seen or said.startswith("cron"):
            return []
        seen |= months
        found.append((frozenset(months), f"{_month_text(months)} {said}"))
    return found


def describe_cron(cron: str) -> str:
    """예: ``45 2-22/4 * * *`` → ``2시부터 4시간마다, 45분``."""
    if seasons := describe_seasons(cron):
        return ", ".join(text for _, text in seasons)
    if cron.strip().startswith(("[", "@")) or len(fields := cron.split()) != 5:
        return f"cron {cron}"
    minute, hour, day, month, weekday = fields
    leap = day == "29" and month.lower() in ("2", "02", "feb") and weekday == "*"
    # 2월 29일만 도는 식은 간격을 정할 수 없다. 나머지 칸은 다른 달로 바꿔 확인한다.
    if cron_period(f"{minute} {hour} {day} 1 *" if leap else cron) is None:
        return f"cron {cron}"
    minutes, hours = sorted(_parse_field(minute, 0, 59)), sorted(_parse_field(hour, 0, 23))
    months = _parse_field(month, 1, 12, _MONTH_NAMES)
    if len(months) == 12:  # `*/1`과 `1-12`도 모든 달이다.
        month = "*"
    # 모든 날을 다르게 적은 것. 둘 다 적으면 cron이 둘 중 하나로 읽으므로 하나만 적었을 때 바꾼다.
    if weekday == "*" and len(_parse_field(day, 1, 31)) == 31:
        day = "*"
    if day == "*" and len({part % 7 for part in _parse_field(weekday, 0, 7, _DOW_NAMES)}) == 7:
        weekday = "*"
    times = _times(minutes, hours)
    if leap:
        return f"윤년의 2월 29일 {times}"
    if day == weekday == "*":
        said = f"매일 {times}" if len(hours) < 24 and (
            len(hours) == 1 or len(minutes) > 1
        ) else times
        if month == "*":
            return said
        return f"{_month_text(months)} {said}"
    if day == month == "*":
        if "*" in weekday or "/" in weekday:
            return f"cron {cron}"
        names = sorted(
            {part % 7 for part in _parse_field(weekday, 0, 7, _DOW_NAMES)}, key=lambda d: d or 7
        )
        return f"매주 {'·'.join(_WEEKDAYS[d] for d in names)}요일 {times}"
    if weekday != "*":
        return f"cron {cron}"
    if day.startswith("*/") and month == "*":
        # cron의 */N은 달마다 1일부터 다시 세므로 "N일마다"라고 쓰면 월말에 틀린다.
        return f"매월 1일부터 {day[2:]}일 간격 {times}"
    if day == "*" or not all(p.isdigit() for p in day.replace("-", ",").split(",")):
        return f"cron {cron}"
    days = day.replace("-", "~").replace(",", "·") + "일"
    if month == "*":
        return f"매월 {days} {times}"
    return f"해마다 {'·'.join(f'{m}월' for m in sorted(months))} {days} {times}"
