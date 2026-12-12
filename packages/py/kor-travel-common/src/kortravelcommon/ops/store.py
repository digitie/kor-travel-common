# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""운영 저장 레코드 DDL — `ops_action`·`ops_log`·`ops_request_log`·`ops_call_log`(설계 §9.2·§4.9).

ADR-023 결정 2: 열과 의미는 다섯 앱이 같고, 스키마 위치·보존 값·표본 비율은 앱 설정이다.
원장 DDL(`events.ledger_upgrade_sql`)과 같은 `LedgerConfig`를 받아 같은 스키마에 만든다.
앱 migration 역할로 실행한다. 대상은 PostgreSQL 18만이다.

권한: runtime 역할은 `ops_action` 읽기·쓰기, 로그 세 표 INSERT·SELECT. 보존 삭제
(`purge.purge_older_than`)는 `maintenance_roles`의 DELETE다.
"""

from __future__ import annotations

from typing import Any

from .events import LedgerConfig

__all__ = ["STORE_TABLES", "call_log_writer", "store_downgrade_sql", "store_upgrade_sql"]

STORE_TABLES = ("ops_action", "ops_log", "ops_request_log", "ops_call_log")


def store_upgrade_sql(cfg: LedgerConfig) -> list[str]:
    s = cfg.schema
    stmts = [
        f"""CREATE TABLE {s}.ops_action (
  id                  bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  actor               text        NOT NULL,
  action_id           uuid        NOT NULL,
  action              text        NOT NULL,
  target_kind         text        NOT NULL,
  target_id           text        NOT NULL,
  tier                smallint    NOT NULL CHECK (tier BETWEEN 0 AND 3),
  reason              text        NULL,
  request_fingerprint text        NOT NULL,
  request_id          text        NULL,
  state               text        NOT NULL CHECK (state IN ('in_progress', 'done')),
  result              text        NULL
                      CHECK (result IN ('accepted', 'unchanged', 'blocked', 'unknown')),
  http_status         smallint    NULL,
  effect              jsonb       NULL,
  reason_code         text        NULL,
  lease_until         timestamptz NULL,
  created_at          timestamptz NOT NULL DEFAULT now(),
  updated_at          timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT ops_action_actor_key UNIQUE (actor, action_id),
  CONSTRAINT ops_action_done_has_result CHECK (state <> 'done' OR result IS NOT NULL)
)""",
        f"CREATE INDEX ops_action_created_idx ON {s}.ops_action (created_at)",
        f"CREATE INDEX ops_action_request_idx ON {s}.ops_action (request_id) "
        "WHERE request_id IS NOT NULL",
        f"""CREATE TABLE {s}.ops_log (
  log_id     text        PRIMARY KEY,
  at         timestamptz NOT NULL,
  level      text        NOT NULL
             CHECK (level IN ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL')),
  logger     text        NOT NULL,
  event      text        NULL,
  message    text        NOT NULL,
  request_id text        NULL,
  run_id     text        NULL,
  actor      text        NULL,
  detail     jsonb       NOT NULL DEFAULT '{{}}'::jsonb
)""",
        f"CREATE INDEX ops_log_at_idx ON {s}.ops_log (at)",
        f"CREATE INDEX ops_log_request_idx ON {s}.ops_log (request_id) "
        "WHERE request_id IS NOT NULL",
        f"""CREATE TABLE {s}.ops_request_log (
  id          bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  request_id  text        NOT NULL,
  at          timestamptz NOT NULL,
  method      text        NOT NULL,
  route       text        NOT NULL,
  status      smallint    NOT NULL,
  duration_ms integer     NOT NULL CHECK (duration_ms >= 0),
  actor       text        NULL,
  client      text        NULL,
  bytes_out   bigint      NULL,
  error_code  text        NULL
)""",
        f"CREATE INDEX ops_request_log_at_idx ON {s}.ops_request_log (at)",
        f"CREATE INDEX ops_request_log_request_idx ON {s}.ops_request_log (request_id)",
        f"""CREATE TABLE {s}.ops_call_log (
  call_id     text        PRIMARY KEY,
  direction   text        NOT NULL CHECK (direction IN ('outbound', 'inbound')),
  request_id  text        NULL,
  run_id      text        NULL,
  step_key    text        NULL,
  target      text        NOT NULL,
  operation   text        NULL,
  method      text        NOT NULL,
  url         text        NOT NULL,
  status      smallint    NULL,
  result_code text        NULL,
  duration_ms integer     NOT NULL CHECK (duration_ms >= 0),
  bytes_in    bigint      NULL,
  attempt     smallint    NOT NULL DEFAULT 1,
  error_class text        NULL,
  started_at  timestamptz NOT NULL,
  ended_at    timestamptz NOT NULL
)""",
        f"CREATE INDEX ops_call_log_started_idx ON {s}.ops_call_log (started_at)",
        f"CREATE INDEX ops_call_log_request_idx ON {s}.ops_call_log (request_id) "
        "WHERE request_id IS NOT NULL",
        f"CREATE INDEX ops_call_log_run_idx ON {s}.ops_call_log (run_id, step_key) "
        "WHERE run_id IS NOT NULL",
    ]
    stmts += [f"REVOKE ALL ON TABLE {s}.{t} FROM PUBLIC" for t in STORE_TABLES]
    for role in cfg.runtime_roles:
        r = f'"{role}"'
        stmts += [
            f"GRANT USAGE ON SCHEMA {s} TO {r}",
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE {s}.ops_action TO {r}",
            f"GRANT SELECT, INSERT ON TABLE {s}.ops_log, {s}.ops_request_log, {s}.ops_call_log "
            f"TO {r}",
        ]
    for role in cfg.maintenance_roles:
        r = f'"{role}"'
        stmts += [
            f"GRANT USAGE ON SCHEMA {s} TO {r}",
            f"GRANT SELECT, DELETE ON TABLE {s}.ops_action, {s}.ops_log, {s}.ops_request_log, "
            f"{s}.ops_call_log TO {r}",
        ]
    return stmts


def store_downgrade_sql(cfg: LedgerConfig) -> list[str]:
    return [f"DROP TABLE IF EXISTS {cfg.schema}.{t}" for t in reversed(STORE_TABLES)]


def call_log_writer(engine: Any, cfg: LedgerConfig) -> Any:
    """`QueueCallSink`에 주는 `ops_call_log` 배치 writer(`calllog.build_call_record` 모양)."""
    from sqlalchemy import text

    sql = text(
        f"INSERT INTO {cfg.q('ops_call_log')} (call_id, direction, request_id, run_id, step_key, "
        "target, operation, method, url, status, result_code, duration_ms, bytes_in, attempt, "
        "error_class, started_at, ended_at) VALUES (:call_id, :direction, :request_id, :run_id, "
        ":step_key, :target, :operation, :method, :url, :status, :result_code, :duration_ms, "
        ":bytes_in, :attempt, :error_class, CAST(CAST(:started_at AS text) AS timestamptz), "
        "CAST(CAST(:ended_at AS text) AS timestamptz)) ON CONFLICT (call_id) DO NOTHING"
    )

    async def write(records: list[dict[str, Any]]) -> None:
        async with engine.begin() as conn:
            await conn.execute(sql, records if len(records) > 1 else records[0])

    return write
