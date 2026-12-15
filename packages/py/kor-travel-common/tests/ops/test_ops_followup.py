# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""필터와 페이지 진행, 원문과 검증 사본, 정리 순서와 중단을 구분한다."""

import asyncio
from unittest.mock import AsyncMock

import pytest

from kortravelcommon.ops.dagster_events import EventCursorError, matches_event, next_event_cursor
from kortravelcommon.ops.failure_actions import validate_failure_action, validate_failure_alias
from kortravelcommon.ops.models import OpsActionRequest, OpsActionTarget
from kortravelcommon.ops.purge import run_purge_jobs, wait_and_purge


@pytest.mark.parametrize("cursor", [None, 0, False, {}, " ", "", "secret"])
def test_cursor_does_not_leak_or_repeat(cursor):
    with pytest.raises(EventCursorError, match="^RUN_EVENTS_CURSOR_UNAVAILABLE$"):
        next_event_cursor(after="secret", has_more=True, cursor=cursor)
    assert next_event_cursor(after="secret", has_more=False, cursor=cursor) is None


@pytest.mark.parametrize("flag", [1, 0, "false", None])
def test_invalid_has_more(flag):
    with pytest.raises(EventCursorError):
        next_event_cursor(after=None, has_more=flag, cursor="next")


def test_filtered_page_advances_on_raw_position():
    kwargs = dict(allowed_levels={"INFO", "ERROR"}, steps={"x"}, errors_only=True)
    assert not matches_event(level="INFO", step="x", **kwargs)
    assert not matches_event(level="ERROR", step=[], **kwargs)
    assert not matches_event(level="DEBUG", step="x", failed=True, **kwargs)
    assert next_event_cursor(after="B", has_more=True, cursor=" A ") == " A "
    assert matches_event(level="INFO", step="x", failed=True, **kwargs)
    assert matches_event(level="ERROR", step="x", **kwargs)
    assert matches_event(level="INFO", step=None, steps=(), allowed_levels=["INFO"])


@pytest.mark.parametrize("kind", ["signature", "failure"])
@pytest.mark.parametrize(
    "action,params,ok",
    [
        ("ack", {}, True),
        ("ack", {"memo": None}, True),
        ("ack", {"memo": None, "other": 1}, False),
        ("ack", {"memo": "문" * 500}, True),
        ("ack", {"memo": "문" * 501}, False),
        ("mute", {}, True),
        ("mute", {"hours": True}, False),
        ("mute", {"hours": 0}, False),
        ("mute", {"hours": 1}, True),
        ("mute", {"hours": 168}, True),
        ("mute", {"hours": 169}, False),
        ("unmute", {}, True),
        ("unmute", {"memo": None}, False),
    ],
)
def test_alias(kind, action, params, ok):
    req = OpsActionRequest(
        action=f"failure.{action}", target=OpsActionTarget(kind=kind, id="x"), params=params
    )
    before = req.model_dump_json()
    assert validate_failure_alias(req, expected_kind=kind) == (None if ok else "BAD_PARAMS")
    assert req.model_dump_json() == before
    assert validate_failure_action(req) == "UNKNOWN_ACTION"
    other = "signature" if kind == "failure" else "failure"
    assert validate_failure_alias(req, expected_kind=other) == "UNKNOWN_ACTION"


def test_unknown_alias_or_action():
    req = OpsActionRequest(action="failure.ack", target=OpsActionTarget(kind="any", id="x"))
    assert validate_failure_alias(req, expected_kind="any") == "UNKNOWN_ACTION"
    req.target.kind = "signature"
    req.action = "run.cancel"
    assert validate_failure_alias(req, expected_kind="signature") == "UNKNOWN_ACTION"


def test_purge_keeps_order_and_isolates_exceptions():
    calls = []

    def job(i):
        async def run():
            calls.append(i)
            if i in (0, 2):
                raise RuntimeError
            return i

        return str(i), run

    totals, failed = asyncio.run(run_purge_jobs(job(0), [job(1), job(2), job(3)]))
    assert calls == [0, 1, 2, 3]
    assert totals == {"1": 1, "3": 3}
    assert failed == ["0", "2"]


def test_purge_propagates_cancel():
    cancelled = AsyncMock(side_effect=asyncio.CancelledError)
    later = AsyncMock()
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(run_purge_jobs(("ledger", cancelled), [("action", later)]))
    later.assert_not_called()


def test_stop_during_first_wait():
    async def check():
        stop = asyncio.Event()
        cycle = AsyncMock()
        asyncio.get_running_loop().call_soon(stop.set)
        await asyncio.wait_for(wait_and_purge(stop, 60, cycle, pytest.fail), 1)
        cycle.assert_not_called()

    asyncio.run(check())


def test_loop_retry_and_cancel():
    async def check():
        errors = []
        stop = asyncio.Event()
        cycle = AsyncMock(side_effect=[ValueError(), asyncio.CancelledError()])
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(wait_and_purge(stop, 0.001, cycle, errors.append), 1)
        assert len(errors) == 1 and isinstance(errors[0], ValueError)
        assert cycle.await_count == 2

    asyncio.run(check())


@pytest.mark.parametrize("interval", [0, -1, float("nan"), float("inf")])
def test_no_busy_loop(interval):
    with pytest.raises(ValueError):
        asyncio.run(wait_and_purge(asyncio.Event(), interval, AsyncMock(), pytest.fail))


@pytest.mark.parametrize("levels,steps", [("INFO", ["load"]), (["INFO"], "download")])
def test_filters_do_not_match_substrings(levels, steps):
    with pytest.raises(TypeError):
        matches_event(level="INFO", allowed_levels=levels, step="load", steps=steps)


def test_duplicate_name_rejected_before_first_delete():
    run = AsyncMock()
    with pytest.raises(ValueError, match="duplicate purge job"):
        asyncio.run(run_purge_jobs(("ledger", run), [("other", run), ("ledger", run)]))
    run.assert_not_called()
