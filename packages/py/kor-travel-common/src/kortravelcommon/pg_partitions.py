# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-weather@b54d053 src/kortravelweather/partitions.py
# Derived-From: partition_name, _kst_midnight, ensure_partitions, _overlapping_upper_bound,
#   existing_partitions, expired_partitions, drop_partitions_before, detach_partition,
#   detached_leftovers, ensure_default_partition, default_partition_floor, add_default_floor,
#   validate_default_floor, drop_unvalidated_floor, ensure_forward_partitions,
#   default_partition_rows, forward_partition_days, oldest_partition_age_days, referenced_tables,
#   set_ddl_timeouts, is_lock_conflict; floor 단계 순서는 같은 커밋의
#   src/kortravelweather/default_partition.py establish_floor
# Modified: 2026-12-17 — 표·열·시각대를 `DailyPartitions`로 주입하고 식별자를 검증한다. 경계는
#   PostgreSQL이 다시 읽은 timestamptz를 UTC 문자열로 받고(DateStyle 무관), 만료는 상한 경계로
#   판정한다. DDL은 부모 스키마에 하고 떨어진 표만 DROP한다.
#   autovacuum 판별·짧은 lock 재시도·FK 떼기 같은 Weather 고유 절차는 옮기지 않았다.
"""PostgreSQL 일별 range 파티션의 생성·보존(DROP)·DEFAULT 파티션 관리(extra `pg`).

왜 파티션인가: 보존 기간을 `DELETE`로 지키면 행마다 tombstone과 WAL을 쓰고 vacuum이 공간을
돌려줄 때까지 기다린다. 파티션 `DROP`은 catalog 변경이라 scan·행 WAL·vacuum이 없고 공간이 바로
돌아온다(Weather: 하루 약 300만 행, 초당 160 random read 디스크에서 밤마다 몇 시간 → ms).

규약:

- 부모 표는 `PARTITION BY RANGE (column)`이고 `column`은 `timestamptz`다. 하루 경계는
  `DailyPartitions.tz`의 자정을 **오프셋을 적은 시각**으로 만든다. 맨 날짜 문자열은 session
  시각대로 해석되어(운영 UTC) 한국 하루가 9시간 어긋난 적이 있다.
- 파티션 이름은 `{parent}_YYYYMMDD`, DEFAULT 파티션은 `{parent}_default`다. 이 모듈은 이름이
  그 모양인 파티션만 만들고 지운다(같은 부모의 다른 파티션은 건드리지 않는다).
- DEFAULT 파티션은 빠진 파티션이 "수집 중단" 대신 "적재됐지만 지우기 어려움"으로 끝나게 하는
  안전망이다. 비어 있어야 정상이고 `default_partition_rows`로 감시한다.
- DEFAULT 하한(floor): DEFAULT가 있는 부모에 파티션을 만들면 PostgreSQL은 새 범위의 행이
  DEFAULT에 없음을 증명해야 하고, 증명할 제약이 없으면 ACCESS EXCLUSIVE 아래 DEFAULT 전체를
  scan한다(36 GB DEFAULT에서 모든 쓰기가 멈췄다). `CHECK (column < floor)`를 검증해 두면 floor
  이후의 날은 catalog만으로 증명된다. floor는 한 번 정하면 옮기지 않는다
  (`add_default_floor` → `validate_default_floor` → `ensure_forward_partitions`).
- 보존: `drop_partitions_before`는 DETACH 뒤 DROP한다. `DETACH ... CONCURRENTLY`는 DEFAULT
  파티션이 있는 표에서 거부되므로(PostgreSQL 14~18) 일반 DETACH(부모 ACCESS EXCLUSIVE, catalog
  변경)를 쓴다. 다른 transaction이 그 사이에 멈추면 떨어진 표가 남는다 — `detached_leftovers`가
  찾는다.

lock 순서·대기는 소비자가 정한다. DDL transaction은 먼저 `set_ddl_timeouts`를 부르고, 부모가 FK로
참조하는 표(`referenced_tables`)를 쓰기 경로와 같은 순서로 먼저 잠근 뒤 부모를 잠근다 — 늦게
잠그면 쓰기 transaction과 lock 순서가 뒤집혀 deadlock이 난다. 이 모듈은 lock 경합에서
물러나는 재시도 루프를 갖지 않는다(`is_lock_conflict`로 판정만 한다).

`connection`은 SQLAlchemy 동기 `Connection`(transaction 안)이다. 비동기 엔진은
`await async_conn.run_sync(ensure_partitions, spec, start=..., end=...)`로 부른다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta, tzinfo
from typing import Any

from sqlalchemy import text

from .pg_errors import original_sqlstate
from .pg_guc import ddl_lock_timeout_ms

__all__ = [
    "DDL_STATEMENT_TIMEOUT",
    "DEFAULT_ROWS_COUNT_CAP",
    "DailyPartitions",
    "PartitionBound",
    "add_default_floor",
    "default_partition_floor",
    "default_partition_is_empty",
    "default_partition_rows",
    "detach_partition",
    "detached_leftovers",
    "drop_detached_partition",
    "drop_partitions_before",
    "drop_unvalidated_floor",
    "ensure_default_partition",
    "ensure_forward_partitions",
    "ensure_partitions",
    "existing_partitions",
    "expired_partitions",
    "floor_constraint_present",
    "forward_partition_days",
    "is_lock_conflict",
    "is_retryable_ddl_error",
    "oldest_partition_age_days",
    "partition_bounds",
    "referenced_tables",
    "set_ddl_timeouts",
    "validate_default_floor",
]

_IDENT = re.compile(r"^[a-z_][a-z0-9_]*$")
_MAX_IDENT = 63  # NAMEDATALEN - 1
_STATEMENT_TIMEOUT = re.compile(r"^[0-9]+(ms|s|min)$")

#: 파티션 DDL 한 문장의 상한. ACCESS EXCLUSIVE 창 안의 문장은 catalog 변경이어야 한다. scan으로
#: 바뀐 문장(floor 누락 등)은 모든 쓰기를 붙잡고 읽는 대신 실패해야 한다.
DDL_STATEMENT_TIMEOUT = "60s"
#: `default_partition_rows`가 세는 상한. 감시가 DEFAULT 전체를 읽지 않게 한다.
DEFAULT_ROWS_COUNT_CAP = 100_000


def _ident(name: str, what: str) -> str:
    if not isinstance(name, str) or not _IDENT.match(name) or len(name) > _MAX_IDENT:
        raise ValueError(f"{what}는 63자 이하 소문자 SQL 식별자여야 합니다: {name!r}")
    return name


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _schema(connection: Any, spec: DailyPartitions) -> str:
    """부모 표의 스키마 이름(`search_path`로 찾은 부모 기준). 부모가 없으면 ValueError."""
    schema = connection.execute(
        text(
            "SELECT n.nspname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE c.oid = to_regclass(:parent)"
        ),
        {"parent": spec.parent},
    ).scalar_one_or_none()
    if schema is None:
        raise ValueError(f"부모 표가 없습니다: {spec.parent!r}")
    return str(schema)


def _fq(schema: str, name: str) -> str:
    """스키마 한정 이름. DDL과 `to_regclass` 인자에 같이 쓴다."""
    return f"{_q(schema)}.{_q(name)}"


#: timestamptz를 session `DateStyle`·`TimeZone`과 무관한 UTC ISO 문자열로.
def _utc_text(expression: str) -> str:
    return f"to_char(({expression}) AT TIME ZONE 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS.US')"


def _parse_utc(value: object) -> datetime | None:
    if value is None:
        return None
    return datetime.fromisoformat(str(value)).replace(tzinfo=UTC)


@dataclass(frozen=True)
class DailyPartitions:
    """일별 파티션 표 하나의 설정.

    `parent`·`column`은 스키마 없는 소문자 식별자다. 부모는 현재 `search_path`로 찾고, 파티션·
    DEFAULT는 **부모와 같은 스키마**에 만들고 찾는다. `tz`는 하루 경계의 시각대로
    `zoneinfo.ZoneInfo`나 `datetime.timezone`만 쓴다(pytz는 거부 — LMT 오프셋). 생성 시 파생
    이름(`_YYYYMMDD`·`_default`·floor 제약)까지 63자 안에 드는지 검사한다.
    """

    parent: str
    column: str
    tz: tzinfo

    def __post_init__(self) -> None:
        _ident(self.parent, "parent")
        _ident(self.column, "column")
        if not isinstance(self.tz, tzinfo):
            raise ValueError("tz는 tzinfo여야 합니다.")
        if hasattr(self.tz, "localize"):
            # pytz 시각대를 생성자에 직접 주면 LMT(+08:28 등) 오프셋이 붙어 경계가 틀어진다.
            raise ValueError("pytz 시각대는 받지 않습니다. zoneinfo.ZoneInfo를 쓰세요.")
        _ident(self.floor_constraint, "floor 제약 이름")
        _ident(f"{self.parent}_00000000", "파티션 이름")

    @property
    def default_partition(self) -> str:
        return f"{self.parent}_default"

    @property
    def floor_constraint(self) -> str:
        return f"{self.parent}_default_{self.column}_floor"

    def partition_name(self, day: date) -> str:
        return f"{self.parent}_{day:%Y%m%d}"

    def day_start(self, day: date) -> datetime:
        """`day`의 시작(`tz` 자정)을 오프셋이 붙은 시각으로."""
        return datetime(day.year, day.month, day.day, tzinfo=self.tz)

    def day_of(self, name: str) -> date | None:
        """`{parent}_YYYYMMDD` 이름의 날짜. 모양이 다르면 None."""
        prefix = f"{self.parent}_"
        suffix = name[len(prefix) :] if name.startswith(prefix) else ""
        if len(suffix) != 8 or not (suffix.isascii() and suffix.isdigit()):
            return None
        try:
            return datetime.strptime(suffix, "%Y%m%d").date()
        except ValueError:
            return None


@dataclass(frozen=True)
class PartitionBound:
    """날짜 파티션 하나. `lower`·`upper`는 aware datetime(`[lower, upper)`)."""

    name: str
    lower: datetime
    upper: datetime


def set_ddl_timeouts(
    connection: Any,
    *,
    lock_timeout_ms: int | None = None,
    statement_timeout: str = DDL_STATEMENT_TIMEOUT,
) -> None:
    """DDL transaction의 lock·문장 상한. `lock_timeout_ms`가 없으면 `pg_guc.ddl_lock_timeout_ms`."""
    if lock_timeout_ms is None:
        lock_timeout_ms = ddl_lock_timeout_ms(connection)
    if type(lock_timeout_ms) is not int or lock_timeout_ms <= 0:
        raise ValueError("lock_timeout_ms는 양의 정수여야 합니다.")
    if not _STATEMENT_TIMEOUT.match(statement_timeout):
        raise ValueError("statement_timeout은 '60s'·'500ms'·'1min' 형식이어야 합니다.")
    connection.execute(text(f"SET LOCAL lock_timeout = '{lock_timeout_ms}ms'"))
    connection.execute(text(f"SET LOCAL statement_timeout = '{statement_timeout}'"))


def is_lock_conflict(exc: BaseException) -> bool:
    """lock 대기 초과(55P03)나 deadlock(40P01): DDL이 경합에 졌고 다시 시도할 수 있다."""
    return original_sqlstate(exc) in {"55P03", "40P01"}


def is_retryable_ddl_error(exc: BaseException) -> bool:
    """`is_lock_conflict` + 같은 파티션을 동시에 만든 경합(42P07 duplicate_table, 23505
    pg_type 이름 중복). `CREATE TABLE IF NOT EXISTS`도 두 transaction이 동시에 같은 이름을 만들면
    늦은 쪽이 이 오류를 받는다. transaction을 rollback하고 다시 부르면 이미 있는 파티션으로 본다.
    """
    return original_sqlstate(exc) in {"55P03", "40P01", "42P07", "23505"}


def ensure_default_partition(connection: Any, spec: DailyPartitions) -> None:
    """DEFAULT 파티션을 부모 스키마에 만든다. 같은 이름의 붙지 않은 표가 있으면 ValueError."""
    schema = _schema(connection, spec)
    connection.execute(
        text(
            f"CREATE TABLE IF NOT EXISTS {_fq(schema, spec.default_partition)} "
            f"PARTITION OF {_fq(schema, spec.parent)} DEFAULT"
        )
    )
    _require_attached(connection, spec, schema, spec.default_partition)


def _require_attached(connection: Any, spec: DailyPartitions, schema: str, name: str) -> None:
    """`CREATE TABLE IF NOT EXISTS`는 같은 이름의 떨어진 표가 있으면 조용히 넘어간다 — 그러면 그
    날 행은 DEFAULT로 간다. 만든 뒤 실제로 부모에 붙었는지 확인한다."""
    attached = connection.execute(
        text(
            "SELECT 1 FROM pg_inherits WHERE inhrelid = to_regclass(:name) "
            "AND inhparent = to_regclass(:parent)"
        ),
        {"name": _fq(schema, name), "parent": _fq(schema, spec.parent)},
    ).first()
    if attached is None:
        raise ValueError(
            f"{name!r}이(가) 이미 있지만 {spec.parent!r}에 붙어 있지 않습니다(떨어진 잔재·수동 표)."
        )


_BOUNDS_SQL = (
    "SELECT c.relname, "
    + _utc_text(
        "substring(pg_get_expr(c.relpartbound, c.oid) from $re$FROM \\('([^']+)'\\)$re$)"
        "::timestamptz"
    )
    + ", "
    + _utc_text(
        "substring(pg_get_expr(c.relpartbound, c.oid) from $re$TO \\('([^']+)'\\)$re$)"
        "::timestamptz"
    )
    + " FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid "
    "WHERE i.inhparent = to_regclass(:parent) "
    # 이름으로 다루는 DDL이 부모 스키마를 쓰므로 다른 스키마에 둔 파티션은 보지 않는다.
    "AND c.relnamespace = (SELECT relnamespace FROM pg_class WHERE oid = to_regclass(:parent))"
)


def partition_bounds(connection: Any, spec: DailyPartitions) -> list[PartitionBound]:
    """범위가 있는 모든 직속 파티션(이름 모양과 무관), `lower` 순.

    경계는 PostgreSQL이 자기 출력 문자열을 다시 `timestamptz`로 읽고 UTC 문자열로 내보낸 값이라
    session 시각대·`DateStyle`·드라이버와 무관하다. DEFAULT·MINVALUE/MAXVALUE 경계는 건너뛴다.
    """
    rows = connection.execute(text(_BOUNDS_SQL), {"parent": spec.parent}).all()
    bounds = [
        PartitionBound(str(name), lower, upper)
        for name, lower, upper in (
            (name, _parse_utc(lower), _parse_utc(upper)) for name, lower, upper in rows
        )
        if lower is not None and upper is not None
    ]
    return sorted(bounds, key=lambda bound: (bound.lower, bound.name))


def existing_partitions(connection: Any, spec: DailyPartitions) -> list[tuple[str, date | None]]:
    """`(이름, 덮는 첫 날)` 목록, 오래된 순. 첫 날은 `lower`를 `tz`로 바꾼 날짜다.

    DEFAULT 등 경계가 없는 파티션은 `None`으로 맨 뒤에 온다.
    """
    rows = connection.execute(text(_BOUNDS_SQL), {"parent": spec.parent}).all()
    parsed: list[tuple[str, date | None]] = []
    for name, lower_text, _ in rows:
        lower = _parse_utc(lower_text)
        parsed.append((str(name), None if lower is None else lower.astimezone(spec.tz).date()))
    parsed.sort(key=lambda item: (item[1] is None, item[1] or date.min, item[0]))
    return parsed


def _overlapping_upper(
    bounds: list[tuple[datetime, datetime]], *, lower: datetime, upper: datetime
) -> datetime | None:
    """후보 `[lower, upper)`와 실제로 겹치는 기존 파티션의 상한 중 최댓값."""
    overlapping = [
        existing_upper
        for existing_lower, existing_upper in bounds
        if existing_lower < upper and existing_upper > lower
    ]
    return max(overlapping) if overlapping else None


def ensure_partitions(
    connection: Any, spec: DailyPartitions, *, start: date, end: date
) -> list[str]:
    """`[start, end]`(양끝 포함) 날짜 파티션을 만든다(있으면 둔다). 있거나 만든 이름을 돌려준다.

    `CREATE TABLE IF NOT EXISTS`는 같은 이름이 있으면 경계가 달라도 조용히 넘어간다. 새 날의 하한이
    기존 파티션과 겹치면(경계 규칙을 바꾼 직후 등) 그 상한으로 당겨 겹침 오류로 전체가 실패하지
    않게 한다 — 겹침은 실제 범위 교차만 본다(무관한 시기의 파티션이 다른 날을 부풀리지 않는다).
    상한까지 이미 기존 파티션이 덮는 날은 만들지 않고 목록에서도 뺀다. 같은 이름의 떨어진 표가
    있으면(`detached_leftovers`) 조용히 넘어가지 않고 ValueError다 — 그대로 두면 그 날 행이
    DEFAULT로 간다. 동시에 두 곳에서 부르면 늦은 쪽이 42P07/23505를 받는다
    (`is_retryable_ddl_error`).
    """
    if end < start:
        raise ValueError("end는 start 이후여야 합니다.")
    schema = _schema(connection, spec)
    bounds = partition_bounds(connection, spec)
    existing = {bound.name for bound in bounds}
    ranges = [(bound.lower, bound.upper) for bound in bounds]
    names: list[str] = []
    day = start
    while day <= end:
        name = spec.partition_name(day)
        if name in existing:
            names.append(name)
        else:
            lower = spec.day_start(day)
            upper = spec.day_start(day + timedelta(days=1))
            clamp = _overlapping_upper(ranges, lower=lower, upper=upper)
            if clamp is not None and clamp > lower:
                lower = clamp
            if lower < upper:
                connection.execute(
                    text(
                        f"CREATE TABLE IF NOT EXISTS {_fq(schema, name)} "
                        f"PARTITION OF {_fq(schema, spec.parent)} "
                        f"FOR VALUES FROM ('{lower.isoformat()}') TO ('{upper.isoformat()}')"
                    )
                )
                _require_attached(connection, spec, schema, name)
                ranges.append((lower, upper))
                names.append(name)
        day += timedelta(days=1)
    return names


def expired_partitions(
    connection: Any, spec: DailyPartitions, cutoff: date
) -> list[tuple[str, date]]:
    """이름이 `{parent}_YYYYMMDD`이고 범위 전체가 `cutoff` 하루 시작 전에 끝나는 파티션, 오래된 순.

    `cutoff`가 든 날은 통째로 남는다.
    """
    limit = spec.day_start(cutoff)
    expired: list[tuple[str, date]] = []
    for bound in partition_bounds(connection, spec):
        day = spec.day_of(bound.name)
        if day is not None and bound.upper <= limit:
            expired.append((bound.name, day))
    return expired


def detach_partition(connection: Any, spec: DailyPartitions, name: str) -> None:
    """날짜 파티션 하나를 일반 DETACH한다(부모 ACCESS EXCLUSIVE, catalog 변경)."""
    if spec.day_of(_ident(name, "파티션 이름")) is None:
        raise ValueError(f"날짜 파티션 이름이 아닙니다: {name!r}")
    schema = _schema(connection, spec)
    connection.execute(
        text(f"ALTER TABLE {_fq(schema, spec.parent)} DETACH PARTITION {_fq(schema, name)}")
    )


def drop_detached_partition(connection: Any, spec: DailyPartitions, name: str) -> None:
    """떨어진 날짜 표를 DROP한다.

    `DROP TABLE`은 어느 부모에 붙은 파티션이든 그대로 지운다. 그래서 부모 스키마에 있는 **보통 표**
    (`relkind='r'`)이고 **어떤 부모에도 붙지 않은**(`relispartition=false`) 것만 지운다 — 다른
    부모의 같은 모양 이름 파티션, 아직 붙은 파티션, 분할 표·뷰는 ValueError다.
    없으면 아무것도 안 한다.
    """
    if spec.day_of(_ident(name, "파티션 이름")) is None:
        raise ValueError(f"날짜 파티션 이름이 아닙니다: {name!r}")
    schema = _schema(connection, spec)
    row = connection.execute(
        text(
            "SELECT c.relkind = 'r' AND NOT c.relispartition FROM pg_class c "
            "JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = :schema AND c.relname = :name"
        ),
        {"schema": schema, "name": name},
    ).first()
    if row is None:
        return
    if not row[0]:
        raise ValueError(f"떨어진 보통 표가 아닙니다(붙은 파티션이거나 다른 종류): {name!r}")
    connection.execute(text(f"DROP TABLE {_fq(schema, name)}"))


def drop_partitions_before(connection: Any, spec: DailyPartitions, cutoff: date) -> list[str]:
    """`expired_partitions`를 차례로 DETACH 뒤 DROP하고 그 이름을 돌려준다.

    한 transaction 안에서 돈다. 부모 ACCESS EXCLUSIVE 창을 파티션 하나로 줄이려면 호출자가
    `expired_partitions`를 읽고 파티션마다 transaction을 나눠 `detach_partition` →
    `drop_detached_partition`을 부른다. FK로 이 부모를 참조하는 표가 그 파티션 행을 가리키면
    DETACH가 거부된다 — 원하는 동작이다(가리키는 행 밑에서 사실이 사라지지 않는다).

    **lock 주의**: DETACH는 부모 ACCESS EXCLUSIVE를, 이어지는 DROP은 FK가 가리키는 표
    (`referenced_tables`)마다 ACCESS EXCLUSIVE를 문장 도중에 잡는다(FK trigger 제거). 이 함수는
    lock 순서를 정하지 않는다 — 쓰기 transaction이 참조 표 → 부모 순서로 잠그는 동안 이 함수를
    그대로 부르면 deadlock(40P01)이 난다. FK가 있는 표는 호출자가 먼저 `set_ddl_timeouts`를 걸고
    `referenced_tables`를 쓰기 경로 순서로 `LOCK TABLE`한 뒤 부모를 잠그고 부른다.
    """
    dropped: list[str] = []
    for name, _ in expired_partitions(connection, spec, cutoff):
        detach_partition(connection, spec, name)
        drop_detached_partition(connection, spec, name)
        dropped.append(name)
    return dropped


def detached_leftovers(connection: Any, spec: DailyPartitions) -> list[tuple[str, date]]:
    """부모와 같은 스키마에서 어떤 부모에도 붙지 않은 `{parent}_YYYYMMDD` 보통 표.

    DETACH와 DROP 사이에 멈춘 보존 실행의 잔재를 찾는 용도다. 이름 모양만 보므로 사람이 같은
    모양 이름으로 만든 백업 표도 여기 걸린다 — 그런 표를 지우기 전에 확인하고, 백업은 다른 이름을
    쓴다. `oldest_partition_age_days`도 이 목록을 센다.
    """
    rows = connection.execute(
        text(
            "SELECT c.relname FROM pg_class c "
            "WHERE c.relkind = 'r' AND NOT c.relispartition "
            "AND c.relnamespace = "
            "  (SELECT relnamespace FROM pg_class WHERE oid = to_regclass(:parent)) "
            "AND c.relname ~ :pattern ORDER BY 1"
        ),
        {"pattern": f"^{spec.parent}_[0-9]{{8}}$", "parent": spec.parent},
    ).scalars().all()
    leftovers: list[tuple[str, date]] = []
    for name in rows:
        day = spec.day_of(str(name))
        if day is not None:
            leftovers.append((str(name), day))
    return leftovers


def referenced_tables(
    connection: Any, spec: DailyPartitions, *, order: tuple[str, ...] = ()
) -> list[str]:
    """부모 표 자신의 FK가 가리키는 표. `order`에 적은 표가 그 순서로 먼저, 나머지는 이름 순.

    파티션 CREATE·DETACH는 이 표들에 SHARE ROW EXCLUSIVE를, 떨어진 파티션 DROP은 ACCESS
    EXCLUSIVE를 문장 도중에 잡는다(FK trigger 복제·제거). 쓰기 경로가 잠그는 순서(`order`)로
    먼저 잠가 두어야 deadlock이 나지 않는다.
    """
    tables = connection.execute(
        text(
            "SELECT DISTINCT confrelid::regclass::text FROM pg_constraint "
            "WHERE contype = 'f' AND conrelid = to_regclass(:t) AND conparentid = 0"
        ),
        {"t": spec.parent},
    ).scalars().all()
    rank = {name: index for index, name in enumerate(order)}
    return sorted(
        (str(table) for table in tables if table != spec.parent),
        key=lambda table: (rank.get(table, len(rank)), table),
    )


def floor_constraint_present(connection: Any, spec: DailyPartitions) -> bool:
    """DEFAULT에 floor 제약이 있는가(검증 여부 무관)."""
    return _floor_row(connection, spec) is not None


def _default_fq(connection: Any, spec: DailyPartitions) -> str:
    return _fq(_schema(connection, spec), spec.default_partition)


def _floor_row(connection: Any, spec: DailyPartitions) -> tuple[bool, datetime | None] | None:
    row = connection.execute(
        text(
            "SELECT c.convalidated, "
            + _utc_text(
                "substring(pg_get_constraintdef(c.oid) from $re$'([^']+)'$re$)::timestamptz"
            )
            + " FROM pg_constraint c "
            "WHERE c.conrelid = to_regclass(:table) AND c.conname = :name"
        ),
        {"table": _default_fq(connection, spec), "name": spec.floor_constraint},
    ).first()
    return None if row is None else (bool(row[0]), _parse_utc(row[1]))


def default_partition_floor(connection: Any, spec: DailyPartitions) -> datetime | None:
    """검증된 DEFAULT floor 시각. 없거나 `NOT VALID`로 아직 검증 전이면 None(planner에게 무효)."""
    row = _floor_row(connection, spec)
    if row is None or not row[0]:
        return None
    return row[1]


def add_default_floor(connection: Any, spec: DailyPartitions, floor: datetime) -> bool:
    """DEFAULT에 `CHECK (column < floor) NOT VALID`를 더한다. 이미 있으면(검증 무관) False.

    `NOT VALID`라 catalog 변경이다(새 행부터 검사, 기존 행은 읽지 않음). 그 순간에도 DEFAULT의
    ACCESS EXCLUSIVE가 든다. floor는 옮기지 않는다 — 있는 제약은 그대로 둔다.
    """
    if not isinstance(floor, datetime) or floor.utcoffset() is None:
        raise ValueError("floor는 시각대가 있는 datetime이어야 합니다.")
    if floor_constraint_present(connection, spec):
        return False
    connection.execute(
        text(
            f"ALTER TABLE {_default_fq(connection, spec)} ADD CONSTRAINT "
            f"{_q(spec.floor_constraint)} CHECK ({_q(spec.column)} < '{floor.isoformat()}') "
            "NOT VALID"
        )
    )
    return True


def validate_default_floor(connection: Any, spec: DailyPartitions) -> None:
    """floor를 기존 DEFAULT 행 전체로 증명한다(SHARE UPDATE EXCLUSIVE — 쓰기·읽기는 계속된다)."""
    connection.execute(
        text(
            f"ALTER TABLE {_default_fq(connection, spec)} "
            f"VALIDATE CONSTRAINT {_q(spec.floor_constraint)}"
        )
    )


def drop_unvalidated_floor(connection: Any, spec: DailyPartitions) -> bool:
    """검증되지 않은 floor를 지운다. 지웠으면 True.

    검증 전 floor는 floor 이후 새 DEFAULT 행을 거부하면서도 planner에게 아무것도 증명하지 못해,
    그 날들의 파티션을 scan 없이 만들 수 없다. 진행 중 단계가 아니면 해로운 잔재다.
    """
    row = _floor_row(connection, spec)
    if row is None or row[0]:
        return False
    connection.execute(
        text(
            f"ALTER TABLE {_default_fq(connection, spec)} "
            f"DROP CONSTRAINT {_q(spec.floor_constraint)}"
        )
    )
    return True


def ensure_forward_partitions(
    connection: Any, spec: DailyPartitions, *, floor: datetime, start: date, end: date
) -> list[str]:
    """`[start, end]` 중 하루 시작이 floor 이후이고 아직 없는 날의 파티션만 만든다(만든 이름).

    floor가 DEFAULT에 없음을 증명하는 날만 건드리므로 DEFAULT를 scan하지 않는다. floor 전의 날은
    DEFAULT에 남긴다(만들려면 바로 그 scan이 든다).
    """
    existing = {name for name, _ in existing_partitions(connection, spec)}
    created: list[str] = []
    day = start
    while day <= end:
        name = spec.partition_name(day)
        if spec.day_start(day) >= floor and name not in existing:
            created.extend(ensure_partitions(connection, spec, start=day, end=day))
        day += timedelta(days=1)
    return created


def default_partition_is_empty(connection: Any, spec: DailyPartitions) -> bool:
    """DEFAULT가 비었는가. 첫 행에서 멈추므로 큰 DEFAULT에서도 싸다."""
    return not connection.execute(
        text(f"SELECT EXISTS (SELECT 1 FROM ONLY {_default_fq(connection, spec)})")
    ).scalar_one()


def default_partition_rows(
    connection: Any, spec: DailyPartitions, *, cap: int = DEFAULT_ROWS_COUNT_CAP
) -> int:
    """DEFAULT 행 수(최대 `cap`). 감시용 — 0이 아니면 빠진 파티션이나 floor 전 backfill이다."""
    if type(cap) is not int or cap <= 0:
        raise ValueError("cap은 양의 정수여야 합니다.")
    return int(
        connection.execute(
            text(
                f"SELECT count(*) FROM (SELECT 1 FROM ONLY {_default_fq(connection, spec)} "
                f"LIMIT {cap}) capped"
            )
        ).scalar_one()
    )


def _dated_days(connection: Any, spec: DailyPartitions) -> list[date]:
    """이름이 `{parent}_YYYYMMDD`인 붙은 파티션의 날짜(보관용 등 다른 이름 파티션은 뺀다)."""
    return [
        day
        for name, _ in existing_partitions(connection, spec)
        if (day := spec.day_of(name)) is not None
    ]


def forward_partition_days(connection: Any, spec: DailyPartitions, *, today: date) -> int | None:
    """`today`보다 앞서 만들어 둔 날짜 파티션 일수. 0이면 내일 행이 갈 곳이 없다. 없으면 None."""
    days = _dated_days(connection, spec)
    if not days:
        return None
    return (max(days) - today).days


def oldest_partition_age_days(
    connection: Any, spec: DailyPartitions, *, today: date
) -> int | None:
    """가장 오래된 `{parent}_YYYYMMDD` 파티션(떨어진 잔재 포함)의 날부터 `today`까지 일수.

    보존 정체 신호다.
    야간 DROP 직후에는 보존 기간과 같고, 지우지 못한 밤마다 1씩 는다. 없으면 None.
    """
    days = _dated_days(connection, spec)
    days += [day for _, day in detached_leftovers(connection, spec)]
    if not days:
        return None
    return (today - min(days)).days
