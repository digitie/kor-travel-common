# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""앱별 표나 권한 없이 운영 로그 엔진의 공개 계약을 검증한다."""

from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine

from kortravelcommon.ops.cursor import CursorCodec, CursorTampered, query_fingerprint
from kortravelcommon.ops.log_query import LogQuery, LogQueryEngine, LogSearchLimitError

_CODEC = CursorCodec({"test": b"x" * 32}, "test")
_ENGINE = LogQueryEngine(
    rows_sql="SELECT * FROM entries",
    timeline_sql="""
        SELECT at, kind, ref, 'INFO' AS level, summary, 'GET' AS method, '/local' AS route,
               200 AS status, 17 AS duration_ms
        FROM trace WHERE rid = :rid
    """,
    redact_extra=lambda value: value.replace("local", "가림"),
)


class Database:
    """SQLite에서 실제 정렬·필터·한도를 실행하고 스트림 소비량을 기록한다."""

    def __init__(self, connection):
        self.connection = connection
        self.consumed = []

    @asynccontextmanager
    async def connect(self):
        yield self

    async def execute(self, sql, params):
        bindings = {
            key: str(value) if isinstance(value, datetime) else value
            for key, value in params.items()
        }
        return self.connection.execute(sql, bindings)

    @asynccontextmanager
    async def stream(self, sql, params):
        async def iterate():
            for row in await self.execute(sql, params):
                self.consumed.append(row.log_id)
                yield row

        yield iterate()


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    with engine.connect() as conn:
        conn.exec_driver_sql(
            "CREATE TABLE entries(log_id, at, source, level, logger, event, message, "
            "request_id, run_id)"
        )
        at = datetime.now(UTC) - timedelta(minutes=2)
        conn.exec_driver_sql(
            "INSERT INTO entries VALUES "
            "('b', ?, 'system', 'WARNING', NULL, 'start', 'token=private', 'r1', NULL),"
            "('a', ?, 'run', 'ERROR', 'module', NULL, '100%_!', NULL, 'job'),"
            "('c', ?, 'system', 'ERROR', 'local', 'local', 'local', 'r1', NULL),"
            "('d', ?, 'audit', 'DEBUG', NULL, NULL, 'older', NULL, NULL)",
            (str(at), str(at), str(at), str(at - timedelta(minutes=18))),
        )
        conn.exec_driver_sql("CREATE TABLE trace(rid, at, kind, ref, summary)")
        conn.exec_driver_sql(
            "INSERT INTO trace VALUES ('r1', ?, 'request', 'internal', 'local'),"
            "('r1', ?, 'log', 'b', 'token=private'), ('other', ?, 'log', 'c', 'other')",
            (str(at), str(at), str(at)),
        )
        yield Database(conn)
    engine.dispose()


@pytest.mark.anyio
@pytest.mark.parametrize("totals", [True, False])
async def test_order_anchor_and_optional_totals(db, totals):
    reader = replace(_ENGINE, include_totals=totals)
    query = LogQuery(minutes=15, source="system", min_level="WARNING", page_size=1)
    first, page = await reader.read_logs(db, "app", _CODEC, query)
    assert [item.log_id for item in first.items] == ["c"]
    if totals:
        assert first.counts.model_dump() == dict(all=3, system=2, run=1, audit=0, request=0)
        assert page["total"] == 2
    else:
        assert "counts" not in first.model_dump(exclude_unset=True) and "total" not in page
    db.connection.exec_driver_sql(
        "INSERT INTO entries VALUES ('z', ?, 'system', 'ERROR', NULL, NULL, 'new', NULL, NULL)",
        (str(datetime.now(UTC)),),
    )
    query.cursor = page["next_cursor"]
    second, end = await reader.read_logs(db, "app", _CODEC, query)
    assert [item.log_id for item in second.items] == ["b"]
    assert end["next_cursor"] is None and second.counts == first.counts
    query.cursor = second.first_cursor
    assert await reader.read_logs(db, "app", _CODEC, query) == (first, page)


@pytest.mark.anyio
@pytest.mark.parametrize("source,term", [("all", ""), ("system", ""), ("all", "r1")])
async def test_replay_excludes_late_writes_above_first_visible_key(db, source, term):
    query = LogQuery(source=source, q=term, page_size=1)
    fp = query_fingerprint("at_log_id_desc", query.model_dump(exclude={"cursor"}))

    def insert(log_id, at, source):
        db.connection.exec_driver_sql(
            "INSERT INTO entries VALUES (?, ?, ?, 'INFO', NULL, NULL, 'test', 'r1', NULL)",
            (log_id, str(at), source),
        )

    newer = datetime.now(UTC) - timedelta(seconds=10)
    if source == "system":
        insert("other-source", newer, "run")
    if term:
        db.connection.exec_driver_sql(
            "INSERT INTO entries VALUES ('hidden', ?, 'system', 'INFO', NULL, NULL, "
            "'token=r1', NULL, NULL)",
            (str(newer),),
        )
    first, page = await _ENGINE.read_logs(db, "app", _CODEC, query)
    assert first.items[0].log_id == "c"
    # 첫 조회 시각보다 과거이지만 첫 행보다 앞에 정렬되는 두 건이다.
    insert("late", newer, "system")
    insert("z", first.items[0].at, "system")
    query.cursor = page["next_cursor"]
    second, end = await _ENGINE.read_logs(db, "app", _CODEC, query)
    assert second.items[0].log_id == "b" and second.first_cursor == first.first_cursor
    assert second.counts == first.counts and end.get("total") == page.get("total")
    query.cursor = second.first_cursor
    assert await _ENGINE.read_logs(db, "app", _CODEC, query) == (first, page)
    for cursor in (first.first_cursor, page["next_cursor"]):
        key = _CODEC.decode(cursor, kind="ops.logs", fingerprint=fp)
        assert (
            key["top"]["log_id"] == "c"
            and datetime.fromisoformat(key["top"]["at"]) == first.items[0].at
        )
        assert "hidden" not in str(key) and "other-source" not in str(key)


@pytest.mark.anyio
async def test_legacy_cursors_and_empty_page_keep_anchor_without_inventing_top(db):
    query = LogQuery(page_size=1)
    fp = query_fingerprint("at_log_id_desc", query.model_dump(exclude={"cursor"}))
    anchor = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    query.cursor = _CODEC.encode(kind="ops.logs", fingerprint=fp, key={"anchor": anchor})
    first, page = await _ENGINE.read_logs(db, "app", _CODEC, query)
    assert _CODEC.decode(first.first_cursor, kind="ops.logs", fingerprint=fp)["anchor"] == anchor
    key = {"anchor": anchor, "at": first.items[0].at.isoformat(), "log_id": "c"}
    query.cursor = _CODEC.encode(kind="ops.logs", fingerprint=fp, key=key)
    second, _ = await _ENGINE.read_logs(db, "app", _CODEC, query)
    assert second.items[0].log_id == "b"
    query.cursor = second.first_cursor
    assert await _ENGINE.read_logs(db, "app", _CODEC, query) == (first, page)
    query = LogQuery(q="missing")
    empty, page = await _ENGINE.read_logs(db, "app", _CODEC, query)
    fp = query_fingerprint("at_log_id_desc", query.model_dump(exclude={"cursor"}))
    assert not empty.items and page["next_cursor"] is None
    assert set(_CODEC.decode(empty.first_cursor, kind="ops.logs", fingerprint=fp)) == {"anchor"}


@pytest.mark.anyio
async def test_time_level_and_empty_source_counts(db):
    for query, expected in (
        (LogQuery(minutes=15), ["c", "b", "a"]),
        (LogQuery(min_level="ERROR"), ["c", "a"]),
        (LogQuery(), ["c", "b", "a", "d"]),
    ):
        data, page = await _ENGINE.read_logs(db, "app", _CODEC, query)
        assert [item.log_id for item in data.items] == expected
        assert page["total"] == len(expected)
    data, page = await _ENGINE.read_logs(db, "app", _CODEC, LogQuery(source="request"))
    assert not data.items and data.counts.all == 4 and page["total"] == 0


@pytest.mark.anyio
async def test_cursor_checks_filter_signature_and_key_before_connecting(db):
    query = LogQuery(page_size=1)
    _, page = await _ENGINE.read_logs(db, "app", _CODEC, query)
    cursor = page["next_cursor"]
    fingerprint = query_fingerprint("at_log_id_desc", query.model_dump(exclude={"cursor"}))
    invalid_key = _CODEC.encode(kind="ops.logs", fingerprint=fingerprint, key={"log_id": "a"})
    for invalid in (
        LogQuery(cursor=cursor, page_size=2),
        LogQuery(cursor=cursor, page_size=1, q="other"),
        LogQuery(cursor=cursor, page_size=1, source="system"),
        LogQuery(cursor=cursor + "x", page_size=1),
        LogQuery(cursor=invalid_key, page_size=1),
    ):
        with pytest.raises(CursorTampered):
            await _ENGINE.read_logs(None, "app", _CODEC, invalid)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("term", "ids"),
    [
        ("private", []),
        ("local", []),
        ("가림", ["c"]),
        (" REDACTED ", ["b"]),
        ("start", ["b"]),
        ("MODULE", ["a"]),
        ("%_!", ["a"]),
        ("job", ["a"]),
    ],
)
async def test_search_matches_only_visible_values(db, term, ids):
    data, page = await _ENGINE.read_logs(db, "app", _CODEC, LogQuery(q=term))
    assert [item.log_id for item in data.items] == ids
    assert "counts" not in data.model_dump(exclude_unset=True)
    assert page == {"page_size": 9, "next_cursor": None}


@pytest.mark.anyio
async def test_window_is_independent_of_hidden_matches_and_stops_after_lookahead(db):
    reader = replace(_ENGINE, search_window=2)
    for term in ("missing", "private"):
        with pytest.raises(LogSearchLimitError):
            await reader.read_logs(db, "app", _CODEC, LogQuery(q=term))
    db.consumed.clear()
    query = LogQuery(q="r1", page_size=1, minutes=15)
    data, page = await reader.read_logs(db, "app", _CODEC, query)
    assert db.consumed == ["c", "b"] and [item.log_id for item in data.items] == ["c"]
    # 한도만큼만 남았으면 마지막 일치를 확정한다.
    query.cursor = page["next_cursor"]
    data, page = await reader.read_logs(db, "app", _CODEC, query)
    assert [item.log_id for item in data.items] == ["b"] and page["next_cursor"] is None


@pytest.mark.anyio
async def test_http_summary_requires_one_request_and_complete_timeline(db):
    data, truncated = await _ENGINE.read_timeline(db, "app", "r1")
    assert not truncated and data.http.route == "/가림"
    assert [item.ref for item in data.items] == ["b", "r1"]
    assert [item.summary for item in data.items] == ["token=[REDACTED]", "가림"]
    short = replace(_ENGINE, timeline_limit=1)
    data, truncated = await short.read_timeline(db, "app", "r1")
    assert truncated and data.http is None and len(data.items) == 1
    db.connection.exec_driver_sql("INSERT INTO trace SELECT * FROM trace WHERE kind='request'")
    data, truncated = await _ENGINE.read_timeline(db, "app", "r1")
    assert not truncated and data.http is None


def test_invalid_limits_and_filters():
    for config in ({"search_window": 0}, {"timeline_limit": -1}):
        with pytest.raises(ValueError):
            replace(_ENGINE, **config)
    for filters in ({"minutes": 30}, {"page_size": 201}, {"q": "\n"}, {"source": "unknown"}):
        with pytest.raises(ValidationError):
            LogQuery(**filters)


@pytest.mark.anyio
async def test_multibyte_upper_and_seek_ids_round_trip(db):
    for old, prefix in (("c", "다"), ("b", "나")):
        db.connection.exec_driver_sql(
            "UPDATE entries SET log_id=? WHERE log_id=?", (prefix + "🗺" * 255, old)
        )
    query = LogQuery(page_size=2)
    first, page = await _ENGINE.read_logs(db, "app", _CODEC, query)
    assert 2048 < len(page["next_cursor"]) <= 5120
    query.cursor = page["next_cursor"]
    second, _ = await _ENGINE.read_logs(db, "app", _CODEC, query)
    assert second.items[0].log_id == "a"
    query.cursor = second.first_cursor
    assert await _ENGINE.read_logs(db, "app", _CODEC, query) == (first, page)
    with pytest.raises(ValueError, match="커서 크기"):
        _CODEC.encode(kind="ops.logs", fingerprint="fp", key="x" * 5120)
    with pytest.raises(CursorTampered):
        other = _CODEC.encode(kind="ops.runs", fingerprint="fp", key="x" * 2048)
        _CODEC.decode(other, kind="ops.runs", fingerprint="fp")
