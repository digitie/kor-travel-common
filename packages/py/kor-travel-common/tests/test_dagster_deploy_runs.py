# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""배포 전 위치 판정과 전체 관측 상한을 검증한다."""

import pytest

from kortravelcommon.dagster_deploy_runs import IncompleteActiveRuns, assess_active_runs


def row(origin=None, *tags, key="r"):
    return {
        "runId": key,
        "repositoryOrigin": None if origin is None else {"repositoryLocationName": origin},
        "tags": [{"key": "dagster/code_location", "value": tag} for tag in tags],
    }


def assess(rows, location="a", limit=1000):
    return assess_active_runs(
        {"__typename": "Runs", "results": rows}, location=location, limit=limit
    )


@pytest.mark.parametrize(
    "run,expected",
    [
        (row("a"), "target"),
        (row(None, "a"), "target"),
        (row("a", "a"), "target"),
        (row("b"), "other"),
        (row(None, "b"), "other"),
        (row("b", "b"), "other"),
        (row(), "ambiguous"),
        (row("a", "b"), "ambiguous"),
        (row("b", "a"), "ambiguous"),
        (row("b", "c"), "ambiguous"),
        (row("a", "a", "a"), "ambiguous"),
        (row(None, "b", "b"), "ambiguous"),
        (row("", "b"), "ambiguous"),
        (row(" b"), "ambiguous"),
        (row("b", " "), "ambiguous"),
        (row(1, "b"), "ambiguous"),
        (row("b") | {"repositoryOrigin": []}, "ambiguous"),
    ],
)
def test_location(run, expected):
    assert assess([run]) == (expected,)


@pytest.mark.parametrize(
    "result",
    [
        None,
        {},
        {"__typename": "PythonError", "results": []},
        {"__typename": "Runs"},
        {"errors": [{}], "data": {"runsOrError": {"__typename": "Runs", "results": []}}},
    ],
)
def test_missing_result(result):
    with pytest.raises(IncompleteActiveRuns):
        assess_active_runs(result, location="a", limit=1000)


@pytest.mark.parametrize(
    "rows",
    [
        None,
        {},
        (),
        [None],
        [{}],
        [row(key=" ")],
        [row(key=2)],
        [row("b"), row("b")],
        [row("b", 2)],
        *[[row("b") | {"tags": value}] for value in (None, {}, [None], [{}], [{"key": []}])],
    ],
)
def test_invalid_rows(rows):
    with pytest.raises(IncompleteActiveRuns):
        assess(rows)


@pytest.mark.parametrize(
    "location,limit",
    [
        ("", 1),
        (" ", 1),
        (1, 2),
        ("a", True),
        ("a", 0),
        ("a", 1001),
        ("a", 2.5),
    ],
)
def test_invalid_query(location, limit):
    with pytest.raises(IncompleteActiveRuns):
        assess([], location, limit)


def test_complete_before_filter():
    assert assess([]) == ()
    assert assess([row("b", key="1"), row(key="2"), row("a")]) == ("other", "ambiguous", "target")
    rows = [row("b", key=str(i)) for i in range(1001)]
    assert assess(rows[:999]) == ("other",) * 999
    for limit, size in ((2, 2), (1000, 1000), (1000, 1001)):
        with pytest.raises(IncompleteActiveRuns):
            assess(rows[:size], limit=limit)
