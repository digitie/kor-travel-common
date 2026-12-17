# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""상태 파일 원자적 쓰기."""

import json
import os
import stat
import sys

import pytest

from kortravelcommon import secure_state_file as ssf


def test_atomic_write_json_format_and_mode(tmp_path):
    target = tmp_path / "nested" / "state.json"
    ssf.atomic_write_json(target, {"b": "한", "a": 1}, mode=0o600)
    body = target.read_text(encoding="utf-8")
    assert body == json.dumps({"b": "한", "a": 1}, ensure_ascii=True, indent=2) + "\n"
    if sys.platform != "win32":
        assert stat.S_IMODE(target.stat().st_mode) == 0o600
    assert [p.name for p in target.parent.iterdir()] == ["state.json"]


def test_replaces_existing_and_accepts_str_path(tmp_path):
    target = tmp_path / "s.bin"
    target.write_bytes(b"old")
    ssf.atomic_write_bytes(str(target), b"new", mode=0o644, dir_fsync=False)
    assert target.read_bytes() == b"new"


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX 권한")
def test_directory_mode(tmp_path):
    target = tmp_path / "d" / "s"
    ssf.atomic_write_bytes(target, b"x", mode=0o640, directory_mode=0o750)
    assert stat.S_IMODE(target.parent.stat().st_mode) == 0o750


def test_failure_leaves_old_file_and_no_temp(tmp_path, monkeypatch):
    target = tmp_path / "s"
    target.write_bytes(b"old")

    def boom(*_args, **_kwargs):
        raise OSError("replace 실패")

    monkeypatch.setattr(ssf.os, "replace", boom)
    with pytest.raises(OSError, match="replace 실패"):
        ssf.atomic_write_bytes(target, b"new", mode=0o600)
    assert target.read_bytes() == b"old"
    assert [p.name for p in tmp_path.iterdir()] == ["s"]


def test_directory_fsync_called_and_best_effort(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(ssf, "fsync_directory", lambda path: calls.append(path))
    ssf.atomic_write_bytes(tmp_path / "s", b"x", mode=0o600)
    assert calls == [tmp_path]
    calls.clear()
    ssf.atomic_write_bytes(tmp_path / "s", b"x", mode=0o600, dir_fsync=False)
    assert calls == []


def test_fsync_directory_swallows_errors(tmp_path, monkeypatch):
    ssf.fsync_directory(tmp_path / "missing")  # 열기 실패

    def bad_fsync(_fd):
        raise OSError("not supported")

    monkeypatch.setattr(ssf.os, "fsync", bad_fsync)
    ssf.fsync_directory(tmp_path)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("1", True), (" 1\n", True), ("true", False), ("0", False), ("", False), (None, False)],
)
def test_env_flag(monkeypatch, value, expected):
    if value is None:
        monkeypatch.delenv("KT_TEST_FLAG", raising=False)
    else:
        monkeypatch.setenv("KT_TEST_FLAG", value)
    assert ssf.env_flag("KT_TEST_FLAG") is expected
    assert os.environ.get("KT_TEST_FLAG") == value
