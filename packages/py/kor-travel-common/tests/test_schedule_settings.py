# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""수집 주기 검사, 코드 위치에 싣기, 반영, 겹침 계산 시험. DB가 필요한 것은 `tests/ops`에 있다."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from kortravelcommon.collection_spec import CollectionSpec, EditRule, Recommendation
from kortravelcommon.dagster_schedule_settings import (
    DEFAULT_CRON_KEY,
    LABEL_KEY,
    REGULAR_CRON_KEY,
    REVISION_KEY,
    SOURCE_KEY,
    load_schedule_settings,
)
from kortravelcommon.schedule_overlap import (
    PlannedJob,
    busy_periods,
    crowded_runs,
    plan_runs,
    spare_memory,
    with_cron,
)
from kortravelcommon.schedule_settings import (
    ScheduleSetting,
    check_change,
    daily_calls,
    stored_cron_problem,
)

DEFAULT = "45 */4 * * *"


def _spec(name: str = "ferry", **edit: object) -> CollectionSpec:
    rule: dict[str, object] = {
        "editable": frozenset({"interval", "time"}), "min_interval": timedelta(hours=2),
        "max_interval": timedelta(days=1), "calls_per_run": 30, "budget_group": "g",
    }
    return CollectionSpec(
        schedule=name, label=name, kind="timetable", provides="x",
        recommended=Recommendation(cron=DEFAULT, reason="x"), edit=EditRule(**(rule | edit)),
    )


def _codes(spec: CollectionSpec, cron: str, **kwargs: object) -> list[str]:
    options = {
        "default_cron": DEFAULT, "current": {spec.schedule: DEFAULT}, "specs": [spec],
        "budgets": {"g": 300},
    } | kwargs
    return [b.code for b in check_change(spec, cron, **options)]


# 검사 ----------------------------------------------------------------------------
def test_change_within_the_rule_is_allowed() -> None:
    assert _codes(_spec(), "5 */4 * * *") == []
    assert _codes(_spec(), "5 3 * * *") == []


def test_interval_and_budget_limits() -> None:
    assert _codes(_spec(), "5 * * * *") == ["INTERVAL_OUT_OF_RANGE", "DAILY_BUDGET_EXCEEDED"]
    assert _codes(_spec(), "5 */2 * * *") == ["DAILY_BUDGET_EXCEEDED"]
    assert _codes(_spec(), "5 3 */3 * *") == ["INTERVAL_OUT_OF_RANGE"]


@pytest.mark.parametrize("cron", ["", "x", "0 0 31 4 *", "@daily", "0 0 * *", '["0 1 * * *"]'])
def test_unusable_cron_is_rejected(cron: str) -> None:
    assert _codes(_spec(), cron) == ["PARAM_INVALID_CRON"]


def test_locked_and_time_only() -> None:
    assert _codes(_spec(editable=frozenset(), locked_reason="소유자"), "5 3 * * *") == [
        "SCHEDULE_LOCKED"
    ]
    only_time = _spec(editable=frozenset({"time"}))
    assert _codes(only_time, "5 1-21/4 * * *") == []
    assert _codes(only_time, "5 3 * * *") == ["SCHEDULE_LOCKED"]
    only_interval = _spec(editable=frozenset({"interval"}))
    assert _codes(only_interval, "5 */4 * * *") == ["SCHEDULE_LOCKED"]


def test_unknown_calls_allow_only_fewer_runs() -> None:
    unknown = _spec(calls_per_run=None)
    assert _codes(unknown, "5 */3 * * *") == ["DAILY_BUDGET_UNKNOWN"]
    assert _codes(unknown, "5 */6 * * *") == []
    # 바꾼 값에서 더 잦은 기본값으로 되돌리는 것은 막지 않는다.
    assert _codes(unknown, DEFAULT, current={"ferry": "5 3 * * *"}) == []


def test_budget_is_shared_by_the_group() -> None:
    other = _spec("other", calls_per_run=10)
    current = {"ferry": DEFAULT, "other": "0 * * * *"}
    assert daily_calls([_spec(), other], current, "g") == (420, ())
    assert _codes(_spec(), "5 */3 * * *", current=current, specs=[_spec(), other]) == [
        "DAILY_BUDGET_EXCEEDED"
    ]
    blind = _spec("other", calls_per_run=None)
    assert _codes(_spec(), "5 */3 * * *", current=current, specs=[_spec(), blind]) == [
        "DAILY_BUDGET_UNKNOWN"
    ]
    assert _codes(_spec(), "5 */3 * * *", budgets={}) == ["DAILY_BUDGET_UNKNOWN"]


def test_policy_off_blocks_even_the_default() -> None:
    assert _codes(_spec(), DEFAULT, policy_block="forest로 옮기는 중") == ["COLLECTION_POLICY_OFF"]


# 싣기 ----------------------------------------------------------------------------
def _setting(cron: str | None, revision: int = 3, applied: int | None = None) -> ScheduleSetting:
    now = datetime.now(UTC)
    return ScheduleSetting(
        "ferry", cron, DEFAULT, revision, cron if applied else None, applied,
        now if applied else None, now, "kim", "이유",
    )


def _load(read, **kwargs):  # noqa: ANN001, ANN202
    return load_schedule_settings(
        read, [_spec()], is_code_server=kwargs.pop("server", lambda: True),
        sleep=lambda _: None, **kwargs,
    )


CONTEXT = SimpleNamespace(log=logging.getLogger("t522"))


def test_saved_value_is_loaded_with_metadata() -> None:
    load = _load(lambda: {"ferry": _setting("5 3 * * *")})
    assert load.cron("ferry", DEFAULT) == "5 3 * * *"
    assert load.metadata("ferry") == {
        DEFAULT_CRON_KEY: DEFAULT, SOURCE_KEY: "setting", REVISION_KEY: "3",
        LABEL_KEY: "ferry",
    }
    assert load.should_execute("ferry")(CONTEXT) is True
    assert load.should_execute("ferry", lambda _: False)(CONTEXT) is False


def test_regular_times_are_told_only_for_the_code_cron() -> None:
    def load(stored: str | None):  # noqa: ANN202
        found = load_schedule_settings(
            lambda: {"ferry": _setting(stored)}, [replace(_spec(), regular_cron="0 3 * * *")],
            is_code_server=lambda: True, sleep=lambda _: None,
        )
        found.cron("ferry", "0,15 3 * * *")
        return found.metadata("ferry")

    assert load(None)[REGULAR_CRON_KEY] == "0 3 * * *"
    assert REGULAR_CRON_KEY not in load("5 3 * * *")


def test_reset_missing_and_invalid_values_use_the_default() -> None:
    assert _load(lambda: {"ferry": _setting(None)}).cron("ferry", DEFAULT) == DEFAULT
    assert _load(dict).cron("ferry", DEFAULT) == DEFAULT
    load = _load(lambda: {"ferry": _setting("* * * * *"), "gone": _setting("5 3 * * *")})
    assert load.cron("ferry", DEFAULT) == DEFAULT
    assert load.metadata("ferry")[SOURCE_KEY] == "invalid"
    assert load.should_execute("ferry")(CONTEXT) is True
    assert load.cron("gone", DEFAULT) == DEFAULT


def test_unreadable_database_pauses_only_editable_schedules() -> None:
    answers: list[object] = [OSError(), OSError(), OSError()]

    def read():  # noqa: ANN202
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    load = _load(read)
    assert (load.cron("ferry", DEFAULT), load.cron("purge", "0 4 * * *")) == (DEFAULT, "0 4 * * *")
    assert REVISION_KEY not in load.metadata("ferry")
    assert load.should_execute("purge")(CONTEXT) is True
    check = load.should_execute("ferry")
    answers += [OSError(), {"ferry": _setting("5 3 * * *")}, {"ferry": _setting(None)}, {}]
    assert [check(CONTEXT) for _ in range(4)] == [False, False, True, True]


def test_run_process_does_not_read_the_database() -> None:
    def read():  # noqa: ANN202
        raise AssertionError

    assert _load(read, server=lambda: False).cron("ferry", DEFAULT) == DEFAULT


def test_collection_policy_is_checked_before_every_run() -> None:
    answers: list[object] = [None, "꺼 둔 자료", OSError()]

    def block(_name: str) -> str | None:
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    load = _load(dict, collection_block=block)
    load.cron("ferry", DEFAULT)
    assert [load.should_execute("ferry")(CONTEXT) for _ in range(3)] == [True, False, False]


# 겹침 ----------------------------------------------------------------------------
DAY = datetime(2026, 12, 23)
NEXT = DAY + timedelta(days=1)


def _job(name: str, cron: str, minutes: float, app: str = "a", memory: int | None = None):  # noqa: ANN202
    return PlannedJob(app, name, cron, minutes * 60, memory)


def test_runs_from_yesterday_and_no_self_overlap() -> None:
    late = plan_runs([_job("late", "30 23 * * *", 60)], DAY, NEXT)
    assert [run.start for run in late] == [
        DAY - timedelta(minutes=30), DAY + timedelta(hours=23, minutes=30)
    ]
    # 90분 걸리는 매시 수집은 한 번 건너 한 번씩 돈다.
    assert len(plan_runs([_job("slow", "0 * * * *", 90)], DAY, NEXT)) in (12, 13)


def test_crowded_runs_count_other_apps_and_change_moves_them() -> None:
    jobs = [
        _job("ferry", "0 */4 * * *", 10), _job("fuel", "0 8 * * *", 60),
        _job("forecast", "5 8 * * *", 20, app="b"),
    ]
    found = crowded_runs(plan_runs(jobs, DAY, NEXT), ("a", "ferry"), limit=3)
    assert [(r.fire.hour, r.together) for r in found] == [(8, 3)]
    assert found[0].others == (("a", "fuel"), ("b", "forecast"))
    assert found[0].crowded and not found[0].short_of_memory
    moved = with_cron(jobs, ("a", "ferry"), "0 2-22/4 * * *")
    assert crowded_runs(plan_runs(moved, DAY, NEXT), ("a", "ferry"), limit=3) == []
    # 끝나는 시각과 시작하는 시각이 같으면 겹치지 않는다.
    touching = [_job("x", "0 1 * * *", 60), _job("y", "0 2 * * *", 60)]
    assert crowded_runs(plan_runs(touching, DAY, NEXT), ("a", "x"), limit=2) == []


def test_memory_uses_the_lowest_of_the_same_time_on_past_days() -> None:
    history = [
        (DAY - timedelta(days=d) + timedelta(minutes=10 * i), 1000 if (d, i) == (2, 49) else 5000)
        for d in range(1, 5) for i in range(144)
    ]
    jobs = [_job("ferry", "5 8 * * *", 10, memory=2000)]
    runs = plan_runs(jobs, DAY, NEXT)
    found = crowded_runs(runs, ("a", "ferry"), limit=5, spare=spare_memory(history))
    assert [(r.crowded, r.spare_bytes, r.short_of_memory) for r in found] == [(False, 1000, True)]
    # 지금도 그 시각에 도는 회차는 여유 값에 이미 들어 있어 따지지 않는다.
    assert crowded_runs(runs, ("a", "ferry"), limit=5, spare=spare_memory(history, runs)) == []
    few = spare_memory(history[:288])
    assert few(DAY, DAY + timedelta(minutes=5)) is None


def test_busy_periods_cover_the_day() -> None:
    runs = plan_runs([_job("x", "0 1 * * *", 60), _job("y", "30 1 * * *", 60)], DAY, NEXT)
    periods = busy_periods(runs, DAY, NEXT)
    assert [count for _, _, count in periods] == [0, 1, 2, 1, 0]
    assert periods[0][0] == DAY and periods[-1][1] == NEXT




def test_core_modules_import_without_extras() -> None:
    names = (
        "collection_links", "collection_load", "collection_sampler", "collection_spec",
        "cron_text", "dagster_schedule_settings", "schedule_overlap", "schedule_settings",
    )
    code = (
        f"import sys; [__import__('kortravelcommon.' + n) for n in {names!r}]; "
        "assert not {'dagster', 'sqlalchemy', 'pydantic', 'fastapi'} & set(sys.modules)"
    )
    path = str(Path(__file__).parents[1] / "src")
    subprocess.run(
        [sys.executable, "-c", code], check=True, timeout=60, env={**os.environ, "PYTHONPATH": path}
    )


def test_owner_decided_schedule_is_locked_even_if_the_rule_allows_it() -> None:
    owner = replace(_spec(), recommended=replace(_spec().recommended, decided_by_owner=True))
    problem = stored_cron_problem(owner, "45 */8 * * *", default_cron="45 */4 * * *")
    assert problem is not None and problem.code == "SCHEDULE_LOCKED"
    assert "소유자가 정한 주기" in problem.message
