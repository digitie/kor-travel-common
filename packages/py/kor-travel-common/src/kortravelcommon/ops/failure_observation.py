# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Dagster의 종료 실행 정보에서 공용 실패 서명 입력을 구한다."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

from ..dagster_run_scope import matches_run, matches_run_events
from .dagster_bridge import DagsterUnavailable
from .failure_store import FailureObservation
from .redaction import redact_text
from .signature import (
    MAX_CAUSE_DEPTH,
    TRANSIENT_RUN_REASONS,
    failure_components,
    upstream_component,
)

if TYPE_CHECKING:
    from .dagster_bridge import BridgeRun, GraphQLExecutor

_PAGE_SIZE = 100
_MAX_PAGES = 20
_MAX_RUNTIME_MESSAGES = (
    "Canceling due to exceeding maximum runtime of ",
    "Exceeded maximum runtime of ",
)


class TerminalRunScopeMismatch(DagsterUnavailable):
    """검토한 실행과 다른 응답은 일반 상세 장애의 단서 대체 경로에서 제외한다."""


@dataclass(frozen=True)
class TerminalRunDetails:
    trigger_kind: str = "manual"
    trigger_name: str | None = None
    failure: FailureObservation | None = None


def capture_failure_hint(
    hint: dict[str, Any],
    events: list[dict[str, Any]],
    cursor: str | None,
) -> None:
    """기본 로그를 읽는 동안 첫 실패가 있는 쪽과 최소 단서를 보존한다."""
    for event in events:
        event_type = event.get("eventType")
        if not isinstance(event_type, str):
            continue
        message = str(event.get("message") or "")
        if event_type in {"ENGINE_EVENT", "RUN_CANCELED", "PIPELINE_CANCELED"}:
            if message.startswith(_MAX_RUNTIME_MESSAGES):
                hint["max_runtime"] = True
        kind = {
            "STEP_FAILURE": "step",
            "RUN_FAILURE": "run_failure",
            "PIPELINE_FAILURE": "run_failure",
        }.get(event_type)
        if kind is None or kind in hint:
            continue
        error = event.get("error")
        hint[kind] = {
            "page_cursor": cursor,
            "stepKey": str(event.get("stepKey") or "")[:256],
            "message": redact_text(message.replace(chr(0), ""))[:300],
            "error": {"className": str(error.get("className") or "")[:256]}
            if isinstance(error, dict)
            else None,
        }


async def observe_terminal_run(
    graphql: GraphQLExecutor,
    run: BridgeRun,
    *,
    expected_repository: str | None = None,
    app_prefixes: Sequence[str] = (),
    hint: Mapping[str, Any] | None = None,
) -> TerminalRunDetails:
    """fenced 쓰기 전 실행한다. 실패가 관측된 쪽을 먼저 읽고 진단의 조회량을 제한한다."""
    if expected_repository is not None and (
        not isinstance(run.run_id, str) or not run.run_id.strip()
    ):
        raise DagsterUnavailable("BAD_TERMINAL_RUN_SCOPE")
    hint = hint or {}
    known = hint.get("step") or hint.get("run_failure")
    cursor = known.get("page_cursor") if known else None
    selected: Mapping[str, Any] | None = None
    run_failure: Mapping[str, Any] | None = None
    tags: dict[str, str] = {}
    max_runtime = bool(hint.get("max_runtime"))
    for _ in range(_MAX_PAGES):
        data = await graphql.execute(
            "KtOpsTerminalRun",
            {
                "runId": run.run_id,
                "afterCursor": cursor,
                "limit": _PAGE_SIZE,
                "includeEvents": run.status in ("CANCELED", "FAILURE") and not max_runtime,
            },
        )
        result = data.get("pipelineRunOrError")
        if not isinstance(result, dict):
            raise DagsterUnavailable("BAD_TERMINAL_RUN")
        if result.get("__typename") == "RunNotFoundError":
            break
        if expected_repository is None:
            origin = result.get("repositoryOrigin")
            in_scope = (
                result.get("runId") == run.run_id
                and isinstance(origin, dict)
                and origin.get("repositoryLocationName") == run.location
            )
        else:
            in_scope = matches_run(
                result,
                location=run.location,
                repository=expected_repository,
                expected_run_id=run.run_id,
            )
        if (
            result.get("__typename") != "Run"
            or result.get("jobName") != run.job_name
            or not in_scope
        ):
            if expected_repository is not None and result.get("__typename") == "Run":
                raise TerminalRunScopeMismatch("BAD_TERMINAL_RUN_SCOPE")
            raise DagsterUnavailable("BAD_TERMINAL_RUN_SCOPE")
        if not tags:
            tags = {
                t["key"]: t["value"]
                for t in (result.get("tags") or [])
                if isinstance(t, dict)
                and isinstance(t.get("key"), str)
                and isinstance(t.get("value"), str)
            }
        if run.status == "SUCCESS" or max_runtime:
            break
        page = result.get("eventConnection")
        if expected_repository is not None and (
            not isinstance(page, dict) or not matches_run_events(page.get("events"), run.run_id)
        ):
            raise TerminalRunScopeMismatch("BAD_TERMINAL_EVENT_SCOPE")
        if not isinstance(page, dict) or not isinstance(page.get("events"), list):
            raise DagsterUnavailable("BAD_TERMINAL_EVENTS")
        for event in page["events"]:
            if not isinstance(event, dict) or event.get("runId", run.run_id) != run.run_id:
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

    return _terminal_details(
        run,
        tags,
        selected or hint.get("step"),
        run_failure or hint.get("run_failure"),
        max_runtime,
        app_prefixes,
    )


def terminal_details_from_hint(run: BridgeRun, hint: Mapping[str, Any]) -> TerminalRunDetails:
    """상세 조회 오류 때도 기본 원장 전진과 확보한 실패 단서를 보존한다."""
    return _terminal_details(
        run,
        {},
        hint.get("step"),
        hint.get("run_failure"),
        bool(hint.get("max_runtime")),
        (),
    )


def _terminal_details(
    run: BridgeRun,
    tags: Mapping[str, str],
    selected: Mapping[str, Any] | None,
    run_failure: Mapping[str, Any] | None,
    max_runtime: bool,
    app_prefixes: Sequence[str],
) -> TerminalRunDetails:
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
    metadata = _cause_metadata(event)
    components = failure_components(
        code_location=run.location,
        job_name=run.job_name,
        failure_reason=reason,
        step_key=event.get("stepKey"),
        error=root,
        sqlstate=metadata.get("ops.sqlstate"),
        upstream=upstream_component(
            metadata.get("ops.upstream_target"),
            status=int(metadata["ops.upstream_status"])
            if "ops.upstream_status" in metadata
            else None,
            result_code=metadata.get("ops.upstream_result_code"),
        ),
        app_prefixes=app_prefixes,
    )
    if qualified_class := metadata.get("ops.error_class"):
        components = replace(components, root_error_class=qualified_class)
    return TerminalRunDetails(
        trigger_kind,
        trigger_name,
        FailureObservation(components, sample or event.get("message"), max_runtime),
    )


_CAUSE_FIELDS = {
    "ops.error_class": r"[A-Za-z_][A-Za-z0-9_.]{0,199}",
    "ops.sqlstate": r"[0-9A-Z]{5}",
    "ops.upstream_target": r"[a-z][a-z0-9_-]{0,63}",
    "ops.upstream_status": r"[1-5][0-9]{2}",
    "ops.upstream_result_code": r"[A-Za-z0-9_.-]{1,32}",
}


def _cause_metadata(event: Mapping[str, Any]) -> dict[str, str]:
    """앱이 실패 원인에 구조화해 남긴 값만 사용한다. 원문과 주변 호출은 추론하지 않는다."""
    metadata = event.get("failureMetadata")
    entries = metadata.get("metadataEntries") if isinstance(metadata, Mapping) else None
    result = {}
    for entry in entries if isinstance(entries, list) else ():
        if not isinstance(entry, dict) or not isinstance(entry.get("label"), str):
            continue
        label = entry["label"]
        value = entry.get("text")
        if (
            label in _CAUSE_FIELDS
            and isinstance(value, str)
            and re.fullmatch(_CAUSE_FIELDS[label], value)
        ):
            result[label] = value
    return result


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
