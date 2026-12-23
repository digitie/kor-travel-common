# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""인바운드 요청 로그 `ops_request_log`(설계 §9.2, ADR-023 결정 2) — 순수 ASGI 미들웨어.

표본(소유자 결정 Q8): 오류(status ≥ 400)·느린 요청(≥ 1초)·쓰기(GET·HEAD·OPTIONS 밖)는 전부,
나머지 GET은 비율(기본 10%). route는 템플릿(`/v1/ops/runs/{run_id}`)이라 식별자가 섞이지 않는다.
client는 IP 해시가 아니라 앱 비밀 키의 HMAC(키 교체 가능, §10)이다. `RequestIdMiddleware`
안쪽(뒤)에 두면 같은 요청 ID를 기록한다. 기록은 손실 허용 싱크(`QueueCallSink`)로 넘긴다.

키로 부른 호출자의 종류와 권한까지 남기려면 `request_log_caller_sql`로 열을 더한 뒤 미들웨어와
writer를 모두 `callers=True`로 켠다. 켜지 않으면 `actor`에 이름만 남는다.
"""

from __future__ import annotations

import hashlib
import hmac
import random
import re
import time
import uuid
from collections.abc import Callable, Mapping
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, Any

from ..callers import Caller
from .calllog import CallSink
from .context import actor_scope, actor_var, request_id_var

if TYPE_CHECKING:  # pragma: no cover
    from sqlalchemy.ext.asyncio import AsyncEngine

    from .events import LedgerConfig

__all__ = [
    "RequestLogMiddleware",
    "request_log_caller_downgrade_sql",
    "request_log_caller_sql",
    "request_log_writer",
    "route_template",
    "should_record",
]

_KST = timezone(timedelta(hours=9), "KST")
_READS = frozenset({"GET", "HEAD", "OPTIONS"})


_CODE = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")


def _text(value: Any) -> str | None:
    return None if value is None else str(value)[:200]


def _code(value: Any) -> str | None:
    return value if isinstance(value, str) and _CODE.fullmatch(value) else None


def should_record(
    method: str, status: int, duration_ms: int, *, sample_rate: float, slow_ms: int, roll: float
) -> bool:
    if status >= 400 or duration_ms >= slow_ms or method.upper() not in _READS:
        return True
    return roll < sample_rate


def request_log_caller_sql(cfg: LedgerConfig) -> list[str]:
    """요청 로그에 호출자의 종류(`server`·`external`)와 권한 열을 더한다. 옛 이미지도 계속 쓴다."""
    return [
        f"ALTER TABLE {cfg.q('ops_request_log')} "
        "ADD COLUMN IF NOT EXISTS caller_kind text NULL, "
        "ADD COLUMN IF NOT EXISTS caller_scopes text[] NULL"
    ]


def request_log_caller_downgrade_sql(cfg: LedgerConfig) -> list[str]:
    return [
        f"ALTER TABLE {cfg.q('ops_request_log')} "
        "DROP COLUMN IF EXISTS caller_scopes, DROP COLUMN IF EXISTS caller_kind"
    ]


def request_log_writer(engine: AsyncEngine, cfg: LedgerConfig, *, callers: bool = False) -> Any:
    from sqlalchemy import text

    names, binds = "", ""
    if callers:
        names = ", caller_kind, caller_scopes"
        binds = ", :caller_kind, CAST(:caller_scopes AS text[])"
    sql = text(
        f"INSERT INTO {cfg.q('ops_request_log')} (request_log_id, request_id, at, method, route, "
        "status, "
        f"duration_ms, actor, client, bytes_out, error_code{names}) "
        "VALUES (:request_log_id, :request_id, "
        "CAST(CAST(:at AS text) AS timestamptz), :method, :route, :status, :duration_ms, "
        f":actor, :client, :bytes_out, :error_code{binds}) ON CONFLICT (request_log_id) DO NOTHING"
    )

    async def write(records: list[dict[str, Any]]) -> None:
        async with engine.begin() as conn:
            await conn.execute(sql, records if len(records) > 1 else records[0])

    return write


def route_template(scope: Mapping[str, Any]) -> str | None:
    """매칭된 route의 외부 계약 템플릿(`/v1/ops/runs/{run_id}`) — 식별자가 섞이지 않는다.

    - FastAPI 0.139+는 `include_router`를 지연 해석해 `scope["route"].path`가 prefix 없는 상대
      템플릿이고, prefix를 반영한 템플릿은 `scope["fastapi"]["effective_route_context"].path`에
      둔다. 그것을 먼저 쓴다(옛 FastAPI는 `route.path`에 prefix가 이미 들어 있다).
    - `Mount`·서버 `root_path`(proxy 접두사 포함) 아래면 그 접두사를 앞에 붙인다 — 바깥에서
      본 전체 경로의 템플릿이다.
    매칭이 없으면 None.
    """
    path: object = None
    fastapi_scope = scope.get("fastapi")
    if isinstance(fastapi_scope, dict):
        path = getattr(fastapi_scope.get("effective_route_context"), "path", None)
    if not (isinstance(path, str) and path):
        path = getattr(scope.get("route"), "path", None)
    if not (isinstance(path, str) and path):
        return None
    # route 템플릿은 언제나 자기 앱 기준 상대 경로다 — Mount 접두사·서버 `--root-path`(proxy)를
    # 담은 root_path를 그대로 앞에 붙인다(Mount `/v1` 안의 `/v1/x`는 `/v1/v1/x`).
    return str(scope.get("root_path") or "").rstrip("/") + path


class RequestLogMiddleware:
    def __init__(
        self,
        app: Any,
        *,
        sink: CallSink,
        client_key: bytes,
        sample_rate: float = 0.1,
        slow_ms: int = 1000,
        roll: Callable[[], float] = random.random,
        callers: bool = False,
    ) -> None:
        if len(client_key) < 32:
            raise ValueError("client_key는 32바이트 이상이어야 한다.")
        if not 0.0 <= sample_rate <= 1.0:
            raise ValueError("sample_rate는 0~1이다.")
        self.app = app
        self.sink = sink
        self.client_key = client_key
        self.sample_rate = sample_rate
        self.slow_ms = slow_ms
        self.roll = roll
        self.callers = callers

    def _client(self, scope: dict[str, Any]) -> str | None:
        client = scope.get("client")
        if not client:
            return None
        mac = hmac.new(self.client_key, str(client[0]).encode("utf-8"), hashlib.sha256)
        return mac.hexdigest()[:32]

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        started = time.monotonic()
        wall = time.time()
        status = 500
        bytes_out = 0

        async def capture(message: dict[str, Any]) -> None:
            nonlocal status, bytes_out
            if message.get("type") == "http.response.start":
                status = int(message.get("status", 500))
            elif message.get("type") == "http.response.body":
                bytes_out += len(message.get("body") or b"")
            await send(message)

        # 바깥의 RequestIdMiddleware가 이미 비웠으면 그 뒤에 남긴 이름을 지킨다.
        with actor_scope(outermost="request_id" not in (scope.get("state") or {})):
            try:
                await self.app(scope, receive, capture)
            finally:
                try:
                    self._record(scope, status, bytes_out, started, wall)
                except Exception:  # 기록 실패가 응답을 바꾸지 않는다
                    pass

    def _record(
        self, scope: dict[str, Any], status: int, bytes_out: int, started: float, wall: float
    ) -> None:
        duration_ms = int((time.monotonic() - started) * 1000)
        method = str(scope.get("method", "GET")).upper()
        if not should_record(method, status, duration_ms, sample_rate=self.sample_rate,
                             slow_ms=self.slow_ms, roll=self.roll()):
            return
        template = route_template(scope) or "<unmatched>"
        state = scope.get("state") or {}
        extra: dict[str, Any] = {}
        if self.callers:
            caller = state.get("caller")
            known = isinstance(caller, Caller)
            extra = {
                "caller_kind": caller.kind if known else None,
                "caller_scopes": sorted(caller.scopes) if known else None,
            }
        self.sink.submit(
            {
                "request_log_id": "r_" + uuid.uuid4().hex,  # 재시도가 중복 행을 만들지 않게
                "request_id": state.get("request_id") or request_id_var.get() or "-",
                "at": datetime.fromtimestamp(wall, _KST).isoformat(timespec="milliseconds"),
                "method": method,
                "route": template,
                "status": status,
                "duration_ms": duration_ms,
                "actor": _text(state.get("actor") or actor_var.get()),
                "client": self._client(scope),
                "bytes_out": bytes_out,
                "error_code": _code(state.get("ops_error_code")),
                **extra,
            }
        )
