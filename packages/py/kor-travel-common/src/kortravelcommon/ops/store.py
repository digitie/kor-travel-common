# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""운영 저장 레코드 DDL — `ops_action`·`ops_log`·`ops_request_log`·`ops_call_log`(설계 §9.2·§4.9).

ADR-023 결정 2: 열과 의미는 다섯 앱이 같고, 스키마 위치·보존 값·표본 비율은 앱 설정이다.
원장 DDL(`events.ledger_upgrade_sql`)과 같은 `LedgerConfig`를 받아 같은 스키마에 만든다.
앱 migration 역할로 실행한다. 대상은 PostgreSQL 18만이다.

권한: runtime 역할은 `ops_action` 읽기·쓰기, 로그 세 표 INSERT·SELECT. 보존 삭제
(`purge.purge_older_than`)는 `maintenance_roles`의 DELETE다(`ops_action`은 만료 시도 확정용 UPDATE
도). dev8로 만든 스키마는 `store_patch_sql`로 맞춘다.
"""

from __future__ import annotations

from typing import Any

from .events import LedgerConfig

__all__ = [
    "STORE_TABLES",
    "call_log_writer",
    "store_downgrade_sql",
    "store_patch_downgrade_sql",
    "store_patch_sql",
    "store_upgrade_sql",
]

STORE_TABLES = ("ops_action", "ops_log", "ops_request_log", "ops_call_log")


def store_upgrade_sql(cfg: LedgerConfig) -> list[str]:
    """runtime 역할과 정비 역할은 겹치면 안 된다(감사 행 보호가 정비 역할 예외로 풀린다)."""
    overlap = set(cfg.runtime_roles) & set(cfg.maintenance_roles)
    if overlap:
        raise ValueError(f"runtime_roles와 maintenance_roles가 겹친다: {sorted(overlap)}")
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
  params              jsonb       NOT NULL DEFAULT '{{}}'::jsonb,
  dry_run             boolean     NOT NULL DEFAULT false,
  request_fingerprint text        NOT NULL,
  request_id          text        NULL,
  state               text        NOT NULL CHECK (state IN ('in_progress', 'done')),
  result              text        NULL
                      CHECK (result IN ('accepted', 'unchanged', 'blocked', 'unknown')),
  http_status         smallint    NULL,
  effect              jsonb       NULL,
  reason_code         text        NULL,
  lease_until         timestamptz NULL,
  attempt             smallint    NOT NULL DEFAULT 1 CHECK (attempt >= 1),
  attempt_token       uuid        NULL,
  recovered_request_id text       NULL,
  resolved_by         text        NULL
                      CONSTRAINT ops_action_resolved_by_check
                      CHECK (resolved_by IN ('requery', 'operator')),
  resolved_request_id text        NULL,
  resolution_actor    text        NULL,
  resolution_reason   text        NULL,
  created_at          timestamptz NOT NULL DEFAULT now(),
  updated_at          timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT ops_action_actor_key UNIQUE (actor, action_id),
  CONSTRAINT ops_action_done_has_result CHECK (state <> 'done' OR result IS NOT NULL),
  CONSTRAINT ops_action_in_progress_shape CHECK (
    state <> 'in_progress'
    OR (result IS NULL AND lease_until IS NOT NULL AND attempt_token IS NOT NULL)),
  CONSTRAINT ops_action_http_status CHECK (http_status IS NULL OR http_status BETWEEN 200 AND 599),
  CONSTRAINT ops_action_operator_resolution CHECK (
    (resolved_by IS NOT DISTINCT FROM 'operator') = (resolution_actor IS NOT NULL)
    AND (resolution_reason IS NULL OR resolved_by = 'operator'))
)""",
        f"CREATE INDEX ops_action_created_idx ON {s}.ops_action (created_at)",
        _TARGET_INDEX.format(s=s, exists=""),
        # 감사 보호: runtime 역할의 DELETE는 첫 시도 in_progress만, UPDATE는 정해진 상태 전이만.
        _guard_function_sql(cfg),
        f"""CREATE TRIGGER ops_action_guard BEFORE UPDATE OR DELETE ON {s}.ops_action
  FOR EACH ROW EXECUTE FUNCTION {s}.ops_action_guard()""",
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
  request_log_id text     PRIMARY KEY,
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
    return stmts + _grants(cfg)


_TARGET_INDEX = (
    "CREATE INDEX {exists}ops_action_target_idx ON {s}.ops_action "
    "(target_kind, target_id, created_at DESC, id DESC)"
)


def _guard_function_sql(cfg: LedgerConfig, *, operator_resolution: bool = True) -> str:
    """감사 보호 trigger 함수(`CREATE OR REPLACE` — `store_patch_sql`도 같은 정의로 맞춘다).

    `operator_resolution=False`는 운영자 확정 열이 없던 dev10~1.6 정의다
    (`store_patch_downgrade_sql`이 되돌릴 때만 쓴다).
    """
    s = cfg.schema
    if operator_resolution:
        resolution_comment = "확정 표시(재조회·운영자)는"
        resolution_changed = """NEW.resolved_by IS DISTINCT FROM OLD.resolved_by
      OR NEW.resolved_request_id IS DISTINCT FROM OLD.resolved_request_id
      OR NEW.resolution_actor IS DISTINCT FROM OLD.resolution_actor
      OR NEW.resolution_reason IS DISTINCT FROM OLD.resolution_reason"""
        resolution_allowed = """NEW.result IS DISTINCT FROM 'unknown'
              AND NEW.resolved_by IN ('requery', 'operator')"""
        resolution_message = "확정 표시는"
    else:
        resolution_comment = "재조회 확정 표시는"
        resolution_changed = """NEW.resolved_by IS DISTINCT FROM OLD.resolved_by
      OR NEW.resolved_request_id IS DISTINCT FROM OLD.resolved_request_id"""
        resolution_allowed = "NEW.result IS DISTINCT FROM 'unknown' AND NEW.resolved_by = 'requery'"
        resolution_message = "재조회 확정 표시는"
    maint_check = " OR ".join(
        f"pg_catalog.pg_has_role(current_user, '{role}', 'MEMBER')"
        for role in cfg.maintenance_roles
    ) or "false"
    return f"""CREATE OR REPLACE FUNCTION {s}.ops_action_guard() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, pg_temp AS $fn$
BEGIN
  IF TG_OP = 'DELETE' THEN
    -- 첫 시도의 진행 중 거절만(lease 안 — 만료된 시도는 효과가 있었을 수 있다)
    IF OLD.state = 'in_progress' AND OLD.attempt = 1 AND OLD.lease_until >= pg_catalog.now() THEN
      RETURN OLD;
    END IF;
    IF OLD.state = 'done' AND (({maint_check}) OR pg_catalog.pg_has_role(
         current_user, (SELECT c.relowner FROM pg_catalog.pg_class c WHERE c.oid = TG_RELID),
         'MEMBER')) THEN
      RETURN OLD;  -- 보존 삭제(purge_older_than)는 정비 역할만
    END IF;
    RAISE EXCEPTION 'ops_action: 완료된 감사 행은 지울 수 없다'
      USING ERRCODE = 'insufficient_privilege';
  END IF;
  -- {resolution_comment} unknown → 확정 전이에서만 붙는다(위조·떼기 금지).
  IF ({resolution_changed})
     AND NOT (OLD.state = 'done' AND OLD.result = 'unknown' AND NEW.state = 'done'
              AND {resolution_allowed}) THEN
    RAISE EXCEPTION 'ops_action: {resolution_message} unknown 확정에서만 바꿀 수 있다'
      USING ERRCODE = 'insufficient_privilege';
  END IF;
  -- 정비 역할(표 소유자 아님)은 purge 전 lease 만료 시도를 unknown(202)으로 확정하는 것만 한다.
  IF ({maint_check}) AND NOT pg_catalog.pg_has_role(current_user,
       (SELECT c.relowner FROM pg_catalog.pg_class c WHERE c.oid = TG_RELID), 'MEMBER') THEN
    IF OLD.state = 'in_progress' AND OLD.lease_until < pg_catalog.now()
       AND NEW.state = 'done' AND NEW.result = 'unknown' AND NEW.http_status = 202
       AND NEW.attempt = OLD.attempt AND NEW.attempt_token IS NOT DISTINCT FROM OLD.attempt_token
       AND NEW.effect IS NOT DISTINCT FROM OLD.effect
       AND NEW.reason_code IS NOT DISTINCT FROM OLD.reason_code THEN
      RETURN NEW;
    END IF;
    RAISE EXCEPTION 'ops_action: 정비 역할은 만료 시도의 unknown 확정만 할 수 있다'
      USING ERRCODE = 'insufficient_privilege';
  END IF;
  -- 같은 시도 안의 전이(renew·완료·lease 만료 확정·같은 시도의 늦은 확정): 시도·토큰 고정
  IF NEW.attempt = OLD.attempt AND NEW.attempt_token IS NOT DISTINCT FROM OLD.attempt_token
     AND ((OLD.state = 'in_progress' AND NEW.state = 'done')
          OR (OLD.state = 'in_progress' AND NEW.state = 'in_progress'
              AND OLD.lease_until >= pg_catalog.now())  -- 만료된 lease는 되살리지 않는다
          OR (OLD.state = 'done' AND OLD.result = 'unknown' AND NEW.state = 'done')) THEN
    RETURN NEW;
  END IF;
  -- recover: unknown → 새 시도(시도 +1, 새 토큰)
  IF OLD.state = 'done' AND OLD.result = 'unknown' AND NEW.state = 'in_progress'
     AND NEW.attempt = OLD.attempt + 1
     AND NEW.attempt_token IS DISTINCT FROM OLD.attempt_token THEN
    RETURN NEW;
  END IF;
  RAISE EXCEPTION 'ops_action: 허용되지 않는 상태 전이 % → %', OLD.state, NEW.state
    USING ERRCODE = 'insufficient_privilege';
END
$fn$"""


def store_patch_sql(cfg: LedgerConfig) -> list[str]:
    """이미 만든 스키마를 현재 모양으로 맞춘다(여러 번 실행해도 같다).

    `ActionStore`·`purge_older_than`은 새 열을 읽으므로 **앱을 올리기 전에** 실행한다.

    - dev10: `ops_action`에 재조회 확정 열(`resolved_by`·`resolved_request_id`),
      정비 역할의 purge 전 만료 시도 확정용 UPDATE 권한(trigger가 그 전이만 허락한다).
    - parity(2026-12-17): 운영자 확정(`resolved_by = 'operator'`·`resolution_actor`·
      `resolution_reason`)과 대상별 감사 이력 색인(`ops_action_target_idx`).

    감사 보호 함수는 늘 새 정의로 바꾼다. 새로 만드는 앱은 `store_upgrade_sql`만 쓴다.
    """
    s = cfg.schema
    return [
        f"ALTER TABLE {s}.ops_action ADD COLUMN IF NOT EXISTS resolved_by text NULL",
        f"ALTER TABLE {s}.ops_action ADD COLUMN IF NOT EXISTS resolved_request_id text NULL",
        f"ALTER TABLE {s}.ops_action ADD COLUMN IF NOT EXISTS resolution_actor text NULL",
        f"ALTER TABLE {s}.ops_action ADD COLUMN IF NOT EXISTS resolution_reason text NULL",
        f"ALTER TABLE {s}.ops_action DROP CONSTRAINT IF EXISTS ops_action_resolved_by_check",
        f"ALTER TABLE {s}.ops_action ADD CONSTRAINT ops_action_resolved_by_check "
        "CHECK (resolved_by IN ('requery', 'operator'))",
        f"ALTER TABLE {s}.ops_action DROP CONSTRAINT IF EXISTS ops_action_operator_resolution",
        f"ALTER TABLE {s}.ops_action ADD CONSTRAINT ops_action_operator_resolution CHECK ("
        "(resolved_by IS NOT DISTINCT FROM 'operator') = (resolution_actor IS NOT NULL) "
        "AND (resolution_reason IS NULL OR resolved_by = 'operator'))",
        _TARGET_INDEX.format(s=s, exists="IF NOT EXISTS "),
        _guard_function_sql(cfg),
    ] + _grants(cfg)


def store_patch_downgrade_sql(cfg: LedgerConfig) -> list[str]:
    """`store_patch_sql`의 1.7.0 단계(parity)를 되돌린다 — 앱 migration의 downgrade용.

    되돌린 뒤 모양은 dev10~1.6이 쓰던 스키마다: `resolved_by`(`'requery'`만)·
    `resolved_request_id`는 남기고, 운영자 확정 열·제약·대상별 이력 색인을 걷어내며 감사 보호
    함수를 dev10 정의로 바꾼다. dev10 단계(재조회 확정 열·정비 역할 UPDATE 권한)는 되돌리지
    않는다 — 그 열은 dev10 이전 migration이 만든 것이고 1.6 `ActionStore`가 읽는다. 앱을
    내린 **뒤에** 실행한다(1.7 `ActionStore`는 지운 열을 읽는다). 여러 번 실행해도 같다.
    이전 revision이 이미 dev10~1.6 모양일 때만 정확한 역연산이다 — dev8·dev9 스키마에서 한
    migration으로 1.7.0까지 올린 앱은 이것 뒤에 dev10 열(`resolved_by`·`resolved_request_id`)과
    정비 역할 UPDATE 권한을 직접 걷어낸다.

    **데이터를 잃는 단계는 거절한다**: 운영자 확정 행(`resolved_by = 'operator'`)이 하나라도
    있으면 첫 문장이 `object_not_in_prerequisite_state`로 실패하고 아무것도 바꾸지 않는다
    (같은 트랜잭션에서 실행할 때). 그 행의 확정 주체·사유는 dev10 스키마에 담을 곳이 없고,
    `'requery'`로 바꾸면 감사 기록을 위조하게 된다. 운영자가 보존(백업) 여부를 정해 직접 정리한
    뒤 다시 실행한다. 열 권한은 열과 함께 사라지므로 따로 회수하지 않는다.

    **한 트랜잭션에서 실행한다**(alembic 기본). 첫 문장이 `ops_action`을 ACCESS EXCLUSIVE로
    잠가 검사 뒤에 운영자 확정 행이 끼어들지 못하게 하며, 트랜잭션 밖(autocommit)이면 PostgreSQL이
    `LOCK TABLE`을 거절해 반쯤 되돌린 상태로 남지 않는다.
    """
    overlap = set(cfg.runtime_roles) & set(cfg.maintenance_roles)
    if overlap:
        raise ValueError(f"runtime_roles와 maintenance_roles가 겹친다: {sorted(overlap)}")
    s = cfg.schema
    return [
        f"LOCK TABLE {s}.ops_action IN ACCESS EXCLUSIVE MODE",
        f"""DO $guard$
BEGIN
  IF EXISTS (SELECT 1 FROM {s}.ops_action WHERE resolved_by = 'operator') THEN
    RAISE EXCEPTION 'ops_action: 운영자 확정 행이 있어 1.7.0 패치를 되돌릴 수 없다(감사 기록 손실)'
      USING ERRCODE = 'object_not_in_prerequisite_state',
            HINT = '운영자 확정 행(resolved_by = operator)을 보존·정리한 뒤 다시 실행한다';
  END IF;
END
$guard$""",
        # 열을 지우기 전에 그 열을 읽지 않는 정의로 바꾼다.
        _guard_function_sql(cfg, operator_resolution=False),
        f"DROP INDEX IF EXISTS {s}.ops_action_target_idx",
        f"ALTER TABLE {s}.ops_action DROP CONSTRAINT IF EXISTS ops_action_operator_resolution",
        f"ALTER TABLE {s}.ops_action DROP CONSTRAINT IF EXISTS ops_action_resolved_by_check",
        f"ALTER TABLE {s}.ops_action ADD CONSTRAINT ops_action_resolved_by_check "
        "CHECK (resolved_by IN ('requery'))",
        f"ALTER TABLE {s}.ops_action DROP COLUMN IF EXISTS resolution_reason",
        f"ALTER TABLE {s}.ops_action DROP COLUMN IF EXISTS resolution_actor",
    ]


def _grants(cfg: LedgerConfig) -> list[str]:
    overlap = set(cfg.runtime_roles) & set(cfg.maintenance_roles)
    if overlap:
        raise ValueError(f"runtime_roles와 maintenance_roles가 겹친다: {sorted(overlap)}")
    s = cfg.schema
    stmts: list[str] = []
    for role in cfg.runtime_roles:
        r = f'"{role}"'
        stmts += [
            f"GRANT USAGE ON SCHEMA {s} TO {r}",
            f"GRANT SELECT, INSERT, DELETE ON TABLE {s}.ops_action TO {r}",
            # 감사 열(actor·action·target·reason·fingerprint·request_id)은 바꾸지 못한다.
            f"GRANT UPDATE (state, result, http_status, effect, reason_code, lease_until, "
            f"attempt, attempt_token, recovered_request_id, resolved_by, resolved_request_id, "
            f"resolution_actor, resolution_reason, updated_at) ON TABLE {s}.ops_action TO {r}",
            f"GRANT SELECT, INSERT ON TABLE {s}.ops_log, {s}.ops_request_log, {s}.ops_call_log "
            f"TO {r}",
        ]
    for role in cfg.maintenance_roles:
        r = f'"{role}"'
        stmts += [
            f"GRANT USAGE ON SCHEMA {s} TO {r}",
            f"GRANT SELECT, DELETE ON TABLE {s}.ops_action, {s}.ops_log, {s}.ops_request_log, "
            f"{s}.ops_call_log TO {r}",
            # purge 전 lease가 끝난 채 남은 시도를 unknown으로 확정한다(purge_older_than).
            f"GRANT UPDATE (state, result, http_status, lease_until, updated_at) "
            f"ON TABLE {s}.ops_action TO {r}",
        ]
    return stmts


def store_downgrade_sql(cfg: LedgerConfig) -> list[str]:
    return [f"DROP TABLE IF EXISTS {cfg.schema}.{t}" for t in reversed(STORE_TABLES)] + [
        f"DROP FUNCTION IF EXISTS {cfg.schema}.ops_action_guard()"
    ]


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
