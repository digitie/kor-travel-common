# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""수집 실행마다 쓴 자원의 기록과 평소 범위(설계 `docs/architecture/schedule-settings.md` §7).

측정은 코드 위치의 `kortravelcommon.collection_sampler`가 하고, 이 모듈은 앱 DB의 표와 판정을
맡는다. 표는 앱마다 두고 migration은 앱이 소유한다.

값의 뜻
- CPU 시간, 메모리, 디스크 읽기·쓰기: 그 실행의 프로세스와 자식 프로세스만 센 값이다. 메모리는 몇
  초마다 잰 합계의 최댓값이라 짧게 치솟은 것을 놓칠 수 있고, 프로세스끼리 나눠 쓰는
  부분을 겹쳐 센다.
- DB: 이 실행이 연 연결만 센다. 작업 시간은 표본에서 셈한 추정이고, 읽은 양과 변경량은 연결이 끊기기
  직전의 몇 초가 빠질 수 있어 실제보다 작을 수 있다. DB 서버의 CPU는 실행별로 나눌 수 없다.
- 네트워크는 프로세스별로 나눌 수 없어 기록하지 않는다.
"""

from __future__ import annotations

import statistics
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # pragma: no cover
    from sqlalchemy import ColumnElement, Connection, MetaData, Table

__all__ = [
    "SURELY_MEASURED_SECONDS",
    "LoadSample",
    "UsualRange",
    "collection_load_tables",
    "delete_old_loads",
    "keep_watching",
    "measuring_since",
    "recent_loads",
    "recent_loads_by_job",
    "running_loads",
    "save_samples",
    "unusual_fields",
    "usual_range",
]

KEEP_DAYS = 90
KEEP_RUNS_PER_JOB = 2000
"""5분마다 도는 수집은 약 일주일, 매시 도는 수집은 90일 전부가 남는다."""
WATCH_SECONDS = 30
STALE_SECONDS = 60
SURELY_MEASURED_SECONDS = 30
"""이보다 오래 돈 실행에 기록이 없으면 측정이 고장 난 것으로 본다. 5초마다 재고, 표시는 실행이
시작된 뒤 단계의 프로세스가 떠야 남는다. 그래서 몇 초 만에 끝난 실행은 기록이 없는 것이 보통이다."""


@dataclass(frozen=True, slots=True, kw_only=True)
class LoadSample:
    """실행 하나의 지금까지 합계와 마지막 순간 값."""

    run_id: str
    job_name: str
    started_at: datetime
    finished: bool
    samples: int
    cpu_seconds: float
    peak_rss_bytes: int
    read_bytes: int
    write_bytes: int
    db_active_seconds: float
    db_lock_seconds: float
    db_read_bytes: int
    db_wal_bytes: int
    now_cpu_cores: float
    now_rss_bytes: int
    now_read_per_second: float
    now_write_per_second: float
    now_db_sessions: int
    now_db_active: int
    now_db_waiting: int


def collection_load_tables(
    metadata: MetaData, name: str = "collection_run_load", *, schema: str | None = None
) -> tuple[Table, Table]:
    """(실행별 기록, 실시간 화면을 보는 중인지) 두 표의 선언."""
    from sqlalchemy import (
        BigInteger,
        Boolean,
        CheckConstraint,
        Column,
        DateTime,
        Double,
        Index,
        Integer,
        SmallInteger,
        String,
        Table,
    )

    prefix = "" if schema is None else f"{schema}."
    watch_name = f"{name}_watch"
    if prefix + name in metadata.tables:
        return metadata.tables[prefix + name], metadata.tables[prefix + watch_name]
    instant = DateTime(timezone=True)
    loads = Table(
        name,
        metadata,
        Column("run_id", String(36), primary_key=True),
        Column("job_name", String(200), nullable=False),
        Column("started_at", instant, nullable=False),
        Column("sampled_at", instant, nullable=False),
        Column("finished", Boolean, nullable=False),
        Column("samples", Integer, nullable=False),
        Column("cpu_seconds", Double, nullable=False),
        Column("peak_rss_bytes", BigInteger, nullable=False),
        Column("read_bytes", BigInteger, nullable=False),
        Column("write_bytes", BigInteger, nullable=False),
        Column("db_active_seconds", Double, nullable=False),
        Column("db_lock_seconds", Double, nullable=False),
        Column("db_read_bytes", BigInteger, nullable=False),
        Column("db_wal_bytes", BigInteger, nullable=False),
        Column("now_cpu_cores", Double, nullable=False),
        Column("now_rss_bytes", BigInteger, nullable=False),
        Column("now_read_per_second", Double, nullable=False),
        Column("now_write_per_second", Double, nullable=False),
        Column("now_db_sessions", Integer, nullable=False),
        Column("now_db_active", Integer, nullable=False),
        Column("now_db_waiting", Integer, nullable=False),
        Index(f"{name}_job_idx", "job_name", "started_at"),
        Index(f"{name}_started_idx", "started_at"),
        schema=schema,
    )
    watch = Table(
        watch_name,
        metadata,
        Column("id", SmallInteger, primary_key=True, autoincrement=False),
        Column("until", instant, nullable=False),
        CheckConstraint("id = 1", name=f"{watch_name}_one_row_check"),
        schema=schema,
    )
    return loads, watch


def save_samples(
    conn: Connection, tables: tuple[Table, Table], samples: Sequence[LoadSample]
) -> bool:
    """표본을 저장하고 지금 실시간 화면을 보는 사람이 있는지 돌려준다."""
    from sqlalchemy import func, select
    from sqlalchemy.dialects.postgresql import insert

    loads, watch = tables
    for sample in samples:
        values = asdict(sample) | {"sampled_at": func.now()}
        statement = insert(loads).values(values)
        conn.execute(statement.on_conflict_do_update(
            index_elements=[loads.c.run_id],
            set_={key: statement.excluded[key] for key in values if key != "run_id"},
            # 다시 읽기로 두 프로세스가 잠깐 겹쳐도 끝난 기록을 되살리지 않는다.
            where=loads.c.finished.is_(False),
        ))
    return bool(conn.execute(select(watch.c.until > func.now())).scalar())


def keep_watching(conn: Connection, tables: tuple[Table, Table]) -> None:
    """실시간 화면의 요청마다 부른다. 요청이 멈추면 `WATCH_SECONDS` 뒤에 촘촘한 측정도 멈춘다."""
    from sqlalchemy import func, literal
    from sqlalchemy.dialects.postgresql import insert

    watch = tables[1]
    until = func.now() + literal(timedelta(seconds=WATCH_SECONDS))
    renew = func.now() + literal(timedelta(seconds=WATCH_SECONDS / 2))
    conn.execute(
        insert(watch).values(id=1, until=until)
        .on_conflict_do_update(
            index_elements=[watch.c.id], set_={"until": until}, where=watch.c.until < renew
        )
    )


def running_loads(conn: Connection, tables: tuple[Table, Table]) -> list[Mapping[str, Any]]:
    """지금 도는 실행. 측정이 `STALE_SECONDS`초 넘게 멈춘 것은 뺀다."""
    from sqlalchemy import func, literal, select

    loads = tables[0]
    fresh = func.now() - literal(timedelta(seconds=STALE_SECONDS))
    query = select(loads).where(loads.c.finished.is_(False), loads.c.sampled_at > fresh)
    return [dict(row) for row in conn.execute(query.order_by(loads.c.started_at)).mappings()]


def _measured(loads: Table) -> ColumnElement[bool]:
    """끝까지 잰 실행. 프로세스가 끝나는 순간에 잰 것은 메모리가 0이라 기록으로 보지 않는다."""
    from sqlalchemy import and_

    return and_(loads.c.finished.is_(True), loads.c.peak_rss_bytes > 0)


def measuring_since(conn: Connection, tables: tuple[Table, Table]) -> datetime | None:
    """남아 있는 가장 오래된 부하 기록의 시작. 그 전 실행은 재기 전이거나 기록을 지운 것이다."""
    from sqlalchemy import func, select

    loads = tables[0]
    return conn.execute(select(func.min(loads.c.started_at)).where(_measured(loads))).scalar()


def _recent_order(loads: Table) -> tuple[ColumnElement[Any], ...]:
    """30건 경계에서 시작 시각이 같아도 목록과 미리보기가 같은 실행을 고른다."""
    return loads.c.started_at.desc(), loads.c.run_id.asc()


def recent_loads(
    conn: Connection, tables: tuple[Table, Table], job_name: str, *, limit: int = 30
) -> list[Mapping[str, Any]]:
    """끝까지 잰 최근 실행을 새것부터 돌려준다."""
    from sqlalchemy import select

    loads = tables[0]
    query = select(loads).where(loads.c.job_name == job_name, _measured(loads))
    rows = conn.execute(query.order_by(*_recent_order(loads)).limit(limit)).mappings()
    return [dict(row) for row in rows]


def recent_loads_by_job(
    conn: Connection, tables: tuple[Table, Table], *, limit: int = 30
) -> dict[str, list[Mapping[str, Any]]]:
    """모든 작업의 끝까지 잰 최근 실행을 한 번에 읽는다. 작업마다 새것부터다."""
    from sqlalchemy import func, select

    loads = tables[0]
    ranked = (
        select(loads, func.row_number().over(
            partition_by=loads.c.job_name, order_by=_recent_order(loads)
        ).label("position"))
        .where(_measured(loads))
        .subquery()
    )
    query = select(ranked).where(ranked.c.position <= limit)
    found: dict[str, list[Mapping[str, Any]]] = {}
    for row in conn.execute(query.order_by(ranked.c.job_name, ranked.c.position)).mappings():
        found.setdefault(row["job_name"], []).append(dict(row))
    return found


def delete_old_loads(
    conn: Connection,
    tables: tuple[Table, Table],
    *,
    keep_days: int = KEEP_DAYS,
    keep_runs_per_job: int = KEEP_RUNS_PER_JOB,
    batch: int = 5000,
) -> int:
    """보존 기간이나 작업별 개수를 넘은 기록을 ``batch``행까지 지운다. 0이 될 때까지 부른다."""
    from sqlalchemy import delete, func, literal, or_, select

    if keep_days < 1 or keep_runs_per_job < 1 or batch < 1:
        raise ValueError("보존 값은 1 이상이어야 합니다.")
    loads = tables[0]
    ranked = select(
        loads.c.run_id,
        loads.c.started_at,
        func.row_number()
        .over(partition_by=loads.c.job_name, order_by=loads.c.started_at.desc())
        .label("position"),
    ).subquery()
    old = (
        select(ranked.c.run_id)
        .where(or_(
            ranked.c.started_at < func.now() - literal(timedelta(days=keep_days)),
            ranked.c.position > keep_runs_per_job,
        ))
        .limit(batch)
    )
    return conn.execute(delete(loads).where(loads.c.run_id.in_(old))).rowcount


# 판정 ----------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class UsualRange:
    typical: float
    high: float
    """평소 범위의 위쪽. 이보다 크면 평소보다 크다고 알린다."""


MIN_HISTORY = 5


def usual_range(values: Sequence[float]) -> UsualRange | None:
    """지난 실행에서 평소 범위를 구한다. 기록이 `MIN_HISTORY`개보다 적으면 ``None``이다.

    위쪽은 중앙값 + 3 × (중앙값에서 벗어난 정도의 중앙값 × 1.4826)이고 중앙값의 1.25배보다 작게
    두지 않는다. 평균과 표준편차를 쓰지 않는 것은 한 번 크게 튄 실행이 기준까지 올려 다음 이상을
    가리기 때문이다. 1.25배는 늘 비슷한 수집에서 작은 차이로 알리지 않게 하려는 것이다.
    """
    if len(values) < MIN_HISTORY:
        return None
    middle = statistics.median(values)
    spread = statistics.median(abs(value - middle) for value in values) * 1.4826
    return UsualRange(middle, max(middle + 3 * spread, middle * 1.25))


#: 평소보다 커도 알리지 않는 작은 값. 1초 걸리던 수집이 2초 걸린 것은 볼 일이 아니다.
_FLOOR = {
    "seconds": 60.0,
    "cpu_seconds": 60.0,
    "peak_rss_bytes": 100 * 1024**2,
    "read_bytes": 100 * 1024**2,
    "write_bytes": 100 * 1024**2,
    "db_active_seconds": 60.0,
    "db_wal_bytes": 100 * 1024**2,
}


def unusual_fields(
    latest: Mapping[str, float], history: Sequence[Mapping[str, float]]
) -> dict[str, UsualRange]:
    """마지막 실행에서 평소보다 큰 칸. ``history``에는 마지막 실행을 넣지 않는다."""
    found = {}
    for name, floor in _FLOOR.items():
        if name not in latest:
            continue
        usual = usual_range([row[name] for row in history if name in row])
        if usual is not None and latest[name] > usual.high and latest[name] >= floor:
            found[name] = usual
    return found
