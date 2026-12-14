# SPDX-License-Identifier: GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# SPDX-FileCopyrightText: 2026 kor-travel-concierge contributors
# Origin: kor-travel-geo@bd558ad3 kor-travel-geo-dagster/src/kortravelgeo_dagster/recovery.py
# Derived-From: kor-travel-concierge@857a7704 backend/ktc/dagster/definitions.py
# Derived-From: schedule_eligible, active
# Modified: 2026-12-14 — 활성 실행 판정과 조회 실패 시 발화 보류를 통합했다.
"""예약과 센서에서 같은 작업의 활성 실행을 확인한다."""

from collections.abc import Callable
from typing import Any

from .dagster import has_active_run
from .deadline import call_with_deadline


def active_or_unknown(
    context: Any,
    *,
    job_name: str,
    project: str,
    location_name: Callable[[], str],
    timeout_seconds: float,
    on_unknown: Callable[[str], None],
) -> bool:
    """활성 실행이 없다고 확인한 경우에만 False를 반환한다.

    인스턴스와 위치 조회도 시간 제한에 포함한다. 저장소 오류의 본문은 전달하지 않는다.
    """
    try:
        return call_with_deadline(
            lambda: has_active_run(
                context.instance,
                job_name=job_name,
                project=project,
                location_name=location_name(),
            ),
            timeout_seconds=timeout_seconds,
        )
    except Exception as exc:
        on_unknown(type(exc).__name__)
        return True
