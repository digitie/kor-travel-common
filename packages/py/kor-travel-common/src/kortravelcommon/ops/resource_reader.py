# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Original implementation for kor-travel-common.
"""운영 자원 조회. 앱별 고정 대상의 표본만 공유하고 요청과 권한은 공유하지 않는다."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from http.cookiejar import CookieJar, DefaultCookiePolicy
from time import monotonic

import httpx
from sqlalchemy.ext.asyncio import AsyncEngine

from . import resource_snapshot
from .context import writing_var
from .models import OpsResources, OpsSourceStatus, OpsValkey
from .resources import ROOT_MOUNTS, Targets

Snapshot = tuple[OpsResources, list[OpsSourceStatus], datetime]
ValkeyReader = Callable[[], Awaitable[tuple[OpsValkey | None, OpsSourceStatus | None]]]


def resource_client() -> httpx.AsyncClient:
    """관측 전용 연결. 환경 프록시와 리디렉션, 원천 간 쿠키 전달을 허용하지 않는다."""
    return httpx.AsyncClient(
        trust_env=False,
        follow_redirects=False,
        cookies=CookieJar(policy=DefaultCookiePolicy(allowed_domains=())),
        timeout=httpx.Timeout(4, connect=1),
        limits=httpx.Limits(max_connections=2),
    )


class ResourceReader:
    """앱 인스턴스별 단기 캐시. 권한을 검사한 뒤에만 호출한다.

    서버 구성은 앱 조립 시 고정하고 DB 엔진은 첫 요청까지 지연할 수 있다.
    전용 HTTP 클라이언트를 제공하면 앱에서 닫고, 생략하면 갱신마다 열고 닫는다.
    """

    def __init__(
        self,
        engine: Callable[[], AsyncEngine],
        *,
        prometheus_url: str,
        dagster_url: str,
        container_targets: Targets,
        shared_network_targets: Targets = (),
        mount_targets: Targets = ROOT_MOUNTS,
        psi_unsupported_hosts: tuple[str, ...] = (),
        client: httpx.AsyncClient | None = None,
        valkey: ValkeyReader | None = None,
        cache_seconds: float = 5,
        timeout_seconds: float = 5,
    ) -> None:
        self._engine = engine
        self._prometheus_url = prometheus_url
        self._dagster_url = dagster_url
        self._containers = container_targets
        self._shared = shared_network_targets
        self._mounts = mount_targets
        self._psi = psi_unsupported_hosts
        self._client = client
        self._valkey = valkey
        self._cache_seconds = cache_seconds
        self._timeout_seconds = timeout_seconds
        self._lock = asyncio.Lock()
        self._cached: Snapshot | None = None
        self._expires = 0.0

    async def _snapshot(self, client: httpx.AsyncClient) -> Snapshot:
        core = resource_snapshot.read_resources(
            self._engine(),
            client,
            prometheus_url=self._prometheus_url,
            dagster_url=self._dagster_url,
            container_targets=self._containers,
            shared_network_targets=self._shared,
            mount_targets=self._mounts,
            psi_unsupported_hosts=self._psi,
        )
        if self._valkey is None:
            data, sources = await core
        else:
            (data, sources), (valkey, status) = await asyncio.gather(core, self._read_valkey())
            if status is not None:
                data = data.model_copy(update={"valkey": valkey})
                sources = [*sources, status]
        return data, sources, datetime.now(UTC)

    async def _read_valkey(self) -> tuple[OpsValkey | None, OpsSourceStatus | None]:
        assert self._valkey is not None
        try:
            return await asyncio.wait_for(self._valkey(), 4.5)
        except Exception:  # 원천의 접속 정보와 예외 원문을 공개하지 않는다.
            return None, OpsSourceStatus(
                name="valkey",
                status="unavailable",
                checked_at=datetime.now(UTC),
                reason="UPSTREAM_UNAVAILABLE",
            )

    async def read(self) -> Snapshot:
        async with asyncio.timeout(self._timeout_seconds), self._lock:
            if self._cached is not None and monotonic() < self._expires:
                return self._cached
            # 자체 관측 트래픽을 호출 원장으로 되먹이지 않는다.
            write_context = writing_var.set(True)
            try:
                if self._client is None:
                    async with resource_client() as client:
                        result = await self._snapshot(client)
                else:
                    result = await self._snapshot(self._client)
            finally:
                writing_var.reset(write_context)
            self._cached = result
            self._expires = monotonic() + self._cache_seconds
            return result
