# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""운영 이벤트 원장(transactional outbox) — DDL 생성기·`emit_event`·`live_cursor`·seq 기준 삭제.

설계 `docs/architecture/ops-console.md` §5.7, ADR-022 결정 3.

핵심 불변:

- **seq 순서 = commit 순서.** 이벤트를 내는 transaction은 `ops_event_pending`에 행을,
  `ops_event_txmark`에 transaction당 1행을 넣을 뿐 공유 잠금을 잡지 않는다. txmark의
  `DEFERRABLE INITIALLY DEFERRED` constraint trigger가 commit 직전에 **자신을 두 번 deferred 줄
  맨 뒤로 미룬 뒤** 원장 advisory xact 잠금을 잡고 `CACHE 1` sequence로 번호를 매겨 옮긴다.
  번호 할당부터 commit까지가 그 잠금으로 직렬화되므로 `seq = n`이 보이면 `n` 미만의 commit된
  행도 모두 보인다(PostgreSQL은 commit을 visible로 만든 뒤 잠금을 푼다).
- **원장 잠금은 transaction이 마지막으로 잡는 잠금이다.** 두 번 미루기로 한 번만 미루는 다른
  deferred trigger(Map 458형) 뒤에 돌고, 반영 함수는 잠금 뒤 원장 표 외의 행을 잠그지 않는다.
  앱 규칙: 다른 deferred trigger와 그 본문이 만드는 deferred 이벤트는 깊이 1까지,
  `SET CONSTRAINTS ALL IMMEDIATE` 금지(원장 trigger 이름도 넣지 않는다), 원장을 쓰는 2PC 금지.
- **중복 제거**: READ COMMITTED는 한 문장 `INSERT … ON CONFLICT (dedupe_key) DO NOTHING`
  (subtransaction 없음). REPEATABLE READ 이상은 `NOT EXISTS`로 거른 한 문장을 예외 블록 하나로
  시도하고, 23505(`dedupe_key` 제약)일 때만 행 단위 예외 블록으로 다시 넣는다.
- **우회는 권한으로 막는다.** 함수는 모두 원장 소유 역할의 `SECURITY DEFINER`(`search_path`
  고정·객체 스키마 한정)이고 runtime 역할은 `emit_event` EXECUTE와 원장·watermark SELECT만 갖는다.

DDL은 앱 alembic migration이 실행할 SQL 문 목록으로 돌려준다(원장 소유 역할 = migration 역할).
대상은 PostgreSQL 18만이다(운영 공용 instance).
"""

from __future__ import annotations

import re
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import timedelta
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # pragma: no cover
    from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

    from .redaction import Redactor

__all__ = [
    "DEDUPE_CONSTRAINT",
    "LedgerConfig",
    "MAX_EVENT_DATA_BYTES",
    "emit_event",
    "emit_events",
    "ledger_downgrade_sql",
    "ledger_upgrade_sql",
    "purge_ledger",
    "read_live_cursor",
    "read_live_position",
    "read_watermark",
]

MAX_EVENT_DATA_BYTES = 65536
DEDUPE_CONSTRAINT = "ops_event_dedupe_key_key"
_IDENT = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
_LOCK_TIMEOUT = re.compile(r"^[1-9][0-9]{0,5}(ms|s|min)$")
_INT4_MIN, _INT4_MAX = -(2**31), 2**31 - 1


def _ident(name: str, what: str) -> str:
    if not isinstance(name, str) or not _IDENT.match(name):
        raise ValueError(f"{what} 이름은 소문자 SQL 식별자여야 합니다: {name!r}")
    return name


def _int4(value: int, what: str) -> int:
    if type(value) is not int or not _INT4_MIN <= value <= _INT4_MAX:
        raise ValueError(f"{what}는 int4 범위의 정수여야 합니다.")
    return value


@dataclass(frozen=True)
class LedgerConfig:
    """앱 하나의 원장 설정. advisory 키는 두 정수 형식(다른 앱 키와 충돌 방지).

    - ``namespace_key``: 앱 네임스페이스 int4(앱마다 다른 값; 앱 저장소가 정한다)
    - ``ledger_key``: 원장 반영 잠금 키, ``bridge_key``: Dagster 브리지 leader 잠금 키
    - ``runtime_roles``: `emit_event` EXECUTE·원장 SELECT·ticket claim·브리지 상태 권한을 받는 역할
    - ``maintenance_roles``: 보존 삭제 함수(`purge_ledger`) EXECUTE를 받는 정비 역할
    - ``lock_timeout``: 반영 단계 원장 잠금 대기 상한(기본 30초).
      실제 상한은 min(앱 statement_timeout, 이 값)이다.
    """

    namespace_key: int
    schema: str = "ops"
    ledger_key: int = 1
    bridge_key: int = 2
    runtime_roles: Sequence[str] = field(default_factory=tuple)
    maintenance_roles: Sequence[str] = field(default_factory=tuple)
    lock_timeout: str = "30s"

    def __post_init__(self) -> None:
        _ident(self.schema, "스키마")
        _int4(self.namespace_key, "namespace_key")
        _int4(self.ledger_key, "ledger_key")
        _int4(self.bridge_key, "bridge_key")
        if self.ledger_key == self.bridge_key:
            raise ValueError("ledger_key와 bridge_key는 달라야 합니다.")
        for role in (*self.runtime_roles, *self.maintenance_roles):
            _ident(role, "역할")
        if not _LOCK_TIMEOUT.match(self.lock_timeout):
            raise ValueError("lock_timeout은 '30s'·'500ms'·'1min' 형식이어야 합니다.")
        object.__setattr__(self, "runtime_roles", tuple(self.runtime_roles))
        object.__setattr__(self, "maintenance_roles", tuple(self.maintenance_roles))

    def q(self, name: str) -> str:
        """스키마 한정 이름."""
        return f"{self.schema}.{name}"


_AUTOVACUUM = (
    "autovacuum_vacuum_scale_factor = 0.0, autovacuum_vacuum_threshold = 500, "
    "autovacuum_vacuum_cost_limit = 2000, autovacuum_vacuum_cost_delay = 0"
)


def ledger_upgrade_sql(cfg: LedgerConfig) -> list[str]:
    """원장·표식·watermark·ticket claim·브리지 상태 표와 함수·trigger·권한 SQL.

    migration 역할(= 원장 소유 역할)로 순서대로 실행한다. `CREATE SCHEMA`는 하지 않는다(앱 소유).
    """
    s = cfg.schema
    ns, lk = cfg.namespace_key, cfg.ledger_key
    definer = "SECURITY DEFINER SET search_path = pg_catalog, pg_temp"
    stmts = [
        f"""CREATE TABLE {s}.ops_event (
  seq        bigint      PRIMARY KEY,
  topic      text        NOT NULL,
  key        text        NOT NULL,
  kind       text        NOT NULL,
  data       jsonb       NOT NULL,
  data_ref   text        NULL,
  dedupe_key text        NULL,
  created_at timestamptz NOT NULL,
  CONSTRAINT {DEDUPE_CONSTRAINT} UNIQUE (dedupe_key),
  CONSTRAINT ops_event_data_size CHECK (octet_length(data::text) <= {MAX_EVENT_DATA_BYTES})
)""",
        f"CREATE INDEX ops_event_topic_seq_idx ON {s}.ops_event (topic, seq)",
        # 반드시 CACHE 1 — 더 크면 세션이 번호 묶음을 잠금 밖에서 미리 가져가
        # commit 순서와 어긋난다.
        f"CREATE SEQUENCE {s}.ops_event_seq AS bigint MINVALUE 1 START 1 CACHE 1 NO CYCLE",
        f"""CREATE TABLE {s}.ops_event_watermark (
  id             smallint PRIMARY KEY CHECK (id = 1),
  purged_through bigint   NOT NULL CHECK (purged_through >= 0),
  ledger_id      uuid     NOT NULL
)""",
        f"INSERT INTO {s}.ops_event_watermark (id, purged_through, ledger_id) "
        "VALUES (1, 0, gen_random_uuid())",
        f"""CREATE TABLE {s}.ops_event_pending (
  txid       bigint NOT NULL,
  ord        bigint GENERATED ALWAYS AS IDENTITY,
  topic      text   NOT NULL,
  key        text   NOT NULL,
  kind       text   NOT NULL,
  data       jsonb  NOT NULL,
  data_ref   text   NULL,
  dedupe_key text   NULL,
  PRIMARY KEY (txid, ord)
) WITH ({_AUTOVACUUM})""",
        f"""CREATE TABLE {s}.ops_event_txmark (
  txid          bigint   PRIMARY KEY,
  requeue_count smallint NOT NULL DEFAULT 0
) WITH ({_AUTOVACUUM})""",
        f"""CREATE TABLE {s}.ops_live_ticket_claim (
  nonce_sha256 bytea       PRIMARY KEY,
  expires_at   timestamptz NOT NULL
)""",
        f"CREATE INDEX ops_live_ticket_claim_expires_idx ON {s}.ops_live_ticket_claim (expires_at)",
        f"""CREATE TABLE {s}.ops_bridge_state (
  id                 smallint    PRIMARY KEY CHECK (id = 1),
  epoch              bigint      NOT NULL DEFAULT 0,
  leader             text        NULL,
  runs_updated_after double precision NULL,
  updated_at         timestamptz NOT NULL DEFAULT now()
)""",
        f"INSERT INTO {s}.ops_bridge_state (id) VALUES (1)",
        f"""CREATE TABLE {s}.ops_bridge_run (
  run_id      text             PRIMARY KEY,
  job_key     text             NOT NULL,
  status      text             NOT NULL,
  update_time double precision NULL,
  log_cursor  text             NULL,
  finished    boolean          NOT NULL DEFAULT false,
  updated_at  timestamptz      NOT NULL DEFAULT now()
)""",
        f"CREATE INDEX ops_bridge_run_open_idx ON {s}.ops_bridge_run (run_id) WHERE NOT finished",
        # emit: 공유 잠금 없음. 64 KiB를 넘는 data는 요약으로 줄인다(commit 실패를 만들지 않는다).
        f"""CREATE FUNCTION {s}.emit_event(
  p_topic text, p_key text, p_kind text, p_data jsonb,
  p_dedupe_key text DEFAULT NULL, p_data_ref text DEFAULT NULL
) RETURNS void LANGUAGE plpgsql {definer} AS $fn$
DECLARE
  v_txid bigint := pg_catalog.pg_current_xact_id()::text::bigint;
  v_bytes integer;
  v_data jsonb := p_data;
BEGIN
  IF p_topic IS NULL OR p_key IS NULL OR p_kind IS NULL OR p_data IS NULL THEN
    RAISE EXCEPTION 'emit_event: topic·key·kind·data는 null일 수 없습니다'
      USING ERRCODE = 'null_value_not_allowed';
  END IF;
  v_bytes := pg_catalog.octet_length(p_data::text);
  IF v_bytes > {MAX_EVENT_DATA_BYTES} THEN
    v_data := pg_catalog.jsonb_build_object('truncated', true, 'bytes', v_bytes);
  END IF;
  INSERT INTO {s}.ops_event_pending (txid, topic, key, kind, data, data_ref, dedupe_key)
  VALUES (v_txid, p_topic, p_key, p_kind, v_data, p_data_ref, p_dedupe_key);
  INSERT INTO {s}.ops_event_txmark (txid) VALUES (v_txid) ON CONFLICT (txid) DO NOTHING;
END
$fn$""",
        f"""CREATE FUNCTION {s}.ops_event_apply() RETURNS trigger LANGUAGE plpgsql {definer} AS $fn$
DECLARE
  v_constraint text;
  r record;
BEGIN
  -- 두 번 자신을 deferred 줄 맨 뒤로 미룬다: 한 번만 미루는 다른 deferred trigger가 먼저 끝난다.
  IF NEW.requeue_count < 2 THEN
    UPDATE {s}.ops_event_txmark SET requeue_count = requeue_count + 1 WHERE txid = NEW.txid;
    RETURN NULL;
  END IF;
  PERFORM pg_catalog.set_config('lock_timeout', '{cfg.lock_timeout}', true);
  PERFORM pg_catalog.set_config('synchronous_commit', 'on', true);
  PERFORM pg_catalog.pg_advisory_xact_lock({ns}, {lk});
  IF pg_catalog.current_setting('transaction_isolation') = 'read committed' THEN
    INSERT INTO {s}.ops_event (seq, topic, key, kind, data, data_ref, dedupe_key, created_at)
    SELECT pg_catalog.nextval('{s}.ops_event_seq'), q.topic, q.key, q.kind, q.data, q.data_ref,
           q.dedupe_key, pg_catalog.clock_timestamp()
    FROM (SELECT p.topic, p.key, p.kind, p.data, p.data_ref, p.dedupe_key
          FROM {s}.ops_event_pending p WHERE p.txid = NEW.txid ORDER BY p.ord) q
    ON CONFLICT (dedupe_key) DO NOTHING;
  ELSE
    BEGIN
      INSERT INTO {s}.ops_event (seq, topic, key, kind, data, data_ref, dedupe_key, created_at)
      SELECT pg_catalog.nextval('{s}.ops_event_seq'), q.topic, q.key, q.kind, q.data, q.data_ref,
             q.dedupe_key, pg_catalog.clock_timestamp()
      FROM (SELECT p.topic, p.key, p.kind, p.data, p.data_ref, p.dedupe_key
            FROM {s}.ops_event_pending p
            WHERE p.txid = NEW.txid
              AND (p.dedupe_key IS NULL OR NOT EXISTS (
                     SELECT 1 FROM {s}.ops_event e WHERE e.dedupe_key = p.dedupe_key))
            ORDER BY p.ord) q;
    EXCEPTION WHEN unique_violation THEN
      GET STACKED DIAGNOSTICS v_constraint = CONSTRAINT_NAME;
      IF v_constraint IS DISTINCT FROM '{DEDUPE_CONSTRAINT}' THEN
        RAISE;
      END IF;
      -- 드문 fallback: 내 snapshot에 안 보이는 commit된 충돌. 행 단위로 다시 넣는다.
      FOR r IN SELECT p.topic, p.key, p.kind, p.data, p.data_ref, p.dedupe_key
               FROM {s}.ops_event_pending p WHERE p.txid = NEW.txid ORDER BY p.ord LOOP
        BEGIN
          INSERT INTO {s}.ops_event (seq, topic, key, kind, data, data_ref, dedupe_key, created_at)
          VALUES (pg_catalog.nextval('{s}.ops_event_seq'), r.topic, r.key, r.kind, r.data,
                  r.data_ref, r.dedupe_key, pg_catalog.clock_timestamp());
        EXCEPTION WHEN unique_violation THEN
          GET STACKED DIAGNOSTICS v_constraint = CONSTRAINT_NAME;
          IF v_constraint IS DISTINCT FROM '{DEDUPE_CONSTRAINT}' THEN
            RAISE;
          END IF;
        END;
      END LOOP;
    END;
  END IF;
  DELETE FROM {s}.ops_event_pending WHERE txid = NEW.txid;
  DELETE FROM {s}.ops_event_txmark WHERE txid = NEW.txid;
  RETURN NULL;
END
$fn$""",
        f"""CREATE CONSTRAINT TRIGGER ops_event_txmark_apply
  AFTER INSERT OR UPDATE ON {s}.ops_event_txmark
  DEFERRABLE INITIALLY DEFERRED
  FOR EACH ROW EXECUTE FUNCTION {s}.ops_event_apply()""",
        # 삭제는 seq 기준: 먼저 watermark를 올려 commit한 뒤(advance) 나눠 지운다(delete).
        f"""CREATE FUNCTION {s}.ops_event_advance_watermark(p_keep interval) RETURNS bigint
LANGUAGE plpgsql {definer} AS $fn$
DECLARE
  v_w bigint;
  v_now bigint;
BEGIN
  -- 보존 하한 1시간: runtime 역할이 음수·0 보존으로 원장 전체를 지우지 못하게 한다.
  SELECT pg_catalog.max(seq) INTO v_w FROM {s}.ops_event
  WHERE created_at < pg_catalog.now() - GREATEST(p_keep, interval '1 hour');
  UPDATE {s}.ops_event_watermark
     SET purged_through = GREATEST(purged_through, COALESCE(v_w, 0))
   WHERE id = 1
  RETURNING purged_through INTO v_now;
  RETURN v_now;
END
$fn$""",
        f"""CREATE FUNCTION {s}.ops_event_delete_purged(p_batch integer) RETURNS integer
LANGUAGE plpgsql {definer} AS $fn$
DECLARE
  v_n integer;
BEGIN
  DELETE FROM {s}.ops_event WHERE seq IN (
    SELECT e.seq FROM {s}.ops_event e
    WHERE e.seq <= (SELECT w.purged_through FROM {s}.ops_event_watermark w WHERE w.id = 1)
    ORDER BY e.seq LIMIT GREATEST(p_batch, 1));
  GET DIAGNOSTICS v_n = ROW_COUNT;
  RETURN v_n;
END
$fn$""",
    ]
    funcs = [
        f"{s}.emit_event(text, text, text, jsonb, text, text)",
        f"{s}.ops_event_apply()",
        f"{s}.ops_event_advance_watermark(interval)",
        f"{s}.ops_event_delete_purged(integer)",
    ]
    tables = [
        "ops_event",
        "ops_event_watermark",
        "ops_event_pending",
        "ops_event_txmark",
        "ops_live_ticket_claim",
        "ops_bridge_state",
        "ops_bridge_run",
    ]
    stmts += [f"REVOKE ALL ON TABLE {s}.{t} FROM PUBLIC" for t in tables]
    stmts.append(f"REVOKE ALL ON SEQUENCE {s}.ops_event_seq FROM PUBLIC")
    stmts += [f"REVOKE ALL ON FUNCTION {f} FROM PUBLIC" for f in funcs]
    for role in cfg.runtime_roles:
        r = f'"{role}"'
        stmts += [
            f"GRANT USAGE ON SCHEMA {s} TO {r}",
            f"GRANT SELECT ON TABLE {s}.ops_event, {s}.ops_event_watermark TO {r}",
            f"GRANT EXECUTE ON FUNCTION {funcs[0]} TO {r}",
            f"GRANT SELECT, INSERT, DELETE ON TABLE {s}.ops_live_ticket_claim TO {r}",
            f"GRANT SELECT, UPDATE ON TABLE {s}.ops_bridge_state TO {r}",
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE {s}.ops_bridge_run TO {r}",
        ]
    for role in cfg.maintenance_roles:  # 보존 삭제는 정비 역할만(runtime 역할 아님)
        r = f'"{role}"'
        stmts += [
            f"GRANT USAGE ON SCHEMA {s} TO {r}",
            f"GRANT EXECUTE ON FUNCTION {funcs[2]}, {funcs[3]} TO {r}",
        ]
    return stmts


def ledger_downgrade_sql(cfg: LedgerConfig) -> list[str]:
    s = cfg.schema
    return [
        f"DROP TRIGGER IF EXISTS ops_event_txmark_apply ON {s}.ops_event_txmark",
        f"DROP FUNCTION IF EXISTS {s}.ops_event_delete_purged(integer)",
        f"DROP FUNCTION IF EXISTS {s}.ops_event_advance_watermark(interval)",
        f"DROP FUNCTION IF EXISTS {s}.ops_event_apply()",
        f"DROP FUNCTION IF EXISTS {s}.emit_event(text, text, text, jsonb, text, text)",
        f"DROP TABLE IF EXISTS {s}.ops_bridge_run",
        f"DROP TABLE IF EXISTS {s}.ops_bridge_state",
        f"DROP TABLE IF EXISTS {s}.ops_live_ticket_claim",
        f"DROP TABLE IF EXISTS {s}.ops_event_txmark",
        f"DROP TABLE IF EXISTS {s}.ops_event_pending",
        f"DROP TABLE IF EXISTS {s}.ops_event_watermark",
        f"DROP SEQUENCE IF EXISTS {s}.ops_event_seq",
        f"DROP TABLE IF EXISTS {s}.ops_event",
    ]


# 런타임 도우미(SQLAlchemy async) ----------------------------------------------
def _emit_sql(schema: str) -> str:
    return (
        f"SELECT {_ident(schema, '스키마')}.emit_event("
        ":topic, :key, :kind, CAST(:data AS jsonb), :dedupe_key, :data_ref)"
    )


def _emit_params(event: Mapping[str, Any], redactor: Redactor) -> dict[str, Any]:
    import json

    data = event["data"]
    if event["topic"] == "log.tail" and event["kind"] == "log.line" and isinstance(data, dict):
        safe = redactor.redact_observation(data)
    else:
        safe = redactor.redact_value(data)
    return {
        "topic": event["topic"],
        "key": event["key"],
        "kind": event["kind"],
        "data": json.dumps(safe, ensure_ascii=False, separators=(",", ":")),
        "dedupe_key": event.get("dedupe_key"),
        "data_ref": event.get("data_ref"),
    }


async def emit_event(
    conn: AsyncConnection,
    schema: str,
    *,
    topic: str,
    key: str,
    kind: str,
    data: dict[str, Any],
    dedupe_key: str | None = None,
    data_ref: str | None = None,
    redactor: Redactor | None = None,
) -> None:
    """도메인 변경과 **같은 transaction**에서 부른다. `data`는 저장 전에 가린다(§10)."""
    await emit_events(
        conn,
        schema,
        [{"topic": topic, "key": key, "kind": kind, "data": data, "dedupe_key": dedupe_key,
          "data_ref": data_ref}],
        redactor=redactor,
    )


async def emit_events(
    conn: AsyncConnection,
    schema: str,
    events: Sequence[Mapping[str, Any]],
    *,
    redactor: Redactor | None = None,
) -> None:
    """여러 이벤트를 한 번의 executemany로 낸다(같은 transaction, emit 순서 = seq 순서).

    각 항목은 `topic`·`key`·`kind`·`data`와 선택 `dedupe_key`·`data_ref`를 가진다.
    """
    from sqlalchemy import text

    from .redaction import default_redactor

    if not events:
        return
    r = redactor or default_redactor()
    params = [_emit_params(e, r) for e in events]
    await conn.execute(text(_emit_sql(schema)), params if len(params) > 1 else params[0])


async def read_watermark(conn: AsyncConnection, schema: str) -> tuple[int, str]:
    """(`purged_through`, `ledger_id`)."""
    from sqlalchemy import text

    row = (
        await conn.execute(
            text(
                f"SELECT purged_through, ledger_id::text FROM "
                f"{_ident(schema, '스키마')}.ops_event_watermark WHERE id = 1"
            )
        )
    ).one()
    return int(row[0]), str(row[1])


async def read_live_position(conn: AsyncConnection, schema: str) -> tuple[str, str]:
    """목록 조회 전에 같은 SQL 스냅샷의 (live_cursor, ledger_id)를 읽는다.

    원장이 비어도 삭제 경계부터 재개한다. 저장 목록의 페이지 커서와는 별개다.
    """
    from sqlalchemy import text

    s = _ident(schema, "스키마")
    row = (
        await conn.execute(
            text(
                f"SELECT GREATEST(COALESCE((SELECT max(seq) FROM {s}.ops_event), 0), "
                "purged_through), CAST(ledger_id AS text) "
                f"FROM {s}.ops_event_watermark WHERE id = 1"
            )
        )
    ).one()
    return str(int(row[0])), str(row[1])


async def read_live_cursor(conn: AsyncConnection, schema: str) -> str:
    """스냅샷용 `live_cursor` — `GREATEST(max(seq), purged_through)`.

    sequence 값을 직접 읽지 않는다(할당됐지만 commit 안 된 번호). 스냅샷과 같은 DB snapshot
    (REPEATABLE READ 또는 한 문장)에서 읽고, 외부 원천 스냅샷이면 외부 원천보다 **먼저** 읽는다.
    """
    from sqlalchemy import text

    s = _ident(schema, "스키마")
    value = (
        await conn.execute(
            text(
                f"SELECT GREATEST(COALESCE((SELECT max(seq) FROM {s}.ops_event), 0), "
                f"(SELECT purged_through FROM {s}.ops_event_watermark WHERE id = 1))"
            )
        )
    ).scalar_one()
    return str(int(value))


async def purge_ledger(
    engine: AsyncEngine,
    schema: str,
    *,
    keep: timedelta = timedelta(hours=24),
    batch: int = 5000,
    budget_seconds: float | None = None,
) -> tuple[int, int]:
    """seq 기준 삭제. watermark를 먼저 올려 commit한 **뒤** 짧은 transaction으로 나눠 지운다.

    반환: (`purged_through`, 지운 행 수). 예산을 넘기면 남은 행은 다음 호출이 지운다.
    """
    from sqlalchemy import text

    s = _ident(schema, "스키마")
    if type(batch) is not int or batch <= 0:
        raise ValueError("batch는 양의 정수여야 합니다.")
    deadline = None if budget_seconds is None else time.monotonic() + budget_seconds
    async with engine.begin() as conn:
        purged = int(
            (
                await conn.execute(
                    text(f"SELECT {s}.ops_event_advance_watermark(make_interval(secs => :k))"),
                    {"k": keep.total_seconds()},
                )
            ).scalar_one()
        )
    deleted = 0
    while deadline is None or time.monotonic() < deadline:
        async with engine.begin() as conn:
            n = int(
                (
                    await conn.execute(
                        text(f"SELECT {s}.ops_event_delete_purged(:b)"), {"b": batch}
                    )
                ).scalar_one()
            )
        deleted += n
        if n < batch:
            break
    return purged, deleted
