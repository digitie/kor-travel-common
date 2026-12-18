# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""고아 run 단일 닫기 — 실제 `PostgresRunStorage`의 연결·dialect·advisory lock(KT_OPS_PG_DSN)."""

from __future__ import annotations

import os
import secrets
from types import SimpleNamespace as NS

import pytest

pytest.importorskip("dagster_postgres")

from dagster import DagsterRunStatus  # noqa: E402
from dagster_postgres import PostgresRunStorage  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from kortravelcommon import dagster_recovery  # noqa: E402

pytestmark = [pytest.mark.pg]


@pytest.fixture
def run_storage():
    base = make_url(os.environ["KT_OPS_PG_DSN"]).set(drivername="postgresql+psycopg2")
    name = "ktorphan_" + secrets.token_hex(4)
    admin = create_engine(base, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    url = base.set(database=name)
    storage = PostgresRunStorage(url.render_as_string(hide_password=False).replace(
        "postgresql+psycopg2://", "postgresql://"))
    try:
        yield storage, create_engine(url, isolation_level="AUTOCOMMIT")
    finally:
        storage.dispose()
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


def test_real_postgres_run_storage_serializes_the_close(run_storage):
    storage, engine = run_storage
    reported = []
    row = NS(dagster_run=NS(run_id="r1", status=DagsterRunStatus.STARTED), start_time=10.0)
    instance = NS(
        run_storage=storage,
        get_run_record_by_id=lambda _: row,
        report_run_failed=lambda run, *rest: reported.append(run.run_id),
    )

    def close():
        return dagster_recovery.close_orphan_run(
            instance, "r1", start_time=10.0,
            still_orphan=lambda r: r.dagster_run.status == DagsterRunStatus.STARTED, message="m",
        )

    key = {"cls": dagster_recovery.ORPHAN_CLOSE_LOCK_CLASS,
           "key": dagster_recovery._orphan_lock_key("r1")}
    with engine.connect() as other:
        # 다른 정산기가 같은 run을 닫는 중이면 건너뛴다.
        assert other.execute(text("SELECT pg_try_advisory_lock(:cls, :key)"), key).scalar()
        assert close() is False
        assert other.execute(text("SELECT pg_advisory_unlock(:cls, :key)"), key).scalar()
    assert close() is True
    assert reported == ["r1"]
    # 닫은 뒤 잠금이 풀려 있다(새는 잠금 없음).
    with engine.connect() as other:
        assert other.execute(text("SELECT pg_try_advisory_lock(:cls, :key)"), key).scalar()
        other.execute(text("SELECT pg_advisory_unlock(:cls, :key)"), key)


def test_lock_is_released_when_report_raises(run_storage):
    storage, engine = run_storage
    row = NS(dagster_run=NS(run_id="r2", status=DagsterRunStatus.STARTED), start_time=1.0)

    def boom(*_):
        raise RuntimeError("storage down")

    instance = NS(run_storage=storage, get_run_record_by_id=lambda _: row, report_run_failed=boom)
    with pytest.raises(RuntimeError):
        dagster_recovery.close_orphan_run(
            instance, "r2", start_time=1.0, still_orphan=lambda r: True, message="m"
        )
    key = {"cls": dagster_recovery.ORPHAN_CLOSE_LOCK_CLASS,
           "key": dagster_recovery._orphan_lock_key("r2")}
    with engine.connect() as other:
        assert other.execute(text("SELECT pg_try_advisory_lock(:cls, :key)"), key).scalar()
        other.execute(text("SELECT pg_advisory_unlock(:cls, :key)"), key)
