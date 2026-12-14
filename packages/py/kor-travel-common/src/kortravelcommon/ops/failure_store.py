# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""실행 요약·실패 서명·발생·경보 기록의 저장 계약(운영 콘솔 설계 §6.1·§8)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from .events import LedgerConfig, emit_event
from .failure_processor import transition
from .redaction import redact_text, redact_value
from .signature import FailureComponents, classify_signature

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncConnection

    from .dagster_bridge import BridgeRun

FAILURE_TABLES = (
    "ops_run_summary",
    "ops_failure_signature",
    "ops_failure_occurrence",
    "ops_alert_delivery",
)


def failure_store_upgrade_sql(cfg: LedgerConfig) -> list[str]:
    """앱 migration 소유자로 실행할 PostgreSQL 18 SQL을 반환한다."""
    if set(cfg.runtime_roles) & set(cfg.maintenance_roles):
        raise ValueError("실패 저장소 runtime 역할과 정비 역할은 달라야 합니다.")
    s = cfg.schema
    summary, groups, occurrences, deliveries = (cfg.q(table) for table in FAILURE_TABLES)
    statements = [
        f"ALTER TABLE {cfg.q('ops_bridge_run')} ADD COLUMN failure_hint jsonb",
        f"""CREATE TABLE {summary} (
  run_id text PRIMARY KEY,
  job_key text NOT NULL,
  status text NOT NULL CHECK (status IN ('SUCCESS', 'FAILURE', 'CANCELED')),
  trigger_kind text NOT NULL DEFAULT 'manual' CHECK (
    trigger_kind IN ('schedule', 'sensor', 'action', 'backfill', 'reexecution', 'manual')),
  trigger_name text,
  started_at timestamptz,
  ended_at timestamptz,
  duration_ms bigint CHECK (duration_ms >= 0),
  max_cpu_pct double precision CHECK (max_cpu_pct >= 0),
  max_rss_bytes bigint CHECK (max_rss_bytes >= 0),
  signature text,
  recorded_at timestamptz NOT NULL DEFAULT now()
)""",
        f"""CREATE TABLE {groups} (
  signature text PRIMARY KEY,
  kind text NOT NULL CHECK (kind IN ('v1', 'infra', 'canceled_max_runtime', 'canceled_manual')),
  job_key text NOT NULL,
  components jsonb NOT NULL CHECK (jsonb_typeof(components) = 'object'),
  first_seen_at timestamptz NOT NULL,
  last_seen_at timestamptz NOT NULL CHECK (last_seen_at >= first_seen_at),
  count_total bigint NOT NULL CHECK (count_total > 0),
  last_run_id text NOT NULL,
  sample_message text CHECK (char_length(sample_message) <= 300),
  state text NOT NULL DEFAULT 'open' CHECK (state IN ('open', 'acked', 'muted', 'resolved')),
  ack_by text,
  ack_at timestamptz,
  ack_memo text CHECK (char_length(ack_memo) <= 500),
  mute_until timestamptz,
  resolved_at timestamptz,
  last_alert_at timestamptz,
  CHECK ((state = 'muted') = (mute_until IS NOT NULL))
)""",
        f"""CREATE TABLE {occurrences} (
  run_id text PRIMARY KEY,
  signature text NOT NULL REFERENCES {groups}(signature) ON DELETE CASCADE,
  job_key text NOT NULL,
  at timestamptz NOT NULL
)""",
        f"""CREATE TABLE {deliveries} (
  signature text NOT NULL REFERENCES {groups}(signature) ON DELETE CASCADE,
  run_id text NOT NULL,
  channel text NOT NULL CHECK (channel = 'telegram'),
  job_key text NOT NULL,
  status text NOT NULL CHECK (status IN ('pending', 'sent', 'failed', 'suppressed', 'disabled')),
  attempts integer NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 5),
  error_code text CHECK (error_code ~ '^[A-Z][A-Z0-9_]{{0,63}}$'),
  created_at timestamptz NOT NULL DEFAULT now(),
  sent_at timestamptz,
  next_attempt_at timestamptz,
  PRIMARY KEY (signature, run_id, channel)
)""",
        f"CREATE INDEX ops_run_summary_job_started_idx ON {summary} (job_key, started_at DESC)",
        f"CREATE INDEX ops_run_summary_recorded_idx ON {summary} (recorded_at)",
        f"CREATE INDEX ops_run_summary_success_idx ON {summary} (job_key, ended_at DESC)"
        " WHERE status = 'SUCCESS'",
        f"CREATE INDEX ops_failure_signature_seen_idx ON {groups} (last_seen_at DESC, signature)",
        f"CREATE INDEX ops_failure_signature_job_idx ON {groups} (job_key)",
        f"CREATE INDEX ops_failure_occurrence_signature_at_idx "
        f"ON {occurrences} (signature, at DESC)",
        f"CREATE INDEX ops_failure_occurrence_at_idx ON {occurrences} (at)",
        f"CREATE INDEX ops_alert_delivery_created_idx ON {deliveries} (created_at)",
        f"CREATE INDEX ops_alert_delivery_due_idx ON {deliveries} (next_attempt_at)"
        " WHERE status IN ('pending', 'failed') AND next_attempt_at IS NOT NULL",
    ]
    all_tables = ", ".join((summary, groups, occurrences, deliveries))
    statements.append(f"REVOKE ALL ON TABLE {all_tables} FROM PUBLIC")
    for role in cfg.runtime_roles:
        statements += [
            f'GRANT USAGE ON SCHEMA {s} TO "{role}"',
            f'GRANT SELECT, INSERT ON TABLE {all_tables} TO "{role}"',
            f'GRANT UPDATE (max_cpu_pct, max_rss_bytes) ON TABLE {summary} TO "{role}"',
            "GRANT UPDATE (first_seen_at, last_seen_at, count_total, last_run_id, sample_message, "
            "state, ack_by, ack_at, ack_memo, mute_until, resolved_at, last_alert_at) "
            f'ON TABLE {groups} TO "{role}"',
            "GRANT UPDATE (status, attempts, error_code, sent_at, next_attempt_at) "
            f'ON TABLE {deliveries} TO "{role}"',
        ]
    for role in cfg.maintenance_roles:
        statements += [
            f'GRANT USAGE ON SCHEMA {s} TO "{role}"',
            f'GRANT SELECT, DELETE ON TABLE {all_tables} TO "{role}"',
        ]
    return statements


def failure_store_downgrade_sql(cfg: LedgerConfig) -> list[str]:
    """기존 원장과 P0b 저장소는 유지한다."""
    return [
        *(f"DROP TABLE IF EXISTS {cfg.q(table)}" for table in reversed(FAILURE_TABLES)),
        f"ALTER TABLE {cfg.q('ops_bridge_run')} DROP COLUMN IF EXISTS failure_hint",
    ]


@dataclass(frozen=True)
class FailureObservation:
    """GraphQL에서 얻은 안정된 구성 요소와, 저장 전에 가릴 대표 문장."""

    components: FailureComponents
    sample_message: str | None = None
    canceled_by_max_runtime: bool = False


def _safe_text(value: str, size: int) -> str:
    return " ".join(redact_text(value.replace(chr(0), "")).split())[:size]


async def record_run_finished(
    conn: AsyncConnection,
    cfg: LedgerConfig,
    run: BridgeRun,
    *,
    failure: FailureObservation | None = None,
    alerts_enabled: bool = False,
    trigger_kind: str = "manual",
    trigger_name: str | None = None,
) -> bool:
    """브리지의 fenced transaction에서 사용한다. 이미 기록한 실행이면 False다."""
    from sqlalchemy import text

    if run.status not in {"SUCCESS", "FAILURE", "CANCELED"}:
        raise ValueError("종료된 Dagster 실행만 기록할 수 있습니다.")
    if run.status == "SUCCESS" and failure is not None:
        raise ValueError("성공 실행에 실패 관측을 지정할 수 없습니다.")
    if run.status != "SUCCESS" and failure is None:
        failure = FailureObservation(
            FailureComponents(
                run.location, run.job_name, "RUN_FAILURE" if run.status == "FAILURE" else "CANCELED"
            )
        )
    signature = None
    if failure:
        if (failure.components.code_location, failure.components.job_name) != (
            run.location,
            run.job_name,
        ):
            raise ValueError("실패 관측의 코드 위치와 작업이 실행과 다릅니다.")
        signature = classify_signature(
            failure.components,
            canceled=run.status == "CANCELED",
            by_max_runtime=failure.canceled_by_max_runtime,
        )

    started = datetime.fromtimestamp(run.start_time, UTC) if run.start_time is not None else None
    ended = datetime.fromtimestamp(run.end_time, UTC) if run.end_time is not None else None
    observed = run.end_time if run.end_time is not None else run.update_time
    occurred_at = (
        datetime.fromtimestamp(observed, UTC) if observed is not None else datetime.now(UTC)
    )
    duration = max(0, int((ended - started).total_seconds() * 1000)) if ended and started else None
    summary = cfg.q("ops_run_summary")
    inserted = (
        await conn.execute(
            text(f"""INSERT INTO {summary}
              (run_id, job_key, status, trigger_kind, trigger_name,
                   started_at, ended_at, duration_ms, signature)
              VALUES (:run_id, :job_key, :status, :trigger_kind, :trigger_name,
                        :started, :ended, :duration, :signature)
              ON CONFLICT (run_id) DO NOTHING RETURNING run_id"""),
            {
                "run_id": run.run_id,
                "job_key": run.job_key,
                "status": run.status,
                "trigger_kind": trigger_kind,
                "trigger_name": _safe_text(trigger_name, 256) if trigger_name else None,
                "started": started,
                "ended": occurred_at,
                "duration": duration,
                "signature": signature,
            },
        )
    ).scalar_one_or_none()
    if inserted is None:
        return False
    if failure is not None and signature is not None:
        await _record_failure(conn, cfg, run, occurred_at, signature, failure, alerts_enabled)
    else:
        await _resolve_failures(conn, cfg, run.job_key, occurred_at)
    return True


async def _record_failure(
    conn: AsyncConnection,
    cfg: LedgerConfig,
    run: BridgeRun,
    at: datetime,
    signature: str,
    failure: FailureObservation,
    alerts_enabled: bool,
) -> None:
    from sqlalchemy import text

    groups = cfg.q("ops_failure_signature")
    occurrences = cfg.q("ops_failure_occurrence")
    deliveries = cfg.q("ops_alert_delivery")
    prefix = signature.partition(":")[0]
    kind = (
        prefix
        if prefix != "CANCELED"
        else ("canceled_max_runtime" if failure.canceled_by_max_runtime else "canceled_manual")
    )
    sample = _safe_text(failure.sample_message, 300) if failure.sample_message else None
    safe_components = {
        key: value.replace(chr(0), "") for key, value in asdict(failure.components).items()
    }
    values = {
        "signature": signature,
        "kind": kind,
        "run_id": run.run_id,
        "job_key": run.job_key,
        "components": json.dumps(redact_value(safe_components)),
        "at": at,
        "sample": sample,
    }

    # 브리지가 이전 실행의 로그를 늦게 다 읽어도 이미 성공한 작업을 다시 열지 않는다.
    resolved_at = None
    if kind != "infra":
        resolved_at = (
            await conn.execute(
                text(
                    f"SELECT max(ended_at) FROM {cfg.q('ops_run_summary')} "
                    "WHERE job_key = :job_key AND status = 'SUCCESS' AND ended_at > :at"
                ),
                values,
            )
        ).scalar_one()
    new_signature = (
        await conn.execute(
            text(f"""INSERT INTO {groups}
              (signature, kind, job_key, components, first_seen_at, last_seen_at, count_total,
               last_run_id, sample_message, state, resolved_at)
              VALUES (:signature, :kind, :job_key, CAST(:components AS jsonb), :at, :at, 1,
                      :run_id, :sample, :initial_state, :initial_resolved_at)
              ON CONFLICT (signature) DO NOTHING RETURNING signature"""),
            {
                **values,
                "initial_state": "resolved" if resolved_at else "open",
                "initial_resolved_at": resolved_at,
            },
        )
    ).scalar_one_or_none() is not None
    previous = (
        await conn.execute(
            text(f"""SELECT state, mute_until, last_alert_at, last_seen_at, resolved_at
              FROM {groups} WHERE signature = :signature FOR UPDATE"""),
            values,
        )
    ).one()
    await conn.execute(
        text(f"""INSERT INTO {occurrences} (signature, run_id, job_key, at)
          VALUES (:signature, :run_id, :job_key, :at)"""),
        values,
    )

    newest = at >= previous.last_seen_at
    reopening = (
        newest
        and resolved_at is None
        and (
            (
                previous.state == "resolved"
                and (previous.resolved_at is None or at > previous.resolved_at)
            )
            or (previous.state == "muted" and previous.mute_until <= at)
        )
    )
    state = "open" if reopening else previous.state
    now = datetime.now(UTC)
    should_alert = (
        alerts_enabled
        and newest
        and state == "open"
        and transition(
            "open", now=now, last_alert=previous.last_alert_at, manual=kind == "canceled_manual",
            reopened=reopening, coalesce=timedelta(hours=1),
        ).alert
    )
    await conn.execute(
        text(f"""UPDATE {groups} SET
              first_seen_at = LEAST(first_seen_at, :at), last_seen_at = GREATEST(last_seen_at, :at),
              count_total = count_total + :increment,
              last_run_id = CASE WHEN :newest THEN :run_id ELSE last_run_id END,
              sample_message = CASE WHEN :newest THEN COALESCE(:sample, sample_message)
                                  ELSE sample_message END,
              state = :state, mute_until = CASE WHEN :reopening THEN NULL ELSE mute_until END,
              resolved_at = CASE WHEN :reopening THEN NULL ELSE resolved_at END,
              last_alert_at = CASE WHEN :should_alert THEN :now ELSE last_alert_at END
              WHERE signature = :signature"""),
        {
            **values,
            "increment": 0 if new_signature else 1,
            "newest": newest,
            "state": state,
            "reopening": reopening,
            "should_alert": should_alert,
            "now": now,
        },
    )
    if should_alert:
        await conn.execute(
            text(f"""INSERT INTO {deliveries}
                  (signature, run_id, job_key, channel, status, next_attempt_at)
              VALUES (:signature, :run_id, :job_key, 'telegram', 'pending', :now)"""),
            {"signature": signature, "run_id": run.run_id, "job_key": run.job_key, "now": now},
        )
    await _emit_signature(conn, cfg, signature)


async def _resolve_failures(
    conn: AsyncConnection,
    cfg: LedgerConfig,
    job_key: str,
    at: datetime,
) -> None:
    from sqlalchemy import text

    groups = cfg.q("ops_failure_signature")
    rows = (
        await conn.execute(
            text(f"""UPDATE {groups} SET state = 'resolved', resolved_at = :at, mute_until = NULL
              WHERE job_key = :job_key AND kind <> 'infra'
                AND last_seen_at < :at AND (resolved_at IS NULL OR resolved_at < :at)
              RETURNING signature, OLD.state AS prior_state"""),
            {"job_key": job_key, "at": at},
        )
    ).all()
    for row in rows:
        if row.prior_state != "resolved":
            await _emit_signature(conn, cfg, row.signature)


async def _emit_signature(
    conn: AsyncConnection,
    cfg: LedgerConfig,
    signature: str,
) -> None:
    from sqlalchemy import text

    groups, deliveries = (cfg.q(name) for name in ("ops_failure_signature", "ops_alert_delivery"))
    row = (
        await conn.execute(
            text(f"""SELECT g.state, g.count_total, g.last_seen_at,
                            d.channel, d.status, d.error_code, d.at
                     FROM {groups} AS g LEFT JOIN LATERAL (
                         SELECT channel, status, error_code, COALESCE(sent_at, created_at) AS at
                         FROM {deliveries} WHERE signature = g.signature
                         ORDER BY created_at DESC, run_id DESC LIMIT 1
                     ) AS d ON true WHERE g.signature = :signature"""),
            {"signature": signature},
        )
    ).one_or_none()
    if row is None:
        return
    await emit_event(
        conn,
        cfg.schema,
        topic="failure.signature",
        key=signature,
        kind="failure.signature.updated",
        data={
            "signature": signature,
            "state": row.state,
            "count_total": row.count_total,
            "last_seen_at": row.last_seen_at.isoformat(),
            "delivery": {
                "channel": row.channel,
                "status": row.status,
                "at": row.at.isoformat(),
                "error_code": row.error_code,
            }
            if row.channel
            else None,
        },
    )
