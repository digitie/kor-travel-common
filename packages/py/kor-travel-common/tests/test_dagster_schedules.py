# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import pytest
from dagster import DefaultScheduleStatus, job, op

from kortravelcommon.dagster_schedules import schedule_factory


def test_schedule_scope():
    @op
    def collect():
        pass

    @job
    def pipeline():
        collect()

    bind = schedule_factory("area", "area.prod", default_status=DefaultScheduleStatus.RUNNING)
    schedule = bind(
        job=pipeline, cron_schedule="*/5 * * * *", name="keep", should_execute=lambda _: True
    )
    assert schedule.name == "keep"
    assert schedule.job_name == "pipeline"
    assert schedule.cron_schedule == "*/5 * * * *"
    assert schedule.default_status == DefaultScheduleStatus.RUNNING
    assert schedule.execution_timezone == "Asia/Seoul"
    with pytest.raises(TypeError):
        bind(job=pipeline, cron_schedule="*/5 * * * *", project="different")
    with pytest.raises(ValueError):
        schedule_factory("", "area.prod", default_status=DefaultScheduleStatus.RUNNING)
