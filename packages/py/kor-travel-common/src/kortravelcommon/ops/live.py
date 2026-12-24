# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""운영 실시간 채널 `WS {ops}/live` — FastAPI 라우터 생성기, 구독 색인, 송신 큐, polling 대체.

설계 `docs/architecture/ops-console.md` §5(ADR-022). 앱은 다음을 주입한다:

- `LiveHub(engine, schema, ...)`: 프로세스당 하나(원장 tailer 하나를 가진다).
- `build_live_router(hub, authenticate=...)`: `{ops}` 접두 아래에 포함한다. 경로는
  `WS /live`, `POST /live/ticket`(세션이 API에 있는 앱), `GET /live/events`(polling 대체).
- `authenticate`: 관리자 REST 인증 의존성 — `Principal(sub, scopes)`를 돌려준다(앱 소유).

검증 순서(accept 전): `Origin` ∈ 허용 목록이 아니면 accept하지 않고 HTTP 403 → 인증 전 상한 →
ticket 서명·`aud`·`exp`·`origin` → nonce 1회 사용(DB claim) → scope. ticket 실패는 accept 뒤
0.25초 settle 후 4401/4408로 닫는다(브라우저가 1006 대신 실제 코드를 보게).
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import json
import logging
import random
import time
import uuid
from collections import deque
from collections.abc import Awaitable, Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

# FastAPI가 라우트 annotation을 모듈 전역에서 해석하므로 실제로 import한다(extra `ops`).
from fastapi import APIRouter, Depends, Request, WebSocket
from pydantic import TypeAdapter, ValidationError

from .events import _ident, read_live_cursor
from .models import (
    OpsDisconnectMessage,
    OpsEnvelope,
    OpsLivePollData,
    OpsLiveTicket,
    OpsPingMessage,
    OpsProblem,
    OpsSubscribeMessage,
    OpsSubscriptionSpec,
    OpsUnsubscribeMessage,
    to_kst_iso,
)
from .request_id import is_valid_request_id
from .tailer import LedgerRow, LedgerTailer, rows_from_result, select_after_sql
from .ticket import TicketClaims, TicketError, nonce_digest, verify_ticket

if TYPE_CHECKING:  # pragma: no cover
    from sqlalchemy.ext.asyncio import AsyncEngine

__all__ = [
    "DEFAULT_TOPICS",
    "LIVE_SUBPROTOCOL",
    "LiveHub",
    "LiveLimits",
    "Principal",
    "SCOPE_AUDIT",
    "TopicSpec",
    "app_topic",
    "build_live_router",
    "can_read_audit",
]

logger = logging.getLogger("kortravelcommon.ops.live")

LIVE_SUBPROTOCOL = "kt-ops-live.v1"
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
_LEVEL_RANK = {name: i for i, name in enumerate(LOG_LEVELS)}
_MAX_FILTER_VALUE = 200


SCOPE_AUDIT = "ops:audit"
"""다른 계정의 동작까지 실시간으로 받는 권한. 관리자에게만 준다."""


def can_read_audit(scopes: Collection[str]) -> bool:
    """동작 이벤트의 key와 data 모두 작업자 식별자를 포함한다. REST 감사 조회도 같은 조건이다."""
    return "ops:read" in scopes and "ops:logs" in scopes


# topic 레지스트리(§5.4) ---------------------------------------------------------
@dataclass(frozen=True)
class TopicSpec:
    name: str
    durable: bool
    scope: str
    filter_keys: frozenset[str] = frozenset()
    required_filter: frozenset[str] = frozenset()

    def permits(self, scopes: Collection[str]) -> bool:
        # 앱이 이전 action 명세를 직접 등록해도 공용 감사 권한을 낮출 수 없다.
        if self.name == "action" or self.scope == "ops:logs":
            return self.scope in scopes and can_read_audit(scopes)
        return self.scope in scopes

    def delivers(self, scopes: Collection[str]) -> bool:
        """구독한 뒤 이벤트를 실제로 받는가.

        동작 이벤트에는 누가 했는지가 들어 있어 `SCOPE_AUDIT`가 있어야 보낸다. 없으면 구독은 되지만
        아무것도 오지 않는다. 구독을 거절하면 함께 신청한 다른 주제까지 끊기기 때문이다.
        """
        return self.permits(scopes) and (self.name != "action" or SCOPE_AUDIT in scopes)

    def check_filter(self, flt: Mapping[str, str] | None) -> bool:
        keys = set(flt or {})
        if not keys <= self.filter_keys or not self.required_filter <= keys:
            return False
        for k, v in (flt or {}).items():
            if not v or len(v) > _MAX_FILTER_VALUE:
                return False
            if k == "min_level" and v not in _LEVEL_RANK:
                return False
        return True


def _spec(name: str, durable: bool, scope: str, keys: Iterable[str] = (), required: Iterable[str] = ()) -> TopicSpec:  # noqa: E501
    return TopicSpec(name, durable, scope, frozenset(keys), frozenset(required))


DEFAULT_TOPICS: tuple[TopicSpec, ...] = (
    _spec("dagster.run", True, "ops:read", ("job_key", "run_id", "status")),
    _spec("dagster.step", True, "ops:read", ("run_id",), ("run_id",)),
    _spec("dagster.schedule", True, "ops:read", ("name",)),
    _spec("dagster.sensor", True, "ops:read", ("name",)),
    _spec("dagster.location", True, "ops:read"),
    _spec("failure.signature", True, "ops:read", ("state",)),
    _spec("dataset.freshness", True, "ops:read", ("dataset_key",)),
    _spec("action", True, "ops:logs", ("target_kind",)),
    _spec("dependency.health", True, "ops:read"),
    _spec("call.outbound", True, "ops:read", ("target",)),
    _spec("log.tail", True, "ops:logs", ("source", "min_level")),
    _spec("dagster.run_log", False, "ops:logs", ("run_id", "min_level", "step_key"), ("run_id",)),
    _spec("metrics.host", False, "ops:metrics", ("host",)),
    _spec("metrics.container", False, "ops:metrics", ("host",)),
    _spec("metrics.run", False, "ops:metrics", ("run_id",), ("run_id",)),
    _spec("db.pressure", False, "ops:metrics"),
)


def app_topic(
    app: str,
    name: str,
    *,
    durable: bool,
    scope: str = "ops:read",
    filter_keys: Iterable[str] = (),
    required_filter: Iterable[str] = (),
) -> TopicSpec:
    """앱 고유 topic `x.<app>.<name>`."""
    _ident(app, "앱")
    _ident(name, "topic")
    return _spec(f"x.{app}.{name}", durable, scope, filter_keys, required_filter)


def _matches(spec: TopicSpec, flt: Mapping[str, str] | None, data: Mapping[str, Any]) -> bool:
    if not flt:
        return True
    for k, v in flt.items():
        if k == "min_level":
            level = data.get("level")
            if not isinstance(level, str) or _LEVEL_RANK.get(level, -1) < _LEVEL_RANK[v]:
                return False
        elif str(data.get(k)) != v:
            return False
    return True


# 설정 ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Principal:
    """인증된 주체. `sub`은 앱의 불투명 사용자 id(이메일 아님)."""

    sub: str
    scopes: frozenset[str]


@dataclass(frozen=True)
class LiveLimits:
    """§5.8 표. 시험이 줄일 수 있도록 값으로 둔다."""

    hb_interval_seconds: float = 15.0
    lease_seconds: float = 15 * 60
    max_frame_bytes: int = 64 * 1024
    max_client_frame_bytes: int = 4 * 1024
    queue_events: int = 500
    queue_bytes: int = 1024 * 1024
    backpressure_resets_to_close: int = 3
    backpressure_window_seconds: float = 60.0
    rate_per_second: float = 10.0
    rate_burst: float = 20.0
    rate_violations_to_close: int = 20
    per_subject_connections: int = 5
    per_process_connections: int = 200
    preauth_connections: int = 20
    handshake_timeout_seconds: float = 5.0
    subscriptions_per_connection: int = 32
    replay_max_events: int = 1000
    replay_concurrency: int = 4
    buffer_max_events: int = 5000
    ticket_settle_seconds: float = 0.25
    ticket_issue_per_minute: int = 10
    shutdown_jitter_ms: int = 5000
    poll_max_events: int = 500
    volatile_max_entries: int = 1000
    poll_scan_rows: int = 5000


# 구독·연결 ----------------------------------------------------------------------
@dataclass(eq=False)
class _Sub:
    sub_id: str
    spec: TopicSpec
    flt: dict[str, str] | None
    conn: _Connection
    since: int = 0
    state: str = "live"  # replaying | live | ended
    buffer: list[LedgerRow] = field(default_factory=list)
    written_through: int = 0
    holds_tailer: bool = False

    def wants(self, data: Mapping[str, Any]) -> bool:
        return self.spec.delivers(self.conn.claims.scopes) and _matches(self.spec, self.flt, data)


def _b64url_decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _event_payload(row: LedgerRow, max_bytes: int) -> str:
    """구독 id를 뺀 이벤트 JSON(연결마다 `sub_ids`만 앞에 붙인다)."""
    body = {
        "type": "event",
        "topic": row.topic,
        "key": row.key,
        "seq": str(row.seq),
        "ts": to_kst_iso(row.created_at),
        "kind": row.kind,
        "v": 1,
        "data": row.data,
        "data_ref": row.data_ref,
    }
    text = json.dumps(body, ensure_ascii=False, separators=(",", ":"))
    if len(text.encode("utf-8")) > max_bytes - 512:
        body["data"] = {"truncated": True}
        text = json.dumps(body, ensure_ascii=False, separators=(",", ":"))
    return text


def _with_sub_ids(payload: str, sub_ids: Iterable[str]) -> str:
    ids = json.dumps(sorted(sub_ids), ensure_ascii=False, separators=(",", ":"))
    return '{"sub_ids":' + ids + "," + payload[1:]


class _Connection:
    def __init__(self, hub: LiveHub, ws: WebSocket, claims: TicketClaims) -> None:
        self.hub = hub
        self.ws = ws
        self.claims = claims
        self.limits = hub.limits
        self.conn_id = uuid.uuid4().hex
        self.subs: dict[str, _Sub] = {}
        self.used_sub_ids: set[str] = set()
        self.queue: deque[tuple[Any, ...]] = deque()
        self.queued_events = 0
        self.queued_bytes = 0
        self.control: deque[str] = deque()
        self.volatile: dict[tuple[str, str], tuple[str, frozenset[str]]] = {}
        self.wake = asyncio.Event()
        self.done = asyncio.Event()
        self.close_code: int | None = None
        self.backpressure_times: deque[float] = deque()
        self.tokens = self.limits.rate_burst
        self.tokens_at = time.monotonic()
        self.violations: deque[float] = deque()

    # 큐 -----------------------------------------------------------------------
    def _active(self, sub_ids: Iterable[str]) -> list[str]:
        out = []
        for sub_id in sub_ids:
            sub = self.subs.get(sub_id)
            if sub is not None and sub.state != "ended":
                out.append(sub_id)
        return out

    def push_control(self, frame: Mapping[str, Any]) -> None:
        self.control.append(json.dumps(frame, ensure_ascii=False, separators=(",", ":")))
        self.wake.set()

    def push_ordered(self, frame: Mapping[str, Any]) -> None:
        self.queue.append(("raw", json.dumps(frame, ensure_ascii=False, separators=(",", ":"))))
        self.wake.set()

    def push_event(
        self, payload: str, seq: int, sub_ids: Sequence[str], *, replay: bool = False
    ) -> None:
        """실시간 이벤트는 큐 상한을 넘으면 그 구독을 reset한다.

        재전송(구독 직후 한 번, 상한 `replay_max_events`)은 상한 검사를 건너뛴다 — 재전송 창이
        큐 상한보다 커도 reset 고리가 생기지 않는다.
        """
        size = len(payload) + 64
        if not replay and (
            self.queued_events + 1 > self.limits.queue_events
            or self.queued_bytes + size > self.limits.queue_bytes
        ):
            for sub_id in sub_ids:
                self.reset(sub_id, "backpressure")
            return
        self.queue.append(("event", payload, frozenset(sub_ids), seq, size))
        self.queued_events += 1
        self.queued_bytes += size
        self.wake.set()

    def push_mark(self, seq: int, sub_ids: Iterable[str]) -> None:
        ids = frozenset(sub_ids)
        if ids:
            self.queue.append(("mark", seq, ids))
            self.wake.set()

    def push_volatile(self, topic: str, key: str, payload: str, sub_ids: Sequence[str]) -> None:
        self.volatile.pop((topic, key), None)  # 키별 최신 1개(밀리면 옛 표본을 버림)
        self.volatile[(topic, key)] = (payload, frozenset(sub_ids))
        while len(self.volatile) > self.limits.volatile_max_entries:  # 느린 클라이언트 상한
            self.volatile.pop(next(iter(self.volatile)))
        self.wake.set()

    def reset(self, sub_id: str, reason: str) -> None:
        """구독을 끝낸다. 큐의 해당 구독 이벤트는 쓰기 때 걸러지고 reset은 제어 칸으로 간다."""
        sub = self.subs.get(sub_id)
        if sub is None or sub.state == "ended":
            return
        self.hub._end_sub(sub)
        self.push_control({"type": "reset", "sub_id": sub_id, "reason": reason})
        if reason == "backpressure":
            now = time.monotonic()
            self.backpressure_times.append(now)
            while self.backpressure_times and now - self.backpressure_times[0] > self.limits.backpressure_window_seconds:  # noqa: E501
                self.backpressure_times.popleft()
            if len(self.backpressure_times) >= self.limits.backpressure_resets_to_close:
                self.close(1013, "backpressure")
            # 버린 이벤트가 큐 상한을 계속 차지하지 않게 지금 정리한다.
            self._compact()

    def _compact(self) -> None:
        kept: deque[tuple[Any, ...]] = deque()
        events = size = 0
        for item in self.queue:
            if item[0] == "event":
                if not self._active(item[2]):
                    continue
                events += 1
                size += item[4]
            kept.append(item)
        self.queue, self.queued_events, self.queued_bytes = kept, events, size

    def close(self, code: int, reason: str, *, reconnect_after_ms: int | None = None) -> None:
        if self.close_code is not None:
            return
        self.close_code = code
        bye: dict[str, Any] = {"type": "bye", "code": code, "reason": reason}
        if reconnect_after_ms is not None:
            bye["reconnect_after_ms"] = reconnect_after_ms
        self.push_control(bye)

    # 쓰기 ---------------------------------------------------------------------
    async def _send(self, text: str) -> None:
        await self.ws.send_text(text)

    async def writer(self) -> None:
        try:
            while True:
                await self.wake.wait()
                self.wake.clear()
                while True:
                    if self.control:
                        text = self.control.popleft()
                        await self._send(text)
                        if self.close_code is not None and '"type":"bye"' in text:
                            await self.ws.close(code=self.close_code)
                            return
                        continue
                    if self.queue:
                        await self._write_item(self.queue.popleft())
                        continue
                    if self.volatile:
                        payload, ids = self.volatile.pop(next(iter(self.volatile)))
                        active = self._active(ids)
                        if active:
                            await self._send(_with_sub_ids(payload, active))
                        continue
                    break
        finally:
            self.done.set()

    async def _write_item(self, item: tuple[Any, ...]) -> None:
        kind = item[0]
        if kind == "event":
            _, payload, ids, seq, size = item
            self.queued_events -= 1
            self.queued_bytes -= size
            active = self._active(ids)
            if active:
                await self._send(_with_sub_ids(payload, active))
                for sub_id in active:
                    sub = self.subs[sub_id]
                    sub.written_through = max(sub.written_through, seq)
        elif kind == "mark":
            _, seq, ids = item
            for sub_id in self._active(ids):
                sub = self.subs[sub_id]
                sub.written_through = max(sub.written_through, seq)
        elif kind == "hb":
            delivered = {
                s.sub_id: str(s.written_through)
                for s in self.subs.values()
                if s.state != "ended" and s.spec.durable
            }
            await self._send(
                json.dumps(
                    {
                        "type": "hb",
                        "server_time": to_kst_iso(datetime.now(UTC)),
                        "delivered_through": delivered,
                    },
                    separators=(",", ":"),
                )
            )
        else:  # raw
            await self._send(item[1])

    async def heartbeat(self) -> None:
        while True:
            await asyncio.sleep(self.limits.hb_interval_seconds)
            self.queue.append(("hb",))
            self.wake.set()

    async def lease(self) -> None:
        await asyncio.sleep(self.limits.lease_seconds)
        self.close(4000, "reauth")

    # 읽기 ---------------------------------------------------------------------
    def _rate_ok(self) -> bool:
        now = time.monotonic()
        self.tokens = min(
            self.limits.rate_burst,
            self.tokens + (now - self.tokens_at) * self.limits.rate_per_second,
        )
        self.tokens_at = now
        if self.tokens >= 1:
            self.tokens -= 1
            return True
        self.violations.append(now)
        while self.violations and now - self.violations[0] > 10:
            self.violations.popleft()
        if len(self.violations) >= self.limits.rate_violations_to_close:
            self.close(4429, "rate_limited")
        return False

    async def reader(self) -> None:
        from starlette.websockets import WebSocketDisconnect

        try:
            while self.close_code is None:
                message = await self.ws.receive()
                if message["type"] == "websocket.disconnect":
                    return
                if message.get("bytes") is not None:
                    self.close(1003, "binary_not_allowed")
                    return
                text = message.get("text") or ""
                if len(text.encode("utf-8")) > self.limits.max_client_frame_bytes:
                    self.close(1009, "frame_too_large")
                    return
                if not self._rate_ok():
                    self.push_control({"type": "error", "code": "RATE_LIMITED"})
                    continue
                await self.handle(text)
        except WebSocketDisconnect:
            return

    async def handle(self, text: str) -> None:
        try:
            msg = _CLIENT_MESSAGE.validate_json(text)
        except ValidationError:
            msg_id = None
            try:
                raw = json.loads(text)
                msg_id = raw.get("id") if isinstance(raw, dict) and isinstance(raw.get("id"), str) else None  # noqa: E501
            except ValueError:
                pass
            self.push_control({"type": "error", "id": msg_id, "code": "BAD_MESSAGE"})
            return
        if isinstance(msg, OpsPingMessage):
            self.push_control({"type": "pong", "id": msg.id})
        elif isinstance(msg, OpsDisconnectMessage):
            self.close(1000, "client")
        elif isinstance(msg, OpsUnsubscribeMessage):
            for sub_id in msg.sub_ids:
                sub = self.subs.get(sub_id)
                if sub is not None and sub.state != "ended":
                    self.hub._end_sub(sub)
        else:
            await self.hub._subscribe(self, msg)


_ClientMessage = OpsSubscribeMessage | OpsUnsubscribeMessage | OpsPingMessage | OpsDisconnectMessage
_CLIENT_MESSAGE: TypeAdapter[_ClientMessage] = TypeAdapter(_ClientMessage)


# 허브 ---------------------------------------------------------------------------
class LiveHub:
    """프로세스당 하나. 원장 tailer·구독 색인·연결 상한·volatile 게시를 가진다."""

    def __init__(
        self,
        engine: AsyncEngine,
        schema: str,
        *,
        audience: str,
        ticket_keys: bytes | str | Sequence[bytes | str],
        allowed_origins: Collection[str],
        topics: Iterable[TopicSpec] = DEFAULT_TOPICS,
        limits: LiveLimits | None = None,
        tailer_interval_seconds: float = 1.0,
        subject_scopes: Callable[[str], Collection[str]] | None = None,
    ) -> None:
        self.engine = engine
        self.schema = _ident(schema, "스키마")
        self.audience = audience
        self.ticket_keys = ticket_keys
        self.subject_scopes = subject_scopes
        self.allowed_origins = frozenset(allowed_origins)
        self.topics: dict[str, TopicSpec] = {}
        for spec in topics:
            if spec.name in self.topics:
                raise ValueError(f"topic 중복: {spec.name}")
            self.topics[spec.name] = spec
        self.limits = limits or LiveLimits()
        self.tailer = LedgerTailer(
            engine, schema, self._dispatch, interval_seconds=tailer_interval_seconds,
            on_gap=self._on_gap, on_ledger_change=self._on_ledger_change,
        )
        self.index: dict[str, set[_Sub]] = {}
        self.connections: set[_Connection] = set()
        self.by_subject: dict[str, int] = {}
        self.preauth = 0
        self.replay_semaphore = asyncio.Semaphore(self.limits.replay_concurrency)
        self.ticket_issues: dict[str, deque[float]] = {}
        self.closing = False

    # 원장 dispatch(동기 — await 없음) -----------------------------------------
    def _dispatch(self, rows: list[LedgerRow]) -> None:
        max_bytes = self.limits.max_frame_bytes
        for row in rows:
            subs = self.index.get(row.topic)
            if not subs:
                continue
            payload: str | None = None
            per_conn: dict[_Connection, list[str]] = {}
            for sub in list(subs):
                if sub.state == "replaying":
                    sub.buffer.append(row)
                    if len(sub.buffer) > self.limits.buffer_max_events:
                        sub.conn.reset(sub.sub_id, "backpressure")
                elif sub.state == "live" and sub.wants(row.data):
                    per_conn.setdefault(sub.conn, []).append(sub.sub_id)
            for conn, ids in per_conn.items():
                if payload is None:
                    payload = _event_payload(row, max_bytes)
                conn.push_event(payload, row.seq, ids)
        last = rows[-1].seq
        for conn in self.connections:
            conn.push_mark(
                last,
                [s.sub_id for s in conn.subs.values() if s.state == "live" and s.spec.durable],
            )

    def _on_ledger_change(self, ledger_id: str) -> None:
        """서빙 중인 원장의 `ledger_id`가 바뀌었다(DB 복원·원장 재생성): 모든 연결을 1012로 닫는다.

        클라이언트는 jitter 뒤 재연결하고 새 hello의 `ledger_id`가 기억과 달라 모든 구독을
        스냅샷부터 다시 읽는다(§5.3). 앱이 따로 감시 task를 두지 않아도 된다.
        """
        logger.warning("원장 ledger_id 변경 감지(%s) — 모든 운영 WS 연결을 닫는다", ledger_id)
        for conn in list(self.connections):
            conn.close(
                1012, "ledger_reset",
                reconnect_after_ms=random.randint(0, self.limits.shutdown_jitter_ms),
            )

    def _on_gap(self) -> None:
        """tailer가 삭제 경계보다 뒤처졌다: 보내지 못한 이벤트가 있으니 원장 구독을 모두 reset."""
        for conn in list(self.connections):
            for sub in list(conn.subs.values()):
                if sub.spec.durable and sub.state != "ended":
                    conn.reset(sub.sub_id, "window_exceeded")

    def publish_volatile(self, topic: str, key: str, kind: str, data: Mapping[str, Any]) -> None:
        """휘발 topic 표본을 구독 중인 연결에 바로 넣는다(원장을 거치지 않음, §5.7)."""
        spec = self.topics.get(topic)
        if spec is None or spec.durable:
            raise ValueError(f"휘발 topic이 아니다: {topic}")
        subs = self.index.get(topic)
        if not subs:
            return
        from .redaction import redact_value

        body = {
            "type": "event",
            "topic": topic,
            "key": key,
            "seq": None,
            "ts": to_kst_iso(datetime.now(UTC)),
            "kind": kind,
            "v": 1,
            "data": redact_value(dict(data)),
            "data_ref": None,
        }
        payload = json.dumps(body, ensure_ascii=False, separators=(",", ":"))
        per_conn: dict[_Connection, list[str]] = {}
        for sub in subs:
            if sub.state == "live" and _matches(spec, sub.flt, data):
                per_conn.setdefault(sub.conn, []).append(sub.sub_id)
        for conn, ids in per_conn.items():
            conn.push_volatile(topic, key, payload, ids)

    def has_subscribers(self, topic: str) -> bool:
        return bool(self.index.get(topic))

    # 구독 ---------------------------------------------------------------------
    def _end_sub(self, sub: _Sub) -> None:
        if sub.state == "ended":
            return
        sub.state = "ended"
        sub.buffer = []
        subs = self.index.get(sub.spec.name)
        if subs is not None:
            subs.discard(sub)
            if not subs:
                del self.index[sub.spec.name]
        if sub.holds_tailer:
            sub.holds_tailer = False
            self.tailer.release()

    def _validate(self, conn: _Connection, specs: Sequence[OpsSubscriptionSpec]) -> str | None:
        active = sum(1 for s in conn.subs.values() if s.state != "ended")
        seen: set[str] = set()
        for spec in specs:
            if spec.sub_id in conn.used_sub_ids or spec.sub_id in seen:
                return "SUB_ID_REUSED"
            seen.add(spec.sub_id)
            topic = self.topics.get(spec.topic)
            if topic is None:
                return "UNKNOWN_TOPIC"
            if not topic.permits(conn.claims.scopes):
                return "SCOPE_DENIED"
            if not topic.check_filter(spec.filter):
                return "BAD_FILTER"
            if topic.durable and spec.since is None:
                return "SINCE_REQUIRED"
        if active + len(specs) > self.limits.subscriptions_per_connection:
            return "TOO_MANY_SUBSCRIPTIONS"
        return None

    async def _subscribe(self, conn: _Connection, msg: OpsSubscribeMessage) -> None:
        error = self._validate(conn, msg.subs)
        if error is not None:
            conn.push_control({"type": "error", "id": msg.id, "code": error})
            return
        durable_specs = [s for s in msg.subs if self.topics[s.topic].durable]
        acquired = 0
        try:
            for _ in durable_specs:  # ① tailer 참조(필요하면 high_water 초기화 — await)
                await self.tailer.acquire()
                acquired += 1
        except Exception:
            for _ in range(acquired):
                self.tailer.release()
            logger.warning("tailer 시작 실패 — 구독 거절", exc_info=True)
            conn.push_control({"type": "error", "id": msg.id, "code": "UNAVAILABLE"})
            return
        # ② 동기 구간: 색인 등록 + H 기록. 이후 dispatch는 버퍼로 모인다.
        h = self.tailer.high_water
        subs: list[_Sub] = []
        for spec in msg.subs:
            topic = self.topics[spec.topic]
            conn.used_sub_ids.add(spec.sub_id)
            since = int(spec.since) if spec.since is not None else 0
            sub = _Sub(
                spec.sub_id,
                topic,
                dict(spec.filter) if spec.filter else None,
                conn,
                since=since,
                state="replaying" if topic.durable else "live",
                written_through=since,
                holds_tailer=topic.durable,
            )
            conn.subs[spec.sub_id] = sub
            self.index.setdefault(topic.name, set()).add(sub)
            subs.append(sub)
        # ③ 한 REPEATABLE READ transaction에서 watermark와 (since, H] 재전송 행을 읽는다.
        replay: dict[str, list[LedgerRow] | str] = {}
        durable = [s for s in subs if s.spec.durable]
        if durable:
            try:
                replay = await self._read_replay(durable, h)
            except Exception:
                logger.warning("재전송 조회 실패", exc_info=True)
                for sub in durable:
                    replay[sub.sub_id] = "backpressure"
        # ④ 동기 구간: subscribed → 재전송 → 버퍼(seq > 마지막 보낸 seq) → 실시간.
        items = []
        resets: list[tuple[_Sub, str]] = []
        for sub in subs:
            if sub.state == "ended":
                continue
            got = replay.get(sub.sub_id)
            if isinstance(got, str):
                resets.append((sub, got))
                continue
            rows = [r for r in (got or []) if sub.wants(r.data)]
            items.append(
                {
                    "sub_id": sub.sub_id,
                    "topic": sub.spec.name,
                    "filter": sub.flt,
                    "from_seq": str(sub.since) if sub.spec.durable else None,
                    "replayed": len(rows),
                }
            )
            replay[sub.sub_id] = rows
        conn.push_ordered({"type": "subscribed", "id": msg.id, "subs": items})
        for sub, reason in resets:
            conn.reset(sub.sub_id, reason)
        hw = self.tailer.high_water
        for sub in durable:
            if sub.state == "ended":
                continue
            rows = replay.get(sub.sub_id) or []
            last = sub.since
            for row in rows:  # type: ignore[union-attr]
                conn.push_event(
                    _event_payload(row, self.limits.max_frame_bytes), row.seq, [sub.sub_id],
                    replay=True,
                )
                last = row.seq
                if sub.state == "ended":
                    break
            if sub.state == "ended":
                continue
            for row in sub.buffer:
                if row.seq > last and row.seq > sub.since and sub.wants(row.data):
                    conn.push_event(
                        _event_payload(row, self.limits.max_frame_bytes), row.seq, [sub.sub_id],
                        replay=True,
                    )
                    last = row.seq
                    if sub.state == "ended":
                        break
            if sub.state == "ended":
                continue
            sub.buffer = []
            sub.state = "live"
            conn.push_mark(max(sub.since, h, hw), [sub.sub_id])

    async def _read_replay(
        self, subs: Sequence[_Sub], h: int
    ) -> dict[str, list[LedgerRow] | str]:
        from sqlalchemy import text

        out: dict[str, list[LedgerRow] | str] = {}
        limit = self.limits.replay_max_events
        sql = text(select_after_sql(self.schema, topic=True))
        async with self.replay_semaphore:
            async with self.engine.connect() as db:
                db = await db.execution_options(isolation_level="REPEATABLE READ")
                async with db.begin():
                    purged = int(
                        (
                            await db.execute(
                                text(
                                    f"SELECT purged_through FROM {self.schema}.ops_event_watermark "
                                    "WHERE id = 1"
                                )
                            )
                        ).scalar_one()
                    )
                    head = int(await read_live_cursor(db, self.schema))
                    for sub in subs:
                        # since > head: 원장이 복원·재생성돼 seq가 되감겼다(ledger_id가 같아도).
                        if sub.since < purged or sub.since > head:
                            out[sub.sub_id] = "window_exceeded"
                            continue
                        result = (
                            await db.execute(
                                sql,
                                {
                                    "after": sub.since,
                                    "topic": sub.spec.name,
                                    "through": h,
                                    "limit": limit + 1,
                                },
                            )
                        ).all()
                        if len(result) > limit:
                            out[sub.sub_id] = "window_exceeded"
                        else:
                            out[sub.sub_id] = rows_from_result(result)
        return out

    # 연결 -----------------------------------------------------------------------
    async def claim_nonce(self, claims: TicketClaims) -> bool:
        """nonce 1회 사용(프로세스 간 공유). 만료 + 60초 지난 claim은 함께 지운다."""
        from sqlalchemy import text

        expires = datetime.fromtimestamp(claims.exp, UTC)
        # 검증과 같은 앱 시계로 지운다(DB 시계와 어긋나도 만료 전 nonce를 지우지 않게).
        cutoff = datetime.now(UTC) - timedelta(seconds=60)
        async with self.engine.begin() as db:
            await db.execute(
                text(f"DELETE FROM {self.schema}.ops_live_ticket_claim WHERE expires_at < :c"),
                {"c": cutoff},
            )
            inserted = (
                await db.execute(
                    text(
                        f"INSERT INTO {self.schema}.ops_live_ticket_claim "
                        "(nonce_sha256, expires_at) "
                        "VALUES (:n, :e) ON CONFLICT DO NOTHING RETURNING 1"
                    ),
                    {"n": nonce_digest(claims.nonce), "e": expires},
                )
            ).first()
        return inserted is not None

    async def _hello(self, conn: _Connection) -> dict[str, Any]:
        from .events import read_watermark

        async with self.engine.connect() as db:
            purged, ledger_id = await read_watermark(db, self.schema)
        now = datetime.now(UTC)
        return {
            "type": "hello",
            "disconnect_supported": True,
            "conn_id": conn.conn_id,
            "ledger_id": ledger_id,
            "server_time": to_kst_iso(now),
            "lease_expires_at": to_kst_iso(now + timedelta(seconds=self.limits.lease_seconds)),
            "hb_interval_ms": int(self.limits.hb_interval_seconds * 1000),
            "max_frame_bytes": self.limits.max_frame_bytes,
            "replay": {"purged_through": str(purged), "max_events": self.limits.replay_max_events},
            "topics_allowed": sorted(
                name for name, spec in self.topics.items() if spec.delivers(conn.claims.scopes)
            ),
        }

    async def serve(self, ws: WebSocket) -> None:
        """WS 한 연결의 전체 수명(인증 → hello → 구독 처리 → 종료)."""
        origin = ws.headers.get("origin")
        if self.closing or origin is None or origin not in self.allowed_origins:
            await _deny(ws)
            return
        if self.preauth >= self.limits.preauth_connections:
            await _deny(ws)
            return
        offered = list(ws.scope.get("subprotocols") or [])
        tickets = [p for p in offered if p.startswith("kt1.")]
        if LIVE_SUBPROTOCOL not in offered:
            await _deny(ws)
            return
        self.preauth += 1
        claims: TicketClaims | None = None
        code = 4401
        try:
            if len(tickets) == 1:
                try:
                    claims = verify_ticket(
                        tickets[0], self.ticket_keys, aud=self.audience, origin=origin
                    )
                    # 외부 BFF가 서명한 범위도 앱의 현재 정책을 넘을 수 없다.
                    if self.subject_scopes is not None:
                        allowed = self.subject_scopes(claims.sub)
                        claims = replace(claims, scopes=tuple(
                            scope for scope in claims.scopes if scope in allowed
                        ))
                    async with asyncio.timeout(self.limits.handshake_timeout_seconds):
                        if not await self.claim_nonce(claims):
                            claims, code = None, 4401
                except TicketError as exc:
                    claims, code = None, exc.close_code
                except Exception:  # claim DB 오류·시간 초과 → 일시 오류(1013), 500/1006 아님
                    logger.warning("ticket claim 실패", exc_info=True)
                    claims, code = None, 1013
        finally:
            self.preauth -= 1
        await ws.accept(subprotocol=LIVE_SUBPROTOCOL)
        if claims is None:
            await asyncio.sleep(self.limits.ticket_settle_seconds)
            await ws.close(code=code)
            return
        if not any(spec.permits(claims.scopes) for spec in self.topics.values()):
            await ws.close(code=4403)  # 어떤 topic도 볼 수 없는 scope
            return
        if len(self.connections) >= self.limits.per_process_connections:
            await ws.close(code=1013)
            return
        if self.by_subject.get(claims.sub, 0) >= self.limits.per_subject_connections:
            await ws.close(code=4429)
            return
        conn = _Connection(self, ws, claims)
        self.connections.add(conn)
        self.by_subject[claims.sub] = self.by_subject.get(claims.sub, 0) + 1
        tasks: list[asyncio.Task[None]] = []
        try:
            await ws.send_text(json.dumps(await self._hello(conn), separators=(",", ":")))
            tasks = [
                asyncio.create_task(conn.writer()),
                asyncio.create_task(conn.heartbeat()),
                asyncio.create_task(conn.lease()),
            ]
            reader = asyncio.create_task(conn.reader())
            tasks.append(reader)
            await asyncio.wait({reader, tasks[0]}, return_when=asyncio.FIRST_COMPLETED)
            if not tasks[0].done() and conn.close_code is not None:
                # reader가 닫기를 정했으면 writer가 bye·close를 보낼 때까지 기다린다.
                await asyncio.wait({tasks[0]}, timeout=2.0)
        except Exception:
            logger.warning("운영 WS 연결 처리 실패", exc_info=True)
        finally:
            for task in tasks:
                task.cancel()
            for task in tasks:
                try:
                    await task
                except (asyncio.CancelledError, Exception):
                    pass
            for sub in list(conn.subs.values()):
                self._end_sub(sub)
            self.connections.discard(conn)
            left = self.by_subject.get(claims.sub, 1) - 1
            if left <= 0:
                self.by_subject.pop(claims.sub, None)
            else:
                self.by_subject[claims.sub] = left

    async def shutdown(self) -> None:
        """배포·종료: 모든 연결에 `bye{1001}`(재연결 jitter 힌트) 뒤 닫고 tailer를 멈춘다."""
        self.closing = True
        for conn in list(self.connections):
            conn.close(
                1001,
                "shutdown",
                reconnect_after_ms=random.randint(0, self.limits.shutdown_jitter_ms),
            )
        waits = [asyncio.ensure_future(conn.done.wait()) for conn in list(self.connections)]
        if waits:
            await asyncio.wait(waits, timeout=2.0)
            for w in waits:
                w.cancel()
        await self.tailer.stop()

    def allow_ticket_issue(self, sub: str) -> bool:
        now = time.monotonic()
        window = self.ticket_issues.setdefault(sub, deque())
        while window and now - window[0] > 60:
            window.popleft()
        if len(window) >= self.limits.ticket_issue_per_minute:
            return False
        window.append(now)
        return True

    # polling 대체(§5.10) ---------------------------------------------------------
    async def poll(
        self, principal: Principal, specs: Sequence[OpsSubscriptionSpec], max_events: int
    ) -> dict[str, Any]:
        from sqlalchemy import text

        for spec in specs:
            topic = self.topics.get(spec.topic)
            if topic is None or not topic.durable:
                raise _PollError("UNKNOWN_TOPIC")
            if not topic.permits(principal.scopes):
                raise _PollError("SCOPE_DENIED")
            if not topic.check_filter(spec.filter):
                raise _PollError("BAD_FILTER")
            if spec.since is None:
                raise _PollError("SINCE_REQUIRED")
        if len({s.sub_id for s in specs}) != len(specs):
            raise _PollError("SUB_ID_REUSED")
        if len(specs) > self.limits.subscriptions_per_connection:
            raise _PollError("TOO_MANY_SUBSCRIPTIONS")
        max_events = max(1, min(max_events, self.limits.poll_max_events))
        resets: list[dict[str, str]] = []
        delivered: dict[str, str] = {}
        events: list[dict[str, Any]] = []
        async with self.engine.connect() as db:
            db = await db.execution_options(isolation_level="REPEATABLE READ")
            async with db.begin():
                purged = int(
                    (
                        await db.execute(
                            text(
                                f"SELECT purged_through FROM {self.schema}.ops_event_watermark "
                                "WHERE id = 1"
                            )
                        )
                    ).scalar_one()
                )
                head = int(await read_live_cursor(db, self.schema))
                ledger_id = str(
                    (
                        await db.execute(
                            text(
                                f"SELECT ledger_id::text FROM {self.schema}.ops_event_watermark "
                                "WHERE id = 1"
                            )
                        )
                    ).scalar_one()
                )
                live: list[tuple[OpsSubscriptionSpec, TopicSpec, int]] = []
                for spec in specs:
                    since = int(spec.since or 0)
                    if since < purged or since > head:
                        resets.append({"sub_id": spec.sub_id, "reason": "window_exceeded"})
                    else:
                        live.append((spec, self.topics[spec.topic], since))
                if live:
                    after = min(s for _, _, s in live)
                    topics = sorted({t.name for _, t, _ in live})
                    scanned = 0
                    truncated_at: int | None = None
                    sql = text(
                        f"SELECT seq, topic, key, kind, data, data_ref, created_at "
                        f"FROM {self.schema}.ops_event WHERE seq > :after AND seq <= :head "
                        "AND topic = ANY(:topics) ORDER BY seq LIMIT :limit"
                    )
                    while truncated_at is None:
                        chunk = rows_from_result(
                            (
                                await db.execute(
                                    sql,
                                    {"after": after, "head": head, "topics": topics, "limit": 500},
                                )
                            ).all()
                        )
                        for row in chunk:
                            ids = [
                                spec.sub_id
                                for spec, topic, since in live
                                if topic.name == row.topic
                                and row.seq > since
                                and topic.delivers(principal.scopes)
                                and _matches(topic, spec.filter, row.data)
                            ]
                            if ids:
                                if len(events) >= max_events:
                                    truncated_at = after
                                    break
                                body = json.loads(_event_payload(row, self.limits.max_frame_bytes))
                                events.append({"sub_ids": sorted(ids), **body})
                            after = row.seq
                        scanned += len(chunk)
                        if truncated_at is not None:
                            break
                        if len(chunk) < 500:
                            break
                        if scanned >= self.limits.poll_scan_rows:
                            truncated_at = after
                    through = head if truncated_at is None else truncated_at
                    for spec, _, since in live:
                        delivered[spec.sub_id] = str(max(since, through))
        return {
            "ledger_id": ledger_id,
            "events": events,
            "resets": resets,
            "delivered_through": delivered,
        }


class _PollError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


async def _deny(ws: WebSocket) -> None:
    """accept 전 거절 — 가능하면 HTTP 403 응답, 아니면 accept 전 close(uvicorn이 403으로 보낸다)."""
    if "websocket.http.response" in (ws.scope.get("extensions") or {}):
        from starlette.responses import Response

        await ws.send_denial_response(Response(status_code=403))
    else:
        await ws.close(code=1008)


# 라우터 -------------------------------------------------------------------------
def _request_id(request: Request) -> str:
    """M4.1: UUID v4/v7 또는 ULID만 재사용하고 아니면 발급한다."""
    # RequestIdMiddleware가 정한 값만 쓴다(없으면 발급 — 수신 헤더를 정책 없이 믿지 않는다).
    rid = getattr(request.state, "request_id", None)
    if is_valid_request_id(rid):
        return rid
    return str(uuid.uuid4())


def _problem(status: int, code: str, title: str, request_id: str) -> Any:
    from fastapi.responses import JSONResponse

    return JSONResponse(
        {"type": "about:blank", "title": title, "status": status, "code": code,
         "request_id": request_id, "errors": []},
        status_code=status,
        media_type="application/problem+json",
        headers={"X-Request-ID": request_id},
    )


def build_live_router(
    hub: LiveHub,
    *,
    authenticate: Callable[..., Awaitable[Principal]] | Callable[..., Principal],
    issue_tickets: bool = True,
) -> APIRouter:
    """`WS /live`, `POST /live/ticket`(선택), `GET /live/events`를 가진 라우터.

    `authenticate`는 FastAPI 의존성(관리자 REST 인증, 앱 소유)이다. 세션이 BFF에 있는 앱은
    `issue_tickets=False`로 두고 BFF가 TS 발급기로 ticket을 발급한다.
    """
    from .ticket import TICKET_TTL_SECONDS, issue_ticket

    router = APIRouter()

    @router.websocket("/live")
    async def ops_live(websocket: WebSocket) -> None:
        await hub.serve(websocket)

    if issue_tickets:

        @router.post(
            "/live/ticket",
            response_model=OpsEnvelope[OpsLiveTicket],
            responses={
                403: {"model": OpsProblem, "content": {"application/problem+json": {}}},
                429: {"model": OpsProblem, "content": {"application/problem+json": {}}},
            },
        )
        async def ops_live_ticket(
            request: Request,
            principal: Principal = Depends(authenticate),  # noqa: B008 (지역 의존성)
        ) -> Any:
            started = time.monotonic()
            rid = _request_id(request)
            origin = request.headers.get("origin")
            site = request.headers.get("sec-fetch-site")
            # Q1: 관리자 화면과 API origin이 다를 수 있어 same-site도 받는다(cross-site 거절).
            # 1차 경계는 Origin 허용 목록이다. Sec-Fetch-Site가 없으면 Origin으로만 판정한다.
            if origin is None or origin not in hub.allowed_origins or (
                site is not None and site not in ("same-origin", "same-site")
            ):
                return _problem(403, "ORIGIN_DENIED", "Forbidden", rid)
            scopes = principal.scopes
            if hub.subject_scopes is not None:
                scopes = scopes.intersection(hub.subject_scopes(principal.sub))
            if not any(spec.permits(scopes) for spec in hub.topics.values()):
                return _problem(403, "SCOPE_DENIED", "Forbidden", rid)
            if not hub.allow_ticket_issue(principal.sub):
                return _problem(429, "RATE_LIMITED", "Too Many Requests", rid)
            keys = hub.ticket_keys
            key = keys if isinstance(keys, (bytes, str)) else keys[0]
            now = int(time.time())
            ticket = issue_ticket(
                key, aud=hub.audience, sub=principal.sub, scopes=sorted(scopes),
                origin=origin, now=now,
            )
            from fastapi.responses import JSONResponse

            return JSONResponse(
                {
                    "data": {
                        "ticket": ticket,
                        "protocol": LIVE_SUBPROTOCOL,
                        "expires_at": to_kst_iso(
                            datetime.fromtimestamp(now + TICKET_TTL_SECONDS, UTC)
                        ),
                    },
                    "meta": {
                        "request_id": rid,
                        "duration_ms": int((time.monotonic() - started) * 1000),
                    },
                },
                headers={"X-Request-ID": rid, "Cache-Control": "no-store"},
            )

    _SPECS: TypeAdapter[list[OpsSubscriptionSpec]] = TypeAdapter(list[OpsSubscriptionSpec])

    @router.get(
        "/live/events",
        response_model=OpsEnvelope[OpsLivePollData],
        responses={
            403: {"model": OpsProblem, "content": {"application/problem+json": {}}},
            422: {"model": OpsProblem, "content": {"application/problem+json": {}}},
        },
    )
    async def ops_live_events(
        request: Request,
        subs: str | None = None,
        max_events: str = "500",
        principal: Principal = Depends(authenticate),  # noqa: B008
    ) -> Any:
        from fastapi.responses import JSONResponse

        started = time.monotonic()
        rid = _request_id(request)
        try:
            if not subs:
                raise ValueError("subs 없음")
            specs = _SPECS.validate_json(_b64url_decode(subs))
        except (ValidationError, ValueError, binascii.Error):
            return _problem(422, "BAD_SUBS", "Unprocessable Entity", rid)
        if not max_events.isdigit() or len(max_events) > 6:
            return _problem(422, "BAD_MAX_EVENTS", "Unprocessable Entity", rid)
        try:
            data = await hub.poll(principal, specs, int(max_events))
        except _PollError as exc:
            status = 403 if exc.code == "SCOPE_DENIED" else 422
            return _problem(status, exc.code, "Forbidden" if status == 403 else "Unprocessable Entity", rid)  # noqa: E501
        return JSONResponse(
            {
                "data": data,
                "meta": {
                    "request_id": rid,
                    "duration_ms": int((time.monotonic() - started) * 1000),
                },
            },
            headers={"X-Request-ID": rid, "Cache-Control": "no-store"},
        )

    return router
