# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Dagster의 종료 실행 정보에서 공용 실패 서명 입력을 구한다."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from .dagster_bridge import DagsterUnavailable
from .failure_store import FailureObservation
from .signature import MAX_CAUSE_DEPTH, TRANSIENT_RUN_REASONS, failure_components

if TYPE_CHECKING:
    from .dagster_bridge import BridgeRun, GraphQLExecutor

_PAGE_SIZE = 100
_MAX_PAGES = 20
_MAX_RUNTIME_MESSAGES = (
    "Canceling due to exceeding maximum runtime of ",
    "Exceeded maximum runtime of ",
)


@dataclass(frozen=True)
class TerminalRunDetails:
    trigger_kind: str = "manual"
    trigger_name: str | None = None
    failure: FailureObservation | None = None


async def observe_terminal_run(
    graphql: GraphQLExecutor,
    run: BridgeRun,
    *,
    app_prefixes: Sequence[str] = (),
) -> TerminalRunDetails:
    """fenced 쓰기 전 실행한다. 첫 단계 실패와 종료 사유를 최대 2천 이벤트에서 읽는다."""
    cursor: str | None = None
    selected: Mapping[str, Any] | None = None
    run_failure: Mapping[str, Any] | None = None
    tags: dict[str, str] = {}
    max_runtime = False
    for _ in range(_MAX_PAGES):
        data = await graphql.execute(
            "KtOpsTerminalRun",
            {
                "runId": run.run_id,
                "afterCursor": cursor,
                "limit": _PAGE_SIZE,
                "includeEvents": run.status in ("CANCELED", "FAILURE"),
            },
        )
        result = data.get("pipelineRunOrError")
        if not isinstance(result, dict):
            raise DagsterUnavailable("BAD_TERMINAL_RUN")
        if result.get("__typename") == "RunNotFoundError":
            break
        origin = result.get("repositoryOrigin")
        if (
            result.get("__typename") != "Run"
            or result.get("runId") != run.run_id
            or result.get("jobName") != run.job_name
            or not isinstance(origin, dict)
            or origin.get("repositoryLocationName") != run.location
        ):
            raise DagsterUnavailable("BAD_TERMINAL_RUN_SCOPE")
        if cursor is None:
            tags = {
                t["key"]: t["value"]
                for t in (result.get("tags") or [])
                if isinstance(t, dict)
                and isinstance(t.get("key"), str)
                and isinstance(t.get("value"), str)
            }
        if run.status == "SUCCESS":
            break
        page = result.get("eventConnection")
        if not isinstance(page, dict) or not isinstance(page.get("events"), list):
            raise DagsterUnavailable("BAD_TERMINAL_EVENTS")
        for event in page["events"]:
            if not isinstance(event, dict):
                continue
            kind = event.get("__typename")
            if selected is None and kind == "ExecutionStepFailureEvent":
                selected = event
            if kind == "RunFailureEvent":
                run_failure = event
            if run.status == "CANCELED" and kind in ("RunCanceledEvent", "EngineEvent"):
                max_runtime |= str(event.get("message") or "").startswith(_MAX_RUNTIME_MESSAGES)
        if (run.status == "FAILURE" and selected is not None) or max_runtime:
            break
        if not page.get("hasMore"):
            break
        next_cursor = page.get("cursor")
        if not isinstance(next_cursor, str) or next_cursor == cursor:
            raise DagsterUnavailable("BAD_TERMINAL_CURSOR")
        cursor = next_cursor

    trigger_kind, trigger_name = _trigger(tags)
    if run.status == "SUCCESS":
        return TerminalRunDetails(trigger_kind, trigger_name)
    reason = tags.get("dagster/failure_reason", "")
    if run.status == "CANCELED":
        reason = "CANCELED"
    elif reason not in TRANSIENT_RUN_REASONS:
        reason = reason or ("STEP_FAILURE" if selected else "RUN_FAILURE")
    event = selected or run_failure or {}
    error = event.get("error")
    root, sample = _error_details(error) if isinstance(error, Mapping) else (None, None)
    return TerminalRunDetails(
        trigger_kind,
        trigger_name,
        FailureObservation(
            failure_components(
                code_location=run.location,
                job_name=run.job_name,
                failure_reason=reason,
                step_key=event.get("stepKey"),
                error=root,
                app_prefixes=app_prefixes,
            ),
            sample or event.get("message"),
            max_runtime,
        ),
    )


def _trigger(tags: Mapping[str, str]) -> tuple[str, str | None]:
    for kind, key in (
        ("backfill", "dagster/backfill"),
        ("reexecution", "dagster/parent_run_id"),
        ("schedule", "dagster/schedule_name"),
        ("sensor", "dagster/sensor_name"),
    ):
        if tags.get(key):
            return kind, tags[key]
    return "manual", None


def _error_details(error: Mapping[str, Any]) -> tuple[Mapping[str, Any], str | None]:
    detail = dict(error)
    chain = detail.pop("errorChain", [])
    current = detail
    sample = detail.get("message")
    stacks = [detail.get("stack") or []]
    for item in chain[:MAX_CAUSE_DEPTH] if isinstance(chain, list) else ():
        if not isinstance(item, dict) or not isinstance(item.get("error"), dict):
            break
        cause = dict(item["error"])
        current["cause"] = cause
        current = cause
        stacks.append(cause.get("stack") or [])
        sample = current.get("message") or sample
    detail["stack"] = [line for stack in stacks for line in stack if isinstance(line, str)]
    return detail, sample if isinstance(sample, str) else None
