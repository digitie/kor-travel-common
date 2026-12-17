# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-weather@b54d0535 packages/kor-travel-weather-dagster/src/kortravelweather_dagster/schedule_catch_up.py
# 원천 경로를 정확히 보존하는 출처 주석은 한 줄 길이 예외다.
# ruff: noqa: E501
# Modified: 2026-12-17 — project·location 소유권으로 덮은 run을 좁히고(쪽 넘김 포함) DST 시간대를 거절한다.
"""멈춘 동안 놓친 정규 tick을 별도 보충 schedule이 한 번 실행한다.

Dagster는 schedule을 다시 켤 때 시작 시각을 그 순간으로 잡으므로 멈춘 동안의 tick을 따라잡지
않는다(설계 동작). 배포 절차가 schedule을 pause했다가 되돌리면 그 사이 정규 tick은 기록 없이
빠진다(2026-11-30 Weather odroid 배포 두 번). 하루 1회·3시간 주기처럼 다음 정규 tick이 멀리 있는
schedule만 이 보충을 둔다. 매시·더 잦은 schedule은 다음 tick이 곧 온다.

규칙
- 정규 schedule은 그대로 둔다. 보충 시각은 ``<정규 이름>_catch_up`` schedule이 따로 갖는다.
  정규 cron에 보충 시각을 섞으면 cron 최대 간격으로 창을 잡는 감시(Manager plane watchdog 등)의
  "k주기 동안 성공 없음" 창이 줄어 실패 한 번에 경보가 난다.
- 보충 tick은 마지막 정규 tick을 실행한 run이 없을 때만 run을 만든다. 실패·취소 run도
  실행한 것으로 본다(실패 재시도는 이 장치의 몫이 아니다).
- 정규 tick 때 진행 중이던 run은 그 tick을 실행한 것으로 보지 않는다. coalescing이 그 tick을
  합쳤으므로 그 시각 발표분을 받은 run이 없다. 예약 run은 ``.dagster/scheduled_execution_time``
  tag의 원래 tick으로, 수동 run은 생성 시각으로 판정한다. 재시도 run은 최초 run(root)으로 본다.
- 덮은 run은 이 project·location 소유만 센다(``coalescing_schedule``과 같은 소유권 판정). 공유
  plane에서 다른 앱의 동명 job run이 보충을 막지 않는다. 남의 run이 많아도 쪽을 넘겨 끝까지 본다.
- 시간대는 일광 절약 전환이 없는 곳만 받는다. 전환이 있으면 벽시계 후보 비교가 정규 tick을
  하루 어긋나게 고르거나 미래 시각을 돌려준다(기본 ``Asia/Seoul``은 전환이 없다).
- 같은 job의 진행·대기 run이 있으면 ``coalescing_schedule``이 먼저 합친다.
- 정규 schedule이 멈춰 있으면 보충하지 않는다. 운영자가 일부러 끈 수집을 되살리지 않는다.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from dagster import DefaultScheduleStatus, RunsFilter, ScheduleDefinition

from .dagster import _epoch, _owned, coalescing_schedule

#: 보충 tick이 정규 tick을 덮었는지 볼 때 한 쪽에 읽는 run 기록 수. 정규 tick 뒤에 만들어진 기록만
#: 읽으므로 보통 한 쪽에서 끝난다.
COVERING_RUN_LOOKUP_LIMIT = 20
#: 보충 schedule 이름 접미사.
CATCH_UP_SUFFIX = "_catch_up"
#: Dagster가 예약 run에 다는 원래 tick 시각 숨은 tag(``dagster._core.storage.tags``의 비공개 상수와
#: 같다 — 시험이 설치본과 대조한다).
SCHEDULED_EXECUTION_TIME_TAG = ".dagster/scheduled_execution_time"


@dataclass(frozen=True, slots=True)
class CatchUpCron:
    """``M H1,H2,... * * *`` 정규 cron과 정규 tick마다 몇 시간 뒤에 보충 tick을 둘지."""

    minute: int
    regular_hours: tuple[int, ...]
    delays_hours: tuple[int, ...]
    timezone: str = "Asia/Seoul"

    def __post_init__(self) -> None:
        if type(self.minute) is not int or not 0 <= self.minute <= 59:
            raise ValueError("분은 0~59 정수여야 합니다.")
        hours = self.regular_hours
        if (
            not isinstance(hours, tuple)
            or not hours
            or any(type(h) is not int or not 0 <= h <= 23 for h in hours)
        ):
            raise ValueError("정규 시각은 0~23 정수 tuple이어야 합니다.")
        if list(hours) != sorted(set(hours)):
            raise ValueError("정규 시각은 중복 없이 오름차순이어야 합니다.")
        delays = self.delays_hours
        if (
            not isinstance(delays, tuple)
            or not delays
            or any(type(d) is not int or d <= 0 for d in delays)
        ):
            raise ValueError("보충 지연은 양의 정수(시간) tuple이어야 합니다.")
        if list(delays) != sorted(set(delays)):
            raise ValueError("보충 지연은 중복 없이 오름차순이어야 합니다.")
        # 보충 tick은 자기 정규 tick과 다음 정규 tick 사이에만 둔다. 다음 정규 tick과 겹치거나
        # 넘으면 그 tick이 어느 정규 tick의 보충인지 흐려진다.
        gaps = [(b - a) % 24 or 24 for a, b in zip(hours, (*hours[1:], hours[0]), strict=True)]
        if delays[-1] >= min(gaps):
            raise ValueError("보충 지연은 정규 tick 사이 간격보다 짧아야 합니다.")
        zone = ZoneInfo(self.timezone)  # 없는 시간대는 정의 시점에 실패시킨다.
        year = datetime.now(UTC).year
        offsets = {
            datetime(y, month, day, 12, tzinfo=UTC).astimezone(zone).utcoffset()
            for y in (year - 1, year, year + 1)
            for month in range(1, 13)
            for day in (1, 15)
        }
        if len(offsets) != 1:
            raise ValueError(f"일광 절약 전환이 있는 시간대는 받지 않습니다: {self.timezone}")

    @classmethod
    def from_regular(
        cls, regular_cron: str, delays_hours: Sequence[int], *, timezone: str = "Asia/Seoul"
    ) -> CatchUpCron:
        fields = regular_cron.split() if isinstance(regular_cron, str) else []
        if len(fields) != 5 or fields[2:] != ["*", "*", "*"]:
            raise ValueError(f"'M H1,H2 * * *' 형식의 정규 cron만 받습니다: {regular_cron}")
        try:
            minute = int(fields[0])
            hours = tuple(int(hour) for hour in fields[1].split(","))
        except ValueError:
            raise ValueError(f"분·시각이 정수 목록이 아닙니다: {regular_cron}") from None
        return cls(minute, hours, tuple(delays_hours), timezone)

    @property
    def regular_cron(self) -> str:
        return f"{self.minute} {','.join(map(str, self.regular_hours))} * * *"

    @property
    def catch_up_hours(self) -> tuple[int, ...]:
        hours = {
            (hour + delay) % 24 for hour in self.regular_hours for delay in self.delays_hours
        }
        return tuple(sorted(hours))

    @property
    def catch_up_cron(self) -> str:
        return f"{self.minute} {','.join(map(str, self.catch_up_hours))} * * *"

    def last_regular_tick(self, at: datetime) -> datetime:
        """``at``(aware) 이전·같은 가장 최근 정규 tick 시각(이 cron의 시간대)."""
        if at.tzinfo is None or at.utcoffset() is None:
            raise ValueError("tick 시각에는 timezone이 필요합니다.")
        local = at.astimezone(ZoneInfo(self.timezone))
        candidates = [
            (local - timedelta(days=days)).replace(
                hour=hour, minute=self.minute, second=0, microsecond=0
            )
            for days in (0, 1)
            for hour in self.regular_hours
        ]
        return max(candidate for candidate in candidates if candidate <= local)


def scheduled_tick(record: Any) -> datetime | None:
    """Dagster가 예약 run에 기록한 원래 tick 시각. 수동 실행에는 tag가 없다."""
    tags = getattr(getattr(record, "dagster_run", None), "tags", None) or {}
    raw = tags.get(SCHEDULED_EXECUTION_TIME_TAG)
    if raw is None:
        return None
    scheduled = datetime.fromisoformat(raw)
    if scheduled.tzinfo is None:
        raise ValueError("예약 tick 시각에는 timezone이 필요합니다.")
    return scheduled


def covers_regular_tick(record: Any, regular_epoch: float, cron: CatchUpCron) -> bool:
    """예약 실행은 원래 tick을, 수동 실행은 생성 시각을 기준으로 판정한다."""
    scheduled = scheduled_tick(record)
    if scheduled is not None:
        return cron.last_regular_tick(scheduled).timestamp() == regular_epoch
    created = record.create_timestamp
    return created is not None and _epoch(created) > regular_epoch


def regular_schedule_running(
    instance: Any, *, schedule_name: str, location_name: str, default_running: bool
) -> bool:
    """정규 schedule이 지금 켜져 있는가. 저장된 상태 행이 없으면 code 기본값을 따른다.

    운영자가 정규 schedule만 끄고 보충 schedule을 남겨 두면 보충이 매일 끈 수집을 대신 돌린다.
    저장소 오류는 그대로 올려 tick을 실패시킨다(확인 실패를 켜짐으로 간주하지 않는다).
    """
    for state in instance.all_instigator_state():
        if (
            state.instigator_name == schedule_name
            and state.instigator_type.value == "SCHEDULE"
            and state.repository_selector.location_name == location_name
        ):
            return state.is_running
    return default_running


def missed_tick_gate(
    catch_up: CatchUpCron,
    job_name: str,
    *,
    project: str,
    regular_schedule_name: str,
    location_name: str,
    regular_default_running: bool,
) -> Callable[[Any], bool]:
    """정규 schedule이 켜져 있고 마지막 정규 tick을 실행한 run이 없을 때만 보충한다."""
    if not all(
        isinstance(value, str) and value.strip()
        for value in (job_name, project, regular_schedule_name, location_name)
    ):
        raise ValueError("job·project·정규 schedule·location 이름이 필요합니다.")

    def should_execute(context) -> bool:
        if not regular_schedule_running(
            context.instance,
            schedule_name=regular_schedule_name,
            location_name=location_name,
            default_running=regular_default_running,
        ):
            context.log.info("%s가 멈춰 있어 보충하지 않습니다", regular_schedule_name)
            return False
        try:
            scheduled = context.scheduled_execution_time
        except Exception:
            scheduled = None
        # 시각 없는 수동 평가는 지금을 보충 시각으로 본다.
        regular = catch_up.last_regular_tick(scheduled or datetime.now(UTC))
        regular_utc = regular.astimezone(UTC)
        # Dagster run storage는 이 시각의 tzinfo를 떼고 UTC 열과 비교한다. UTC로 넘긴다.
        filters = RunsFilter(job_name=job_name, created_after=regular_utc)
        for record in _records_since(context.instance, filters):
            run = getattr(record, "dagster_run", None)
            if run is None or not _owned(run, project=project, location_name=location_name):
                continue
            # 재시도에 예약 tag가 없어도 최초 실행의 구간을 본다.
            root_id = getattr(run, "root_run_id", None)
            if root_id:
                record = context.instance.get_run_record_by_id(root_id) or record
            if covers_regular_tick(record, regular_utc.timestamp(), catch_up):
                return False
        context.log.info(
            "%s: 정규 tick(%s)을 실행한 run이 없어 놓친 tick을 보충합니다",
            job_name,
            regular.isoformat(),
        )
        return True

    return should_execute


def _records_since(instance: Any, filters: Any):
    """``filters``의 run 기록을 끝까지 쪽 넘겨 읽는다(소유권은 호출자가 거른다)."""
    cursor = None
    while True:
        batch = instance.get_run_records(
            filters=filters, limit=COVERING_RUN_LOOKUP_LIMIT, cursor=cursor
        )
        yield from batch
        if len(batch) < COVERING_RUN_LOOKUP_LIMIT:
            return
        cursor = batch[-1].dagster_run.run_id


def catch_up_schedule(
    *,
    regular: ScheduleDefinition,
    catch_up: CatchUpCron,
    project: str,
    location_name: str,
    **kwargs: Any,
) -> ScheduleDefinition:
    """``regular`` schedule의 보충 schedule. 정규와 같은 job·시간대, 보충 시각만의 cron."""
    if catch_up.regular_cron != regular.cron_schedule:
        raise ValueError(f"보충 기준 cron이 정규 schedule과 다릅니다: {regular.name}")
    if catch_up.timezone != regular.execution_timezone:
        raise ValueError(f"보충 시간대가 정규 schedule과 다릅니다: {regular.name}")
    job = regular.job
    return coalescing_schedule(
        project=project,
        location_name=location_name,
        name=f"{regular.name}{CATCH_UP_SUFFIX}",
        job=job,
        cron_schedule=catch_up.catch_up_cron,
        execution_timezone=catch_up.timezone,
        should_execute=missed_tick_gate(
            catch_up,
            job.name,
            project=project,
            regular_schedule_name=regular.name,
            location_name=location_name,
            regular_default_running=regular.default_status == DefaultScheduleStatus.RUNNING,
        ),
        description=(
            f"{regular.name}({catch_up.regular_cron})의 정규 tick이 빠졌을 때(배포 pause 등)만 "
            "run을 만드는 보충 schedule"
        ),
        **kwargs,
    )
