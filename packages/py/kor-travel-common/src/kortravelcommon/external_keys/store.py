# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
# Origin: kor-travel-map@125779d15c9a219ce9219f27db602ebe770714bc src/kortravelmap/infra/public_api_keys.py
# Derived-From: create_public_api_key, revoke_public_api_key, list_public_api_keys, _map_public_api_key
# Modified: 2026-12-23 — 표와 번호 열을 인자로 받고 권한, 만료, 호출 한도, 허용한 사이트, 사용량을 더했다.
"""공개 API 키의 표와 SQL(PostgreSQL, SQLAlchemy).

함수는 ``AsyncConnection``이나 ``AsyncSession``을 받고 commit하지 않는다. 앱이 감사 기록과 같은
트랜잭션에서 부른다. 키의 원문은 :class:`IssuedKey`에 한 번만 나온다.

표는 세 개다. 앱이 이미 가진 키 표에 열을 더하고, 나머지 둘을 새로 만든다.

- 키 표: 관리자가 바꾼다. 요청 때문에 쓰이지 않는다.
- ``<키 표>_counters``: 키마다 한 행. 마지막 사용 시각과 지금 창의 호출 수.
- ``<키 표>_usage``: 키, 날짜(KST), 경로마다 한 행. 호출 수와 한도로 막은 수.
"""

from __future__ import annotations

import traceback
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta, timezone
from typing import Any, Final, Protocol
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Column,
    Date,
    DateTime,
    Integer,
    MetaData,
    Table,
    Text,
    Uuid,
    and_,
    delete,
    func,
    literal,
    select,
    update,
)
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import ARRAY, insert
from sqlalchemy.exc import StatementError

from ..callers import PUBLIC_READ, external_scopes
from ..public_api_keys import generate_public_api_key, hash_public_api_key

__all__ = [
    "KST",
    "IssuedKey",
    "PublicApiKeyChange",
    "PublicApiKeyNotEditable",
    "PublicApiKeyRecord",
    "PublicApiKeyTables",
    "UsageRow",
    "issue_public_api_key",
    "list_public_api_keys",
    "normalize_site",
    "public_api_key_downgrade_sql",
    "public_api_key_tables",
    "public_api_key_upgrade_sql",
    "public_api_key_usage",
    "purge_public_api_key_usage",
    "public_api_key_admin_guard_sql",
    "revoke_public_api_key",
    "update_public_api_key",
]

KST: Final = timezone(timedelta(hours=9), "KST")
LABEL_MAX_LENGTH: Final = 80
#: 발급한 뒤에 바꿀 수 있는 것.
EDITABLE: Final = ("per_minute", "per_day", "expires_at", "sites")
_ID_TYPES: Final = {"uuid": Uuid, "integer": Integer, "bigint": BigInteger}
_REQUIRED: Final = (
    "key_hash", "key_hint", "label", "state", "created_at", "created_by", "revoked_at", "revoked_by",
    "scopes", "expires_at", "per_minute", "per_day", "sites",
)


class Executor(Protocol):
    """``AsyncConnection``이나 ``AsyncSession``."""

    async def execute(self, statement: Any, parameters: Any = None, /) -> Any: ...


@dataclass(frozen=True, slots=True)
class PublicApiKeyTables:
    """앱의 표 세 개. ORM 모델이 있는 앱은 ``keys``에 그 모델의 ``__table__``을 준다."""

    keys: Table
    counters: Table
    usage: Table
    id_column: str = "public_api_key_id"

    def __post_init__(self) -> None:
        missing = [name for name in (self.id_column, *_REQUIRED) if name not in self.keys.c]
        if missing:
            raise ValueError(f"키 표에 없는 열: {', '.join(missing)}")

    @property
    def id(self) -> Column[Any]:
        return self.keys.c[self.id_column]

    def key_id(self, value: object) -> UUID | int | None:
        """화면과 API가 쓰는 글자 번호를 열의 형식으로. 형식이 다르면 ``None``."""
        try:
            if isinstance(self.id.type, Uuid):
                return value if isinstance(value, UUID) else UUID(str(value))
            text = str(value)
            number = int(text)
        except ValueError:
            return None
        return number if text == str(number) and 0 < number < 2**31 else None


def public_api_key_tables(
    metadata: MetaData, *, schema: str | None = None, name: str = "public_api_keys",
    id_column: str = "public_api_key_id", id_type: str = "uuid", keys: Table | None = None,
) -> PublicApiKeyTables:
    """표를 선언한다. 만들지는 않는다. migration은 앱이 소유한다(:func:`public_api_key_upgrade_sql`)."""
    kind = _ID_TYPES[id_type]
    stamp = DateTime(timezone=True)
    if keys is None:
        keys = Table(
            name, metadata,
            Column(id_column, kind(), primary_key=True),
            Column("key_hash", Text, nullable=False, unique=True),
            Column("key_hint", Text, nullable=False),
            Column("label", Text),
            Column("state", Text, nullable=False),
            Column("created_at", stamp, nullable=False),
            Column("created_by", Text),
            Column("revoked_at", stamp),
            Column("revoked_by", Text),
            Column("scopes", ARRAY(Text), nullable=False),
            Column("expires_at", stamp),
            Column("per_minute", Integer),
            Column("per_day", Integer),
            Column("sites", ARRAY(Text)),
            schema=schema,
        )
    counters = Table(
        f"{name}_counters", metadata,
        Column("key_id", kind(), primary_key=True, autoincrement=False),
        Column("last_used_at", stamp, nullable=False),
        Column("day", Date, nullable=False),
        Column("day_count", BigInteger, nullable=False),
        Column("minute", stamp, nullable=False),
        Column("minute_count", Integer, nullable=False),
        schema=schema,
    )
    usage = Table(
        f"{name}_usage", metadata,
        Column("key_id", kind(), primary_key=True, autoincrement=False),
        Column("day", Date, primary_key=True),
        Column("operation", Text, primary_key=True),
        Column("requests", BigInteger, nullable=False),
        Column("limited", BigInteger, nullable=False),
        schema=schema,
    )
    return PublicApiKeyTables(keys, counters, usage, id_column)


def public_api_key_upgrade_sql(tables: PublicApiKeyTables) -> list[str]:
    """이미 있는 키 표에 열을 더하고 새 표 두 개를 만드는 SQL. 앱은 결과를 migration에 옮겨 적는다.

    이미 발급한 키는 공개 읽기 권한이고 지금의 조건을 그대로 유지한다.
    옛 이미지가 넣는 행도 같다. 그래서 옛 이미지와 새 이미지를 함께 띄울 수 있다.
    """
    keys, bare = tables.keys.fullname, tables.keys.name
    kind = tables.id.type.compile(dialect=postgresql.dialect()).lower()
    return [
        f"ALTER TABLE {keys}\n"
        f"  ADD COLUMN scopes text[] NOT NULL DEFAULT ARRAY['{PUBLIC_READ}'],\n"
        "  ADD COLUMN expires_at timestamptz,\n"
        "  ADD COLUMN per_minute integer,\n"
        "  ADD COLUMN per_day integer,\n"
        "  ADD COLUMN sites text[],\n"
        f"  ADD CONSTRAINT ck_{bare}_scopes CHECK (\n"
        "    array_to_string(scopes, ',', '') ~ "
        "'^public:[a-z0-9:._-]{1,57}(,public:[a-z0-9:._-]{1,57})*$'),\n"
        # 비어 있으면 제한이 없는 것이고, CHECK는 NULL을 통과시킨다.
        f"  ADD CONSTRAINT ck_{bare}_limits CHECK (per_minute > 0 AND per_day > 0)",
        # 요청이 몰려도 표가 부풀지 않게 HOT 갱신 자리를 남긴다.
        f"CREATE TABLE {tables.counters.fullname} (\n"
        f"  key_id {kind} PRIMARY KEY,\n"
        "  last_used_at timestamptz NOT NULL,\n"
        "  day date NOT NULL,\n"
        "  day_count bigint NOT NULL,\n"
        "  minute timestamptz NOT NULL,\n"
        "  minute_count integer NOT NULL\n"
        ") WITH (fillfactor = 50)",
        f"CREATE TABLE {tables.usage.fullname} (\n"
        f"  key_id {kind} NOT NULL,\n"
        "  day date NOT NULL,\n"
        "  operation text NOT NULL,\n"
        "  requests bigint NOT NULL,\n"
        "  limited bigint NOT NULL,\n"
        "  PRIMARY KEY (key_id, day, operation)\n"
        ") WITH (fillfactor = 80)",
        f"CREATE INDEX {tables.usage.name}_day_idx ON {tables.usage.fullname} (day)",
    ]


def public_api_key_downgrade_sql(tables: PublicApiKeyTables) -> list[str]:
    """되돌리는 SQL. **만료, 한도, 허용한 사이트가 사라지므로** 그런 키가 있으면 멈춘다.

    만료된 키도 폐기해야 한다. 옛 이미지는 만료를 몰라 다시 받는다. 헤더로만 받던 키는 막지 않는다.
    되돌린 뒤에는 이 기능 전에 발급한 키와 같아진다.
    """
    keys, bare = tables.keys.fullname, tables.keys.name
    return [
        "DO $$ BEGIN\n"
        f"  IF EXISTS (SELECT 1 FROM {keys} WHERE state = 'active' AND (expires_at IS NOT NULL\n"
        "      OR per_minute IS NOT NULL OR per_day IS NOT NULL OR cardinality(sites) > 0\n"
        f"      OR scopes <> ARRAY['{PUBLIC_READ}'])) THEN\n"
        "    RAISE EXCEPTION '제한이 있는 키를 먼저 폐기하세요(만료된 키도)';\n"
        "  END IF;\nEND $$",
        f"DROP TABLE {tables.usage.fullname}",
        f"DROP TABLE {tables.counters.fullname}",
        f"ALTER TABLE {keys}\n"
        f"  DROP CONSTRAINT ck_{bare}_limits, DROP CONSTRAINT ck_{bare}_scopes,\n"
        "  DROP COLUMN sites, DROP COLUMN per_day, DROP COLUMN per_minute,\n"
        "  DROP COLUMN expires_at, DROP COLUMN scopes",
    ]


def public_api_key_admin_guard_sql(
    tables: PublicApiKeyTables, *, scope_column: str = "scope", allowed: str = "read"
) -> str:
    """권한 열 하나를 쓰던 앱의 migration 맨 앞에 넣는다. 공개 읽기가 아닌 사용 중인 키가 있으면 멈춘다.

    외부 키는 내부 권한을 가질 수 없으므로 그런 키를 조용히 줄이거나 넓히지 않고 사람에게 알린다.
    """
    if not scope_column.isidentifier() or not allowed.isalnum():
        raise ValueError("열 이름과 허용할 값의 형식이 아닙니다")
    return (
        "DO $$ DECLARE found bigint; BEGIN\n"
        f"  SELECT count(*) INTO found FROM {tables.keys.fullname}\n"
        f"    WHERE state = 'active' AND {scope_column} IS DISTINCT FROM '{allowed}';\n"
        "  IF found > 0 THEN\n"
        "    RAISE EXCEPTION '공개 읽기가 아닌 사용 중인 외부 키가 %개 있습니다. "
        "옮기거나 폐기한 뒤 다시 실행하세요', found;\n"
        "  END IF;\nEND $$"
    )


@dataclass(frozen=True, slots=True)
class PublicApiKeyRecord:
    """관리 화면이 보는 키 하나. 원문과 지문은 없다.

    ``sites``가 ``None``이면 받는 방법에 제한이 없다(이 기능 전에 발급한 키). 빈 목록이면 헤더로만
    받는다. 값이 있으면 그 사이트의 브라우저에서만 받는다.
    """

    id: str
    label: str | None
    key_hint: str
    state: str
    scopes: tuple[str, ...]
    created_at: datetime
    created_by: str | None
    expires_at: datetime | None
    revoked_at: datetime | None
    revoked_by: str | None
    per_minute: int | None
    per_day: int | None
    sites: tuple[str, ...] | None
    last_used_at: datetime | None = None
    today_requests: int = 0
    today_limited: int = 0

    def status(self, now: datetime) -> str:
        """``active``, ``expired``, ``revoked``."""
        if self.state != "active":
            return "revoked"
        return "expired" if self.expires_at is not None and self.expires_at <= now else "active"


@dataclass(frozen=True, slots=True)
class IssuedKey:
    """발급 결과. ``value``가 원문이며 다시 볼 수 없다."""

    value: str = field(repr=False)
    record: PublicApiKeyRecord = field()


class PublicApiKeyNotEditable(ValueError):
    """폐기했거나 만료된 키는 되살리지 않는다. 새로 발급한다."""


@dataclass(frozen=True, slots=True)
class PublicApiKeyChange:
    """바꾸기 전과 후. ``changed``를 감사 기록에 남긴다. 키의 값과 지문은 없다."""

    before: PublicApiKeyRecord
    after: PublicApiKeyRecord

    @property
    def changed(self) -> dict[str, dict[str, Any]]:
        """바뀐 항목만 ``{이름: {"before": …, "after": …}}``. JSON으로 바로 쓸 수 있다."""
        found = {}
        for name in EDITABLE:
            old, new = getattr(self.before, name), getattr(self.after, name)
            if old != new:
                found[name] = {"before": _plain(old), "after": _plain(new)}
        return found


@dataclass(frozen=True, slots=True)
class UsageRow:
    key_id: str
    day: date
    operation: str
    requests: int
    limited: int


def normalize_site(value: str) -> str:
    """``https://example.com``이나 ``http://localhost:3000``. 경로, 와일드카드, 계정은 받지 않는다."""
    problem = ValueError("사이트는 https://example.com처럼 주소의 앞부분만 적습니다")
    if not isinstance(value, str) or not value.isascii() or len(value) > 200 or "*" in value:
        raise problem
    try:
        parts = urlsplit(value.strip())
        port = parts.port
    except ValueError:
        raise problem from None
    if (parts.scheme not in ("http", "https") or not parts.hostname or parts.path not in ("", "/")
            or parts.query or parts.fragment or "@" in parts.netloc or any(c.isspace() for c in parts.netloc)):
        raise problem
    host = f"[{parts.hostname}]" if ":" in parts.hostname else parts.hostname
    default = {"http": 80, "https": 443}[parts.scheme]
    return f"{parts.scheme}://{host}" + ("" if port in (None, default) else f":{port}")


def _limit(value: int | None, name: str) -> int | None:
    if value is not None and (isinstance(value, bool) or not isinstance(value, int) or not 0 < value < 2**31):
        raise ValueError(f"{name}은 1 이상의 정수이거나 없음입니다")
    return value


def _plain(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    return list(value) if isinstance(value, tuple) else value


def _expiry(value: datetime | None, now: datetime) -> datetime | None:
    if value is not None and (value.utcoffset() is None or value <= now):
        raise ValueError("만료일은 시간대가 있는 앞으로의 시각입니다")
    return value


def _record(tables: PublicApiKeyTables, row: Mapping[str, Any]) -> PublicApiKeyRecord:
    sites = row["sites"]
    return PublicApiKeyRecord(
        id=str(row[tables.id_column]), label=row["label"], key_hint=row["key_hint"], state=row["state"],
        scopes=tuple(row["scopes"]), created_at=row["created_at"], created_by=row["created_by"],
        expires_at=row["expires_at"], revoked_at=row["revoked_at"], revoked_by=row["revoked_by"],
        per_minute=row["per_minute"], per_day=row["per_day"], sites=None if sites is None else tuple(sites),
        last_used_at=row.get("last_used_at"), today_requests=int(row.get("today_requests") or 0),
        today_limited=int(row.get("today_limited") or 0),
    )


def _columns(tables: PublicApiKeyTables) -> list[Column[Any]]:
    return [tables.id, *(tables.keys.c[name] for name in _REQUIRED if name != "key_hash")]


async def issue_public_api_key(
    conn: Executor, tables: PublicApiKeyTables, *, label: str, created_by: str | None,
    per_minute: int | None, per_day: int | None, scopes: Iterable[str] = (PUBLIC_READ,),
    expires_at: datetime | None = None, sites: Sequence[str] = (), now: datetime | None = None,
) -> IssuedKey:
    """키를 발급한다. 잘못된 입력은 ``ValueError``(문구에 받은 값은 없다).

    한도는 기본값이 없다. ``None``은 제한 없음이므로 앱이 뜻을 적게 한다. ``sites``를 주면 브라우저용
    키다. 주지 않으면 헤더로만 받는다. DB 오류의 문구에는 키의 지문이 없다.
    """
    moment = now or datetime.now(UTC)
    name = label.strip()
    if not 0 < len(name) <= LABEL_MAX_LENGTH or not name.isprintable():
        raise ValueError(f"이름은 1~{LABEL_MAX_LENGTH}자입니다")
    value = generate_public_api_key()
    values: dict[str, Any] = {
        "key_hash": hash_public_api_key(value), "key_hint": value[-6:], "label": name, "state": "active",
        "created_at": moment, "created_by": created_by, "scopes": sorted(external_scopes(scopes)),
        "expires_at": _expiry(expires_at, moment), "per_minute": _limit(per_minute, "1분 한도"),
        "per_day": _limit(per_day, "하루 한도"), "sites": sorted({normalize_site(site) for site in sites}),
    }
    if isinstance(tables.id.type, Uuid):
        values[tables.id_column] = uuid4()
    refused: str | None = None
    try:
        result = await conn.execute(insert(tables.keys).values(**values).returning(*_columns(tables)))
    except StatementError as exc:
        exc.hide_parameters, exc.params = True, None
        # SQLAlchemy 2.1은 DB의 상세 문구를 이어진 원래 오류에만 남긴다. 로그에 찍힐 전체를 본다.
        if values["key_hash"] not in "".join(traceback.format_exception(exc)):
            raise
        # DB가 넣으려던 행을 문구에 적었다. 원래 오류가 이어지지 않게 except 밖에서 던진다.
        refused = type(exc).__name__
    if refused is not None:
        raise RuntimeError(f"키를 저장하지 못했습니다({refused})")
    return IssuedKey(value, _record(tables, result.mappings().one()))


async def revoke_public_api_key(
    conn: Executor, tables: PublicApiKeyTables, key_id: object, *, revoked_by: str | None,
    now: datetime | None = None,
) -> PublicApiKeyRecord | None:
    """키를 폐기한다. 만료된 키도 폐기할 수 있다. 없거나 이미 폐기했거나 번호 형식이 다르면 ``None``.

    commit한 뒤 ``PublicApiKeys.refresh()``를 부르면 이 프로세스는 바로, 나머지는 몇 초 안에 막는다.
    """
    found = tables.key_id(key_id)
    if found is None:
        return None
    result = await conn.execute(
        update(tables.keys).where(tables.id == found, tables.keys.c.state == "active")
        .values(state="revoked", revoked_at=now or datetime.now(UTC), revoked_by=revoked_by)
        .returning(*_columns(tables))
    )
    row = result.mappings().one_or_none()
    return None if row is None else _record(tables, row)


async def update_public_api_key(
    conn: Executor, tables: PublicApiKeyTables, key_id: object, changes: Mapping[str, Any],
    *, now: datetime | None = None,
) -> PublicApiKeyChange | None:
    """한도, 만료일, 허용한 사이트를 바꾼다. 없는 키면 ``None``.

    ``changes``에는 바꿀 것만 넣는다(:data:`EDITABLE`). 빠진 항목은 그대로 두므로 두 사람이 서로 다른
    항목을 동시에 바꿔도 섞이지 않는다. 폐기했거나 만료된 키는 :class:`PublicApiKeyNotEditable`이다.
    ``sites``는 사이트를 적어 발급한 키만, 하나 이상으로 바꿀 수 있다. 쓰는 곳은 바꾸지 못한다.

    같은 트랜잭션에서 결과의 ``changed``를 감사 기록에 남기고, commit한 뒤 ``PublicApiKeys.refresh()``를
    부른다. 다른 프로세스에는 몇 초 안에 닿는다. 그날 센 호출 수는 그대로다.
    """
    unknown = set(changes) - set(EDITABLE)
    if unknown or not changes:
        raise ValueError("바꿀 수 있는 것은 한도, 만료일, 허용한 사이트입니다")
    values = dict(changes)
    for name, label in (("per_minute", "1분 한도"), ("per_day", "하루 한도")):
        if name in values:
            _limit(values[name], label)
    _expiry(values.get("expires_at"), now or datetime.now(UTC))
    if "sites" in values:
        values["sites"] = sorted({normalize_site(site) for site in values["sites"] or ()})
        if not values["sites"]:
            raise ValueError("허용할 사이트를 하나 이상 적습니다")
    found = tables.key_id(key_id)
    if found is None:
        return None
    row = (await conn.execute(
        select(*_columns(tables)).where(tables.id == found).with_for_update()
    )).mappings().one_or_none()
    if row is None:
        return None
    before = _record(tables, row)
    # 잠금 대기 전에 유효해도 대기 중 기존 기한이나 요청한 새 기한이 지날 수 있다.
    moment = now or datetime.now(UTC)
    if before.status(moment) != "active":
        raise PublicApiKeyNotEditable("폐기했거나 만료된 키는 바꿀 수 없습니다. 새로 발급하세요")
    expiry = _expiry(values.get("expires_at"), moment)
    if "sites" in values and not before.sites:
        raise ValueError("사이트를 적어 발급한 키만 허용할 사이트를 바꿀 수 있습니다")
    # PostgreSQL now()는 트랜잭션 시작 시각이다. 실제 UPDATE 시각에도 양쪽 기한을 확인한다.
    cols = tables.keys.c
    statement = update(tables.keys).where(
        tables.id == found, cols.state == "active",
        cols.expires_at.is_(None) | (cols.expires_at > func.clock_timestamp()),
    )
    if expiry is not None:
        statement = statement.where(literal(expiry) > func.clock_timestamp())
    result = await conn.execute(statement.values(**values).returning(*_columns(tables)))
    updated = result.mappings().one_or_none()
    if updated is None:
        raise PublicApiKeyNotEditable("폐기했거나 만료된 키는 바꿀 수 없습니다. 새로 발급하세요")
    return PublicApiKeyChange(before, _record(tables, updated))


async def list_public_api_keys(
    conn: Executor, tables: PublicApiKeyTables, *, limit: int = 100, now: datetime | None = None,
) -> list[PublicApiKeyRecord]:
    """최근에 만든 순서의 목록. 마지막 사용과 오늘 호출 수는 몇 초 늦을 수 있다."""
    today = (now or datetime.now(UTC)).astimezone(KST).date()
    counters, usage = tables.counters.c, tables.usage.c
    limited = (
        select(func.sum(usage.limited)).where(usage.key_id == tables.id, usage.day == today).scalar_subquery()
    )
    result = await conn.execute(
        select(*_columns(tables), counters.last_used_at, counters.day, counters.day_count,
               limited.label("today_limited"))
        .select_from(tables.keys.outerjoin(tables.counters, counters.key_id == tables.id))
        .order_by(tables.keys.c.created_at.desc(), tables.id.desc()).limit(limit)
    )
    return [
        _record(tables, {**row, "today_requests": row["day_count"] if row["day"] == today else 0})
        for row in result.mappings()
    ]


async def public_api_key_usage(
    conn: Executor, tables: PublicApiKeyTables, *, since: date, key_id: object | None = None,
) -> list[UsageRow]:
    """``since``(KST 날짜)부터의 사용량. 날짜 내림차순, 호출이 많은 순서다."""
    usage = tables.usage.c
    where = [usage.day >= since]
    if key_id is not None:
        found = tables.key_id(key_id)
        if found is None:
            return []
        where.append(usage.key_id == found)
    result = await conn.execute(
        select(tables.usage).where(and_(*where))
        .order_by(usage.day.desc(), usage.requests.desc(), usage.operation, usage.key_id)
    )
    return [UsageRow(str(row["key_id"]), row["day"], row["operation"], int(row["requests"]), int(row["limited"]))
            for row in result.mappings()]


async def purge_public_api_key_usage(conn: Executor, tables: PublicApiKeyTables, *, before: date) -> int:
    """``before``보다 앞선 날의 사용량을 지운다. 앱의 정리 작업이 부른다."""
    result = await conn.execute(delete(tables.usage).where(tables.usage.c.day < before))
    return int(result.rowcount or 0)
