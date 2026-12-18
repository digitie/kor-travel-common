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
    data = {
        "kind": eng.MANIFEST_KIND, "schema_version": 1, "backup_id": backup_id, "role": role,
        "created_at": "2026-12-17T03:00:00Z", "duration_ms": 1,
        "database": {"name": "kor_travel_map", "oid": 1, "owner": "o", "server_version": "18.1",
                     "server_version_num": 180001, "postgis_version": None, "size_bytes": 100,
                     "encoding": "UTF8", "locale_provider": "libc", "collate": "C",
                     "ctype": "C", "locale": None, "icu_rules": None,
                     "tablespace": "pg_default"},
        "source": {"instance": "i", "system_identifier": "1"},
        "schema_revision": None,
        "dump": {"format": "custom", "compression": "zstd:3", "filename": "db.dump",
                 "size_bytes": 3, "sha256": "a" * 64, "toc_sha256": "b" * 64, "toc_entries": 1,
                 "owners": ["o"], "pg_dump_major": 18, "pg_restore_major": 18,
                 "no_owner": False},
        "retention": "default", "labels": {},
    }
    data.update(over)
    return data


def test_manifest_round_trip_and_ignores_unknown_v1_keys():
    data = _manifest(future_key={"x": 1})
    manifest = eng.Manifest.from_json(data)
    assert manifest.to_json()["backup_id"] == data["backup_id"]
    assert "future_key" not in manifest.to_json()
    assert manifest.schema_version == 1 and manifest.to_json()["schema_version"] == 1
    assert "files" not in manifest.to_json() and manifest.dump_relpath == "db.dump"
    assert manifest.payload_files == ({"path": "db.dump", "size_bytes": 3, "sha256": "a" * 64},)
    for bad in ({"schema_version": 2}, {"kind": "x"}, {"backup_id": "../x"},
                {"retention": "forever"}, {"labels": {"Bad": "v"}}):
        with pytest.raises(eng.BackupError):
            eng.Manifest.from_json(_manifest(**bad))
    for version in (3, 0, True, "1", None):
        with pytest.raises(eng.BackupError) as unsupported:
            eng.Manifest.from_json(_manifest(schema_version=version))
        assert unsupported.value.code == "MANIFEST_UNSUPPORTED"
    broken = _manifest()
    del broken["dump"]["sha256"]
    with pytest.raises(eng.BackupError) as exc:
        eng.Manifest.from_json(broken)
    assert exc.value.code == "MANIFEST_INVALID"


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
              retention: str = "default") -> None:
    directory = root / "map_app" / backup_id
    directory.mkdir(parents=True, mode=0o700)
    (directory / "db.dump").write_bytes(b"abc")
    data = _manifest(backup_id=backup_id, created_at=created, retention=retention,
                     source={"instance": "i", "system_identifier": sid})
    import hashlib

    data["dump"]["sha256"] = hashlib.sha256(b"abc").hexdigest()
    (directory / "manifest.json").write_text(json.dumps(data), encoding="utf-8")
    sums = "".join(
        f"{hashlib.sha256((directory / n).read_bytes()).hexdigest()}  {n}\n"
        for n in ("db.dump", "manifest.json"))
    (directory / "SHA256SUMS").write_text(sums, encoding="utf-8")
    for path in (directory, *directory.iterdir()):
        path.chmod(0o700 if path.is_dir() else 0o600)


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
                   verified=frozenset({ids[1]}), dry_run=False)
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
    data["schema_version"] = 2
    data["engine_version"] = "2"
    dump = data["dump"]
    del dump["filename"]
    dump.update(format=fmt, path="db.dir" if fmt == "directory" else "db.dump", jobs=4,
                file_count=len(files), size_bytes=sum(f["size_bytes"] for f in files),
                sha256=eng.content_digest(fmt, files))
    data["files"] = files
    return data


def test_manifest_v2_round_trip_and_cross_checks():
    data = _manifest_v2()
    manifest = eng.Manifest.from_json(data)
    assert manifest.schema_version == 2 and manifest.dump_format == "directory"
    assert manifest.dump_relpath == "db.dir"
    assert [f["path"] for f in manifest.payload_files] == ["db.dir/3001.dat.zst", "db.dir/toc.dat"]
    again = eng.Manifest.from_json(json.loads(json.dumps(manifest.to_json())))
    assert again == manifest
    # v2 안에서 모르는 키는 무시한다.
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


class FakeSession:
    def query(self, script):
        return [["t"]]

    def close(self):
        pass


class FakeTools:
    """PostgreSQL 없이 create_backup 흐름을 돈다. 덤프는 가짜 파일이다."""

    def __init__(self, *, zstd=True, toc_fails=False, symlink=False):
        self.zstd, self.toc_fails, self.symlink = zstd, toc_fails, symlink
        self.calls: list[tuple] = []
        self.adopted: list[Path] = []

    def tool_majors(self):
        return {"pg_dump": 18, "pg_restore": 18, "psql": 18}

    def session(self, database, *, application_name):
        return FakeSession()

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

    def adopt_output(self, host_path):
        self.adopted.append(host_path)

    def list_toc(self, host_path):
        if self.toc_fails:
            raise eng.BackupError("TOC_UNREADABLE", "broken")
        return LISTING


def _root(tmp_path):
    root = tmp_path / "root"
    root.mkdir(mode=0o700)
    return root


@posix
def test_create_backup_directory_v2(tmp_path):
    root = _root(tmp_path)
    tools = FakeTools()
    manifest = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i",
                                 jobs=3, labels={"profile": "daily"})
    assert tools.calls == [("directory", "zstd:3", 3, False)]
    artifact = root / "map_app" / manifest.backup_id
    assert tools.adopted == [root / "map_app" / f".{manifest.backup_id}.partial" / "db.dir"]
    raw = json.loads((artifact / "manifest.json").read_text())
    assert raw["schema_version"] == 2 and raw["engine_version"] == eng.BACKUP_ENGINE_VERSION
    assert raw["dump"]["format"] == "directory" and raw["dump"]["path"] == "db.dir"
    assert raw["dump"]["jobs"] == 3 and raw["dump"]["file_count"] == 3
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
    trust = eng.TrustPolicy.current_user()
    result = eng.verify_backup(tools, root, "map_app", manifest.backup_id, level="toc",
                               trust=trust, block_untrusted=True)
    assert result.ok and result.trusted, result.findings
    assert eng.dump_path(root, manifest) == artifact / "db.dir"


@posix
def test_create_backup_zstd_fallback_and_cleanup(tmp_path):
    root = _root(tmp_path)
    tools = FakeTools(zstd=False)
    manifest = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i")
    assert [c[1] for c in tools.calls] == ["zstd:3", "gzip:6"]
    assert manifest.dump["compression"] == "gzip:6"
    assert {f["path"] for f in manifest.files} == {
        "db.dir/toc.dat", "db.dir/3001.dat.gz", "db.dir/3002.dat.gz"}
    for bad_tools in (FakeTools(toc_fails=True), FakeTools(symlink=True)):
        with pytest.raises(eng.BackupError) as exc:
            eng.create_backup(bad_tools, root, "map_app", "kor_travel_map", instance="i")
        assert exc.value.code in {"TOC_UNREADABLE", "DUMP_FAILED"}
        assert not list((root / "map_app").glob(".*.partial"))
    assert [r.backup_id for r in eng.list_backups(root, "map_app")] == [manifest.backup_id]


@posix
def test_create_backup_custom_and_v1_compat(tmp_path):
    root = _root(tmp_path)
    tools = FakeTools()
    v1 = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i",
                           dump_format="custom", manifest_version=1, jobs=8)
    raw = json.loads((root / "map_app" / v1.backup_id / "manifest.json").read_text())
    assert raw["schema_version"] == 1 and raw["dump"]["filename"] == "db.dump"
    assert "files" not in raw and "engine_version" not in raw and "path" not in raw["dump"]
    assert raw["dump"]["sha256"] == _sha(b"custom-dump")
    assert eng.verify_backup(tools, root, "map_app", v1.backup_id, level="toc").ok
    v2 = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i",
                           dump_format="custom")
    assert v2.schema_version == 2 and v2.dump["jobs"] == 1
    assert v2.dump["sha256"] == v1.dump["sha256"] == v2.files[0]["sha256"]
    assert eng.verify_backup(tools, root, "map_app", v2.backup_id).ok
    for kwargs in ({"dump_format": "directory", "manifest_version": 1},
                   {"dump_format": "tar"}, {"manifest_version": 3}):
        with pytest.raises(eng.BackupError) as exc:
            eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i", **kwargs)
        assert exc.value.code == "FORMAT_UNSUPPORTED"
    with pytest.raises(eng.BackupError):
        eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i", jobs=0)


@posix
def test_verify_v2_detects_layout_tampering(tmp_path):
    root = _root(tmp_path)
    tools = FakeTools()
    manifest = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i")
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
    ok, _ = verify()
    assert not ok
    assert eng.check_trust(root, "map_app", manifest.backup_id, eng.TrustPolicy.current_user())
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
def test_gc_mixes_v1_v2_and_keeps_unknown_versions(tmp_path, monkeypatch):
    root = _root(tmp_path)
    tools = FakeTools()
    ids = iter(f"2026120{d}T000000Z-0000000{d}" for d in range(1, 10))
    monkeypatch.setattr(eng, "new_backup_id", lambda now=None: next(ids))
    v1 = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i",
                           dump_format="custom", manifest_version=1)
    custom = eng.create_backup(tools, root, "map_app", "kor_travel_map", instance="i",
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
    assert set(result.delete) == {v1.backup_id, custom.backup_id}
    assert set(result.kept) == {old_dir.backup_id, new_dir.backup_id}
    assert result.unreadable == (future.name,) and leftover.name in result.stale_partials
    assert result.freed_bytes == len(b"custom-dump") * 2 + sum(
        (root / "map_app" / b / "manifest.json").stat().st_size
        + (root / "map_app" / b / "SHA256SUMS").stat().st_size
        for b in (v1.backup_id, custom.backup_id))
    # 보존이 directory만 세지 않는다: v1 하나를 최신 검증본으로 두면 남는다.
    kept_v1 = eng.gc_backups(root, "map_app", eng.RetentionPolicy(keep_count=2),
                             system_identifier="7412", verified=frozenset({v1.backup_id}))
    assert kept_v1.kept[v1.backup_id] == "newest_verified"
    eng.gc_backups(root, "map_app", eng.RetentionPolicy(keep_count=2),
                   system_identifier="7412", dry_run=False)
    left = sorted(p.name for p in (root / "map_app").iterdir() if not p.name.startswith("."))
    assert left == sorted([old_dir.backup_id, new_dir.backup_id, future.name])
    assert not leftover.exists()
    assert not list((root / "map_app").glob(".*.deleting"))
    # 디렉터리 크기는 db.dir 안 파일까지 센다.
    assert eng._dir_bytes(root / "map_app" / new_dir.backup_id) > new_dir.dump["size_bytes"]


def test_check_restored_reports_missing_tables(tmp_path):
    class Tools:
        def list_toc(self, host_path):
            return LISTING

        def sql(self, database, script, *, variables=None, single_transaction=False,
                application_name="ktdb"):
            assert json.loads(variables["rels"]) == [["app", "things"]]
            return [["app", "things"]]

    with pytest.raises(eng.BackupError) as exc:
        swap._check_restored(Tools(), "db", tmp_path, "ktdb")
    assert exc.value.code == "RESTORE_INCOMPLETE" and "app.things" in exc.value.message
