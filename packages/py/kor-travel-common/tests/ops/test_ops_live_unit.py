# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""WS 연결의 송신 큐·backpressure·hb 의미 단위 시험(DB 없음, 가짜 WebSocket)."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from kortravelcommon.ops.live import (
    DEFAULT_TOPICS,
    LIVE_SUBPROTOCOL,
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
from kortravelcommon.ops.models import OpsHelloMessage, OpsSubscribeMessage, OpsSubscriptionSpec
from kortravelcommon.ops.tailer import LedgerRow
from kortravelcommon.ops.ticket import TicketClaims, issue_ticket, verify_ticket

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


async def test_disconnect_writer_sends_bye_before_close_and_stops_queued_events() -> None:
    hub = _hub()
    ws = FakeWS()
    conn = _conn(hub, ws)
    conn.push_ordered({"type": "hb"})
    await conn.handle('{"type":"disconnect","id":"end"}')
    assert conn.close_code == 1000
    assert ws.sent == [] and ws.closed is None
    conn.close(4000, "reauth")
    await asyncio.wait_for(conn.writer(), timeout=1)
    assert ws.sent == [{"type": "bye", "code": 1000, "reason": "client"}]
    assert ws.closed == 1000 and conn.done.is_set()


@pytest.mark.parametrize("fields", [
    {}, {"id": None}, {"id": 1}, {"id": ""}, {"id": " "},
    {"id": "x", "code": 1001}, {"id": "x", "conn_id": "other"},
])
async def test_invalid_disconnect_keeps_connection_open(fields) -> None:
    ws = FakeWS()
    conn = _conn(_hub(), ws)
    await conn.handle(json.dumps({"type": "disconnect", **fields}))
    await conn.handle('{"type":"ping","id":"ok"}')
    await _drain(conn)
    assert ws.sent[0]["code"] == "BAD_MESSAGE"
    assert ws.sent[1] == {"type": "pong", "id": "ok"}
    assert conn.close_code is ws.closed is None


@pytest.mark.parametrize(("limits", "code"), [
    ({"max_client_frame_bytes": 8}, 1009),
    ({"rate_burst": 0, "rate_violations_to_close": 1}, 4429),
])
async def test_disconnect_obeys_reader_limits(monkeypatch, limits, code) -> None:
    ws = FakeWS()
    request = {"type": "websocket.receive", "text": '{"type":"disconnect","id":"end"}'}
    receive = AsyncMock(side_effect=[request, {"type": "websocket.disconnect"}])
    monkeypatch.setattr(ws, "receive", receive, raising=False)
    conn = _conn(_hub(**limits), ws)
    await conn.reader()
    receive.assert_awaited_once()
    await asyncio.wait_for(conn.writer(), timeout=1)
    assert ws.sent[0]["type"] == "bye"
    assert ws.sent[0]["code"] == ws.closed == code


async def test_disconnect_failed_write_still_signals_done(monkeypatch) -> None:
    ws = FakeWS()
    conn = _conn(_hub(), ws)
    monkeypatch.setattr(ws, "send_text", AsyncMock(side_effect=OSError))
    await conn.handle('{"type":"disconnect","id":"end"}')
    with pytest.raises(OSError):
        await asyncio.wait_for(conn.writer(), timeout=1)
    assert conn.done.is_set()


def test_authenticated_disconnect_releases_only_requesting_connection(monkeypatch) -> None:
    hub = _hub(ticket_settle_seconds=0)
    # DB 경계만 대체하고 실제 ticket 검증·구독·writer·참조 해제를 거친다.
    monkeypatch.setattr(hub, "engine", MagicMock())
    monkeypatch.setattr(hub, "claim_nonce", AsyncMock(return_value=True))
    monkeypatch.setattr("kortravelcommon.ops.events.read_watermark",
                        AsyncMock(return_value=(0, "ledger")))
    monkeypatch.setattr(hub.tailer, "_current_cursor", AsyncMock(return_value=0))
    monkeypatch.setattr(hub.tailer, "poll_once", AsyncMock(return_value=0))
    monkeypatch.setattr(hub, "_read_replay", AsyncMock(return_value={}))
    app = FastAPI()
    app.include_router(build_live_router(hub, authenticate=lambda: Principal("s", frozenset())))
    request = {"type": "disconnect", "id": "end"}
    subscribe = {"type": "subscribe", "id": "start", "subs": [
        {"sub_id": "run", "topic": "dagster.run", "since": "0"},
    ]}

    with TestClient(app, headers={"origin": "https://o"}) as client:
        def connect():
            ticket = issue_ticket("k" * 32, aud="a", sub="s", scopes=["ops:read"],
                                  origin="https://o")
            return client.websocket_connect("/live", subprotocols=[LIVE_SUBPROTOCOL, ticket])

        with connect() as peer:
            assert peer.accepted_subprotocol == "kt-ops-live.v1"
            hello = peer.receive_json()
            assert hello.pop("disconnect_supported") is True
            assert OpsHelloMessage.model_validate(hello).disconnect_supported is False
            peer.send_json(subscribe)
            assert peer.receive_json()["type"] == "subscribed"
            with connect() as ws:
                conn_id = ws.receive_json()["conn_id"]
                ws.send_json(subscribe)
                assert ws.receive_json()["type"] == "subscribed"
                assert hub.by_subject == {"s": 2} and hub.tailer._refs == 2
                conn = next(c for c in hub.connections if c.conn_id == conn_id)
                ws.send_json(request)
                assert ws.receive_json() == {"type": "bye", "code": 1000, "reason": "client"}
                with pytest.raises(WebSocketDisconnect) as closed:
                    ws.receive_json()
                assert closed.value.code == 1000
            peer.send_json({"type": "ping", "id": "alive"})
            assert peer.receive_json() == {"type": "pong", "id": "alive"}
            assert conn.done.is_set() and conn not in hub.connections
            assert conn.subs["run"].state == "ended"
            assert hub.by_subject == {"s": 1} and len(hub.index["dagster.run"]) == 1
            assert hub.tailer.active and hub.tailer._refs == 1
            peer.send_json(request)
            assert peer.receive_json()["type"] == "bye"
            assert peer.receive()["code"] == 1000
        assert not hub.connections and not hub.index and not hub.by_subject
        assert not hub.tailer.active and hub.tailer._refs == 0
        assert not hub.closing

        # 재사용한 ticket과 회수된 조회 권한은 종료 요청으로도 우회할 수 없다.
        monkeypatch.setattr(hub, "claim_nonce", AsyncMock(return_value=False))
        with connect() as replayed:
            replayed.send_json(request)
            assert replayed.receive()["code"] == 4401
        monkeypatch.setattr(hub, "claim_nonce", AsyncMock(return_value=True))
        hub.subject_scopes = lambda _: set()
        with connect() as denied:
            denied.send_json(request)
            assert denied.receive()["code"] == 4403
        with client.websocket_connect("/live", subprotocols=[LIVE_SUBPROTOCOL]) as no_ticket:
            no_ticket.send_json(request)
            assert no_ticket.receive()["code"] == 4401
        assert not hub.connections and hub.preauth == 0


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


async def test_action_events_reach_only_auditors() -> None:
    hub = _hub()
    base = ("ops:read", "ops:logs")
    got = {}
    for scopes in (base, (*base, "ops:audit"), ("ops:read", "ops:audit")):
        ws = FakeWS()
        conn = _conn(hub, ws)
        conn.claims = replace(conn.claims, scopes=scopes)
        _sub(hub, conn, "act", "action")
        _sub(hub, conn, "run")
        got[scopes] = conn, ws
    hub._dispatch([_row(1, topic="action", actor="kim"), _row(2)])
    for scopes, (conn, ws) in got.items():
        await _drain(conn)
        topics = [f["topic"] for f in ws.sent if f["type"] == "event"]
        full = {"ops:logs", "ops:audit"} <= set(scopes)
        assert topics == (["action", "dagster.run"] if full else ["dagster.run"])


@pytest.mark.parametrize("audit", [False, True])
async def test_actions_that_arrive_during_replay_reach_only_auditors(audit) -> None:
    hub = _hub()
    hub.tailer = MagicMock(high_water=1, acquire=AsyncMock())
    ws = FakeWS()
    conn = _conn(hub, ws)
    conn.claims = replace(
        conn.claims, scopes=("ops:read", "ops:logs", *(("ops:audit",) if audit else ()))
    )

    async def read_replay(subs, _h):
        hub._dispatch([_row(2, topic="action", actor="kim"), _row(3)])  # 읽는 동안 들어온다.
        return {sub.sub_id: [_row(1, topic=sub.spec.name)] for sub in subs}

    hub._read_replay = read_replay
    await hub._subscribe(conn, OpsSubscribeMessage(type="subscribe", id="s", subs=[
        OpsSubscriptionSpec(sub_id="act", topic="action", since="0"),
        OpsSubscriptionSpec(sub_id="run", topic="dagster.run", since="0"),
    ]))
    await _drain(conn)
    got = [(f["topic"], f["seq"]) for f in ws.sent if f["type"] == "event"]
    runs = [("dagster.run", "1"), ("dagster.run", "3")]
    assert got == ([("action", "1"), ("action", "2"), *runs] if audit else runs)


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
