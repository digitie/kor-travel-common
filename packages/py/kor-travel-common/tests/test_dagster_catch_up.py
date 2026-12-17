# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-weather@b54d0535 packages/kor-travel-weather-dagster/tests/test_schedule_catch_up.py
# 원천 경로를 정확히 보존하는 출처 주석은 한 줄 길이 예외다.
# ruff: noqa: E501
# Modified: 2026-12-17 — Weather 정의 대신 시험용 job·schedule을 쓰고 소유권·SUCCESS 기준 시험을 더했다.
"""멈춘 동안 놓친 정규 tick의 보충 schedule."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from dagster import (
    DagsterInstance,
    DagsterRunStatus,
    DefaultScheduleStatus,
    ScheduleDefinition,
    build_schedule_context,
    job,
    op,
)
from dagster._core.storage.dagster_run import DagsterRun
from dagster._core.storage.tags import SCHEDULED_EXECUTION_TIME_TAG as DAGSTER_TAG

from kortravelcommon.dagster import PROJECT_TAG, RecoveryPolicy
from kortravelcommon.dagster_catch_up import (
    CATCH_UP_SUFFIX,
    COVERING_RUN_LOOKUP_LIMIT,
    SCHEDULED_EXECUTION_TIME_TAG,
    CatchUpCron,
    catch_up_schedule,
    covers_regular_tick,
    missed_tick_gate,
)

SEOUL = ZoneInfo("Asia/Seoul")
PROJECT = "weather"
LOCATION = "weather.definitions"
MID = CatchUpCron.from_regular("30 18 * * *", (1, 2, 3, 4, 5, 6))
SHORT = CatchUpCron.from_regular("15 2,5,8,11,14,17,20,23 * * *", (1, 2))
RETENTION = CatchUpCron.from_regular("45 1 * * *", (1, 2, 3))


@op
def _collect() -> None:
    pass


@job(tags=RecoveryPolicy(3600).tags(project=PROJECT, job_name="mid_job"))
def mid_job() -> None:
    _collect()


MID_REGULAR = ScheduleDefinition(
    name="mid_publish",
    job=mid_job,
    cron_schedule="30 18 * * *",
    execution_timezone="Asia/Seoul",
    default_status=DefaultScheduleStatus.RUNNING,
)


def test_scheduled_tag_matches_dagster() -> None:
    assert SCHEDULED_EXECUTION_TIME_TAG == DAGSTER_TAG


def test_catch_up_hours_fill_only_the_gap_before_the_next_regular_tick() -> None:
    assert MID.catch_up_cron == "30 0,19,20,21,22,23 * * *"
    assert SHORT.catch_up_cron == "15 0,1,3,4,6,7,9,10,12,13,15,16,18,19,21,22 * * *"
    assert RETENTION.catch_up_cron == "45 2,3,4 * * *"
    assert MID.regular_cron == "30 18 * * *"


@pytest.mark.parametrize(
    ("cron", "delays"),
    [
        ("*/5 * * * *", (1,)),
        ("15 * * * *", (1,)),
        ("30 18 * * 1", (1,)),
        ("30 18,6 * * *", (1,)),
        ("30 18 * * *", (0,)),
        ("30 18 * * *", (2, 1)),
        ("30 18 * * *", (24,)),
        ("30 18 * * *", (True,)),
        ("15 2,5,8,11,14,17,20,23 * * *", (1, 3)),
        (None, (1,)),
    ],
)
def test_rejects_crons_whose_catch_up_ticks_would_be_ambiguous(cron, delays) -> None:
    with pytest.raises(ValueError):
        CatchUpCron.from_regular(cron, delays)


def test_rejects_unknown_timezone() -> None:
    from zoneinfo import ZoneInfoNotFoundError

    with pytest.raises(ZoneInfoNotFoundError):
        CatchUpCron.from_regular("30 18 * * *", (1,), timezone="Mars/Base")
    # 일광 절약 전환이 있으면 벽시계 후보 비교가 틀린다.
    with pytest.raises(ValueError):
        CatchUpCron.from_regular("30 1 * * *", (1,), timezone="America/New_York")
    assert CatchUpCron.from_regular("30 1 * * *", (1,), timezone="UTC").timezone == "UTC"


def test_catch_up_schedule_must_match_its_regular_schedule() -> None:
    common = {"project": PROJECT, "location_name": LOCATION}
    with pytest.raises(ValueError):
        catch_up_schedule(
            regular=MID_REGULAR, catch_up=CatchUpCron.from_regular("30 6 * * *", (1,)), **common
        )
    with pytest.raises(ValueError):
        catch_up_schedule(
            regular=MID_REGULAR,
            catch_up=CatchUpCron.from_regular("30 18 * * *", (1,), timezone="UTC"),
            **common,
        )
    schedule = catch_up_schedule(
        regular=MID_REGULAR, catch_up=MID, default_status=DefaultScheduleStatus.RUNNING, **common
    )
    assert schedule.name == f"mid_publish{CATCH_UP_SUFFIX}"
    assert schedule.job_name == "mid_job"
    assert schedule.cron_schedule == MID.catch_up_cron
    assert schedule.execution_timezone == "Asia/Seoul"


def _at(hour: int, minute: int) -> datetime:
    return datetime(2026, 12, 1, hour, minute, tzinfo=SEOUL)


def test_last_regular_tick_crosses_midnight() -> None:
    assert MID.last_regular_tick(_at(0, 30)) == datetime(2026, 11, 30, 18, 30, tzinfo=SEOUL)
    assert MID.last_regular_tick(_at(18, 30)) == _at(18, 30)
    assert SHORT.last_regular_tick(_at(1, 15)) == datetime(2026, 11, 30, 23, 15, tzinfo=SEOUL)
    assert SHORT.last_regular_tick(_at(3, 15)) == _at(2, 15)
    assert RETENTION.last_regular_tick(_at(4, 45)) == _at(1, 45)
    utc = datetime(2026, 11, 30, 15, 30, tzinfo=UTC)  # 12-01 00:30 KST
    assert MID.last_regular_tick(utc) == datetime(2026, 11, 30, 18, 30, tzinfo=SEOUL)
    with pytest.raises(ValueError):
        MID.last_regular_tick(datetime(2026, 12, 1, 0, 30))


def _gate(default_running=True, *, cron=MID, job_name="mid_job"):
    return missed_tick_gate(
        cron,
        job_name,
        project=PROJECT,
        regular_schedule_name="mid_publish",
        location_name=LOCATION,
        regular_default_running=default_running,
    )


def _state(name: str, status: str, location: str = LOCATION, kind: str = "SCHEDULE"):
    return SimpleNamespace(
        instigator_name=name,
        instigator_type=SimpleNamespace(value=kind),
        repository_selector=SimpleNamespace(location_name=location),
        is_running=status != "STOPPED",
    )


class _Records:
    def __init__(self, records, states=()):
        self.records = records
        self.states = list(states)
        self.calls = []

    def all_instigator_state(self):
        return self.states

    def get_run_records(self, *, filters, limit, cursor=None):
        self.calls.append((filters, limit))
        start = 0
        if cursor is not None:
            start = next(
                i for i, r in enumerate(self.records) if r.dagster_run.run_id == cursor
            ) + 1
        return self.records[start : start + limit]


def _context(instance, scheduled):
    logs = []
    return SimpleNamespace(
        scheduled_execution_time=scheduled,
        instance=instance,
        log=SimpleNamespace(info=lambda *args: logs.append(args)),
    ), logs


def _run(tags=None, *, location=None, root=None):
    origin = None
    if location is not None:
        origin = SimpleNamespace(
            repository_origin=SimpleNamespace(
                code_location_origin=SimpleNamespace(location_name=location)
            )
        )
    return SimpleNamespace(
        tags={PROJECT_TAG: PROJECT, **(tags or {})} if location is None else dict(tags or {}),
        remote_job_origin=origin,
        root_run_id=root,
    )


def _record(created: datetime, *, run=None):
    return SimpleNamespace(create_timestamp=created.astimezone(UTC), dagster_run=run or _run())


REGULAR = datetime(2026, 11, 30, 18, 30, tzinfo=SEOUL)
CATCH_UP = datetime(2026, 11, 30, 20, 30, tzinfo=SEOUL)


def test_catch_up_tick_runs_when_the_regular_tick_left_no_run() -> None:
    yesterday = REGULAR - timedelta(days=1)
    instance = _Records([_record(yesterday)])
    context, logs = _context(instance, CATCH_UP)
    assert _gate()(context) is True
    [(filters, limit)] = instance.calls
    assert filters.job_name == "mid_job"
    assert filters.created_after == REGULAR and filters.created_after.tzinfo == UTC
    assert not filters.statuses and limit == COVERING_RUN_LOOKUP_LIMIT
    assert logs and "mid_job" in logs[0]


def test_many_foreign_runs_do_not_hide_the_owned_covering_run() -> None:
    foreign = [
        _record(REGULAR + timedelta(minutes=i + 2), run=_run(location="other.location"))
        for i in range(COVERING_RUN_LOOKUP_LIMIT * 2)
    ]
    for index, record in enumerate(foreign):
        record.dagster_run.run_id = f"f{index}"
    own = _record(REGULAR + timedelta(minutes=1), run=_run(location=LOCATION))
    instance = _Records(foreign + [own])
    context, _ = _context(instance, CATCH_UP)
    assert _gate()(context) is False
    assert len(instance.calls) == 3


def test_manual_evaluation_without_a_tick_time_checks_the_latest_regular_tick() -> None:
    class _NoTime(SimpleNamespace):
        @property
        def scheduled_execution_time(self):
            raise Exception("no tick time")

    instance = _Records([])
    context = _NoTime(instance=instance, log=SimpleNamespace(info=lambda *args: None))
    assert _gate()(context) is True
    [(filters, _)] = instance.calls
    assert filters.created_after == MID.last_regular_tick(datetime.now(UTC))


def test_run_created_after_the_regular_tick_counts_as_ran() -> None:
    instance = _Records([_record(REGULAR + timedelta(seconds=40))])
    context, logs = _context(instance, CATCH_UP)
    assert _gate()(context) is False
    assert logs == []


def test_other_projects_same_named_job_does_not_cover() -> None:
    # 공유 plane: 다른 location의 동명 job run, 소유 tag 없는 run은 덮은 것으로 보지 않는다.
    foreign = _record(REGULAR + timedelta(minutes=1), run=_run(location="other.location"))
    untagged = _record(
        REGULAR + timedelta(minutes=1),
        run=SimpleNamespace(tags={}, remote_job_origin=None, root_run_id=None),
    )
    context, _ = _context(_Records([foreign, untagged]), CATCH_UP)
    assert _gate()(context) is True
    own = _record(REGULAR + timedelta(minutes=1), run=_run(location=LOCATION))
    context, _ = _context(_Records([foreign, own]), CATCH_UP)
    assert _gate()(context) is False


def test_delayed_catch_up_does_not_cover_the_next_regular_tick() -> None:
    gate = _gate(cron=SHORT, job_name="short_job")
    tags = {SCHEDULED_EXECUTION_TIME_TAG: _at(4, 15).astimezone(UTC).isoformat()}
    record = _record(_at(5, 20), run=_run(tags))
    context, _ = _context(_Records([record]), _at(6, 15))
    assert gate(context) is True
    retry = _record(_at(5, 45), run=_run(root="original"))
    context.instance.records = [retry]
    context.instance.get_run_record_by_id = lambda _: record
    assert gate(context) is True
    record.dagster_run.tags[SCHEDULED_EXECUTION_TIME_TAG] = _at(5, 15).isoformat()
    assert gate(context) is False


def test_run_still_going_at_the_regular_tick_does_not_count() -> None:
    gate = _gate(cron=SHORT, job_name="short_job")
    catch_up_run = _record(_at(12, 15))
    assert covers_regular_tick(catch_up_run, _at(14, 15).timestamp(), SHORT) is False
    context, logs = _context(_Records([catch_up_run]), _at(15, 15))
    assert gate(context) is True
    assert logs
    context, logs = _context(_Records([catch_up_run]), _at(13, 15))
    assert gate(context) is False
    assert logs == []


def test_naive_run_timestamps_are_read_as_utc() -> None:
    created = (REGULAR + timedelta(minutes=1)).astimezone(UTC).replace(tzinfo=None)
    record = SimpleNamespace(create_timestamp=created, dagster_run=_run())
    assert covers_regular_tick(record, REGULAR.timestamp(), MID) is True
    record = SimpleNamespace(create_timestamp=None, dagster_run=_run())
    assert covers_regular_tick(record, REGULAR.timestamp(), MID) is False


def test_naive_scheduled_tag_is_rejected() -> None:
    record = _record(REGULAR, run=_run({SCHEDULED_EXECUTION_TIME_TAG: "2026-11-30T09:30:00"}))
    with pytest.raises(ValueError):
        covers_regular_tick(record, REGULAR.timestamp(), MID)


def test_does_not_run_a_collection_the_operator_stopped() -> None:
    instance = _Records([], [_state("mid_publish", "STOPPED")])
    context, logs = _context(instance, CATCH_UP)
    assert _gate()(context) is False
    assert instance.calls == []
    assert logs and "mid_publish" in logs[0]


@pytest.mark.parametrize("status", ["RUNNING", "DECLARED_IN_CODE"])
def test_running_regular_schedule_lets_the_catch_up_check_runs(status) -> None:
    instance = _Records([], [_state("mid_publish", status)])
    context, _ = _context(instance, CATCH_UP)
    assert _gate()(context) is True
    assert len(instance.calls) == 1


def test_only_the_regular_schedule_of_this_location_decides() -> None:
    states = [
        _state("mid_publish", "STOPPED", location="other.location"),
        _state("mid_publish", "STOPPED", kind="SENSOR"),
        _state(f"mid_publish{CATCH_UP_SUFFIX}", "STOPPED"),
    ]
    context, _ = _context(_Records([], states), CATCH_UP)
    assert _gate()(context) is True
    context, _ = _context(_Records([]), CATCH_UP)
    assert _gate(default_running=False)(context) is False


@pytest.mark.parametrize("field", ["job_name", "project", "regular_schedule_name", "location_name"])
def test_gate_requires_names(field) -> None:
    kwargs = {
        "job_name": "mid_job",
        "project": PROJECT,
        "regular_schedule_name": "mid_publish",
        "location_name": LOCATION,
    }
    kwargs[field] = " "
    job_name = kwargs.pop("job_name")
    with pytest.raises(ValueError):
        missed_tick_gate(MID, job_name, regular_default_running=True, **kwargs)


# --- 실제 run storage·schedule ----------------------------------------------------


def _catch_up_tick_after(catch_up: CatchUpCron, now: datetime) -> datetime:
    return catch_up.last_regular_tick(now) + timedelta(hours=catch_up.delays_hours[0])


def test_gate_reads_real_run_storage() -> None:
    gate = _gate()
    scheduled = _catch_up_tick_after(MID, datetime.now(UTC))
    with DagsterInstance.local_temp() as instance:
        context = SimpleNamespace(
            scheduled_execution_time=scheduled,
            instance=instance,
            log=SimpleNamespace(info=lambda *args: None),
        )
        assert gate(context) is True
        other = DagsterRun(
            job_name="short_job", status=DagsterRunStatus.SUCCESS, tags={PROJECT_TAG: PROJECT}
        )
        instance.add_run(other)
        assert gate(context) is True
        foreign = DagsterRun(
            job_name="mid_job", status=DagsterRunStatus.SUCCESS, tags={PROJECT_TAG: "map"}
        )
        instance.add_run(foreign)
        assert gate(context) is True
        failed = DagsterRun(
            job_name="mid_job", status=DagsterRunStatus.FAILURE, tags={PROJECT_TAG: PROJECT}
        )
        instance.add_run(failed)
        assert gate(context) is False


def test_mid_catch_up_schedule_runs_a_missed_tick_once() -> None:
    schedule = catch_up_schedule(regular=MID_REGULAR, catch_up=MID, project=PROJECT,
                                 location_name=LOCATION)
    tick = _catch_up_tick_after(MID, datetime.now(UTC))
    with DagsterInstance.local_temp() as instance:
        with build_schedule_context(instance=instance, scheduled_execution_time=tick) as context:
            assert len(schedule.evaluate_tick(context).run_requests) == 1
        instance.create_run_for_job(mid_job, status=DagsterRunStatus.SUCCESS,
                                    tags={**mid_job.run_tags})
        with build_schedule_context(instance=instance, scheduled_execution_time=tick) as context:
            ran = schedule.evaluate_tick(context)
    assert ran.run_requests == [] and ran.skip_message
    with DagsterInstance.local_temp() as instance:
        instance.create_run_for_job(mid_job, status=DagsterRunStatus.STARTED,
                                    tags={**mid_job.run_tags})
        with build_schedule_context(instance=instance, scheduled_execution_time=tick) as context:
            busy = schedule.evaluate_tick(context)
    assert busy.run_requests == [] and busy.skip_message
