# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""공유 Dagster 집계와 현재 DB·Prometheus 표본을 원천별로 격리해 읽는다."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable
from datetime import UTC, datetime
from typing import TypeVar

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from ..http import bounded_request
from .models import (
    OpsConcurrency,
    OpsDatabase,
    OpsResources,
    OpsRunQueue,
    OpsSourceStatus,
)
from .redaction import redact_text
from .resources import ROOT_MOUNTS, Targets, read_prometheus

_T = TypeVar("_T")

_QUERY = """
query KtOpsResources {
  instance {
    concurrencyLimits { concurrencyKey limit activeSlotCount pendingStepCount }
    runQueueConfig { maxConcurrentRuns }
  }
  queued: runsOrError(filter: {statuses: [QUEUED]}) { ... on Runs { count } }
  active: runsOrError(filter: {statuses: [STARTING, STARTED, CANCELING]}) { ... on Runs { count } }
}
"""

_ACTIVITY = """
    WITH activity AS MATERIALIZED (
        SELECT pid, xact_start, state, wait_event_type, query_id,
               CASE WHEN application_name ~ '^dagster-run:[a-f0-9]{8}$'
                    THEN application_name END AS application_name
        FROM ops_monitor.db_activity()
    ), totals AS (
        SELECT count(DISTINCT pid) FILTER (WHERE wait_event_type = 'Lock') AS lock_waits,
               pg_catalog.pg_database_size(current_database()) AS size_bytes
        FROM activity
    ), longest AS (
        SELECT pid, (extract(epoch FROM now() - xact_start) * 1000)::bigint AS xact_age_ms,
               state, application_name, query_id::text AS query_fingerprint
        FROM activity
        WHERE xact_start <= now() - interval '60 seconds'
        ORDER BY xact_start, pid LIMIT 10
    )
    SELECT totals.*, longest.* FROM totals LEFT JOIN longest ON true
    ORDER BY xact_age_ms DESC, pid
"""

_DEAD_TUPLES = """
    SELECT schemaname || '.' || relname AS "table", n_dead_tup, last_autovacuum
    FROM pg_catalog.pg_stat_user_tables
    ORDER BY n_dead_tup DESC, schemaname, relname LIMIT 10
"""


async def read_database(engine: AsyncEngine) -> OpsDatabase:
    """Manager의 제한 함수만 사용한다. 원문이나 임의의 연결 이름은 내보내지 않는다."""
    async with engine.connect() as conn:
        await conn.execute(text("SET LOCAL statement_timeout = '1500ms'"))
        rows = (await conn.execute(text(_ACTIVITY))).mappings().all()
        tables = (await conn.execute(text(_DEAD_TUPLES))).mappings().all()
    transactions = [
        {k: v for k, v in row.items() if k not in ("lock_waits", "size_bytes")}
        for row in rows
        if row["pid"] is not None
    ]
    return OpsDatabase(
        long_transactions=transactions,
        dead_tuple_top=tables,
        lock_waits=rows[0]["lock_waits"],
        size_bytes=rows[0]["size_bytes"],
    )


async def read_dagster(
    client: httpx.AsyncClient, base: str
) -> tuple[list[OpsConcurrency], OpsRunQueue]:
    """전체 인스턴스의 대기열과 풀 개수만 얻는다. 실행 식별자는 요청하지 않는다."""
    origin = httpx.URL(base)
    if (
        origin.scheme not in ("http", "https")
        or not origin.host
        or origin.userinfo
        or origin.query
        or origin.fragment
    ):
        raise ValueError("서버에서 설정한 Dagster 주소를 확인하세요.")
    response = await bounded_request(
        client,
        "POST",
        base.rstrip("/") + "/graphql",
        json={"operationName": "KtOpsResources", "query": _QUERY},
        max_response_bytes=128 * 1024,
        total_timeout_seconds=2,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("errors"):
        raise ValueError("Dagster 집계 실패")
    data = payload["data"]
    instance = data["instance"]
    pools = [
        OpsConcurrency(
            scope="instance",
            kind="pool",
            key=redact_text(item["concurrencyKey"])[:128],
            slots=item["limit"],
            active=item["activeSlotCount"],
            pending_steps=item["pendingStepCount"],
        )
        for item in instance["concurrencyLimits"]
    ]
    config = instance["runQueueConfig"]
    maximum = config["maxConcurrentRuns"] if config else None
    queue = OpsRunQueue(
        counts_scope="instance",
        limit_scope="instance",
        queued=data["queued"]["count"],
        in_progress=data["active"]["count"],
        max_concurrent=None if maximum == -1 else maximum,
    )
    return pools, queue


async def _source[T](name: str, request: Awaitable[_T]) -> tuple[_T | None, OpsSourceStatus]:
    try:
        result = await asyncio.wait_for(request, timeout=4.5)
    except Exception:  # noqa: BLE001 - 원천의 오류 원문과 내부 주소는 응답에 싣지 않는다.
        return None, OpsSourceStatus(
            name=name,
            checked_at=datetime.now(UTC),
            status="unavailable",
            reason="UPSTREAM_UNAVAILABLE",
        )
    return result, OpsSourceStatus(name=name, checked_at=datetime.now(UTC), status="ok")


async def read_resources(
    engine: AsyncEngine,
    client: httpx.AsyncClient,
    *,
    prometheus_url: str,
    dagster_url: str,
    container_targets: Targets = (),
    shared_network_targets: Targets = (),
    mount_targets: Targets = ROOT_MOUNTS,
    psi_unsupported_hosts: tuple[str, ...] = (),
) -> tuple[OpsResources, list[OpsSourceStatus]]:
    """세 원천의 스냅샷. 앱이 인증 후 서버 설정과 인증·hook 없는 전용 클라이언트를 넘긴다.

    원천 하나가 실패하면 해당 구역만 비운다. 일부 원천만 제공하는 소비자는 개별
    read_* 함수를 조합하고, 제공하지 않는 원천은 sources에서 제외한다.
    """
    (db, pg), (dagster, dag), (metrics, prom) = await asyncio.gather(
        _source("postgres", read_database(engine)),
        _source("dagster", read_dagster(client, dagster_url)),
        _source(
            "prometheus",
            read_prometheus(
                client,
                prometheus_url,
                container_targets=container_targets,
                shared_network_targets=shared_network_targets,
                mount_targets=mount_targets,
                psi_unsupported_hosts=psi_unsupported_hosts,
            ),
        ),
    )
    pools, queue = dagster or (None, None)
    hosts, containers, prom = metrics or (None, None, prom)
    return OpsResources(
        hosts=hosts,
        containers=containers,
        concurrency=pools,
        run_queue=queue,
        db=db,
        valkey=None,
    ), [prom, dag, pg]
