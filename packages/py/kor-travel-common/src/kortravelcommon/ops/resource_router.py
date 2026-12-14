# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Original implementation for kor-travel-common.
"""공용 운영 자원 API. 앱의 인증 의존성과 고정 대상 조회기를 연결한다."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Set
from http import HTTPStatus
from time import monotonic
from typing import Literal

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse

from .live import Principal
from .models import OpsEnvelope, OpsMeta, OpsProblem, OpsResources
from .resource_reader import ResourceReader


def can_read_resources(scopes: Set[str]) -> bool:
    """화면 제공 여부와 실제 조회를 같은 권한으로 제한한다."""
    return {"ops:read", "ops:metrics"}.issubset(scopes)


def build_resource_router(
    reader: ResourceReader | Callable[[Request], ResourceReader],
    *,
    authenticate: Callable[..., Principal | Awaitable[Principal]],
    request_id: Callable[[Request], str],
    denied_status: Literal[403, 404] = 403,
    reject_query: bool = True,
) -> APIRouter:
    """앱별 운영 경로 아래에 붙인다. 고객 입력으로 수집 대상이나 질의를 바꾸지 않는다."""
    router = APIRouter()
    errors = {
        403: "SCOPE_DENIED",
        404: "RESOURCE_NOT_FOUND",
        422: "INVALID_QUERY",
        503: "RESOURCES_TIMEOUT",
    }

    @router.get(
        "/resources",
        response_model=OpsEnvelope[OpsResources],
        responses={
            s: {"model": OpsProblem, "content": {"application/problem+json": {}}}
            for s in (denied_status, 422, 503)
        },
        summary="호스트·컨테이너·Dagster·데이터베이스 자원 상태",
    )
    async def resources(
        request: Request,
        response: Response,
        principal: Principal = Depends(authenticate),  # noqa: B008
    ) -> OpsEnvelope[OpsResources] | JSONResponse:
        started = monotonic()
        rid = request_id(request)
        response.headers["Cache-Control"] = "no-store"

        def problem(status: int) -> JSONResponse:
            body = OpsProblem(
                title=HTTPStatus(status).phrase,
                status=status,
                request_id=rid,
                code=errors[status],
            )
            return JSONResponse(
                body.model_dump(mode="json", exclude_none=True),
                status_code=status,
                media_type="application/problem+json",
                headers={"Cache-Control": "no-store"},
            )

        if not can_read_resources(principal.scopes):
            return problem(denied_status)
        if reject_query and request.url.query:
            return problem(422)
        try:
            source = reader(request) if callable(reader) else reader
            data, sources, generated_at = await source.read()
        except TimeoutError:
            return problem(503)
        return OpsEnvelope(
            data=data,
            meta=OpsMeta(
                request_id=rid,
                duration_ms=int((monotonic() - started) * 1000),
                generated_at=generated_at,
                sources=sources,
            ),
        )

    return router
