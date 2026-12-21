# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Dagster 브리지(설계 §6.1, ADR-022 결정 7) — 앱 코드 위치의 run·step 변화를 원장 이벤트로.

- **leader**: API 프로세스들이 pooler를 거치지 않는 전용 연결에서 두 정수 형식
  `pg_try_advisory_lock(namespace_key, bridge_key)`를 시도한다. 잡은 프로세스는
  `ops_bridge_state.epoch`를 1 올리고 기억한다. 매 주기 시작에 자기 backend가 그 잠금을 아직
  쥐었는지(`pg_locks`) 확인하고 아니면 내려놓는다.
- **fencing**: 한 주기의 모든 쓰기(이벤트 emit·`ops_bridge_run`·cursor 전진·앱 콜백)는 한
  transaction이고, 그 안의 첫 문장 `UPDATE ops_bridge_state … WHERE epoch = $mine`이 1행을
  갱신하지 못하면 rollback한다. 잠금을 잃은 옛 leader는 상태를 되돌리거나 이벤트를 쓰지 못한다.
- **겹쳐 읽기**: Dagster `updateTime`·event log storage id도 할당 순서이지 commit 순서가 아니다.
  `updatedAfter = 마지막 값 − 30초`, `afterCursor = 마지막 storage id − 200`으로 겹쳐 읽고
  `dedupe_key`로 흡수한다. GraphQL 이벤트에는 storage id가 없으므로 step 이벤트의 dedupe 키는
  `dagster-step:<run_id>:<step_key>:<event_type>:<timestamp>`다.
- **적응 주기**: 진행 중 run이 있으면 2초, 없으면 5초. 이번 주기에 상태가 바뀐 run(이미 끝난
  run 포함)과 진행 중 run의 로그를 `hasMore`가 거짓이 될 때까지(주기당 상한) 읽는다 — 두 주기
  사이에 시작·종료한 짧은 run의 마지막 step도 빠지지 않는다. run별 cursor는 같은 fenced
  transaction에 저장한다.
- 브라우저는 GraphQL을 보내지 않는다. 명명 operation(`KtOps*`) 레지스트리만 보낸다(§4.10).

schedule·sensor·location·의존성 상태 polling과 `ops_run_summary`·실패 서명 기록은 앱이
`on_run_finished` 콜백과 P1 채택에서 붙인다.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import json
import logging
import time
import uuid
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Protocol

from ..backoff import bridge_backoff
from ..dagster_diagnostics import TERMINAL_RUN_STATUSES
from ..dagster_run_scope import matches_run, matches_run_events
from .events import LedgerConfig, emit_events
from .models import to_kst_iso

if TYPE_CHECKING:  # pragma: no cover
    import httpx
    from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

    from .calllog import CallSink
    from .failure_observation import TerminalRunDetails
    from .live import LiveHub

__all__ = [
    "OPERATIONS",
    "BridgeRun",
    "BridgeStats",
    "DagsterBridge",
    "DagsterGraphQL",
    "DagsterUnavailable",
    "DeferBridgeRun",
    "Fenced",
]

logger = logging.getLogger("kortravelcommon.ops.dagster_bridge")

CODE_LOCATION_TAG = "dagster/code_location"
TERMINAL_STATUSES = TERMINAL_RUN_STATUSES
STEP_EVENT_STATUS = {
    "STEP_START": "RUNNING",
    "STEP_RESTARTED": "RUNNING",
    "STEP_UP_FOR_RETRY": "RETRYING",
    "STEP_SUCCESS": "SUCCEEDED",
    "STEP_FAILURE": "FAILED",
    "STEP_SKIPPED": "SKIPPED",
}

OPERATIONS: Mapping[str, str] = {
    "KtOpsRunsUpdatedSince": """
query KtOpsRunsUpdatedSince($filter: RunsFilter!, $cursor: String, $limit: Int!) {
  runsOrError(filter: $filter, cursor: $cursor, limit: $limit) {
    __typename
    ... on Runs {
      results {
        runId
        jobName
        status
        updateTime
        startTime
        endTime
        repositoryOrigin { repositoryLocationName repositoryName }
      }
    }
    ... on PythonError { message }
    ... on InvalidPipelineRunsFilterError { message }
  }
}
""",
    "KtOpsBridgeRunScope": """
query KtOpsBridgeRunScope($runId: ID!) {
  pipelineRunOrError(runId: $runId) {
    __typename
    ... on Run {
      runId
      jobName
      repositoryOrigin { repositoryLocationName repositoryName }
    }
  }
}
""",
    "KtOpsTerminalRun": """
query KtOpsTerminalRun($runId: ID!, $afterCursor: String, $limit: Int!, $includeEvents: Boolean!) {
  pipelineRunOrError(runId: $runId) {
    __typename
    ... on Run {
      runId
      jobName
      repositoryOrigin { repositoryLocationName repositoryName }
      tags { key value }
      eventConnection(afterCursor: $afterCursor, limit: $limit) @include(if: $includeEvents) {
        cursor
        hasMore
        events {
          __typename
          ... on MessageEvent { runId }
          ... on ExecutionStepFailureEvent {
            stepKey
            message
            error { ...KtOpsTerminalError }
            failureMetadata { metadataEntries { label ... on TextMetadataEntry { text } } }
          }
          ... on RunFailureEvent { message error { ...KtOpsTerminalError } }
          ... on RunCanceledEvent { message }
          ... on EngineEvent { message }
        }
      }
    }
  }
}
fragment KtOpsTerminalError on PythonError {
  className
  message
  stack
  errorChain { isExplicitLink error { className message stack } }
}
""",
    "KtOpsRunEvents": """
query KtOpsRunEvents($runId: ID!, $afterCursor: String, $limit: Int) {
  logsForRun(runId: $runId, afterCursor: $afterCursor, limit: $limit) {
    __typename
    ... on EventConnection {
      cursor
      hasMore
      events {
        __typename
        ... on MessageEvent { runId message timestamp level stepKey eventType }
        ... on ExecutionStepFailureEvent { error { className } }
        ... on RunFailureEvent { error { className } }
      }
    }
    ... on PythonError { message }
    ... on RunNotFoundError { message }
  }
}
""",
}


class DeferBridgeRun(Exception):
    """검증되지 않은 단일 실행의 로그와 종료 처리를 다음 주기로 미룬다."""


class DagsterUnavailable(Exception):
    """Dagster webserver 불통·GraphQL 오류(브리지는 backoff, `sources.dagster = unavailable`)."""


class Fenced(Exception):
    """epoch 검사 실패 — 다른 leader가 있다. 이 주기의 쓰기는 rollback됐다."""


class GraphQLExecutor(Protocol):
    async def execute(self, operation: str, variables: Mapping[str, Any]) -> dict[str, Any]:
        """명명 operation을 보내 `data`를 돌려준다."""


class DagsterGraphQL:
    """명명 operation 레지스트리만 보내는 GraphQL 클라이언트(프로세스 수명 `httpx.AsyncClient`)."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        sink: CallSink | None = None,
        max_response_bytes: int = 4 * 1024 * 1024,
        total_timeout_seconds: float = 10.0,
    ) -> None:
        self._client = client
        self._url = url
        self._headers = dict(headers or {})
        self._sink = sink
        self._max = max_response_bytes
        self._timeout = total_timeout_seconds

    async def execute(self, operation: str, variables: Mapping[str, Any]) -> dict[str, Any]:
        import httpx

        from ..http import bounded_request

        document = OPERATIONS.get(operation)
        if document is None:
            raise ValueError(f"등록되지 않은 operation: {operation}")
        try:
            response = await bounded_request(
                self._client,
                "POST",
                self._url,
                json={"query": document, "variables": dict(variables), "operationName": operation},
                headers=self._headers,
                max_response_bytes=self._max,
                total_timeout_seconds=self._timeout,
                sink=self._sink,
                call_target="dagster" if self._sink else None,
                call_operation=operation if self._sink else None,
            )
        except httpx.HTTPError as exc:
            raise DagsterUnavailable(type(exc).__name__) from exc
        if response.status_code != 200:
            raise DagsterUnavailable(f"HTTP_{response.status_code}")
        try:
            body = response.json()
        except ValueError as exc:
            raise DagsterUnavailable("BAD_JSON") from exc
        data = body.get("data") if isinstance(body, dict) else None
        if not isinstance(data, dict) or body.get("errors"):
            raise DagsterUnavailable("GRAPHQL_ERROR")
        return data


@dataclass(frozen=True)
class BridgeRun:
    run_id: str
    location: str
    job_name: str
    status: str
    update_time: float | None
    start_time: float | None
    end_time: float | None
    terminal_details: TerminalRunDetails | None = None
    terminal_payload: Mapping[str, Any] | None = field(default=None, repr=False, compare=False)

    @property
    def job_key(self) -> str:
        return f"{self.location}:{self.job_name}"


@dataclass
class BridgeStats:
    epoch: int
    runs_seen: int = 0
    run_events: int = 0
    step_events: int = 0
    log_pages: int = 0
    finished: int = 0
    open_runs: int = 0
    commit_seconds: float = 0.0
    run_ids: list[str] = field(default_factory=list)


def _ts_iso(seconds: float | None) -> str | None:
    return None if seconds is None else to_kst_iso(datetime.fromtimestamp(seconds, UTC))


def _overlap_cursor(cursor: str | None, overlap: int) -> str | None:
    """Dagster event log cursor(base64 JSON `{"type":"STORAGE_ID","value":N}`)를 N−overlap으로."""
    if not cursor:
        return None
    try:
        raw = json.loads(base64.b64decode(cursor).decode("utf-8"))
    except (binascii.Error, ValueError, UnicodeDecodeError):
        return cursor
    if not isinstance(raw, dict) or raw.get("type") != "STORAGE_ID" or type(raw.get("value")) is not int:  # noqa: E501
        return cursor
    value = max(-1, raw["value"] - overlap)
    if value < 0:
        return None
    text = json.dumps({"type": "STORAGE_ID", "value": value})
    return base64.b64encode(text.encode("utf-8")).decode("utf-8")


class DagsterBridge:
    """앱 하나의 브리지. 프로세스마다 하나를 띄우고 leader만 쓴다."""

    def __init__(
        self,
        *,
        engine: AsyncEngine,
        leader_engine: AsyncEngine,
        cfg: LedgerConfig,
        graphql: GraphQLExecutor,
        code_locations: Sequence[str],
        repositories: Mapping[str, str] | None = None,
        prepare_finished: Callable[
            [BridgeRun, str | None], Awaitable[Mapping[str, Any] | None]
        ] | None = None,
        on_run_finished: Callable[[AsyncConnection, BridgeRun], Awaitable[None]] | None = None,
        failure_app_prefixes: Sequence[str] | None = None,
        hub: LiveHub | None = None,
        leader_id: str | None = None,
        active_interval_seconds: float = 2.0,
        idle_interval_seconds: float = 5.0,
        election_interval_seconds: float = 5.0,
        overlap_ids: int = 200,
        overlap_seconds: float = 30.0,
        initial_lookback_seconds: float = 3600.0,
        page_limit: int = 500,
        max_pages_per_run: int = 10,
        runs_limit: int = 1000,
        max_run_pages: int = 20,
    ) -> None:
        if not code_locations:
            raise ValueError("code_locations가 비어 있다.")
        if repositories is not None and (
            not isinstance(repositories, Mapping)
            or set(repositories) != set(code_locations)
            or any(
                not isinstance(value, str) or not value.strip() or value != value.strip()
                for pair in repositories.items()
                for value in pair
            )
        ):
            raise ValueError("repositories에 각 코드 위치의 저장소 이름을 지정해야 한다.")
        from sqlalchemy.pool import NullPool

        # Dagster logsForRun은 상한 초과 시 HTTP 500을 반환한다. 커서 폭을 몰래 바꾸지 않는다.
        if type(page_limit) is not int or not 1 <= page_limit <= 1000:
            raise ValueError("logsForRun page_limit은 1~1000 사이의 정수여야 한다.")
        if overlap_ids >= page_limit * max_pages_per_run:
            # 겹쳐 읽기가 주기당 읽는 양보다 크면 cursor가 앞으로 가지 못한다.
            raise ValueError("overlap_ids는 page_limit × max_pages_per_run보다 작아야 한다.")
        if not isinstance(leader_engine.pool, NullPool):
            # pool로 돌아간 연결은 세션 advisory 잠금을 풀지 않는다 — 내려놓아도 잠금이 남는다.
            raise ValueError("leader_engine은 NullPool(pooler를 거치지 않는 전용 연결)이어야 한다.")
        self.engine = engine
        self.leader_engine = leader_engine
        self.cfg = cfg
        self.graphql = graphql
        self.code_locations = tuple(code_locations)
        self._repositories = dict(repositories) if repositories is not None else None
        self.prepare_finished = prepare_finished
        self.on_run_finished = on_run_finished
        self.failure_app_prefixes = failure_app_prefixes
        self.hub = hub
        self.leader_id = leader_id or f"bridge-{uuid.uuid4().hex[:12]}"
        self.active_interval = active_interval_seconds
        self.idle_interval = idle_interval_seconds
        self.election_interval = election_interval_seconds
        self.overlap_ids = overlap_ids
        self.overlap_seconds = overlap_seconds
        self.initial_lookback = initial_lookback_seconds
        self.page_limit = page_limit
        self.max_pages = max_pages_per_run
        self.runs_limit = runs_limit
        self.max_run_pages = max_run_pages
        self.epoch: int | None = None
        self._leader_conn: AsyncConnection | None = None
        self._has_open_runs = False
        self._truncated_floor: float | None = None
        self._recent_lines: dict[tuple[Any, ...], None] = {}
        self._rejected_run_ids: set[str] = set()

    # leader -----------------------------------------------------------------
    def _lock_args(self) -> dict[str, int]:
        return {"ns": self.cfg.namespace_key, "key": self.cfg.bridge_key}

    async def _holds_lock(self) -> bool:
        from sqlalchemy import text

        if self._leader_conn is None:
            return False
        try:
            held = (
                await self._leader_conn.execute(
                    text(
                        "SELECT EXISTS (SELECT 1 FROM pg_locks WHERE locktype = 'advisory' "
                        "AND pid = pg_backend_pid() AND granted AND objsubid = 2 "
                        "AND classid::bigint = (CAST(:ns AS bigint) & 4294967295) "
                        "AND objid::bigint = (CAST(:key AS bigint) & 4294967295))"
                    ),
                    self._lock_args(),
                )
            ).scalar_one()
            await self._leader_conn.commit()
            return bool(held)
        except Exception:
            logger.warning("브리지 leader 연결 확인 실패", exc_info=True)
            return False

    async def step_down(self) -> None:
        conn, self._leader_conn = self._leader_conn, None
        self.epoch = None
        if conn is not None:
            try:
                from sqlalchemy import text

                await conn.execute(text("SELECT pg_advisory_unlock_all()"))
                await conn.commit()
            except Exception:
                logger.debug("advisory 잠금 해제 실패(연결 유실이면 이미 풀렸다)", exc_info=True)
            try:
                await conn.close()  # NullPool이라 실제로 닫히고 세션 잠금도 풀린다
            except Exception:
                logger.debug("leader 연결 닫기 실패", exc_info=True)

    async def ensure_leader(self) -> bool:
        """leader면 True. 잠금을 잃었으면 내려놓고, 아니면 한 번 잡아 본다."""
        from sqlalchemy import text

        if self.epoch is not None:
            if await self._holds_lock():
                return True
            await self.step_down()
        try:
            conn = await self.leader_engine.connect()
        except Exception:
            logger.warning("브리지 leader 연결 실패", exc_info=True)
            return False
        try:
            got = (
                await conn.execute(
                    text("SELECT pg_try_advisory_lock(:ns, :key)"), self._lock_args()
                )
            ).scalar_one()
            await conn.commit()
        except Exception:
            await conn.close()
            raise
        if not got:
            await conn.close()
            return False
        self._leader_conn = conn
        try:
            async with self.engine.begin() as db:
                self.epoch = int(
                    (
                        await db.execute(
                            text(
                                f"UPDATE {self.cfg.q('ops_bridge_state')} SET epoch = epoch + 1, "
                                "leader = :me, updated_at = now() WHERE id = 1 RETURNING epoch"
                            ),
                            {"me": self.leader_id},
                        )
                    ).scalar_one()
                )
        except BaseException:
            # 잠금만 쥐고 epoch 없이 남으면 이 프로세스·다른 프로세스 모두 영영 leader가 못 된다.
            await self.step_down()
            raise
        logger.info("브리지 leader 획득 epoch=%s", self.epoch)
        return True

    # 한 주기 -----------------------------------------------------------------
    async def _fetch_runs(self, since: float) -> list[BridgeRun]:
        """`updatedAfter`로 갱신 run을 읽는다. Dagster 응답은 run id(생성) 역순이므로 상한에
        잘리면 마지막 runId를 `cursor`로 넘겨 다음 쪽을 읽는다(주기당 `max_run_pages`쪽).
        그래도 남으면 cursor 전진을 읽은 가장 옛 updateTime까지로 막는다(`_truncated_floor`)."""
        runs: dict[str, BridgeRun] = {}
        self._truncated_floor = None
        self._rejected_run_ids.clear()
        for location in self.code_locations:
            cursor: str | None = None
            seen_times: list[float] = []
            for page in range(self.max_run_pages):
                variables: dict[str, Any] = {
                    "filter": {
                        "updatedAfter": since,
                        "tags": [{"key": CODE_LOCATION_TAG, "value": location}],
                    },
                    "limit": self.runs_limit,
                }
                if cursor is not None:
                    variables["cursor"] = cursor
                data = await self.graphql.execute("KtOpsRunsUpdatedSince", variables)
                result = data.get("runsOrError") or {}
                if result.get("__typename") != "Runs":
                    raise DagsterUnavailable(str(result.get("__typename") or "NO_RESULT"))
                items = result.get("results") or []
                for item in items:
                    if not isinstance(item, Mapping):
                        continue
                    if item.get("updateTime") is not None:
                        seen_times.append(item["updateTime"])
                    if self._repositories is not None:
                        if not matches_run(
                            item, location=location, repository=self._repositories[location]
                        ):
                            # 이번 목록에서 거절한 ID를 이전 미완료 원장으로 되살리지 않는다.
                            rejected = item.get("runId")
                            if isinstance(rejected, str):
                                self._rejected_run_ids.add(rejected)
                            continue
                        run_id = item["runId"]
                    else:
                        origin = item.get("repositoryOrigin")
                        if not isinstance(origin, Mapping) or (
                            origin.get("repositoryLocationName") != location
                        ):
                            continue
                        run_id = str(item["runId"])
                    runs.setdefault(
                        run_id,
                        BridgeRun(
                            run_id=run_id,
                            location=location,
                            job_name=str(item["jobName"]),
                            status=str(item["status"]),
                            update_time=item.get("updateTime"),
                            start_time=item.get("startTime"),
                            end_time=item.get("endTime"),
                        ),
                    )
                if len(items) < self.runs_limit:
                    break
                # 다음 쪽은 소유 범위로 거르기 전 마지막 행에서 이어 읽는다.
                last = items[-1]
                cursor = last.get("runId") if isinstance(last, Mapping) else None
                if not isinstance(cursor, str) or not cursor.strip():
                    raise DagsterUnavailable("BAD_RUN_CURSOR")
                if page == self.max_run_pages - 1 and seen_times:
                    oldest = min(seen_times)
                    prior: float | None = self._truncated_floor
                    self._truncated_floor = oldest if prior is None else min(prior, oldest)
                    logger.warning("갱신 run이 %d쪽 상한에 닿음 — 다음 주기가 이어 읽는다",
                                   self.max_run_pages)
        for rejected in self._rejected_run_ids:
            runs.pop(rejected, None)
        return list(runs.values())

    async def _owns_stored_run(self, run_id: str, job_key: str) -> bool:
        """갱신 목록에서 빠진 미완료 원장은 로그 조회 전에 실제 출처를 다시 확인한다."""
        if self._repositories is None:
            return True  # 매핑을 지정하지 않은 기존 호출자는 이전 조회 계약을 유지한다.
        if not isinstance(run_id, str) or not run_id.strip() or not isinstance(job_key, str):
            return False
        location, _, job = job_key.partition(":")
        repository = self._repositories.get(location)
        if repository is None or not job.strip():
            return False
        try:
            data = await self.graphql.execute("KtOpsBridgeRunScope", {"runId": run_id})
        except (DagsterUnavailable, TimeoutError):
            logger.warning("Dagster 미완료 실행의 소유 범위를 확인하지 못해 다음 주기에 재시도한다")
            return False
        node = data.get("pipelineRunOrError") if isinstance(data, Mapping) else None
        return (
            isinstance(node, Mapping)
            and node.get("__typename") == "Run"
            and node.get("jobName") == job
            and matches_run(
                node, location=location, repository=repository, expected_run_id=run_id
            )
        )

    async def _fetch_logs(
        self, run_id: str, cursor: str | None, failure_hint: dict[str, Any] | None = None,
    ) -> tuple[list[dict[str, Any]], str | None, int, bool]:
        """(이벤트, 새 cursor, 읽은 쪽 수, 아직 남았는가). 주기당 쪽 상한에서 멈추면 남았다."""
        after = _overlap_cursor(cursor, self.overlap_ids)
        events: list[dict[str, Any]] = []
        newest = cursor
        pages = 0
        has_more = False
        while pages < self.max_pages:
            data = await self.graphql.execute(
                "KtOpsRunEvents", {"runId": run_id, "afterCursor": after, "limit": self.page_limit}
            )
            pages += 1
            conn = data.get("logsForRun") or {}
            if conn.get("__typename") != "EventConnection":
                if conn.get("__typename") == "RunNotFoundError":
                    break
                raise DagsterUnavailable(str(conn.get("__typename") or "NO_RESULT"))
            if self._repositories is not None and not matches_run_events(
                conn.get("events"), run_id
            ):
                raise DeferBridgeRun
            batch = [
                e for e in conn.get("events") or []
                if isinstance(e, dict) and e.get("runId", run_id) == run_id
            ]
            events.extend(batch)
            if failure_hint is not None:
                from .failure_observation import capture_failure_hint

                capture_failure_hint(failure_hint, batch, after)
            after = conn.get("cursor") or after
            newest = after
            has_more = bool(conn.get("hasMore"))
            if not has_more:
                break
        return events, newest, pages, has_more

    async def _observe_finished(
        self, run: BridgeRun, hint: Mapping[str, Any],
    ) -> BridgeRun | None:
        """상세의 출처가 모순되면 이 실행만 보류한다. 일반 장애는 기존 단서를 쓴다."""

        from .failure_observation import (
            TerminalRunScopeMismatch,
            observe_terminal_run,
            terminal_details_from_hint,
        )

        try:
            async with asyncio.timeout(8):
                details = await observe_terminal_run(
                    self.graphql, run, app_prefixes=self.failure_app_prefixes or (),
                    hint=hint,
                    expected_repository=(
                        self._repositories[run.location] if self._repositories is not None else None
                    ),
                )
        except TerminalRunScopeMismatch:
            logger.warning("Dagster 종료 상세의 소유 범위 불일치로 해당 실행을 보류한다")
            return None
        except (DagsterUnavailable, TimeoutError):
            logger.warning("Dagster 종료 상세를 읽지 못해 기본 로그의 실패 원인을 사용한다")
            details = terminal_details_from_hint(run, hint)
        return replace(run, terminal_details=details)

    async def poll_once(self) -> BridgeStats | None:
        """leader일 때 한 주기를 돈다. leader가 아니면 None."""
        from sqlalchemy import text

        if not await self.ensure_leader():
            return None
        assert self.epoch is not None
        stats = BridgeStats(epoch=self.epoch)
        table = self.cfg.q("ops_bridge_run")
        want_failures = self.on_run_finished is not None and self.failure_app_prefixes is not None
        hint_column = ", failure_hint" if want_failures else ""
        async with self.engine.connect() as db:
            after = (
                await db.execute(
                    text(
                        f"SELECT runs_updated_after FROM {self.cfg.q('ops_bridge_state')} "
                        "WHERE id = 1"
                    )
                )
            ).scalar_one()
            open_rows = (
                await db.execute(
                    text(
                        "SELECT run_id, job_key, status, update_time, log_cursor, "
                        f"finished{hint_column}"
                        f" FROM {table} WHERE NOT finished"
                    )
                )
            ).all()
        since = (after if after is not None else time.time() - self.initial_lookback)
        runs = await self._fetch_runs(since - self.overlap_seconds)
        stats.runs_seen = len(runs)
        ids = [r.run_id for r in runs]
        async with self.engine.connect() as db:
            known_rows = (
                await db.execute(
                    text(
                        "SELECT run_id, job_key, status, update_time, log_cursor, "
                        f"finished{hint_column}"
                        f" FROM {table} WHERE run_id = ANY(:ids)"
                    ),
                    {"ids": ids},
                )
            ).all() if ids else []
        stored = {r[0]: r for r in [*open_rows, *known_rows]}
        by_id = {r.run_id: r for r in runs}

        run_events: dict[str, dict[str, Any]] = {}
        step_events: list[dict[str, Any]] = []
        upserts: list[dict[str, Any]] = []
        finished_runs: list[BridgeRun] = []
        log_lines: dict[tuple[Any, ...], dict[str, Any]] = {}
        log_targets: list[str] = []
        hint_updates: list[dict[str, Any]] = []
        retry_listing = False
        run: BridgeRun | None
        for run in runs:
            prev = stored.get(run.run_id)
            prev_status = prev[2] if prev is not None else None
            if prev_status != run.status:
                run_events[run.run_id] = {
                    "topic": "dagster.run",
                    "key": run.run_id,
                    "kind": "run.created" if prev is None else "run.status_changed",
                    "data": {
                        "run_id": run.run_id,
                        "job_key": run.job_key,
                        "status": run.status,
                        "prev_status": prev_status,
                        "started_at": _ts_iso(run.start_time),
                        "ended_at": _ts_iso(run.end_time),
                        "src_ver": (
                            None if run.update_time is None else f"{run.update_time:.3f}"
                        ),
                    },
                    "dedupe_key": f"dagster-run:{run.run_id}:{run.status}",
                }
                log_targets.append(run.run_id)
            elif run.status not in TERMINAL_STATUSES:
                log_targets.append(run.run_id)
        for run_id, row in stored.items():
            if row[5] or run_id in log_targets or run_id in self._rejected_run_ids:
                continue
            if run_id in by_id or await self._owns_stored_run(run_id, row[1]):
                log_targets.append(run_id)

        want_log_tail = self.hub is not None and self.hub.has_subscribers("dagster.run_log")
        for run_id in log_targets:
            prev = stored.get(run_id)
            run = by_id.get(run_id)
            prior_hint = prev[6] if want_failures and prev else None
            hint = dict(prior_hint or {}) if want_failures else None
            try:
                events, cursor, pages, has_more = await self._fetch_logs(
                    run_id, prev[4] if prev else None, hint,
                )
                job_key = run.job_key if run else (prev[1] if prev else "")
                status = run.status if run else (prev[2] if prev else "UNKNOWN")
                # 끝난 run도 로그를 다 읽기 전에는 열린 run으로 남긴다(다음 주기가 이어 읽는다).
                finished = status in TERMINAL_STATUSES and not has_more
                was_finished = bool(prev[5]) if prev else False
                if finished and not was_finished:
                    if run is None:
                        location, _, job_name = job_key.partition(":")
                        run = BridgeRun(run_id, location, job_name, status,
                                        prev[3] if prev else None, None, None)
                    if want_failures:
                        run = await self._observe_finished(run, hint or {})
                        if run is None:
                            raise DeferBridgeRun
                    if self.prepare_finished is not None:
                        payload = await self.prepare_finished(run, cursor)
                        if payload is None:
                            raise DeferBridgeRun
                        run = replace(run, terminal_payload=payload)
                    finished_runs.append(run)
            except DeferBridgeRun:
                # 이 실행의 로그·힌트·상태를 함께 보류한다. 기존 미완료 행은 원장에서 다시 읽는다.
                run_events.pop(run_id, None)
                if run_id in by_id:
                    retry_listing = True
                continue
            stats.log_pages += pages
            for event in events:
                step_key = event.get("stepKey")
                event_type = event.get("eventType")
                step_status = STEP_EVENT_STATUS.get(str(event_type))
                at = _ts_iso(int(event["timestamp"]) / 1000) if event.get("timestamp") else None
                if step_status is not None and step_key:
                    data: dict[str, Any] = {
                        "run_id": run_id,
                        "step_key": step_key,
                        "status": step_status,
                        "attempt": None,
                        "at": at,
                        "src_ver": str(event.get("timestamp")),
                    }
                    error = event.get("error")
                    if isinstance(error, dict) and error.get("className"):
                        data["error_class"] = error["className"]
                    step_events.append(
                        {
                            "topic": "dagster.step",
                            "key": f"{run_id}:{step_key}",
                            "kind": f"step.{str(event_type).lower()}",
                            "data": data,
                            "dedupe_key": (
                                f"dagster-step:{run_id}:{step_key}:{event_type}:"
                                f"{event.get('timestamp')}"
                            ),
                        }
                    )
                if not want_log_tail:
                    continue
                line_key = (run_id, event.get("timestamp"), step_key, event_type,
                            hash(str(event.get("message") or "")[:2048]))
                if line_key not in self._recent_lines and line_key not in log_lines:
                    log_lines[line_key] = {
                        "run_id": run_id,
                        "step_key": step_key,
                        "level": event.get("level"),
                        "message": str(event.get("message") or "")[:2048],
                        "at": at,
                        "event_type": event_type,
                    }
            if hint and not finished and hint != prior_hint:
                hint_updates.append({"run_id": run_id, "hint_json": json.dumps(hint)})
            elif prior_hint and finished:
                hint_updates.append({"run_id": run_id, "hint_json": None})
            upserts.append(
                {
                    "run_id": run_id,
                    "job_key": job_key,
                    "status": status,
                    "update_time": run.update_time if run else (prev[3] if prev else None),
                    "log_cursor": cursor,
                    "finished": finished,
                }
            )
        stats.finished = len(finished_runs)
        stats.run_events = len(run_events)
        stats.step_events = len(step_events)
        stats.open_runs = sum(1 for u in upserts if not u["finished"])
        stats.run_ids = [u["run_id"] for u in upserts]
        # updatedAfter는 배타적이다. 보류한 실행이 더 오래돼도 같은 구간부터 다시 읽는다.
        max_update = None
        if runs and not retry_listing:
            max_update = max(r.update_time or 0.0 for r in runs)
            if self._truncated_floor is not None:
                max_update = min(max_update, self._truncated_floor)

        started = time.perf_counter()
        try:
            async with self.engine.begin() as db:
                fenced = await db.execute(
                    text(
                        f"UPDATE {self.cfg.q('ops_bridge_state')} SET "
                        "runs_updated_after = GREATEST(COALESCE(runs_updated_after, 0), "
                        "COALESCE(CAST(:mu AS double precision), runs_updated_after, :since)), "
                        "updated_at = now() WHERE id = 1 AND epoch = :epoch"
                    ),
                    {"mu": max_update, "since": since, "epoch": self.epoch},
                )
                if fenced.rowcount != 1:
                    raise Fenced(f"epoch {self.epoch}")
                await emit_events(db, self.cfg.schema, [*run_events.values(), *step_events])
                if upserts:
                    await db.execute(
                        text(
                            f"INSERT INTO {table} (run_id, job_key, status, update_time, "
                            "log_cursor, finished, updated_at) VALUES (:run_id, :job_key, "
                            ":status, :update_time, :log_cursor, :finished, now()) "
                            "ON CONFLICT (run_id) DO UPDATE SET job_key = EXCLUDED.job_key, "
                            "status = EXCLUDED.status, update_time = EXCLUDED.update_time, "
                            "log_cursor = EXCLUDED.log_cursor, finished = EXCLUDED.finished, "
                            "updated_at = now()"
                        ),
                        upserts,
                    )
                if hint_updates:
                    await db.execute(
                        text(f"UPDATE {table} SET failure_hint = CAST(:hint_json AS jsonb) "
                             "WHERE run_id = :run_id"),
                        hint_updates,
                    )
                if self.on_run_finished is not None:
                    for run in finished_runs:
                        await self.on_run_finished(db, run)
        except Fenced:
            logger.warning("브리지 fencing: 다른 leader가 있음 — 내려놓는다")
            await self.step_down()
            raise
        stats.commit_seconds = time.perf_counter() - started
        self._has_open_runs = stats.open_runs > 0
        if want_log_tail and self.hub is not None:
            # fencing과 커밋이 모두 성공한 뒤에만 겹쳐 읽기 중복 키를 확정한다.
            for i, (line_key, line) in enumerate(log_lines.items()):
                self.hub.publish_volatile(
                    "dagster.run_log", f"{line['run_id']}:{line['at']}:{i}", "log.line", line
                )
                self._recent_lines[line_key] = None
                if len(self._recent_lines) > 20000:
                    for old in list(self._recent_lines)[:5000]:
                        del self._recent_lines[old]
        return stats

    async def run(self, stop: asyncio.Event) -> None:
        """leader 선출·주기 polling을 계속한다(앱 lifespan task)."""
        backoff = 1.0
        while not stop.is_set():
            interval = self.election_interval
            try:
                stats = await self.poll_once()
                if stats is not None:
                    interval = self.active_interval if self._has_open_runs else self.idle_interval
                backoff = 1.0
            except Fenced:
                interval = self.election_interval
            except DagsterUnavailable as exc:
                logger.warning("Dagster 조회 실패(%s) — backoff %.0f초", exc, backoff)
                interval, backoff = bridge_backoff(backoff)
            except Exception:
                logger.warning("브리지 주기 실패", exc_info=True)
                interval, backoff = bridge_backoff(backoff)
            try:
                await asyncio.wait_for(stop.wait(), timeout=interval)
            except TimeoutError:
                pass
        await self.step_down()
