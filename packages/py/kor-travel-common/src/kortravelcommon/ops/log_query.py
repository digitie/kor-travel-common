# SPDX-License-Identifier: GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-geo@c56b72b80ce766e04e9b63c699413e6873a07588 src/kortravelgeo/api/ops_logs.py
# Modified: 2026-12-14 — 원천·가림 주입, 검색 한도·이력·키셋과 타임라인 병합을 지원한다.
"""운영 로그 조회와 요청 타임라인. 권한과 원천 선택은 호출 앱이 맡는다."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable, Iterable, Mapping
from contextlib import AbstractAsyncContextManager, nullcontext
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from operator import attrgetter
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
from sqlalchemy import Row, Select, bindparam, text, tuple_
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, AsyncSession

from .cursor import CursorCodec, CursorTampered, query_fingerprint
from .log_models import OpsConsoleLogs, OpsConsoleTimeline, OpsLogCounts, OpsTimelineHttp
from .models import LogLevel, LogSource, OpsLogRecord, OpsSourceStatus, OpsTimelineItem
from .redaction import redact_text

__all__ = [
    "LogHistoryQuery",
    "LogQuery",
    "LogQueryEngine",
    "LogReadStatus",
    "LogSearchLimitError",
    "log_keyset",
    "merge_timeline",
    "read_log_rows",
    "scan_log_rows",
    "timeline_source",
]


def log_keyset(
    stmt: Select[Any], at_col: Any, id_col: Any, after: tuple[datetime, str | int] | None
) -> Select[Any]:
    """앱이 필터링한 SQLAlchemy 문장에 최신순 경계만 적용한다."""
    if after is not None:
        stmt = stmt.where(tuple_(at_col, id_col) < after)
    return stmt.order_by(at_col.desc(), id_col.desc())


async def read_log_rows(
    session: AsyncSession | AsyncConnection,
    select_sql: str,
    params: Mapping[str, Any],
    *,
    at_column: str,
    key_column: str,
    after: tuple[datetime, str] | None,
    page_size: int,
) -> tuple[list[Row[Any]], bool]:
    """WHERE가 있는 고정 SELECT에서 한 쪽과 다음 행의 존재를 읽는다.

    SQL과 두 정렬 식은 서버 상수만 허용한다. 필터는 params로 바인딩하며
    after_at·after_key·limit은 공용 경계에 예약한다. 키는 문자열 정렬을 사용한다.
    """
    if not 1 <= page_size <= 200:
        raise ValueError("페이지 크기는 1~200이어야 합니다.")
    if {"after_at", "after_key", "limit"}.intersection(params):
        raise ValueError("페이지 경계와 필터의 바인딩 이름이 겹칩니다.")
    args = dict(params, limit=page_size + 1)
    if after is not None:
        select_sql += (
            f" AND ({at_column}, {key_column}) < "
            "(CAST(:after_at AS timestamptz), CAST(:after_key AS text))"
        )
        args.update(after_at=after[0], after_key=after[1])
    sql = text(f"{select_sql} ORDER BY {at_column} DESC, {key_column} DESC LIMIT :limit")
    rows = (await session.execute(sql, args)).all()
    return list(rows[:page_size]), len(rows) > page_size


def merge_timeline[T](items: Iterable[T], *, limit: int | None = None) -> list[T]:
    """로컬·원격 원천을 같은 시각의 앱·종류·참조 순으로 합친 뒤 상한을 적용한다."""
    if limit is not None and limit < 1:
        raise ValueError("타임라인 한도는 양수여야 합니다.")
    ordered = sorted(items, key=attrgetter("at", "app", "kind", "ref"))
    return ordered if limit is None else ordered[:limit]


def timeline_source(app: str, truncated: bool) -> OpsSourceStatus:
    """조회 한도를 실제로 넘겼을 때만 불완전한 타임라인으로 표시한다."""
    status = OpsSourceStatus(name=app, status="ok", checked_at=datetime.now(UTC))
    if truncated:
        status.status = "stale"
        status.reason = "TIMELINE_TRUNCATED"
    return status


_PERIODS = (15, 60, 1440)


class LogHistoryQuery(BaseModel):
    """전체 또는 임의의 분 단위 이력. 원천을 포함한 세 열을 경계로 쓴다."""

    model_config = ConfigDict(extra="forbid")
    source: Literal["all", LogSource] = "all"
    minutes: int | None = Field(default=None, ge=1, le=1440)
    min_level: LogLevel = "DEBUG"
    q: str = Field(default="", max_length=200, pattern=r"^[^\x00-\x1f\x7f]*$")
    page_size: int = Field(default=9, ge=1, le=200)
    cursor: str | None = None


class LogQuery(LogHistoryQuery):
    minutes: int = Field(default=60, json_schema_extra={"enum": list(_PERIODS)})

    @field_validator("minutes")
    @classmethod
    def check_minutes(cls, value: int) -> int:
        if value not in _PERIODS:
            raise ValueError("지원하지 않는 조회 기간입니다.")
        return value


class LogSearchLimitError(Exception):
    """조회 범위가 너무 넓어 검색 결과를 확정할 수 없다."""


@dataclass
class LogReadStatus:
    """응답 필드를 늘리지 않고 호출자가 기준 시각과 검색 중단을 확인한다."""

    anchor: datetime | None = None
    truncated: bool = False


class _Point(BaseModel):
    model_config = ConfigDict(extra="forbid")
    at: AwareDatetime
    log_id: str = Field(min_length=1, max_length=256)


class _Anchor(BaseModel):
    model_config = ConfigDict(extra="forbid")
    anchor: AwareDatetime
    top: _Point | None = None


class _Key(_Anchor, _Point):
    pass


_CURSOR = TypeAdapter(_Key | _Anchor)
_HISTORY = TypeAdapter(tuple[AwareDatetime, tuple[AwareDatetime, LogSource, str] | None])


def _matches(item: OpsLogRecord, q: str, normalize: Callable[[str], str]) -> bool:
    return any(
        q in normalize(s or "")
        for s in (item.message, item.event, item.logger, item.request_id, item.run_id)
    )


async def scan_log_rows[T](
    rows: AsyncIterator[Any],
    project: Callable[[Any], T | None],
    *,
    page_size: int,
    window: int,
    batch_size: int = 1,
) -> tuple[list[T], bool]:
    """표시값으로 선별한 행을 한 건 더 읽는다. 검사 한도를 실제로 넘겼는지도 반환한다.

    project는 불일치 시 None을 반환한다. 묶음 처리 시에도 DB 접근은 이벤트 루프에
    남기고 표시값 변환만 작업 스레드에서 실행한다. 한도 밖의 행은 변환하지 않는다.
    """
    if min(page_size, window, batch_size) < 1:
        raise ValueError("페이지와 검사 한도는 양수여야 합니다.")
    items: list[T] = []
    scanned = 0
    while scanned < window:
        batch = []
        for _ in range(min(batch_size, window - scanned)):
            row = await anext(rows, None)
            if row is None:
                break
            batch.append(row)
        if not batch:
            return items, False
        scanned += len(batch)
        if batch_size == 1:
            projected = [project(batch[0])]
        else:
            projected = await asyncio.to_thread(list, map(project, batch))
        for item in projected:
            if item is not None:
                items.append(item)
                if len(items) > page_size:
                    return items, False
        if len(batch) < batch_size and scanned < window:
            return items, False
    return items, await anext(rows, None) is not None


# 한 조회 안에서 탭별 집계와 페이지는 같은 행을 본다. 다음 쪽 시작 위치는 집계에서 제외한다.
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


def _connect(
    engine: AsyncEngine | AsyncConnection,
) -> AbstractAsyncContextManager[AsyncConnection]:
    # 호출자가 시작한 스냅샷 안에서는 새 연결을 빌리거나 기존 연결을 닫지 않는다.
    return nullcontext(engine) if isinstance(engine, AsyncConnection) else engine.connect()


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
    search_batch_size: int = 1
    timeline_limit: int = 500
    include_totals: bool = True
    logs_model: type[OpsConsoleLogs] = OpsConsoleLogs
    timeline_model: type[OpsConsoleTimeline] = OpsConsoleTimeline

    def __post_init__(self) -> None:
        if min(self.search_window, self.search_batch_size, self.timeline_limit) < 1:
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
        engine: AsyncEngine | AsyncConnection,
        app: str,
        codec: CursorCodec,
        query: LogQuery,
        *,
        bindings: Callable[[], Mapping[str, Any]] | None = None,
        scope: Mapping[str, Any] | None = None,
        status: LogReadStatus | None = None,
        resume_search: bool = False,
    ) -> tuple[OpsConsoleLogs, dict[str, Any]]:
        """기본은 한도 초과 오류다. status를 주면 부분 결과와 중단 여부를 받는다.

        resume_search는 공개 가능한 정렬 키가 있을 때만 사용한다. 불일치 행도
        검사 범위에 포함되므로 최초 후보와 마지막 검사 위치가 커서에 들어간다.
        bindings는 원장 위치 등 커서 검증 결과를 사용하기 위해 검증한 뒤 호출한다.
        """
        fp = query_fingerprint("at_log_id_desc", query.model_dump(exclude={"cursor"}))
        if scope is not None:
            fp = query_fingerprint(fp, scope)
        position = _Anchor(anchor=datetime.now(UTC))
        if query.cursor is not None:
            try:
                position = _CURSOR.validate_python(
                    codec.decode(query.cursor, kind="ops.logs", fingerprint=fp)
                )
            except ValidationError as exc:
                raise CursorTampered("잘못된 로그 위치") from exc
        anchor = position.anchor
        top = position.top
        if status is not None:
            status.anchor = anchor
            status.truncated = False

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
        totals = self.include_totals and not q
        if top is not None:
            # 첫 행보다 앞서 정렬되는 지연 기록만 제외한다. 다른 탭의 집계는 자르지 않는다.
            bound = "(at, log_id) <= (:top_at, :top_id)"
            if totals and query.source != "all":
                bound = f"(source <> :source OR {bound})"
            filtered += f" AND {bound}"
            params.update(top_at=top.at, top_id=top.log_id)
        page = _PAGE.format(seek=seek)
        if totals:
            statement = _WITH_TOTALS.format(filtered=filtered, page=page)
        else:
            statement = f"WITH filtered AS ({filtered}) {page}"
        sql = text(statement).bindparams(bindparam("levels", expanding=True))
        meta: dict[str, Any] = {"page_size": query.page_size, "next_cursor": None}
        data = self.logs_model(items=[])
        if bindings is not None:
            extra = bindings()
            if params.keys() & extra.keys():
                raise ValueError("필터와 추가 바인딩 이름이 겹칩니다.")
            params.update(extra)
        resume = None
        async with _connect(engine) as conn:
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
                last_scanned = None

                def project(row: Any) -> OpsLogRecord | None:
                    nonlocal top, last_scanned
                    item = self._record(row, app)
                    if resume_search:
                        if top is None and query.cursor is None:
                            top = _Point(at=item.at, log_id=item.log_id)
                        last_scanned = item
                    return item if _matches(item, q, str.lower) else None

                async with conn.stream(sql, params) as result:
                    data.items, truncated = await scan_log_rows(
                        aiter(result),
                        project,
                        page_size=query.page_size,
                        window=self.search_window,
                        batch_size=self.search_batch_size,
                    )
                if truncated:
                    if status is None:
                        raise LogSearchLimitError
                    status.truncated = True
                    resume = last_scanned
        # 검색 후보나 이전 형식의 다음 쪽에서 첫 행을 추정하지 않는다.
        if top is None and not isinstance(position, _Key) and data.items:
            first = data.items[0]
            top = _Point(at=first.at, log_id=first.log_id)
        first_key = _Anchor(anchor=anchor, top=top)
        data.first_cursor = codec.encode(
            kind="ops.logs",
            fingerprint=fp,
            key=first_key.model_dump(mode="json", exclude_none=True),
        )
        last = resume
        if len(data.items) > query.page_size:
            data.items.pop()
            last = data.items[-1]
        if last is not None:
            key = _Key(anchor=anchor, top=top, at=last.at, log_id=last.log_id)
            meta["next_cursor"] = codec.encode(
                kind="ops.logs", fingerprint=fp, key=key.model_dump(mode="json", exclude_none=True)
            )
        return data, meta

    async def read_history(
        self,
        engine: AsyncEngine | AsyncConnection,
        app: str,
        codec: CursorCodec,
        query: LogHistoryQuery,
        *,
        bindings: Mapping[str, Any] | None = None,
    ) -> tuple[OpsConsoleLogs, dict[str, Any], bool]:
        """기간 생략을 허용하는 이력 계약. 페이지 크기를 바꿔도 같은 위치를 잇는다.

        콘솔과 달리 원천별 ID가 겹칠 수 있다. 커서는 [종료 시각, 경계]이고
        검색은 표시값의 casefold 결과에만 적용한다. 한도 도달 시 부분 결과를 돌려준다.
        bindings는 앱의 SQL에 있는 인자다(`ACTION_VISIBLE_SQL`의 audit_actor 등).
        """
        needle = query.q.strip().casefold()
        filters = query.model_dump(exclude={"cursor", "page_size"})
        fp = query_fingerprint("newest", {**filters, "q": needle})
        end = datetime.now(UTC)
        levels = get_args(LogLevel)
        params: dict[str, Any] = {"levels": levels[levels.index(query.min_level) :]}
        where = "level IN :levels AND at <= :end_at"
        if query.source != "all":
            where += " AND source = :source"
            params["source"] = query.source
        if query.cursor:
            try:
                end, boundary = _HISTORY.validate_python(
                    codec.decode(query.cursor, kind="logs", fingerprint=fp)
                )
            except ValidationError as exc:
                raise CursorTampered("잘못된 이력 위치") from exc
            if boundary is not None:
                where += " AND (at, source, log_id) < (:at, :origin, :row_id)"
                params.update(at=boundary[0], origin=boundary[1], row_id=boundary[2])
        if query.minutes is not None:
            where += " AND at >= :start_at"
            params["start_at"] = end - timedelta(minutes=query.minutes)
        window = self.search_window if needle else query.page_size + 1
        params.update(end_at=end, limit=window + 1 if needle else window)
        if bindings:
            if params.keys() & bindings.keys():
                raise ValueError("필터와 추가 바인딩 이름이 겹칩니다.")
            params.update(bindings)
        sql = text(
            f"SELECT * FROM ({self.rows_sql}) AS logs WHERE {where} "
            "ORDER BY at DESC, source DESC, log_id DESC LIMIT :limit"
        ).bindparams(bindparam("levels", expanding=True))

        def project(row: Any) -> OpsLogRecord | None:
            item = self._record(row, app)
            return item if not needle or _matches(item, needle, str.casefold) else None

        async with _connect(engine) as conn, conn.stream(sql, params) as stream:
            items, truncated = await scan_log_rows(
                aiter(stream),
                project,
                page_size=query.page_size,
                window=window,
                batch_size=self.search_batch_size,
            )
        first = codec.encode(kind="logs", fingerprint=fp, key=[end.isoformat(), None])
        meta: dict[str, Any] = {"page_size": query.page_size, "next_cursor": None}
        if len(items) > query.page_size:
            items.pop()
            last = items[-1]
            meta["next_cursor"] = codec.encode(
                kind="logs",
                fingerprint=fp,
                key=[end.isoformat(), [last.at.isoformat(), last.source, last.log_id]],
            )
        return self.logs_model(items=items, first_cursor=first), meta, truncated

    async def read_timeline(
        self,
        engine: AsyncEngine | AsyncConnection,
        app: str,
        request_id: str,
        *,
        bindings: Mapping[str, Any] | None = None,
        latest_per_kind: int | None = None,
        on_kind_limit: Callable[[str], None] | None = None,
        include_http: bool = True,
    ) -> tuple[OpsConsoleTimeline, bool]:
        sql = text(f"{self.timeline_sql} ORDER BY at, kind, ref LIMIT :limit")
        if latest_per_kind is not None and latest_per_kind < 1:
            raise ValueError("종류별 한도는 양수여야 합니다.")
        params = {**(bindings or {}), "rid": request_id, "limit": self.timeline_limit + 1}
        async with _connect(engine) as conn:
            rows = (await conn.execute(sql, params)).all()
        truncated = len(rows) > self.timeline_limit
        rows = rows[: self.timeline_limit]
        if latest_per_kind is not None:
            # 종류별 SQL이 각각 한 건 더 반환하도록 전체 상한을 충분히 잡는다.
            counts: dict[str, int] = {}
            latest = []
            for row in reversed(rows):
                count = counts.get(row.kind, 0) + 1
                counts[row.kind] = count
                if count <= latest_per_kind:
                    latest.append(row)
                else:
                    truncated = True
                    if count == latest_per_kind + 1 and on_kind_limit is not None:
                        on_kind_limit(row.kind)
            rows = latest[::-1]
        requests = [row for row in rows if row.kind == "request"]
        http = None
        if include_http and len(requests) == 1 and not truncated:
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
            for r in rows
        ]
        return self.timeline_model(request_id=request_id, items=items, http=http), truncated
