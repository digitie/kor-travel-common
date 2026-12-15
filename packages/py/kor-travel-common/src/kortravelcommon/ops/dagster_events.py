# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""운영 REST 로그의 서버 페이지 진행과 정규화된 이벤트 조건."""

from collections.abc import Collection


class EventCursorError(ValueError):
    """상위 서버가 페이지 진행을 보장할 수 없는 응답을 보냈다."""


def next_event_cursor(*, after: str | None, has_more: object, cursor: object) -> str | None:
    """필터에 통과한 행 수와 무관하게 원본 페이지의 다음 위치를 확인한다."""
    if has_more is False:
        return None
    if has_more is not True or not isinstance(cursor, str) or not cursor.strip() or cursor == after:
        raise EventCursorError("RUN_EVENTS_CURSOR_UNAVAILABLE")
    return cursor


def matches_event(
    *,
    level: str,
    allowed_levels: Collection[str],
    step: object,
    steps: Collection[str],
    errors_only: bool = False,
    failed: bool = False,
) -> bool:
    """등급·단계의 교집합 안에서만 실패 이벤트를 추가로 허용한다."""
    if isinstance(allowed_levels, (str, bytes)) or isinstance(steps, (str, bytes)):
        raise TypeError("expected a collection of exact names")
    if level not in allowed_levels:
        return False
    if steps and (not isinstance(step, str) or step not in steps):
        return False
    return not errors_only or failed or level in ("ERROR", "CRITICAL")
