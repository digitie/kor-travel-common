# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""`WS {ops}/live`·polling 대체·ticket 발급 경로 통합 시험(실제 PostgreSQL + TestClient)."""

from __future__ import annotations

import asyncio
import base64
import json
import threading
import time
from contextlib import asynccontextmanager

import pytest
from fastapi import FastAPI, Header
from opspg import DSN, _app_engine, drop_ledger, make_ledger
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from starlette.testclient import TestClient, WebSocketDenialResponse
from starlette.websockets import WebSocketDisconnect

from kortravelcommon.ops.events import emit_event, purge_ledger, read_live_cursor
from kortravelcommon.ops.live import LiveHub, LiveLimits, Principal, build_live_router
from kortravelcommon.ops.ticket import issue_ticket, verify_ticket

pytestmark = pytest.mark.pg

KEY = "k" * 32
ORIGIN = "https://admin.test"
AUD = "test-ops-live"
PROTO = "kt-ops-live.v1"


def _run(coro):
    return asyncio.run(coro)


@pytest.fixture
def led():
    async def setup():
        engine = create_async_engine(DSN)
        ledger = await make_ledger(engine)
        await ledger.app.dispose()
        await engine.dispose()
        return ledger

    ledger = _run(setup())
    yield ledger

    async def teardown():
        ledger.admin = create_async_engine(DSN)
        ledger.app = _app_engine(ledger.runtime)
        await drop_ledger(ledger)
        await ledger.admin.dispose()

    _run(teardown())


def emit(led, key: str, *, topic: str = "dagster.run", n: int = 1, **data) -> None:
    async def go():
        engine = _app_engine(led.runtime)
        try:
            for i in range(n):
                async with engine.begin() as conn:
                    await emit_event(
                        conn, led.schema, topic=topic, key=f"{key}{i if n > 1 else ''}",
                        kind="run.status_changed", data={"run_id": key, **data},
                    )
        finally:
            await engine.dispose()

    _run(go())


def cursor(led) -> str:
    async def go():
        engine = _app_engine(led.runtime)
        try:
            async with engine.connect() as conn:
                return await read_live_cursor(conn, led.schema)
        finally:
            await engine.dispose()

    return _run(go())


def make_app(led, **limit_overrides):
    base = {"hb_interval_seconds": 0.2, "ticket_settle_seconds": 0.01}
    limits = LiveLimits(**{**base, **limit_overrides})
    state: dict = {}

    async def authenticate(
        x_test_sub: str = Header("admin"), x_test_scopes: str = Header("ops:read")
    ) -> Principal:
        return Principal(x_test_sub, frozenset(x_test_scopes.split(",")))

    holder: dict = {}

    @asynccontextmanager
    async def lifespan(app):
        engine = _app_engine(led.runtime)
        hub = LiveHub(
            engine, led.schema, audience=AUD, ticket_keys=KEY, allowed_origins={ORIGIN},
            limits=limits, tailer_interval_seconds=0.05,
        )
        state["hub"] = hub
        app.include_router(build_live_router(hub, authenticate=authenticate), prefix="/v1/ops")
        yield
        await hub.shutdown()
        await engine.dispose()

    app = FastAPI(lifespan=lifespan)
    holder["state"] = state
    return app, state


def ticket(sub="admin", scopes=("ops:read",), origin=ORIGIN, **kw) -> str:
    return issue_ticket(KEY, aud=AUD, sub=sub, scopes=scopes, origin=origin, **kw)


def connect(client, tkt=None, *, origin=ORIGIN, protocols=None):
    headers = {"origin": origin} if origin else {}
    if protocols is None:
        protocols = [PROTO, tkt or ticket()]
    return client.websocket_connect("/v1/ops/live", subprotocols=protocols, headers=headers)


def recv_until(ws, pred, limit=400):
    frames = []
    for _ in range(limit):
        frame = ws.receive_json()
        frames.append(frame)
        if pred(frame):
            return frames
    raise AssertionError(f"조건 프레임이 오지 않음: {frames[-5:]}")


def events_of(frames):
    return [f for f in frames if f["type"] == "event"]


def test_origin_and_subprotocol_rejected_before_accept(led) -> None:
    app, _ = make_app(led)
    with TestClient(app) as client:
        for origin, protocols in [
            ("https://evil.test", None),
            (None, None),
            (ORIGIN, ["kt1.only-ticket"]),
        ]:
            with pytest.raises(WebSocketDenialResponse) as info:
                with connect(client, origin=origin, protocols=protocols):
                    pass
            assert info.value.status_code == 403


def test_ticket_failures_close_with_codes(led) -> None:
    app, _ = make_app(led)
    now = int(time.time())
    with TestClient(app) as client:
        cases = [
            ("kt1.bad.sig", 4401),
            (ticket(origin="https://other.test"), 4401),
            (issue_ticket("z" * 32, aud=AUD, sub="a", scopes=[], origin=ORIGIN), 4401),
            (ticket(now=now - 120), 4408),
        ]
        for tkt, code in cases:
            with connect(client, tkt) as ws:
                assert ws.accepted_subprotocol == PROTO
                with pytest.raises(WebSocketDisconnect) as info:
                    ws.receive_json()
                assert info.value.code == code
        reused = ticket()
        with connect(client, reused) as ws:
            assert ws.receive_json()["type"] == "hello"
        with connect(client, reused) as ws:  # nonce 1회 사용
            with pytest.raises(WebSocketDisconnect) as info:
                ws.receive_json()
            assert info.value.code == 4401


def test_hello_subscribe_replay_and_live(led) -> None:
    before = cursor(led)
    emit(led, "r", n=3)
    app, _ = make_app(led)
    with TestClient(app) as client, connect(client, ticket(scopes=("ops:read",))) as ws:
        assert ws.accepted_subprotocol == PROTO  # ticket을 되싣지 않는다
        hello = ws.receive_json()
        assert hello["type"] == "hello" and len(hello["ledger_id"]) == 36
        allowed = hello["topics_allowed"]
        assert "dagster.run" in allowed and "log.tail" not in allowed
        assert hello["replay"] == {"purged_through": "0", "max_events": 1000}
        ws.send_json({"type": "subscribe", "id": "s1", "subs": [
            {"sub_id": "runs#1", "topic": "dagster.run", "since": before}]})
        frames = recv_until(ws, lambda f: f["type"] == "event" and f["key"] == "r2")
        [said] = [f for f in frames if f["type"] == "subscribed"]
        assert said["subs"][0]["replayed"] == 3
        replayed = events_of(frames)
        assert [e["key"] for e in replayed] == ["r0", "r1", "r2"]
        assert all(e["sub_ids"] == ["runs#1"] and e["ts"].endswith("+09:00") for e in replayed)
        emit(led, "live")
        frames = recv_until(ws, lambda f: f["type"] == "event")
        live = events_of(frames)[0]
        assert live["key"] == "live" and int(live["seq"]) > int(replayed[-1]["seq"])
        hb = recv_until(ws, lambda f: f["type"] == "hb")[-1]
        assert int(hb["delivered_through"]["runs#1"]) >= int(live["seq"])


def test_handoff_has_no_gap_or_duplicate_under_concurrent_writes(led) -> None:
    since = cursor(led)
    stop = threading.Event()

    def writer():
        i = 0
        while not stop.is_set() and i < 60:
            emit(led, f"w{i:03d}")
            i += 1

    thread = threading.Thread(target=writer)
    app, _ = make_app(led)
    with TestClient(app) as client, connect(client) as ws:
        ws.receive_json()
        thread.start()
        time.sleep(0.3)  # 일부는 재전송, 일부는 버퍼·실시간으로 오게 한다
        ws.send_json({"type": "subscribe", "id": "s", "subs": [
            {"sub_id": "a#1", "topic": "dagster.run", "since": since}]})
        thread.join()
        final = int(cursor(led))
        frames = recv_until(
            ws,
            lambda f: f["type"] == "hb" and int(f["delivered_through"].get("a#1", 0)) >= final,
        )
    seqs = [int(e["seq"]) for e in events_of(frames)]
    assert seqs == sorted(set(seqs)), "순서 위반 또는 중복"

    async def committed():
        engine = create_async_engine(DSN)
        try:
            async with engine.connect() as conn:
                rows = await conn.execute(
                    text(f"SELECT seq FROM {led.schema}.ops_event WHERE seq > :s ORDER BY seq"),
                    {"s": int(since)},
                )
                return [int(r[0]) for r in rows]
        finally:
            await engine.dispose()

    assert seqs == _run(committed()), "handoff 빈틈"


def test_window_exceeded_reset_and_replay_cap(led) -> None:
    emit(led, "old", n=3)
    _run(_age_and_purge(led))
    app, _ = make_app(led, replay_max_events=2)
    with TestClient(app) as client, connect(client) as ws:
        ws.receive_json()
        ws.send_json({"type": "subscribe", "id": "s", "subs": [
            {"sub_id": "x#1", "topic": "dagster.run", "since": "0"}]})
        frames = recv_until(ws, lambda f: f["type"] == "reset")
        assert frames[-1] == {"type": "reset", "sub_id": "x#1", "reason": "window_exceeded"}
        since = cursor(led)
        emit(led, "many", n=3)
        ws.send_json({"type": "subscribe", "id": "s2", "subs": [
            {"sub_id": "x#2", "topic": "dagster.run", "since": since}]})
        frames = recv_until(ws, lambda f: f["type"] == "reset")
        assert frames[-1]["sub_id"] == "x#2" and frames[-1]["reason"] == "window_exceeded"
        # reset된 sub_id는 다시 쓸 수 없다
        ws.send_json({"type": "subscribe", "id": "s3", "subs": [
            {"sub_id": "x#2", "topic": "dagster.run", "since": cursor(led)}]})
        err = recv_until(ws, lambda f: f["type"] == "error")[-1]
        assert err == {"type": "error", "id": "s3", "code": "SUB_ID_REUSED"}


async def _age_and_purge(led) -> None:
    admin = create_async_engine(DSN)
    try:
        async with admin.begin() as conn:
            await conn.execute(
                text(f"UPDATE {led.schema}.ops_event SET created_at = now() - interval '2 days'")
            )
    finally:
        await admin.dispose()
    engine = _app_engine(led.runtime)
    try:
        await purge_ledger(engine, led.schema)
    finally:
        await engine.dispose()


@pytest.mark.parametrize(
    "sub,code",
    [
        ({"sub_id": "a", "topic": "nope", "since": "0"}, "UNKNOWN_TOPIC"),
        ({"sub_id": "a", "topic": "log.tail", "since": "0"}, "SCOPE_DENIED"),
        ({"sub_id": "a", "topic": "dagster.run", "since": "0", "filter": {"x": "1"}}, "BAD_FILTER"),
        ({"sub_id": "a", "topic": "dagster.step", "since": "0"}, "BAD_FILTER"),
        ({"sub_id": "a", "topic": "dagster.run"}, "SINCE_REQUIRED"),
    ],
)
def test_subscribe_errors(led, sub, code) -> None:
    app, _ = make_app(led)
    with TestClient(app) as client, connect(client) as ws:
        ws.receive_json()
        ws.send_json({"type": "subscribe", "id": "e", "subs": [sub]})
        assert recv_until(ws, lambda f: f["type"] == "error")[-1] == {
            "type": "error", "id": "e", "code": code}


def test_too_many_subscriptions_and_bad_message(led) -> None:
    app, _ = make_app(led, subscriptions_per_connection=1)
    with TestClient(app) as client, connect(client) as ws:
        ws.receive_json()
        c = cursor(led)
        ws.send_json({"type": "subscribe", "id": "e", "subs": [
            {"sub_id": "a", "topic": "dagster.run", "since": c},
            {"sub_id": "b", "topic": "dagster.run", "since": c}]})
        err = recv_until(ws, lambda f: f["type"] == "error")[-1]
        assert err["code"] == "TOO_MANY_SUBSCRIPTIONS"
        ws.send_text('{"type":"bogus","id":"z"}')
        assert recv_until(ws, lambda f: f["type"] == "error")[-1] == {
            "type": "error", "id": "z", "code": "BAD_MESSAGE"}
        ws.send_json({"type": "ping", "id": "p"})
        assert recv_until(ws, lambda f: f["type"] == "pong")[-1] == {"type": "pong", "id": "p"}


def test_quiet_topic_delivered_through_advances_and_filter(led) -> None:
    app, _ = make_app(led)
    with TestClient(app) as client, connect(client) as ws:
        ws.receive_json()
        c = cursor(led)
        ws.send_json({"type": "subscribe", "id": "s", "subs": [
            {"sub_id": "quiet#1", "topic": "dagster.sensor", "since": c},
            {"sub_id": "only#1", "topic": "dagster.run", "since": c,
             "filter": {"run_id": "keep"}}]})
        emit(led, "drop")
        emit(led, "keep")
        target = int(cursor(led))
        frames = recv_until(
            ws,
            lambda f: f["type"] == "hb"
            and int(f["delivered_through"].get("quiet#1", 0)) >= target,
        )
        assert [e["data"]["run_id"] for e in events_of(frames)] == ["keep"]


def test_lease_rate_limit_and_frame_limits(led) -> None:
    app, _ = make_app(led, lease_seconds=0.5)
    with TestClient(app) as client, connect(client) as ws:
        ws.receive_json()
        bye = recv_until(ws, lambda f: f["type"] == "bye")[-1]
        assert bye["code"] == 4000 and bye["reason"] == "reauth"
        with pytest.raises(WebSocketDisconnect) as info:
            ws.receive_json()
        assert info.value.code == 4000
    app, _ = make_app(led, rate_burst=2, rate_per_second=0.01)
    with TestClient(app) as client, connect(client) as ws:
        ws.receive_json()
        for i in range(3):
            ws.send_json({"type": "ping", "id": str(i)})
        assert recv_until(ws, lambda f: f["type"] == "error")[-1]["code"] == "RATE_LIMITED"
    app, _ = make_app(led)
    with TestClient(app) as client, connect(client) as ws:
        ws.receive_json()
        ws.send_text("x" * 5000)
        bye = recv_until(ws, lambda f: f["type"] == "bye")[-1]
        assert bye["code"] == 1009
    app, _ = make_app(led)
    with TestClient(app) as client, connect(client) as ws:
        ws.receive_json()
        ws.send_bytes(b"\x00")
        assert recv_until(ws, lambda f: f["type"] == "bye")[-1]["code"] == 1003


def test_per_subject_limit_and_shutdown_jitter(led) -> None:
    app, state = make_app(led, per_subject_connections=1)
    with TestClient(app) as client:
        with connect(client) as ws1:
            ws1.receive_json()
            with connect(client) as ws2:
                with pytest.raises(WebSocketDisconnect) as info:
                    ws2.receive_json()
                assert info.value.code == 4429
            client.portal.call(state["hub"].shutdown)
            bye = recv_until(ws1, lambda f: f["type"] == "bye")[-1]
            assert bye["code"] == 1001 and 0 <= bye["reconnect_after_ms"] <= 5000


def _subs_param(subs) -> str:
    return base64.urlsafe_b64encode(json.dumps(subs).encode()).rstrip(b"=").decode()


def test_polling_fallback(led) -> None:
    since = cursor(led)
    emit(led, "p", n=5)
    emit(led, "log", topic="log.tail", level="ERROR")
    app, _ = make_app(led)
    with TestClient(app) as client:
        r = client.get("/v1/ops/live/events", params={
            "subs": _subs_param([{"sub_id": "a", "topic": "dagster.run", "since": since}]),
            "max_events": 2})
        assert r.status_code == 200, r.text
        body = r.json()
        assert len(body["data"]["ledger_id"]) == 36  # 리뷰 B-5: cursor와 짝
        assert [e["key"] for e in body["data"]["events"]] == ["p0", "p1"]
        through = body["data"]["delivered_through"]["a"]
        assert through == body["data"]["events"][-1]["seq"]
        assert body["meta"]["request_id"] and body["meta"]["duration_ms"] >= 0
        r = client.get("/v1/ops/live/events", params={
            "subs": _subs_param([{"sub_id": "a", "topic": "dagster.run", "since": through}])})
        rest = r.json()["data"]
        assert [e["key"] for e in rest["events"]] == ["p2", "p3", "p4"]
        assert int(rest["delivered_through"]["a"]) == int(cursor(led))  # 끝까지 평가함
        r = client.get("/v1/ops/live/events", params={
            "subs": _subs_param([{"sub_id": "l", "topic": "log.tail", "since": since}])})
        assert r.status_code == 403 and r.json()["code"] == "SCOPE_DENIED"
        r = client.get("/v1/ops/live/events", headers={"x-test-scopes": "ops:read,ops:logs"},
                       params={"subs": _subs_param([{"sub_id": "l", "topic": "log.tail",
                                                     "since": since,
                                                     "filter": {"min_level": "WARNING"}}])})
        assert [e["key"] for e in r.json()["data"]["events"]] == ["log"]
        r = client.get("/v1/ops/live/events", params={"subs": "!!"})
        assert r.status_code == 422
        assert r.headers["content-type"].startswith("application/problem+json")
    _run(_age_and_purge(led))
    with TestClient(app) as client:
        r = client.get("/v1/ops/live/events", params={
            "subs": _subs_param([{"sub_id": "a", "topic": "dagster.run", "since": "0"}])})
        assert r.json()["data"]["resets"] == [{"sub_id": "a", "reason": "window_exceeded"}]


def test_only_an_auditor_receives_other_peoples_actions(led) -> None:
    """권한이 모자라도 구독은 되고, 함께 신청한 다른 주제는 그대로 온다."""
    base = ("ops:read", "ops:logs")
    for scopes, seen in ((base, []), ((*base, "ops:audit"), ["before", "during"])):
        since = cursor(led)
        emit(led, "before", topic="action")
        app, _ = make_app(led)
        with TestClient(app) as client, connect(client, ticket(scopes=scopes)) as ws:
            assert ("action" in ws.receive_json()["topics_allowed"]) is bool(seen)
            ws.send_json({"type": "subscribe", "id": "s", "subs": [
                {"sub_id": "act#1", "topic": "action", "since": since},
                {"sub_id": "run#1", "topic": "dagster.run", "since": since}]})
            recv_until(ws, lambda f: f["type"] == "subscribed")  # 느리면 hb가 먼저 온다.
            emit(led, "during", topic="action")
            emit(led, "end")
            frames = recv_until(ws, lambda f: f["type"] == "event" and f["key"] == "end")
            polled = client.get(
                "/v1/ops/live/events", headers={"x-test-scopes": ",".join(scopes)},
                params={"subs": _subs_param([
                    {"sub_id": "a", "topic": "action", "since": since},
                    {"sub_id": "r", "topic": "dagster.run", "since": since},
                ])},
            )
        assert [f["key"] for f in events_of(frames)] == [*seen, "end"]
        assert [e["key"] for e in polled.json()["data"]["events"]] == [*seen, "end"]


def test_ticket_issue_route(led) -> None:
    app, _ = make_app(led, ticket_issue_per_minute=2)
    with TestClient(app) as client:
        r = client.post("/v1/ops/live/ticket", headers={
            "origin": ORIGIN, "sec-fetch-site": "same-site", "x-test-scopes": "ops:read,ops:logs"})
        assert r.status_code == 200, r.text
        data = r.json()["data"]
        claims = verify_ticket(data["ticket"], KEY, aud=AUD, origin=ORIGIN)
        assert set(claims.scopes) == {"ops:read", "ops:logs"} and data["protocol"] == PROTO
        assert r.headers["cache-control"] == "no-store"
        with connect(client, data["ticket"]) as ws:
            assert "log.tail" in ws.receive_json()["topics_allowed"]
        assert client.post("/v1/ops/live/ticket", headers={"origin": "https://evil.test"}).status_code == 403  # noqa: E501
        assert client.post("/v1/ops/live/ticket", headers={"origin": ORIGIN,
                                                           "sec-fetch-site": "cross-site"}).status_code == 403  # noqa: E501
        assert client.post("/v1/ops/live/ticket", headers={"origin": ORIGIN}).status_code == 200
        r = client.post("/v1/ops/live/ticket", headers={"origin": ORIGIN})
        assert r.status_code == 429 and r.json()["code"] == "RATE_LIMITED"


def test_since_ahead_of_head_resets_and_replay_bigger_than_queue(led) -> None:
    """리뷰 A-8: since > head(원장 되감김)는 reset. A-5: 큐 상한보다 큰 재전송도 reset 없음."""
    since = cursor(led)
    emit(led, "q", n=6)
    app, _ = make_app(led, queue_events=2)
    with TestClient(app) as client, connect(client) as ws:
        ws.receive_json()
        ws.send_json({"type": "subscribe", "id": "s", "subs": [
            {"sub_id": "big#1", "topic": "dagster.run", "since": since}]})
        frames = recv_until(ws, lambda f: f["type"] == "event" and f["key"] == "q5")
        assert not [f for f in frames if f["type"] == "reset"]
        assert [e["key"] for e in events_of(frames)] == [f"q{i}" for i in range(6)]
        ahead = str(int(cursor(led)) + 1000)
        ws.send_json({"type": "subscribe", "id": "s2", "subs": [
            {"sub_id": "ahead#1", "topic": "dagster.run", "since": ahead}]})
        reset = recv_until(ws, lambda f: f["type"] == "reset")[-1]
        assert reset == {"type": "reset", "sub_id": "ahead#1", "reason": "window_exceeded"}
        r = client.get("/v1/ops/live/events", params={
            "subs": _subs_param([{"sub_id": "a", "topic": "dagster.run", "since": ahead}])})
        assert r.json()["data"]["resets"] == [{"sub_id": "a", "reason": "window_exceeded"}]


def test_tailer_gap_past_watermark_resets_durable_subs(led) -> None:
    """리뷰 A-16: tailer가 삭제 경계보다 뒤처지면 원장 구독을 reset한다."""
    app, _ = make_app(led)
    with TestClient(app) as client, connect(client) as ws:
        ws.receive_json()
        ws.send_json({"type": "subscribe", "id": "s", "subs": [
            {"sub_id": "g#1", "topic": "dagster.run", "since": cursor(led)}]})
        recv_until(ws, lambda f: f["type"] == "subscribed")

        async def jump():
            admin = create_async_engine(DSN)
            try:
                async with admin.begin() as conn:
                    await conn.execute(text(
                        f"UPDATE {led.schema}.ops_event_watermark SET purged_through = 999999"))
            finally:
                await admin.dispose()

        _run(jump())
        reset = recv_until(ws, lambda f: f["type"] == "reset")[-1]
        assert reset == {"type": "reset", "sub_id": "g#1", "reason": "window_exceeded"}


def test_no_topic_scope_closes_4403_and_openapi_documents_routes(led) -> None:
    """리뷰 B-14: 볼 수 있는 topic이 없는 ticket은 4403. B-8: 라우트 응답이 OpenAPI에 실린다."""
    app, _ = make_app(led)
    with TestClient(app) as client:
        with connect(client, ticket(scopes=("other:scope",))) as ws:
            with pytest.raises(WebSocketDisconnect) as info:
                ws.receive_json()
            assert info.value.code == 4403
        spec = client.get("/openapi.json").json()
        poll = spec["paths"]["/v1/ops/live/events"]["get"]["responses"]
        assert {"200", "403", "422"} <= set(poll)
        assert "OpsLiveTicket" in json.dumps(spec)
        r = client.get("/v1/ops/live/events")  # subs 없음도 problem+json
        assert r.status_code == 422 and r.json()["code"] == "BAD_SUBS"


def test_ledger_id_change_closes_all_connections_with_1012(led) -> None:
    """원장 복원·재생성으로 ledger_id가 바뀌면 허브가 모든 연결을 1012(jitter 힌트)로 닫는다."""
    app, _ = make_app(led)
    with TestClient(app) as client, connect(client) as ws:
        hello = ws.receive_json()
        ws.send_json({"type": "subscribe", "id": "s", "subs": [
            {"sub_id": "l#1", "topic": "dagster.run", "since": cursor(led)}]})
        recv_until(ws, lambda f: f["type"] == "subscribed")

        async def rotate():
            admin = create_async_engine(DSN)
            try:
                async with admin.begin() as conn:
                    await conn.execute(text(
                        f"UPDATE {led.schema}.ops_event_watermark "
                        "SET ledger_id = gen_random_uuid()"))
            finally:
                await admin.dispose()

        _run(rotate())
        bye = recv_until(ws, lambda f: f["type"] == "bye")[-1]
        assert bye["code"] == 1012 and bye["reason"] == "ledger_reset"
        assert 0 <= bye["reconnect_after_ms"] <= 5000
        with pytest.raises(WebSocketDisconnect) as info:
            ws.receive_json()
        assert info.value.code == 1012
        with connect(client) as ws2:  # 새 hello는 새 ledger_id를 알린다
            assert ws2.receive_json()["ledger_id"] != hello["ledger_id"]


def test_seq_rewind_with_same_ledger_id_closes_with_1012(led) -> None:
    """같은 ledger_id로 복원돼 seq가 되감기면(head < high_water)도 닫는다(리뷰 A-5)."""
    emit(led, "before", n=3)
    app, _ = make_app(led)
    with TestClient(app) as client, connect(client) as ws:
        ws.receive_json()
        ws.send_json({"type": "subscribe", "id": "s", "subs": [
            {"sub_id": "r#1", "topic": "dagster.run", "since": cursor(led)}]})
        recv_until(ws, lambda f: f["type"] == "subscribed")

        async def rewind():
            admin = create_async_engine(DSN)
            try:
                async with admin.begin() as conn:
                    await conn.execute(text(f"DELETE FROM {led.schema}.ops_event"))
            finally:
                await admin.dispose()

        _run(rewind())
        bye = recv_until(ws, lambda f: f["type"] == "bye")[-1]
        assert bye["code"] == 1012 and bye["reason"] == "ledger_reset"
