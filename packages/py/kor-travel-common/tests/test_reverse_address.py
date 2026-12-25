# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""같은 좌표의 주소 변경·달력 주기·중단 재개를 결과에 결박한다."""

import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import MetaData, create_engine

from kortravelcommon.reverse_address import (
    AddressResolver,
    AddressTarget,
    OwnershipLost,
    ReverseAddressError,
    ReverseAddressStore,
    refresh_reverse_addresses,
    reverse_address_tables,
    six_months_after,
)

START = datetime(2026, 1, 31, 10, tzinfo=UTC)


class Resolver(AddressResolver):
    provider_id = "fixture"

    def __init__(self):
        self.calls = []
        self.address = "구주소"
        self.fail = False

    def reverse(self, target):
        self.calls.append(target.key)
        if self.fail:
            raise ReverseAddressError("fixture_failure")
        return {
            "provider": "fixture",
            "address": {"full": self.address},
            "region": {"legal_dong": self.address},
        }


@pytest.fixture
def setup_store(tmp_path):
    engine = create_engine("sqlite:///" + str(tmp_path / "addresses.db"))
    metadata = MetaData()
    reverse_address_tables(metadata)
    metadata.create_all(engine)
    store = ReverseAddressStore(engine, "fixture")
    yield store
    engine.dispose()


def run(store, resolver, targets, now=START, **kwargs):
    from sqlalchemy import Column, Float, String, Table, delete, insert, select

    from kortravelcommon.reverse_address import DatabaseAddressSource

    metadata = MetaData()
    table = Table(
        "fixture_targets", metadata, Column("target_key", String, primary_key=True),
        Column("longitude", Float), Column("latitude", Float),
    )
    metadata.create_all(store.engine)
    with store.engine.begin() as conn:
        conn.execute(delete(table))
        if targets:
            conn.execute(insert(table), [
                {"target_key": target.key, "longitude": target.longitude,
                 "latitude": target.latitude}
                for target in targets
            ])
    source = DatabaseAddressSource(store, select(table))
    return refresh_reverse_addresses(
        store, resolver, source.page, source.retries,
        pending_failures=source.pending_failures, now=lambda: now, **kwargs,
    )


def test_same_coordinate_new_address_after_six_calendar_months(setup_store):
    target = AddressTarget("a", 127, 37)
    resolver = Resolver()
    first = run(setup_store, resolver, [target])
    assert first["requests"] == 1
    assert setup_store.row("a")["next_refresh_at"] == datetime(2026, 7, 31, 10)
    resolver.address = "신주소"
    early = run(setup_store, resolver, [target], now=datetime(2026, 7, 30, 10, tzinfo=UTC))
    assert early["requests"] == 0
    due = run(setup_store, resolver, [target], now=datetime(2026, 7, 31, 10, tzinfo=UTC))
    assert due["requests"] == due["changed"] == 1
    assert setup_store.row("a")["payload"]["address"]["full"] == "신주소"
    assert target.longitude == 127 and target.latitude == 37


@pytest.mark.parametrize(
    "start,expected",
    [
        (datetime(2025, 8, 31, tzinfo=UTC), datetime(2026, 2, 28, tzinfo=UTC)),
        (datetime(2023, 8, 31, tzinfo=UTC), datetime(2024, 2, 29, tzinfo=UTC)),
    ],
)
def test_calendar_month_end(start, expected):
    assert six_months_after(start) == expected


def test_manual_force_resumes_one_cycle_and_reuses_same_point(setup_store):
    targets = [
        AddressTarget("a", 127, 37),
        AddressTarget("b", 127, 37),
        AddressTarget("c", 128, 38),
    ]
    resolver = Resolver()
    assert run(setup_store, resolver, targets, force=True, batch_size=1)["remaining"] == 1
    cycle = setup_store.row("a")["refresh_id"]
    assert run(setup_store, resolver, targets, force=True, batch_size=1)["requests"] == 0
    assert setup_store.row("b")["refresh_id"] == cycle
    assert run(setup_store, resolver, targets, force=True, batch_size=1)["remaining"] == 0
    assert resolver.calls == ["a", "c"]
    # 완료 뒤의 새 수동 실행은 6개월 전이어도 새 조회를 한다.
    run(setup_store, resolver, targets, force=True)
    assert resolver.calls == ["a", "c", "a", "c"]


def test_failure_keeps_good_address_and_retries_after_backoff(setup_store):
    resolver = Resolver()
    targets = [AddressTarget("a", 127, 37)]
    run(setup_store, resolver, targets)
    resolver.fail = True
    failed = run(setup_store, resolver, targets, now=START + timedelta(days=200))
    assert failed["failed"] == 1
    row = setup_store.row("a")
    assert row["payload"]["address"]["full"] == "구주소"
    assert row["resolved_at"] == START.replace(tzinfo=None)
    assert run(setup_store, resolver, targets, now=START + timedelta(days=200))["requests"] == 0
    resolver.fail = False
    resolver.address = "신주소"
    run(setup_store, resolver, targets, now=START + timedelta(days=200, minutes=3))
    assert setup_store.row("a")["status"] == "ok"
    assert setup_store.row("a")["payload"]["address"]["full"] == "신주소"


def test_reusing_a_point_does_not_extend_its_provider_verification(setup_store):
    resolver = Resolver()
    targets = [AddressTarget("a", 127, 37)]
    run(setup_store, resolver, targets)
    targets.append(AddressTarget("b", 127, 37))
    result = run(setup_store, resolver, targets, now=datetime(2026, 6, 1, tzinfo=UTC))
    assert result["reused"] == 1
    assert setup_store.row("b")["next_refresh_at"] == datetime(2026, 7, 31, 10)
    assert resolver.calls == ["a"]


def test_expired_owner_cannot_write_or_unlock_new_owner(setup_store):
    assert setup_store.claim("old", START)
    assert not setup_store.claim("other", START)
    assert setup_store.claim("new", START + timedelta(seconds=91))
    with pytest.raises(OwnershipLost):
        setup_store.save(
            "old",
            AddressTarget("a", 127, 37),
            "",
            START + timedelta(seconds=92),
            {"address": {"full": "잘못된 늦은 값"}},
            None,
        )
    setup_store.release("old")
    assert not setup_store.claim("third", START + timedelta(seconds=92))
    assert setup_store.row("a") is None


def test_changed_coordinate_never_serves_previous_coordinate_address(setup_store):
    resolver = Resolver()
    run(setup_store, resolver, [AddressTarget("a", 127, 37)])
    moved = AddressTarget("a", 128, 38)
    assert setup_store.projections([moved]) == {}
    resolver.fail = True
    run(setup_store, resolver, [moved])
    assert setup_store.row("a")["payload"] is None


def test_same_result_is_not_reported_as_address_change(setup_store):
    resolver = Resolver()
    target = AddressTarget("a", 127, 37)
    run(setup_store, resolver, [target])
    assert run(setup_store, resolver, [target], force=True)["changed"] == 0


def test_poison_retry_does_not_starve_next_location_at_smallest_batch(setup_store):
    class SelectiveResolver(Resolver):
        def reverse(self, target):
            if target.key == "a":
                self.calls.append(target.key)
                raise ReverseAddressError("fixture_failure")
            return super().reverse(target)

    resolver = SelectiveResolver()
    targets = [AddressTarget("a", 127, 37), AddressTarget("b", 128, 38)]
    for tick in range(3):
        run(
            setup_store,
            resolver,
            targets,
            batch_size=1,
            now=START + timedelta(hours=tick),
        )
    assert resolver.calls == ["a", "b", "a"]
    assert setup_store.row("b")["status"] == "ok"


def test_kst_calendar_month_boundary():
    # 4월 30일 18 UTC == 5월 1일 03 KST -> 11월 1일 03 KST.
    assert six_months_after(datetime(2026, 4, 30, 18, tzinfo=UTC)) == datetime(
        2026, 10, 31, 18, tzinfo=UTC
    )


def test_database_source_due_manual_resume_and_changed_coordinate(setup_store):
    from sqlalchemy import Column, Float, String, Table, insert, select, update

    from kortravelcommon.reverse_address import DatabaseAddressSource

    metadata = MetaData()
    targets = Table(
        "targets",
        metadata,
        Column("target_key", String, primary_key=True),
        Column("longitude", Float),
        Column("latitude", Float),
        Column("display_name", String),
    )
    metadata.create_all(setup_store.engine)
    with setup_store.engine.begin() as conn:
        conn.execute(
            insert(targets),
            [
                {"target_key": "a", "longitude": 127, "latitude": 37, "display_name": "첫 위치"},
                {"target_key": "b", "longitude": 128, "latitude": 38, "display_name": "둘째"},
            ],
        )
    source = DatabaseAddressSource(setup_store, select(targets))
    assert source.has_work(START)
    assert not source.has_work(START, automatic=False)
    resolver = Resolver()
    result = refresh_reverse_addresses(
        setup_store,
        resolver,
        source.page,
        source.retries,
        pending_failures=source.pending_failures,
        force=True,
        batch_size=1,
        now=lambda: START,
    )
    assert result["remaining"] == 1
    assert source.has_work(START, automatic=False)
    refresh_reverse_addresses(
        setup_store, resolver, source.page, source.retries,
        pending_failures=source.pending_failures, now=lambda: START,
    )
    assert not source.has_work(START)
    assert source.summary()["total"] == 2
    assert len(source.sample()) == 2
    assert source.has_work(datetime(2026, 7, 31, 10, tzinfo=UTC))
    with setup_store.engine.begin() as conn:
        conn.execute(update(targets).where(targets.c.target_key == "a").values(longitude=129))
    assert source.has_work(START)
    assert [row["target_key"] for row in source.sample()] == ["b"]


class _Async:
    """동기 연결로 답하는 AsyncEngine."""

    def __init__(self, engine):
        self.engine = engine

    @asynccontextmanager
    async def connect(self):
        with self.engine.connect() as conn:
            async def run_sync(work, *args):
                return work(conn, *args)

            yield SimpleNamespace(run_sync=run_sync)


def test_collection_targets_and_sensor_read_the_same_state(setup_store):
    from sqlalchemy import insert, select, update

    from kortravelcommon.reverse_address import DatabaseAddressSource

    source, targets = retry_source(setup_store)
    # 같은 위치를 다른 제공자로 확인한 기록은 세지 않는다.
    other = ReverseAddressStore(setup_store.engine, "other")
    refresh_source(DatabaseAddressSource(other, select(targets)), Resolver())

    def answers(now=START):
        """자동 갱신을 켠 답. 켜든 끄든 감지기가 시작할 때만 기다리는 대상이 있어야 한다."""
        for automatic in (True, False):
            seen = source.targets(now, automatic=automatic)
            assert (seen.due > 0) == source.has_work(now, automatic=automatic)
        seen = source.targets(now)
        return seen.count, seen.due, seen.next_check_at

    def off(now=START):
        seen = source.targets(now, automatic=False)
        return seen.count, seen.due

    later = six_months_after(START)
    assert answers() == (1, 1, None) and off() == (0, 0)  # 처음 보는 위치
    refresh_source(source, Resolver())
    assert answers() == (1, 0, later)
    assert source.targets(START).min_interval == timedelta(days=183)
    # 비동기 앱의 연결로 읽어도 같다.
    assert asyncio.run(source.targets_async(_Async(setup_store.engine), later)) == (
        source.targets(later)
    )
    assert answers(later) == (1, 1, None)

    # 실패한 위치는 다시 시도할 때를 보인다. 때가 된 대상의 시각은 섞지 않는다.
    with setup_store.engine.begin() as conn:
        conn.execute(insert(targets), {"target_key": "b", "longitude": 128, "latitude": 38})
    failing = Resolver()
    failing.fail = True
    refresh_source(source, failing)
    retry = setup_store.row("b")["next_retry_at"].replace(tzinfo=UTC)
    assert START < retry < later
    assert answers() == (2, 0, retry)
    assert answers(retry) == (2, 1, later)
    refresh_source(source, Resolver(), now=retry)

    # 한 번에 하나씩 하는 수동 전체 갱신: 아직 확인하지 않은 위치를 세고, 자동 갱신을 꺼도 보인다.
    refresh_source(source, Resolver(), now=retry, force=True, batch_size=1)
    assert answers(retry)[:2] == off(retry) == (2, 1)
    refresh_source(source, failing, now=retry)
    assert answers(retry)[:2] == off(retry) == (2, 0)  # 실패한 위치가 다시 시도할 때를 기다린다
    again = setup_store.row("b")["next_retry_at"].replace(tzinfo=UTC)
    assert answers(again)[:2] == off(again) == (2, 1)
    refresh_source(source, Resolver(), now=again)
    assert answers(again)[:2] == (2, 0) and off(again) == (0, 0)

    # 배치 가운데서 멈춰 이어 갈 위치가 남은 때
    with setup_store.engine.begin() as conn:
        conn.execute(update(setup_store.control).values(cursor="a"))
        conn.execute(update(targets).where(targets.c.target_key == "b").values(longitude=129))
    assert answers(again)[:2] == off(again) == (2, 1)


def test_address_connections_carry_the_run_only_inside_the_job(monkeypatch):
    import sqlalchemy

    from kortravelcommon.reverse_address import address_engine, refresh_run_id

    names = []
    monkeypatch.setattr(
        sqlalchemy, "create_engine",
        lambda url, **options: names.append(options["connect_args"].get("application_name")),
    )
    address_engine("postgresql://db/app")
    previous = refresh_run_id.set("0123456789abcdef")
    address_engine("postgresql://db/app")
    refresh_run_id.reset(previous)
    address_engine("postgresql://db/app")
    assert names == [None, "dagster-run:01234567", None]


def test_provider_switch_with_identical_address_is_not_change(setup_store):
    resolver = Resolver()
    target = AddressTarget("a", 127, 37)
    run(setup_store, resolver, [target])
    original = resolver.reverse
    resolver.reverse = lambda value: {**original(value), "provider": "fallback"}
    assert run(setup_store, resolver, [target], force=True)["changed"] == 0


def test_normal_not_found_is_reused_without_inventing_resolution_time(setup_store):
    class NoAddress(Resolver):
        def reverse(self, target):
            self.calls.append(target.key)
            return None

    resolver = NoAddress()
    targets = [AddressTarget(str(index).zfill(3), 127, 37) for index in range(50)]
    result = run(setup_store, resolver, targets)
    assert result["requests"] == 1 and result["reused"] == 49
    assert setup_store.row("049")["status"] == "not_found"
    assert setup_store.row("049")["payload"] is None
    assert setup_store.row("049")["resolved_at"] is None
    assert setup_store.row("049")["checked_at"] == START.replace(tzinfo=None)


def test_expired_owner_after_completion_is_not_reported_in_progress(setup_store):
    from sqlalchemy import Column, Float, String, Table, select

    from kortravelcommon.reverse_address import DatabaseAddressSource

    metadata = MetaData()
    target = Table(
        "summary_targets",
        metadata,
        Column("target_key", String),
        Column("longitude", Float),
        Column("latitude", Float),
    )
    metadata.create_all(setup_store.engine)
    source = DatabaseAddressSource(setup_store, select(target))
    now = datetime.now(UTC)
    assert setup_store.claim("crashed", now - timedelta(minutes=3))
    assert not source.summary()["in_progress"]
    assert setup_store.claim("live", now)
    assert source.summary()["in_progress"]
    setup_store.release("live")
    assert not source.summary()["in_progress"]


def retry_source(store):
    from sqlalchemy import Column, Float, String, Table, insert, select

    from kortravelcommon.reverse_address import DatabaseAddressSource

    metadata = MetaData()
    targets = Table(
        "retry_targets", metadata,
        Column("target_key", String, primary_key=True),
        Column("longitude", Float), Column("latitude", Float),
    )
    metadata.create_all(store.engine)
    with store.engine.begin() as conn:
        conn.execute(insert(targets), {"target_key": "a", "longitude": 127, "latitude": 37})
    return DatabaseAddressSource(store, select(targets)), targets


def refresh_source(source, resolver, now=START, **kwargs):
    return refresh_reverse_addresses(
        source.store, resolver, source.page, source.retries,
        pending_failures=source.pending_failures, now=lambda: now, **kwargs,
    )


@pytest.mark.parametrize("change", ["deleted", "filtered", "longitude", "latitude"])
def test_summary_excludes_resolution_for_removed_or_moved_source(setup_store, change):
    from sqlalchemy import delete, select, update

    from kortravelcommon.reverse_address import DatabaseAddressSource

    source, targets = retry_source(setup_store)
    refresh_source(source, Resolver())
    original = setup_store.row("a")
    with setup_store.engine.begin() as conn:
        if change == "deleted":
            conn.execute(delete(targets))
        elif change in ("longitude", "latitude"):
            conn.execute(update(targets).values({change: 129 if change == "longitude" else 39}))
    if change == "filtered":
        source = DatabaseAddressSource(
            setup_store, select(targets).where(targets.c.target_key != "a")
        )

    summary = source.summary()
    assert summary["total"] == (1 if change in ("longitude", "latitude") else 0)
    assert summary["last_resolved_at"] is None
    assert summary["items"] == []
    assert setup_store.row("a") == original


def test_summary_keeps_current_point_last_good_time_after_failure_not_newer_orphan(setup_store):
    source, _ = retry_source(setup_store)
    resolver = Resolver()
    refresh_source(source, resolver)
    # 다른 원천의 더 최근 정상 결과를 남겨도 현재 source의 확인 시각은 바뀌지 않는다.
    run(setup_store, Resolver(), [AddressTarget("orphan", 128, 38)], now=START + timedelta(days=1))
    resolver.fail = True
    refresh_source(source, resolver, now=START + timedelta(days=200))
    original = setup_store.row("a")

    summary = source.summary()
    assert summary["total"] == summary["failed"] == 1
    assert summary["last_resolved_at"] == START.isoformat()
    assert summary["items"][0]["status"] == "error"
    assert summary["items"][0]["resolved_at"] == START.isoformat()
    assert setup_store.row("a") == original


def test_manual_failure_resumes_after_backoff_even_when_automatic_disabled(setup_store):
    source, _ = retry_source(setup_store)
    resolver = Resolver()
    resolver.fail = True
    result = refresh_source(source, resolver, force=True)
    assert result["remaining"] == 1
    assert not source.has_work(START + timedelta(minutes=1), automatic=False)
    assert source.has_work(START + timedelta(minutes=3), automatic=False)
    resolver.fail = False
    result = refresh_source(source, resolver, now=START + timedelta(minutes=3))
    assert result["remaining"] == 0 and result["requests"] == 1
    assert setup_store.row("a")["status"] == "ok"
    assert not source.has_work(START + timedelta(days=200), automatic=False)


def test_manual_cycle_waits_for_an_existing_failure_without_resetting_backoff(setup_store):
    source, _ = retry_source(setup_store)
    resolver = Resolver()
    resolver.fail = True
    refresh_source(source, resolver)
    result = refresh_source(source, resolver, force=True, now=START + timedelta(seconds=30))
    assert result["requests"] == 0 and result["remaining"] == 1
    assert not source.has_work(START + timedelta(minutes=1), automatic=False)
    assert source.has_work(START + timedelta(minutes=3), automatic=False)


def test_removed_manual_failure_does_not_leave_a_permanent_pending_cycle(setup_store):
    from sqlalchemy import delete

    source, targets = retry_source(setup_store)
    resolver = Resolver()
    resolver.fail = True
    refresh_source(source, resolver, force=True)
    with setup_store.engine.begin() as conn:
        conn.execute(delete(targets))
    assert source.has_work(START, automatic=False)  # provider 없는 마지막 정리 tick
    refresh_source(source, resolver, now=START + timedelta(minutes=1))
    assert not source.has_work(START, automatic=False)


def test_inactive_failure_rows_do_not_starve_the_live_manual_retry(setup_store):
    source, _ = retry_source(setup_store)
    resolver = Resolver()
    resolver.fail = True
    refresh_source(source, resolver, force=True)
    old = START - timedelta(days=1)
    assert setup_store.claim("orphan-fixture", old)
    for index in range(11):
        setup_store.save(
            "orphan-fixture", AddressTarget(f"removed-{index}", 128, 38), "",
            old, None, "fixture_failure",
        )
    setup_store.release("orphan-fixture")
    resolver.fail = False
    assert source.has_work(START + timedelta(minutes=3), automatic=False)
    result = refresh_source(source, resolver, now=START + timedelta(minutes=3))
    assert result["requests"] == 1
    assert setup_store.row("a")["status"] == "ok"
    assert result["remaining"] == 0


def test_waiting_failure_pages_do_not_create_empty_sensor_runs(setup_store):
    from sqlalchemy import insert

    source, targets = retry_source(setup_store)
    with setup_store.engine.begin() as conn:
        conn.execute(insert(targets), [
            {"target_key": "b", "longitude": 128, "latitude": 38},
            {"target_key": "c", "longitude": 129, "latitude": 39},
        ])
    resolver = Resolver()
    resolver.fail = True
    refresh_source(source, resolver)
    result = refresh_source(source, resolver, force=True, batch_size=1,
                            now=START + timedelta(seconds=30))
    assert result["requests"] == 0 and result["remaining"] == 1
    assert not source.has_work(START + timedelta(minutes=1), automatic=False)
    assert source.has_work(START + timedelta(minutes=3), automatic=False)


def test_pending_manual_failure_does_not_hide_new_or_moved_targets_before_cursor(setup_store):
    from sqlalchemy import insert, update

    class Poison(Resolver):
        def reverse(self, target):
            if target.key == "z":
                self.calls.append(target.key)
                raise ReverseAddressError("fixture_failure")
            return super().reverse(target)

    source, targets = retry_source(setup_store)
    with setup_store.engine.begin() as conn:
        conn.execute(update(targets).values(target_key="z"))
    resolver = Poison()
    refresh_source(source, resolver, force=True, batch_size=1)
    with setup_store.engine.begin() as conn:
        conn.execute(insert(targets), {"target_key": "a", "longitude": 128, "latitude": 38})
    assert source.has_work(START + timedelta(seconds=1), automatic=False)
    assert source.has_work(START + timedelta(seconds=1))
    result = refresh_source(source, resolver, batch_size=1, now=START + timedelta(seconds=1))
    assert result["requests"] == 1 and setup_store.row("a")["status"] == "ok"
    with setup_store.engine.begin() as conn:
        conn.execute(update(targets).where(targets.c.target_key == "a").values(longitude=129))
    assert source.has_work(START + timedelta(seconds=2), automatic=False)
    refresh_source(source, resolver, now=START + timedelta(seconds=2))
    assert setup_store.row("a")["longitude"] == 129
    assert resolver.calls == ["z", "a", "a"]


def test_six_month_due_is_not_hidden_by_an_old_pending_manual_cycle(setup_store):
    from sqlalchemy import insert

    class Poison(Resolver):
        def reverse(self, target):
            if target.key == "z":
                raise ReverseAddressError("fixture_failure")
            return super().reverse(target)

    source, targets = retry_source(setup_store)
    with setup_store.engine.begin() as conn:
        conn.execute(insert(targets), {"target_key": "z", "longitude": 128, "latitude": 38})
    resolver = Poison()
    refresh_source(source, resolver, force=True)
    cycle = setup_store.row("a")["refresh_id"]
    later = START + timedelta(days=200)
    assert source.has_work(later, automatic=False)
    refresh_source(source, resolver, now=later)
    assert resolver.calls == ["a", "a"]
    assert setup_store.row("a")["resolved_at"] == later.replace(tzinfo=None)
    assert setup_store.row("a")["refresh_id"] == cycle


def test_automatic_batch_selects_due_target_without_scanning_healthy_prefix(setup_store):
    from sqlalchemy import insert

    source, targets = retry_source(setup_store)
    resolver = Resolver()
    refresh_source(source, resolver)
    with setup_store.engine.begin() as conn:
        conn.execute(insert(targets), {"target_key": "z", "longitude": 128, "latitude": 38})
    result = refresh_source(source, resolver, batch_size=1, now=START + timedelta(minutes=1))
    assert result["requests"] == 1 and result["skipped"] == 0
    assert setup_store.row("z")["status"] == "ok"


def _source_comparisons(engine, call):
    """call 동안 원천(retry_targets)과 entries를 맞댄 SQL만 모은다."""
    from sqlalchemy import event

    seen = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        if "retry_targets" in statement and "reverse_address_entries" in statement:
            seen.append(" ".join(statement.upper().split()))

    event.listen(engine, "before_cursor_execute", capture)
    try:
        result = call()
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    return result, seen


@pytest.mark.parametrize("force", [False, True])
def test_has_work_compares_the_whole_source_without_limit(setup_store, force):
    """LIMIT 1은 PG planner를 원천 행마다 PK probe하는 nested loop로 끈다(transport 4.1초/회).

    없음을 증명하는 sensor 질의는 count로 원천 전체를 hash join 한 번에 비교해야 한다.
    """
    source, _ = retry_source(setup_store)
    resolver = Resolver()
    refresh_source(source, resolver)
    if force:
        # backoff 중인 실패로 수동 cycle을 연 채로 둔다: 대상 비교와 실패 비교를 모두 지난다.
        resolver.fail = True
        assert refresh_source(source, resolver, force=True)["remaining"] == 1
    later = START + timedelta(minutes=1)
    for automatic in (True, False):
        result, statements = _source_comparisons(
            setup_store.engine,
            lambda automatic=automatic: source.has_work(later, automatic=automatic),
        )
        assert result is False
        if force or automatic:
            assert statements
        for statement in statements:
            # LIMIT/EXISTS로 되돌리면 PG가 원천 행마다 PK probe하는 nested loop로 돌아간다.
            assert "COUNT(" in statement and " LIMIT " not in statement, statement
    _, statements = _source_comparisons(setup_store.engine, source.pending_failures)
    assert statements
    assert all("COUNT(" in s and " LIMIT " not in s for s in statements), statements
