# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""나가는 호출 입장 판정(admit) — 분 창·일일 한도·시각대 경계."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from kortravelcommon.outbound_rate import RateLimits, RateWindow, admit, rate_state_ddl

LIMITS = RateLimits(rpm=2, tpm=100, rpd=3, day_tz=ZoneInfo("America/Los_Angeles"))
T0 = datetime(2026, 12, 17, 7, 59, 0, tzinfo=UTC)  # PT 12-16 23:59


def test_minute_window_counts_requests_and_tokens() -> None:
    window = RateWindow(minute_start=T0)
    first = admit(window, now=T0, tokens=60, limits=LIMITS)
    assert first.admitted and first.window.minute_count == 1 and first.window.day == "2026-12-16"
    second = admit(first.window, now=T0 + timedelta(seconds=10), tokens=50, limits=LIMITS)
    assert not second.admitted and not second.exhausted  # TPM 초과
    assert second.wait_seconds == pytest.approx(50.5)
    third = admit(first.window, now=T0 + timedelta(seconds=10), tokens=40, limits=LIMITS)
    assert third.admitted
    fourth = admit(third.window, now=T0 + timedelta(seconds=20), tokens=0, limits=LIMITS)
    assert not fourth.admitted and fourth.wait_seconds == pytest.approx(40.5)  # RPM
    later = admit(third.window, now=T0 + timedelta(seconds=60), tokens=0, limits=LIMITS)
    assert later.admitted and later.window.minute_count == 1


def test_daily_limit_resets_at_day_tz_midnight() -> None:
    window = RateWindow(minute_start=T0, day="2026-12-16", day_count=3)
    assert admit(window, now=T0, tokens=0, limits=LIMITS).exhausted
    next_day = admit(window, now=T0 + timedelta(minutes=1), tokens=0, limits=LIMITS)
    assert next_day.admitted and next_day.window.day == "2026-12-17"
    assert next_day.window.day_count == 1


def test_oversized_call_and_clock_skew() -> None:
    window = RateWindow(minute_start=T0)
    assert admit(window, now=T0, tokens=101, limits=LIMITS).exhausted
    # 창 시작이 미래(다른 시계)여도 카운터를 지우지 않는다 — 한도를 넘지 않는다
    skewed = RateWindow(minute_start=T0 + timedelta(seconds=1), minute_count=2, day="2026-12-16")
    blocked = admit(skewed, now=T0, tokens=0, limits=LIMITS)
    assert not blocked.admitted and blocked.wait_seconds == pytest.approx(60.5)
    far = RateWindow(minute_start=T0 + timedelta(minutes=5), minute_count=2, day="2026-12-16")
    assert admit(far, now=T0, tokens=0, limits=LIMITS).admitted  # 한 창보다 먼 미래는 새 창
    naive = admit(RateWindow(minute_start=T0.replace(tzinfo=None)), now=T0, tokens=0, limits=LIMITS)
    assert naive.admitted
    with pytest.raises(ValueError):
        admit(window, now=T0, tokens=-1, limits=LIMITS)


def test_validation() -> None:
    with pytest.raises(ValueError):
        RateLimits(rpm=0, tpm=1, rpd=1)
    assert "CREATE TABLE IF NOT EXISTS app.kt_rate" in rate_state_ddl("app.kt_rate")
    for bad in ("Rate", "a;drop", "a.b.c", ""):
        with pytest.raises(ValueError):
            rate_state_ddl(bad)
