# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""WS 연결의 송신 큐·backpressure·hb 의미 단위 시험(DB 없음, 가짜 WebSocket)."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kortravelcommon.ops.live import (
    DEFAULT_TOPICS,
    LiveHub,
    LiveLimits,
    Principal,
    TopicSpec,
    _Connection,
    _matches,
    _PollError,
    _Sub,
    app_topic,
    build_live_router,
)
from kortravelcommon.ops.models import OpsSubscriptionSpec
from kortravelcommon.ops.tailer import LedgerRow
from kortravelcommon.ops.ticket import TicketClaims, verify_ticket

pytestmark = pytest.mark.anyio


class FakeWS:
    def __init__(self) -> None:
        self.sent: list[dict] = []
        self.closed: int | None = None
        self.gate = asyncio.Event()
        self.gate.set()

    async def send_text(self, text: str) -> None:
        await self.gate.wait()
        self.sent.append(json.loads(text))

    async def close(self, code: int = 1000) -> None:
        self.closed = code


def _hub(**limits) -> LiveHub:
    return LiveHub(
        engine=None,  # type: ignore[arg-type]
        schema="ops", audience="a", ticket_keys="k" * 32, allowed_origins={"https://o"},
        limits=LiveLimits(**limits),
    )


def _conn(hub: LiveHub, ws: FakeWS) -> _Connection:
    claims = TicketClaims(sub="s", scopes=("ops:read",), aud="a", origin="https://o",
                          nonce="n" * 16, iat=0, exp=0)
    conn = _Connection(hub, ws, claims)  # type: ignore[arg-type]
    hub.connections.add(conn)
    return conn


def _sub(hub: LiveHub, conn: _Connection, sub_id: str, topic: str = "dagster.run") -> _Sub:
    spec = hub.topics[topic]
    sub = _Sub(sub_id, spec, None, conn, state="live")
    conn.subs[sub_id] = sub
    conn.used_sub_ids.add(sub_id)
    hub.index.setdefault(topic, set()).add(sub)
    return sub


def _row(seq: int, topic: str = "dagster.run", **data) -> LedgerRow:
    return LedgerRow(seq, topic, f"k{seq}", "kind", {"run_id": f"r{seq}", **data}, None,
                     datetime(2026, 12, 12, tzinfo=UTC))


async def _drain(conn: _Connection) -> None:
    task = asyncio.create_task(conn.writer())
    for _ in range(50):
        await asyncio.sleep(0)
        if not conn.queue and not conn.control and not conn.volatile:
            break
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


async def test_dispatch_merges_sub_ids_and_hb_never_runs_ahead() -> None:
    hub = _hub()
    ws = FakeWS()
    conn = _conn(hub, ws)
    _sub(hub, conn, "a")
    _sub(hub, conn, "b")
    _sub(hub, conn, "quiet", topic="dagster.sensor")
    ws.gate.clear()  # 소켓이 막혀 큐에 쌓인 상태에서 hb를 넣는다
    hub._dispatch([_row(5), _row(6)])
    conn.queue.append(("hb",))
    conn.wake.set()
    writer = asyncio.create_task(conn.writer())
    await asyncio.sleep(0)
    ws.gate.set()
    for _ in range(50):
        await asyncio.sleep(0)
    writer.cancel()
    events = [f for f in ws.sent if f["type"] == "event"]
    assert [e["seq"] for e in events] == ["5", "6"]
    assert all(e["sub_ids"] == ["a", "b"] for e in events)  # 한 번만 보내고 sub_ids에 모두
    hb = [f for f in ws.sent if f["type"] == "hb"][0]
    # hb는 큐를 거쳐 순서대로: 앞선 이벤트·mark 뒤라 조용한 topic도 6까지 전진
    assert hb["delivered_through"] == {"a": "6", "b": "6", "quiet": "6"}


async def test_mark_only_applies_to_subs_live_at_enqueue_time() -> None:
    hub = _hub()
    conn = _conn(hub, FakeWS())
    live = _sub(hub, conn, "live")
    replaying = _sub(hub, conn, "replaying")
    replaying.state = "replaying"
    replaying.written_through = 3
    hub._dispatch([_row(9)])
    replaying.state = "live"  # 재전송이 끝나기 전에 쓰기 task가 mark를 처리해도
    await _drain(conn)
    assert live.written_through == 9
    assert replaying.written_through == 3, "재전송 중 구독의 delivered_through가 앞질렀다"
    assert [r.seq for r in replaying.buffer] == [9]


async def test_backpressure_resets_drops_queued_and_closes_after_three() -> None:
    hub = _hub(queue_events=3)
    ws = FakeWS()
    conn = _conn(hub, ws)
    _sub(hub, conn, "a")
    _sub(hub, conn, "b", topic="dagster.step")
    hub._dispatch([_row(1), _row(2), _row(3, topic="dagster.step", run_id="x")])
    hub._dispatch([_row(4)])  # a의 세 번째 → 상한 초과 → a reset, 대기 이벤트 버림
    assert conn.subs["a"].state == "ended"
    assert all("a" not in item[2] for item in conn.queue if item[0] == "event")
    await _drain(conn)
    resets = [f for f in ws.sent if f["type"] == "reset"]
    assert resets == [{"type": "reset", "sub_id": "a", "reason": "backpressure"}]
    assert [e["seq"] for e in ws.sent if e["type"] == "event"] == ["3"]  # b 것만 남음
    for n in range(2):
        sub = _sub(hub, conn, f"c{n}")
        conn.reset(sub.sub_id, "backpressure")
    assert conn.close_code == 1013
    await _drain(conn)
    assert ws.sent[-1]["type"] == "bye" and ws.closed == 1013


async def test_volatile_coalesces_latest_per_key() -> None:
    hub = _hub()
    ws = FakeWS()
    conn = _conn(hub, ws)
    _sub(hub, conn, "m", topic="metrics.host")
    for cpu in (10, 20, 30):
        hub.publish_volatile("metrics.host", "n150", "sample", {"host": "n150", "cpu_pct": cpu,
                                                                  "token": "secret"})
    await _drain(conn)
    samples = [f for f in ws.sent if f["type"] == "event"]
    assert len(samples) == 1 and samples[0]["data"]["cpu_pct"] == 30
    assert samples[0]["seq"] is None and samples[0]["data"]["token"] == "[REDACTED]"
    with pytest.raises(ValueError):
        hub.publish_volatile("dagster.run", "k", "x", {})


@pytest.mark.parametrize("legacy", [False, True])
async def test_action_topic_requires_audit_before_validation_or_database(legacy) -> None:
    hub = _hub()
    assert hub.topics["action"].scope == "ops:logs"
    if legacy:
        hub.topics["action"] = TopicSpec("action", True, "ops:read")
    conn = _conn(hub, FakeWS())
    run = OpsSubscriptionSpec(sub_id="run", topic="dagster.run", since="0")
    action = OpsSubscriptionSpec(sub_id="audit", topic="action", since="0")
    assert hub._validate(conn, [run]) is None
    for scopes in [("ops:read",), ("ops:logs",), ("ops:read", "ops:metrics")]:
        conn.claims = replace(conn.claims, scopes=scopes)
        assert hub._validate(conn, [action]) == "SCOPE_DENIED"
        with pytest.raises(_PollError) as denied:
            await hub.poll(Principal("s", frozenset(scopes)), [action], 5)
        assert denied.value.code == "SCOPE_DENIED"
    conn.claims = replace(conn.claims, scopes=("ops:read", "ops:logs"))
    assert hub._validate(conn, [run, action]) is None


def test_ticket_uses_intersection_and_denies_unlisted_subject() -> None:
    hub = _hub()
    hub.subject_scopes = lambda sub: {"ops:read"} if sub == "s" else set()
    caller = Principal("s", frozenset({"ops:read", "ops:logs"}))

    def authenticate() -> Principal:
        return caller

    app = FastAPI()
    app.include_router(build_live_router(hub, authenticate=authenticate))
    with TestClient(app, headers={"origin": "https://o"}) as client:
        response = client.post("/live/ticket")
        ticket = response.json()["data"]["ticket"]
        claims = verify_ticket(ticket, "k" * 32, aud="a", origin="https://o")
        assert claims.scopes == ("ops:read",)
        caller = Principal("removed", caller.scopes)
        assert client.post("/live/ticket").status_code == 403


def test_topic_registry_and_filters() -> None:
    names = {t.name for t in DEFAULT_TOPICS}
    assert {"dagster.run", "log.tail", "metrics.run", "db.pressure"} <= names
    step = next(t for t in DEFAULT_TOPICS if t.name == "dagster.step")
    assert not step.check_filter(None) and step.check_filter({"run_id": "r"})
    log = next(t for t in DEFAULT_TOPICS if t.name == "log.tail")
    assert log.scope == "ops:logs" and not log.check_filter({"min_level": "LOUD"})
    assert _matches(log, {"min_level": "WARNING"}, {"level": "ERROR"})
    assert not _matches(log, {"min_level": "WARNING"}, {"level": "INFO"})
    assert app_topic("map", "import_job", durable=True).name == "x.map.import_job"
    with pytest.raises(ValueError):
        app_topic("Map!", "x", durable=True)
    with pytest.raises(ValueError):
        LiveHub(None, "ops", audience="a", ticket_keys="k" * 32, allowed_origins=(),  # type: ignore[arg-type]
                topics=[TopicSpec("t", True, "ops:read"), TopicSpec("t", True, "ops:read")])


async def test_volatile_entries_are_capped_for_slow_clients() -> None:
    """리뷰 A-10: 줄마다 키가 다른 run 로그도 연결당 상한을 넘지 않는다(옛 것부터 버림)."""
    hub = _hub(volatile_max_entries=3)
    conn = _conn(hub, FakeWS())
    _sub(hub, conn, "l", topic="dagster.run_log")
    conn.subs["l"].flt = {"run_id": "r"}
    for i in range(10):
        hub.publish_volatile("dagster.run_log", f"r:{i}", "log.line", {"run_id": "r", "i": i})
    assert len(conn.volatile) == 3
    assert [k[1] for k in conn.volatile] == ["r:7", "r:8", "r:9"]
