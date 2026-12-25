# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""일회용 Dagster에 올리는 작은 앱. REV=2는 이름과 기본값이 달라진 새 버전이다."""

import os
import time

from dagster import (
    DefaultScheduleStatus as Schedule,
    DefaultSensorStatus as Sensor,
    Definitions,
    RunRequest,
    ScheduleDefinition,
    SensorDefinition,
    SkipReason,
    job,
    op,
)


NEW = os.environ["REV"] == "2"


@op
def nothing():
    pass


@op
def nap():
    time.sleep(30)


@job
def quick():
    nothing()


@job
def slow():
    nap()


def every(name, cron, default, target=quick):
    return ScheduleDefinition(name=name, cron_schedule=cron, job=target, default_status=default)


def slow_check(context):
    time.sleep(20)
    context.update_cursor(str(int(context.cursor or 0) + 1))
    return SkipReason("20초 걸리는 확인")


def fast_check(context):
    context.update_cursor(str(int(context.cursor or 0) + 1))
    return SkipReason("빠른 확인")


def launching_check(context):
    n = int(context.cursor or 0) + 1
    context.update_cursor(str(n))
    return RunRequest(run_key=f"launch-{n}")


def watch(name, function, default=Sensor.RUNNING, interval=1):
    return SensorDefinition(name=name, evaluation_fn=function, job=quick, minimum_interval_seconds=interval,
                            default_status=default)


schedules = [
    every("every_two_minutes", "*/2 * * * *", Schedule.RUNNING),
    every("on_by_hand", "*/2 * * * *", Schedule.STOPPED),
    every("off_by_hand", "* * * * *", Schedule.RUNNING),
    every("lowered_later", "* * * * *", Schedule.STOPPED if NEW else Schedule.RUNNING),
]
schedules.append(every("added_later", "* * * * *", Schedule.STOPPED) if NEW
                 else every("removed_later", "* * * * *", Schedule.STOPPED))
sensors = [watch("slow_check", slow_check), watch("launching_check", launching_check, interval=5),
           watch("off_check", fast_check, Sensor.STOPPED)]
sensors += [watch(f"fast_check_{n}", fast_check) for n in range(20)]
defs = Definitions(jobs=[quick, slow], schedules=schedules, sensors=sensors)
