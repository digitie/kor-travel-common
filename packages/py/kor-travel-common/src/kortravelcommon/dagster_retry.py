# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""in-process executor에서 종료 요청을 막지 않는 op 재시도(대기를 op 안에서 한다).

`kortravelcommon.dagster_runtime.SINGLE_PROCESS_EXECUTOR`(in-process)는
`RetryRequested(seconds_to_wait=...)`·`RetryPolicy(delay=...)`의 대기를 op 밖 실행 loop의
`time.sleep`으로 한다. 그동안 run 종료 요청·`dagster/max_runtime` 취소·배포 drain이 그 대기가 끝날
때까지 처리되지 않는다(2026-12-11 Transport 적대 리뷰 재현: 종료까지 40초 vs 8초).
op 본문은 Dagster가 interrupt를 바로 올리는 구간에서 돌므로 `retry_in_op`은 대기를 op 안에서
마치고 `seconds_to_wait=0`으로 재시도를 요청한다. 종료 요청은 대기 중에도 곧바로
`DagsterExecutionInterruptedError`로 op를 끝낸다.

대기는 `except` 밖에서 하고 원인 사슬의 traceback을 끊는다(`release_traceback_frames`). 실패한
시도의 frame과 그 지역 변수(DB 연결 pool·provider client)를 대기 동안 붙잡지 않는다.

재시도할 오류의 분류(`should_retry`)와 대기 간격(`delay_seconds`)은 호출자가 소유한다. 간격은
`kortravelcommon.backoff.backoff_seconds`로 만들 수 있다.

재시도로 낫지 않는 provider 실패(일일 한도 소진·원천 형식 변경)는 `fail_fast_on_terminal`이
`Failure(allow_retries=False)`로 바꿔 asset `RetryPolicy`도 건너뛰게 한다. 판정은
`kortravelcommon.provider_errors`가 하고, `retry_in_op(should_retry=policy.is_transient)`와
같이 쓴다.

RetryPolicy 대기를 그대로 쓰려면 이 helper 대신 `dagster_runtime.executor_for`가 고르는
`RETRY_WAIT_EXECUTOR`를 쓴다.
"""

from __future__ import annotations

import contextvars
import functools
import math
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any, TypeVar

from dagster import Failure, MetadataValue, RetryRequested

from .ops.redaction import redact_text
from .provider_errors import DEFAULT_POLICY, ProviderErrorPolicy, Verdict, find_schema_drift

__all__ = ["fail_fast_on_terminal", "release_traceback_frames", "retry_in_op", "terminal_failure"]

_F = TypeVar("_F", bound=Callable[..., Any])
#: 원인 사슬을 따라가는 최대 깊이(순환·과도한 사슬 방지).
_MAX_CHAIN = 16


def release_traceback_frames(exc: BaseException) -> BaseException:
    """원인 사슬의 traceback을 끊는다. traceback은 실패한 시도의 frame과 지역 변수를 붙잡는다.

    예외 형식·메시지·사슬(`__cause__`·`__context__`)은 그대로 남는다.
    """
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen and len(seen) < _MAX_CHAIN:
        seen.add(id(current))
        current.__traceback__ = None
        current = current.__cause__ or current.__context__
    return exc


def _retry_number(context: Any) -> int:
    return int(getattr(context, "retry_number", 0) or 0)


def _valid_delay(delay_seconds: Callable[[int], float], attempt: int) -> tuple[float, str | None]:
    """대기 초와 문제(없으면 None). 음수·NaN·무한·숫자 아님·간격 함수 예외는 0초로 둔다.

    잘못된 간격 때문에 원래 오류(원인 사슬)를 잃거나 무한히 기다리지 않는다.
    """
    try:
        value = delay_seconds(attempt)
    except Exception as error:  # noqa: BLE001 — 간격 계산 고장이 원래 오류를 가리지 않게 한다.
        return 0.0, f"간격 계산 실패({type(error).__name__})"
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0.0, f"간격이 숫자가 아님({type(value).__name__})"
    wait = float(value)
    if not math.isfinite(wait) or wait < 0:
        return 0.0, f"간격이 유한한 0 이상이 아님({wait!r})"
    return wait, None


def retry_in_op(
    *,
    should_retry: Callable[[BaseException], bool],
    max_retries: int,
    delay_seconds: Callable[[int], float],
    sleep: Callable[[float], None] | None = None,
    final_attempt: contextvars.ContextVar[bool] | None = None,
    label: str = "일시 오류",
    marker: str | None = None,
) -> Callable[[_F], _F]:
    """op·asset 함수(첫 인자 `context`)의 재시도 대상 오류를 op 안 대기 + 즉시 재시도로 바꾼다.

    - Dagster `Failure`(의도적 실패, `allow_retries` 포함)와 `RetryRequested`(이미 재시도 요청)는
      `should_retry`와 관계없이 재시도하지 않고 그대로 올린다.
    - `should_retry(exc)`가 True이고 `context.retry_number < max_retries`면
      `delay_seconds(retry_number)`초를 op 안에서 기다린 뒤
      `RetryRequested(max_retries=max_retries, seconds_to_wait=0)`을 원인 사슬과 함께 올린다.
    - 마지막 시도의 오류와 대상이 아닌 오류는 그대로 올라간다.
    - `final_attempt`를 주면 본문이 도는 동안 "이번이 마지막 시도인가"를 그 ContextVar에 둔다
      (실패 기록을 재시도가 끝난 뒤에만 남기려는 호출자용).
    - `marker`를 주면 감싼 함수에 그 이름의 속성을 True로 붙인다(배선 시험용).
    - `delay_seconds`가 음수·NaN·무한·숫자 아닌 값을 주거나 예외를 내면 0초로 두고 경고를 남긴다
      (원래 오류의 원인 사슬은 그대로 `RetryRequested.__cause__`다).
    - `sleep`을 주지 않으면 대기할 때마다 `time.sleep`을 그때 찾는다(시험이 `time.sleep`을 바꿔도
      반영된다). `sleep`을 주면 decorate 때 받은 그 callable을 쓴다 — 호출자 모듈의 전역
      (`_sleep` 등)을 나중에 바꾸려면 `sleep=lambda s: _sleep(s)`처럼 호출 때 찾는 함수를 넘긴다.
      `delay_seconds`도 받은 callable을 호출 때마다 부른다.

    `@op`/`@asset` 바로 아래에 둔다. 재시도마다 본문이 처음부터 다시 돈다.
    """
    if type(max_retries) is not int or max_retries < 0:
        raise ValueError("max_retries는 0 이상의 정수여야 합니다.")

    def decorate(compute: _F) -> _F:
        @functools.wraps(compute)
        def wrapper(context: Any, *args: Any, **kwargs: Any) -> Any:
            attempt = _retry_number(context)
            reset_to = final_attempt.set(attempt >= max_retries) if final_attempt else None
            retry: tuple[float, BaseException] | None = None
            try:
                return compute(context, *args, **kwargs)
            except Exception as exc:
                if isinstance(exc, (Failure, RetryRequested)) or not should_retry(exc):
                    raise
                if attempt >= max_retries:
                    context.log.error(
                        f"{label}가 재시도 {max_retries}회 뒤에도 남았습니다: {type(exc).__name__}"
                    )
                    raise
                wait, problem = _valid_delay(delay_seconds, attempt)
                if problem is not None:
                    context.log.warning(f"{label} 재시도 간격을 0초로 둡니다: {problem}")
                context.log.warning(
                    f"{label}({type(exc).__name__})로 {wait:.0f}초 뒤 다시 시도합니다 "
                    f"({attempt + 1}/{max_retries})"
                )
                retry = (wait, release_traceback_frames(exc))
            finally:
                if reset_to is not None and final_attempt is not None:
                    final_attempt.reset(reset_to)
            # executor의 재시도 대기(종료 요청을 보지 않는 sleep) 대신 op 안에서 기다린다. except
            # 밖에서 기다려야 실패한 시도의 frame이 대기 동안 붙잡히지 않는다.
            wait, cause = retry
            del retry
            (sleep if sleep is not None else time.sleep)(wait)
            raise RetryRequested(max_retries=max_retries, seconds_to_wait=0) from cause

        if marker is not None:
            setattr(wrapper, marker, True)
        return wrapper  # type: ignore[return-value]

    return decorate


_TERMINAL_DESCRIPTIONS = {
    Verdict.QUOTA: "일일 한도 소진 — 같은 창에서는 재시도해도 같은 결과라 재시도하지 않는다",
    Verdict.SCHEMA_DRIFT: "응답 형식 변경(schema drift) — 재시도해도 같은 결과라 재시도하지 않는다",
}
_MAX_DESCRIPTION = 500


def terminal_failure(
    exc: BaseException, *, provider: str, policy: ProviderErrorPolicy = DEFAULT_POLICY
) -> Failure | None:
    """재시도로 낫지 않는 실패(QUOTA·SCHEMA_DRIFT)면 `Failure(allow_retries=False)`, 아니면 None.

    `allow_retries=False`인 `Failure`는 op·asset의 `RetryPolicy`를 이긴다. metadata에는 provider,
    원인 예외의 top-level 모듈·타입, 판정, `step_retries_suppressed`와 lib이 실은 분류
    속성(문자열만)·누락 필드 이름을 싣는다(Map 원식의 키 이름). 설명과 metadata의 문구는
    `ops.redaction`으로 가리고 자른다. 원인 사슬(`__cause__`)은 Dagster가 원문 그대로 기록하므로
    이 가림이 이벤트 로그 전체의 가림은 아니다 — 예외 문구에 키를 넣지 않는 것은 provider lib의
    책임이다.
    """
    verdict = policy.classify(exc)
    if verdict not in _TERMINAL_DESCRIPTIONS:
        return None
    cause = (
        policy.find_quota_exhaustion(exc) if verdict is Verdict.QUOTA else find_schema_drift(exc)
    ) or exc
    metadata: dict[str, Any] = {
        "provider": provider,
        "provider_module": type(cause).__module__.split(".", 1)[0],
        "error_type": type(cause).__name__,
        "verdict": verdict.value,
        "retryable": False,
        "step_retries_suppressed": "true",
    }
    for attr in ("endpoint", "service_name", "result_code", "failure_kind"):
        try:
            value = getattr(cause, attr, None)
        except Exception:  # noqa: BLE001 - 속성 접근 오류가 Failure 변환을 막지 않는다
            value = None
        if isinstance(value, str) and value:
            metadata[attr] = redact_text(value)[:200]
    try:
        missing = getattr(cause, "missing_fields", None)
    except Exception:  # noqa: BLE001
        missing = None
    if isinstance(missing, tuple) and missing:
        try:
            names = [
                str(item[0]) if isinstance(item, tuple) and item else str(item) for item in missing
            ]
            metadata["missing_fields"] = MetadataValue.text(
                redact_text(", ".join(names))[:_MAX_DESCRIPTION]
            )
        except Exception:  # noqa: BLE001
            pass
    try:
        message = str(cause)
    except Exception:  # noqa: BLE001 - __str__이 터지는 예외
        message = "(메시지를 읽을 수 없음)"
    detail = redact_text(f"{type(cause).__name__}: {message}")[:_MAX_DESCRIPTION]
    return Failure(
        description=f"{provider} {_TERMINAL_DESCRIPTIONS[verdict]}: {detail}",
        metadata=metadata,
        allow_retries=False,
    )


@contextmanager
def fail_fast_on_terminal(
    provider: str, *, policy: ProviderErrorPolicy = DEFAULT_POLICY
) -> Iterator[None]:
    """블록 안의 QUOTA·SCHEMA_DRIFT 실패를 재시도 없는 `Failure`로 바꾼다. 나머지는 그대로 올린다.

    이미 `Failure`·`RetryRequested`인 예외는 건드리지 않는다.
    """
    try:
        yield
    except (Failure, RetryRequested):
        raise
    except Exception as exc:
        failure = terminal_failure(exc, provider=provider, policy=policy)
        if failure is None:
            raise
        raise failure from exc
