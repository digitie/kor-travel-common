# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""고아 run 정산의 단일 닫기 — heartbeat reaper와 recovery sensor가 같은 run을 두 번 닫지 않는다."""

from __future__ import annotations

from contextlib import contextmanager
from types import SimpleNamespace as NS

import pytest

dagster = pytest.importorskip("dagster")

from dagster import DagsterRunStatus  # noqa: E402

from kortravelcommon import dagster_heartbeat, dagster_recovery  # noqa: E402


def _record(run_id="r1", status=DagsterRunStatus.STARTED, start=100.0):
    return NS(dagster_run=NS(run_id=run_id, status=status), start_time=start)


class _Conn:
    def __init__(self, dialect: str, acquired: bool, log: list) -> None:
        self.dialect = NS(name=dialect)
        self._acquired = acquired
        self._log = log

    def execute(self, statement, params):
        sql = str(statement)
        self._log.append((sql, dict(params)))
        return NS(scalar=lambda: self._acquired if "try_advisory_lock" in sql else True)


class _Instance:
    def __init__(self, rows, *, dialect="postgresql", acquired=True):
        self.rows = dict(rows)
        self.reported: list = []
        self.sql: list = []

        @contextmanager
        def connect():
            yield _Conn(dialect, acquired, self.sql)

        self.run_storage = NS(connect=connect)

    def get_run_record_by_id(self, run_id):
        return self.rows.get(run_id)

    def report_run_failed(self, run, message, *rest):
        self.reported.append((run.run_id, message, rest))
        self.rows[run.run_id] = _record(run.run_id, DagsterRunStatus.FAILURE,
                                        self.rows[run.run_id].start_time)


def _started(record):
    return record.dagster_run.status == DagsterRunStatus.STARTED


def test_close_once_and_second_closer_sees_terminal():
    instance = _Instance({"r1": _record()})
    assert dagster_recovery.close_orphan_run(
        instance, "r1", start_time=100.0, still_orphan=_started, message="m"
    )
    # 두 번째 정산기(다른 쪽)는 다시 읽어 이미 끝난 run을 건너뛴다.
    assert not dagster_recovery.close_orphan_run(
        instance, "r1", start_time=100.0, still_orphan=_started, message="m"
    )
    assert [r[0] for r in instance.reported] == ["r1"]
    locks = [sql for sql, _ in instance.sql if "advisory" in sql]
    assert locks == [
        "SELECT pg_try_advisory_lock(CAST(:cls AS int4), CAST(:key AS int4))",
        "SELECT pg_advisory_unlock(CAST(:cls AS int4), CAST(:key AS int4))",
    ] * 2
    cls = {params["cls"] for _, params in instance.sql}
    assert cls == {dagster_recovery.ORPHAN_CLOSE_LOCK_CLASS}
    assert all(-(2**31) <= params["key"] < 2**31 for _, params in instance.sql)


def test_busy_lock_skips_without_reading_or_reporting():
    instance = _Instance({"r1": _record()}, acquired=False)
    instance.get_run_record_by_id = lambda _: pytest.fail("잠금을 못 잡으면 읽지 않는다")
    assert not dagster_recovery.close_orphan_run(
        instance, "r1", start_time=100.0, still_orphan=_started, message="m"
    )
    assert not instance.reported
    assert not any("unlock" in sql for sql, _ in instance.sql)


@pytest.mark.parametrize(
    "row", [None, _record(start=99.0), _record(status=DagsterRunStatus.SUCCESS)]
)
def test_changed_run_is_not_closed(row):
    instance = _Instance({"r1": row} if row else {})
    assert not dagster_recovery.close_orphan_run(
        instance, "r1", start_time=100.0, still_orphan=_started, message="m"
    )
    assert not instance.reported


def test_non_postgres_storage_rereads_without_lock():
    instance = _Instance({"r1": _record()}, dialect="sqlite")
    assert dagster_recovery.close_orphan_run(
        instance, "r1", start_time=100.0, still_orphan=_started, message="m",
        failure_data="data",
    )
    assert instance.reported == [("r1", "m", ("data",))]
    assert not instance.sql
    no_storage = _Instance({"r1": _record()})
    del no_storage.run_storage
    assert dagster_recovery.close_orphan_run(
        no_storage, "r1", start_time=100.0, still_orphan=_started, message="m"
    )


def test_heartbeat_reaper_uses_the_shared_close(monkeypatch):
    rows = {
        "old": _record("old", start=10.0),
        "new": _record("new", start=500.0),
        "gone": _record("gone", start=20.0),
    }
    instance = _Instance(rows)
    # reaper가 목록을 읽은 뒤 recovery sensor가 먼저 닫았다.
    instance.rows["gone"] = _record("gone", DagsterRunStatus.FAILURE, 20.0)
    instance.get_run_records = lambda **_: [rows["old"], rows["new"], _record("gone", start=20.0)]

    @contextmanager
    def get():
        yield instance

    monkeypatch.setattr(dagster.DagsterInstance, "get", staticmethod(get))
    assert dagster_heartbeat.reap_orphan_runs("loc", since=100.0) == ["old"]
    assert [r[0] for r in instance.reported] == ["old"]


def test_heartbeat_reaper_retries_when_another_closer_holds_the_lock(monkeypatch):
    rows = {"old": _record("old", start=10.0)}
    instance = _Instance(rows, acquired=False)
    instance.get_run_records = lambda **_: [rows["old"]]

    @contextmanager
    def get():
        yield instance

    monkeypatch.setattr(dagster.DagsterInstance, "get", staticmethod(get))
    with pytest.raises(RuntimeError, match="retry later"):
        dagster_heartbeat.reap_orphan_runs("loc", since=100.0)
    assert not instance.reported
    assert dagster_recovery.close_orphan_run_outcome(
        instance, "old", start_time=10.0, still_orphan=_started, message="m"
    ) == "busy"
