# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""호출자별 지수 간격·HTTP 헤더·DB 오류 정책 경계를 검증한다."""

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from kortravelcommon.backoff import (
    bridge_backoff,
    exponential_delay,
    retry_after_integer,
    retry_after_number,
    retry_after_seconds,
)
from kortravelcommon.pg_errors import driver_sqlstate, explicit_pg_chain, original_sqlstate


def test_exponential_delay_is_zero_based_and_jitter_free():
    assert [exponential_delay(0.5, i, cap=3) for i in range(5)] == [0.5, 1, 2, 3, 3]
    assert exponential_delay(0, 3) == 0
    assert exponential_delay(5, 0, cap=1) == 1
    assert exponential_delay(1, 10000, cap=30) == 30
    assert exponential_delay(1, 65) == 2**65


@pytest.mark.parametrize("raw", [None, " 3", "3 ", "-1", "+3", "３", "2.1", "1_2", "9" * 5000])
def test_strict_integer_header_rejects_noncanonical_input(raw):
    assert retry_after_integer(raw) is None


def test_bridge_reports_current_before_doubling_and_caps_at_one_minute():
    current = 1.0
    waits = []
    for _ in range(8):
        delay, current = bridge_backoff(current)
        waits.append(delay)
    assert waits == [1, 2, 4, 8, 16, 32, 60, 60]


def test_sdk_hint_is_numeric_finite_and_nonnegative():
    assert retry_after_number(0) == 0
    assert retry_after_number(1.75) == 1.75
    for invalid in (True, "2", -1, float("nan"), float("inf"), 10**400):
        assert retry_after_number(invalid) is None


def test_integer_ranges_are_rejected_without_clamping():
    assert retry_after_integer("0", minimum=1) is None
    assert retry_after_integer("000000000001", minimum=1) == 1
    assert retry_after_integer("300", maximum=300) == 300
    assert retry_after_integer("301", maximum=300) is None
    assert retry_after_integer(" -2 ", ascii_digits_only=False) == -2
    assert retry_after_integer("1_2", ascii_digits_only=False) == 12


def test_naive_dates_require_opt_in_and_preserve_fractional_seconds():
    now = datetime(2026, 12, 14, microsecond=250000, tzinfo=UTC)
    raw = "Mon, 14 Dec 2026 00:00:01"
    assert retry_after_seconds(raw, now=now) is None
    assert retry_after_seconds(raw, now=now, assume_utc=True) == 0.75
    assert retry_after_seconds(raw + " GMT", now=now) == 0.75
    assert retry_after_seconds("Sun, 13 Dec 2026 00:00:00 GMT", now=now) == 0
    assert retry_after_seconds("1234567890") is None


def test_direct_driver_policy_does_not_follow_incidental_context():
    exc = RuntimeError("private")
    exc.__context__ = TimeoutError()
    exc.orig = SimpleNamespace(pgcode="40001")
    assert original_sqlstate(exc) is None
    assert original_sqlstate(exc, pgcode=True) == "40001"
    exc.orig.sqlstate = "23505"
    assert original_sqlstate(exc, pgcode=True) == "23505"
    assert driver_sqlstate(exc) is None


def test_explicit_chain_is_ordered_bounded_and_cycle_safe():
    exc, orig, cause = RuntimeError(), ValueError(), TimeoutError()
    exc.orig = orig
    exc.__context__ = OSError()
    orig.orig = exc
    orig.__cause__ = cause
    assert list(explicit_pg_chain(exc)) == [exc, orig]
    assert list(explicit_pg_chain(exc, limit=1)) == [exc]
    assert list(explicit_pg_chain(exc, skip_seen_orig=True)) == [exc, orig, cause]
