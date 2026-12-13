# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""앱별 자격이나 실제 서비스 없이 자원 원천 경계를 검증한다."""

import asyncio
import json

import httpx
import pytest

from kortravelcommon.ops import resource_snapshot as snapshot


@pytest.mark.anyio
async def test_partial_sources_and_shared_queue(monkeypatch):
    async def denied(_):
        raise RuntimeError("private db error")

    monkeypatch.setattr(snapshot, "read_database", denied)
    requests = []

    def reply(request):
        requests.append(str(request.url))
        query = json.loads(request.content)["query"]
        assert "concurrencyLimits" in query and "runId" not in query
        return httpx.Response(
            200,
            json={
                "data": {
                    "instance": {
                        "concurrencyLimits": [
                            {
                                "concurrencyKey": "pool",
                                "limit": 3,
                                "activeSlotCount": 0,
                                "pendingStepCount": 2,
                            }
                        ],
                        "runQueueConfig": {"maxConcurrentRuns": -1},
                    },
                    "queued": {"count": 0},
                    "active": {"count": 1},
                }
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
        data, sources = await snapshot.read_resources(
            None, client, prometheus_url="", dagster_url="http://dagster.invalid/"
        )
    assert requests == ["http://dagster.invalid/graphql"]
    assert data.db is None and data.hosts is None
    assert data.run_queue.queued == 0 and data.run_queue.max_concurrent is None
    assert data.concurrency[0].pending_steps == 2
    assert data.concurrency[0].kind == "pool" and data.concurrency[0].scope == "instance"
    assert data.run_queue.counts_scope == data.run_queue.limit_scope == "instance"
    assert {s.name: s.status for s in sources} == {
        "postgres": "unavailable",
        "dagster": "ok",
        "prometheus": "unavailable",
    }
    assert "private" not in repr(sources)


@pytest.mark.anyio
async def test_dagster_rejects_errors_and_bad_origin():
    calls = []

    def reply(request):
        calls.append(request)
        return httpx.Response(200, json={"errors": [{"message": "private"}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
        for url in ("http://dagster.invalid/?path=x", "file:///tmp", "http://dagster.invalid"):
            with pytest.raises(ValueError, match="Dagster"):
                await snapshot.read_dagster(client, url)
    assert len(calls) == 1


@pytest.mark.anyio
async def test_cancellation_propagates():
    async def cancel():
        raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        await snapshot._source("dagster", cancel())


@pytest.mark.pg
@pytest.mark.anyio
async def test_waiters_without_long_transactions(admin_engine, monkeypatch):
    # 두 차단자가 있는 세션과 외부 DB 차단자만 있는 세션을 각각 1건으로 센다.
    activity = """
        (VALUES (1, now(), 'active', 'Lock', 11, 'a', ARRAY[3,4], 0),
                (2, now(), 'active', 'Lock', 12, 'b', ARRAY[]::int[], 1),
                (3, now(), 'active', 'IO', 13, 'c', ARRAY[]::int[], 0)
        ) AS t(pid,xact_start,state,wait_event_type,query_id,application_name,
               blocked_by,other_db_blocker_count)
    """
    sql = snapshot._ACTIVITY.replace("ops_monitor.db_activity()", activity)
    monkeypatch.setattr(snapshot, "_ACTIVITY", sql)
    result = await snapshot.read_database(admin_engine)
    assert result.lock_waits == 2
    assert result.long_transactions == []
    assert result.size_bytes > 0
