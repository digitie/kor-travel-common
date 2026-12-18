# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""범용 메시지 outbox — 요청 transaction에 적재하고 worker가 전송 한도 안에서 보낸다.

설계 `docs/architecture/ops-outbox.md`. 운영 경보(`alert_delivery`)와 같은 lease·짧은
transaction 원칙을 따르되 대상이 사용자·채팅 단위인 일반 알림을 다룬다.

핵심 불변:

- **적재는 호출자 transaction 안의 한 문장이다.** 같은 채널·`dedupe_key`는 행이 남아 있는
  동안 한 번만 들어간다. commit은 호출자가 한다.
- **예약(claim)은 outbox 예약 잠금 하나(`namespace_key`, `SendLimits.lock_key`)로
  직렬화한다.** 그래서 전송 한도 계산(최근 창의 전송 수 + 살아 있는 lease)이 동시 worker
  사이에서 경쟁하지 않는다. 잠금은 예약 transaction 동안만 쥔다.
- **lease는 보내기 직전에 건마다 다시 건다.** 예약한 묶음을 차례로 보내는 동안 앞 건이
  느려도 뒤 건의 lease가 지나 다른 worker가 같은 건을 보내지 않는다. 다시 걸지 못한 건은
  보내지 않는다.
- **결과는 같은 `lease_id`일 때만 기록한다.** 멈춤·취소로 보내지 않은 건은 시도 수를
  되돌려 놓아 준다.
- **공정성**: 수신자별 순번을 먼저 정렬한다. 한 수신자의 backlog가 다른 수신자를 밀지 않는다.
- **운영 경보와 예산을 나눈다.** `SendLimits.share_alert_budget`이면 같은 창의
  `ops_alert_delivery` 전송 수를 채널 한도에서 뺀다. 경보는 이 한도로 막지 않는다.
- 오류는 제한된 코드(`^[A-Z][A-Z0-9_]{0,63}$`)만 저장한다. 응답 본문·예외 문장은 저장하지
  않고 로그에도 예외 이름만 남긴다.

DDL은 앱 alembic migration이 실행할 SQL 문 목록으로 돌려준다(대상 PostgreSQL 18).
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import re
import uuid
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from .events import LedgerConfig, _int4

if TYPE_CHECKING:  # pragma: no cover
    import httpx
    from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

__all__ = [
    "OUTBOX_STATUSES",
    "OUTBOX_TABLE",
    "ClaimedMessage",
    "OutboxBatchResult",
    "OutboxMessage",
    "RateLimit",
    "SendLimits",
    "SendOutcome",
    "TelegramDestination",
    "TelegramOutboxSender",
    "alert_budget_index_sql",
    "claim_messages",
    "enqueue",
    "finish_message",
    "outbox_downgrade_sql",
    "outbox_upgrade_sql",
    "process_outbox",
    "purge_outbox",
    "release_claims",
    "renew_lease",
    "telegram_send_message",
]

logger = logging.getLogger(__name__)

OUTBOX_TABLE = "ops_outbox"
OUTBOX_STATUSES = ("pending", "sent", "skipped", "failed", "expired")
MAX_PAYLOAD_BYTES = 65536
_CHANNEL = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
_CATEGORY = re.compile(r"^[a-z][a-z0-9_.:-]{0,63}$")
_ERROR_CODE = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")
_BOT_TOKEN = re.compile(r"^[0-9]{1,20}:[A-Za-z0-9_-]{20,100}$")
_MAX_RECIPIENT = 200
_MAX_DEDUPE = 200
# 시도 상한 — DDL CHECK와 같다.
_MAX_ATTEMPTS_CAP = 20
_MAX_WINDOWS = 4


@dataclass(frozen=True)
class RateLimit:
    """`window` 동안 최대 `count`건. 살아 있는 lease도 건수에 넣는다."""

    count: int
    window: timedelta

    def __post_init__(self) -> None:
        if type(self.count) is not int or not 1 <= self.count <= 100_000:
            raise ValueError("전송 한도 건수는 1~100000이어야 합니다.")
        seconds = self.window.total_seconds()
        if not 0 < seconds <= 86_400:
            raise ValueError("전송 한도 창은 0초 초과 1일 이하여야 합니다.")


def _windows(value: Sequence[RateLimit]) -> tuple[RateLimit, ...]:
    windows = tuple(value)
    if len(windows) > _MAX_WINDOWS or not all(isinstance(w, RateLimit) for w in windows):
        raise ValueError(f"전송 한도 창은 {_MAX_WINDOWS}개 이하의 RateLimit여야 합니다.")
    return windows


@dataclass(frozen=True)
class SendLimits:
    """예약·재시도·전송 한도.

    기본값은 Telegram Bot API 안내(같은 채팅에 초당 약 1건, 그룹은 분당 20건, 봇 전체 초당
    30건)보다 낮다. 창은 여러 개를 함께 줄 수 있고 모두 만족해야 한다.
    `lock_key`는 같은 `namespace_key` 안에서 원장·브리지 잠금 키와 달라야 한다.
    """

    batch: int = 20
    per_recipient: tuple[RateLimit, ...] = (
        RateLimit(1, timedelta(seconds=1)),
        RateLimit(18, timedelta(minutes=1)),
    )
    per_channel: tuple[RateLimit, ...] = (RateLimit(25, timedelta(seconds=1)),)
    lease: timedelta = timedelta(seconds=60)
    retry_delays: tuple[int, ...] = (30, 300, 1800, 3600, 14400)
    max_attempts: int = 5
    share_alert_budget: bool = False
    lock_key: int = 3

    def __post_init__(self) -> None:
        object.__setattr__(self, "per_recipient", _windows(self.per_recipient))
        object.__setattr__(self, "per_channel", _windows(self.per_channel))
        if type(self.batch) is not int or not 1 <= self.batch <= 200:
            raise ValueError("예약 batch는 1~200이어야 합니다.")
        if not 1 <= self.lease.total_seconds() <= 3600:
            raise ValueError("lease는 1초~1시간이어야 합니다.")
        if not self.retry_delays or any(
            type(d) is not int or not 1 <= d <= 7 * 86_400 for d in self.retry_delays
        ):
            raise ValueError("재시도 간격은 1초~7일의 정수 목록이어야 합니다.")
        if type(self.max_attempts) is not int or not 1 <= self.max_attempts <= _MAX_ATTEMPTS_CAP:
            raise ValueError(f"최대 시도는 1~{_MAX_ATTEMPTS_CAP}이어야 합니다.")
        _int4(self.lock_key, "lock_key")

    def retry_delay(self, attempt: int) -> int:
        """첫 실패(attempt=1)는 첫 간격. 목록을 넘으면 마지막 간격을 반복한다."""
        index = min(max(attempt, 1), len(self.retry_delays)) - 1
        return self.retry_delays[index]


@dataclass(frozen=True)
class OutboxMessage:
    """적재할 메시지.

    `recipient`는 한도·공정성의 단위인 앱 정의 키(예 `chat:-100…`, `user:<uuid>`).
    `payload`에 봇 토큰·비밀값을 넣지 않는다(전송 시점에 해석한다).
    """

    channel: str
    recipient: str
    category: str
    payload: Mapping[str, Any]
    dedupe_key: str | None = None
    not_before: datetime | None = None
    expires_at: datetime | None = None

    def __post_init__(self) -> None:
        if not _CHANNEL.match(self.channel):
            raise ValueError("채널 이름은 소문자 식별자여야 합니다.")
        if not self.recipient or len(self.recipient) > _MAX_RECIPIENT:
            raise ValueError(f"수신자 키는 1~{_MAX_RECIPIENT}자여야 합니다.")
        if not _CATEGORY.match(self.category):
            raise ValueError("분류 이름 형식이 올바르지 않습니다.")
        if self.dedupe_key is not None and not 1 <= len(self.dedupe_key) <= _MAX_DEDUPE:
            raise ValueError(f"중복 방지 키는 1~{_MAX_DEDUPE}자여야 합니다.")
        for value in (self.not_before, self.expires_at):
            if value is not None and value.tzinfo is None:
                raise ValueError("시각은 timezone을 포함해야 합니다.")
        if (
            self.not_before is not None
            and self.expires_at is not None
            and self.expires_at <= self.not_before
        ):
            raise ValueError("만료 시각은 전송 가능 시각 뒤여야 합니다.")


@dataclass(frozen=True)
class ClaimedMessage:
    id: uuid.UUID
    channel: str
    recipient: str
    category: str
    payload: dict[str, Any]
    attempt: int
    lease_id: uuid.UUID
    seq: int = 0


@dataclass(frozen=True)
class SendOutcome:
    """한 번의 전송 결과.

    - 성공: `SendOutcome()`
    - 보낼 대상 없음(연결 해제·동의 철회 등, 재시도 무의미): `skipped=True`, 코드 선택
    - 실패: `error_code` 필수. `permanent=True`면 재시도하지 않는다. `retry_after`(초)는
      공급자가 알려 준 최소 대기이며 정책 간격보다 길 때만 쓴다.
    """

    error_code: str | None = None
    retry_after: float | None = None
    permanent: bool = False
    skipped: bool = False

    def __post_init__(self) -> None:
        if self.error_code is not None and not _ERROR_CODE.match(self.error_code):
            raise ValueError("전송 실패 코드는 제한된 코드만 저장할 수 있습니다.")
        if self.skipped and self.permanent:
            raise ValueError("건너뜀과 영구 실패는 함께 쓸 수 없습니다.")
        if not self.skipped and self.error_code is None and (self.permanent or self.retry_after):
            raise ValueError("성공 결과에는 재시도 정보를 줄 수 없습니다.")
        if self.retry_after is not None and (
            not math.isfinite(self.retry_after) or self.retry_after < 0
        ):
            raise ValueError("retry_after는 0 이상의 유한한 초여야 합니다.")


@dataclass(frozen=True)
class OutboxBatchResult:
    claimed: int = 0
    sent: int = 0
    skipped: int = 0
    retried: int = 0
    failed: int = 0
    stale: int = 0
    released: int = 0


def _check_roles(cfg: LedgerConfig) -> None:
    if set(cfg.runtime_roles) & set(cfg.maintenance_roles):
        raise ValueError("outbox runtime 역할과 정비 역할은 달라야 합니다.")


def outbox_upgrade_sql(cfg: LedgerConfig) -> list[str]:
    """앱 migration 소유자로 실행할 PostgreSQL 18 SQL을 반환한다."""
    _check_roles(cfg)
    s, table = cfg.schema, cfg.q(OUTBOX_TABLE)
    statuses = ", ".join(f"'{status}'" for status in OUTBOX_STATUSES)
    statements = [
        f"""CREATE TABLE {table} (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  seq bigint GENERATED ALWAYS AS IDENTITY,
  channel text NOT NULL CHECK (channel ~ '^[a-z][a-z0-9_]{{0,31}}$'),
  recipient text NOT NULL CHECK (char_length(recipient) BETWEEN 1 AND {_MAX_RECIPIENT}),
  category text NOT NULL CHECK (category ~ '^[a-z][a-z0-9_.:-]{{0,63}}$'),
  dedupe_key text CHECK (char_length(dedupe_key) BETWEEN 1 AND {_MAX_DEDUPE}),
  payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ({statuses})),
  attempts integer NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND {_MAX_ATTEMPTS_CAP}),
  error_code text CHECK (error_code ~ '^[A-Z][A-Z0-9_]{{0,63}}$'),
  scheduled_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz,
  lease_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  sent_at timestamptz,
  finished_at timestamptz,
  payload_purged_at timestamptz,
  CHECK ((status = 'pending') = (finished_at IS NULL)),
  CHECK (lease_id IS NULL OR status = 'pending'),
  CHECK ((status = 'sent') = (sent_at IS NOT NULL)),
  CHECK (payload_purged_at IS NULL OR status <> 'pending')
)""",
        f"CREATE UNIQUE INDEX ops_outbox_dedupe_idx ON {table} (channel, dedupe_key)"
        " WHERE dedupe_key IS NOT NULL",
        f"CREATE INDEX ops_outbox_due_idx ON {table} (channel, scheduled_at)"
        " WHERE status = 'pending'",
        f"CREATE INDEX ops_outbox_sent_idx ON {table} (channel, sent_at, recipient)"
        " WHERE status = 'sent'",
        f"CREATE INDEX ops_outbox_unpurged_idx ON {table} (finished_at)"
        " WHERE status <> 'pending' AND payload_purged_at IS NULL",
        f"CREATE INDEX ops_outbox_finished_idx ON {table} (finished_at)"
        " WHERE status <> 'pending'",
        f"REVOKE ALL ON TABLE {table} FROM PUBLIC",
    ]
    for role in cfg.runtime_roles:
        statements += [
            f'GRANT USAGE ON SCHEMA {s} TO "{role}"',
            f'GRANT SELECT, INSERT ON TABLE {table} TO "{role}"',
            "GRANT UPDATE (status, attempts, error_code, scheduled_at, lease_id, sent_at, "
            f'finished_at) ON TABLE {table} TO "{role}"',
        ]
    for role in cfg.maintenance_roles:
        statements += [
            f'GRANT USAGE ON SCHEMA {s} TO "{role}"',
            f'GRANT SELECT, DELETE ON TABLE {table} TO "{role}"',
            f'GRANT UPDATE (payload, payload_purged_at) ON TABLE {table} TO "{role}"',
        ]
    return statements


def outbox_downgrade_sql(cfg: LedgerConfig) -> list[str]:
    return [f"DROP TABLE IF EXISTS {cfg.q(OUTBOX_TABLE)}"]


def alert_budget_index_sql(cfg: LedgerConfig) -> list[str]:
    """`share_alert_budget`를 쓰는 앱이 `ops_alert_delivery`에 더하는 index(선택)."""
    return [
        "CREATE INDEX IF NOT EXISTS ops_alert_delivery_sent_idx ON "
        f"{cfg.q('ops_alert_delivery')} (channel, sent_at) WHERE status = 'sent'"
    ]


async def enqueue(
    conn: AsyncConnection, cfg: LedgerConfig, message: OutboxMessage
) -> uuid.UUID | None:
    """호출자 transaction에 한 행을 넣는다. 같은 `dedupe_key` 행이 남아 있으면 None.

    이미 지난 `expires_at`도 받는다(다음 예약이 `expired`로 닫는다). 호출자 transaction을
    제약 위반으로 깨뜨리지 않는다.
    """
    from sqlalchemy import text

    try:
        body = json.dumps(dict(message.payload), ensure_ascii=False, separators=(",", ":"),
                          allow_nan=False)
    except ValueError as exc:
        raise ValueError("payload는 NaN·무한대가 없는 JSON 객체여야 합니다.") from exc
    if len(body.encode()) > MAX_PAYLOAD_BYTES:
        raise ValueError(f"payload는 {MAX_PAYLOAD_BYTES} bytes 이하여야 합니다.")
    conflict = (
        " ON CONFLICT (channel, dedupe_key) WHERE dedupe_key IS NOT NULL DO NOTHING"
        if message.dedupe_key is not None
        else ""
    )
    result = await conn.execute(
        text(
            f"INSERT INTO {cfg.q(OUTBOX_TABLE)} "
            "(channel, recipient, category, dedupe_key, payload, scheduled_at, expires_at) "
            "VALUES (:channel, :recipient, :category, :dedupe, CAST(:payload AS jsonb), "
            "COALESCE(:not_before, now()), :expires)"
            f"{conflict} RETURNING id"
        ),
        {
            "channel": message.channel,
            "recipient": message.recipient,
            "category": message.category,
            "dedupe": message.dedupe_key,
            "payload": body,
            "not_before": message.not_before,
            "expires": message.expires_at,
        },
    )
    return result.scalar_one_or_none()


def _usage_sql(windows: tuple[RateLimit, ...], prefix: str) -> tuple[str, str, dict[str, float]]:
    """창마다 `sent` 건수 FILTER 열. 살아 있는 lease는 모든 창에 들어간다."""
    params: dict[str, float] = {}
    columns = []
    for index, window in enumerate(windows):
        name = f"{prefix}{index}"
        params[name] = window.window.total_seconds()
        columns.append(
            f"count(*) FILTER (WHERE (status = 'sent' AND sent_at > "
            f"CAST(:ts AS timestamptz) - make_interval(secs => :{name})) "
            "OR (status = 'pending' AND lease_id IS NOT NULL "
            f"AND scheduled_at > CAST(:ts AS timestamptz))) AS {name}"
        )
    widest = max(w.window.total_seconds() for w in windows)
    params[f"{prefix}max"] = widest
    # 창 밖의 끝난 행을 읽지 않는다(ops_outbox_sent_idx·due_idx).
    where = ("((status = 'sent' AND sent_at > CAST(:ts AS timestamptz) - "
             f"make_interval(secs => :{prefix}max)) OR (status = 'pending' "
             "AND lease_id IS NOT NULL AND scheduled_at > CAST(:ts AS timestamptz)))")
    return ", ".join(columns), where, params


async def claim_messages(
    conn: AsyncConnection,
    cfg: LedgerConfig,
    limits: SendLimits,
    *,
    channel: str,
) -> list[ClaimedMessage]:
    """한 채널의 보낼 행을 한도 안에서 예약한다. 호출자는 commit한 뒤 보낸다.

    같은 transaction에서 만료·시도 소진 행을 먼저 닫는다. 돌려준 목록은 적재 순서(`seq`)다.
    """
    from sqlalchemy import text

    if not _CHANNEL.match(channel):
        raise ValueError("채널 이름은 소문자 식별자여야 합니다.")
    if limits.lock_key in (cfg.ledger_key, cfg.bridge_key):
        raise ValueError("lock_key는 원장·브리지 잠금 키와 달라야 합니다.")
    table = cfg.q(OUTBOX_TABLE)
    await conn.execute(
        text("SELECT pg_catalog.pg_advisory_xact_lock(:ns, :key)"),
        {"ns": cfg.namespace_key, "key": limits.lock_key},
    )
    # 잠금을 기다렸을 수 있으므로 시각을 잠금 뒤 한 번 읽어 모든 문장에 같은 값을 쓴다.
    ts = await conn.scalar(text("SELECT clock_timestamp()"))
    await conn.execute(
        text(f"""UPDATE {table} SET
            status = CASE WHEN expires_at IS NOT NULL AND expires_at <= CAST(:ts AS timestamptz)
                          THEN 'expired' ELSE 'failed' END,
            error_code = CASE
              WHEN expires_at IS NOT NULL AND expires_at <= CAST(:ts AS timestamptz) THEN 'EXPIRED'
              WHEN lease_id IS NOT NULL THEN 'DELIVERY_LEASE_EXPIRED'
              ELSE 'ATTEMPTS_EXHAUSTED' END,
            lease_id = NULL, finished_at = CAST(:ts AS timestamptz)
          WHERE channel = :channel AND status = 'pending'
            AND scheduled_at <= CAST(:ts AS timestamptz)
            AND ((expires_at IS NOT NULL AND expires_at <= CAST(:ts AS timestamptz))
                 OR attempts >= :max_attempts)"""),
        {"channel": channel, "max_attempts": limits.max_attempts, "ts": ts},
    )
    budget = limits.batch
    if limits.per_channel:
        columns, where, params = _usage_sql(limits.per_channel, "c")
        used = (await conn.execute(
            text(f"SELECT {columns} FROM {table} WHERE channel = :channel AND {where}"),
            {"channel": channel, "ts": ts, **params},
        )).one()
        alerts = [0] * len(limits.per_channel)
        if limits.share_alert_budget:
            alert_cols = ", ".join(
                "count(*) FILTER (WHERE sent_at > CAST(:ts AS timestamptz) - "
                f"make_interval(secs => :c{i}))"
                for i in range(len(limits.per_channel))
            )
            alerts = list((await conn.execute(
                text(f"SELECT {alert_cols} FROM {cfg.q('ops_alert_delivery')} "
                     "WHERE status = 'sent' AND channel = :channel "
                     "AND sent_at > CAST(:ts AS timestamptz) - make_interval(secs => :cmax)"),
                {"channel": channel, "ts": ts, **params},
            )).one())
        for index, window in enumerate(limits.per_channel):
            budget = min(budget, window.count - int(used[index]) - int(alerts[index]))
    if budget <= 0:
        return []
    if limits.per_recipient:
        columns, where, params = _usage_sql(limits.per_recipient, "r")
        room = " , ".join(
            f"{w.count} - COALESCE(u.r{i}, 0)" for i, w in enumerate(limits.per_recipient)
        )
        cap = f"LEAST({room})" if len(limits.per_recipient) > 1 else room
        used_cte = (f"usage AS (SELECT recipient, {columns} FROM {table} "
                    f"WHERE channel = :channel AND {where} GROUP BY recipient)")
        join = "LEFT JOIN usage AS u ON u.recipient = o.recipient"
    else:
        params, cap = {}, "2147483647"
        used_cte = "usage AS (SELECT NULL::text AS recipient)"
        join = ""
    result = await conn.execute(
        text(f"""WITH {used_cte}, ranked AS (
            SELECT o.id, o.seq, {cap} AS room,
              row_number() OVER (PARTITION BY o.recipient ORDER BY o.seq) AS rank
            FROM {table} AS o {join}
            WHERE o.channel = :channel AND o.status = 'pending'
              AND o.scheduled_at <= CAST(:ts AS timestamptz)
          ), picked AS (
            SELECT id FROM ranked WHERE rank <= room
            ORDER BY rank, seq LIMIT :budget
          )
          UPDATE {table} AS o SET lease_id = gen_random_uuid(), attempts = o.attempts + 1,
            scheduled_at = CAST(:ts AS timestamptz) + make_interval(secs => :lease)
          FROM picked WHERE o.id = picked.id AND o.status = 'pending'
          RETURNING o.id, o.channel, o.recipient, o.category, o.payload, o.attempts,
            o.lease_id, o.seq"""),
        {"channel": channel, "budget": budget, "lease": limits.lease.total_seconds(),
         "ts": ts, **params},
    )
    claimed = [
        ClaimedMessage(
            row.id, row.channel, row.recipient, row.category, dict(row.payload), row.attempts,
            row.lease_id, row.seq,
        )
        for row in result
    ]
    claimed.sort(key=lambda item: item.seq)
    return claimed


async def renew_lease(
    conn: AsyncConnection, cfg: LedgerConfig, limits: SendLimits, message: ClaimedMessage,
    *, waiting: Sequence[ClaimedMessage] = (),
) -> bool:
    """보내기 직전에 lease를 다시 건다. 이미 다른 worker가 가져갔으면 False(보내지 않는다).

    `waiting`(같은 묶음의 아직 보내지 않은 건)의 lease도 함께 늘린다. 그래서 긴 묶음의 뒤
    건이 기다리는 동안 lease가 지나 한도 계산에서 빠지거나 다른 worker에 넘어가지 않는다.
    """
    from sqlalchemy import text

    pairs = [message, *waiting]
    result = await conn.execute(
        text(f"""UPDATE {cfg.q(OUTBOX_TABLE)} AS o
          SET scheduled_at = clock_timestamp() + make_interval(secs => :lease)
          FROM unnest(CAST(:ids AS uuid[]), CAST(:leases AS uuid[])) AS k(id, lease)
          WHERE o.id = k.id AND o.lease_id = k.lease AND o.status = 'pending'
          RETURNING o.id"""),
        {"lease": limits.lease.total_seconds(), "ids": [str(m.id) for m in pairs],
         "leases": [str(m.lease_id) for m in pairs]},
    )
    return message.id in {row.id for row in result}


async def release_claims(
    conn: AsyncConnection, cfg: LedgerConfig, messages: Sequence[ClaimedMessage]
) -> int:
    """보내지 않은 예약을 돌려준다(시도 수 복구, 즉시 다시 예약 가능)."""
    from sqlalchemy import text

    released = 0
    for message in messages:
        result = await conn.execute(
            text(f"""UPDATE {cfg.q(OUTBOX_TABLE)}
              SET lease_id = NULL, attempts = GREATEST(attempts - 1, 0),
                  scheduled_at = clock_timestamp()
              WHERE id = :id AND lease_id = :lease AND status = 'pending'"""),
            {"id": message.id, "lease": message.lease_id},
        )
        released += result.rowcount
    return released


async def finish_message(
    conn: AsyncConnection,
    cfg: LedgerConfig,
    limits: SendLimits,
    message: ClaimedMessage,
    outcome: SendOutcome,
) -> str | None:
    """같은 lease의 결과만 기록한다. 기록한 상태(`sent`·`skipped`·`pending`·`failed`) 또는 None."""
    from sqlalchemy import text

    table = cfg.q(OUTBOX_TABLE)
    if outcome.skipped:
        status, delay = "skipped", None
    elif outcome.error_code is None:
        status, delay = "sent", None
    elif outcome.permanent or message.attempt >= limits.max_attempts:
        status, delay = "failed", None
    else:
        status = "pending"
        delay = float(limits.retry_delay(message.attempt))
        if outcome.retry_after is not None:
            delay = max(delay, min(outcome.retry_after, 7 * 86_400.0))
    result = await conn.execute(
        text(f"""UPDATE {table} SET status = :status, error_code = :code, lease_id = NULL,
            sent_at = CASE WHEN :status = 'sent' THEN clock_timestamp() ELSE NULL END,
            finished_at = CASE WHEN :status = 'pending' THEN NULL ELSE clock_timestamp() END,
            scheduled_at = CASE WHEN :status = 'pending'
              THEN clock_timestamp() + make_interval(secs => CAST(:delay AS double precision))
              ELSE clock_timestamp() END
          WHERE id = :id AND lease_id = :lease AND status = 'pending'"""),
        {
            "status": status,
            "code": outcome.error_code,
            "delay": delay,
            "id": message.id,
            "lease": message.lease_id,
        },
    )
    return status if result.rowcount == 1 else None


OnResult = Callable[["AsyncConnection", ClaimedMessage, SendOutcome, str], Awaitable[None]]


async def process_outbox(
    engine: AsyncEngine,
    cfg: LedgerConfig,
    limits: SendLimits,
    *,
    channel: str,
    send: Callable[[ClaimedMessage], Awaitable[SendOutcome]],
    on_result: OnResult | None = None,
    stopping: Callable[[], bool] | None = None,
) -> OutboxBatchResult:
    """한 바퀴: 예약 commit → 건마다 lease 갱신 → transaction 밖 전송 → 결과 commit.

    - `send`의 예외는 재시도 가능한 `SEND_ERROR`다(시도 상한까지). `SendOutcome`이 아닌 반환만
      영구 실패(`SEND_CONTRACT`)다. 로그에는 예외 이름만 남긴다.
    - `on_result(conn, message, outcome, status)`는 결과를 기록한 같은 transaction의 savepoint에서
      부른다(대상 비활성화 등 앱 후처리). 실패하면 후처리만 되돌리고 결과 기록은 commit한다.
      기록하지 못한 결과(다른 worker가 인수)에는 부르지 않는다.
    - 멈춤 요청·취소 때 시작하지 않은 예약은 시도 수를 되돌려 놓아 준다. 전송 중 취소된 건은
      보냈는지 알 수 없으므로 시도를 쓴 채 lease 만료 뒤 다시 시도한다.
    - 한 건의 결과 기록 실패는 그 건만 `stale`로 세고 다음 건으로 간다(lease 만료 뒤 재시도).
    """
    async with engine.begin() as conn:
        batch = await claim_messages(conn, cfg, limits, channel=channel)
    counts: dict[str | None, int] = {"pending": 0, "sent": 0, "skipped": 0, "failed": 0,
                                     None: 0}
    released = 0
    index = 0
    try:
        while index < len(batch):
            if stopping is not None and stopping():
                break
            message = batch[index]
            async with engine.begin() as conn:
                renewed = await renew_lease(conn, cfg, limits, message,
                                            waiting=batch[index + 1:])
            index += 1
            if not renewed:
                counts[None] += 1
                continue
            try:
                outcome = await send(message)
                if not isinstance(outcome, SendOutcome):
                    logger.warning("outbox 전송 결과 계약 위반 id=%s", message.id)
                    outcome = SendOutcome(error_code="SEND_CONTRACT", permanent=True)
            except Exception as exc:
                logger.warning("outbox 전송 처리 오류 id=%s 오류=%s", message.id,
                               type(exc).__name__)
                outcome = SendOutcome(error_code="SEND_ERROR")
            try:
                async with engine.begin() as conn:
                    status = await finish_message(conn, cfg, limits, message, outcome)
                    if status is not None and on_result is not None:
                        # 후처리 실패가 기록을 되돌려 다시 보내지 않게 savepoint에서 돈다.
                        try:
                            async with conn.begin_nested():
                                await on_result(conn, message, outcome, status)
                        except Exception as exc:
                            logger.warning("outbox 후처리 실패 id=%s 오류=%s", message.id,
                                           type(exc).__name__)
            except Exception as exc:
                logger.warning("outbox 결과 기록 실패 id=%s 오류=%s", message.id,
                               type(exc).__name__)
                status = None
            counts[status] += 1
    finally:
        rest = batch[index:]
        if rest:
            released = await asyncio.shield(_release(engine, cfg, rest))
    return OutboxBatchResult(
        claimed=len(batch),
        sent=counts["sent"],
        skipped=counts["skipped"],
        retried=counts["pending"],
        failed=counts["failed"],
        stale=counts[None],
        released=released,
    )


async def _release(engine: AsyncEngine, cfg: LedgerConfig,
                   messages: Sequence[ClaimedMessage]) -> int:
    try:
        async with engine.begin() as conn:
            return await release_claims(conn, cfg, messages)
    except Exception as exc:
        logger.warning("outbox 예약 반환 실패 오류=%s", type(exc).__name__)
        return 0


async def purge_outbox(
    engine: AsyncEngine,
    cfg: LedgerConfig,
    *,
    payload_keep: timedelta,
    row_keep: timedelta,
    batch: int = 500,
    max_batches: int = 20,
) -> tuple[int, int]:
    """끝난 행의 payload를 먼저 비우고(중복 방지 키·상태는 남김), 더 오래된 행을 지운다.

    정비 역할로 실행한다. 짧은 transaction을 batch 단위로 반복한다. (비운 행 수, 지운 행 수).
    행을 지우면 그 `dedupe_key`의 중복 방지도 끝난다.
    """
    from sqlalchemy import text

    if payload_keep < timedelta(0) or row_keep < payload_keep:
        raise ValueError("보존 기간은 0 이상이고 행 보존은 payload 보존보다 길어야 합니다.")
    if type(batch) is not int or not 1 <= batch <= 10_000:
        raise ValueError("batch는 1~10000이어야 합니다.")
    if type(max_batches) is not int or max_batches < 1:
        raise ValueError("max_batches는 1 이상이어야 합니다.")
    table = cfg.q(OUTBOX_TABLE)
    totals = [0, 0]
    statements = (
        f"""UPDATE {table} SET payload = '{{}}'::jsonb, payload_purged_at = now()
          WHERE id IN (SELECT id FROM {table}
            WHERE status <> 'pending' AND payload_purged_at IS NULL
              AND finished_at < now() - make_interval(secs => :keep)
            ORDER BY finished_at LIMIT :batch FOR UPDATE SKIP LOCKED)""",
        f"""DELETE FROM {table} WHERE id IN (SELECT id FROM {table}
            WHERE status <> 'pending' AND finished_at < now() - make_interval(secs => :keep)
            ORDER BY finished_at LIMIT :batch FOR UPDATE SKIP LOCKED)""",
    )
    for index, (sql, keep) in enumerate(zip(statements, (payload_keep, row_keep), strict=True)):
        for _ in range(max_batches):
            async with engine.begin() as conn:
                result = await conn.execute(
                    text(sql), {"keep": keep.total_seconds(), "batch": batch}
                )
            totals[index] += result.rowcount
            if result.rowcount < batch:
                break
    return totals[0], totals[1]


# --- Telegram 전송기 -----------------------------------------------------------------------

_TELEGRAM_PERMANENT = {400: "TELEGRAM_BAD_REQUEST", 401: "TELEGRAM_UNAUTHORIZED",
                       403: "TELEGRAM_FORBIDDEN", 404: "TELEGRAM_NOT_FOUND"}


async def telegram_send_message(
    client: httpx.AsyncClient,
    *,
    bot_key: str,
    chat_id: str,
    text: str,
    thread_id: int | None = None,
    timeout: float = 8.0,
    max_response_bytes: int = 16_384,
    api_base: str = "https://api.telegram.org",
) -> SendOutcome:
    """`sendMessage` 한 번. 429는 `parameters.retry_after`를 읽고, 4xx 거부는 영구 실패로 본다.

    `alert_delivery.telegram_request`와 같은 경계(hook 없는 client, redirect 거부, 응답 상한,
    봇 경로 로그 가림)를 쓰고 응답 본문은 저장하지 않는다.
    """
    import httpx

    from ..http import bounded_request
    from .alert_delivery import _TELEGRAM_PATH_FILTER, telegram_api_base

    try:
        api_base = telegram_api_base(api_base)
    except ValueError:
        return SendOutcome(error_code="TELEGRAM_BAD_API_BASE", permanent=True)
    if not _BOT_TOKEN.match(bot_key):
        return SendOutcome(error_code="TELEGRAM_BAD_TOKEN", permanent=True)
    if any(client.event_hooks.get(name) for name in ("request", "response")):
        return SendOutcome(error_code="TELEGRAM_CLIENT_HOOKS", permanent=True)
    logging.getLogger("httpx").addFilter(_TELEGRAM_PATH_FILTER)
    payload: dict[str, Any] = {"chat_id": chat_id, "text": text,
                               "disable_web_page_preview": True}
    if thread_id is not None:
        payload["message_thread_id"] = thread_id
    try:
        response = await bounded_request(
            client, "POST", f"{api_base}/bot{bot_key}/sendMessage", json=payload,
            max_response_bytes=max_response_bytes, total_timeout_seconds=timeout,
            follow_redirects=False,
        )
    except (httpx.HTTPError, TimeoutError, ValueError):
        return SendOutcome(error_code="TELEGRAM_NETWORK")
    status = response.status_code
    if status == 429:
        retry_after: float | None = None
        try:
            parameters = response.json().get("parameters") or {}
            value = parameters.get("retry_after")
            if type(value) is int and 0 < value <= 86_400:
                retry_after = float(value)
        except (ValueError, AttributeError):
            pass
        return SendOutcome(error_code="TELEGRAM_RATE_LIMITED", retry_after=retry_after)
    if status in _TELEGRAM_PERMANENT:
        return SendOutcome(error_code=_TELEGRAM_PERMANENT[status], permanent=True)
    if status != 200:
        return SendOutcome(error_code=f"TELEGRAM_HTTP_{status}"[:64])
    try:
        result = response.json()
    except ValueError:
        return SendOutcome(error_code="TELEGRAM_BAD_RESPONSE")
    if not isinstance(result, dict) or result.get("ok") is not True:
        return SendOutcome(error_code="TELEGRAM_REJECTED", permanent=True)
    return SendOutcome()


@dataclass(frozen=True)
class TelegramDestination:
    """전송 대상. 토큰은 repr에 나오지 않는다. 본문은 Telegram 한도(1~4096자)를 지켜야 한다."""

    bot_key: str = field(repr=False)
    chat_id: str
    text: str
    thread_id: int | None = None

    def __post_init__(self) -> None:
        if not _BOT_TOKEN.match(self.bot_key):
            raise ValueError("Telegram 봇 키 형식이 올바르지 않습니다.")
        if not 1 <= len(self.text) <= 4096:
            raise ValueError("Telegram 메시지는 1~4096자여야 합니다.")


class TelegramOutboxSender:
    """`resolve`가 메시지를 전송 대상으로 바꾼다. 자체 Bot API 서버·relay는 `api_base`로 준다.

    `resolve`는 `TelegramDestination`(보냄), `SendOutcome`(보내지 않고 그 결과로 기록 — 예
    `SendOutcome(skipped=True, error_code="SCHEDULE_EXPIRED")`), None(대상 없음 건너뜀) 중
    하나를 돌려준다.
    """

    def __init__(
        self,
        client: httpx.AsyncClient,
        resolve: Callable[[ClaimedMessage],
                          Awaitable[TelegramDestination | SendOutcome | None]],
        *,
        timeout: float = 8.0,
        api_base: str = "https://api.telegram.org",
    ) -> None:
        from .alert_delivery import telegram_api_base

        self._client = client
        self._resolve = resolve
        self._timeout = timeout
        self._api_base = telegram_api_base(api_base)

    async def __call__(self, message: ClaimedMessage) -> SendOutcome:
        try:
            destination = await self._resolve(message)
        except ValueError:
            # 잘못된 봇 키·본문 길이 같은 결정적 오류는 다시 시도해도 같다.
            return SendOutcome(error_code="TELEGRAM_BAD_DESTINATION", permanent=True)
        if destination is None:
            return SendOutcome(skipped=True, error_code="NO_DESTINATION")
        if isinstance(destination, SendOutcome):
            return destination
        return await telegram_send_message(
            self._client, bot_key=destination.bot_key, chat_id=destination.chat_id,
            text=destination.text, thread_id=destination.thread_id, timeout=self._timeout,
            api_base=self._api_base,
        )
