# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""DB 백업 엔진 단위 시험(PostgreSQL 없음): import 경계·manifest·TOC·신뢰·보존 정리."""

from __future__ import annotations

import ast
import json
import os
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
    for bad in ({"schema_version": 2}, {"kind": "x"}, {"backup_id": "../x"},
                {"retention": "forever"}, {"labels": {"Bad": "v"}}):
        with pytest.raises(eng.BackupError):
            eng.Manifest.from_json(_manifest(**bad))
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
