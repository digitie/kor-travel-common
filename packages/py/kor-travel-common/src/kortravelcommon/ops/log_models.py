# SPDX-License-Identifier: GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-geo@c56b72b80ce766e04e9b63c699413e6873a07588 src/kortravelgeo/api/ops_models.py
# Modified: 2026-12-14 — 로그 목록과 요청 타임라인의 확장 필드를 공용 모델로 분리했다.
"""로그 콘솔 응답 확장. 기본 운영 계약의 스키마는 그대로 둔다."""

from pydantic import BaseModel, ConfigDict, Field

from .models import OpsLogListData, OpsTimelineData


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OpsLogCounts(_Model):
    all: int
    system: int
    run: int
    audit: int
    request: int


class OpsConsoleLogs(OpsLogListData):
    counts: OpsLogCounts | None = Field(default=None, description="검색어가 없을 때만 탭별 건수")
    first_cursor: str | None = Field(
        default=None, description="같은 필터·페이지 크기로 최초 시간 범위의 첫 쪽을 다시 읽는 커서"
    )


class OpsTimelineHttp(_Model):
    method: str
    route: str
    status: int
    duration_ms: int


class OpsConsoleTimeline(OpsTimelineData):
    http: OpsTimelineHttp | None = None
