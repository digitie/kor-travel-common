# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""op 안 재시도 대기(retry_in_op): 종료 요청·frame 해제·재시도 횟수(Weather 시험에서 옮김)."""

from __future__ import annotations

import contextvars
import gc
import os
import signal
import socket
import subprocess
import sys
import time
import weakref
from pathlib import Path
from types import SimpleNamespace

import pytest
from dagster import DagsterInstance, Failure, RetryRequested, asset, materialize

import kortravelcommon
from kortravelcommon.dagster_retry import release_traceback_frames, retry_in_op

MAX = 3


class Transient(ConnectionError):
    pass


def _is_transient(exc: BaseException) -> bool:
    return isinstance(exc, (Transient, socket.gaierror))


def _context(retry_number, messages=None):
    sink = messages if messages is not None else []
    return SimpleNamespace(
        retry_number=retry_number,
        log=SimpleNamespace(
            warning=lambda m: sink.append(("warning", m)),
            error=lambda m: sink.append(("error", m)),
        ),
    )


def _decorator(waits, **kwargs):
    return retry_in_op(
        should_retry=_is_transient,
        max_retries=MAX,
        delay_seconds=lambda attempt: 30.0 * 2**attempt,
        sleep=waits.append,
        **kwargs,
    )


def test_a_retryable_error_waits_inside_the_op_then_requests_an_immediate_retry() -> None:
    waits: list[float] = []
    messages: list[tuple[str, str]] = []

    @_decorator(waits, label="일시 네트워크 오류")
    def compute(context):
        raise Transient("dns")

    with pytest.raises(RetryRequested) as raised:
        compute(_context(1, messages))
    assert raised.value.max_retries == MAX
    # 대기는 op 안에서 끝났다 — executor의 재시도 대기(종료 요청을 보지 않는 sleep)는 0이다.
    assert waits == [60.0]
    assert raised.value.seconds_to_wait == 0
    assert isinstance(raised.value.__cause__, Transient)
    assert messages == [
        ("warning", "일시 네트워크 오류(Transient)로 60초 뒤 다시 시도합니다 (2/3)")
    ]


def test_last_attempt_and_other_errors_fail_as_is() -> None:
    waits: list[float] = []
    messages: list[tuple[str, str]] = []

    @_decorator(waits)
    def transient(context):
        raise Transient("dns")

    @_decorator(waits)
    def deterministic(context):
        raise ValueError("bad payload")

    with pytest.raises(Transient):
        transient(_context(MAX, messages))
    with pytest.raises(ValueError):
        deterministic(_context(0, messages))
    assert waits == []
    assert messages == [("error", "일시 오류가 재시도 3회 뒤에도 남았습니다: Transient")]


def test_success_passes_through_and_the_final_attempt_flag_is_scoped() -> None:
    final = contextvars.ContextVar("final", default=True)
    seen: list[bool] = []

    @_decorator([], final_attempt=final, marker="retries_in_op")
    def compute(context, value, *, extra):
        seen.append(final.get())
        return value + extra

    assert compute(_context(0), 1, extra=2) == 3
    assert compute(_context(MAX), 1, extra=2) == 3
    assert compute(_context(None), 1, extra=2) == 3
    assert seen == [False, True, False]
    # 감싼 밖에서는 기본값으로 돌아온다.
    assert final.get() is True
    assert compute.retries_in_op is True
    assert compute.__name__ == "compute"


def test_the_failed_attempt_is_released_before_the_retry_wait() -> None:
    """대기 동안 실패한 시도의 frame(연결 pool·provider client)을 붙잡지 않는다."""

    class Repository:
        pass

    refs: list[weakref.ref] = []

    def compute(context):
        repository = Repository()
        refs.append(weakref.ref(repository))
        try:
            raise OSError("socket")
        except OSError as inner:
            raise Transient("dns") from inner

    alive_during_wait: list[bool] = []

    def wait(seconds: float) -> None:
        gc.collect()
        alive_during_wait.append(refs[0]() is not None)

    with pytest.raises(RetryRequested) as raised:
        retry_in_op(
            should_retry=_is_transient, max_retries=MAX, delay_seconds=lambda _: 1.0, sleep=wait
        )(compute)(_context(0))
    assert alive_during_wait == [False]
    # 예외 형식과 원인 사슬은 남는다.
    assert isinstance(raised.value.__cause__, Transient)
    assert isinstance(raised.value.__cause__.__cause__, OSError)


def test_release_traceback_frames_handles_cycles() -> None:
    first = ValueError("a")
    second = ValueError("b")
    first.__cause__ = second
    second.__context__ = first
    try:
        raise first
    except ValueError as caught:
        assert caught.__traceback__ is not None
        assert release_traceback_frames(caught) is caught
        assert caught.__traceback__ is None


@pytest.mark.parametrize(
    "delay", [-1.0, float("nan"), float("inf"), float("-inf"), "10", None, True],
)
def test_an_invalid_delay_waits_zero_and_keeps_the_cause(delay) -> None:
    waits: list[float] = []
    messages: list[tuple[str, str]] = []

    @retry_in_op(should_retry=_is_transient, max_retries=MAX, delay_seconds=lambda _: delay,
                 sleep=waits.append)
    def compute(context):
        raise Transient("dns")

    with pytest.raises(RetryRequested) as raised:
        compute(_context(0, messages))
    assert waits == [0.0]
    assert isinstance(raised.value.__cause__, Transient)
    assert raised.value.seconds_to_wait == 0
    assert messages[0][0] == "warning" and "0초로 둡니다" in messages[0][1]


def test_a_failing_delay_function_waits_zero_and_keeps_the_cause() -> None:
    waits: list[float] = []

    def broken(_attempt):
        raise ZeroDivisionError

    @retry_in_op(should_retry=_is_transient, max_retries=MAX, delay_seconds=broken,
                 sleep=waits.append)
    def compute(context):
        raise Transient("dns")

    with pytest.raises(RetryRequested) as raised:
        compute(_context(0))
    assert waits == [0.0]
    assert isinstance(raised.value.__cause__, Transient)


@pytest.mark.parametrize(
    "error", [Failure(description="blocked"), RetryRequested(max_retries=1, seconds_to_wait=5)],
)
def test_dagster_control_exceptions_are_never_retried(error) -> None:
    """느슨한 분류(`should_retry=lambda e: True`)도 의도적 Failure·요청된 재시도를 감싸지 않는다."""
    waits: list[float] = []

    @retry_in_op(should_retry=lambda _e: True, max_retries=MAX, delay_seconds=lambda _: 1.0,
                 sleep=waits.append)
    def compute(context):
        raise error

    with pytest.raises(type(error)) as raised:
        compute(_context(0))
    assert raised.value is error
    assert waits == []


def test_default_sleep_is_looked_up_at_wait_time(monkeypatch) -> None:
    import time as time_module

    waits: list[float] = []

    @retry_in_op(should_retry=_is_transient, max_retries=MAX, delay_seconds=lambda _: 0.2)
    def compute(context):
        raise Transient("dns")

    monkeypatch.setattr(time_module, "sleep", waits.append)
    with pytest.raises(RetryRequested):
        compute(_context(0))
    assert waits == [0.2]


def test_invalid_max_retries_is_rejected() -> None:
    for value in (-1, 1.5, True):
        with pytest.raises(ValueError):
            retry_in_op(should_retry=_is_transient, max_retries=value, delay_seconds=lambda _: 0)


def test_dagster_actually_retries_in_process_and_succeeds() -> None:
    """in-process executor가 RetryRequested를 받아 같은 run에서 다시 실행한다."""
    attempts = []

    @asset(name="flaky_probe")
    @retry_in_op(should_retry=_is_transient, max_retries=MAX, delay_seconds=lambda _: 0.0)
    def flaky(context):
        attempts.append(context.retry_number)
        if len(attempts) < 3:
            raise Transient("[Errno -5] No address associated with hostname")
        return {"ok": True}

    with DagsterInstance.ephemeral() as instance:
        result = materialize([flaky], instance=instance)
    assert result.success
    assert attempts == [0, 1, 2]


PROBE = """
import socket, sys, time
from dagster import DagsterInstance, RetryRequested, asset, materialize
from dagster._utils.interrupts import capture_interrupts
from kortravelcommon.dagster_retry import retry_in_op

WAIT = 8.0
mode = sys.argv[1]


def ready(seconds):
    print("READY", flush=True)
    time.sleep(seconds)


if mode == "executor_wait":
    # 예전 방식: 대기를 executor에 맡긴다(op 밖 time.sleep).
    @asset(name="probe")
    def probe(context):
        if context.retry_number == 0:
            print("READY", flush=True)
            raise RetryRequested(max_retries=1, seconds_to_wait=WAIT)
        return 1
else:
    @asset(name="probe")
    @retry_in_op(should_retry=lambda exc: isinstance(exc, socket.gaierror), max_retries=3,
                 delay_seconds=lambda attempt: WAIT, sleep=ready)
    def probe(context):
        raise socket.gaierror("dns")

# run worker처럼 SIGINT를 잡아 두었다가 Dagster가 허용한 지점에서 올린다.
with capture_interrupts():
    try:
        with DagsterInstance.ephemeral() as instance:
            materialize([probe], instance=instance, raise_on_error=False)
    except BaseException as exc:
        print("INTERRUPTED", type(exc).__name__, flush=True)
"""


def _seconds_to_stop(tmp_path: Path, mode: str) -> float:
    script = tmp_path / "probe.py"
    script.write_text(PROBE)
    source = str(Path(kortravelcommon.__file__).resolve().parents[1])
    environment = {**os.environ,
                   "PYTHONPATH": os.pathsep.join([source, os.environ.get("PYTHONPATH", "")])}
    process = subprocess.Popen(
        [sys.executable, str(script), mode], env=environment,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
    )
    try:
        assert process.stdout is not None
        for line in process.stdout:
            if line.strip() == "READY":
                break
        time.sleep(0.5)
        started = time.monotonic()
        process.send_signal(signal.SIGINT)
        process.wait(timeout=60)
        return time.monotonic() - started
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX 신호")
def test_a_termination_request_ends_the_in_op_wait_at_once(tmp_path: Path) -> None:
    """종료 요청(SIGINT)은 op 안의 재시도 대기를 바로 끝낸다. executor 대기는 끝까지 기다렸다."""
    assert _seconds_to_stop(tmp_path, "op_wait") < 3.0
    assert _seconds_to_stop(tmp_path, "executor_wait") > 5.0


# ── 재시도로 낫지 않는 provider 실패(fail_fast_on_terminal) ─────────────────


class _Drift(Exception):
    retryable = False
    endpoint = "/getX?serviceKey=SECRET"
    missing_fields = (("fcstValue", "str"), "baseDate")


_Drift.__name__ = "KmaSchemaDriftError"


def test_fail_fast_on_terminal_turns_quota_and_drift_into_non_retryable_failure() -> None:
    from kortravelcommon.dagster_retry import fail_fast_on_terminal

    with pytest.raises(Failure) as caught:
        with fail_fast_on_terminal("kma"):
            raise _Drift("https://h.test/x?serviceKey=SECRET 응답에 필드가 없다")
    failure = caught.value
    assert failure.allow_retries is False
    assert "SECRET" not in failure.description
    assert failure.metadata["verdict"].value == "schema_drift"
    assert "SECRET" not in failure.metadata["endpoint"].value
    assert failure.metadata["missing_fields"].value == "fcstValue, baseDate"
    assert failure.metadata["step_retries_suppressed"].value == "true"
    assert failure.metadata["provider_module"].value == __name__.split(".", 1)[0]
    assert isinstance(failure.__cause__, _Drift)

    quota = Exception("한도")
    quota.failure_kind = "quota"
    with pytest.raises(Failure) as caught:
        with fail_fast_on_terminal("krex"):
            raise RuntimeError("wrap") from quota
    assert caught.value.allow_retries is False
    assert caught.value.metadata["verdict"].value == "quota"


def test_fail_fast_on_terminal_passes_other_errors_through() -> None:
    from kortravelcommon.dagster_retry import fail_fast_on_terminal

    with pytest.raises(ConnectionError):
        with fail_fast_on_terminal("kma"):
            raise ConnectionError("down")
    original = Failure("의도")
    with pytest.raises(Failure) as caught:
        with fail_fast_on_terminal("kma"):
            raise original
    assert caught.value is original
    throttled = Exception("429")
    throttled.failure_kind = "rate_limit"
    throttled.status_code = 429
    with pytest.raises(Exception) as caught:
        with fail_fast_on_terminal("kma"):
            raise throttled
    assert caught.value is throttled


def test_terminal_failure_survives_hostile_str() -> None:
    from kortravelcommon.dagster_retry import terminal_failure

    class Hostile(Exception):
        failure_kind = "quota"

        def __str__(self) -> str:
            raise RuntimeError("boom")

    failure = terminal_failure(Hostile(), provider="p")
    assert failure is not None and failure.allow_retries is False
