# SPDX-License-Identifier: GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-geo@fa8f1e7b src/kortravelgeo/infra/geoip.py
# Derived-From: kor-travel-geo@fa8f1e7b src/kortravelgeo/api/middleware/geoip_gate.py
# Modified: 2026-12-17 — 설정 대신 값을 주입받고 HTTP·WebSocket 게이트를 순수 ASGI로 합쳤다.
"""대한민국 IP만 허용하는 GeoIP 게이트.

판정 순서(:func:`classify_ip`): 꺼짐 → 해석 불가 IP 거절 → 거절 목록 → 허용 목록 → 내부 IP
(loopback·사설·link-local) 허용 → 국가 조회 ``KR`` 허용 → ``permissive``면 허용(사유 기록) →
DB 없음·조회 실패·국외는 거절. ``strict``에서 DB가 없으면 모두 거절한다(fail-closed).

국가 DB는 MaxMind GeoLite2 Country mmdb다(extra ``geoip``의 ``maxminddb``). 다른 원천은
:class:`GeoIpCountryReader` 규약을 구현해 주입한다.

:class:`GeoIpGateMiddleware`는 HTTP와 WebSocket을 함께 막는다. WebSocket은 accept 전에
``websocket.http.response``(지원 시 403) 또는 close 1008로 거절한다.
"""

from __future__ import annotations

import importlib
import logging
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

from starlette.responses import Response
from starlette.types import ASGIApp, Receive, Scope, Send

from .client_ip import (
    IPNetwork,
    client_ip_from_scope,
    in_networks,
    is_internal_ip,
    is_open_path,
    parse_ip,
)
from .problems import problem_response

__all__ = [
    "GeoIpCountryReader",
    "GeoIpDecision",
    "GeoIpGateMiddleware",
    "GeoIpGateMode",
    "MaxMindCountryReader",
    "classify_ip",
    "open_country_reader",
]

_LOGGER = logging.getLogger(__name__)
GeoIpGateMode = Literal["strict", "permissive", "off"]
ALLOWED_COUNTRY = "KR"


class GeoIpCountryReader(Protocol):
    def country_code(self, ip: str) -> str | None: ...


@dataclass(frozen=True, slots=True)
class GeoIpDecision:
    action: Literal["allow", "deny"]
    reason: str
    client_ip: str
    country_code: str | None = None

    @property
    def allowed(self) -> bool:
        return self.action == "allow"


class MaxMindCountryReader:
    """GeoLite2 Country mmdb 조회와 최근 ``cache_size``개 결과 LRU."""

    def __init__(self, db_path: Path, *, cache_size: int = 10_000) -> None:
        maxminddb = importlib.import_module("maxminddb")
        self._reader = maxminddb.open_database(str(db_path))
        self._cache: OrderedDict[str, str | None] = OrderedDict()
        self._cache_size = cache_size

    def country_code(self, ip: str) -> str | None:
        if ip in self._cache:
            self._cache.move_to_end(ip)
            return self._cache[ip]
        result: Any = self._reader.get(ip)
        country = result.get("country") if isinstance(result, dict) else None
        code = country.get("iso_code") if isinstance(country, dict) else None
        value = str(code).upper() if code else None
        self._cache[ip] = value
        if len(self._cache) > self._cache_size:
            self._cache.popitem(last=False)
        return value

    def close(self) -> None:
        self._reader.close()


def open_country_reader(db_path: Path | None) -> GeoIpCountryReader | None:
    """DB 파일이 있으면 reader, 없거나 열 수 없으면 None(로그를 남긴다)."""
    if db_path is None or not db_path.exists():
        return None
    try:
        return MaxMindCountryReader(db_path)
    except Exception:
        _LOGGER.exception("GeoIP 국가 DB를 열 수 없습니다")
        return None


def classify_ip(
    raw_ip: str | None,
    *,
    reader: GeoIpCountryReader | None,
    mode: GeoIpGateMode,
    allow_cidrs: Sequence[IPNetwork] = (),
    deny_cidrs: Sequence[IPNetwork] = (),
) -> GeoIpDecision:
    client_ip = raw_ip or ""
    if mode == "off":
        return GeoIpDecision("allow", "gate_off", client_ip)
    ip = parse_ip(raw_ip)
    if ip is None:
        return GeoIpDecision("deny", "invalid_client_ip", client_ip)
    normalized = str(ip)
    if in_networks(ip, deny_cidrs):
        return GeoIpDecision("deny", "denylist", normalized)
    if in_networks(ip, allow_cidrs):
        return GeoIpDecision("allow", "allowlist", normalized)
    if is_internal_ip(ip):
        return GeoIpDecision("allow", "internal_ip", normalized)
    country: str | None = None
    lookup_failed = False
    if reader is not None:
        try:
            country = reader.country_code(normalized)
        except Exception:
            lookup_failed = True
            _LOGGER.exception("GeoIP 국가 조회 실패")
    if country == ALLOWED_COUNTRY:
        return GeoIpDecision("allow", "kr_public_ip", normalized, country)
    if mode == "permissive":
        reason = "permissive_geoip_unavailable" if country is None else "permissive_non_kr"
        return GeoIpDecision("allow", reason, normalized, country)
    if reader is None:
        return GeoIpDecision("deny", "geoip_db_unavailable", normalized)
    if lookup_failed:
        return GeoIpDecision("deny", "geoip_lookup_failed", normalized)
    return GeoIpDecision("deny", "non_kr_public_ip", normalized, country)


def _default_deny(decision: GeoIpDecision, path: str) -> Response:
    return problem_response(
        status=403, detail="이 서비스는 대한민국 IP에서만 호출할 수 있습니다.", instance=path,
        code="GEOIP_DENIED", headers={"Cache-Control": "no-store"},
        extra={"reason": decision.reason, "client_country": decision.country_code},
    )


OnDeny = Callable[[Scope, GeoIpDecision], Awaitable[None]]


class GeoIpGateMiddleware:
    """HTTP·WebSocket 요청을 :func:`classify_ip`로 판정해 거절한다.

    - ``open_paths``: 판정 없이 통과(health·readiness·metrics 등).
    - ``deny_response``: ``(decision, path) -> Response``. 기본은 403 problem ``GEOIP_DENIED``.
    - ``on_deny``: 감사 기록 등. 실패해도 거절 응답은 나간다(예외는 로그만).
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        reader: GeoIpCountryReader | None,
        mode: GeoIpGateMode = "strict",
        trusted_proxies: Sequence[IPNetwork] = (),
        allow_cidrs: Sequence[IPNetwork] = (),
        deny_cidrs: Sequence[IPNetwork] = (),
        open_paths: Iterable[str] = (),
        deny_response: Callable[[GeoIpDecision, str], Response] | None = None,
        on_deny: OnDeny | None = None,
    ) -> None:
        self.app = app
        self.reader = reader
        self.mode = mode
        self.trusted_proxies = tuple(trusted_proxies)
        self.allow_cidrs = tuple(allow_cidrs)
        self.deny_cidrs = tuple(deny_cidrs)
        self.open_paths = tuple(open_paths)
        self.deny_response = deny_response or _default_deny
        self.on_deny = on_deny
        if mode == "strict" and reader is None:
            _LOGGER.warning("GeoIP 게이트 strict인데 국가 DB가 없어 공개 IP를 모두 거절합니다")

    def decide(self, scope: Scope) -> GeoIpDecision:
        return classify_ip(
            client_ip_from_scope(scope, self.trusted_proxies), reader=self.reader, mode=self.mode,
            allow_cidrs=self.allow_cidrs, deny_cidrs=self.deny_cidrs,
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        kind = scope["type"]
        path = str(scope.get("path", ""))
        if kind not in ("http", "websocket") or self.mode == "off" or is_open_path(
            path, self.open_paths
        ):
            await self.app(scope, receive, send)
            return
        decision = self.decide(scope)
        if decision.allowed:
            await self.app(scope, receive, send)
            return
        if self.on_deny is not None:
            try:
                await self.on_deny(scope, decision)
            except Exception:
                _LOGGER.exception("GeoIP 거절 기록 실패")
        if kind == "http":
            await self.deny_response(decision, path)(scope, receive, send)
            return
        extensions = scope.get("extensions") or {}
        if "websocket.http.response" in extensions:
            await send({"type": "websocket.http.response.start", "status": 403, "headers": []})
            await send({"type": "websocket.http.response.body", "body": b""})
        else:
            await send({"type": "websocket.close", "code": 1008})
