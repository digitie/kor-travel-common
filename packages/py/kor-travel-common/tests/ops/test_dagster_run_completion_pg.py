# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""run 완주 게이트의 SQL을 실제 PostgreSQL에서 돌린다(탐침 launch는 대역).

Dagster metadata 표의 쓰는 열만 만든다. 게이트 run·tag 없는 탐침·다른 location run은 하한에서
빠지고, 자기 상한을 넘긴 STARTED run만 멈춤으로 잡힌다.
"""

from __future__ import annotations

import os
import uuid

import pytest

pytestmark = pytest.mark.pg

from kortravelcommon import dagster_run_completion as gate_module  # noqa: E402

DSN = os.environ.get("KT_OPS_PG_DSN", "")
CONFIG = {
    "local_artifact_storage": {"config": {"base_dir": "/opt/dagster/state/artifacts"}},
    "compute_logs": {"config": {"base_dir": "/opt/dagster/state/compute_logs"}},
    "storage": {"postgres": {"should_autocreate_tables": False}},
    "run_monitoring": {"enabled": True, "max_runtime_seconds": 21600,
                       "start_timeout_seconds": 300, "cancel_timeout_seconds": 300},
    "concurrency": {"runs": {"max_concurrent_runs": 10}},
}
SCHEMA = """
CREATE TABLE runs (run_id text PRIMARY KEY, pipeline_name text, status text,
  start_time double precision, create_timestamp timestamp, update_timestamp timestamp);
CREATE TABLE run_tags (run_id text, key text, value text);
CREATE TABLE event_logs (id serial PRIMARY KEY);
CREATE TABLE daemon_heartbeats (daemon_type text UNIQUE, timestamp timestamp);
"""


@pytest.fixture
def database():
    sqlalchemy = pytest.importorskip("sqlalchemy")
    pytest.importorskip("psycopg2")
    base = sqlalchemy.engine.make_url(DSN).set(drivername="postgresql+psycopg2")
    name = f"ktgate_{uuid.uuid4().hex[:12]}"
    admin = sqlalchemy.create_engine(base, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.exec_driver_sql(f'CREATE DATABASE "{name}"')
    url = base.set(database=name)
    engine = sqlalchemy.create_engine(url)
    with engine.begin() as conn:
        conn.exec_driver_sql(SCHEMA)
    try:
        yield url.render_as_string(hide_password=False), engine
    finally:
        engine.dispose()
        with admin.connect() as conn:
            conn.exec_driver_sql(f'DROP DATABASE "{name}" WITH (FORCE)')
        admin.dispose()


def _run(conn, run_id, job, status, *, location="loc", tags=(), started_ago=60):
    conn.exec_driver_sql(
        "INSERT INTO runs VALUES (%(id)s, %(job)s, %(status)s,"
        " extract(epoch from now()) - %(ago)s, now() - interval '1 hour', now())",
        {"id": run_id, "job": job, "status": status, "ago": started_ago},
    )
    for key, value in [(".dagster/repository", f"__repository__@{location}"), *tags]:
        conn.exec_driver_sql(
            "INSERT INTO run_tags VALUES (%(id)s, %(k)s, %(v)s)",
            {"id": run_id, "k": key, "v": value},
        )


def _gate(monkeypatch, dsn):
    target = gate_module.GateTarget(location="loc", probe_job="probe", gate_tag="app.gate")
    monkeypatch.setattr(gate_module, "_selector_for", lambda endpoint, t: {"jobName": t.probe_job})
    monkeypatch.setattr(gate_module, "_launch_probe", lambda endpoint, selector, t: "probe-run")
    return gate_module.run_gate(target, dsn=dsn, endpoint="http://x", config=CONFIG,
                                timeout_seconds=5, poll_seconds=0.1)


def _checks(gate):
    return {check.name: check.ok for check in gate.checks}


def test_floor_excludes_gate_and_untagged_probe_runs(database, monkeypatch) -> None:
    dsn, engine = database
    with engine.begin() as conn:
        _run(conn, "probe-run", "probe", "SUCCESS", tags=[("app.gate", "dagster_run_completion")])
        _run(conn, "manual-probe", "probe", "SUCCESS")  # UI에서 tag 없이 띄운 탐침
        _run(conn, "foreign", "load", "SUCCESS", location="other")
        for daemon in gate_module.REQUIRED_DAEMON_TYPES:
            conn.exec_driver_sql("INSERT INTO daemon_heartbeats VALUES (%(d)s, now())",
                                 {"d": daemon})
    gate, population, probe = _gate(monkeypatch, dsn)
    checks = _checks(gate)
    assert probe["status"] == "SUCCESS" and checks["probe/reaches-success"]
    assert population["runs_observed_excluding_gate"] == 0
    assert not checks["floor/runs-observed"]
    with engine.begin() as conn:
        _run(conn, "real", "load", "SUCCESS")
    gate, population, _ = _gate(monkeypatch, dsn)
    assert population["runs_observed_excluding_gate"] == 1
    assert gate.failed == []


def test_stuck_runs_and_stale_daemons(database, monkeypatch) -> None:
    dsn, engine = database
    with engine.begin() as conn:
        _run(conn, "probe-run", "probe", "SUCCESS", tags=[("app.gate", "x")])
        _run(conn, "long", "load", "STARTED", tags=[("dagster/max_runtime", "60")],
             started_ago=60 + 601)
        _run(conn, "fine", "load", "STARTED", tags=[("dagster/max_runtime", "7200")],
             started_ago=3600)
        _run(conn, "foreign-long", "load", "STARTED", location="other", started_ago=10**6)
        conn.exec_driver_sql("INSERT INTO daemon_heartbeats VALUES ('SENSOR', now()),"
                             " ('SCHEDULER', now() - interval '2 hours')")
    gate, population, _ = _gate(monkeypatch, dsn)
    failed = {check.name: check for check in gate.failed}
    assert failed["stuck/in-progress-past-bound"].observed == "1"
    assert "long(STARTED)" in failed["stuck/in-progress-past-bound"].detail
    assert population["in_progress_runs"] == 2
    assert population["daemon_types_stale"] == ["SCHEDULER"]
    assert "floor/heartbeat-types" in failed
