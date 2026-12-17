# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""일별 파티션 생성·보존·DEFAULT floor 통합 시험(PostgreSQL 18, asyncpg + run_sync)."""

from __future__ import annotations

import secrets
from collections.abc import AsyncIterator
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from kortravelcommon import pg_guc
from kortravelcommon import pg_partitions as pp

pytestmark = [pytest.mark.pg, pytest.mark.anyio]

KST = ZoneInfo("Asia/Seoul")
SPEC = pp.DailyPartitions("facts", "known_at", KST)


@pytest.fixture
async def conn(admin_engine) -> AsyncIterator[object]:
    schema = f"t_part_{secrets.token_hex(4)}"
    async with admin_engine.connect() as connection:
        await connection.execute(text(f"CREATE SCHEMA {schema}"))
        await connection.execute(text(f"SET search_path = {schema}"))
        # session 시각대를 UTC로 두어 경계가 시각대에 휘둘리지 않는지 본다.
        await connection.execute(text("SET TIME ZONE 'UTC'"))
        await connection.execute(
            text(
                "CREATE TABLE facts (id bigint, known_at timestamptz NOT NULL) "
                "PARTITION BY RANGE (known_at)"
            )
        )
        await connection.commit()
        try:
            yield connection
        finally:
            await connection.rollback()
            await connection.execute(text(f"DROP SCHEMA {schema} CASCADE"))
            await connection.commit()


async def _insert(conn, moment: datetime) -> None:
    await conn.execute(
        text("INSERT INTO facts (id, known_at) VALUES (1, :t)"), {"t": moment}
    )


async def test_kst_boundaries_and_listing(conn):
    names = await conn.run_sync(
        pp.ensure_partitions, SPEC, start=date(2026, 9, 10), end=date(2026, 9, 12)
    )
    await conn.run_sync(pp.ensure_default_partition, SPEC)
    assert names == ["facts_20260910", "facts_20260911", "facts_20260912"]
    # 한국 시각 9월 11일 08:30(UTC로는 10일)은 11일 파티션에 들어가야 한다.
    await _insert(conn, datetime(2026, 9, 11, 8, 30, tzinfo=KST))
    where = (
        await conn.execute(text("SELECT tableoid::regclass::text FROM facts"))
    ).scalar_one()
    assert where == "facts_20260911"
    listed = await conn.run_sync(pp.existing_partitions, SPEC)
    assert listed == [
        ("facts_20260910", date(2026, 9, 10)),
        ("facts_20260911", date(2026, 9, 11)),
        ("facts_20260912", date(2026, 9, 12)),
        ("facts_default", None),
    ]
    bounds = await conn.run_sync(pp.partition_bounds, SPEC)
    assert bounds[0].lower == datetime(2026, 9, 10, tzinfo=KST)
    assert bounds[0].upper == datetime(2026, 9, 11, tzinfo=KST)
    # 멱등
    again = await conn.run_sync(
        pp.ensure_partitions, SPEC, start=date(2026, 9, 10), end=date(2026, 9, 12)
    )
    assert again == names
    assert await conn.run_sync(pp.forward_partition_days, SPEC, today=date(2026, 9, 10)) == 2


async def test_overlap_with_legacy_utc_partition_is_clamped(conn):
    # 옛 경계(UTC 자정)로 만든 파티션 뒤에 KST 경계의 새 날을 만들어도 겹침 오류가 없다.
    await conn.execute(
        text(
            "CREATE TABLE facts_20260917 PARTITION OF facts FOR VALUES "
            "FROM ('2026-09-17 00:00:00+00') TO ('2026-09-18 00:00:00+00')"
        )
    )
    await conn.run_sync(pp.ensure_partitions, SPEC, start=date(2026, 9, 17), end=date(2026, 9, 19))
    bounds = {b.name: b for b in await conn.run_sync(pp.partition_bounds, SPEC)}
    assert bounds["facts_20260918"].lower == datetime(2026, 9, 18, tzinfo=ZoneInfo("UTC"))
    assert bounds["facts_20260919"].lower == datetime(2026, 9, 19, tzinfo=KST)


async def test_retention_drops_whole_days_only(conn):
    await conn.run_sync(pp.ensure_partitions, SPEC, start=date(2026, 9, 1), end=date(2026, 9, 5))
    await conn.run_sync(pp.ensure_default_partition, SPEC)
    # 이름 모양이 다른 파티션은 건드리지 않는다.
    await conn.execute(
        text(
            "CREATE TABLE facts_archive PARTITION OF facts FOR VALUES "
            "FROM ('2020-01-01 00:00:00+09') TO ('2020-01-02 00:00:00+09')"
        )
    )
    expired = await conn.run_sync(pp.expired_partitions, SPEC, date(2026, 9, 3))
    assert expired == [("facts_20260901", date(2026, 9, 1)), ("facts_20260902", date(2026, 9, 2))]
    dropped = await conn.run_sync(pp.drop_partitions_before, SPEC, date(2026, 9, 3))
    assert dropped == ["facts_20260901", "facts_20260902"]
    names = [name for name, _ in await conn.run_sync(pp.existing_partitions, SPEC)]
    assert names == ["facts_archive", "facts_20260903", "facts_20260904", "facts_20260905",
                     "facts_default"]
    assert await conn.run_sync(pp.detached_leftovers, SPEC) == []
    # 다른 이름의 파티션(2020년 보관본)은 보존 정체 신호에 섞이지 않는다.
    assert await conn.run_sync(pp.oldest_partition_age_days, SPEC, today=date(2026, 9, 5)) == 2


async def test_fully_covered_day_is_not_listed(conn):
    await conn.execute(
        text(
            "CREATE TABLE facts_legacy PARTITION OF facts FOR VALUES "
            "FROM ('2026-09-01 00:00:00+09') TO ('2026-09-03 00:00:00+09')"
        )
    )
    names = await conn.run_sync(
        pp.ensure_partitions, SPEC, start=date(2026, 9, 1), end=date(2026, 9, 3)
    )
    assert names == ["facts_20260903"]


async def test_detached_leftover_and_drop_guard(conn):
    await conn.run_sync(pp.ensure_partitions, SPEC, start=date(2026, 9, 1), end=date(2026, 9, 2))
    with pytest.raises(ValueError, match="붙은"):
        await conn.run_sync(pp.drop_detached_partition, SPEC, "facts_20260901")
    with pytest.raises(ValueError):
        await conn.run_sync(pp.detach_partition, SPEC, "facts_default")
    await conn.run_sync(pp.detach_partition, SPEC, "facts_20260901")
    assert await conn.run_sync(pp.detached_leftovers, SPEC) == [
        ("facts_20260901", date(2026, 9, 1))
    ]
    assert await conn.run_sync(pp.oldest_partition_age_days, SPEC, today=date(2026, 9, 11)) == 10
    await conn.run_sync(pp.drop_detached_partition, SPEC, "facts_20260901")
    assert await conn.run_sync(pp.detached_leftovers, SPEC) == []


async def test_default_floor_lifecycle(conn):
    await conn.run_sync(pp.ensure_default_partition, SPEC)
    await _insert(conn, datetime(2026, 9, 1, 12, tzinfo=KST))  # floor 전 backfill
    assert await conn.run_sync(pp.default_partition_rows, SPEC) == 1
    assert not await conn.run_sync(pp.default_partition_is_empty, SPEC)
    floor = datetime(2026, 9, 10, tzinfo=KST)
    assert await conn.run_sync(pp.add_default_floor, SPEC, floor)
    assert not await conn.run_sync(pp.add_default_floor, SPEC, floor + timedelta(days=1))
    assert await conn.run_sync(pp.floor_constraint_present, SPEC)
    assert await conn.run_sync(pp.default_partition_floor, SPEC) is None  # 검증 전
    await conn.run_sync(pp.validate_default_floor, SPEC)
    assert await conn.run_sync(pp.default_partition_floor, SPEC) == floor
    assert not await conn.run_sync(pp.drop_unvalidated_floor, SPEC)
    created = await conn.run_sync(
        pp.ensure_forward_partitions, SPEC, floor=floor,
        start=date(2026, 9, 8), end=date(2026, 9, 11),
    )
    assert created == ["facts_20260910", "facts_20260911"]
    # floor 이후 날짜인데 파티션이 없는 행은 DEFAULT로 가지 않고 거부된다.
    with pytest.raises(DBAPIError):
        async with conn.begin_nested():
            await _insert(conn, datetime(2026, 9, 20, tzinfo=KST))
    with pytest.raises(ValueError):
        await conn.run_sync(pp.add_default_floor, SPEC, datetime(2026, 9, 10))


async def test_unvalidated_floor_is_dropped(conn):
    await conn.run_sync(pp.ensure_default_partition, SPEC)
    await conn.run_sync(pp.add_default_floor, SPEC, datetime(2026, 9, 10, tzinfo=KST))
    assert await conn.run_sync(pp.drop_unvalidated_floor, SPEC)
    assert not await conn.run_sync(pp.floor_constraint_present, SPEC)


async def test_referenced_tables_order(conn):
    await conn.execute(text("CREATE TABLE b_ref (id bigint PRIMARY KEY)"))
    await conn.execute(text("CREATE TABLE a_ref (id bigint PRIMARY KEY)"))
    await conn.execute(text("ALTER TABLE facts ADD COLUMN a bigint REFERENCES a_ref"))
    await conn.execute(text("ALTER TABLE facts ADD COLUMN b bigint REFERENCES b_ref"))
    assert await conn.run_sync(pp.referenced_tables, SPEC) == ["a_ref", "b_ref"]
    assert await conn.run_sync(pp.referenced_tables, SPEC, order=("b_ref",)) == ["b_ref", "a_ref"]


async def test_guc_helpers(conn):
    await conn.execute(text("SET LOCAL deadlock_timeout = '1s'"))
    await conn.execute(text("SET LOCAL statement_timeout = '1min'"))
    await conn.execute(text("SET LOCAL idle_in_transaction_session_timeout = 0"))
    got = await conn.run_sync(pg_guc.settings_ms, "deadlock_timeout", "statement_timeout")
    assert got == {"deadlock_timeout": 1000, "statement_timeout": 60000}
    assert await conn.run_sync(pg_guc.ddl_lock_timeout_ms) == 3000
    await conn.run_sync(pg_guc.set_local_ddl_lock_timeout)
    await conn.run_sync(
        pg_guc.set_local_statement_limits, statement_cap_ms=5000, idle_cap_ms=7000
    )
    got = await conn.run_sync(
        pg_guc.settings_ms, "lock_timeout", "statement_timeout",
        "idle_in_transaction_session_timeout",
    )
    assert got == {
        "lock_timeout": 3000, "statement_timeout": 5000,
        "idle_in_transaction_session_timeout": 7000,
    }
    # 이미 더 짧은 값은 늘리지 않는다.
    await conn.run_sync(
        pg_guc.set_local_statement_limits, statement_cap_ms=60000, idle_cap_ms=60000
    )
    got = await conn.run_sync(pg_guc.settings_ms, "statement_timeout")
    assert got == {"statement_timeout": 5000}
    await conn.run_sync(lambda c: pp.set_ddl_timeouts(c))
    got = await conn.run_sync(pg_guc.settings_ms, "lock_timeout", "statement_timeout")
    assert got == {"lock_timeout": 3000, "statement_timeout": 60000}


async def test_lock_conflict_classification(conn, admin_engine):
    await conn.run_sync(pp.ensure_partitions, SPEC, start=date(2026, 9, 1), end=date(2026, 9, 1))
    await conn.commit()
    async with admin_engine.connect() as other:
        schema = (await conn.execute(text("SELECT current_schema()"))).scalar_one()
        await other.execute(text(f"SET search_path = {schema}"))
        await other.execute(text("LOCK TABLE facts IN ACCESS SHARE MODE"))
        await conn.run_sync(lambda c: pp.set_ddl_timeouts(c, lock_timeout_ms=100))
        with pytest.raises(DBAPIError) as caught:
            await conn.run_sync(pp.detach_partition, SPEC, "facts_20260901")
        assert pp.is_lock_conflict(caught.value)
        await other.rollback()


async def _other_parent(conn) -> None:
    await conn.execute(
        text(
            "CREATE TABLE other (id bigint, known_at timestamptz NOT NULL) "
            "PARTITION BY RANGE (known_at)"
        )
    )


async def test_drop_guard_refuses_partition_of_another_parent(conn):
    # 다른 부모에 붙은 같은 모양 이름(facts_20260901)을 지우지 않는다.
    await _other_parent(conn)
    await conn.execute(
        text(
            "CREATE TABLE facts_20260901 PARTITION OF other FOR VALUES "
            "FROM ('2026-09-01 00:00:00+09') TO ('2026-09-02 00:00:00+09')"
        )
    )
    await conn.execute(
        text("INSERT INTO other VALUES (1, '2026-09-01 12:00:00+09')")
    )
    with pytest.raises(ValueError, match="떨어진 보통 표가 아닙니다"):
        await conn.run_sync(pp.drop_detached_partition, SPEC, "facts_20260901")
    assert (await conn.execute(text("SELECT count(*) FROM other"))).scalar_one() == 1
    assert await conn.run_sync(pp.detached_leftovers, SPEC) == []
    # 없는 이름은 조용히 넘어간다.
    await conn.run_sync(pp.drop_detached_partition, SPEC, "facts_20260902")


async def test_same_name_leftover_is_not_silently_skipped(conn):
    await conn.execute(text("CREATE TABLE facts_20260901 (id bigint, known_at timestamptz)"))
    with pytest.raises(ValueError, match="붙어 있지 않습니다"):
        await conn.run_sync(
            pp.ensure_partitions, SPEC, start=date(2026, 9, 1), end=date(2026, 9, 1)
        )


async def test_old_utc_boundary_partition_expiry_keeps_cutoff_day(conn):
    # 옛 UTC 경계 [9/2 00 UTC, 9/3 00 UTC) = [9/2 09 KST, 9/3 09 KST): 9/3 KST 시작을 넘어 끝나므로
    # cutoff=9/3이면 남고 cutoff=9/4면 지운다(하한 날짜만 보던 Weather 판정보다 하루 늦게).
    await conn.execute(
        text(
            "CREATE TABLE facts_20260902 PARTITION OF facts FOR VALUES "
            "FROM ('2026-09-02 00:00:00+00') TO ('2026-09-03 00:00:00+00')"
        )
    )
    assert await conn.run_sync(pp.expired_partitions, SPEC, date(2026, 9, 3)) == []
    assert await conn.run_sync(pp.expired_partitions, SPEC, date(2026, 9, 4)) == [
        ("facts_20260902", date(2026, 9, 2))
    ]


async def test_bounds_independent_of_datestyle_and_timezone(conn):
    await conn.run_sync(pp.ensure_partitions, SPEC, start=date(2026, 9, 1), end=date(2026, 9, 1))
    await conn.run_sync(pp.ensure_default_partition, SPEC)
    floor = datetime(2026, 9, 10, tzinfo=KST)
    await conn.run_sync(pp.add_default_floor, SPEC, floor)
    await conn.run_sync(pp.validate_default_floor, SPEC)
    await conn.execute(text("SET DateStyle = 'SQL, DMY'"))
    await conn.execute(text("SET TIME ZONE 'America/New_York'"))
    bounds = await conn.run_sync(pp.partition_bounds, SPEC)
    assert bounds[0].lower == datetime(2026, 9, 1, tzinfo=KST)
    assert bounds[0].upper == datetime(2026, 9, 2, tzinfo=KST)
    assert await conn.run_sync(pp.default_partition_floor, SPEC) == floor
    assert await conn.run_sync(pp.existing_partitions, SPEC) == [
        ("facts_20260901", date(2026, 9, 1)), ("facts_default", None)
    ]


async def test_ddl_targets_parent_schema_not_search_path(conn):
    parent_schema = (await conn.execute(text("SELECT current_schema()"))).scalar_one()
    other = f"{parent_schema}_x"
    await conn.execute(text(f"CREATE SCHEMA {other}"))
    try:
        await conn.execute(text(f"SET search_path = {other}, {parent_schema}"))
        await conn.run_sync(
            pp.ensure_partitions, SPEC, start=date(2026, 9, 1), end=date(2026, 9, 1)
        )
        await conn.run_sync(pp.ensure_default_partition, SPEC)
        located = (
            await conn.execute(
                text(
                    "SELECT relnamespace::regnamespace::text FROM pg_class "
                    "WHERE relname IN ('facts_20260901', 'facts_default') ORDER BY 1"
                )
            )
        ).scalars().all()
        assert located == [parent_schema, parent_schema]
        assert await conn.run_sync(pp.drop_partitions_before, SPEC, date(2026, 9, 2)) == [
            "facts_20260901"
        ]
    finally:
        await conn.execute(text(f"SET search_path = {parent_schema}"))
        await conn.execute(text(f"DROP SCHEMA {other} CASCADE"))
