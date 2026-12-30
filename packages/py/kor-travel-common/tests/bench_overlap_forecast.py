# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""48개 일정에서 사전 계산과 편집의 스레드 CPU 시간을 따로 잰다. CI 시간 제한은 두지 않는다."""

from dataclasses import replace
from datetime import datetime
from statistics import median
from time import thread_time

from kortravelcommon.overlap_forecast import World
from kortravelcommon.schedule_overlap import PlannedJob


def measure(samples: tuple[int, ...]) -> tuple[float, float]:
    jobs = [
        PlannedJob("map", f"job{i}", f"{(i * 7) % 60} */3 * * *", 1800, samples=samples)
        for i in range(47)
    ]
    mine = PlannedJob("map", "ferry", "45 */4 * * *", 1800, samples=samples)
    start = datetime(2026, 12, 23)
    before = thread_time()
    world = World([*jobs, mine], start, 7, total=4, limit=4, repeats=40)
    world.prepare(mine.key)
    warm = thread_time() - before

    costs = []
    answers = {}
    for _ in range(3):
        for minute in (10, 20, 30):
            job = replace(mine, cron=f"{minute} */4 * * *")
            before = thread_time()
            result = world.change(job)
            costs.append(thread_time() - before)
            assert result[0] is not None
            assert answers.setdefault(minute, result) == result
    return warm * 1000, median(costs) * 1000


if __name__ == "__main__":
    for case, samples in (
        ("fixed", (1800,) * 12),
        ("mixed", (1500, 1530, 1550, 1620, 1800, 1790, 1700, 1830, 1930, 2020, 2130, 2200)),
    ):
        warm, edit = measure(samples)
        print(f"{case}  prepare={warm:.2f} ms  edit median={edit:.2f} ms")
