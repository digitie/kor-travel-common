# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-map@b4489a1d7 packages/kor-travel-map-dagster/src/kortravelmap/dagster/run_scope.py
# Derived-From: code_location_runs_filter, owned_runs_filter, require_code_location, CodeLocationMismatch
# 원천 경로를 정확히 보존하는 출처 주석은 한 줄 길이 예외다.
# ruff: noqa: E501
# Modified: 2026-12-17 — 기존 matches_run 옆에 Map filter를 더하고 location·소유 tag 접두사를 인자로 받게 했다.
"""Dagster 조회 결과의 실행 ID와 저장소 출처를 대조하고, 인스턴스 전역 run 조회를 앱 범위로 좁힌다.

공유 Dagster plane에서는 daemon·run storage 하나가 여러 앱의 run을 싣는다.
``instance.get_runs``·``get_run_records``·``get_run_ids``를 filter 없이 부르면 남의 run까지 읽는다 —
reconcile sensor는 남의 run을 watermark로 삼고, coalescing schedule은 남의 active run을 보고 tick을
생략한다. 인스턴스 전역 run 조회는 아래 두 filter 중 하나를 거친다.

- ``code_location_runs_filter``: ``dagster/code_location`` tag로 좁힌다. Dagster는 remote origin이 있는
  run(daemon·sensor·schedule·GraphQL launch)을 만들 때 이 tag에 location 이름을 단다. 배포된
  location 이름이 인자와 같다는 데 기대므로, 평가 context가 location을 알려 주는 곳(sensor)은
  ``require_code_location``으로 대조해 다르면 tick을 실패시킨다(조용히 0건을 읽지 않는다).
- ``owned_runs_filter``: 앱 job이 스스로 다는 접두사 tag(예: ``kor_travel_map.``)로 좁힌다. location
  이름에 기대지 않으므로 location을 모르는 평가 context(schedule)에 쓴다.

두 filter 함수만 Dagster를 import한다(``[dagster]``). ``matches_run``·``matches_run_events``는 core다.
"""

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from typing import Any

#: Dagster ``CODE_LOCATION_TAG``. 공개 이름이 없어 문자열로 두고 시험이 설치본과 대조한다.
CODE_LOCATION_RUN_TAG = "dagster/code_location"
_UTC_OFFSET_ZERO = timedelta(0)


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


class CodeLocationMismatch(RuntimeError):
    """평가 중인 code location이 조회 범위의 location과 다르다."""


def _nonblank(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"{name}는 앞뒤 공백 없는 비어 있지 않은 문자열이어야 합니다.")
    return value


def require_code_location(expected: str, deployed: str | None) -> None:
    """평가 context가 location을 알려 주면(``deployed``) ``expected``와 같은지 본다.

    ``None``(schedule 평가처럼 location을 모름)은 대조하지 않는다.
    """
    _nonblank(expected, "expected")
    if deployed is not None and deployed != expected:
        raise CodeLocationMismatch(
            f"Dagster code location이 run 조회 범위와 다름: deployed={deployed} "
            f"expected={expected}"
        )


def _statuses(statuses: Sequence[Any] | None) -> list[Any] | None:
    """None은 모든 상태다. 빈 목록은 "모든 상태"로 조용히 넓어지므로 거절한다."""
    if statuses is None:
        return None
    if isinstance(statuses, (str, bytes)):
        raise ValueError("statuses는 비어 있지 않은 상태 목록이어야 합니다.")
    items = list(statuses)  # generator도 한 번만 읽는다.
    if not items:
        raise ValueError("statuses는 비어 있지 않은 상태 목록이어야 합니다.")
    return items


def code_location_runs_filter(
    location: str,
    *,
    job_name: str | None = None,
    statuses: Sequence[Any] | None = None,
    tags: Mapping[str, str] | None = None,
    updated_after: datetime | None = None,
    created_after: datetime | None = None,
) -> Any:
    """``location``의 run만 고르는 ``RunsFilter``.

    호출자의 ``tags``와 AND로 합친다. 호출자가 location tag를 직접 넘기면 거부한다(다른 location을
    가리키게 덮어쓰는 길을 남기지 않는다). 시각 인자는 UTC aware여야 한다 — Dagster는 tz를 변환 없이
    떼고 UTC naive 열과 비교한다.
    """
    from dagster import RunsFilter

    _nonblank(location, "location")
    for name, value in (("updated_after", updated_after), ("created_after", created_after)):
        if value is not None and (
            not isinstance(value, datetime) or value.utcoffset() != _UTC_OFFSET_ZERO
        ):
            raise ValueError(f"{name}는 UTC aware datetime이어야 합니다.")
    extra = dict(tags or {})
    if CODE_LOCATION_RUN_TAG in extra:
        raise ValueError(f"{CODE_LOCATION_RUN_TAG}는 code_location_runs_filter가 정합니다.")
    return RunsFilter(
        job_name=job_name,
        statuses=_statuses(statuses),
        tags={**extra, CODE_LOCATION_RUN_TAG: location},
        updated_after=updated_after,
        created_after=created_after,
    )


def owned_runs_filter(
    prefix: str,
    *,
    tags: Mapping[str, str],
    job_name: str | None = None,
    statuses: Sequence[Any] | None = None,
) -> Any:
    """앱 job이 스스로 다는 ``prefix`` 접두사 tag로 좁힌 ``RunsFilter``.

    tag가 하나도 없거나 접두사 밖 key가 섞이면 거부한다 — 그 filter는 다른 앱의 run을 고를 수 있다.
    접두사는 ``.``이나 ``/``로 끝나야 한다(``kor_travel_map``이 ``kor_travel_map_x.``를 덮지 않게).
    """
    from dagster import RunsFilter

    _nonblank(prefix, "prefix")
    if not prefix.endswith((".", "/")) or prefix.startswith("dagster"):
        raise ValueError("prefix는 '.'이나 '/'로 끝나는 앱 소유 접두사여야 합니다.")
    owned = dict(tags)
    if not owned or not all(
        isinstance(key, str) and key.startswith(prefix) and key != prefix for key in owned
    ):
        raise ValueError(f"owned_runs_filter에는 {prefix}* tag만 줍니다.")
    return RunsFilter(job_name=job_name, statuses=_statuses(statuses), tags=owned)
