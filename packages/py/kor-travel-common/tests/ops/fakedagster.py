# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""브리지 시험용 가짜 Dagster GraphQL — 명명 operation 두 개의 응답 모양만 흉내 낸다."""

from __future__ import annotations

import base64
import json
from typing import Any


def _cursor(storage_id: int) -> str:
    raw = json.dumps({"type": "STORAGE_ID", "value": storage_id})
    return base64.b64encode(raw.encode()).decode()


def _parse(cursor: str | None) -> int:
    if not cursor:
        return -1
    return int(json.loads(base64.b64decode(cursor))["value"])


class FakeDagster:
    def __init__(self) -> None:
        self.runs: dict[str, dict[str, Any]] = {}
        self.events: dict[str, list[tuple[int, dict[str, Any]]]] = {}
        self.next_id = 1
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def add_run(self, run_id: str, *, location: str, job: str, status: str, t: float) -> None:
        self.runs[run_id] = {
            "runId": run_id, "jobName": job, "status": status, "updateTime": t,
            "startTime": t, "endTime": t if status in ("SUCCESS", "FAILURE", "CANCELED") else None,
            "repositoryOrigin": {"repositoryLocationName": location, "repositoryName": "__repo__"},
            "_tag": location,
            "_created": len(self.runs),
        }
        self.events.setdefault(run_id, [])

    def set_status(self, run_id: str, status: str, t: float) -> None:
        self.runs[run_id].update(status=status, updateTime=t, endTime=t)

    def add_event(self, run_id: str, event_type: str, step_key: str | None, ts_ms: int,
                  level: str = "INFO", error_class: str | None = None) -> None:
        event: dict[str, Any] = {
            "__typename": "ExecutionStepFailureEvent" if error_class else "LogMessageEvent",
            "runId": run_id, "message": f"{event_type} {step_key}", "timestamp": str(ts_ms),
            "level": level, "stepKey": step_key, "eventType": event_type,
        }
        if error_class:
            event["error"] = {"className": error_class}
        self.events[run_id].append((self.next_id, event))
        self.next_id += 1

    async def execute(self, operation: str, variables: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((operation, variables))
        if operation == "KtOpsRunsUpdatedSince":
            flt = variables["filter"]
            tag = flt["tags"][0]["value"]
            # 실제 Dagster처럼 run id(생성) 역순, cursor = 앞 쪽 마지막 runId
            ordered = sorted(self.runs.values(), key=lambda r: -r["_created"])
            cursor = variables.get("cursor")
            if cursor is not None:
                ordered = [r for r in ordered if r["_created"] < self.runs[cursor]["_created"]]
            results = [
                {k: v for k, v in r.items() if not k.startswith("_")}
                for r in ordered
                if r["updateTime"] > flt["updatedAfter"] and r["_tag"] == tag
            ][: variables["limit"]]
            return {"runsOrError": {"__typename": "Runs", "results": results}}
        if operation == "KtOpsRunEvents":
            run_id = variables["runId"]
            if run_id not in self.events:
                return {"logsForRun": {"__typename": "RunNotFoundError", "message": "x"}}
            after = _parse(variables.get("afterCursor"))
            rows = [(i, e) for i, e in self.events[run_id] if i > after]
            page = rows[: variables["limit"]]
            last = page[-1][0] if page else after
            return {
                "logsForRun": {
                    "__typename": "EventConnection",
                    "events": [e for _, e in page],
                    "cursor": _cursor(last) if last >= 0 else None,
                    "hasMore": len(rows) > len(page),
                }
            }
        raise AssertionError(operation)
