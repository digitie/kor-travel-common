# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""공개 키 확인, 호출 한도, 사용량 모으기. DB는 가짜 저장소로 대신한다(진짜는 tests/ops)."""

from __future__ import annotations

import asyncio
import contextlib
import functools
import hashlib
import logging
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import pytest
from pydantic import ValidationError
from sqlalchemy import MetaData

from kortravelcommon.external_keys import runtime
from kortravelcommon.external_keys.api import (
    PublicApiKeyIssue,
    PublicApiKeyIssued,
    PublicApiKeyUpdate,
    key_item,
)
from kortravelcommon.external_keys.runtime import ApiKeyRejected, PublicApiKeys
from kortravelcommon.external_keys.store import (
    KST,
    IssuedKey,
    PublicApiKeyRecord,
    normalize_site,
    public_api_key_tables,
)
from kortravelcommon.service_tokens import ServiceKey

KEY = "FakeKeyFakeKeyFakeKeyFakeKey0001"
OTHER = "FakeKeyFakeKeyFakeKeyFakeKey0002"
START = datetime(2026, 12, 23, 3, 0, 5, tzinfo=UTC).timestamp()  # KST 12:00:05


def sync(test):
    @functools.wraps(test)
    def run(*args, **kwargs):
        return asyncio.run(test(*args, **kwargs))

    return run


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def row(key_id=1, value=KEY, **changes):
    return SimpleNamespace(**{
        "key_id": key_id, "key_hash": digest(value), "scopes": ["public:read"], "expires_at": None,
        "per_minute": None, "per_day": None, "sites": None, **changes})


class FakeDatabase:
    """``PublicApiKeys``가 쓰는 만큼만 흉내 낸다. 여러 저장소가 나눠 쓰면 worker가 여럿인 것과 같다."""

    def __init__(self, *rows) -> None:
        self.rows, self.counters, self.usage = list(rows), {}, {}
        self.down = self.hang = False
        self.calls = 0

    @contextlib.asynccontextmanager
    async def begin(self):
        self.calls += 1
        if self.hang:
            await asyncio.Event().wait()
        if self.down:
            raise ConnectionError("db-host should-not-be-logged")
        yield self

    async def execute(self, statement, *_):
        sql = str(statement)
        if "key_hash" in sql:
            return list(self.rows)
        if sql.startswith("SELECT keys_counters") or "_counters" in sql:
            return [SimpleNamespace(key_id=k, **v) for k, v in self.counters.items()]
        return []


class Store(PublicApiKeys):
    async def _write(self, conn, usage, rows):
        for item in rows:
            values = {k: v for k, v in item.items() if k not in ("key_id", "last_used_at")}
            old = conn.counters.setdefault(item["key_id"], dict(values, day_count=0, minute_count=0))
            for window, count in (("day", "day_count"), ("minute", "minute_count")):
                if values[window] > old[window]:
                    old[window], old[count] = values[window], 0
                if values[window] == old[window]:
                    old[count] += values[count]
        for spot, (requests, limited) in usage.items():
            have = conn.usage.setdefault(spot, [0, 0])
            have[0] += requests
            have[1] += limited


class Clock:
    def __init__(self) -> None:
        self.at, self.mono = START, 1000.0

    def advance(self, seconds: float) -> None:
        self.at += seconds
        self.mono += seconds


def store(db, clock=None, **options) -> Store:
    clock = clock or Clock()
    tables = public_api_key_tables(MetaData(), id_type="integer", id_column="id", name="keys")
    return Store(db, tables, clock=lambda: clock.at, monotonic=lambda: clock.mono, **options)


def refused(keys, value=KEY, **options) -> ApiKeyRejected:
    with pytest.raises(ApiKeyRejected) as caught:
        keys.authenticate(value, **options)
    return caught.value


async def ready(*rows, clock=None, **options) -> tuple[Store, FakeDatabase]:
    db = FakeDatabase(*rows)
    keys = store(db, clock, **options)
    assert await keys.refresh()
    return keys, db


# ── 누구인가 ─────────────────────────────────────────────────────────────────


@sync
async def test_keys_issued_before_this_feature_keep_working_every_way():
    keys, _ = await ready(row())
    for options in ({}, {"via": "query"}, {"via": "query", "site": "https://anywhere.example"}):
        caller = keys.authenticate(KEY, **options)
        assert (caller.kind, caller.name, caller.actor) == ("external", "1", "external:1")
        assert caller.scopes == {"public:read"}
    assert keys.authenticate(f" {KEY} ")
    assert refused(keys, None).reason == refused(keys, " ").reason == "missing"
    assert refused(keys, OTHER).reason == refused(keys, KEY.lower()).reason == "invalid"


@sync
async def test_expiry_scope_and_sites():
    clock = Clock()
    keys, _ = await ready(
        row(1, "a" * 32, expires_at=datetime.fromtimestamp(START + 10, UTC)),
        row(2, "b" * 32, scopes=["public:prices"]),
        row(3, "c" * 32, sites=[]),
        row(4, "d" * 32, sites=["https://map.example"]), clock=clock)
    assert keys.authenticate("a" * 32)
    assert refused(keys, "b" * 32).reason == "scope"
    assert keys.authenticate("b" * 32, scope="public:prices")
    assert keys.authenticate("c" * 32) and refused(keys, "c" * 32, via="query").reason == "query"
    for via in ("query", "header"):
        for site in ("https://map.example", "https://MAP.example:443/a?b=c", "https://map.example/"):
            assert keys.authenticate("d" * 32, via=via, site=site)
        for site in (None, "", "null", "https://map.example.evil", "http://map.example", "https://evil/https://map.example",
                     "https://map.example@evil", "https://map.example:8443", "https://sub.map.example", "javascript:1"):
            assert refused(keys, "d" * 32, via=via, site=site).reason == "site", site
    clock.advance(10)
    assert refused(keys, "a" * 32).reason == "expired"


@sync
async def test_an_external_key_can_never_ask_for_or_hold_an_internal_scope():
    keys, _ = await ready(row(scopes=["public:read", "ops:read", "admin"]), row(2, OTHER, scopes=["admin"]))
    assert keys.authenticate(KEY).scopes == {"public:read"}
    assert refused(keys, OTHER).reason == "invalid"
    for scope in ("ops:read", "admin", ""):
        with pytest.raises(ValueError):
            keys.authenticate(KEY, scope=scope)


@sync
async def test_a_value_that_is_also_a_server_key_is_not_an_external_key(caplog):
    server = "shared-0123456789abcdef0123456789"
    keys, _ = await ready(row(value=server), row(2, OTHER), server_keys=[ServiceKey("exports", None, server)],
                          fallback_sha256=[digest(server)])
    assert refused(keys, server).reason == "invalid"
    assert keys.authenticate(OTHER)
    assert "reserved_failed" in caplog.text and server not in caplog.text
    # DB에 없어도 대체 키로도 쓰지 못한다.
    keys, _ = await ready(server_keys=[ServiceKey("exports", server)], fallback_sha256=[digest(server)])
    assert refused(keys, server).reason == "invalid"


@sync
async def test_one_broken_row_closes_only_itself(caplog):
    broken = row(2, OTHER, scopes=["public:" + "x" * 60])
    keys, db = await ready(row(), broken)
    assert keys.authenticate(KEY).name == "1"
    assert refused(keys, OTHER).reason == "invalid"
    assert caplog.text.count("external_keys.row_failed error_type=ValueError") == 1
    assert digest(OTHER) not in caplog.text
    db.rows = [broken]
    alone = store(db, fallback_sha256=[digest(KEY)])
    assert await alone.refresh() and refused(alone).reason == "invalid"  # 대체 키는 열리지 않는다


@sync
async def test_fallback_key_opens_only_while_no_key_is_active():
    keys, db = await ready(fallback_sha256=[digest(OTHER)])
    assert keys.authenticate(OTHER).actor == "external:fallback"
    assert refused(keys, OTHER, scope="public:prices").reason == "scope"
    db.rows.append(row(expires_at=datetime.fromtimestamp(START - 1, UTC)))
    await keys.refresh()
    assert refused(keys, OTHER).reason == "invalid"


# ── DB가 멈춤 ────────────────────────────────────────────────────────────────


@sync
async def test_recognizes_tells_known_keys_apart_without_counting():
    clock = Clock()
    keys, db = await ready(row(per_day=1), row(2, OTHER, expires_at=datetime.fromtimestamp(START + 60, UTC)), clock=clock)
    for _ in range(3):
        assert keys.recognizes(KEY) and keys.recognizes(OTHER)
    assert not any(keys.recognizes(value) for value in ("Unknown", "", None))
    before = keys.exposition("app")
    assert await keys.flush() and not db.usage and not db.counters and keys.exposition("app") == before
    keys.authenticate(KEY)  # 하루 한 번인 키가 아직 남아 있다
    clock.advance(60)
    assert keys.recognizes(KEY) and not keys.recognizes(OTHER)
    clock.advance(1)
    assert not keys.recognizes(KEY)  # 폐기됐는지 모른다
    fallback, _ = await ready(fallback_sha256=[digest(KEY)])
    assert fallback.recognizes(KEY) and not fallback.recognizes(OTHER)
    reserved, _ = await ready(row(), server_keys=[ServiceKey("ops", KEY, strict=False)])
    assert not reserved.recognizes(KEY)


@sync
async def test_requests_never_wait_for_the_database():
    keys, db = await ready(row())
    db.hang = True
    calls = db.calls
    for _ in range(1000):
        keys.authenticate(KEY)
    assert db.calls == calls


@sync
async def test_app_starts_without_a_database_and_recovers(caplog, monkeypatch):
    monkeypatch.setattr(runtime, "IO_TIMEOUT_SECONDS", 0.05)
    db = FakeDatabase(row())
    db.hang = True
    keys = store(db)
    await keys.start()
    try:
        rejected = refused(keys)
        assert (rejected.reason, rejected.retry_after) == ("unavailable", 5)
        db.hang, db.down = False, True
        assert not await keys.refresh()
        db.down = False
        assert await keys.refresh() and keys.authenticate(KEY)
    finally:
        await keys.stop()
    assert caplog.text.count("read_failed") == 1  # 상태가 바뀔 때만 남긴다
    assert "should-not-be-logged" not in caplog.text


@sync
async def test_last_list_is_used_for_a_while_then_closed():
    clock = Clock()
    keys, db = await ready(row(), clock=clock)
    db.down = True
    clock.advance(runtime.MAX_STALE_SECONDS)
    assert not await keys.refresh() and keys.authenticate(KEY)
    clock.advance(0.1)
    assert refused(keys).reason == "unavailable"
    assert b"_ready 0" in keys.exposition("app")
    db.down = False
    assert await keys.refresh() and keys.authenticate(KEY)


@sync
async def test_revoking_closes_at_the_next_read():
    keys, db = await ready(row(), row(2, OTHER))
    assert keys.authenticate(KEY)
    db.rows.pop(0)
    await keys.refresh()
    assert refused(keys).reason == "invalid" and keys.authenticate(OTHER)


# ── 호출 한도 ────────────────────────────────────────────────────────────────


@sync
async def test_minute_and_day_limits_and_retry_after():
    clock = Clock()
    keys, _ = await ready(row(per_minute=2, per_day=3), clock=clock)
    keys.authenticate(KEY), keys.authenticate(KEY)
    rejected = refused(keys)
    assert (rejected.reason, rejected.retry_after) == ("limit", 55)  # 12:00:05 → 12:01:00
    clock.advance(55)
    assert keys.authenticate(KEY)
    # 하루 한도는 KST 자정까지다. 12:01:00 → 24:00:00.
    assert refused(keys).retry_after == 11 * 3600 + 59 * 60
    clock.advance(11 * 3600 + 59 * 60)
    await keys.refresh()
    assert keys.authenticate(KEY)


@sync
async def test_refused_calls_do_not_use_up_the_limit():
    clock = Clock()
    keys, db = await ready(row(per_minute=1), clock=clock)
    keys.authenticate(KEY, operation="/a")
    for _ in range(5):
        refused(keys, operation="/a")
    await keys.flush()
    assert db.usage == {(1, date(2026, 12, 23), "/a"): [1, 5]}
    assert db.counters[1]["day_count"] == 1


@sync
async def test_limit_continues_after_a_restart():
    clock = Clock()
    keys, db = await ready(row(per_day=3), clock=clock)
    keys.authenticate(KEY), keys.authenticate(KEY)
    await keys.stop()
    again = store(db, clock)
    await again.refresh()
    again.authenticate(KEY)
    assert refused(again).reason == "limit"


@sync
async def test_workers_share_the_limit_after_each_sync():
    clock = Clock()
    db = FakeDatabase(row(per_day=10))
    workers = [store(db, clock), store(db, clock)]
    for worker in workers:
        await worker.refresh()
    for _ in range(4):
        for worker in workers:
            worker.authenticate(KEY)
    for worker in workers:
        await worker.flush()
    for worker in workers:
        await worker.refresh()
    passed = 0
    for worker in workers:
        with contextlib.suppress(ApiKeyRejected):
            while True:
                worker.authenticate(KEY)
                passed += 1
    assert passed == 4
    for worker in workers:
        await worker.flush()
    for worker in workers:
        await worker.refresh()
        assert refused(worker).reason == "limit"


@sync
async def test_counts_survive_a_failed_write_exactly_once():
    keys, db = await ready(row(per_day=100))
    for _ in range(3):
        keys.authenticate(KEY, operation="/a")
    db.down = True
    assert not await keys.flush() and not await keys.flush()
    keys.authenticate(KEY, operation="/a")
    db.down = False
    assert await keys.flush() and await keys.flush() and await keys.refresh()
    assert db.usage == {(1, date(2026, 12, 23), "/a"): [4, 0]} and db.counters[1]["day_count"] == 4
    assert keys._meters[1].day_seen == 4 and keys._meters[1].day_new == 0


@sync
async def test_requests_during_a_write_or_read_are_not_lost_or_counted_twice():
    db = FakeDatabase(row(per_day=100))
    keys = store(db)
    await keys.refresh()
    gate, entered = asyncio.Event(), asyncio.Event()
    original = keys._write

    async def slow(*args):
        entered.set()
        await gate.wait()
        await original(*args)

    keys._write = slow
    keys.authenticate(KEY, operation="/a")
    writing = asyncio.create_task(keys.flush())
    await entered.wait()
    keys.authenticate(KEY, operation="/a")
    assert await keys.refresh()  # 쓰는 중의 합계는 믿지 않는다
    meter = keys._meters[1]
    assert meter.day_seen + meter.day_sent + meter.day_new == 2
    gate.set()
    assert await writing and await keys.flush() and await keys.refresh()
    assert meter.day_seen == 2 and db.usage[1, date(2026, 12, 23), "/a"] == [2, 0]


@sync
async def test_cancelled_write_keeps_the_counts():
    db = FakeDatabase(row())
    keys = store(db)
    await keys.refresh()
    keys.authenticate(KEY)
    db.hang = True
    writing = asyncio.create_task(keys.flush())
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    writing.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await writing
    db.hang = False
    assert await keys.flush() and db.counters[1]["day_count"] == 1


@sync
async def test_day_changes_while_writing():
    clock = Clock()
    clock.at = datetime(2026, 12, 23, 23, 59, 59, tzinfo=KST).timestamp()
    db = FakeDatabase(row(per_day=2))
    keys = store(db, clock)
    await keys.refresh()
    keys.authenticate(KEY)
    original = keys._write

    async def slow(*args):
        clock.advance(2)
        keys.authenticate(KEY)  # 새 날의 첫 호출
        await original(*args)

    keys._write = slow
    await keys.flush()
    keys._write = original
    await keys.flush()
    days = {day: counts[0] for (_, day, _), counts in db.usage.items()}
    assert days == {date(2026, 12, 23): 1, date(2026, 12, 24): 1}
    await keys.refresh()
    assert keys.authenticate(KEY) and refused(keys).reason == "limit"


@sync
async def test_memory_is_bounded_when_the_database_stays_down(monkeypatch):
    monkeypatch.setattr(runtime, "MAX_PENDING_USAGE", 3)
    keys, db = await ready(row())
    for number in range(50):
        keys.authenticate(KEY, operation=f"/route-{number}")
    assert len(keys._usage) == 3
    await keys.flush()
    assert sum(counts[0] for counts in db.usage.values()) == 50


@sync
async def test_refresh_budget_includes_initial_read_flush_and_reload(monkeypatch):
    clock = Clock()
    db = FakeDatabase(row(), row(2, OTHER))
    keys = store(db, clock)
    read, write = keys._read, keys._write
    started = clock.mono
    waits = []
    finished = asyncio.Event()

    async def slow_read(conn):
        snapshot = await read(conn)
        clock.advance(0.25)
        return snapshot

    async def slow_write(conn, usage, rows):
        clock.advance(0.75)
        await write(conn, usage, rows)

    async def sleep(delay):
        waits.append(delay)
        if len(waits) == 2:
            finished.set()
            await asyncio.Event().wait()
        clock.advance(delay)

    monkeypatch.setattr(keys, "_read", slow_read)
    monkeypatch.setattr(keys, "_write", slow_write)
    monkeypatch.setattr(asyncio, "sleep", sleep)
    await keys.start()
    try:
        # 첫 조회 직후 다른 프로세스가 한 키를 폐기하고 다른 키의 한도를 줄인다.
        keys.authenticate(OTHER)
        db.rows = [row(2, OTHER, per_day=1)]
        async with asyncio.timeout(2):
            await finished.wait()
        assert waits == [runtime.INTERVAL_SECONDS - 0.25, runtime.INTERVAL_SECONDS - 1.0]
        assert clock.mono - started < 5.0
        assert refused(keys).reason == "invalid"
        assert refused(keys, OTHER).reason == "limit"
        assert db.counters[2]["day_count"] == 1
    finally:
        await keys.stop()


@sync
async def test_late_refresh_yields_once_and_does_not_replay_missed_cycles(monkeypatch):
    clock = Clock()
    keys = store(FakeDatabase(row()), clock)
    waits = []
    finished = asyncio.Event()

    async def sleep(delay):
        waits.append(delay)
        if len(waits) == 3:
            finished.set()
            await asyncio.Event().wait()
        clock.advance(delay)

    async def slow_flush():
        if len(waits) == 1:
            clock.advance(3 * runtime.INTERVAL_SECONDS)
        return True

    monkeypatch.setattr(asyncio, "sleep", sleep)
    monkeypatch.setattr(keys, "flush", slow_flush)
    await keys.start()
    try:
        async with asyncio.timeout(2):
            await finished.wait()
        assert waits == [runtime.INTERVAL_SECONDS, 0, runtime.INTERVAL_SECONDS]
    finally:
        await keys.stop()


@sync
async def test_background_task_writes_and_reads(monkeypatch):
    monkeypatch.setattr(runtime, "INTERVAL_SECONDS", 0.01)
    db = FakeDatabase(row())
    keys = store(db)
    await keys.start()
    await keys.start()
    keys.authenticate(KEY)
    async with asyncio.timeout(5):
        while not db.counters:
            await asyncio.sleep(0.01)
    keys.authenticate(KEY)
    await keys.stop()
    assert db.counters[1]["day_count"] == 2


# ── 값이 드러나지 않음 ───────────────────────────────────────────────────────


@sync
async def test_nothing_shows_the_key_or_its_digest(caplog):
    caplog.set_level(logging.DEBUG)
    keys, db = await ready(row(per_minute=1), fallback_sha256=[digest(OTHER)])
    shown = [repr(keys), repr(keys.authenticate(KEY)), repr(refused(keys)), repr(refused(keys, OTHER)),
             repr(keys._now), repr(next(iter(keys._now.by_digest.values()))), keys.exposition("app").decode()]
    await keys.flush()
    shown += [repr(db.usage), repr(db.counters), caplog.text]
    for text in shown:
        assert not any(secret in text for secret in (KEY, OTHER, digest(KEY), digest(OTHER)))


@sync
async def test_metrics_have_no_key_id():
    keys, _ = await ready(row(7))
    keys.authenticate(KEY)
    refused(keys, OTHER)
    text = keys.exposition("app").decode()
    assert 'app_public_api_key_checks_total{result="accepted"} 1' in text
    assert 'app_public_api_key_checks_total{result="invalid"} 1' in text
    assert "app_public_api_key_ready 1" in text and '"7"' not in text


# ── 관리 API 모델과 사이트 형식 ──────────────────────────────────────────────


@pytest.mark.parametrize(("given", "expected"), [
    ("https://Example.com/", "https://example.com"), ("http://localhost:3000", "http://localhost:3000"),
    ("https://example.com:443", "https://example.com"), ("http://[::1]:80", "http://[::1]"),
])
def test_site_is_normalized(given, expected):
    assert normalize_site(given) == expected


@pytest.mark.parametrize("bad", [
    "example.com", "https://*.example.com", "https://example.com/path", "https://example.com?x=1",
    "https://user@example.com", "ftp://example.com", "https://", "null", "", "https://한글.example",
    "https://example.com:99999", "https://exa mple.com", "https://a.example,https://b.example",
])
def test_site_rejects_anything_wider(bad):
    with pytest.raises(ValueError):
        normalize_site(bad)


def test_issue_request_defaults_to_public_read_and_requires_explicit_limits():
    body = PublicApiKeyIssue.model_validate({"label": " 지도 ", "per_minute": 60, "per_day": None})
    assert (body.label, body.scopes, body.sites, body.expires_at) == ("지도", ["public:read"], [], None)
    for wrong in ({}, {"per_minute": 0}, {"scopes": ["ops:read"]}, {"scopes": []}, {"scopes": ["admin"]},
                  {"sites": ["*"]}, {"expires_at": "2027-01-01T00:00:00"}, {"label": ""}, {"admin": True}):
        base = {"label": "a", "per_minute": 60, "per_day": 100}
        if not wrong:
            base.pop("per_day")
        with pytest.raises(ValidationError):
            PublicApiKeyIssue.model_validate({**base, **wrong})


def test_update_request_tells_no_limit_from_not_sent():
    assert PublicApiKeyUpdate.model_validate({"per_day": None}).changes == {"per_day": None}
    body = PublicApiKeyUpdate.model_validate({"per_minute": 5, "sites": ["https://A.example/"]})
    assert body.changes == {"per_minute": 5, "sites": ["https://a.example"]}
    for wrong in ({}, {"sites": []}, {"sites": None}, {"per_day": 0}, {"scopes": ["public:read"]}, {"state": "active"}):
        with pytest.raises(ValidationError):
            PublicApiKeyUpdate.model_validate(wrong)


def test_only_the_issue_response_has_the_value():
    now = datetime(2026, 12, 23, tzinfo=UTC)
    record = PublicApiKeyRecord(
        id="1", label="지도", key_hint=KEY[-6:], state="active", scopes=("public:read",), created_at=now,
        created_by="admin", expires_at=now + timedelta(days=1), revoked_at=None, revoked_by=None,
        per_minute=60, per_day=None, sites=())
    assert KEY not in repr(IssuedKey(KEY, record)) and KEY not in key_item(record).model_dump_json()
    issued = PublicApiKeyIssued(api_key=KEY, item=key_item(record, now=now))
    assert KEY not in repr(issued) and issued.item.status == "active"
    assert key_item(record, now=now + timedelta(days=1)).status == "expired"


@sync
async def test_more_keys_than_route_slots_keep_every_count_and_release_meters():
    values = [f"synthetic-test-key-{i:015d}" for i in range(runtime.MAX_PENDING_USAGE + 2)]
    keys, db = await ready(*(row(i, v, per_day=1) for i, v in enumerate(values)))
    calls = db.calls
    for value in values:
        keys.authenticate(value, operation="/route")
        assert refused(keys, value, operation="/route").reason == "limit"
    assert db.calls == calls
    assert len(keys._usage) <= runtime.MAX_PENDING_USAGE
    assert await keys.flush()
    assert len(db.usage) == len(values)
    assert all(counts == [1, 1] for counts in db.usage.values())
    db.rows.clear()
    assert await keys.refresh() and not keys._meters
    assert refused(keys, values[-1]).reason == "invalid"
    assert await keys.refresh() and not keys._meters  # 당일 DB 합계도 폐기된 키를 되살리지 않는다.


@sync
async def test_expired_and_old_window_meters_do_not_collect_forever():
    clock = Clock()
    until = datetime.fromtimestamp(START + 60, UTC)
    keys, db = await ready(row(expires_at=until), row(2, OTHER, per_day=1), clock=clock)
    keys.authenticate(KEY)
    keys.authenticate(OTHER)
    assert await keys.flush()
    clock.advance(60)
    assert await keys.refresh() and set(keys._meters) == {2}
    assert refused(keys).reason == "expired" and refused(keys, OTHER).reason == "limit"
    assert await keys.flush()
    clock.advance(86400)
    assert await keys.refresh() and not keys._meters
    assert keys.authenticate(OTHER)


@pytest.mark.parametrize("outcome", ["commit", "rollback", "cancel"])
@sync
async def test_draining_full_usage_during_revocation(monkeypatch, outcome):
    """쓰기 중의 재요청과 한도 거절은 폐기해도 각각 한 번만 쓴다."""
    monkeypatch.setattr(runtime, "MAX_PENDING_USAGE", 1)
    keys, db = await ready(row(per_day=2), row(2, OTHER, per_day=2))
    entered, resume = asyncio.Event(), asyncio.Event()
    write = keys._write

    async def blocked(*args):
        entered.set()
        await resume.wait()
        if outcome == "rollback":
            raise ConnectionError
        await write(*args)

    for value in (KEY, OTHER):
        keys.authenticate(value, operation="/one")
    keys._write = blocked
    writing = asyncio.create_task(keys.flush())
    await entered.wait()
    for value in (KEY, OTHER):
        keys.authenticate(value, operation="/one")
        assert refused(keys, value, operation="/two").reason == "limit"
    db.rows.clear()
    assert await keys.refresh() and refused(keys).reason == "invalid"
    assert set(keys._meters) == {1, 2}
    if outcome == "cancel":
        writing.cancel()
        with pytest.raises(asyncio.CancelledError):
            await writing
    else:
        resume.set()
        assert await writing is (outcome == "commit")
    assert len(keys._usage) == 1 and len(keys._overflow) == 2
    assert await keys.refresh() and set(keys._meters) == {1, 2}
    keys._write = write
    assert all(await asyncio.gather(keys.flush(), keys.flush()))
    assert not keys._meters and not keys._usage and not keys._overflow
    assert await keys.refresh() and not keys._meters
    assert {i: counts["day_count"] for i, counts in db.counters.items()} == {1: 2, 2: 2}
    day = date(2026, 12, 23)
    assert db.usage == {
        (1, day, "/one"): [2, 0], (1, day, "(기타)"): [0, 1], (2, day, "(기타)"): [2, 1],
    }


@sync
async def test_prolonged_write_failure_caps_key_day_rows_without_dropping_requests(monkeypatch):
    monkeypatch.setattr(runtime, "MAX_PENDING_USAGE", 1)
    clock = Clock()
    keys, db = await ready(row(), clock=clock)
    keys.authenticate(KEY, operation="/first")
    for _ in range(2):
        db.down = True
        for n in range(30):
            keys.authenticate(KEY, operation=f"/r{n}")
        assert not await keys.flush()
        clock.advance(86400)
        db.down = False
        assert await keys.refresh()
    assert refused(keys, operation="/new-day").reason == "unavailable"
    assert len(keys._usage) == 1 and len(keys._overflow) == 2
    assert await keys.flush()
    assert keys.authenticate(KEY, operation="/new-day") and await keys.flush()
    assert sorted((day.day, *counts) for (_, day, _), counts in db.usage.items()) == [
        (23, 1, 0), (23, 30, 0), (24, 30, 0), (25, 1, 0),
    ]
