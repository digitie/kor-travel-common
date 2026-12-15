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
