# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""위치마다 중복 실행 방지와 시간대·기본 상태를 한 번만 정한다."""

from collections.abc import Callable, Sequence
from typing import Any

from dagster import DefaultScheduleStatus, ScheduleDefinition

from .dagster import coalescing_schedule


def schedule_factory(
    project: str,
    location_name: str,
    *,
    default_status: DefaultScheduleStatus,
    timezone: str = "Asia/Seoul",
) -> Callable[..., ScheduleDefinition]:
    """코드 위치를 고정하고 작업별 조건, 자원 및 예약 시각을 그대로 전달한다."""
    if not project.strip() or not location_name.strip() or not timezone.strip():
        raise ValueError("프로젝트, 코드 위치, 시간대가 필요합니다.")

    def schedule(
        *, job: Any, cron_schedule: str | Sequence[str], **kwargs: Any
    ) -> ScheduleDefinition:
        return coalescing_schedule(
            job=job, cron_schedule=cron_schedule, project=project, location_name=location_name,
            execution_timezone=timezone, default_status=default_status, **kwargs,
        )

    return schedule
