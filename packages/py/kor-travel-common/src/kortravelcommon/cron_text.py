# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""cron 식을 관리 화면에 보일 한국어로 바꾼다(표준 라이브러리만).

자주 쓰는 모양만 풀어 쓴다. 그 밖의 식은 틀리게 설명하지 않고 식을 그대로 보인다.
"""

from __future__ import annotations

from .cron_period import _MONTH_NAMES, _parse_field, cron_expressions, cron_period

__all__ = ["describe_cron", "describe_seasons"]

_WEEKDAYS = ("일", "월", "화", "수", "목", "금", "토")


def _times(minutes: list[int], hours: list[int]) -> str:
    if len(hours) == 24:
        if len(minutes) == 1:
            return "매시 정각" if minutes[0] == 0 else f"매시 {minutes[0]}분"
        steps = {b - a for a, b in zip(minutes, minutes[1:], strict=False)}
        if len(steps) == 1 and 60 % (step := steps.pop()) == 0 and len(minutes) == 60 // step:
            start = f", {minutes[0]}분부터" if minutes[0] else ""
            return f"{step}분마다{start}"
        return "매시 " + "·".join(f"{m}분" for m in minutes)
    if len(minutes) != 1:
        return ""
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
    if cron_period(cron) is None or cron.strip().startswith(("[", "@")):
        return f"cron {cron}"
    minute, hour, day, month, weekday = cron.split()
    times = _times(sorted(_parse_field(minute, 0, 59)), sorted(_parse_field(hour, 0, 23)))
    if not times:
        return f"cron {cron}"
    if day == month == weekday == "*":
        return f"매일 {times}" if ":" in times else times
    if day == month == "*":
        if not all(part.isdigit() for part in weekday.split(",")):
            return f"cron {cron}"
        names = sorted({int(part) % 7 for part in weekday.split(",")}, key=lambda d: (d or 7))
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
    months = "·".join(f"{m}월" for m in sorted(_parse_field(month, 1, 12)))
    return f"해마다 {months} {days} {times}"
