# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-transport@2a85eb67 backend/tests/test_field_completeness.py
# Modified: 2026-12-17 — 순수 판정 시험만 옮기고 행 측정·입력 검증·손상 이력 시험을 더했다.
"""필드 채움률 품질 게이트(2026-12-02 휴게소 필드 이름 변경 사고 방어)."""

from datetime import UTC, datetime

import pytest

from kortravelcommon.field_completeness import (
    COLLAPSED_RATIO,
    CompletenessReport,
    acknowledged_fields,
    evaluate,
    measure_rows,
)


def _rules(result) -> list[tuple[str, str]]:
    return [(item.field, item.rule) for item in result.degraded]


def test_all_null_field_on_non_empty_batch_is_degraded_without_history() -> None:
    result = evaluate({"route_name": (0, 215), "latitude": (215, 215)}, None, max_drop=0.3)
    assert [(i.field, i.rule, i.baseline) for i in result.degraded] == [
        ("route_name", "all_null", None)
    ]
    assert result.baseline == {"latitude": 1.0}


def test_populated_field_collapsing_to_near_zero_is_degraded() -> None:
    result = evaluate({"direction": (1, 215)}, {"direction": 0.98}, max_drop=0.99)
    assert 1 / 215 <= COLLAPSED_RATIO
    assert _rules(result) == [("direction", "collapsed")]
    assert result.baseline == {"direction": 0.98}
    assert result.streaks == {"direction": 1}


def test_ratio_drop_beyond_configured_amount_is_degraded() -> None:
    result = evaluate({"phone": (50, 100)}, {"phone": 0.9}, max_drop=0.3)
    assert [(i.field, i.rule, i.ratio, i.baseline) for i in result.degraded] == [
        ("phone", "dropped", 0.5, 0.9)
    ]
    result = evaluate({"phone": (65, 100)}, {"phone": 0.9}, max_drop=0.3)
    assert result.degraded == () and result.baseline == {"phone": 0.65}
    assert _rules(evaluate({"phone": (65, 100)}, {"phone": 0.9}, max_drop=0.2)) == [
        ("phone", "dropped")
    ]


def test_sparse_field_is_not_collapsed_and_empty_batch_is_not_judged() -> None:
    result = evaluate({"english_name": (1, 200)}, {"english_name": 0.2}, max_drop=0.3)
    assert result.degraded == () and result.baseline == {"english_name": 0.005}
    result = evaluate(
        {"route_name": (0, 0)}, {"route_name": 1.0}, max_drop=0.3,
        previous_streaks={"route_name": 1},
    )
    assert result.degraded == () and result.baseline == {"route_name": 1.0}
    assert result.streaks == {"route_name": 1}


def test_baseline_follows_after_consecutive_runs_at_the_new_level() -> None:
    baseline, streaks = {"phone": 0.9}, None
    rules = []
    for _ in range(4):
        result = evaluate(
            {"phone": (40, 100)}, baseline, max_drop=0.3, previous_streaks=streaks,
            rebaseline_runs=3,
        )
        rules.append(_rules(result))
        baseline, streaks = result.baseline, result.streaks
        if result.rebaselined:
            assert result.rebaselined == {"phone": (0.9, 0.4)}
    assert rules == [[("phone", "dropped")], [("phone", "dropped")], [], []]
    assert baseline == {"phone": 0.4} and streaks == {}
    result = evaluate(
        {"phone": (90, 100)}, {"phone": 0.9}, max_drop=0.3, previous_streaks={"phone": 2}
    )
    assert result.degraded == () and result.streaks == {}


def test_all_null_never_rebaselines_but_can_be_acknowledged() -> None:
    streaks = None
    for _ in range(5):
        result = evaluate(
            {"route_name": (0, 215)}, {"route_name": 1.0}, max_drop=0.3,
            previous_streaks=streaks, rebaseline_runs=2,
        )
        assert _rules(result) == [("route_name", "all_null")]
        streaks = result.streaks
    result = evaluate(
        {"route_name": (0, 215)}, {"route_name": 1.0}, max_drop=0.3,
        acknowledged=frozenset({"route_name"}),
    )
    assert result.degraded == () and result.acknowledged == ("route_name",)
    assert result.baseline == {"route_name": 1.0}


def test_thresholds_are_configurable() -> None:
    result = evaluate(
        {"a": (5, 100)}, {"a": 0.3}, max_drop=1.0, populated_ratio=0.25, collapsed_ratio=0.05
    )
    assert _rules(result) == [("a", "collapsed")]


def test_corrupt_previous_state_counts_as_no_history() -> None:
    result = evaluate(
        {"a": (40, 100), "b": (40, 100)},
        {"a": "0.9", "b": float("nan"), 3: 0.5},
        max_drop=0.3,
        previous_streaks={"a": -1, "b": True},
    )
    assert result.degraded == () and result.baseline == {"a": 0.4, "b": 0.4}
    assert evaluate({"a": (1, 2)}, ["not", "mapping"], max_drop=0.3).degraded == ()


@pytest.mark.parametrize(
    ("counts", "kwargs"),
    [
        ({"a": (3, 2)}, {}),
        ({"a": (-1, 2)}, {}),
        ({"a": (1.0, 2)}, {}),
        ({"a": 3}, {}),
        ({"": (1, 2)}, {}),
        ({"a": (1, 2)}, {"max_drop": 1.5}),
        ({"a": (1, 2)}, {"max_drop": True}),
        ({"a": (1, 2)}, {"rebaseline_runs": 0}),
        ({"a": (1, 2)}, {"acknowledged": "a"}),
    ],
)
def test_rejects_bad_input(counts, kwargs) -> None:
    with pytest.raises(ValueError):
        evaluate(counts, None, **({"max_drop": 0.3} | kwargs))


def test_acknowledged_fields_parses_source_prefix() -> None:
    csv = "krex_rest_area:phone, krex_rest_area_fuel:, other:x , krex_rest_area:fax"
    assert acknowledged_fields(csv, "krex_rest_area") == frozenset({"phone", "fax"})
    assert acknowledged_fields(csv, "krex_rest_area_fuel") == frozenset()
    assert acknowledged_fields("", "x") == frozenset()


def test_measure_rows_counts_conditional_denominators() -> None:
    rows = [
        {"route": "경부선", "has_lpg": True, "lpg_price": 1000},
        {"route": None, "has_lpg": True, "lpg_price": None},
        {"route": "중부선", "has_lpg": False, "lpg_price": None},
        {"has_lpg": "yes", "lpg_price": 900},
    ]
    counts = measure_rows(rows, ["route"], conditional={"lpg_price": "has_lpg"}, label="fuel")
    assert counts == {"fuel.route": (2, 4), "fuel.lpg_price": (1, 2)}
    with pytest.raises(ValueError):
        measure_rows(rows, "route")


def test_report_json_has_only_counts_and_requires_aware_time() -> None:
    counts = {"route": (0, 10), "lat": (10, 10)}
    report = CompletenessReport("krex", counts, evaluate(counts, None, max_drop=0.3), 7)
    assert report.status == "degraded"
    assert report.summary() == {
        "field_completeness_status": "degraded",
        "field_completeness_degraded": ["route:all_null"],
    }
    data = report.as_json(checked_at=datetime(2026, 12, 2, tzinfo=UTC))
    assert data["fields"]["route"] == {"populated": 0, "total": 10, "ratio": 0.0}
    assert data["baseline"] == {"lat": 1.0} and data["baseline_run_id"] == 7
    assert data["checked_at"] == "2026-12-02T00:00:00+00:00"
    with pytest.raises(ValueError):
        report.as_json(checked_at=datetime(2026, 12, 2))
