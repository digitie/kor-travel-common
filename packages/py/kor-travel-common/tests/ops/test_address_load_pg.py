# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""공용 주소 갱신 job의 DB 사용이 그 실행의 부하로 세지는지 실제 PostgreSQL 18에서 본다."""

from __future__ import annotations

import os
import secrets
from datetime import UTC, datetime

import pytest
from sqlalchemy import MetaData, text

pytest.importorskip("dagster")
pytest.importorskip("psycopg2")

from dagster import OpExecutionContext  # noqa: E402

from kortravelcommon.address_dagster import address_refresh_definitions  # noqa: E402
from kortravelcommon.collection_load import collection_load_tables  # noqa: E402
from kortravelcommon.collection_sampler import CollectionSampler, _Run  # noqa: E402
from kortravelcommon.reverse_address import address_engine  # noqa: E402

pytestmark = pytest.mark.pg


def test_database_work_of_the_address_job_is_counted() -> None:
    dsn = os.environ.get("KT_OPS_PG_DSN")
    if not dsn:
        pytest.skip("KT_OPS_PG_DSN이 없습니다.")
    observer, table = address_engine(dsn), f"t_{secrets.token_hex(4)}"
    sampler = CollectionSampler(lambda: observer, collection_load_tables(MetaData()))
    seen = {}

    def run(force: bool) -> dict:
        context = OpExecutionContext.get()
        mine = _Run(context.run_id, context.job_name, 1, datetime.now(UTC))
        sampler._runs[1] = mine
        worker = address_engine(dsn)  # 앱이 하는 것처럼 실행 안에서 만든다.
        try:
            with worker.begin() as conn:
                conn.execute(text(
                    f"CREATE TABLE {table} AS SELECT generate_series(1, 20000) AS n"  # noqa: S608
                ))
                conn.execute(text("SELECT pg_stat_force_next_flush()"))
            with observer.connect() as conn:
                sampler._read_sessions(conn, 1.0)
        finally:
            with worker.begin() as conn:
                conn.execute(text(f"DROP TABLE IF EXISTS {table}"))
            worker.dispose()
        seen["sessions"], seen["wal"] = mine.sessions[0], mine.sample().db_wal_bytes
        return {"status": "success"}

    job, _ = address_refresh_definitions(
        project="fixture", location_name="fixture-location", run=run, pending=lambda: True
    )
    try:
        assert job.execute_in_process().success
    finally:
        observer.dispose()
    assert seen["sessions"] == 1 and seen["wal"] > 100_000
