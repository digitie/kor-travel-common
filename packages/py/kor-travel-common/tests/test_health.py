# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""생존 확인과 의존성 점검의 시간·오류 경계를 확인한다."""

import asyncio

import pytest

from kortravelcommon.health import (
    ProbeFailure,
    ProbeSuccess,
    bounded_probe,
    liveness,
    readiness_status_code,
)


def test_liveness_is_independent_of_readiness() -> None:
    assert readiness_status_code(False) == 503
    assert liveness() == {"status": "ok"}
    assert liveness(service="sample") == {"status": "ok", "service": "sample"}
    assert readiness_status_code(True) == 200


def test_false_result_is_success_and_failure_excludes_exception_text() -> None:
    async def fail() -> None:
        raise RuntimeError("private")

    success = asyncio.run(bounded_probe(lambda: asyncio.sleep(0, result=False)))
    assert isinstance(success, ProbeSuccess) and success.value is False
    failure = asyncio.run(bounded_probe(fail))
    assert isinstance(failure, ProbeFailure)
    assert failure.error_type == "RuntimeError" and failure.latency_ms >= 0
    assert "private" not in repr(failure)


def test_deadline_cancels_check_and_does_not_swallow_external_cancellation() -> None:
    async def scenario() -> None:
        started = asyncio.Event()
        stopped = asyncio.Event()

        async def wait() -> None:
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                stopped.set()

        result = await bounded_probe(wait, timeout_seconds=0.01)
        assert isinstance(result, ProbeFailure) and result.error_type == "TimeoutError"
        assert stopped.is_set()
        started.clear()
        stopped.clear()
        task = asyncio.create_task(bounded_probe(wait))
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert stopped.is_set()

    asyncio.run(scenario())


@pytest.mark.parametrize("limit", [0, -1, float("inf"), float("nan")])
def test_invalid_limits_do_not_start_probe(limit: float) -> None:
    async def unexpected() -> None:
        pytest.fail("점검을 시작하면 안 된다.")

    with pytest.raises(ValueError):
        asyncio.run(bounded_probe(unexpected, timeout_seconds=limit))
