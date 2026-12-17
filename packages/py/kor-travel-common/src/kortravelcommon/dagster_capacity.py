# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-weather@b54d0535 packages/kor-travel-weather-dagster/src/kortravelweather_dagster/capacity.py
# 원천 경로를 정확히 보존하는 출처 주석은 한 줄 길이 예외다.
# ruff: noqa: E501
# Modified: 2026-12-17 — tag·예약 job을 주입받고 dagster.yaml 상한 조각과 불변식 검사를 더했다.
"""공용 run 큐에서 location 슬롯 하나 이상을 짧고 지연에 민감한 job 몫으로 비워 둔다.

공용 instance의 location 상한을 batch run이 다 쥐면 몇 초짜리 job(5분 특보 등)도 큐에서
수 분을 기다린다(2026-12-03 Weather odroid: 특보 run 생성→시작 p50 145초, 그중 절반은 location
상한 3을 batch가 다 쥔 때). 예약 job을 뺀 모든 job에 ``<tag>=batch``를 달고, instance의
``tag_concurrency_limits``가 batch를 location 상한보다 작게 묶으면 남은 슬롯은 늘 예약 job 몫이다.

- 예약 job은 짧고 지연에 민감한 것만 둔다. 늘리면 예약 슬롯을 나눠 쓴다.
- 남는 위험: 다른 앱이 전역 상한을 채우면 예약 job도 전역 슬롯을 기다린다 — 그때는
  ``dagster/priority``에 기댄다.
- Dagster를 import하지 않는다. tag dict와 dagster.yaml 조각만 만든다.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

BATCH = "batch"


def _name(value: object, what: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"{what}은 앞뒤 공백 없는 비어 있지 않은 문자열이어야 합니다.")
    return value


@dataclass(frozen=True)
class CapacityClasses:
    """``tag``: 앱 소유 tag key(예: ``kortravelweather/capacity``). ``reserved_jobs``: batch 상한을
    받지 않는 job 이름."""

    tag: str
    reserved_jobs: frozenset[str]

    def __init__(self, tag: str, reserved_jobs: Iterable[str]) -> None:
        if isinstance(reserved_jobs, str):
            raise ValueError("reserved_jobs는 job 이름 목록이어야 합니다.")
        object.__setattr__(self, "tag", _name(tag, "tag"))
        object.__setattr__(
            self, "reserved_jobs", frozenset(_name(job, "job 이름") for job in reserved_jobs)
        )

    def tags(self, job_name: str) -> dict[str, str]:
        """job tag에 병합한다. 예약 job은 빈 dict다."""
        return {} if _name(job_name, "job 이름") in self.reserved_jobs else {self.tag: BATCH}

    def batch_limit(self, limit: int, *, location_limit: int) -> dict[str, object]:
        """instance ``tag_concurrency_limits``에 넣을 항목. batch 상한은 location 상한보다
        작아야 예약 슬롯이 남는다."""
        if (
            type(limit) is not int
            or type(location_limit) is not int
            or not 1 <= limit < location_limit
        ):
            raise ValueError("batch 상한은 1 이상이고 location 상한보다 작아야 합니다.")
        return {"key": self.tag, "value": BATCH, "limit": limit}
