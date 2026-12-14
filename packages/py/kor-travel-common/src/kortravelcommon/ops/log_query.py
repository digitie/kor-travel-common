# SPDX-License-Identifier: GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-geo@c56b72b80ce766e04e9b63c699413e6873a07588 src/kortravelgeo/api/ops_logs.py
# Modified: 2026-12-14 — 앱별 원천과 가림을 주입하고 조회 한도와 집계 여부를 분리했다.
"""운영 로그 조회와 요청 타임라인. 권한과 원천 선택은 호출 앱이 맡는다."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, get_args

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    ValidationError,
    field_validator,
)
from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import AsyncEngine

from .cursor import CursorCodec, CursorTampered, query_fingerprint
from .log_models import OpsConsoleLogs, OpsConsoleTimeline, OpsLogCounts, OpsTimelineHttp
from .models import LogLevel, LogSource, OpsLogRecord, OpsTimelineItem
from .redaction import redact_text

__all__ = ["LogQuery", "LogQueryEngine", "LogSearchLimitError"]

_PERIODS = (15, 60, 1440)


class LogQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: Literal["all", LogSource] = "all"
    minutes: int = Field(default=60, json_schema_extra={"enum": list(_PERIODS)})
    min_level: LogLevel = "DEBUG"
    q: str = Field(default="", max_length=200, pattern=r"^[^\x00-\x1f\x7f]*$")
    page_size: int = Field(default=9, ge=1, le=200)
    cursor: str | None = None

    @field_validator("minutes")
    @classmethod
    def check_minutes(cls, value: int) -> int:
        if value not in _PERIODS:
            raise ValueError("지원하지 않는 조회 기간입니다.")
        return value


class LogSearchLimitError(Exception):
    """조회 범위가 너무 넓어 검색 결과를 확정할 수 없다."""


class _Anchor(BaseModel):
    model_config = ConfigDict(extra="forbid")
    anchor: AwareDatetime


class _Key(_Anchor):
    at: AwareDatetime
    log_id: str = Field(min_length=1, max_length=256)


_CURSOR = TypeAdapter(_Key | _Anchor)


def _matches(item: OpsLogRecord, q: str) -> bool:
    return any(
        q in (s or "").lower()
        for s in (item.message, item.event, item.logger, item.request_id, item.run_id)
    )


# 탭별 집계와 페이지가 같은 스냅샷을 사용한다. 원천·커서는 페이지에만 적용한다.
_FILTERED = """
SELECT * FROM ({rows}) AS records WHERE at >= :start AND at <= :anchor AND level IN :levels
"""
_PAGE = "SELECT * FROM filtered WHERE {seek} ORDER BY at DESC, log_id DESC LIMIT :limit"
_WITH_TOTALS = """
WITH filtered AS NOT MATERIALIZED ({filtered}), totals AS (
    SELECT count(*) FILTER (WHERE source = 'system') AS system,
           count(*) FILTER (WHERE source = 'run') AS run,
           count(*) FILTER (WHERE source = 'request') AS request,
           count(*) FILTER (WHERE source = 'audit') AS audit
    FROM filtered
), page AS ({page})
SELECT totals.*, page.* FROM totals LEFT JOIN page ON true ORDER BY at DESC, log_id DESC
"""


@dataclass(frozen=True, kw_only=True)
class LogQueryEngine:
    """앱이 소유한 고정 SELECT 두 개를 받아 조회한다. 요청값은 SQL에 넣지 않는다.

    rows_sql은 log_id, at, source, level, logger, event, message, request_id, run_id를
    반환한다. (at, log_id)는 유일해야 한다. 식별자는 공개 가능한 값만 사용한다.
    timeline_sql은 :rid로 제한한 at, kind, ref, level, summary와 요청의 method, route,
    status, duration_ms를 반환한다. 해당하지 않는 열은 NULL로 채운다.
    """

    rows_sql: str
    timeline_sql: str
    redact_extra: Callable[[str], str] | None = None
    search_window: int = 10_000
    timeline_limit: int = 500
    include_totals: bool = True
    logs_model: type[OpsConsoleLogs] = OpsConsoleLogs
    timeline_model: type[OpsConsoleTimeline] = OpsConsoleTimeline

    def __post_init__(self) -> None:
        if self.search_window < 1 or self.timeline_limit < 1:
            raise ValueError("조회 한도는 양수여야 합니다.")

    def _safe(self, value: str) -> str:
        masked = redact_text(value)
        return self.redact_extra(masked) if self.redact_extra is not None else masked

    def _record(self, row: Any, app: str) -> OpsLogRecord:
        return OpsLogRecord(
            log_id=row.log_id,
            at=row.at,
            source=row.source,
            level=row.level,
            app=app,
            logger=self._safe(row.logger) if row.logger is not None else None,
            event=self._safe(row.event) if row.event else None,
            message=self._safe(row.message),
            request_id=row.request_id,
            run_id=row.run_id,
        )

    async def read_logs(
        self,
        engine: AsyncEngine,
        app: str,
        codec: CursorCodec,
        query: LogQuery,
    ) -> tuple[OpsConsoleLogs, dict[str, Any]]:
        fp = query_fingerprint("at_log_id_desc", query.model_dump(exclude={"cursor"}))
        position = _Anchor(anchor=datetime.now(UTC))
        if query.cursor is not None:
            try:
                position = _CURSOR.validate_python(
                    codec.decode(query.cursor, kind="ops.logs", fingerprint=fp)
                )
            except ValidationError as exc:
                raise CursorTampered("잘못된 로그 위치") from exc
        anchor = position.anchor
        first_cursor = codec.encode(
            kind="ops.logs", fingerprint=fp, key=_Anchor(anchor=anchor).model_dump(mode="json")
        )

        limit = query.page_size + 1
        levels = get_args(LogLevel)
        params: dict[str, Any] = {
            "start": anchor - timedelta(minutes=query.minutes),
            "anchor": anchor,
            "limit": limit,
            "levels": levels[levels.index(query.min_level) :],
        }
        seek = "true"
        if query.source != "all":
            seek += " AND source = :source"
            params["source"] = query.source
        if isinstance(position, _Key):
            seek += " AND (at, log_id) < (:at, :log_id)"
            params.update(at=position.at, log_id=position.log_id)
        q = query.q.strip().lower()
        filtered = _FILTERED.format(rows=self.rows_sql)
        page = _PAGE.format(seek=seek)
        totals = self.include_totals and not q
        if totals:
            statement = _WITH_TOTALS.format(filtered=filtered, page=page)
        else:
            statement = f"WITH filtered AS ({filtered}) {page}"
        sql = text(statement).bindparams(bindparam("levels", expanding=True))
        meta: dict[str, Any] = {"page_size": query.page_size, "next_cursor": None}
        data = self.logs_model(items=[], first_cursor=first_cursor)
        async with engine.connect() as conn:
            if not q:
                rows = (await conn.execute(sql, params)).all()
                if totals:
                    counts = {key: rows[0]._mapping[key] for key in get_args(LogSource)}
                    counts["all"] = sum(counts.values())
                    meta["total"] = counts[query.source]
                    data.counts = OpsLogCounts(**counts)
                data.items = [self._record(row, app) for row in rows if row.log_id is not None]
            else:
                # 가리기 전 검색으로는 치환된 표시값을 찾을 수 없다. 검색어와 무관하게
                # 같은 범위를 읽고, 가린 값만으로 다음 쪽의 존재까지 판정한다.
                params["limit"] = self.search_window + 1
                async with conn.stream(sql, params) as result:
                    scanned = 0
                    async for row in result:
                        scanned += 1
                        if scanned > self.search_window:
                            raise LogSearchLimitError
                        item = self._record(row, app)
                        if _matches(item, q):
                            data.items.append(item)
                            if len(data.items) == limit:
                                break
        if len(data.items) > query.page_size:
            data.items.pop()
            last = data.items[-1]
            key = _Key(anchor=anchor, at=last.at, log_id=last.log_id)
            meta["next_cursor"] = codec.encode(
                kind="ops.logs", fingerprint=fp, key=key.model_dump(mode="json")
            )
        return data, meta

    async def read_timeline(
        self,
        engine: AsyncEngine,
        app: str,
        request_id: str,
    ) -> tuple[OpsConsoleTimeline, bool]:
        sql = text(f"{self.timeline_sql} ORDER BY at, kind, ref LIMIT :limit")
        async with engine.connect() as conn:
            rows = (
                await conn.execute(sql, {"rid": request_id, "limit": self.timeline_limit + 1})
            ).all()
        truncated = len(rows) > self.timeline_limit
        requests = [row for row in rows if row.kind == "request"]
        http = None
        if len(requests) == 1 and not truncated:
            r = requests[0]
            http = OpsTimelineHttp(
                method=self._safe(r.method),
                route=self._safe(r.route),
                status=r.status,
                duration_ms=r.duration_ms,
            )
        items = [
            OpsTimelineItem(
                at=r.at,
                app=app,
                kind=r.kind,
                ref=request_id if r.kind == "request" else r.ref,
                summary=self._safe(r.summary),
                level=r.level,
            )
            for r in rows[: self.timeline_limit]
        ]
        return self.timeline_model(request_id=request_id, items=items, http=http), truncated
