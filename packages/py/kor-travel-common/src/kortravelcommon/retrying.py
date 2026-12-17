# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
# Origin: kor-travel-concierge@6944497 backend/ktc/etl/gemini_client.py·deepseek_client.py(재시도 루프),
#   backend/ktc/etl/youtube_client.py; kor-travel-map@b4489a1d7
#   packages/kor-travel-map-dagster/src/kortravelmap/dagster/upstream_retry.py(retry_upstream)
# Derived-From: generate_content 재시도 루프, retry_upstream
# Modified: 2026-12-17 — HTTP 라이브러리와 무관한 호출 하나의 재시도로 일반화했다. 판정은
#   `provider_errors`, 간격은 `backoff`에 맡긴다.
"""외부 호출 하나의 유한 재시도(표준 라이브러리만).

`call_with_retries(attempt)`(동기)와 `acall_with_retries(attempt)`(비동기)는 `attempt(n)`
(n은 1부터)을 부르고, 일시 실패면 기다렸다 다시 부른다.

- 예외: `should_retry(exc)`(기본 `provider_errors.is_transient`)가 True일 때만 다시 부른다.
- 결과: `retry_result(result)`가 True면(예: 429·503 응답 객체) 다시 부른다. 마지막 시도의
  결과는 그대로 돌려준다 — 상태 코드를 예외로 바꾸는 일은 호출자가 한다.
- 대기: `backoff_seconds(n, base_seconds, cap_seconds)`와 `retry_after(exc_or_result)`(상류가
  알려 준 초) 중 큰 값. 상류 값이 `max_retry_after_seconds`를 넘으면 기다리지 않고 바로 끝낸다
  (서버 값을 무한정 따르지 않는다).
- `cancelled()`가 True면 다음 시도 전에 `RetryCancelled`를 올린다(종료 요청을 대기 뒤로 미루지 않는다).
- 시도 횟수만 제한한다. 시도 하나의 시간 상한(read timeout은 소켓 read마다 다시 무장된다)은
  호출자가 HTTP client의 전체 deadline이나 `asyncio.timeout`으로 건다.

**멱등인 호출에만 쓴다.** 기본 판정은 read timeout·연결 끊김·500/502/503/504도 다시 보낸다 —
서버가 이미 처리했을 수 있다(POST 쓰기, 과금되는 LLM 호출). 멱등이 아닌 호출은 `should_retry`로
"요청이 서버에 닿지 않은 실패"(연결 실패 등)만 고른다.

provider lib이 이미 transport 재시도를 하면 이 층과 곱해진다. lib 쪽 재시도를 줄이거나
`max_attempts`를 작게 둔다.
"""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, TypeVar

from .backoff import backoff_seconds
from .provider_errors import is_transient, parse_retry_after
from .provider_errors import retry_after as _retry_after_from_exception

__all__ = ["RetryCancelled", "RetryPolicy", "acall_with_retries", "call_with_retries"]

T = TypeVar("T")


class RetryCancelled(RuntimeError):
    """`cancelled()`가 True라 다음 시도를 하지 않았다. 직전 실패는 `__cause__`다."""


@dataclass(frozen=True)
class RetryPolicy:
    """`max_attempts`는 첫 시도를 포함한 총 시도 수다."""

    max_attempts: int = 3
    base_seconds: float = 1.0
    cap_seconds: float = 30.0
    jitter: float = 0.5
    max_retry_after_seconds: float = 120.0

    def __post_init__(self) -> None:
        if type(self.max_attempts) is not int or self.max_attempts < 1:
            raise ValueError("max_attempts는 1 이상의 정수여야 합니다.")
        # 간격 인자 검증은 backoff_seconds와 같게 한 번 미리 해 둔다.
        backoff_seconds(1, base_seconds=self.base_seconds, cap_seconds=self.cap_seconds, jitter=self.jitter)
        value = self.max_retry_after_seconds
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError("max_retry_after_seconds는 0 이상의 유한한 수여야 합니다.")


def _default_retry_after(outcome: object) -> float | None:
    if isinstance(outcome, BaseException):
        return _retry_after_from_exception(outcome)
    headers = getattr(outcome, "headers", None)
    if headers is None or not hasattr(headers, "get"):
        return None
    try:
        return parse_retry_after(headers.get("retry-after"))
    except Exception:  # noqa: BLE001 - 응답 객체 header 조회 실패는 "모름"
        return None


@dataclass
class _Loop:
    policy: RetryPolicy
    should_retry: Callable[[BaseException], bool]
    retry_result: Callable[[Any], bool] | None
    retry_after: Callable[[object], float | None]
    cancelled: Callable[[], bool] | None
    on_retry: Callable[[int, float, object], None] | None

    def delay(self, attempt: int, outcome: object) -> float | None:
        """다음 시도 전 대기 초. 더 시도하지 않으면 None."""
        if attempt >= self.policy.max_attempts:
            return None
        try:
            hinted = self.retry_after(outcome)
        except Exception:  # noqa: BLE001 - 힌트 해석 실패는 backoff로
            hinted = None
        if hinted is not None and hinted > self.policy.max_retry_after_seconds:
            return None  # 상류가 상한보다 오래 쉬라고 했다 — 기다리지 않고 끝낸다
        wait = backoff_seconds(
            attempt,
            base_seconds=self.policy.base_seconds,
            cap_seconds=self.policy.cap_seconds,
            jitter=self.policy.jitter,
        )
        if hinted is not None:
            wait = max(wait, hinted)  # 상류 값은 하한이다(`Retry-After: 0`으로 몰아치지 않게)
        if self.on_retry is not None:
            try:
                self.on_retry(attempt, wait, outcome)
            except Exception:  # noqa: BLE001 - 관측 실패가 호출 결과를 바꾸지 않는다
                pass
        return wait

    def check_cancelled(self, last: BaseException | None) -> None:
        if self.cancelled is not None and self.cancelled():
            raise RetryCancelled("종료 요청으로 재시도를 멈춥니다.") from last


def _loop(
    policy: RetryPolicy | None,
    should_retry: Callable[[BaseException], bool] | None,
    retry_result: Callable[[Any], bool] | None,
    retry_after: Callable[[object], float | None] | None,
    cancelled: Callable[[], bool] | None,
    on_retry: Callable[[int, float, object], None] | None,
) -> _Loop:
    return _Loop(
        policy or RetryPolicy(),
        should_retry or is_transient,
        retry_result,
        retry_after or _default_retry_after,
        cancelled,
        on_retry,
    )


def call_with_retries(
    attempt: Callable[[int], T],
    *,
    policy: RetryPolicy | None = None,
    should_retry: Callable[[BaseException], bool] | None = None,
    retry_result: Callable[[T], bool] | None = None,
    retry_after: Callable[[object], float | None] | None = None,
    cancelled: Callable[[], bool] | None = None,
    on_retry: Callable[[int, float, object], None] | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> T:
    """동기 호출 재시도. `on_retry(n, wait, outcome)`은 n번째 시도가 실패해 wait초 쉴 때 불린다."""
    loop = _loop(policy, should_retry, retry_result, retry_after, cancelled, on_retry)
    last: BaseException | None = None
    number = 1
    while True:
        loop.check_cancelled(last)
        try:
            result = attempt(number)
        except Exception as exc:
            if not loop.should_retry(exc):
                raise
            wait = loop.delay(number, exc)
            if wait is None:
                raise
            last = exc
        else:
            if loop.retry_result is None or not loop.retry_result(result):
                return result
            wait = loop.delay(number, result)
            if wait is None:
                return result
            last = None
        sleep(wait)
        number += 1


async def acall_with_retries(
    attempt: Callable[[int], Awaitable[T]],
    *,
    policy: RetryPolicy | None = None,
    should_retry: Callable[[BaseException], bool] | None = None,
    retry_result: Callable[[T], bool] | None = None,
    retry_after: Callable[[object], float | None] | None = None,
    cancelled: Callable[[], bool] | None = None,
    on_retry: Callable[[int, float, object], None] | None = None,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> T:
    """비동기 호출 재시도. 대기 중 취소(`CancelledError`)는 그대로 올라간다.

    재시도할 결과(`retry_result`)가 스트리밍 응답이면 다음 시도 전에 닫는 일은 호출자가 한다
    (`on_retry`에서 `await`할 수 없으므로 `attempt` 안에서 읽어 닫은 값을 돌려준다).
    """
    loop = _loop(policy, should_retry, retry_result, retry_after, cancelled, on_retry)
    last: BaseException | None = None
    number = 1
    while True:
        loop.check_cancelled(last)
        try:
            result = await attempt(number)
        except Exception as exc:
            if not loop.should_retry(exc):
                raise
            wait = loop.delay(number, exc)
            if wait is None:
                raise
            last = exc
        else:
            if loop.retry_result is None or not loop.retry_result(result):
                return result
            wait = loop.delay(number, result)
            if wait is None:
                return result
            last = None
        await sleep(wait)
        number += 1
