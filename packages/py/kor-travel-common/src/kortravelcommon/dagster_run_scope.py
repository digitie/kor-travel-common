# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Dagster 조회 결과의 실행 ID와 저장소 출처를 대조한다."""

from collections.abc import Mapping


def matches_run(
    node: object, *, location: str, repository: str, expected_run_id: str | None = None
) -> bool:
    """목록에서만 기대 ID를 생략한다. 태그나 문자열 변환으로 출처를 보충하지 않는다."""
    if not isinstance(node, Mapping):
        return False
    run_id = node.get("runId")
    origin = node.get("repositoryOrigin")
    return (
        isinstance(run_id, str)
        and bool(run_id.strip())
        and (
            expected_run_id is None
            or (isinstance(expected_run_id, str) and run_id == expected_run_id)
        )
        and isinstance(location, str)
        and bool(location.strip())
        and isinstance(repository, str)
        and bool(repository.strip())
        and isinstance(origin, Mapping)
        and origin.get("repositoryLocationName") == location
        and origin.get("repositoryName") == repository
    )


def matches_run_events(events: object, expected_run_id: str) -> bool:
    """페이지 전체의 출처가 확인된 경우에만 해당 실행의 커서를 전진시킨다."""
    return (
        isinstance(expected_run_id, str)
        and bool(expected_run_id.strip())
        and isinstance(events, list)
        and all(isinstance(e, dict) and e.get("runId") == expected_run_id for e in events)
    )
