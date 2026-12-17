# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""실제 PostgreSQL 18 + 18 도구로 백업 → 검증 → 교체 → 되돌림 왕복을 확인한다.

`KT_DBBACKUP_PG=1`과 superuser 연결 환경(`PGHOST`·`PGPORT`·`PGUSER`, 필요하면 `PGPASSFILE`)이
있어야 돈다. `KT_DBBACKUP_PGBIN`으로 도구 디렉터리를 줄 수 있다. CI는
`KT_DBBACKUP_REQUIRE=1`로 건너뜀을 실패로 바꾼다.
"""

from __future__ import annotations

import os
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from kortravelcommon import db_backup as eng
from kortravelcommon import db_restore_swap as swap

ENABLED = os.environ.get("KT_DBBACKUP_PG") == "1"
if not ENABLED and os.environ.get("KT_DBBACKUP_REQUIRE") == "1":
    raise RuntimeError("KT_DBBACKUP_REQUIRE=1인데 KT_DBBACKUP_PG가 없다")
pytestmark = pytest.mark.skipif(not ENABLED, reason="KT_DBBACKUP_PG 없음")


@pytest.fixture
def env(tmp_path):
    bin_dir = os.environ.get("KT_DBBACKUP_PGBIN")
    tools = eng.LocalPgTools(bin_dir=Path(bin_dir) if bin_dir else None, backup_dir=tmp_path)
    tag = secrets.token_hex(3)
    db, role = f"ktdb_t_{tag}", f"ktdb_owner_{tag}"
    reader = f"ktdb_reader_{tag}"
    root = tmp_path / "root"
    root.mkdir(mode=0o700)
    tools.sql("postgres", f'CREATE ROLE "{role}" NOLOGIN; CREATE ROLE "{reader}" NOLOGIN')
    tools.sql("postgres", f'CREATE DATABASE "{db}" OWNER "{role}"')
    tools.sql("postgres", f'REVOKE ALL ON DATABASE "{db}" FROM PUBLIC; '
                          f'GRANT CONNECT ON DATABASE "{db}" TO "{reader}"; '
                          f'ALTER DATABASE "{db}" SET work_mem = \'7MB\'; '
                          f'ALTER DATABASE "{db}" SET search_path = "$user", public; '
                          f'ALTER ROLE "{reader}" IN DATABASE "{db}" SET statement_timeout = 1234; '
                          f'ALTER ROLE "{role}" IN DATABASE "{db}" SET search_path = \'""\'; '
                          f"COMMENT ON DATABASE \"{db}\" IS 'ktdb test'")
    tools.sql(db, "CREATE EXTENSION pg_trgm")
    tools.sql(db, f'SET ROLE "{role}"; CREATE TABLE t (id int PRIMARY KEY, v text); '
                  "INSERT INTO t SELECT g, 'before' FROM generate_series(1, 2000) g")
    target = swap.SwapTarget(root=root, role="app", database=db,
                             trust=eng.TrustPolicy.current_user(), drain_timeout=10)
    yield tools, target
    for name in [r[0] for r in tools.sql(
            "postgres", "SELECT datname FROM pg_database WHERE datname LIKE :'p'",
            variables={"p": f"{db}%"})]:
        tools.sql("postgres", f'DROP DATABASE "{name}" WITH (FORCE)')
    tools.sql("postgres", f'DROP ROLE "{reader}"; DROP ROLE "{role}"')


def _count(tools, db, where="v = 'before'"):
    return int(tools.sql(db, f"SELECT count(*) FROM t WHERE {where}")[0][0])


def _backup(tools, target):
    return eng.create_backup(tools, target.root, target.role, target.database,
                             instance="test", schema_revision=None)


def _plan_and_run(tools, target, backup_id, **kwargs):
    plan = swap.plan_restore_swap(tools, target, backup_id)
    assert plan.can_run, plan.findings
    return plan, swap.run_restore_swap(
        tools, target, backup_id, run_id=plan.run_id, plan_digest=plan.plan_digest,
        confirm=plan.confirm_phrase, executor="test", reason="복원 왕복 시험", **kwargs)


def test_backup_verify_swap_and_manual_rollback(env):
    tools, target = env
    manifest = _backup(tools, target)
    assert manifest.dump["toc_entries"] > 0 and manifest.dump["owners"]
    assert eng.verify_backup(tools, target.root, "app", manifest.backup_id, level="toc").ok
    tools.sql(target.database, "UPDATE t SET v = 'after'")
    old_oid = eng.read_database_info(tools, target.database).oid

    plan, record = _plan_and_run(tools, target, manifest.backup_id)
    assert record["state"] == "done", record["phases"]
    assert [p["name"] for p in record["phases"]] == list(swap.PHASES)
    assert _count(tools, target.database) == 2000  # 덤프 데이터
    info = eng.read_database_info(tools, target.database)
    assert info.oid == record["staging"]["oid"] and info.allow_connections
    # DB 수준 속성 이월
    acl = tools.sql("postgres", "SELECT datacl::text, shobj_description(oid, 'pg_database') "
                                "FROM pg_database WHERE datname = :'d'",
                    variables={"d": target.database})[0]
    assert "ktdb_reader_" in acl[0]
    assert not any(entry.startswith("=") for entry in acl[0].strip("{}").split(","))
    assert acl[1] == "ktdb test"
    settings = {row[0] for row in tools.sql(
        "postgres", "SELECT unnest(setconfig) FROM pg_db_role_setting s JOIN pg_database d "
                    "ON d.oid = s.setdatabase WHERE d.datname = :'d'",
        variables={"d": target.database})}
    assert {"work_mem=7MB", 'search_path="$user", public', "statement_timeout=1234"} <= settings
    prev = eng.read_database_info(tools, plan.previous)
    assert prev.oid == old_oid and not prev.allow_connections
    assert swap.check_serving(tools, target)["ok"]

    rolled = swap.rollback_restore_swap(
        tools, target, plan.run_id, confirm=f"ROLLBACK {target.database} TO {plan.previous}",
        executor="test", reason="수동 되돌림 시험")
    assert rolled["state"] == "done", rolled["phases"]
    assert eng.read_database_info(tools, target.database).oid == old_oid
    assert _count(tools, target.database, "v = 'after'") == 2000
    # 이전 DB는 되돌림으로 다시 <db>가 되었다. 이름·OID가 기록과 달라 지우지 않는다.
    assert not swap.drop_previous(tools, target, plan.run_id, confirm=f"DROP {plan.previous}",
                                  executor="test")
    assert eng.read_database_info(tools, target.database).oid == old_oid


def test_smoke_failure_rolls_back_automatically(env):
    tools, target = env
    manifest = _backup(tools, target)
    old_oid = eng.read_database_info(tools, target.database).oid

    class FailingSmoke(swap.DbOnlyHooks):
        def smoke(self, database):
            return swap.HookResult(False, "SMOKE_TEST")

    plan, record = _plan_and_run(tools, target, manifest.backup_id, hooks=FailingSmoke())
    assert record["state"] == "rolled_back", record["phases"]
    info = eng.read_database_info(tools, target.database)
    assert info.oid == old_oid and info.allow_connections
    kept = eng.read_database_info(tools, plan.staging)
    assert kept is not None and not kept.allow_connections
    assert swap.check_serving(tools, target)["ok"]


def test_plan_blocks_and_token_binding(env):
    tools, target = env
    manifest = _backup(tools, target)
    plan = swap.plan_restore_swap(tools, target, manifest.backup_id)
    with pytest.raises(eng.BackupError) as exc:
        swap.run_restore_swap(tools, target, manifest.backup_id, run_id=plan.run_id,
                              plan_digest="0" * 64, confirm=plan.confirm_phrase,
                              executor="t", reason="토큰 불일치 시험")
    assert exc.value.code == "PLAN_CHANGED"
    with pytest.raises(eng.BackupError):
        swap.run_restore_swap(tools, target, manifest.backup_id, run_id=plan.run_id,
                              plan_digest=plan.plan_digest, confirm="RESTORE x",
                              executor="t", reason="문구 불일치 시험")
    dump = target.root / "app" / manifest.backup_id / "db.dump"
    dump.chmod(0o660)
    blocked = swap.plan_restore_swap(tools, target, manifest.backup_id)
    assert "UNTRUSTED_ARTIFACT" in {f.code for f in blocked.findings if f.blocking}
    dump.chmod(0o600)
    tools.sql("postgres", f"CREATE DATABASE \"{plan.staging}\"")
    taken = swap.plan_restore_swap(tools, target, manifest.backup_id, run_id=plan.run_id)
    assert "NAME_TAKEN" in {f.code for f in taken.findings}


def test_latched_run_blocks_and_resolves(env):
    tools, target = env
    manifest = _backup(tools, target)
    plan = swap.plan_restore_swap(tools, target, manifest.backup_id)
    # draining 중 프로세스가 죽은 상태를 흉내 낸다: 연결 차단 + running 기록.
    tools.sql("postgres", f'ALTER DATABASE "{target.database}" ALLOW_CONNECTIONS false')
    record = swap._new_record("restore_swap", plan.run_id, target, executor="t", requester=None,
                              reason="x", backup_id=manifest.backup_id,
                              staging={"name": plan.staging, "oid": None},
                              previous={"name": plan.previous, "oid": None})
    swap._write_run(target, record)
    status = swap.check_serving(tools, target)
    assert not status["ok"] and status["latched_runs"] == [plan.run_id]
    second = swap.plan_restore_swap(tools, target, manifest.backup_id)
    assert "RUN_LATCHED" in {f.code for f in second.findings}
    resolved = swap.resolve_latched_run(tools, target, plan.run_id,
                                        confirm=f"RESOLVE {plan.run_id}", executor="t")
    assert resolved["state"] == "failed"
    assert swap.check_serving(tools, target)["ok"]


def test_drill_restores_and_always_drops(env):
    tools, target = env
    manifest = _backup(tools, target)
    result = swap.drill_backup(tools, target, manifest.backup_id)
    assert result.ok, result.findings
    left = tools.sql("postgres", "SELECT count(*) FROM pg_database WHERE datname LIKE :'p'",
                     variables={"p": f"{target.database}__drill_%"})
    assert left[0][0] == "0"


def test_gc_databases_and_drop_previous(env):
    tools, target = env
    manifest = _backup(tools, target)
    plan, record = _plan_and_run(tools, target, manifest.backup_id)
    assert record["state"] == "done"
    policy = eng.RetentionPolicy(previous_keep=timedelta(days=7))
    assert swap.gc_databases(tools, target, policy, drop_databases=True) == []  # 아직 기한 전
    later = datetime.now(UTC) + timedelta(days=8)
    report = swap.gc_databases(tools, target, policy, now=later)
    assert [(r["kind"], r["name"], r["dropped"]) for r in report] == [
        ("previous", plan.previous, False)]
    with pytest.raises(eng.BackupError):
        swap.drop_previous(tools, target, plan.run_id, confirm="DROP x", executor="t")
    assert swap.drop_previous(tools, target, plan.run_id, confirm=f"DROP {plan.previous}",
                              executor="t")
    assert eng.read_database_info(tools, plan.previous) is None
    assert swap.gc_databases(tools, target, policy, now=later) == []


def test_forged_run_record_cannot_drop_other_database(env):
    tools, target = env
    manifest = _backup(tools, target)
    victim = f"{target.database}_victim"
    tools.sql("postgres", f'CREATE DATABASE "{victim}"')
    tools.sql("postgres", f'ALTER DATABASE "{victim}" ALLOW_CONNECTIONS false')
    oid = eng.read_database_info(tools, victim).oid
    run_id = swap.new_run_id()
    record = swap._new_record("restore_swap", run_id, target, executor="t", requester=None,
                              reason="x", backup_id=manifest.backup_id,
                              staging={"name": "x", "oid": None},
                              previous={"name": victim, "oid": oid})
    record.update(state="done", finished_at="2000-01-01T00:00:00Z")
    swap._write_run(target, record)
    report = swap.gc_databases(tools, target, eng.RetentionPolicy(), drop_databases=True)
    assert all(not item["dropped"] for item in report)
    assert eng.read_database_info(tools, victim) is not None


def test_crash_after_switch_commit_resolves_by_smoke(env):
    tools, target = env
    manifest = _backup(tools, target)

    class Crash(swap.DbOnlyHooks):
        def smoke(self, database):
            raise KeyboardInterrupt  # commit 뒤 확인 중 프로세스 중단

    plan = swap.plan_restore_swap(tools, target, manifest.backup_id)
    with pytest.raises(KeyboardInterrupt):
        swap.run_restore_swap(tools, target, manifest.backup_id, run_id=plan.run_id,
                              plan_digest=plan.plan_digest, confirm=plan.confirm_phrase,
                              executor="t", reason="중단 시험입니다", hooks=Crash())
    record = swap.load_run(target, plan.run_id)
    assert record["state"] == "running"
    status = swap.check_serving(tools, target)
    assert status["allow_connections"] and status["latched_runs"] == [plan.run_id]
    resolved = swap.resolve_latched_run(tools, target, plan.run_id,
                                        confirm=f"RESOLVE {plan.run_id}", executor="t")
    assert resolved["state"] == "done" and resolved["resolution"] == "smoke_passed"
    assert eng.read_database_info(tools, target.database).oid == record["staging"]["oid"]
    assert swap.check_serving(tools, target)["ok"]


def test_writes_after_swap_are_not_rolled_back(env):
    tools, target = env
    manifest = _backup(tools, target)

    class WriteThenFail(swap.DbOnlyHooks):
        def smoke(self, database):
            tools.sql(database, "INSERT INTO t VALUES (99999, 'late')", application_name="ktdb")
            return swap.HookResult(False, "SMOKE_TEST")

    plan, record = _plan_and_run(tools, target, manifest.backup_id, hooks=WriteThenFail())
    assert record["state"] == "failed_latched"
    assert _count(tools, target.database, "v = 'late'") == 1  # 쓰기는 서비스 DB에 남는다
