# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""실제 PostgreSQL 18 + 18 도구로 백업 → 검증 → 교체 → 되돌림 왕복을 확인한다.

`KT_DBBACKUP_PG=1`과 superuser 연결 환경(`PGHOST`·`PGPORT`·`PGUSER`, 필요하면 `PGPASSFILE`)이
있어야 돈다. `KT_DBBACKUP_PGBIN`으로 도구 디렉터리를 줄 수 있다. CI는
`KT_DBBACKUP_REQUIRE=1`로 건너뜀을 실패로 바꾼다.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import time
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


def _backup(tools, target, **kwargs):
    """엔진 기본값(v2·directory)에 병렬 2를 줘서 쓴다."""
    kwargs.setdefault("jobs", 2)
    return eng.create_backup(tools, target.root, target.role, target.database,
                             instance="test", schema_revision=None, **kwargs)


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


def test_smoke_failure_keeps_exposed_database_and_restarts_writers(env, monkeypatch):
    tools, target = env
    manifest = _backup(tools, target)
    old_oid = eng.read_database_info(tools, target.database).oid
    calls = []
    sample = swap._writes

    class FailingSmoke(swap.DbOnlyHooks):
        def smoke(self, database):
            calls.append("smoke")
            return swap.HookResult(False, "SMOKE_TEST")

        def undrain(self):
            calls.append("restart")
            return swap.HookResult(True)

    def late_commit(*args):
        result = sample(*args)
        if calls == ["smoke"]:
            # 마지막 조회가 끝난 직후 별도 psql 연결에서 쓰고 종료한다.
            tools.sql(target.database, "INSERT INTO t VALUES (99999, 'late')",
                      application_name="ktdb:outside")
        return result

    monkeypatch.setattr(swap, "_writes", late_commit)
    hooks = FailingSmoke()
    plan, record = _plan_and_run(tools, target, manifest.backup_id, hooks=hooks)
    assert record["state"] == "failed_latched", record["phases"]
    assert calls == ["smoke", "restart"]
    assert eng.read_database_info(tools, target.database).oid != old_oid
    assert _count(tools, target.database, "v = 'late'") == 1
    resolved = swap.resolve_latched_run(
        tools, target, plan.run_id, confirm=f"RESOLVE {plan.run_id}", executor="test", hooks=hooks)
    assert resolved["resolution"] == "kept_restored"
    assert _count(tools, target.database, "v = 'late'") == 1
    assert swap.check_serving(tools, target)["ok"]
    with pytest.raises(eng.BackupError, match="완료된"):
        swap.drop_previous(tools, target, plan.run_id,
                           confirm=f"DROP {plan.previous}", executor="test")
    rollback = swap.rollback_restore_swap(
        tools, target, plan.run_id, confirm=f"ROLLBACK {target.database} TO {plan.previous}",
        executor="test", reason="쓰기 대사 후 명시적 전환")
    assert rollback["state"] == "done"
    assert eng.read_database_info(tools, target.database).oid == old_oid
    assert swap._oid_of(tools, target, plan.staging) == record["staging"]["oid"]


@pytest.mark.parametrize("mode", ["swap", "rollback", "partial_drain", "smoke"])
def test_restart_failure_latches(env, mode):
    tools, target = env
    manifest = _backup(tools, target)
    calls = []

    class FailedRestart(swap.DbOnlyHooks):
        def drain_with_intent(self, persist):
            persist(("api",))
            path = target.root / target.role / ".runs"
            assert any(json.loads(p.read_text()).get("writer_intent") == ["api"]
                       for p in path.glob("*.json"))
            return self.drain()

        def drain(self):
            return swap.HookResult(mode != "partial_drain")

        def smoke(self, database):
            return swap.HookResult(mode != "smoke")

        def undrain(self):
            calls.append("restart")
            return swap.HookResult(False, "WRITER_START_FAILED:api", ("api",))

    hooks = FailedRestart()
    plan, record = _plan_and_run(tools, target, manifest.backup_id,
                                 hooks=None if mode == "rollback" else hooks)
    if mode == "rollback":
        record = swap.rollback_restore_swap(
            tools, target, plan.run_id, confirm=f"ROLLBACK {target.database} TO {plan.previous}",
            executor="test", reason="재개 실패 시험", hooks=hooks)
    assert calls == ["restart"]
    assert record["state"] == "failed_latched"
    saved = swap.load_run(target, record["run_id"])
    assert saved["writer_intent"] == ["api"]
    assert saved["failed_writers"] == ["api"]
    assert saved["phases"][-1]["code"] == "UNDRAIN_FAILED"
    assert not swap.plan_restore_swap(tools, target, manifest.backup_id).can_run
    status = swap.check_serving(tools, target)
    assert status["allow_connections"] and not status["ok"]
    assert status["latched_runs"] == [record["run_id"]]
    if mode == "rollback":
        run_id = record["run_id"]
        resolved = swap.resolve_latched_run(
            tools, target, run_id, confirm=f"RESOLVE {run_id}", executor="test")
        assert resolved["state"] == "done"
        assert resolved["resolution"] == "rollback_completed"
        assert resolved["serving_oid"] == record["previous"]["oid"]
        assert swap.load_run(target, plan.run_id)["rolled_back_by"] == run_id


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
    # directory 덤프 안의 파일 하나만 group 쓰기여도 신뢰 검사가 막는다.
    chunk = eng.dump_path(target.root, manifest) / "toc.dat"
    chunk.chmod(0o660)
    blocked = swap.plan_restore_swap(tools, target, manifest.backup_id)
    assert "UNTRUSTED_ARTIFACT" in {f.code for f in blocked.findings if f.blocking}
    chunk.chmod(0o600)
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
    record["database"]["oid"] = plan.current_oid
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


# --- manifest v2·directory 형식·custom 한 파일 -----------------------------------------------


def test_directory_backup_layout_and_manifest_v2(env):
    tools, target = env
    manifest = _backup(tools, target)
    assert manifest.schema_version == 2 and manifest.dump_format == "directory"
    assert manifest.dump["jobs"] == 2 and manifest.engine_version == eng.BACKUP_ENGINE_VERSION
    artifact = target.root / "app" / manifest.backup_id
    on_disk = eng.artifact_files(artifact)
    assert set(on_disk) == {f["path"] for f in manifest.files} | {"manifest.json", "SHA256SUMS"}
    assert "db.dir/toc.dat" in on_disk and len(manifest.files) == manifest.dump["file_count"] > 1
    # sha256sum -c 호환: 경로가 artifact 기준 상대 경로다.
    sums = (artifact / "SHA256SUMS").read_text().splitlines()
    assert any(line.endswith("  db.dir/toc.dat") for line in sums)
    lines = "".join(line + "\n" for line in sums if "  db.dir/" in line)
    assert hashlib.sha256(lines.encode()).hexdigest() == manifest.dump["sha256"]
    assert not list((target.root / "app").glob(".*.partial"))
    result = eng.verify_backup(tools, target.root, "app", manifest.backup_id, level="toc",
                               trust=eng.TrustPolicy.current_user(), block_untrusted=True)
    assert result.ok and result.trusted, result.findings
    # 데이터 파일 하나를 바꾸면 quick 검증이 잡는다.
    data = sorted(p for p in on_disk if p.startswith("db.dir/") and p != "db.dir/toc.dat")[0]
    with on_disk[data].open("ab") as handle:
        handle.write(b"x")
    tampered = eng.verify_backup(tools, target.root, "app", manifest.backup_id)
    assert not tampered.ok and "CHECKSUM_MISMATCH" in {f.code for f in tampered.findings}


def test_custom_single_file_dump_still_swaps(env):
    """`dump_format="custom"`(v2 manifest에 `db.dump` 한 파일)도 검증·교체한다."""
    tools, target = env
    manifest = _backup(tools, target, dump_format="custom")
    artifact = target.root / "app" / manifest.backup_id
    raw = json.loads((artifact / "manifest.json").read_text())
    assert raw["schema_version"] == 2 and (artifact / "db.dump").is_file()
    assert raw["dump"]["path"] == "db.dump" and "filename" not in raw["dump"]
    record = eng.list_backups(target.root, "app")[0]
    assert record.state == "available" and record.to_json()["schema_version"] == 2
    assert eng.verify_backup(tools, target.root, "app", manifest.backup_id, level="toc").ok
    tools.sql(target.database, "UPDATE t SET v = 'after'")
    plan, done = _plan_and_run(tools, target, manifest.backup_id)
    assert plan.to_json()["manifest_version"] == 2
    assert plan.to_json()["dump_format"] == "custom"
    assert done["state"] == "done", done["phases"]
    assert _count(tools, target.database) == 2000


def test_drill_reports_missing_tables(env):
    """복원 확인: TOC의 테이블이 복원본에 없으면 RESTORE_INCOMPLETE."""
    tools, target = env
    manifest = _backup(tools, target)

    class LosingTools(eng.LocalPgTools):
        def restore_from(self, host_path, database, *, jobs, application_name):
            super().restore_from(host_path, database, jobs=jobs,
                                 application_name=application_name)
            self.sql(database, "DROP TABLE t", application_name=application_name)

    losing = LosingTools(bin_dir=tools.bin_dir, backup_dir=tools.backup_dir)
    result = swap.drill_backup(losing, target, manifest.backup_id)
    assert not result.ok
    assert "RESTORE_INCOMPLETE" in {f.code for f in result.findings}
    # 같은 이유로 교체도 staging에서 멈추고 서비스 DB는 그대로다.
    old_oid = eng.read_database_info(tools, target.database).oid
    plan = swap.plan_restore_swap(losing, target, manifest.backup_id)
    record = swap.run_restore_swap(
        losing, target, manifest.backup_id, run_id=plan.run_id,
        plan_digest=plan.plan_digest, confirm=plan.confirm_phrase, executor="t",
        reason="복원 확인 시험")
    assert record["state"] == "failed"
    assert record["phases"][-1]["code"] == "RESTORE_INCOMPLETE"
    assert eng.read_database_info(tools, target.database).oid == old_oid
    assert eng.read_database_info(tools, plan.staging) is None


def test_gc_mixes_formats(env):
    tools, target = env
    old = _backup(tools, target, dump_format="custom")
    assert old.schema_version == 2 and old.dump_format == "custom"
    time.sleep(1.1)  # backup_id는 초 단위 시각이 앞이다(같은 초면 순서가 임의)
    new = _backup(tools, target)
    info = eng.read_database_info(tools, target.database)
    result = eng.gc_backups(target.root, "app", eng.RetentionPolicy(keep_count=1),
                            system_identifier=info.system_identifier, dry_run=False,
                            tools=tools)
    assert result.delete == (old.backup_id,) and result.kept == {new.backup_id: "keep_count"}
    assert result.freed_bytes > old.dump["size_bytes"]
    assert [r.backup_id for r in eng.list_backups(target.root, "app")] == [new.backup_id]
    # 남은 directory 덤프를 쓰는 데 지장이 없다.
    assert swap.drill_backup(tools, target, new.backup_id).ok


# --- 설계 리뷰 반영: 복원 확인(table_count)·실제 hook 경로·toc.dat만 나열 -----------------------


def _rewrite_manifest(artifact: Path, mutate) -> None:
    """manifest.json을 고치고 SHA256SUMS를 맞춘다(검증은 통과한다)."""
    path = artifact / "manifest.json"
    body = json.loads(path.read_text())
    mutate(body)
    path.write_text(json.dumps(body, indent=2, sort_keys=True) + "\n")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    lines = [f"{digest}  manifest.json" if line.endswith("  manifest.json") else line
             for line in (artifact / "SHA256SUMS").read_text().splitlines()]
    (artifact / "SHA256SUMS").write_text("\n".join(lines) + "\n")


def _extra_objects(tools, target):
    owner = tools.sql("postgres", "SELECT pg_get_userbyid(datdba) FROM pg_database "
                                  "WHERE datname = :'d'", variables={"d": target.database})[0][0]
    tools.sql(target.database, f'''SET ROLE "{owner}";
        CREATE TABLE ev (id int, d date) PARTITION BY RANGE (d);
        CREATE TABLE ev_a PARTITION OF ev FOR VALUES FROM ('2026-01-01') TO ('2026-07-01');
        CREATE TABLE ev_b PARTITION OF ev FOR VALUES FROM ('2026-07-01') TO ('2027-01-01');
        CREATE TABLE "MixedCase" (id int);
        CREATE TABLE "with space" (id int);
        CREATE TABLE "quo""te" (id int)''')


def test_restore_check_with_partitions_quoted_names_and_extension(env):
    """파티션·대소문자·공백·따옴표 이름·extension이 있어도 table_count와 복원 확인이 맞는다."""
    tools, target = env
    _extra_objects(tools, target)
    manifest = _backup(tools, target)
    tables = eng.toc_tables(tools.list_toc(eng.dump_path(target.root, manifest)))
    names = {name for _, name in tables}
    assert {"t", "ev", "ev_a", "ev_b", "MixedCase"} <= names
    assert "with" not in names  # 이름에 공백이 있으면 필드 경계를 알 수 없어 건너뛴다
    assert manifest.dump["table_count"] == len(tables) >= 5
    assert swap.drill_backup(tools, target, manifest.backup_id).ok
    plan, record = _plan_and_run(tools, target, manifest.backup_id)
    assert record["state"] == "done", record["phases"]
    # 파티션 하나가 복원에서 빠지면 막는다.
    class DropsPartition(eng.LocalPgTools):
        def restore_from(self, host_path, database, *, jobs, application_name):
            super().restore_from(host_path, database, jobs=jobs,
                                 application_name=application_name)
            self.sql(database, "DROP TABLE ev_a", application_name=application_name)

    losing = DropsPartition(bin_dir=tools.bin_dir, backup_dir=tools.backup_dir)
    result = swap.drill_backup(losing, target, manifest.backup_id)
    assert not result.ok and "RESTORE_INCOMPLETE" in {f.code for f in result.findings}


def test_table_count_mismatch_blocks_even_when_nothing_is_missing(env):
    """TOC 파서가 manifest보다 적게 읽으면 확인이 비어 통과하지 않는다(fail-closed)."""
    tools, target = env
    manifest = _backup(tools, target)
    artifact = target.root / "app" / manifest.backup_id
    _rewrite_manifest(artifact, lambda body: body["dump"].update(
        table_count=body["dump"]["table_count"] + 1))
    result = swap.drill_backup(tools, target, manifest.backup_id)
    assert not result.ok
    blocking = {f.code: f.message for f in result.findings if f.blocking}
    assert "RESTORE_INCOMPLETE" in blocking and "manifest" in blocking["RESTORE_INCOMPLETE"]


def test_custom_plan_and_drill_have_no_warnings(env):
    tools, target = env
    made = _backup(tools, target, dump_format="custom")
    assert made.dump["table_count"] >= 1
    plan = swap.plan_restore_swap(tools, target, made.backup_id)
    assert plan.can_run and plan.findings == ()
    assert swap.drill_backup(tools, target, made.backup_id).ok


def test_real_output_hooks_are_called_for_directory_dumps(env):
    tools, target = env

    class Hooked(eng.LocalPgTools):
        needs_output_hooks = True
        calls: list = []

        def prepare_output(self, partial):
            self.calls.append(("prepare", partial.name.endswith(".partial")))

        def adopt_output(self, host_path):
            self.calls.append(("adopt", host_path.name, host_path.exists()))

    hooked = Hooked(bin_dir=tools.bin_dir, backup_dir=tools.backup_dir)
    manifest = _backup(hooked, target)
    assert hooked.calls == [("prepare", True), ("adopt", "db.dir", True)]
    assert manifest.dump_format == "directory"
    assert eng.verify_backup(hooked, target.root, "app", manifest.backup_id, level="toc").ok


def test_toc_listing_from_toc_dat_alone(env, tmp_path):
    """미결 결정 6(설계 §12.8): `pg_restore --list`가 `toc.dat`만으로 나열되는지 관찰한다."""
    tools, target = env
    manifest = _backup(tools, target)
    only = tmp_path / "toc_only" / "db.dir"
    only.mkdir(parents=True)
    shutil.copy(eng.dump_path(target.root, manifest) / "toc.dat", only / "toc.dat")
    try:
        listing = tools.list_toc(only)
    except eng.BackupError as exc:
        pytest.xfail(f"toc.dat만으로는 나열하지 못한다({exc.code}) — 설계 §12.8 결정 6")
    assert eng.toc_digest(listing)[0] == manifest.dump["toc_sha256"]


def test_run_record_directory_commit_and_failed_flush(env, monkeypatch):
    _, target = env
    synced = []
    flush = swap._fsync_dir
    record = {"run_id": "test", "phase": "start"}
    folder = target.root / target.role / ".runs"
    path = folder / "test.json"

    def sync(directory):
        assert json.loads(path.read_text()) == record
        synced.append(directory)
        flush(directory)

    monkeypatch.setattr(swap, "_fsync_dir", sync)
    swap._write_run(target, record)
    assert synced == [folder, folder.parent, target.root]

    def fail(directory):
        assert directory == folder
        raise OSError("directory sync failed")

    monkeypatch.setattr(swap, "_fsync_dir", fail)
    record["phase"] = "failed_latched"
    with pytest.raises(OSError, match="directory sync failed"):
        swap._write_run(target, record)
    assert json.loads(path.read_text()) == record
    assert list(folder.glob("*.tmp")) == []


def test_rollback_response_lost_reconciles_real_oids(env, monkeypatch):
    tools, target = env
    manifest = _backup(tools, target)
    plan, original = _plan_and_run(tools, target, manifest.backup_id)
    rename = swap._swap_names

    def lost(*args, **kwargs):
        rename(*args, **kwargs)
        raise eng.BackupError("CONNECTION_LOST", "commit 응답 유실")

    monkeypatch.setattr(swap, "_swap_names", lost)
    failed = swap.rollback_restore_swap(
        tools, target, plan.run_id, confirm=f"ROLLBACK {target.database} TO {plan.previous}",
        executor="test", reason="되돌림 응답 유실")
    assert failed["state"] == "failed_latched"
    run_id = failed["run_id"]
    with monkeypatch.context() as patch:
        patch.setattr(swap, "_oid_of", lambda *args: -1)
        with pytest.raises(eng.BackupError, match="OID"):
            swap.resolve_latched_run(tools, target, run_id,
                                     confirm=f"RESOLVE {run_id}", executor="test")
    assert swap.load_run(target, run_id)["state"] == "failed_latched"
    done = swap.resolve_latched_run(tools, target, run_id,
                                    confirm=f"RESOLVE {run_id}", executor="test")
    assert done["state"] == "done"
    assert done["serving_oid"] == original["previous"]["oid"]
    assert swap.load_run(target, plan.run_id)["rolled_back_by"] == run_id


@pytest.mark.parametrize("rollback", [False, True])
def test_reopen_requires_catalog_proof_and_allows_retry(env, monkeypatch, rollback):
    tools, target = env
    manifest = _backup(tools, target)
    if rollback:
        plan, parent = _plan_and_run(tools, target, manifest.backup_id)
    change = swap._set_connections
    applied = False

    def lose_response(tools, target, name, allow, app):
        if allow and name == target.database:
            if applied:
                change(tools, target, name, allow, app)
            raise eng.BackupError("CONNECTION_LOST", "연결 허용 응답 유실")
        change(tools, target, name, allow, app)

    monkeypatch.setattr(swap, "_set_connections", lose_response)
    monkeypatch.setattr(swap, "_terminate_until_empty", lambda *args: False)
    if rollback:
        record = swap.rollback_restore_swap(
            tools, target, plan.run_id, confirm=f"ROLLBACK {target.database} TO {plan.previous}",
            executor="test", reason="연결 차단 뒤 실패")
        expected = parent["staging"]["oid"]
    else:
        plan, record = _plan_and_run(tools, target, manifest.backup_id)
        expected = plan.current_oid
    run_id = record["run_id"]
    assert record["state"] == "failed_latched"

    def resolve():
        return swap.resolve_latched_run(tools, target, run_id,
                                        confirm=f"RESOLVE {run_id}", executor="test")

    failed = resolve()
    assert failed["state"] == "failed_latched" and not failed.get("resolution")
    status = swap.check_serving(tools, target)
    assert not status["allow_connections"] and status["latched_runs"] == [run_id]
    applied = True
    query = swap._q

    def unavailable(tools, target, script, *args, **kwargs):
        if "SELECT oid, datallowconn" in script:
            raise eng.BackupError("CONNECTION_LOST", "카탈로그 조회 실패")
        return query(tools, target, script, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(swap, "_q", unavailable)
        assert resolve()["state"] == "failed_latched"
    assert swap.check_serving(tools, target)["allow_connections"]
    resolved = resolve()
    assert resolved["resolution"] == "not_swapped" and resolved["serving_oid"] == expected
    assert swap.check_serving(tools, target)["ok"]
    assert _count(tools, target.database) == 2000


@pytest.mark.parametrize("latched", [False, True])
def test_interrupted_rollback_protects_parent_until_resolved(env, latched, monkeypatch):
    tools, target = env
    plan, parent = _plan_and_run(tools, target, _backup(tools, target).backup_id)
    # 실제 자식 프로세스를 연결 차단 직후, rename 전에 종료한다.
    script = """
import os, signal, sys
from pathlib import Path
from kortravelcommon import db_backup as eng
from kortravelcommon import db_restore_swap as swap
root, db, run_id, previous = sys.argv[1:]
target = swap.SwapTarget(root=Path(root), role="app", database=db,
                         trust=eng.TrustPolicy.current_user())
bin_dir = os.environ.get("KT_DBBACKUP_PGBIN")
tools = eng.LocalPgTools(bin_dir=Path(bin_dir) if bin_dir else None, backup_dir=Path(root).parent)
swap._swap_names = lambda *a, **kw: os.kill(os.getpid(), signal.SIGKILL)
swap.rollback_restore_swap(tools, target, run_id, confirm=f"ROLLBACK {db} TO {previous}",
                           executor="test", reason="강제 종료 시험")
"""
    result = subprocess.run([sys.executable, "-c", script, str(target.root), target.database,
                             plan.run_id, plan.previous], check=False,
                            env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)})
    assert result.returncode == -signal.SIGKILL
    child, = swap._latched(target)
    assert not swap.check_serving(tools, target)["allow_connections"]
    if latched:
        record = swap.load_run(target, child)
        swap._Run.resume(target, record).finish("failed_latched")
    later = datetime.now(UTC) + timedelta(days=8)
    # 잠금 안에서 자식 기록 하나만 열리지 않아도 삭제와 새 교체를 막는다.
    real_open = os.open
    for action, fail_at in (("gc", 2), ("drop", 1), ("latch", 1)):
        reads = 0

        def fail_child(path, *args, fail_at=fail_at, **kwargs):
            nonlocal reads
            if str(path).endswith(child + ".json"):
                reads += 1
                if reads == fail_at:
                    raise OSError("I/O error")
            return real_open(path, *args, **kwargs)

        with monkeypatch.context() as patch:
            patch.setattr(os, "open", fail_child)
            with pytest.raises(eng.BackupError) as exc:
                if action == "gc":
                    swap.gc_databases(tools, target, eng.RetentionPolicy(),
                                      drop_databases=True, now=later)
                elif action == "drop":
                    swap.drop_previous(tools, target, plan.run_id, confirm=f"DROP {plan.previous}",
                                       executor="test")
                else:
                    swap._latched(target)
            assert exc.value.code == "RUN_MISSING"
        assert swap._latched(target) == [child]
        assert swap._oid_of(tools, target, plan.previous) == parent["previous"]["oid"]
    report = swap.gc_databases(tools, target, eng.RetentionPolicy(), drop_databases=True, now=later)
    assert [item["dropped"] for item in report] == [False]
    assert not swap.drop_previous(tools, target, plan.run_id, confirm=f"DROP {plan.previous}",
                                  executor="test")
    assert swap._oid_of(tools, target, plan.previous) == parent["previous"]["oid"]
    resolved = swap.resolve_latched_run(tools, target, child, confirm=f"RESOLVE {child}",
                                        executor="test")
    assert resolved["resolution"] == "not_swapped"
    assert swap.check_serving(tools, target)["ok"]
    assert swap.gc_databases(tools, target, eng.RetentionPolicy(), drop_databases=True,
                             now=later)[0]["dropped"]


def test_stale_rollback_does_not_latch_newer_restore(env, monkeypatch):
    tools, target = env
    manifest = _backup(tools, target)
    first, _ = _plan_and_run(tools, target, manifest.backup_id)
    while swap.previous_name(target.database, swap.new_run_id()) == first.previous:
        time.sleep(0.05)
    _, latest = _plan_and_run(tools, target, manifest.backup_id)
    def interrupt(*args, **kwargs):
        raise SystemExit(137)

    with monkeypatch.context() as patch:
        patch.setattr(swap, "_locks", interrupt)
        with pytest.raises(SystemExit):
            swap.rollback_restore_swap(
                tools, target, first.run_id,
                confirm=f"ROLLBACK {target.database} TO {first.previous}",
                executor="test", reason="사전 검사 중단")
    assert not swap._latched(target)
    failed = swap.rollback_restore_swap(
        tools, target, first.run_id, confirm=f"ROLLBACK {target.database} TO {first.previous}",
        executor="test", reason="이전 실행 되돌림 거부")
    assert failed["state"] == "failed"
    status = swap.check_serving(tools, target)
    assert status["ok"] and status["oid"] == latest["staging"]["oid"]


@pytest.mark.parametrize("content", [b"{", b"[]", b"{}", b'{"state":"bad"}'])
def test_corrupt_history_blocks_changes_but_allows_partial_listing(env, content):
    _, target = env
    path = swap._runs_dir(target) / (swap.new_run_id() + ".json")
    path.write_bytes(content)
    assert swap.list_runs(target) == []
    with pytest.raises(eng.BackupError) as exc:
        swap._latched(target)
    assert exc.value.code == "RUN_MISSING"


def test_gc_retains_source_until_interrupted_restore_is_resolved(env):
    tools, target = env
    first = _backup(tools, target)
    time.sleep(1.1)
    newest = _backup(tools, target)

    class FailSmoke(swap.DbOnlyHooks):
        def smoke(self, database):
            return swap.HookResult(False, "SMOKE_TEST")

    plan, record = _plan_and_run(tools, target, first.backup_id, hooks=FailSmoke())
    assert record["state"] == "failed_latched"
    info = eng.read_database_info(tools, target.database)

    def gc(dry):
        return eng.gc_backups(target.root, target.role, eng.RetentionPolicy(keep_count=1),
                              system_identifier=info.system_identifier, dry_run=dry, tools=tools)

    for state in ("running", "failed_latched"):
        swap._write_run(target, {**record, "state": state})
        for dry in (True, False):
            with pytest.raises(eng.BackupError) as exc:
                gc(dry)
            assert exc.value.code == "RUN_LATCHED"
            assert eng.load_manifest(target.root, target.role, first.backup_id) == first
    path = swap._runs_dir(target) / (plan.run_id + ".json")
    path.write_bytes(b"{")
    with pytest.raises(eng.BackupError) as exc:
        gc(False)
    assert exc.value.code == "RUN_MISSING"
    swap._write_run(target, record)
    resolved = swap.resolve_latched_run(
        tools, target, plan.run_id, confirm=f"RESOLVE {plan.run_id}", executor="test")
    assert resolved["state"] == "done"
    assert gc(False).delete == (first.backup_id,)
    assert eng.load_manifest(target.root, target.role, newest.backup_id) == newest
