# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-concierge@6944497 backend/ktc/etl/process_slots.py
# 원천 경로를 정확히 보존하는 출처 주석은 한 줄 길이 예외다.
# ruff: noqa: E501
# Modified: 2026-12-17 — provider 이름·슬롯 수·메모리 단위를 주입받고 입력 검증과 대기 간격을 더했다.
"""Linux 프로세스 사이의 provider 동시성 슬롯과 메모리 단위 예약(``flock``).

Dagster run마다 프로세스가 따로 떠도 같은 호스트의 무거운 provider(음성 인식 모델, 캡션 생성 등)
동시 실행 수와 그 메모리 합을 함께 묶는다. 한 예약은 "pool 슬롯 1개 + 메모리 단위 N개"를 한 번에
잡는다. 일부만 잡힌 상태로 기다리지 않는다(교착 방지) — 전부 잡히지 않으면 모두 놓고 다시 시도한다.

- 잠금 파일은 ``directory`` 아래 ``admission.lock``(획득 시도 직렬화), ``<pool>-<i>.lock``,
  ``memory-<i>.lock``이다. 같은 pool은 모든 프로세스가 같은 ``pool_slots``·``total_memory_units``를
  써야 한다(파일 이름이 슬롯 번호다).
- 디렉터리는 현재 uid 소유 ``0700``, 잠금 파일은 ``0600`` 일반 파일이어야 한다. 심볼릭 링크는 따라가지
  않는다. 어긋나면 ``RuntimeError``다.
- 예약은 열린 FD 수명이다. ``LOCK_UN``은 같은 open file description을 상속한 자식의 예약까지 풀므로
  쓰지 않는다 — 마지막 close가 반환한다. 프로세스가 죽으면 커널이 풀어 준다.
- ``fcntl``이 없는 플랫폼(Windows)에서는 import는 되지만 ``reserve``·``open_lock``은 ``OSError``다.
"""

from __future__ import annotations

import asyncio
import math
import os
import re
import stat
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

_POOL = re.compile(r"[a-z0-9][a-z0-9_-]{0,62}")
_RESERVED_NAMES = frozenset({"admission", "memory"})
#: 한 예약이 잡을 수 있는 슬롯·메모리 단위의 상한(잠금 파일 개수 상한).
MAX_UNITS = 64


def memory_units(memory_mb: int, *, unit_mb: int) -> int:
    """MiB 요구량을 올림한 메모리 단위 수."""
    if type(memory_mb) is not int or type(unit_mb) is not int or memory_mb <= 0 or unit_mb <= 0:
        raise ValueError("메모리와 단위는 양의 정수(MiB)여야 합니다.")
    return math.ceil(memory_mb / unit_mb)


def _fcntl():
    try:
        import fcntl
    except ImportError as exc:  # pragma: no cover - Windows
        raise OSError("프로세스 슬롯은 fcntl(flock)이 있는 POSIX에서만 씁니다.") from exc
    return fcntl


def open_lock(directory: str | os.PathLike[str], name: str) -> int:
    """소유권·권한을 확인한 잠금 파일 FD(``O_CLOEXEC``·``O_NOFOLLOW``)."""
    _fcntl()
    path = Path(directory)
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.lstat()
    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.getuid()
        or stat.S_IMODE(info.st_mode) != 0o700
    ):
        raise RuntimeError("프로세스 슬롯 디렉터리 소유권/권한이 올바르지 않습니다")
    fd = os.open(path / name, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    info = os.fstat(fd)
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.getuid()
        or stat.S_IMODE(info.st_mode) != 0o600
    ):
        os.close(fd)
        raise RuntimeError("프로세스 슬롯 파일 소유권/권한이 올바르지 않습니다")
    return fd


def try_lock(fd: int) -> bool:
    fcntl = _fcntl()
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except BlockingIOError:
        return False


def _count(value: object, name: str, *, upper: int = MAX_UNITS) -> int:
    if type(value) is not int or not 1 <= value <= upper:
        raise ValueError(f"{name}는 1~{upper} 정수여야 합니다.")
    return value


def _lock_or_close(fd: int) -> bool:
    """잠그면 True. 못 잠그거나 예외(ENOLCK 등)면 FD를 닫는다."""
    try:
        locked = try_lock(fd)
    except BaseException:
        os.close(fd)
        raise
    if not locked:
        os.close(fd)
    return locked


def _try_reserve(directory: Path, pool: str, pool_slots: int, units: int, total: int) -> list[int]:
    """전부 잡히면 FD 목록, 아니면 빈 목록(잡았던 것은 모두 닫는다)."""
    gate = open_lock(directory, "admission.lock")
    candidate: list[int] = []
    try:
        if not try_lock(gate):
            return []
        for i in range(pool_slots):
            fd = open_lock(directory, f"{pool}-{i}.lock")
            if _lock_or_close(fd):
                candidate.append(fd)
                break
        if not candidate:
            return []
        for i in range(total):
            fd = open_lock(directory, f"memory-{i}.lock")
            if _lock_or_close(fd):
                candidate.append(fd)
            if len(candidate) == units + 1:
                held, candidate = candidate, []
                return held
        return []
    finally:
        for fd in candidate:
            os.close(fd)
        os.close(gate)


@asynccontextmanager
async def reserve(
    directory: str | os.PathLike[str],
    *,
    pool: str,
    pool_slots: int,
    units: int,
    total_units: int,
    wait_seconds: float = 120,
    poll_seconds: float = 0.05,
) -> AsyncIterator[tuple[int, ...]]:
    """``pool`` 슬롯 하나와 메모리 단위 ``units``개를 잡을 때까지 기다린다.

    ``wait_seconds`` 안에 못 잡으면 ``TimeoutError``다. 블록이 끝나면(예외 포함) 모든 FD를 닫는다.
    모델 bootstrap처럼 다른 pool과 겹치면 안 되는 작업은 ``units=total_units``로 잡는다.
    """
    _fcntl()
    if not isinstance(pool, str) or not _POOL.fullmatch(pool) or pool in _RESERVED_NAMES:
        raise ValueError("pool 이름은 소문자·숫자·_- 1~63자이며 admission·memory가 아니어야 합니다.")
    pool_slots = _count(pool_slots, "pool_slots")
    total_units = _count(total_units, "total_units")
    units = _count(units, "units", upper=total_units)
    for value, name in ((wait_seconds, "wait_seconds"), (poll_seconds, "poll_seconds")):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value <= 0
        ):
            raise ValueError(f"{name}는 유한한 양수여야 합니다.")
    path = Path(directory)
    loop = asyncio.get_running_loop()
    deadline = loop.time() + wait_seconds
    held: list[int] = []
    try:
        while True:
            held = _try_reserve(path, pool, pool_slots, units, total_units)
            if held:
                break
            if loop.time() >= deadline:
                raise TimeoutError("프로세스 슬롯 대기 시간 초과")
            await asyncio.sleep(poll_seconds)
        yield tuple(held)
    finally:
        # LOCK_UN은 같은 OFD를 상속한 자식의 예약까지 풀어 버린다. 마지막 close가 반환한다.
        for fd in held:
            os.close(fd)
