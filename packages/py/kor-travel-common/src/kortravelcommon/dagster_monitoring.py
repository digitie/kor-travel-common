# SPDX-License-Identifier: GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-geo@bd558ad3 src/kortravelgeo/api/ops_bridge.py
# Derived-From: kor-travel-transport@25415235 backend/app/core/ops_bridge.py
# Derived-From: RunFacts, run_trigger, _facts, _components, FailureRecorder
# Modified: 2026-12-14 — 앱별 오류 분류와 위치 검증을 분리하고 종료 로그 재시도를 통합했다.
"""운영 콘솔 종료 실행의 관측 정보와 커밋 전 재시도 상태."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from .ops.signature import FailureComponents, failure_components

if TYPE_CHECKING:
    from .ops.dagster_bridge import BridgeRun, GraphQLExecutor


def run_trigger(tags: Mapping[str, str]) -> tuple[str, str | None]:
    """run tag → (트리거 종류, 이름)."""
    if tags.get("dagster/schedule_name"):
        return "schedule", tags["dagster/schedule_name"]
    if tags.get("dagster/sensor_name"):
        return "sensor", tags["dagster/sensor_name"]
    if tags.get("kortravel/action_id"):
        return "action", None  # actor는 화면 머리에 싣지 않는다(감사는 ops_action에)
    if tags.get("dagster/parent_run_id"):
        return "reexecution", tags["dagster/parent_run_id"]
    return "manual", None


def _ts(seconds: float | None) -> datetime | None:
    return None if seconds is None else datetime.fromtimestamp(float(seconds), UTC)


@dataclass(frozen=True)
class RunFacts:
    run_id: str
    location: str
    job_name: str
    status: str
    tags: dict[str, str]
    started_at: datetime | None
    ended_at: datetime | None
    parent_run_id: str | None
    step_failure: dict[str, Any] | None
    run_failure: dict[str, Any] | None

    @property
    def job_key(self) -> str:
        return f"{self.location}:{self.job_name}"

    @property
    def duration_ms(self) -> int | None:
        if self.started_at is None or self.ended_at is None:
            return None
        return max(0, int((self.ended_at - self.started_at).total_seconds() * 1000))


def run_facts(run: BridgeRun, data: Mapping[str, Any]) -> RunFacts:
    node = data.get("runOrError") or {}
    tags: dict[str, str] = {}
    step_failure = run_failure = None
    parent = None
    started, ended, status = run.start_time, run.end_time, run.status
    if node.get("__typename") == "Run":
        tags = {str(t["key"]): str(t["value"]) for t in node.get("tags") or [] if "key" in t}
        parent = node.get("parentRunId")
        started = node.get("startTime", started)
        ended = node.get("endTime", ended)
        status = str(node.get("status") or status)
        for event in (node.get("eventConnection") or {}).get("events") or []:
            kind = event.get("__typename")
            if kind == "ExecutionStepFailureEvent" and step_failure is None:
                step_failure = event
            elif kind == "RunFailureEvent":
                run_failure = event
    return RunFacts(
        run_id=run.run_id,
        location=run.location,
        job_name=run.job_name,
        status=status,
        tags=tags,
        started_at=_ts(started),
        ended_at=_ts(ended),
        parent_run_id=parent,
        step_failure=step_failure,
        run_failure=run_failure,
    )


def run_failure_components(
    facts: RunFacts,
    *,
    app_prefixes: Sequence[str],
    sqlstate: Callable[[Mapping[str, Any] | None], str],
) -> FailureComponents:
    step = facts.step_failure or {}
    error = step.get("error") if step else (facts.run_failure or {}).get("error")
    reason = facts.tags.get("dagster/failure_reason") or (
        "STEP_FAILURE" if facts.step_failure else "RUN_FAILURE"
    )
    if facts.status == "CANCELED":
        reason = "CANCELED"
    if isinstance(error, Mapping):
        # Dagster wrapper의 stack에는 앱 frame이 없다 — 원인 사슬의 stack을 모두 이어 가장 깊은 앱
        # frame을 찾게 한다(바깥 → 안 순서라 마지막 일치가 가장 깊다).
        error = {**error, "stack": _chain_stack(error)}
    return failure_components(
        code_location=facts.location,
        job_name=facts.job_name,
        failure_reason=reason,
        step_key=step.get("stepKey"),
        error=error if isinstance(error, Mapping) else None,
        sqlstate=sqlstate(error if isinstance(error, Mapping) else None),
        app_prefixes=app_prefixes,
    )


def _chain_stack(error: Mapping[str, Any]) -> list[str]:
    lines: list[str] = []
    current: Any = error
    for _ in range(9):
        if not isinstance(current, Mapping):
            break
        lines.extend(str(line) for line in current.get("stack") or [])
        current = current.get("cause")
    return lines


def canceled_by_max_runtime(facts: RunFacts) -> bool:
    raw = facts.tags.get("dagster/max_runtime")
    if not raw or facts.duration_ms is None:
        return False
    try:
        return facts.duration_ms >= float(raw) * 1000
    except ValueError:
        return False


class TerminalRunMonitor:
    """기록기별로 종료 로그 조회 실패를 세고 이벤트 원문 없이 실행 정보만 보존한다."""

    def __init__(self, *, unavailable_retries: int) -> None:
        self._limit = unavailable_retries
        self._unavailable: dict[str, int] = {}
        self._retry_metadata: dict[str, dict[str, Any]] = {}

    def batch_committed(self) -> None:
        """뒤 실행의 오류로 앞 실행도 롤백될 수 있어 주기 커밋 뒤에만 비운다."""
        self._unavailable.clear()
        self._retry_metadata.clear()

    async def load_tail(
        self,
        graphql: GraphQLExecutor,
        operation: str,
        *,
        run_id: str,
        node: dict[str, Any],
        cursor: str | None,
        limit: int,
    ) -> None:
        from .ops.dagster_bridge import DagsterUnavailable, _overlap_cursor

        self._retry_metadata[run_id] = {k: v for k, v in node.items() if k != "eventConnection"}
        tail = await graphql.execute(
            operation,
            {"runId": run_id, "afterCursor": _overlap_cursor(cursor, limit), "limit": limit},
        )
        connection = tail.get("logsForRun")
        if (
            not isinstance(connection, dict)
            or connection.get("__typename") != "EventConnection"
            or not isinstance(connection.get("events"), list)
        ):
            raise DagsterUnavailable("RUN_TAIL_UNAVAILABLE")
        node["eventConnection"] = {"events": connection["events"]}

    def fallback(self, run_id: str) -> dict[str, Any] | None:
        """재시도할 때는 None, 한도에 이르면 확보한 정보만 돌려준다."""
        tries = self._unavailable.get(run_id, 0) + 1
        if tries < self._limit:
            self._unavailable[run_id] = tries
            return None
        return {"runOrError": self._retry_metadata.get(run_id)}
