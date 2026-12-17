# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""외부 호출 유한 재시도: 예외·결과 재시도, Retry-After 상한, 취소."""

from __future__ import annotations

import asyncio

import httpx
import pytest

from kortravelcommon.retrying import (
    RetryCancelled,
    RetryPolicy,
    acall_with_retries,
    call_with_retries,
)

FAST = RetryPolicy(max_attempts=3, base_seconds=1, cap_seconds=4, jitter=0)


def test_retries_transient_exception_then_succeeds() -> None:
    sleeps: list[float] = []
    calls: list[int] = []

    def attempt(number: int) -> str:
        calls.append(number)
        if number < 3:
            raise httpx.ConnectError("down")
        return "ok"

    assert call_with_retries(attempt, policy=FAST, sleep=sleeps.append) == "ok"
    assert calls == [1, 2, 3] and sleeps == [1, 2]


def test_deterministic_and_exhausted_errors_propagate() -> None:
    sleeps: list[float] = []
    with pytest.raises(ValueError):
        call_with_retries(lambda n: (_ for _ in ()).throw(ValueError("bad")), sleep=sleeps.append)
    assert sleeps == []
    with pytest.raises(httpx.ReadTimeout):
        call_with_retries(
            lambda n: (_ for _ in ()).throw(httpx.ReadTimeout("t")), policy=FAST,
            sleep=sleeps.append,
        )
    assert sleeps == [1, 2]


def _response(status: int, retry_after: str | None = None) -> httpx.Response:
    headers = {"Retry-After": retry_after} if retry_after is not None else {}
    return httpx.Response(status, headers=headers)


def test_retry_result_honours_retry_after_and_cap() -> None:
    sleeps: list[float] = []
    responses = iter([_response(429, "3"), _response(200)])
    result = call_with_retries(
        lambda n: next(responses), policy=FAST, retry_result=lambda r: r.status_code == 429,
        sleep=sleeps.append,
    )
    assert result.status_code == 200 and sleeps == [3]
    # 상류가 상한보다 오래 쉬라고 하면 기다리지 않고 마지막 결과를 돌려준다
    sleeps.clear()
    capped = RetryPolicy(max_attempts=3, base_seconds=1, cap_seconds=4, max_retry_after_seconds=10)
    result = call_with_retries(
        lambda n: _response(503, "3600"), policy=capped,
        retry_result=lambda r: r.status_code == 503, sleep=sleeps.append,
    )
    assert result.status_code == 503 and sleeps == []


def test_on_retry_and_cancel() -> None:
    seen: list[tuple[int, float]] = []
    state = {"stop": False}

    def attempt(number: int) -> str:
        state["stop"] = True
        raise httpx.ConnectError("down")

    with pytest.raises(RetryCancelled) as caught:
        call_with_retries(
            attempt, policy=FAST, cancelled=lambda: state["stop"],
            on_retry=lambda n, wait, outcome: seen.append((n, wait)), sleep=lambda s: None,
        )
    assert seen == [(1, 1)] and isinstance(caught.value.__cause__, httpx.ConnectError)


def test_broken_hooks_do_not_change_outcome() -> None:
    def boom(*args: object) -> float:
        raise RuntimeError("hook")

    responses = iter([_response(503), _response(200)])
    result = call_with_retries(
        lambda n: next(responses), policy=FAST, retry_result=lambda r: r.status_code == 503,
        retry_after=boom, on_retry=boom, sleep=lambda s: None,
    )
    assert result.status_code == 200


def test_async_variant() -> None:
    sleeps: list[float] = []

    async def sleep(seconds: float) -> None:
        sleeps.append(seconds)

    async def attempt(number: int) -> int:
        if number == 1:
            raise httpx.RemoteProtocolError("reset")
        return number

    assert asyncio.run(acall_with_retries(attempt, policy=FAST, sleep=sleep)) == 2
    assert sleeps == [1]


@pytest.mark.parametrize(
    "kwargs",
    [{"max_attempts": 0}, {"base_seconds": 0}, {"base_seconds": 5, "cap_seconds": 1},
     {"jitter": 2}, {"max_retry_after_seconds": -1}],
)
def test_policy_validation(kwargs: dict) -> None:
    with pytest.raises(ValueError):
        RetryPolicy(**kwargs)


def test_retry_after_is_a_floor_not_a_replacement() -> None:
    sleeps: list[float] = []
    responses = iter([_response(503, "0"), _response(503, "10"), _response(200)])
    policy = RetryPolicy(max_attempts=3, base_seconds=5, cap_seconds=8, jitter=0)
    result = call_with_retries(
        lambda n: next(responses), policy=policy, retry_result=lambda r: r.status_code == 503,
        sleep=sleeps.append,
    )
    assert result.status_code == 200 and sleeps == [5, 10]
