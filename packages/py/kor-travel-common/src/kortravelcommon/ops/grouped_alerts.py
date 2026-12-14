# SPDX-License-Identifier: GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-geo@a75deb2f54dbd572d038ccbd294d5e5b07658db8 src/kortravelgeo/api/ops_bridge.py
# Modified: 2026-12-14 — 기존 집계 스키마와 발송기를 주입하고 예약 회차를 확인한다.
"""기존 job_keys 집계와 delivery_id 기반 전달 행을 연결하는 어댑터."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from .events import LedgerConfig
from .failure_processor import DeliveryResult, process_alerts, retry_delay, transition
from .redaction import redact_text

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine


async def queue_group_alert(
    conn: AsyncConnection,
    cfg: LedgerConfig,
    *,
    signature: str,
    run_id: str,
    now: datetime,
    muted: bool,
    acked: bool,
    reopened: bool,
    last_alert: datetime | None,
    enabled: bool,
    coalesce: timedelta,
    ttl: timedelta,
) -> str:
    """기존 서명 잠금 안에서 호출한다. 인프라 억제는 묶음 시각을 갱신하지 않는다."""
    from sqlalchemy import text

    decision = transition(
        "acked" if acked else "open", now=now, last_alert=last_alert,
        manual=signature.startswith("CANCELED:manual:"), reopened=reopened,
        coalesce=coalesce, strict_window=True,
    )
    if muted or not decision.alert:
        return "disabled"
    suppressed = signature.startswith("infra:")
    status = "suppressed" if suppressed else ("pending" if enabled else "disabled")
    delivery = cfg.q("ops_alert_delivery")
    keys = {"signature": signature, "run": run_id}
    if suppressed:
        await conn.execute(
            text(f"""INSERT INTO {delivery} (signature, run_id, channel, status)
                VALUES (:signature, :run, 'telegram', 'suppressed') ON CONFLICT DO NOTHING"""),
            keys,
        )
        return status
    if enabled:
        await conn.execute(
            text(f"""INSERT INTO {delivery}
                (signature, run_id, channel, status, next_attempt_at)
                VALUES (:signature, :run, 'telegram', 'pending', now() + :ttl)
                ON CONFLICT (signature, run_id, channel) DO NOTHING"""),
            {**keys, "ttl": ttl},
        )
    await conn.execute(
        text(f"""UPDATE {cfg.q('ops_failure_signature')} SET last_alerted_at = now()
            WHERE signature = :signature"""),
        {"signature": signature},
    )
    return status


@dataclass(frozen=True)
class GroupAlert:
    delivery_id: int
    attempt: int
    message: str


async def sweep_groups(
    engine: AsyncEngine,
    cfg: LedgerConfig,
    send: Callable[[GroupAlert], Awaitable[str | None]],
    *,
    app: str,
    limit: int,
    maximum: int,
    base: timedelta,
    cap: timedelta,
) -> int:
    """예약 시 재시도 시각을 전진시킨다. 늦은 응답으로 다음 시도를 덮지 않는다."""
    from sqlalchemy import text

    delivery = cfg.q("ops_alert_delivery")
    groups = cfg.q("ops_failure_signature")

    async def claim(conn: AsyncConnection) -> list[GroupAlert]:
        # 마지막 예약 뒤 프로세스가 종료되면 재시도 대상에서 빠진다.
        # 실제 발송 실패 코드는 유지하고 결과가 없는 예약만 만료시킨다.
        await conn.execute(
            text(f"""WITH expired AS (
                SELECT delivery_id FROM {delivery}
                WHERE channel = 'telegram' AND status = 'pending'
                  AND attempts = :maximum AND next_attempt_at <= now()
                ORDER BY next_attempt_at, delivery_id LIMIT :limit FOR UPDATE SKIP LOCKED
            )
            UPDATE {delivery}
            SET status = 'failed', error_code = 'DELIVERY_LEASE_EXPIRED', next_attempt_at = NULL
            WHERE delivery_id IN (SELECT delivery_id FROM expired)"""),
            {"maximum": maximum, "limit": limit},
        )
        rows = await conn.execute(
            text(f"""SELECT a.delivery_id, a.attempts, a.run_id, a.signature,
                           g.components, g.job_keys, g.count_total
                FROM {delivery} AS a JOIN {groups} AS g ON g.signature = a.signature
                WHERE a.channel = 'telegram' AND a.attempts < :maximum
                  AND a.status IN ('pending', 'failed')
                  AND (a.attempts = 0 OR a.next_attempt_at <= now())
                ORDER BY a.delivery_id LIMIT :limit FOR UPDATE OF a SKIP LOCKED"""),
            {"maximum": maximum, "limit": limit},
        )
        batch = []
        for row in rows.mappings():
            attempt = row["attempts"] + 1
            await conn.execute(
                text(f"""UPDATE {delivery} SET status = 'pending', error_code = NULL,
                         attempts = :attempt, next_attempt_at = now() + :delay
                         WHERE delivery_id = :id"""),
                {"attempt": attempt, "id": row["delivery_id"],
                 "delay": retry_delay(attempt, base=base, cap=cap)},
            )
            components = row["components"]
            if not isinstance(components, Mapping):
                components = json.loads(components or "{}")
            jobs = ", ".join(
                str(key).split(":", 1)[-1] or str(key) for key in row["job_keys"] or []
            )
            fields = ("failure_reason", "step_key_normalized", "root_error_class")
            detail = " · ".join(components[k] for k in fields if components.get(k))
            message = (
                f"[{app}] {jobs} · {row['signature']}\n{detail}\n"
                f"run {row['run_id']} · 누적 {row['count_total']}회"
            )
            batch.append(GroupAlert(row["delivery_id"], attempt, redact_text(message)))
        return batch

    async def finish(conn: AsyncConnection, alert: GroupAlert, result: DeliveryResult) -> bool:
        update = await conn.execute(
            text(f"""UPDATE {delivery} SET status = :status, error_code = :error,
                next_attempt_at = CASE WHEN attempts >= :maximum OR CAST(:status AS text) = 'sent'
                    THEN NULL ELSE next_attempt_at END,
                sent_at = CASE WHEN CAST(:status AS text) = 'sent' THEN now() ELSE sent_at END
                WHERE delivery_id = :id AND attempts = :attempt
                  AND status = 'pending' AND next_attempt_at > now()"""),
            {"status": result.status, "error": result.error,
             "id": alert.delivery_id, "attempt": alert.attempt, "maximum": maximum},
        )
        return update.rowcount == 1

    return sum(r.error is None for r in await process_alerts(engine, claim, send, finish))
