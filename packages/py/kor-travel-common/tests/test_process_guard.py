# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Linux 감시자: 시간·메모리 상한, 부모 사망, 손자까지 group 회수, 슬롯 FD 반환."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from kortravelcommon import process_guard

linux_only = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux 전용")


def _guard(read_fd: int, memory: str, timeout: str, *command: str, slots: str = "",
           pass_fds: tuple[int, ...] = (), env: tuple[str, ...] = ()) -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, "-m", "kortravelcommon.process_guard", *env, str(read_fd), slots,
         memory, timeout, "--", *command],
        pass_fds=(read_fd, *pass_fds), start_new_session=True,
        env=dict(os.environ, PYTHONPATH=str(Path(process_guard.__file__).parents[1])),
    )


def _alive(pid: int) -> bool:
    try:
        stat = Path(f"/proc/{pid}/stat").read_text()
    except OSError:
        return False
    return stat.rsplit(")", 1)[1].split()[0] != "Z"


@linux_only
def test_child_exit_code_passes_through() -> None:
    read_fd, write_fd = os.pipe()
    guard = _guard(read_fd, "4096", "30", sys.executable, "-c", "raise SystemExit(3)")
    os.close(read_fd)
    try:
        assert guard.wait(timeout=20) == 3
    finally:
        os.close(write_fd)


@linux_only
def test_timeout_kills_child_and_grandchild(tmp_path: Path) -> None:
    pid_file = tmp_path / "grandchild"
    script = (
        "import subprocess, sys, pathlib, time;"
        "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']);"
        f"pathlib.Path({str(pid_file)!r}).write_text(str(p.pid));"
        "time.sleep(60)"
    )
    read_fd, write_fd = os.pipe()
    guard = _guard(read_fd, "4096", "1.5", sys.executable, "-c", script)
    os.close(read_fd)
    try:
        assert guard.wait(timeout=20) == process_guard.EXIT_TIMEOUT
        grandchild = int(pid_file.read_text())
        deadline = time.monotonic() + 5
        while _alive(grandchild) and time.monotonic() < deadline:
            time.sleep(0.05)
        assert not _alive(grandchild)
    finally:
        os.close(write_fd)


@linux_only
def test_high_numbered_control_fd() -> None:
    import resource

    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    if hard != resource.RLIM_INFINITY and hard <= 1500:
        pytest.skip("RLIMIT_NOFILE 상한이 1500 이하")
    if soft != resource.RLIM_INFINITY and soft <= 1500:
        target = 2048 if hard == resource.RLIM_INFINITY else min(2048, hard)
        resource.setrlimit(resource.RLIMIT_NOFILE, (target, hard))
    read_fd, write_fd = os.pipe()
    high = os.dup2(read_fd, 1500)
    os.close(read_fd)
    guard = _guard(high, "4096", "30", sys.executable, "-c", "raise SystemExit(5)")
    os.close(high)
    try:
        assert guard.wait(timeout=20) == 5
    finally:
        os.close(write_fd)


@linux_only
def test_memory_limit() -> None:
    read_fd, write_fd = os.pipe()
    hog = "b = bytearray(200 * 1024 * 1024); import time; time.sleep(60)"
    guard = _guard(read_fd, "100", "30", sys.executable, "-c", hog)
    os.close(read_fd)
    try:
        assert guard.wait(timeout=20) == process_guard.EXIT_MEMORY
    finally:
        os.close(write_fd)


@linux_only
def test_parent_death_eof_stops_child_and_slot_fd_is_passed() -> None:
    read_fd, write_fd = os.pipe()
    slot_read, slot_write = os.pipe()
    check = (
        f"import os, time; os.fstat({slot_read}); "
        "assert os.environ['APP_GUARD_PID'] == str(os.getpgrp()); time.sleep(60)"
    )
    guard = _guard(read_fd, "4096", "30", sys.executable, "-c", check,
                   slots=str(slot_read), pass_fds=(slot_read,), env=("--env", "APP_GUARD_PID"))
    os.close(read_fd)
    os.close(slot_read)
    time.sleep(1.0)
    assert guard.poll() is None  # 슬롯 FD를 받은 자식이 살아 있다
    os.close(write_fd)  # 부모 사망과 같다
    assert guard.wait(timeout=20) == 1
    # 감시자와 자식이 모두 끝나 슬롯 pipe의 읽기 쪽이 닫혔다 → 쓰기가 EPIPE
    with pytest.raises(BrokenPipeError):
        os.write(slot_write, b"x")
    os.close(slot_write)


def test_argument_validation() -> None:
    with pytest.raises(SystemExit):
        process_guard._parse(["3", "", "100"])
    with pytest.raises(SystemExit):
        process_guard._parse(["3", "", "100", "10", "--"])
    with pytest.raises(SystemExit):
        process_guard._parse(["3", "", "0", "10", "true"])
    assert process_guard._parse(["3", "4,5", "100", "10", "--", "true"]) == (
        3, (4, 5), 100.0, 10.0, ["true"], None)
    assert process_guard._parse(["3", "", "1", "2", "echo", "--"])[4] == ["echo", "--"]
    assert process_guard._parse(["--env", "KTC_PROVIDER_GUARD_PID", "3", "", "1", "2", "x"])[5] == (
        "KTC_PROVIDER_GUARD_PID")
    with pytest.raises(SystemExit):
        process_guard._parse(["--env", "BAD-NAME", "3", "", "1", "2", "x"])
