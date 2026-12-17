# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""실행 조회는 위치 태그가 아니라 원본 저장소와 요청 ID를 대조한다."""

from types import MappingProxyType

import pytest

from kortravelcommon.dagster_run_scope import matches_run

ORIGIN = {"repositoryLocationName": "home", "repositoryName": "repo"}
NODE = {"runId": "r1", "repositoryOrigin": ORIGIN}
SCOPE = {"location": "home", "repository": "repo"}


def test_list_and_single_run_match_exactly() -> None:
    node = MappingProxyType(NODE | {"repositoryOrigin": MappingProxyType(ORIGIN)})
    assert matches_run(node, **SCOPE)
    assert matches_run(node, **SCOPE, expected_run_id="r1")
    assert not matches_run(node, **SCOPE, expected_run_id="R1")
    assert not matches_run(node, **SCOPE, expected_run_id=" r1")
    assert not matches_run(node, location="Home", repository="repo")
    assert not matches_run(node, location="home", repository="repo ")


@pytest.mark.parametrize("bad", [None, 1, False, [], {}, "", " \t"])
def test_invalid_nodes_or_configuration_never_match(bad) -> None:
    assert not matches_run(bad, **SCOPE)
    assert not matches_run(NODE | {"runId": bad}, **SCOPE)
    assert not matches_run(NODE | {"repositoryOrigin": bad}, **SCOPE)
    for field, setting in (
        ("repositoryName", "repository"), ("repositoryLocationName", "location")
    ):
        node = NODE | {"repositoryOrigin": ORIGIN | {field: bad}}
        assert not matches_run(node, **SCOPE)
        assert not matches_run(node, **(SCOPE | {setting: bad}))
    if bad is not None:
        assert not matches_run(NODE, **SCOPE, expected_run_id=bad)


@pytest.mark.parametrize("origin", [
    {}, {"repositoryName": "repo"}, {"repositoryLocationName": "home"},
    ORIGIN | {"repositoryName": "other"}, ORIGIN | {"repositoryLocationName": "other"},
])
def test_tags_do_not_replace_or_override_origin(origin) -> None:
    node = NODE | {
        "repositoryOrigin": origin,
        "tags": [{"key": "dagster/code_location", "value": "home"}],
    }
    assert not matches_run(node, **SCOPE, expected_run_id="r1")


# --- 인스턴스 전역 run 조회 범위 -------------------------------------------------

from datetime import UTC, datetime, timedelta, timezone  # noqa: E402

from dagster import DagsterRunStatus  # noqa: E402

from kortravelcommon.dagster_run_scope import (  # noqa: E402
    CODE_LOCATION_RUN_TAG,
    CodeLocationMismatch,
    code_location_runs_filter,
    owned_runs_filter,
    require_code_location,
)


def test_code_location_tag_matches_dagster() -> None:
    from dagster._core.storage.tags import CODE_LOCATION_TAG

    assert CODE_LOCATION_RUN_TAG == CODE_LOCATION_TAG


def test_code_location_filter_ands_caller_tags() -> None:
    after = datetime(2026, 12, 1, tzinfo=UTC)
    flt = code_location_runs_filter(
        "map.defs", job_name="load", statuses=[DagsterRunStatus.STARTED],
        tags={"kor_travel_map.kind": "x"}, updated_after=after, created_after=after,
    )
    assert flt.tags == {"kor_travel_map.kind": "x", CODE_LOCATION_RUN_TAG: "map.defs"}
    assert flt.job_name == "load" and flt.statuses == [DagsterRunStatus.STARTED]
    assert flt.updated_after == after and flt.created_after == after
    with pytest.raises(ValueError):
        code_location_runs_filter("map.defs", tags={CODE_LOCATION_RUN_TAG: "other"})
    for bad in (datetime(2026, 12, 1), datetime(2026, 12, 1, tzinfo=timezone(timedelta(hours=9)))):
        with pytest.raises(ValueError):
            code_location_runs_filter("map.defs", updated_after=bad)
        with pytest.raises(ValueError):
            code_location_runs_filter("map.defs", created_after=bad)
    for bad in ("", " map", None):
        with pytest.raises(ValueError):
            code_location_runs_filter(bad)
    with pytest.raises(ValueError):
        code_location_runs_filter("map.defs", statuses="STARTED")
    with pytest.raises(ValueError):
        code_location_runs_filter("map.defs", statuses=[])
    one = (s for s in [DagsterRunStatus.SUCCESS])
    assert code_location_runs_filter("map.defs", statuses=one).statuses == [
        DagsterRunStatus.SUCCESS
    ]


def test_owned_filter_requires_prefixed_tags() -> None:
    flt = owned_runs_filter("kor_travel_map.", tags={"kor_travel_map.kind": "load"})
    assert flt.tags == {"kor_travel_map.kind": "load"}
    for prefix, tags in (
        ("kor_travel_map.", {}),
        ("kor_travel_map.", {"kor_travel_map.kind": "x", "dagster/x": "y"}),
        ("kor_travel_map.", {"kor_travel_map.": "x"}),
        ("kor_travel_map", {"kor_travel_map.kind": "x"}),
        ("dagster/", {"dagster/x": "y"}),
        ("", {"x": "y"}),
    ):
        with pytest.raises(ValueError):
            owned_runs_filter(prefix, tags=tags)


def test_require_code_location() -> None:
    require_code_location("map.defs", None)
    require_code_location("map.defs", "map.defs")
    with pytest.raises(CodeLocationMismatch):
        require_code_location("map.defs", "weather.defs")
    with pytest.raises(ValueError):
        require_code_location("", None)
