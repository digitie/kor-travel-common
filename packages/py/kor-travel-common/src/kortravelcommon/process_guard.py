# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
# Origin: kor-travel-concierge@6944497 backend/ktc/process_guard.py
# Derived-From: members, rss_mb, pidfd_open, send_kill, kill_owned_members, arm_parent_death,
#   protect_provider, start_watchdog, main
# Modified: 2026-12-17 — 앱 환경 변수 이름을 `GUARD_PID_ENV`(인자로 바꿀 수 있음)로, 슬롯 FD를 선택으로
#   하고 인자 검증과 사용법을 더했다. 동작(감시 주기·종료 코드·회수 순서)은 같다.
"""자식 명령 하나를 메모리·시간 상한 아래 돌리고 끝나면 그 process group을 남김없이 회수하는
Linux 감시자(표준 라이브러리만, 무거운 import 없음).

외부 provider SDK·headless 브라우저처럼 C 코드 안에서 멈추거나 손자 프로세스를 남기는 작업을
격리할 때 쓴다. 부모는 새 session으로 감시자를 띄운다::

    read_fd, write_fd = os.pipe()
    subprocess.Popen(
        [sys.executable, "-I", "-m", "kortravelcommon.process_guard",
         str(read_fd), "", "2048", "600", "--", *command],
        pass_fds=(read_fd,), start_new_session=True,
    )
    os.close(read_fd)  # 부모가 죽으면 write_fd가 닫혀 감시자가 EOF를 본다

인자: `[--env NAME] <read_fd> <slot_fds> <memory_mb> <timeout_seconds> [--] <command...>`.
`--env`는 자식에게 감시자 PID를 알리는 환경 변수 이름(기본 `KT_PROCESS_GUARD_PID`)이고 자식의
`protect_child(env=...)`와 같아야 한다. `slot_fds`는 자식에게
넘길 FD의 쉼표 목록(없으면 빈 문자열)이다 — 프로세스 간 동시성 슬롯(파일 lock)을 자식이 쥐고,
감시자가 끝날 때 닫아 반환한다.

감시자는 0.2초마다 다음을 본다. 먼저 걸린 것으로 끝낸다.
- 자식 종료 → 자식의 종료 코드.
- `timeout_seconds` 초과 → 124. group 전체 RSS 합이 `memory_mb` 초과 → 137.
- `read_fd` EOF(부모 사망) → 1. SIGTERM·SIGINT → 1.

끝낼 때 자기 process group의 모든 프로세스를 pidfd로 SIGKILL한다(PID 재사용으로 남의 프로세스를
죽이지 않는다). 3초 안에 다 못 끝내면 group 전체를 `killpg`한다. 감시자 자신이 죽어도 함께 띄운
watchdog 프로세스가 EOF를 보고 group을 회수한다. 자식은 exec 전에 `PR_SET_PDEATHSIG(SIGKILL)`을
걸어 감시자가 죽으면 커널이 죽인다. 자식 쪽 Python bootstrap은 `protect_child()`를 한 번 더 부른다.

한계: `setsid()`·`setpgid()`로 group을 떠난 자손은 회수와 RSS 합계에서 빠진다(PDEATHSIG는 직계
자식에만 걸린다). 그런 자손을 만드는 명령은 cgroup으로 격리한다.

Linux 전용(`/proc`·pidfd·prctl). 다른 OS에서 import는 되지만 실행하면 실패한다.
"""

from __future__ import annotations

import ctypes
import os
import select
import signal
import subprocess
import sys
import time
from collections.abc import Iterator, Sequence
from pathlib import Path

__all__ = [
    "EXIT_MEMORY",
    "EXIT_TIMEOUT",
    "GUARD_PID_ENV",
    "arm_parent_death",
    "group_rss_mb",
    "main",
    "protect_child",
]

GUARD_PID_ENV = "KT_PROCESS_GUARD_PID"
EXIT_TIMEOUT = 124
EXIT_MEMORY = 137
_POLL_SECONDS = 0.2
_REAP_SECONDS = 3.0
_PR_SET_PDEATHSIG = 1


def _members(group: int) -> Iterator[tuple[int, list[str]]]:
    for entry in Path("/proc").glob("[0-9]*"):
        try:
            fields = (entry / "stat").read_text().rsplit(")", 1)[1].split()
            if int(fields[2]) == group:
                yield int(entry.name), fields
        except (OSError, ValueError, IndexError):
            continue


def group_rss_mb(group: int) -> float:
    """process group 전체의 VmRSS 합(MiB)."""
    total = 0
    for pid, _ in _members(group):
        try:
            for line in Path(f"/proc/{pid}/status").read_text().splitlines():
                if line.startswith("VmRSS:"):
                    total += int(line.split()[1])
                    break
        except (OSError, ValueError, IndexError):
            pass
    return total / 1024


def _libc() -> ctypes.CDLL:
    return ctypes.CDLL(None, use_errno=True)


def _pidfd_open(pid: int) -> int:
    if hasattr(os, "pidfd_open"):
        return os.pidfd_open(pid)
    # manylinux CPython은 오래된 glibc로 빌드돼 os wrapper가 빠질 수 있다. 실행 중인 libc의 같은
    # API를 쓰고 syscall 번호를 재구현하지 않는다.
    fd = _libc().pidfd_open(ctypes.c_int(pid), ctypes.c_uint(0))
    if fd < 0:
        raise OSError(ctypes.get_errno(), "pidfd_open")
    return int(fd)


def _send_kill(fd: int) -> None:
    if hasattr(signal, "pidfd_send_signal"):
        signal.pidfd_send_signal(fd, signal.SIGKILL)
        return
    if _libc().pidfd_send_signal(ctypes.c_int(fd), ctypes.c_int(signal.SIGKILL), None, ctypes.c_uint(0)) != 0:
        raise OSError(ctypes.get_errno(), "pidfd_send_signal")


def _kill_owned_members(group: int) -> None:
    # 살아 있는 session leader(감시자 자신)가 group 식별을 고정한다. pidfd는 조회~신호 사이 PID
    # 재사용도 막는다.
    if group != os.getpid() or os.getpgrp() != group:
        raise RuntimeError("감시자 process group 식별이 맞지 않습니다.")
    deadline = time.monotonic() + _REAP_SECONDS
    while True:
        living = 0
        for pid, fields in _members(group):
            if pid == group or fields[0] == "Z":
                continue
            living += 1
            try:
                fd = _pidfd_open(pid)
                try:
                    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
                    if int(fields[2]) == group:
                        _send_kill(fd)
                finally:
                    os.close(fd)
            except (OSError, ValueError, IndexError):
                pass
        if not living:
            return
        if time.monotonic() >= deadline:
            # 정리가 불확실하면 자기 group 전체를 끝낸다(슬롯 FD도 커널이 닫는다).
            os.killpg(group, signal.SIGKILL)
        time.sleep(0.01)


def arm_parent_death(expected_group: int) -> None:
    """부모(감시자)가 죽으면 커널이 이 프로세스를 SIGKILL하게 한다. 이미 죽었으면 group을 끝낸다."""
    if os.getpgrp() != expected_group:
        raise RuntimeError("자식 process group 식별이 맞지 않습니다.")
    if _libc().prctl(_PR_SET_PDEATHSIG, signal.SIGKILL, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "PR_SET_PDEATHSIG")
    if os.getppid() != expected_group:
        os.killpg(os.getpgrp(), signal.SIGKILL)


def protect_child(env: str = GUARD_PID_ENV) -> None:
    """자식 Python bootstrap의 이중 확인. 감시자가 exec 전에 이미 걸었지만 한 번 더 건다."""
    arm_parent_death(int(os.environ.pop(env)))


def _start_watchdog(control_fd: int) -> tuple[int, int]:
    """감시자 사망(EOF)을 별도 프로세스가 보고 group을 회수한다. 쓰기 FD는 감시자만 가진다."""
    read, write = os.pipe2(os.O_CLOEXEC)
    pid = os.fork()
    if pid == 0:
        os.close(write)
        os.close(control_fd)
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
        signal.signal(signal.SIGINT, signal.SIG_DFL)
        try:
            while os.read(read, 1):
                pass
        finally:
            os.killpg(os.getpgrp(), signal.SIGKILL)
        os._exit(1)
    os.close(read)
    return pid, write


def _parse(argv: Sequence[str]) -> tuple[int, tuple[int, ...], float, float, list[str], str | None]:
    argv = list(argv)
    env: str | None = None
    if argv[:1] == ["--env"]:
        if len(argv) < 2 or not argv[1] or not argv[1].replace("_", "").isalnum():
            raise SystemExit("--env에는 환경 변수 이름을 준다.")
        env, argv = argv[1], argv[2:]
    if len(argv) < 5:
        raise SystemExit(
            "사용법: python -m kortravelcommon.process_guard [--env NAME] <read_fd> <slot_fds> "
            "<memory_mb> <timeout_seconds> [--] <command...>"
        )
    read_fd, slots, memory, timeout, *command = argv
    if command[:1] == ["--"]:
        command = command[1:]
    if not command:
        raise SystemExit("실행할 명령이 없습니다.")
    slot_fds = tuple(int(value) for value in slots.split(",") if value.strip())
    memory_mb, timeout_seconds = float(memory), float(timeout)
    if not (memory_mb > 0 and timeout_seconds > 0):
        raise SystemExit("memory_mb와 timeout_seconds는 양수여야 합니다.")
    return int(read_fd), slot_fds, memory_mb, timeout_seconds, command, env


def main(argv: Sequence[str] | None = None, *, env: str = GUARD_PID_ENV) -> int:
    read_fd, slot_fds, memory_mb, timeout_seconds, command, env_override = _parse(
        sys.argv[1:] if argv is None else argv
    )
    env = env_override or env
    group = os.getpid()
    if os.getpgrp() != group:
        raise RuntimeError("감시자는 새 session(start_new_session=True)에서 실행해야 합니다.")
    stopped = False

    def stop(_signal: int, _frame: object) -> None:
        nonlocal stopped
        stopped = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    watchdog, watchdog_write = _start_watchdog(read_fd)
    child = subprocess.Popen(
        command,
        pass_fds=slot_fds,
        # 감시자는 표준 라이브러리 단일 thread다. exec 전부터 부모 사망 울타리를 건다.
        preexec_fn=lambda: arm_parent_death(group),  # noqa: PLW1509
        env=dict(os.environ, **{env: str(group)}),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    # select.select는 FD 1024 이상을 받지 못한다(pass_fds로 부모의 큰 번호가 그대로 온다).
    poller = select.poll()
    poller.register(read_fd, select.POLLIN | select.POLLHUP)
    started = time.monotonic()
    code: int | None = 1
    try:
        while not stopped:
            code = child.poll()
            if code is not None:
                break
            if time.monotonic() - started > timeout_seconds:
                code = EXIT_TIMEOUT
                break
            if group_rss_mb(group) > memory_mb:
                code = EXIT_MEMORY
                break
            if poller.poll(_POLL_SECONDS * 1000) and os.read(read_fd, 1) == b"":
                code = 1
                break
        else:
            code = 1
    finally:
        _kill_owned_members(group)
        child.wait(timeout=_REAP_SECONDS)
        os.close(watchdog_write)
        os.waitpid(watchdog, 0)
        os.close(read_fd)
        for fd in slot_fds:
            os.close(fd)
    return code if isinstance(code, int) and code >= 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
