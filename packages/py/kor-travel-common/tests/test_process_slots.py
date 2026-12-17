# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""프로세스 사이 pool 슬롯과 메모리 단위 예약. 다른 프로세스는 같은 파일의 별도 OFD로 흉내 낸다."""

import asyncio
import os
import subprocess
import sys

import pytest

pytest.importorskip("fcntl")

from kortravelcommon import process_slots  # noqa: E402
from kortravelcommon.process_slots import memory_units, reserve  # noqa: E402


def _dir(tmp_path):
    path = tmp_path / "slots"
    path.mkdir(mode=0o700)
    path.chmod(0o700)
    return path


def test_memory_units_round_up() -> None:
    assert memory_units(1, unit_mb=256) == 1
    assert memory_units(257, unit_mb=256) == 2
    for bad in (0, -1, 1.5, True):
        with pytest.raises(ValueError):
            memory_units(bad, unit_mb=256)


def test_reserve_holds_one_pool_slot_and_units(tmp_path) -> None:
    directory = _dir(tmp_path)

    async def scenario():
        async with reserve(directory, pool="caption", pool_slots=2, units=2, total_units=4) as a:
            assert len(a) == 3
            async with reserve(
                directory, pool="caption", pool_slots=2, units=2, total_units=4
            ) as b:
                assert len(b) == 3
                # 두 pool 슬롯과 메모리 4단위를 다 썼다.
                with pytest.raises(TimeoutError):
                    async with reserve(
                        directory, pool="caption", pool_slots=2, units=1, total_units=4,
                        wait_seconds=0.2, poll_seconds=0.02,
                    ):
                        pass
                with pytest.raises(TimeoutError):
                    async with reserve(
                        directory, pool="whisper", pool_slots=1, units=1, total_units=4,
                        wait_seconds=0.2, poll_seconds=0.02,
                    ):
                        pass
        # 풀린 뒤에는 다른 pool이 전부를 잡는다.
        async with reserve(directory, pool="whisper", pool_slots=1, units=4, total_units=4) as c:
            assert len(c) == 5

    asyncio.run(scenario())


def test_partial_acquisition_releases_everything(tmp_path) -> None:
    directory = _dir(tmp_path)

    async def scenario():
        async with reserve(directory, pool="caption", pool_slots=1, units=3, total_units=4):
            # pool 슬롯이 남아도 메모리 2단위가 없으면 아무것도 쥐지 않는다.
            with pytest.raises(TimeoutError):
                async with reserve(
                    directory, pool="whisper", pool_slots=1, units=2, total_units=4,
                    wait_seconds=0.1, poll_seconds=0.02,
                ):
                    pass
            # 실패한 시도가 남은 메모리 단위를 쥐고 있지 않다.
            spare = process_slots.open_lock(directory, "memory-3.lock")
            try:
                assert process_slots.try_lock(spare)
            finally:
                os.close(spare)
        fd = process_slots.open_lock(directory, "whisper-0.lock")
        try:
            assert process_slots.try_lock(fd)
        finally:
            os.close(fd)

    asyncio.run(scenario())


def test_other_process_sees_the_reservation(tmp_path) -> None:
    directory = _dir(tmp_path)
    probe = (
        "import os,sys; from kortravelcommon import process_slots as p;"
        "fd=p.open_lock(sys.argv[1],'whisper-0.lock'); print(p.try_lock(fd))"
    )

    async def scenario():
        async with reserve(directory, pool="whisper", pool_slots=1, units=1, total_units=1):
            held = subprocess.run(
                [sys.executable, "-c", probe, str(directory)], capture_output=True, text=True,
                check=True,
            )
            assert held.stdout.strip() == "False"
        free = subprocess.run(
            [sys.executable, "-c", probe, str(directory)], capture_output=True, text=True,
            check=True,
        )
        assert free.stdout.strip() == "True"

    asyncio.run(scenario())


def test_rejects_unsafe_directory_and_files(tmp_path) -> None:
    loose = tmp_path / "loose"
    loose.mkdir(mode=0o755)
    loose.chmod(0o755)
    with pytest.raises(RuntimeError):
        process_slots.open_lock(loose, "a.lock")
    directory = _dir(tmp_path)
    target = tmp_path / "elsewhere"
    target.write_text("")
    (directory / "link.lock").symlink_to(target)
    with pytest.raises(OSError):
        process_slots.open_lock(directory, "link.lock")
    wide = directory / "wide.lock"
    wide.write_text("")
    wide.chmod(0o644)
    with pytest.raises(RuntimeError):
        process_slots.open_lock(directory, "wide.lock")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"pool": "Admission"},
        {"pool": "admission"},
        {"pool": "memory"},
        {"pool": "../x"},
        {"pool_slots": 0},
        {"units": 5},
        {"units": 0},
        {"total_units": 65},
        {"wait_seconds": 0},
        {"poll_seconds": float("nan")},
        {"wait_seconds": True},
    ],
)
def test_rejects_bad_arguments(tmp_path, kwargs) -> None:
    arguments = {"pool": "caption", "pool_slots": 1, "units": 1, "total_units": 4} | kwargs

    async def scenario():
        async with reserve(_dir(tmp_path), **arguments):
            pass

    with pytest.raises(ValueError):
        asyncio.run(scenario())
