# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""DB 백업 엔진 단위 시험(PostgreSQL 없음): import 경계·manifest·TOC·신뢰·보존 정리."""

from __future__ import annotations

import ast
import hashlib
import json
import os
import shutil
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from kortravelcommon import db_backup as eng
from kortravelcommon import db_restore_swap as swap

SRC = Path(eng.__file__).parent
posix = pytest.mark.skipif(os.name != "posix", reason="POSIX 권한·fcntl 필요")


def test_engine_files_import_only_stdlib_and_sibling():
    for name in ("db_backup.py", "db_restore_swap.py"):
        tree = ast.parse((SRC / name).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                if node.level:
                    assert node.module == "db_backup", (name, node.module)
                else:
                    assert node.module.split(".")[0] in sys.stdlib_module_names, node.module
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] in sys.stdlib_module_names, alias.name


def _manifest(backup_id="20261217T030000Z-1a2b3c4d", role="map_app", **over):
    """유효한 v2 manifest(custom 한 파일 `db.dump` = b"abc")."""
    data = {
        "kind": eng.MANIFEST_KIND, "schema_version": 2, "engine_version": "2", "requires": [],
        "backup_id": backup_id, "role": role,
        "created_at": "2026-12-17T03:00:00Z", "duration_ms": 1,
        "database": {"name": "kor_travel_map", "oid": 1, "owner": "o", "server_version": "18.1",
                     "server_version_num": 180001, "postgis_version": None, "size_bytes": 100,
                     "encoding": "UTF8", "locale_provider": "libc", "collate": "C",
                     "ctype": "C", "locale": None, "icu_rules": None,
                     "tablespace": "pg_default"},
        "source": {"instance": "i", "system_identifier": "1"},
        "schema_revision": None,
        "dump": {"format": "custom", "path": "db.dump", "compression": "zstd:3", "jobs": 1,
                 "file_count": 1, "size_bytes": 3, "sha256": _sha(b"abc"),
                 "toc_sha256": "b" * 64, "toc_entries": 1, "table_count": 1,
                 "owners": ["o"], "pg_dump_major": 18, "pg_restore_major": 18,
                 "no_owner": False},
        "files": [{"path": "db.dump", "size_bytes": 3, "sha256": _sha(b"abc")}],
        "retention": "default", "labels": {},
    }
    data.update(over)
    return data


def test_manifest_round_trip_and_ignores_unknown_keys():
    data = _manifest(future_key={"x": 1})
    manifest = eng.Manifest.from_json(data)
    assert manifest.to_json()["backup_id"] == data["backup_id"]
    assert "future_key" not in manifest.to_json()
    assert manifest.schema_version == 2 and manifest.to_json()["schema_version"] == 2
    assert manifest.dump_relpath == "db.dump" and manifest.requires == ()
    assert manifest.payload_files == ({"path": "db.dump", "size_bytes": 3, "sha256": _sha(b"abc")},)
    for bad in ({"kind": "x"}, {"backup_id": "../x"},
                {"retention": "forever"}, {"labels": {"Bad": "v"}}):
        with pytest.raises(eng.BackupError):
            eng.Manifest.from_json(_manifest(**bad))
    broken = _manifest()
    del broken["dump"]["sha256"]
    with pytest.raises(eng.BackupError) as exc:
        eng.Manifest.from_json(broken)
    assert exc.value.code == "MANIFEST_INVALID"


def test_unsupported_schema_versions_are_unsupported():
    """옛 1·모르는 3·0·bool·문자열·null·실수는 모두 `MANIFEST_UNSUPPORTED`다(fail-closed)."""
    assert eng.SUPPORTED_SCHEMA_VERSIONS == (2,)
    for version in (1, 3, 0, True, False, "2", None, 2.0, [2]):
        with pytest.raises(eng.BackupError) as unsupported:
            eng.Manifest.from_json(_manifest(schema_version=version))
        assert unsupported.value.code == "MANIFEST_UNSUPPORTED", version


def test_toc_digest_ignores_header_and_oids():
    listing_a = """;
; Archive created at 2026-12-17 03:00:00 UTC
;     dbname: x
3; 2615 16390 SCHEMA - app app_owner
210; 1259 16391 TABLE app things app_owner
4100; 0 16391 TABLE DATA app things app_owner
"""
    listing_b = listing_a.replace("03:00:00", "04:00:00").replace("16391", "99999")
    a, b = eng.toc_digest(listing_a), eng.toc_digest(listing_b)
    assert a == b
    assert a[1] == 3 and a[2] == ["app_owner"]
    assert eng.toc_digest(listing_a.replace("app_owner\n", "other\n", 1))[0] != a[0]


def test_toc_owner_absent_for_extension_lines():
    listing = "\n".join([
        "2; 3079 16385 EXTENSION - pg_trgm ",
        "3; 0 0 COMMENT - EXTENSION pg_trgm ",
        "210; 1259 16391 TABLE public t app_owner",
    ])
    assert eng.toc_digest(listing)[2] == ["app_owner"]


def test_backup_error_text_is_redacted_everywhere():
    exc = eng.BackupError(
        "SQL_FAILED", "postgresql://u:" + "s3cr" + "@h/db COPY row" + chr(10) + "second")
    assert "s3cr" not in str(exc) and "second" not in str(exc)
    assert exc.message == "postgresql://[REDACTED] COPY row"


def test_artifact_modes_reject_writable_files():
    eng.ArtifactModes(0o2770, 0o640, 0o660)
    with pytest.raises(eng.BackupError):
        eng.ArtifactModes(file_mode=0o660)
    with pytest.raises(eng.BackupError):
        eng.ArtifactModes(dir_mode=0o777)


def test_redact_and_names():
    assert eng.redact("connect postgresql://u:" + "p@h/db failed\nsecond") == (
        "connect postgresql://[REDACTED] failed")
    assert "secret" not in eng.redact("password=secret x")
    with pytest.raises(eng.BackupError):
        eng.quote_ident('a"; drop')
    assert swap.staging_name("kor_travel_map", "20261217T030000Z-1a2b3c4d") == (
        "kor_travel_map__rs_1a2b3c4d")
    long = "a" * 63
    assert len(swap.previous_name(long, "20261217T030000Z-1a2b3c4d").encode()) <= 63
    with pytest.raises(eng.BackupError):
        swap.staging_name("db", "../../x")


def _artifact(root: Path, backup_id: str, *, created: str, sid: str = "1",
              retention: str = "default", **over) -> Path:
    directory = root / "map_app" / backup_id
    directory.mkdir(parents=True, mode=0o700)
    (directory / "db.dump").write_bytes(b"abc")
    data = _manifest(backup_id=backup_id, created_at=created, retention=retention,
                     source={"instance": "i", "system_identifier": sid}, **over)
    (directory / "manifest.json").write_text(json.dumps(data), encoding="utf-8")
    sums = "".join(
        f"{hashlib.sha256((directory / n).read_bytes()).hexdigest()}  {n}\n"
        for n in ("db.dump", "manifest.json"))
    (directory / "SHA256SUMS").write_text(sums, encoding="utf-8")
    for path in (directory, *directory.iterdir()):
        path.chmod(0o700 if path.is_dir() else 0o600)
    return directory


@posix
def test_list_verify_and_trust(tmp_path):
    root = tmp_path / "root"
    root.mkdir(mode=0o700)
    _artifact(root, "20261217T030000Z-00000001", created="2026-12-17T03:00:00Z")
    (root / "map_app" / "20261217T040000Z-00000002").mkdir()
    records = eng.list_backups(root)
    assert [(r.backup_id, r.state) for r in records] == [
        ("20261217T040000Z-00000002", "unreadable"), ("20261217T030000Z-00000001", "available")]
    trust = eng.TrustPolicy.current_user()
    ok = eng.verify_backup(None, root, "map_app", "20261217T030000Z-00000001", trust=trust)
    assert ok.ok and ok.trusted
    dump = root / "map_app" / "20261217T030000Z-00000001" / "db.dump"
    dump.chmod(0o620)
    result = eng.verify_backup(None, root, "map_app", "20261217T030000Z-00000001", trust=trust)
    assert result.ok and result.trusted is False  # quick는 신뢰를 막지 않고 보고만 한다
    blocked = eng.verify_backup(None, root, "map_app", "20261217T030000Z-00000001",
                                trust=trust, block_untrusted=True)
    assert not blocked.ok
    dump.chmod(0o600)
    group = eng.TrustPolicy(frozenset({os.getuid()}), trusted_gid=os.getgid())
    (root / "map_app").chmod(0o2770)
    assert eng.check_trust(root, "map_app", "20261217T030000Z-00000001", group) == []
    assert eng.check_trust(root, "map_app", "20261217T030000Z-00000001", trust)
    (root / "map_app").chmod(0o700)
    dump.write_bytes(b"abd")
    tampered = eng.verify_backup(None, root, "map_app", "20261217T030000Z-00000001")
    assert not tampered.ok and {f.code for f in tampered.findings} == {"CHECKSUM_MISMATCH"}
    os.symlink(dump, root / "map_app" / "20261217T030000Z-00000001" / "link")
    assert any("symlink" in p for p in eng.check_trust(
        root, "map_app", "20261217T030000Z-00000001", trust))


@posix
def test_gc_keeps_other_instance_pinned_unreadable_and_newest_verified(tmp_path):
    root = tmp_path / "root"
    root.mkdir(mode=0o700)
    base = datetime(2026, 12, 1, tzinfo=UTC)
    ids = []
    for day in range(6):
        backup_id = (base + timedelta(days=day)).strftime("%Y%m%dT%H%M%SZ") + f"-0000000{day}"
        _artifact(root, backup_id, created=(base + timedelta(days=day)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"), retention="pinned" if day == 0 else "default")
        ids.append(backup_id)
    _artifact(root, "20261120T000000Z-0000000a", created="2026-11-20T00:00:00Z", sid="other")
    (root / "map_app" / "20261121T000000Z-0000000b").mkdir()
    partial = root / "map_app" / ".20261122T000000Z-0000000c.partial"
    partial.mkdir()
    os.utime(partial, (0, 0))
    policy = eng.RetentionPolicy(keep_count=2)
    result = eng.gc_backups(root, "map_app", policy, system_identifier="1",
                            verified=frozenset({ids[1]}), dry_run=True)
    assert set(result.delete) == {ids[2], ids[3]}
    assert result.kept[ids[0]] == "pinned" and result.kept[ids[1]] == "newest_verified"
    assert result.other_instance_kept == ("20261120T000000Z-0000000a",)
    assert result.unreadable == ("20261121T000000Z-0000000b",)
    assert result.stale_partials == (partial.name,)
    assert (root / "map_app" / ids[2]).exists()
    eng.gc_backups(root, "map_app", policy, system_identifier="1",
                   verified=frozenset({ids[1]}), dry_run=False, tools=FakeTools())
    assert not (root / "map_app" / ids[2]).exists() and not partial.exists()
    adopted = eng.RetentionPolicy(keep_count=2, adopt_instances=frozenset({"other"}))
    again = eng.gc_backups(root, "map_app", adopted, system_identifier="1")
    assert "20261120T000000Z-0000000a" in again.delete


def test_local_tools_reject_pgpassword():
    with pytest.raises(eng.BackupError):
        eng.LocalPgTools(env={"PGPASSWORD": "x"})


# --- manifest v2·directory 형식 -------------------------------------------------------------


LISTING = """;
; Archive created at 2026-12-17 03:00:00 UTC
3; 2615 16390 SCHEMA - app app_owner
210; 1259 16391 TABLE app things app_owner
211; 1259 16392 TABLE app my table app_owner
212; 1259 16393 FOREIGN TABLE app ft app_owner
4100; 0 16391 TABLE DATA app things app_owner
"""


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _files(*entries):
    return [{"path": path, "size_bytes": len(data), "sha256": _sha(data)} for path, data in entries]


def _manifest_v2(files=None, fmt="directory", **over):
    files = files if files is not None else _files(("db.dir/toc.dat", b"toc"),
                                                    ("db.dir/3001.dat.zst", b"rows"))
    data = _manifest(**over)
    dump = data["dump"]
    dump.update(format=fmt, path="db.dir" if fmt == "directory" else "db.dump", jobs=4,
                file_count=len(files), size_bytes=sum(f["size_bytes"] for f in files),
                sha256=eng.content_digest(fmt, files))
    data["files"] = files
    return data


def test_manifest_round_trip_and_cross_checks():
    data = _manifest_v2()
    manifest = eng.Manifest.from_json(data)
    assert manifest.schema_version == 2 and manifest.dump_format == "directory"
    assert manifest.dump_relpath == "db.dir"
    assert [f["path"] for f in manifest.payload_files] == ["db.dir/3001.dat.zst", "db.dir/toc.dat"]
    again = eng.Manifest.from_json(json.loads(json.dumps(manifest.to_json())))
    assert again == manifest
    # 같은 판 안에서 모르는 키는 무시한다.
    assert eng.Manifest.from_json({**data, "future": 1}) == manifest
    custom = eng.Manifest.from_json(_manifest_v2(_files(("db.dump", b"abc")), fmt="custom"))
    assert custom.dump["sha256"] == _sha(b"abc") and custom.dump_relpath == "db.dump"

    def broken(mutate):
        body = _manifest_v2()
        mutate(body)
        with pytest.raises(eng.BackupError) as exc:
            eng.Manifest.from_json(body)
        return exc.value.code

    cases = [
        lambda b: b["dump"].update(file_count=3),
        lambda b: b["dump"].update(size_bytes=1),
        lambda b: b["dump"].update(sha256="c" * 64),
        lambda b: b["dump"].update(format="tar"),
        lambda b: b["dump"].update(path="db.dump"),
        lambda b: b["dump"].update(jobs=0),
        lambda b: b["dump"].update(jobs=True),
        lambda b: b["dump"].update(compression="zstd:3; rm"),
        lambda b: b["dump"].update(no_owner="no"),
        lambda b: b["dump"].update(owners="o"),
        lambda b: b.update(files=[]),
        lambda b: b.update(files=b["files"] + [b["files"][0]]),
        lambda b: b["files"][0].update(path="db.dir/../../etc/passwd"),
        lambda b: b["files"][0].update(path="other/x"),
        lambda b: b["files"][0].update(path="db.dir/.hidden"),
        lambda b: b["files"][0].update(size_bytes=-1),
        lambda b: b["files"][0].update(sha256="zz"),
        lambda b: b.update(files=[f for f in b["files"] if f["path"] != "db.dir/toc.dat"]),
        lambda b: b.pop("files"),
        lambda b: b.update(engine_version=2),
        lambda b: b["dump"].pop("table_count"),
        lambda b: b["dump"].update(table_count=-1),
        lambda b: b["dump"].update(table_count="3"),
        lambda b: b["dump"].update(filename="db.dump", path="other"),
    ]
    for mutate in cases:
        assert broken(mutate) == "MANIFEST_INVALID"
    with pytest.raises(eng.BackupError):
        eng.Manifest.from_json(_manifest_v2(_files(("db.dir/toc.dat", b"x")), fmt="custom"))


def test_content_digest_is_sha256sum_of_dump_lines():
    files = _files(("db.dir/toc.dat", b"toc"), ("db.dir/3001.dat.zst", b"rows"))
    lines = "".join(f"{f['sha256']}  {f['path']}\n" for f in sorted(files, key=lambda f: f["path"]))
    assert eng.content_digest("directory", files) == _sha(lines.encode())
    assert eng.content_digest("directory", list(reversed(files))) == _sha(lines.encode())
    assert eng.content_digest("custom", _files(("db.dump", b"abc"))) == _sha(b"abc")
    with pytest.raises(eng.BackupError):
        eng.content_digest("custom", files)


def test_toc_tables_skips_data_foreign_and_ambiguous_names():
    assert eng.toc_tables(LISTING) == [("app", "things")]
    no_owner = "210; 1259 16391 TABLE app things \n"
    assert eng.toc_tables(no_owner) == [("app", "things")]


def test_toc_tables_skips_leading_and_trailing_space_identifiers():
    """`"trail "`·`" lead"` 식별자는 split()으로 공백 없는 이름과 구별되지 않으므로 건너뛴다."""
    trailing = "211; 1259 16392 TABLE app trail  app_owner\n"
    leading = "212; 1259 16393 TABLE app  lead app_owner\n"
    no_owner_trailing = "213; 1259 16394 TABLE app trail  \n"
    tabbed = "214; 1259 16395 TABLE app a\tb app_owner\n"
    for line in (trailing, leading, no_owner_trailing, tabbed):
        assert eng.toc_tables(line) == [], line
    mixed = "210; 1259 16391 TABLE app things app_owner\n" + trailing + leading
    # 백업(table_count)과 복원(확인)은 같은 함수를 쓰므로 어긋나지 않는다.
    assert eng.toc_tables(mixed) == [("app", "things")]


class FakeSession:
    """advisory 잠금 세션. `lost`면 공개 직전 재확인이 잠금 없음을 본다."""

    def __init__(self, lost=False, busy=False, log=None):
        self.lost, self.busy, self.log = lost, busy, log if log is not None else []

    def query(self, script):
        self.log.append(script)
        if "pg_locks" in script:
            return [["0" if self.lost else "1"]]
        return [["f" if self.busy else "t"]]

    def close(self):
        self.log.append("close")


class FakeTools:
    """PostgreSQL 없이 create_backup 흐름을 돈다. 덤프는 가짜 파일이다."""

    def __init__(self, *, zstd=True, toc_fails=False, symlink=False, lost=False, busy=False,
                 timeout=None):
        self.zstd, self.toc_fails, self.symlink = zstd, toc_fails, symlink
        self.lost, self.busy = lost, busy
        if timeout is not None:
            self.timeout = timeout
        self.calls: list[tuple] = []
        self.adopted: list[Path] = []
        self.prepared: list[Path] = []
        self.session_log: list[str] = []

    def tool_majors(self):
        return {"pg_dump": 18, "pg_restore": 18, "psql": 18}

    def session(self, database, *, application_name):
        return FakeSession(self.lost, self.busy, self.session_log)

    def sql(self, database, script, *, variables=None, single_transaction=False,
            application_name="ktdb"):
        if "FROM pg_catalog.pg_database d" in script:
            return [["16384", variables["db"], "app_owner", "UTF8", "c", "C", "C", "\\N", "\\N",
                     "pg_default", "f", "f", "1000", "18.1", "180001", "7412"]]
        raise AssertionError(script)

    def free_bytes(self, kind):
        return None

    def _zstd(self, compression):
        if compression.startswith("zstd") and not self.zstd:
            raise eng.BackupError("DUMP_FAILED", "pg_dump: error: zstd is not supported")

    def dump_directory_to(self, database, host_path, *, compression, jobs, no_owner):
        self.calls.append(("directory", compression, jobs, no_owner))
        host_path.mkdir(mode=0o755)
        (host_path / "toc.dat").write_bytes(b"toc")
        self._zstd(compression)
        ext = "zst" if compression.startswith("zstd") else "gz"
        (host_path / f"3001.dat.{ext}").write_bytes(b"rows")
        (host_path / f"3002.dat.{ext}").write_bytes(b"more rows")
        if self.symlink:
            os.symlink("/etc/passwd", host_path / "3003.dat")

    def dump_to(self, database, host_path, *, compression, no_owner):
        self.calls.append(("custom", compression, no_owner))
        host_path.write_bytes(b"custom-dump")
        self._zstd(compression)

    def prepare_output(self, partial):
        self.prepared.append(partial)

    def adopt_output(self, host_path):
        self.adopted.append(host_path)

    def restore_copy_bytes(self, host_path):
        return 0

    def list_toc(self, host_path):
        if self.toc_fails:
            raise eng.BackupError("TOC_UNREADABLE", "broken")
        return LISTING


def _root(tmp_path):
    root = tmp_path / "root"
    root.mkdir(mode=0o700)
    return root


@posix
def test_create_backup_directory(tmp_path):
    root = _root(tmp_path)
    tools = FakeTools()
    manifest = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i",
                                 dump_format="directory", jobs=3, labels={"profile": "daily"})
    assert tools.calls == [("directory", "zstd:3", 3, False)]
    artifact = root / "map_app" / manifest.backup_id
    partial = root / "map_app" / f".{manifest.backup_id}.partial"
    assert tools.prepared == [partial] and tools.adopted == [partial / "db.dir"]
    # 감사용 digest: 디스크 파일 bytes의 sha256이다(manifest는 인증되지 않는다).
    assert manifest.manifest_sha256 == _sha((artifact / "manifest.json").read_bytes())
    assert manifest.sums_sha256 == _sha((artifact / "SHA256SUMS").read_bytes())
    assert eng.load_manifest(root, "map_app", manifest.backup_id).manifest_sha256 == (
        manifest.manifest_sha256)
    raw = json.loads((artifact / "manifest.json").read_text())
    assert raw["schema_version"] == 2 and raw["engine_version"] == eng.BACKUP_ENGINE_VERSION
    assert raw["dump"]["format"] == "directory" and raw["dump"]["path"] == "db.dir"
    assert raw["dump"]["jobs"] == 3 and raw["dump"]["file_count"] == 3
    assert raw["requires"] == [] and raw["dump"]["table_count"] == 1
    assert [f["path"] for f in raw["files"]] == [
        "db.dir/3001.dat.zst", "db.dir/3002.dat.zst", "db.dir/toc.dat"]
    assert raw["dump"]["size_bytes"] == len(b"toc") + len(b"rows") + len(b"more rows")
    assert raw["dump"]["toc_entries"] == 5 and raw["dump"]["owners"] == ["app_owner"]
    sums = (artifact / "SHA256SUMS").read_text().splitlines()
    assert [line.split("  ")[1] for line in sums] == [
        "db.dir/3001.dat.zst", "db.dir/3002.dat.zst", "db.dir/toc.dat", "manifest.json"]
    # 권한은 modes로 맞춘다(pg_dump가 만든 0755 디렉터리도).
    assert (artifact / "db.dir").stat().st_mode & 0o777 == 0o700
    assert all((artifact / "db.dir" / n).stat().st_mode & 0o777 == 0o600
               for n in ("toc.dat", "3001.dat.zst"))
    assert not list((root / "map_app").glob(".*.partial"))
    record = eng.list_backups(root, "map_app")[0].to_json()
    assert (record["schema_version"], record["dump_format"], record["file_count"]) == (
        2, "directory", 3)
    assert record["sha256_kind"] == "content_digest"
    trust = eng.TrustPolicy.current_user()
    result = eng.verify_backup(tools, root, "map_app", manifest.backup_id, level="toc",
                               trust=trust, block_untrusted=True)
    assert result.ok and result.trusted, result.findings
    assert eng.dump_path(root, manifest) == artifact / "db.dir"


@posix
def test_create_backup_zstd_fallback_and_cleanup(tmp_path):
    root = _root(tmp_path)
    tools = FakeTools(zstd=False)
    manifest = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i",
                                 dump_format="directory")
    assert [c[1] for c in tools.calls] == ["zstd:3", "gzip:6"]
    assert len(tools.adopted) == 2  # 다시 쓰기 전 지우기 전에도 소유자를 돌려받는다
    assert manifest.dump["compression"] == "gzip:6"
    assert {f["path"] for f in manifest.files} == {
        "db.dir/toc.dat", "db.dir/3001.dat.gz", "db.dir/3002.dat.gz"}
    for bad_tools in (FakeTools(toc_fails=True), FakeTools(symlink=True)):
        with pytest.raises(eng.BackupError) as exc:
            eng.create_backup(bad_tools, root, "map_app", "kor_travel_map", instance="i",
                              dump_format="directory")
        assert exc.value.code in {"TOC_UNREADABLE", "DUMP_FAILED"}
        assert bad_tools.adopted, "실패 경로에서도 partial을 지우기 전에 adopt_output을 부른다"
        assert not list((root / "map_app").glob(".*.partial"))
    assert [r.backup_id for r in eng.list_backups(root, "map_app")] == [manifest.backup_id]


@posix
def test_writer_default_is_directory_and_custom_is_explicit(tmp_path):
    """기본 출력은 v2·directory다. custom 한 파일은 `dump_format="custom"`으로 고른다."""
    root = _root(tmp_path)
    tools = FakeTools()
    default = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i")
    raw = json.loads((root / "map_app" / default.backup_id / "manifest.json").read_text())
    assert raw["schema_version"] == 2 and raw["dump"]["format"] == "directory"
    assert raw["dump"]["path"] == "db.dir" and raw["dump"]["jobs"] == 4
    assert "filename" not in raw["dump"] and raw["requires"] == []
    assert tools.calls == [("directory", "zstd:3", 4, False)]
    assert eng.verify_backup(tools, root, "map_app", default.backup_id, level="toc").ok
    kinds = {r.backup_id: r.to_json()["sha256_kind"] for r in eng.list_backups(root, "map_app")}
    assert kinds == {default.backup_id: "content_digest"}
    custom = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i",
                               dump_format="custom", jobs=8)
    assert tools.calls[-1] == ("custom", "zstd:3", False)
    assert custom.schema_version == 2 and custom.dump_format == "custom"
    assert custom.dump["jobs"] == 1 and custom.dump["table_count"] == 1
    assert custom.dump["sha256"] == _sha(b"custom-dump") == custom.files[0]["sha256"]
    assert eng.verify_backup(tools, root, "map_app", custom.backup_id, level="toc").ok
    kinds = {r.backup_id: r.to_json()["sha256_kind"] for r in eng.list_backups(root, "map_app")}
    assert kinds[custom.backup_id] == "file"
    # custom은 출력 hook을 부르지 않는다.
    assert len(tools.prepared) == 1 and len(tools.adopted) == 1
    for kwargs in ({"dump_format": "tar"}, {"manifest_version": 2}):
        with pytest.raises((eng.BackupError, TypeError)) as exc:
            eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i", **kwargs)
        if isinstance(exc.value, eng.BackupError):
            assert exc.value.code == "FORMAT_UNSUPPORTED"
    with pytest.raises(eng.BackupError):
        eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i", jobs=0)


@posix
def test_verify_detects_layout_tampering(tmp_path):
    root = _root(tmp_path)
    tools = FakeTools()
    manifest = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i",
                                 dump_format="directory")
    artifact = root / "map_app" / manifest.backup_id
    sums_path = artifact / "SHA256SUMS"
    original = sums_path.read_text()

    def verify():
        result = eng.verify_backup(tools, root, "map_app", manifest.backup_id)
        return result.ok, {f.message for f in result.findings}

    assert verify()[0]
    # 앱 부가 파일은 SHA256SUMS에 있으면 받는다(manifest files는 덤프만).
    (artifact / "evidence.jsonl").write_bytes(b"{}\n")
    sums_path.write_text(original + f"{_sha(b'{}' + chr(10).encode())}  evidence.jsonl\n")
    assert verify()[0]
    # 덤프 디렉터리 안에 manifest 밖 파일이 생기면 SHA256SUMS에 올려도 막는다.
    extra = artifact / "db.dir" / "9999.dat.zst"
    extra.write_bytes(b"planted")
    sums_path.write_text(sums_path.read_text() + f"{_sha(b'planted')}  db.dir/9999.dat.zst\n")
    ok, messages = verify()
    assert not ok and "manifest와 덤프가 다릅니다" in messages
    extra.unlink()
    sums_path.write_text(original)
    (artifact / "evidence.jsonl").unlink()
    assert verify()[0]
    # 덤프 파일이 빠지면 목록 불일치.
    chunk = artifact / "db.dir" / "3002.dat.zst"
    data = chunk.read_bytes()
    chunk.unlink()
    assert not verify()[0]
    chunk.write_bytes(data)
    chunk.chmod(0o600)
    assert verify()[0]
    # 두 단계 하위 디렉터리·symlink는 덮을 수 없는 배치다.
    nested = artifact / "db.dir" / "sub"
    nested.mkdir()
    (nested / "x").write_bytes(b"x")
    ok, messages = verify()
    assert not ok and any("일반 파일이 아닙니다" in m for m in messages)
    shutil.rmtree(nested)
    os.symlink(chunk, artifact / "db.dir" / "link.dat")
    assert not verify()[0]
    problems = eng.check_trust(root, "map_app", manifest.backup_id,
                               eng.TrustPolicy.current_user())
    assert any("symlink" in p for p in problems)
    (artifact / "db.dir" / "link.dat").unlink()
    # 덤프 안 파일 하나의 group 쓰기도 신뢰 위반이다.
    chunk.chmod(0o620)
    assert any("3002.dat.zst" in p for p in eng.check_trust(
        root, "map_app", manifest.backup_id, eng.TrustPolicy.current_user()))


@posix
def test_gc_mixes_formats_and_keeps_unsupported_versions(tmp_path, monkeypatch):
    root = _root(tmp_path)
    tools = FakeTools()
    ids = iter(f"2026120{d}T000000Z-0000000{d}" for d in range(1, 10))
    monkeypatch.setattr(eng, "new_backup_id", lambda now=None: next(ids))
    custom_a = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i",
                                 dump_format="custom")
    custom_b = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i",
                                 dump_format="custom")
    old_dir = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i")
    new_dir = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i")
    # 앞으로 나올 v3 artifact는 읽지 못해도 지우지 않는다.
    future = root / "map_app" / "20261209T000000Z-000000ff"
    future.mkdir(mode=0o700)
    (future / "manifest.json").write_text(json.dumps({"kind": eng.MANIFEST_KIND,
                                                      "schema_version": 3}))
    records = {r.backup_id: r for r in eng.list_backups(root, "map_app")}
    assert records[future.name].state == "unreadable"
    assert records[future.name].reason == "MANIFEST_UNSUPPORTED"
    # 지우다 멈춘 흔적은 나이와 무관하게 정리한다.
    leftover = root / "map_app" / ".20261101T000000Z-0000000e.deleting"
    (leftover / "db.dir").mkdir(parents=True)
    result = eng.gc_backups(root, "map_app", eng.RetentionPolicy(keep_count=2),
                            system_identifier="7412", dry_run=True)
    assert set(result.delete) == {custom_a.backup_id, custom_b.backup_id}
    assert set(result.kept) == {old_dir.backup_id, new_dir.backup_id}
    assert result.unreadable == (future.name,) and leftover.name in result.stale_partials
    assert result.freed_bytes == len(b"custom-dump") * 2 + sum(
        (root / "map_app" / b / "manifest.json").stat().st_size
        + (root / "map_app" / b / "SHA256SUMS").stat().st_size
        for b in (custom_a.backup_id, custom_b.backup_id))
    # 보존이 directory만 세지 않는다: custom 하나를 최신 검증본으로 두면 남는다.
    kept = eng.gc_backups(root, "map_app", eng.RetentionPolicy(keep_count=2),
                          system_identifier="7412", verified=frozenset({custom_a.backup_id}))
    assert kept.kept[custom_a.backup_id] == "newest_verified"
    eng.gc_backups(root, "map_app", eng.RetentionPolicy(keep_count=2),
                   system_identifier="7412", dry_run=False, tools=tools)
    left = sorted(p.name for p in (root / "map_app").iterdir() if not p.name.startswith("."))
    assert left == sorted([old_dir.backup_id, new_dir.backup_id, future.name])
    assert not leftover.exists()
    assert not list((root / "map_app").glob(".*.deleting"))
    # 디렉터리 크기는 db.dir 안 파일까지 센다.
    assert eng._dir_bytes(root / "map_app" / new_dir.backup_id) > new_dir.dump["size_bytes"]


@posix
def test_unsupported_schema_artifacts_are_unreadable_and_never_deleted(tmp_path):
    """옛 v1·모르는 판이 섞인 역할: 목록은 unreadable, 보존 정리는 지우지 않는다(fail-closed)."""
    root = _root(tmp_path)
    versions = {"20261201T000000Z-00000001": 1, "20261202T000000Z-00000002": 3,
                "20261203T000000Z-00000003": 0, "20261204T000000Z-00000004": True,
                "20261205T000000Z-00000005": "2"}
    for backup_id, version in versions.items():
        _artifact(root, backup_id, created="2026-12-01T00:00:00Z", schema_version=version)
    # 옛 v1 artifact 모양(`dump.filename`, files·requires 없음)도 같다.
    legacy = _artifact(root, "20261206T000000Z-00000006", created="2026-12-01T00:00:00Z",
                       schema_version=1)
    body = json.loads((legacy / "manifest.json").read_text())
    for key in ("files", "requires", "engine_version"):
        del body[key]
    body["dump"] = {"format": "custom", "filename": "db.dump", "size_bytes": 3,
                    "sha256": _sha(b"abc"), "toc_sha256": "b" * 64, "toc_entries": 1,
                    "owners": ["o"], "pg_dump_major": 18, "pg_restore_major": 18,
                    "no_owner": False, "compression": "zstd:3"}
    (legacy / "manifest.json").write_text(json.dumps(body))
    good = [_artifact(root, f"2026121{d}T000000Z-0000001{d}", created=f"2026-12-1{d}T00:00:00Z")
            for d in range(1, 4)]
    records = {r.backup_id: r for r in eng.list_backups(root, "map_app")}
    unsupported = {*versions, legacy.name}
    for backup_id in unsupported:
        assert (records[backup_id].state, records[backup_id].reason) == (
            "unreadable", "MANIFEST_UNSUPPORTED")
        quick = eng.verify_backup(None, root, "map_app", backup_id)
        assert not quick.ok and {f.code for f in quick.findings} == {"MANIFEST_UNSUPPORTED"}
    policy = eng.RetentionPolicy(keep_count=1)
    dry = eng.gc_backups(root, "map_app", policy, system_identifier="1")
    assert set(dry.unreadable) == unsupported and not unsupported & set(dry.delete)
    eng.gc_backups(root, "map_app", policy, system_identifier="1", dry_run=False,
                   tools=FakeTools())
    left = {p.name for p in (root / "map_app").iterdir() if not p.name.startswith(".")}
    assert unsupported <= left
    assert (left - unsupported) == {good[-1].name}


def test_check_restored_reports_missing_tables(tmp_path):
    class Tools:
        def list_toc(self, host_path):
            return LISTING

        def sql(self, database, script, *, variables=None, single_transaction=False,
                application_name="ktdb"):
            assert json.loads(variables["rels"]) == [["app", "things"]]
            return [["app", "things"]]

    with pytest.raises(eng.BackupError) as exc:
        swap._check_restored(Tools(), "db", tmp_path, "ktdb", 1)
    assert exc.value.code == "RESTORE_INCOMPLETE" and "app.things" in exc.value.message


def test_check_restored_fails_closed_when_toc_parser_reads_less(tmp_path):
    """TOC 파서가 테이블을 덜 읽으면 확인이 비어 통과하지 않는다(R1-7·R2-8)."""
    class Tools:
        def __init__(self, listing):
            self.listing, self.queried = listing, 0

        def list_toc(self, host_path):
            return self.listing

        def sql(self, database, script, *, variables=None, single_transaction=False,
                application_name="ktdb"):
            self.queried += 1
            return []

    # manifest는 테이블 2개를 기록했는데 TOC에서 1개만 읽힌다 → 막는다.
    with pytest.raises(eng.BackupError) as exc:
        swap._check_restored(Tools(LISTING), "db", tmp_path, "ktdb", 2)
    assert exc.value.code == "RESTORE_INCOMPLETE" and "manifest" in exc.value.message
    # 같으면 통과, 0개 기록·0개 파싱도 통과(검사할 테이블이 없다).
    swap._check_restored(Tools(LISTING), "db", tmp_path, "ktdb", 1)
    schema_only = "3; 2615 16390 SCHEMA - app app_owner\n"
    swap._check_restored(Tools(schema_only), "db", tmp_path, "ktdb", 0)
    # 이름에 공백이 있는 테이블만 있는 TOC는 0개로 읽히므로 기록한 1개와 달라 막힌다.
    spaced = "211; 1259 16392 TABLE app my table app_owner\n"
    with pytest.raises(eng.BackupError) as exc:
        swap._check_restored(Tools(spaced), "db", tmp_path, "ktdb", 1)
    assert exc.value.code == "RESTORE_INCOMPLETE"


# --- 설계 리뷰 반영(§12.9): 입력 검증·hook 계약·잠금·gc 견고성·token --------------------------


def test_regexes_reject_trailing_newline():
    """`$`는 끝의 줄바꿈 하나를 받는다 — 모든 형식 검사는 `\\Z`다(R1-8)."""
    for bad in ("map_app\n", "kor_travel_map\n"):
        with pytest.raises(eng.BackupError):
            eng._role(bad)
    with pytest.raises(eng.BackupError):
        eng._ident("db\n", "DB")
    assert not eng._BACKUP_ID.match("20261217T030000Z-1a2b3c4d\n")
    assert not eng._SHA.match("a" * 64 + "\n")
    assert not eng._REL_PATH.match("db.dir/toc.dat\n")
    assert not eng._DIR_MEMBER.match("db.dir/toc.dat\n")
    assert not eng._COMPRESSION.match("zstd:3\n") and not eng._COMPRESSION.match("none\n")
    assert not eng._LABEL_KEY.match("key\n")
    assert not swap._RUN_ID.match("20261217T030000Z-1a2b3c4d\n")
    for bad in (_manifest(backup_id="20261217T030000Z-1a2b3c4d\n"), _manifest(role="map_app\n")):
        with pytest.raises(eng.BackupError):
            eng.Manifest.from_json(bad)
    sha_bad = _manifest()
    sha_bad["dump"]["sha256"] = "a" * 64 + "\n"
    with pytest.raises(eng.BackupError):
        eng.Manifest.from_json(sha_bad)
    with pytest.raises(eng.BackupError):
        eng._artifact_dir(Path("/x"), "map_app", "20261217T030000Z-1a2b3c4d\n")
    files = _files(("db.dir/toc.dat\n", b"toc"))
    with pytest.raises(eng.BackupError):
        eng.Manifest.from_json(_manifest_v2(files))


def test_requires_unknown_feature_is_unsupported_and_never_deleted(tmp_path):
    data = _manifest_v2()
    assert eng.Manifest.from_json({**data, "requires": []}).requires == ()
    assert eng.Manifest.from_json(data).requires == ()  # 없으면 []
    with pytest.raises(eng.BackupError) as exc:
        eng.Manifest.from_json({**data, "requires": ["encrypted_dump"]})
    assert exc.value.code == "MANIFEST_UNSUPPORTED"
    # 모르는 기능이 요구하는 다른 모양의 필드가 있어도 검증 전에 판정한다.
    odd = {**data, "requires": ["sidecar"], "files": "new-shape", "dump": {"format": "x"}}
    with pytest.raises(eng.BackupError) as exc:
        eng.Manifest.from_json(odd)
    assert exc.value.code == "MANIFEST_UNSUPPORTED"
    for bad in ("sidecar", [1], ["Bad Name"], [None], {"a": 1}):
        with pytest.raises(eng.BackupError) as exc:
            eng.Manifest.from_json({**data, "requires": bad})
        assert exc.value.code == "MANIFEST_INVALID"
    # 목록은 unreadable, 보존 정리는 지우지 않는다.
    root = _root(tmp_path)
    folder = root / "map_app" / "20261217T030000Z-1a2b3c4d"
    folder.mkdir(parents=True, mode=0o700)
    (folder / "manifest.json").write_text(json.dumps({**data, "requires": ["sidecar"]}))
    record, = eng.list_backups(root, "map_app")
    assert (record.state, record.reason) == ("unreadable", "MANIFEST_UNSUPPORTED")
    assert eng.Manifest.from_json(data).to_json()["requires"] == []


@posix
def test_manifest_field_types_and_source(tmp_path):
    """잘못된 형의 값이 보존 정리·복원 계획에서 raw 예외를 내지 않는다(R1-9·R1-10)."""
    def invalid(body):
        with pytest.raises(eng.BackupError) as exc:
            eng.Manifest.from_json(body)
        assert exc.value.code == "MANIFEST_INVALID"

    for source in ({"instance": "i", "system_identifier": ["x"]},
                   {"instance": "i", "system_identifier": {"a": 1}},
                   {"instance": 3, "system_identifier": "1"}, "source", None):
        invalid(_manifest(source=source))
        invalid(_manifest_v2(source=source))
    eng.Manifest.from_json(_manifest(source={"instance": "i", "system_identifier": None}))
    for bad in ("o", [1], [["x"]], {"a": 1}):  # owners 형 검사
        body = _manifest()
        body["dump"]["owners"] = bad
        invalid(body)
    for bad in ("no", 0, None):
        body = _manifest()
        body["dump"]["no_owner"] = bad
        invalid(body)
    body = _manifest()
    body["dump"]["path"] = "../db.dump"
    invalid(body)  # 덤프 경로는 형식에 묶인 고정값뿐
    body = _manifest()
    del body["dump"]["table_count"]
    invalid(body)  # table_count는 필수(복원 확인 fail-open 차단)
    body["dump"]["table_count"] = -1
    invalid(body)
    body["dump"]["table_count"] = "3"
    invalid(body)
    # 목록·보존 정리는 그 artifact만 unreadable로 두고 계속한다.
    root = _root(tmp_path)
    _artifact(root, "20261217T030000Z-00000001", created="2026-12-17T03:00:00Z")
    bad = root / "map_app" / "20261217T040000Z-00000002"
    bad.mkdir(mode=0o700)
    (bad / "manifest.json").write_text(json.dumps(
        _manifest(backup_id=bad.name, source={"instance": "i", "system_identifier": ["x"]})))
    records = {r.backup_id: r for r in eng.list_backups(root, "map_app")}
    assert records[bad.name].state == "unreadable"
    result = eng.gc_backups(root, "map_app", eng.RetentionPolicy(keep_count=1),
                            system_identifier="1")
    assert result.unreadable == (bad.name,) and result.delete == ()


@pytest.mark.parametrize("duration", [
    "Infinity", "-Infinity", "NaN", "1.5", "true", "false", "-1", '"3"', "1e400",
])
def test_manifest_duration_ms_must_be_a_plain_nonnegative_int(duration):
    text = json.dumps(_manifest()).replace('"duration_ms": 1,', f'"duration_ms": {duration},')
    assert f'"duration_ms": {duration},' in text
    with pytest.raises(eng.BackupError) as exc:
        eng.Manifest.from_json(json.loads(text))
    assert exc.value.code == "MANIFEST_INVALID"


@posix
def test_corrupt_manifests_are_unreadable_and_never_raise_or_block_gc(tmp_path):
    """깊은 중첩·Infinity·bool·거대한 정수 manifest는 raw 예외 없이 unreadable이다."""
    root = _root(tmp_path)
    good = _artifact(root, "20261217T030000Z-00000001", created="2026-12-17T03:00:00Z")
    bodies = {
        "20261217T040000Z-00000002": ("[" * 100000 + "]" * 100000).encode(),
        "20261217T050000Z-00000003": json.dumps(_manifest(
            backup_id="20261217T050000Z-00000003")).replace(
                '"duration_ms": 1,', '"duration_ms": Infinity,').encode(),
        "20261217T060000Z-00000004": json.dumps(_manifest(
            backup_id="20261217T060000Z-00000004")).replace(
                '"duration_ms": 1,', '"duration_ms": true,').encode(),
        "20261217T070000Z-00000005": ('{"kind": "x", "n": ' + "9" * 5000 + "}").encode(),
    }
    for name, body in bodies.items():
        folder = root / "map_app" / name
        folder.mkdir(mode=0o700)
        (folder / "manifest.json").write_bytes(body)
        with pytest.raises(eng.BackupError) as exc:
            eng.load_manifest(root, "map_app", name)
        assert exc.value.code in {"MANIFEST_INVALID", "MANIFEST_UNSUPPORTED"}
    records = {r.backup_id: r for r in eng.list_backups(root, "map_app")}
    assert records[good.name].state == "available"
    assert all(records[n].state == "unreadable" for n in bodies)
    assert not eng.verify_backup(None, root, "map_app", "20261217T040000Z-00000002").ok
    result = eng.gc_backups(root, "map_app", eng.RetentionPolicy(keep_count=1),
                            system_identifier="1")
    assert set(result.unreadable) == set(bodies) and not set(result.delete) & set(bodies)
    for name in bodies:
        assert (root / "map_app" / name).is_dir()
    # 깨진 artifact 하나가 새 백업(create_backup의 목록 읽기)을 막지 않는다.
    manifest = eng.create_backup(FakeTools(), root, "map_app", "kor_travel_map", instance="i")
    assert manifest.backup_id


@posix
def test_unreadable_artifacts_never_raise_raw_errors(tmp_path):
    root = _root(tmp_path)
    tools = FakeTools()
    good = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i",
                             dump_format="directory")
    artifact = root / "map_app" / good.backup_id
    # UTF-8이 아닌 파일 이름: 정렬 키가 UnicodeEncodeError를 내지 않고 배치 위반이 된다.
    weird = os.fsdecode(b"bad\xff.dat")
    (artifact / "db.dir" / weird).write_bytes(b"x")
    result = eng.verify_backup(tools, root, "map_app", good.backup_id, level="toc")
    assert not result.ok and "CHECKSUM_MISMATCH" in {f.code for f in result.findings}
    assert isinstance(eng.check_trust(root, "map_app", good.backup_id,
                                      eng.TrustPolicy.current_user()), list)  # 예외 없이
    assert eng.list_backups(root, "map_app")[0].state == "available"
    assert eng.gc_backups(root, "map_app", eng.RetentionPolicy(keep_count=1),
                          system_identifier="7412").delete == ()
    (artifact / "db.dir" / weird).unlink()
    if os.geteuid() == 0:
        pytest.skip("root는 권한 오류를 만들 수 없다")
    # 권한 오류도 BackupError/finding이다.
    (artifact / "manifest.json").chmod(0)
    assert eng.list_backups(root, "map_app")[0].state == "unreadable"
    blocked = eng.verify_backup(tools, root, "map_app", good.backup_id)
    assert not blocked.ok
    (artifact / "manifest.json").chmod(0o600)
    (root / "map_app").chmod(0)
    try:
        with pytest.raises(eng.BackupError) as exc:
            eng.list_backups(root, "map_app")
        assert exc.value.code == "ARTIFACT_UNREADABLE"
    finally:
        (root / "map_app").chmod(0o700)


@posix
@pytest.mark.parametrize("role", [None, "map_app"])
@pytest.mark.parametrize("locked, mode", [
    (".", 0), ("root", 0), ("root", 0o400), ("root", 0o100), ("root/map_app", 0),
    ("root/map_app", 0o400),
], ids=["parent", "root", "root-list-only", "root-enter-only", "role", "role-list-only"])
def test_unreadable_directory_is_an_error_not_an_empty_list(tmp_path, role, locked, mode):
    """Python 3.12와 3.14 모두 `ARTIFACT_UNREADABLE`이다. 3.14의 `is_dir()`은 권한 오류를 숨긴다."""
    if os.geteuid() == 0:
        pytest.skip("root는 권한 오류를 만들 수 없다")
    root = tmp_path / "base" / "root"
    (root / "map_app" / "20260101T000000Z-0123abcd").mkdir(parents=True)
    target = tmp_path / "base" / locked
    target.chmod(mode)
    try:
        if role and mode == 0o100:  # 들어갈 수만 있어도 역할을 지정하면 그 디렉터리는 읽힌다.
            assert [r.state for r in eng.list_backups(root, role)] == ["unreadable"]
            return
        with pytest.raises(eng.BackupError) as exc:
            eng.list_backups(root, role)
        assert exc.value.code == "ARTIFACT_UNREADABLE"
    finally:
        target.chmod(0o700)


@posix
def test_missing_or_non_directory_backup_path_is_an_empty_list(tmp_path):
    root = tmp_path / "root"
    assert eng.list_backups(root) == eng.list_backups(root, "map_app") == []
    root.mkdir()
    (root / "map_app").write_text("x")
    (root / "geo").symlink_to(tmp_path / "gone")
    (root / "loop").symlink_to(root / "loop")
    assert eng.list_backups(root) == eng.list_backups(root, "map_app") == []
    assert eng.list_backups(root / "map_app", "geo") == []
    # 목록에 섞인 순환 링크는 건너뛰지만, 직접 가리킨 곳이 순환 링크면 오류다.
    for path, role in ((root / "loop", None), (root / "loop", "geo"), (root, "loop")):
        with pytest.raises(eng.BackupError) as exc:
            eng.list_backups(path, role)
        assert exc.value.code == "ARTIFACT_UNREADABLE"


@posix
def test_artifact_removed_while_listing_is_unreadable(tmp_path, monkeypatch):
    root = tmp_path / "root"
    entry = root / "map_app" / "20260101T000000Z-0123abcd"
    entry.mkdir(parents=True)
    original = eng._entries

    def entries(directory):
        found = original(directory)
        if directory == entry.parent:
            entry.rmdir()
        return found

    monkeypatch.setattr(eng, "_entries", entries)
    record, = eng.list_backups(root, "map_app")
    assert record.state == "unreadable"


@posix
def test_directory_preflight_and_output_hooks(tmp_path):
    root = _root(tmp_path)

    class CustomOnly:
        """dump_directory_to가 없는 어댑터."""

    with pytest.raises(eng.BackupError) as exc:
        eng.create_backup(CustomOnly(), root, "map_app", "kor_travel_map", instance="i",
                          dump_format="directory")
    assert exc.value.code == "FORMAT_UNSUPPORTED"

    class NeedsHooks(FakeTools):
        needs_output_hooks = True
        prepare_output = None

    with pytest.raises(eng.BackupError) as exc:
        eng.create_backup(NeedsHooks(), root, "map_app", "kor_travel_map", instance="i",
                          dump_format="directory")
    assert exc.value.code == "OUTPUT_HOOK_MISSING" and "prepare_output" in exc.value.message

    class Typo(FakeTools):
        adopt_output = None

        def adopt_outputs(self, host_path):
            raise AssertionError("이름이 틀려 불리지 않는다")

    with pytest.raises(eng.BackupError) as exc:
        eng.create_backup(Typo(), root, "map_app", "kor_travel_map", instance="i",
                          dump_format="directory")
    assert exc.value.code == "OUTPUT_HOOK_MISSING" and "adopt_outputs" in exc.value.message

    class NoHooks(FakeTools):
        """hook도 선언도 없는 로컬 어댑터는 그대로 쓴다."""
        prepare_output = None
        adopt_output = None

    manifest = eng.create_backup(NoHooks(), root, "map_app", "kor_travel_map", instance="i",
                                 dump_format="directory")
    assert manifest.dump_format == "directory"

    class PrepareFails(FakeTools):
        def prepare_output(self, partial):
            raise RuntimeError("chown failed: secret path")

    with pytest.raises(eng.BackupError) as exc:
        eng.create_backup(PrepareFails(), root, "map_app", "kor_travel_map", instance="i",
                          dump_format="directory")
    assert exc.value.code == "OUTPUT_HOOK_FAILED" and "secret" not in str(exc.value)

    class AdoptFails(FakeTools):
        def adopt_output(self, host_path):
            raise ValueError("bad")

    with pytest.raises(eng.BackupError) as exc:
        eng.create_backup(AdoptFails(), root, "map_app", "kor_travel_map", instance="i",
                          dump_format="directory")
    assert exc.value.code == "OUTPUT_HOOK_FAILED"
    assert not list((root / "map_app").glob(".*.partial"))

    class Recorder(FakeTools):
        def adopt_output(self, host_path):
            self.adopted.append(host_path.exists())

    failing = Recorder(toc_fails=True)
    with pytest.raises(eng.BackupError):
        eng.create_backup(failing, root, "map_app", "kor_travel_map", instance="i",
                          dump_format="directory")
    # 덤프 직후 한 번, 실패 경로의 partial 삭제 직전에 한 번 — 모두 출력이 있을 때 불린다.
    assert failing.adopted == [True, True]
    assert not list((root / "map_app").glob(".*.partial"))


@posix
@pytest.mark.parametrize("hook", ["prepare_output", "adopt_output"])
def test_create_backup_resets_partial_dir_mode_after_hooks(tmp_path, hook):
    """어댑터 hook이 partial 디렉터리 mode를 넓혀도 공개된 artifact는 신뢰 검사를 통과한다."""
    root = _root(tmp_path)

    class Widening(FakeTools):
        def prepare_output(self, partial):
            super().prepare_output(partial)
            if hook == "prepare_output":
                os.chmod(partial, 0o777)

        def adopt_output(self, host_path):
            super().adopt_output(host_path)
            if hook == "adopt_output":
                os.chmod(host_path.parent, 0o777)

    tools = Widening()
    manifest = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i",
                                 dump_format="directory")
    artifact = root / "map_app" / manifest.backup_id
    assert artifact.stat().st_mode & 0o777 == 0o700
    trust = eng.TrustPolicy.current_user()
    assert eng.check_trust(root, "map_app", manifest.backup_id, trust) == []
    result = eng.verify_backup(tools, root, "map_app", manifest.backup_id, level="toc",
                               trust=trust, block_untrusted=True)
    assert result.ok and result.trusted, result.findings


@posix
def test_partial_dir_mode_failure_is_artifact_mode(tmp_path, monkeypatch):
    root = _root(tmp_path)
    real_chmod = os.chmod
    seen: list[str] = []

    def chmod(path, mode, **kwargs):
        if Path(path).name.endswith(".partial"):
            seen.append(Path(path).name)
            if len(seen) > 1:  # 첫 번째는 만들 때, 두 번째가 hook 뒤 다시 맞추는 호출이다
                raise PermissionError("not the owner")
        real_chmod(path, mode, **kwargs)

    monkeypatch.setattr(eng.os, "chmod", chmod)
    with pytest.raises(eng.BackupError) as exc:
        eng.create_backup(FakeTools(), root, "map_app", "kor_travel_map", instance="i",
                          dump_format="directory")
    assert exc.value.code == "ARTIFACT_MODE" and len(seen) == 2
    monkeypatch.undo()
    assert not list((root / "map_app").glob(".*.partial"))


@posix
def test_artifact_mode_error_cleans_partial(tmp_path, monkeypatch):
    root = _root(tmp_path)
    real_chmod = os.chmod

    def chmod(path, mode, **kwargs):
        if Path(path).name == "3001.dat.zst":
            raise PermissionError("not the owner")
        real_chmod(path, mode, **kwargs)

    monkeypatch.setattr(eng.os, "chmod", chmod)
    with pytest.raises(eng.BackupError) as exc:
        eng.create_backup(FakeTools(), root, "map_app", "kor_travel_map", instance="i",
                          dump_format="directory")
    assert exc.value.code == "ARTIFACT_MODE"
    monkeypatch.undo()
    assert not list((root / "map_app").glob(".*.partial"))
    assert eng.list_backups(root, "map_app") == []


@posix
def test_create_backup_rechecks_advisory_lock_before_publish(tmp_path):
    root = _root(tmp_path)
    lost = FakeTools(lost=True)
    with pytest.raises(eng.BackupError) as exc:
        eng.create_backup(lost, root, "map_app", "kor_travel_map", instance="i")
    assert exc.value.code == "LOCK_LOST"
    assert eng.list_backups(root, "map_app") == []
    assert not list((root / "map_app").glob(".*.partial"))
    assert any("pg_locks" in q for q in lost.session_log)
    with pytest.raises(eng.BackupError) as exc:
        eng.create_backup(FakeTools(busy=True), root, "map_app", "kor_travel_map", instance="i")
    assert exc.value.code == "ROLE_BUSY"
    ok = FakeTools()
    eng.create_backup(ok, root, "map_app", "kor_travel_map", instance="i")
    assert ok.session_log[-1] == "close"


@posix
def test_too_many_files_cap(tmp_path, monkeypatch):
    root = _root(tmp_path)
    tools = FakeTools()
    good = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i",
                             dump_format="directory")
    monkeypatch.setattr(eng, "MAX_DUMP_FILES", 2)
    with pytest.raises(eng.BackupError) as exc:
        eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i",
                          dump_format="directory")
    assert exc.value.code == "TOO_MANY_FILES"
    assert not list((root / "map_app").glob(".*.partial"))
    record, = eng.list_backups(root, "map_app")
    assert (record.state, record.reason) == ("unreadable", "TOO_MANY_FILES")
    result = eng.verify_backup(tools, root, "map_app", good.backup_id)
    assert not result.ok and "TOO_MANY_FILES" in {f.code for f in result.findings}
    # 읽지 못하는 artifact는 지우지 않는다.
    assert eng.gc_backups(root, "map_app", eng.RetentionPolicy(keep_count=1),
                          system_identifier="7412").unreadable == (good.backup_id,)


def test_dump_bytes_counts_the_tree(tmp_path):
    folder = tmp_path / "db.dir"
    folder.mkdir()
    (folder / "toc.dat").write_bytes(b"x" * 10)
    (folder / "3001.dat.zst").write_bytes(b"y" * 32)
    if os.name == "posix":
        os.symlink(folder / "toc.dat", folder / "link")
    assert eng.dump_bytes(folder) == 42
    assert eng.dump_bytes(folder / "toc.dat") == 10


def _three_ids(monkeypatch):
    ids = iter(f"2026120{d}T000000Z-0000000{d}" for d in range(1, 10))
    monkeypatch.setattr(eng, "new_backup_id", lambda now=None: next(ids))


@posix
def test_gc_isolates_failures_and_reports_them(tmp_path, monkeypatch):
    root = _root(tmp_path)
    tools = FakeTools()
    _three_ids(monkeypatch)
    made = [eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i",
                              dump_format="directory") for _ in range(4)]
    first, second, keep_a, keep_b = (m.backup_id for m in made)
    second_bytes = eng._dir_bytes(root / "map_app" / second)
    policy = eng.RetentionPolicy(keep_count=2)
    real_rmtree = eng.shutil.rmtree

    def rmtree(path, *args, **kwargs):
        if Path(path).name == f".{first}.deleting":
            raise PermissionError("busy")
        real_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(eng.shutil, "rmtree", rmtree)
    result = eng.gc_backups(root, "map_app", policy, system_identifier="7412",
                            dry_run=False, tools=tools)
    # 한 artifact의 실패가 나머지를 막지 않고, 지우지 못한 것은 freed에 세지 않는다.
    assert result.delete_failed == (first,)
    assert not (root / "map_app" / second).exists()
    assert (root / "map_app" / f".{first}.deleting").exists()
    assert result.freed_bytes == second_bytes
    assert result.to_json()["delete_failed"] == [first]
    monkeypatch.undo()
    # 남은 흔적은 다음 정리가 지운다.
    again = eng.gc_backups(root, "map_app", policy, system_identifier="7412",
                           dry_run=False, tools=tools)
    assert again.delete_failed == () and not (root / "map_app" / f".{first}.deleting").exists()
    assert (root / "map_app" / keep_a).exists() and (root / "map_app" / keep_b).exists()


@posix
def test_gc_does_not_count_silent_rmtree_failure_or_rename_failure(tmp_path, monkeypatch):
    root = _root(tmp_path)
    tools = FakeTools()
    _three_ids(monkeypatch)
    made = [eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i")
            for _ in range(4)]
    a, b, c, d = (m.backup_id for m in made)
    monkeypatch.setattr(eng.shutil, "rmtree", lambda path, *args, **kw: None)
    real_rename = os.rename

    def rename(src, dst):
        if Path(src).name == b:
            raise PermissionError("no")
        real_rename(src, dst)

    monkeypatch.setattr(eng.os, "rename", rename)
    result = eng.gc_backups(root, "map_app", eng.RetentionPolicy(keep_count=2),
                            system_identifier="7412", dry_run=False, tools=tools)
    # rmtree가 조용히 끝났지만 남았다(a), 이름 바꾸기 실패(b): 둘 다 지운 것으로 세지 않는다.
    assert set(result.delete_failed) == {a, b} and result.freed_bytes == 0
    assert (root / "map_app" / b).exists() and (root / "map_app" / f".{a}.deleting").exists()
    assert {c, d} <= {r.backup_id for r in eng.list_backups(root, "map_app")}


@posix
def test_gc_takes_advisory_role_lock_and_requires_tools_to_delete(tmp_path):
    root = _root(tmp_path)
    tools = FakeTools()
    eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i")
    policy = eng.RetentionPolicy(keep_count=1)
    with pytest.raises(eng.BackupError) as exc:
        eng.gc_backups(root, "map_app", policy, system_identifier="7412", dry_run=False)
    assert exc.value.code == "TOOL_MISSING"
    eng.gc_backups(root, "map_app", policy, system_identifier="7412")  # 점검만은 tools 없이
    gc_tools = FakeTools()
    eng.gc_backups(root, "map_app", policy, system_identifier="7412", tools=gc_tools)
    assert any("pg_try_advisory_lock" in q for q in gc_tools.session_log)
    with pytest.raises(eng.BackupError) as busy:
        eng.gc_backups(root, "map_app", policy, system_identifier="7412",
                       tools=FakeTools(busy=True))
    assert busy.value.code == "ROLE_BUSY"


@posix
def test_gc_partial_uses_newest_mtime_in_tree_and_tool_timeout(tmp_path):
    root = _root(tmp_path)
    (root / "map_app").mkdir(mode=0o700)
    now = datetime.fromtimestamp(2_000_000_000, UTC)
    partial = root / "map_app" / ".20261201T000000Z-00000001.partial"
    (partial / "db.dir").mkdir(parents=True)
    chunk = partial / "db.dir" / "3001.dat.zst"
    chunk.write_bytes(b"x")

    def age(path, hours):
        stamp = now.timestamp() - hours * 3600
        os.utime(path, (stamp, stamp))

    policy = eng.RetentionPolicy(keep_count=1)

    def stale(tools=None):
        return eng.gc_backups(root, "map_app", policy, system_identifier="1", now=now,
                              tools=tools).stale_partials

    for path in (chunk, partial / "db.dir", partial):
        age(path, 10)
    assert stale() == (partial.name,)
    # 하위 파일을 방금 썼으면(디렉터리 mtime은 그대로) 아직 쓰는 중이다.
    age(chunk, 1)
    assert stale() == ()
    # 6.5시간 전: 기본 기준(6시간)은 지우지만 도구 제한 시간(6시간)+1시간이면 둔다.
    age(chunk, 6.5)
    assert stale() == (partial.name,)
    assert stale(FakeTools(timeout=6 * 3600)) == ()
    age(chunk, 8)
    assert stale(FakeTools(timeout=6 * 3600)) == (partial.name,)


# --- LocalPgTools 하위 클래스: argv 접두사·container_path·directory 계약 --------------------


class _ContainerTools(eng.LocalPgTools):
    """Manager 배치: 호스트 경로를 컨테이너 경로로 바꾸고 복사 크기는 트리로 센다."""

    def container_path(self, host_path):
        return f"/backups/{host_path.name}"

    def restore_copy_bytes(self, host_path):
        assert host_path.is_dir(), "directory 덤프는 디렉터리를 받는다"
        return eng.dump_bytes(host_path)


def test_local_tools_directory_argv_prefix_and_container_path(tmp_path, monkeypatch):
    calls: list[tuple[list[str], dict]] = []

    def fake_run(argv, **kwargs):
        calls.append((list(argv), kwargs))
        return eng.subprocess.CompletedProcess(argv, 0, stdout=b"210; 1259 1 TABLE a b o\n",
                                               stderr=b"")

    monkeypatch.setattr(eng.subprocess, "run", fake_run)
    prefix = ("docker", "exec", "-i", "--user", "postgres", "pg")
    tools = _ContainerTools(argv_prefix=prefix)
    host = tmp_path / "db.dir"
    tools.dump_directory_to("kor_travel_map", host, compression="zstd:3", jobs=3,
                            no_owner=False)
    argv = calls[-1][0]
    assert tuple(argv[:6]) == prefix and argv[6] == "pg_dump"
    assert "--format=directory" in argv and "--jobs=3" in argv
    assert "--file=/backups/db.dir" in argv and "--no-sync" in argv
    assert argv[argv.index("--dbname") + 1] == "dbname=kor_travel_map application_name=ktdb"
    host.mkdir()
    assert tools.list_toc(host).startswith("210")
    argv, kwargs = calls[-1]
    assert argv[-3:] == ["pg_restore", "--list", "/backups/db.dir"] and kwargs["stdin"] is None
    single = tmp_path / "db.dump"
    single.write_bytes(b"x")
    tools.list_toc(single)
    assert calls[-1][0][-2:] == ["pg_restore", "--list"] and calls[-1][1]["stdin"] is not None
    app = "ktdb:20261217T030000Z-1a2b3c4d"
    tools.restore_from(host, "stg", jobs=2, application_name=app)
    argv = calls[-1][0]
    assert "--jobs=2" in argv and argv[-1] == "/backups/db.dir"
    assert argv[argv.index("--dbname") + 1].endswith(f"application_name={app}")
    (host / "toc.dat").write_bytes(b"1234")
    assert tools.restore_copy_bytes(host) == 4
    for jobs in (0, 33, True):
        with pytest.raises(eng.BackupError):
            tools.dump_directory_to("kor_travel_map", host, compression="zstd:3", jobs=jobs,
                                    no_owner=False)


# --- 복원 계획 token --------------------------------------------------------------------------


class PlanTools(FakeTools):
    """PostgreSQL 없이 `plan_restore_swap`을 돌리는 도구. 디렉터리 계약을 강제한다."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.copy_args: list[Path] = []

    def restore_copy_bytes(self, host_path):
        self.copy_args.append(host_path)
        if host_path.name == "db.dir":
            assert host_path.is_dir()
        return eng.dump_bytes(host_path)

    def list_toc(self, host_path):
        if host_path.name == "db.dir":
            assert host_path.is_dir(), "directory 덤프는 디렉터리를 받는다"
        return super().list_toc(host_path)

    def sql(self, database, script, *, variables=None, single_transaction=False,
            application_name="ktdb"):
        if "rolsuper" in script:
            return [["t"]]
        if "SELECT rolname FROM pg_catalog.pg_roles" in script:
            return [["app_owner"], ["postgres"]]
        if "pg_replication_slots" in script and "pg_subscription" in script:
            return [["0", "0", "0", "0"]]
        if "pg_size_bytes" in script:
            return [["1073741824", "0", "f", "0"]]
        if "FROM pg_catalog.pg_database WHERE datname" in script or "pg_locks" in script:
            return []
        return super().sql(database, script, variables=variables,
                           single_transaction=single_transaction,
                           application_name=application_name)


RUN = "20261218T000000Z-0a0b0c0d"


def _rewrite_manifest(artifact: Path, mutate) -> None:
    """manifest.json을 같은 뜻의 다른 bytes로 바꾸고 SHA256SUMS를 맞춘다(검증은 통과한다)."""
    path = artifact / "manifest.json"
    body = json.loads(path.read_text())
    mutate(body)
    path.write_text(json.dumps(body, indent=4, sort_keys=True) + "\n")
    lines = (artifact / "SHA256SUMS").read_text().splitlines()
    out = [f"{_sha(path.read_bytes())}  manifest.json" if line.endswith("  manifest.json")
           else line for line in lines]
    (artifact / "SHA256SUMS").write_text("\n".join(out) + "\n")


def _target(root, jobs=4):
    return swap.SwapTarget(root, "map_app", "kor_travel_map", eng.TrustPolicy.current_user(),
                           jobs=jobs)


@posix
def test_plan_token_binds_manifest_warnings_and_jobs(tmp_path):
    root = _root(tmp_path)
    tools = PlanTools()
    made = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i",
                             dump_format="directory", jobs=2)
    target = _target(root, 2)
    plan = swap.plan_restore_swap(tools, target, made.backup_id, run_id=RUN)
    assert plan.can_run, plan.findings
    assert {f.code for f in plan.findings if not f.blocking} == set()
    assert plan.to_json()["dump_format"] == "directory" and plan.dump_file_count == 3
    assert tools.copy_args and all(p.name == "db.dir" for p in tools.copy_args)
    assert swap.plan_restore_swap(tools, target, made.backup_id,
                                  run_id=RUN).plan_digest == plan.plan_digest
    # 복원 병렬 수가 다르면 token이 다르다.
    assert swap.plan_restore_swap(tools, _target(root, 3), made.backup_id,
                                  run_id=RUN).plan_digest != plan.plan_digest
    # manifest.json bytes가 바뀌면(해석은 같아도) token이 다르다.
    _rewrite_manifest(root / "map_app" / made.backup_id, lambda body: None)
    changed = swap.plan_restore_swap(tools, target, made.backup_id, run_id=RUN)
    assert changed.can_run and changed.plan_digest != plan.plan_digest
    # 경고(non-blocking) 코드가 달라져도 token이 다르다: pg_restore major가 다르면
    # TOC_TOOL_CHANGED 경고가 생긴다.
    class NewerRestore(PlanTools):
        def tool_majors(self):
            return {"pg_dump": 18, "pg_restore": 19, "psql": 18}

    limited = swap.plan_restore_swap(NewerRestore(), target, made.backup_id, run_id=RUN)
    assert "TOC_TOOL_CHANGED" in {f.code for f in limited.findings if not f.blocking}
    assert limited.plan_digest not in {plan.plan_digest, changed.plan_digest}


@posix
def test_plan_covers_custom_and_rejects_manifest_without_table_count(tmp_path):
    root = _root(tmp_path)
    tools = PlanTools()
    made = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i",
                             dump_format="custom")
    plan = swap.plan_restore_swap(tools, _target(root), made.backup_id, run_id=RUN)
    assert plan.can_run, plan.findings
    assert plan.findings == ()
    assert (plan.manifest_version, plan.dump_format) == (2, "custom")
    # table_count가 없는 manifest는 복원 확인을 할 수 없으므로 읽지 않는다(blocking).
    _rewrite_manifest(root / "map_app" / made.backup_id,
                      lambda body: body["dump"].pop("table_count"))
    broken = swap.plan_restore_swap(tools, _target(root), made.backup_id, run_id=RUN)
    assert not broken.can_run
    assert "MANIFEST_INVALID" in {f.code for f in broken.findings if f.blocking}


@posix
def test_run_uses_the_plans_manifest_and_rejects_changed_manifest(tmp_path, monkeypatch):
    root = _root(tmp_path)
    tools = PlanTools()
    made = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i",
                             dump_format="directory")
    target = _target(root)
    plan = swap.plan_restore_swap(tools, target, made.backup_id, run_id=RUN)
    seen: list[dict] = []
    loads: list[str] = []
    real_load = swap.load_manifest

    def load(root_, role, backup_id):
        loads.append(backup_id)
        return real_load(root_, role, backup_id)

    def execute(tools_, target_, run, manifest, dump, hooks, app):
        seen.append(manifest)
        return {"state": "done", "dump": str(dump)}

    monkeypatch.setattr(swap, "load_manifest", load)
    monkeypatch.setattr(swap, "_execute", execute)
    done = swap.run_restore_swap(tools, target, made.backup_id, run_id=RUN,
                                 plan_digest=plan.plan_digest, confirm=plan.confirm_phrase,
                                 executor="t", reason="token 시험")
    assert done["state"] == "done"
    assert loads == [made.backup_id]  # 계획의 manifest를 다시 읽지 않는다
    assert seen[0]["backup_id"] == made.backup_id and seen[0]["dump"]["format"] == "directory"
    assert done["dump"].endswith("db.dir")
    # 계획 뒤 manifest가 바뀌면 PLAN_CHANGED다.
    _rewrite_manifest(root / "map_app" / made.backup_id, lambda body: None)
    for path in (root / "map_app" / ".runs").glob("*.json"):
        path.unlink()
    with pytest.raises(eng.BackupError) as exc:
        swap.run_restore_swap(tools, target, made.backup_id, run_id=RUN,
                              plan_digest=plan.plan_digest, confirm=plan.confirm_phrase,
                              executor="t", reason="token 시험")
    assert exc.value.code == "PLAN_CHANGED"


@posix
@pytest.mark.parametrize("kind", ["symlink", "fifo", "oversize", "checksum"])
def test_retention_rejects_bad_metadata(tmp_path, kind, monkeypatch):
    root = _root(tmp_path)
    old, new = [_artifact(root, f"2026120{i}T000000Z-0000000{i}",
                          created=f"2026-12-0{i}T00:00:00Z") for i in (1, 2)]
    meta = new / "manifest.json"
    if kind == "checksum":
        (new / "db.dump").write_bytes(b"bad")
    elif kind == "symlink":
        target = meta.rename(tmp_path / "copy")
        meta.symlink_to(target)
    elif kind == "fifo":
        meta.unlink()
        os.mkfifo(meta)
    else:
        monkeypatch.setattr(eng, "_MAX_METADATA_BYTES", 4096)
        meta.write_bytes(meta.read_bytes().ljust(4097))
    result = eng.gc_backups(root, "map_app", eng.RetentionPolicy(keep_count=1),
                            system_identifier="1", dry_run=False, tools=FakeTools())
    assert old.is_dir() and not result.delete
    if kind != "checksum":
        assert new.name in result.unreadable


@posix
@pytest.mark.parametrize("hook", ["prepare_output", "adopt_output"])
def test_no_publication_of_adapter_leftovers(tmp_path, hook):
    root = _root(tmp_path)

    class Extra(FakeTools):
        def prepare_output(self, partial):
            super().prepare_output(partial)
            if hook == "prepare_output":
                (partial / "adapter.log").touch()

        def adopt_output(self, host_path):
            super().adopt_output(host_path)
            if hook == "adopt_output":
                (host_path.parent / "leftover").mkdir(exist_ok=True)

    with pytest.raises(eng.BackupError, match="어댑터"):
        eng.create_backup(Extra(), root, "map_app", "kor_travel_map", instance="i")
    assert not eng.list_backups(root, "map_app")
    assert not list((root / "map_app").glob(".*.partial"))


@posix
def test_duration_uses_elapsed_time(tmp_path, monkeypatch):
    ticks = iter((123_000_000, 152_000_000))
    monkeypatch.setattr(eng.time, "monotonic_ns", lambda: next(ticks))
    m = eng.create_backup(FakeTools(), _root(tmp_path), "map_app", "kor_travel_map", instance="i")
    assert m.duration_ms == 29


@posix
@pytest.mark.parametrize("dry_run", [True, False])
def test_retention_rechecks_previously_verified_copy(tmp_path, dry_run):
    root = _root(tmp_path)
    old, new = [_artifact(root, f"2026120{i}T000000Z-0000000{i}",
                          created=f"2026-12-0{i}T00:00:00Z") for i in (1, 2)]
    assert eng.verify_backup(None, root, "map_app", new.name).ok
    (new / "db.dump").write_bytes(b"bad")
    result = eng.gc_backups(root, "map_app", eng.RetentionPolicy(keep_count=1),
                            system_identifier="1", verified=frozenset({new.name}),
                            dry_run=dry_run, tools=FakeTools())
    assert not result.delete and old.is_dir() and new.is_dir()
    assert eng.verify_backup(None, root, "map_app", old.name).ok
