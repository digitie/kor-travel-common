# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Original implementation for kor-travel-common.
"""공용 운영 읽기 router(parity §3.5, 설계 §4.1).

앱이 reader를 준 경로만 등록한다. router가 경로·envelope(`meta.request_id`·`duration_ms`·
`generated_at`·`page`·`sources`·`live_cursor`·`ledger_id`)·`Cache-Control: no-store`·problem+json을
맞추고, 조회 몸체(Dagster GraphQL·앱 DB)는 앱 reader가 쥔다. 권한은 `authenticate` 의존성과 reader가
판정한다(reader는 `OpsReadError(403|404, code)`를 던진다).

목록 경로는 `page_size`(1~200, 기본 50)·`cursor`(2048자 이하)를 검사해 넘긴다.
cursor 해석은 reader가
`ops.cursor.CursorCodec`으로 하고 위조는 `CursorTampered`를 던지면 422 `CURSOR_TAMPERED`가 된다.
앱 필터(상태·기간·차원 등)는 `OpsReadQuery.query`(원문 multi-value)로 받아 reader가 검사한다.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from http import HTTPStatus
from time import monotonic
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .cursor import CursorTampered
from .models import (
    OpsCollectionDetail,
    OpsCollectionList,
    OpsCollectionLive,
    OpsCollectionPreview,
    OpsCollectionTimeline,
    OpsDagsterCatalog,
    OpsDatasetDetail,
    OpsDatasetList,
    OpsDependencyStatus,
    OpsEnvelope,
    OpsFailureList,
    OpsFailureSignature,
    OpsJobDetail,
    OpsOverviewData,
    OpsProblem,
    OpsRunDetail,
    OpsRunEvent,
    OpsRunListItem,
    OpsScheduleList,
    OpsSourceStatus,
    OpsStallEstimate,
    OpsStatusPanelList,
    OpsWorkItemDetail,
    OpsWorkItemEvents,
    OpsWorkItemList,
    to_kst_iso,
)

__all__ = [
    "OpsReadError",
    "OpsReadQuery",
    "OpsReadResult",
    "OpsReaders",
    "build_ops_read_router",
]


class OpsRunList(BaseModel):
    """`GET {ops}/dagster/runs`의 `data`."""

    items: list[OpsRunListItem]


class OpsRunEventList(BaseModel):
    """`GET {ops}/dagster/runs/{run_id}/events`의 `data`."""

    items: list[OpsRunEvent]


class OpsDependencyList(BaseModel):
    """`GET {ops}/dependencies`의 `data`."""

    items: list[OpsDependencyStatus]


class OpsReadError(Exception):
    """reader가 던지는 problem. `status`는 403·404·409·422·503."""

    def __init__(self, status: int, code: str) -> None:
        if status not in (403, 404, 409, 422, 503):
            raise ValueError("읽기 오류 상태는 403·404·409·422·503이다.")
        super().__init__(code)
        self.status = status
        self.code = code


@dataclass(frozen=True)
class OpsReadQuery:
    """reader 입력. `path`는 경로 변수, `query`는 질의 문자열 원문(키 → 값 목록)."""

    principal: Any
    path: Mapping[str, str]
    query: Mapping[str, list[str]]
    page_size: int | None = None
    cursor: str | None = None


@dataclass(frozen=True)
class OpsReadResult:
    """reader 출력. `data`는 그 경로의 계약 모델 인스턴스여야 한다."""

    data: BaseModel
    next_cursor: str | None = None
    sources: list[OpsSourceStatus] | None = None
    live_cursor: str | None = None
    ledger_id: str | None = None
    generated_at: datetime | None = None


Reader = Callable[[OpsReadQuery], Awaitable[OpsReadResult]]


@dataclass(frozen=True)
class OpsReaders:
    """경로별 reader. None인 경로는 등록하지 않는다(설계 §4.1 — 미제공 capability는 404)."""

    overview: Reader | None = None
    catalog: Reader | None = None
    job: Reader | None = None
    runs: Reader | None = None
    run: Reader | None = None
    run_events: Reader | None = None
    run_stall: Reader | None = None
    schedules: Reader | None = None
    failures: Reader | None = None
    failure: Reader | None = None
    datasets: Reader | None = None
    dataset: Reader | None = None
    work_items: Reader | None = None
    work_item: Reader | None = None
    work_item_events: Reader | None = None
    panels: Reader | None = None
    dependencies: Reader | None = None
    collections: Reader | None = None
    collection_timeline: Reader | None = None
    collection_live: Reader | None = None
    collection: Reader | None = None
    collection_preview: Reader | None = None


# (reader 이름, 경로, 응답 모델, 목록 여부, 요약)
_ROUTES: tuple[tuple[str, str, type[BaseModel], bool, str], ...] = (
    ("overview", "/overview", OpsOverviewData, False, "운영 개요"),
    ("catalog", "/dagster/catalog", OpsDagsterCatalog, False, "Dagster 카탈로그"),
    ("job", "/dagster/jobs/{job_key}", OpsJobDetail, False, "job 상세"),
    ("runs", "/dagster/runs", OpsRunList, True, "실행 목록"),
    ("run", "/dagster/runs/{run_id}", OpsRunDetail, False, "실행 상세"),
    ("run_events", "/dagster/runs/{run_id}/events", OpsRunEventList, True, "실행 이벤트"),
    ("run_stall", "/dagster/runs/{run_id}/stall", OpsStallEstimate, False, "정체 추정"),
    ("schedules", "/dagster/schedules", OpsScheduleList, False, "스케줄·센서"),
    ("failures", "/failures", OpsFailureList, True, "실패 서명 목록"),
    ("failure", "/failures/{signature}", OpsFailureSignature, False, "실패 서명 상세"),
    ("datasets", "/datasets", OpsDatasetList, False, "데이터셋 신선도"),
    ("dataset", "/datasets/{dataset_key}", OpsDatasetDetail, False, "데이터셋 상세"),
    ("work_items", "/work-items", OpsWorkItemList, True, "작업 목록"),
    ("work_item", "/work-items/{kind}/{item_id}", OpsWorkItemDetail, False, "작업 상세"),
    ("work_item_events", "/work-items/{kind}/{item_id}/events", OpsWorkItemEvents, True,
     "작업 이벤트"),
    ("panels", "/panels", OpsStatusPanelList, False, "앱 상태 패널"),
    ("dependencies", "/dependencies", OpsDependencyList, False, "의존 서비스 상태"),
    ("collections", "/collections", OpsCollectionList, False, "수집 목록"),
    # 고정 경로를 일정 이름 경로보다 먼저 등록한다.
    ("collection_timeline", "/collections/timeline", OpsCollectionTimeline, False, "하루 시간표"),
    ("collection_live", "/collections/live", OpsCollectionLive, False, "지금 도는 수집"),
    ("collection", "/collections/{schedule}", OpsCollectionDetail, False, "수집 상세"),
    ("collection_preview", "/collections/{schedule}/preview", OpsCollectionPreview, False,
     "주기를 바꾸기 전 확인"),
)

# 거절, 404, 422 말고 그 경로가 더 돌려주는 상태. 수집 화면은 DB나 Dagster가 답하지 않으면 503이다.
_MORE_STATUSES: Mapping[str, tuple[int, ...]] = {
    "collections": (503,),
    "collection_timeline": (503,),
    "collection_live": (503,),
    "collection": (503,),
    "collection_preview": (409, 503),
}

_PATH_LIMIT = 256
_CURSOR_LIMIT = 2048
_ERRORS = {403: "SCOPE_DENIED", 404: "NOT_FOUND", 422: "INVALID_QUERY"}


def build_ops_read_router(
    readers: OpsReaders,
    *,
    authenticate: Callable[..., Any],
    request_id: Callable[[Request], str],
    denied_status: int = 403,
) -> APIRouter:
    """`{ops}` 접두 아래에 붙인다. 등록한 경로만 OpenAPI에 나타난다."""
    if denied_status not in (403, 404):
        raise ValueError("denied_status는 403·404다.")
    router = APIRouter()

    def problem(rid: str, status: int, code: str) -> JSONResponse:
        body = OpsProblem(title=HTTPStatus(status).phrase, status=status, request_id=rid, code=code)
        return JSONResponse(
            body.model_dump(mode="json", exclude_none=True), status_code=status,
            media_type="application/problem+json", headers={"Cache-Control": "no-store"},
        )

    def register(name: str, path: str, model: type[BaseModel], listing: bool, summary: str) -> None:
        reader: Reader | None = getattr(readers, name)
        if reader is None:
            return

        async def endpoint(
            request: Request, principal: Any = Depends(authenticate),  # noqa: B008
        ) -> JSONResponse:
            started = monotonic()
            rid = request_id(request)
            if principal is None:
                return problem(rid, denied_status, _ERRORS[denied_status])
            params = dict(request.path_params)
            if any(not value or len(value) > _PATH_LIMIT for value in params.values()):
                return problem(rid, 422, "INVALID_QUERY")
            query: dict[str, list[str]] = {}
            for key, value in request.query_params.multi_items():
                query.setdefault(key, []).append(value)
            page_size: int | None = None
            cursor: str | None = None
            if listing:
                sizes = query.pop("page_size", ["50"])
                cursors = query.pop("cursor", [])
                try:
                    if len(sizes) != 1:
                        raise ValueError
                    page_size = int(sizes[0])
                except ValueError:
                    return problem(rid, 422, "INVALID_QUERY")
                if not 1 <= page_size <= 200 or len(cursors) > 1:
                    return problem(rid, 422, "INVALID_QUERY")
                cursor = cursors[0] if cursors else None
                if cursor is not None and not 0 < len(cursor) <= _CURSOR_LIMIT:
                    return problem(rid, 422, CursorTampered.code)
            try:
                result = await reader(OpsReadQuery(
                    principal=principal, path=params, query=query, page_size=page_size,
                    cursor=cursor,
                ))
            except CursorTampered:
                return problem(rid, 422, CursorTampered.code)
            except OpsReadError as exc:
                if exc.status == 403 or (exc.status == 404 and denied_status == 404):
                    # 숨김(404)일 때는 거절과 없음을 같은 코드로 — 존재를 알리지 않는다.
                    return problem(rid, denied_status, _ERRORS[denied_status])
                return problem(rid, exc.status, exc.code)
            if not isinstance(result.data, model):
                raise TypeError(f"{name} reader는 {model.__name__}을 돌려줘야 한다.")
            meta: dict[str, Any] = {
                "request_id": rid,
                "duration_ms": int((monotonic() - started) * 1000),
                "generated_at": to_kst_iso(result.generated_at or datetime.now(UTC)),
            }
            if listing:
                meta["page"] = {"page_size": page_size, "next_cursor": result.next_cursor}
            if result.sources is not None:
                meta["sources"] = [s.model_dump(mode="json") for s in result.sources]
            if result.live_cursor is not None:
                meta["live_cursor"] = result.live_cursor
                meta["ledger_id"] = result.ledger_id
            return JSONResponse(
                {"data": result.data.model_dump(mode="json"), "meta": meta},
                headers={"Cache-Control": "no-store"},
            )

        endpoint.__name__ = f"ops_read_{name}"
        router.add_api_route(
            path, endpoint, methods=["GET"], response_model=OpsEnvelope[model],  # type: ignore[valid-type]
            summary=summary,
            responses={
                s: {"model": OpsProblem, "content": {"application/problem+json": {}}}
                for s in (denied_status, 404, 422, *_MORE_STATUSES.get(name, ()))
            },
        )

    for route in _ROUTES:
        register(*route)
    return router
