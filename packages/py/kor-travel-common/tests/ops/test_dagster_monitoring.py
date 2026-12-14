# SPDX-License-Identifier: GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-geo@bd558ad3 src/kortravelgeo/api/ops_bridge.py
# Derived-From: kor-travel-transport@25415235 backend/app/core/ops_bridge.py
# Derived-From: 종료 실행 관측 정책
# Modified: 2026-12-14 — 실패 선택·서명·재시도 경계를 독립적으로 검증한다.
"""두 앱의 종료 관측 계약을 DB 없이 검증한다."""

import asyncio
import base64
import json
from unittest.mock import AsyncMock

import pytest

from kortravelcommon.dagster_monitoring import (
    TerminalRunMonitor,
    canceled_by_max_runtime,
    run_facts,
    run_failure_components,
    run_trigger,
)
from kortravelcommon.ops.dagster_bridge import BridgeRun, DagsterUnavailable

RUN = BridgeRun("r", "loc", "job", "FAILURE", None, 10, 15)


def test_trigger_priority_and_actor_privacy():
    tags = {"dagster/parent_run_id": "parent", "kortravel/action_id": "private"}
    assert run_trigger({}) == ("manual", None)
    assert run_trigger({"dagster/parent_run_id": "parent"}) == ("reexecution", "parent")
    assert run_trigger(tags) == ("action", None)
    tags["dagster/sensor_name"] = "sensor"
    assert run_trigger(tags) == ("sensor", "sensor")
    tags["dagster/schedule_name"] = "daily"
    assert run_trigger(tags) == ("schedule", "daily")


def test_first_step_last_run_and_deepest_app_frame():
    cause = {"className": "DbError", "stack": ['File "/src/app/db.py", line 2, in save']}
    step = {
        "__typename": "ExecutionStepFailureEvent",
        "stepKey": "fetch[secret]",
        "error": {"stack": ['File "/src/app/job.py", line 1, in run'], "cause": cause},
    }
    last = {"__typename": "RunFailureEvent", "error": {"className": "Other"}}
    events = [{"__typename": "RunFailureEvent"}, step, {**step, "stepKey": "later"}, last]
    node = {"__typename": "Run", "eventConnection": {"events": events}}
    facts = run_facts(RUN, {"runOrError": node})
    assert facts.job_key == "loc:job"
    assert facts.step_failure is step and facts.run_failure is last
    result = run_failure_components(
        facts, app_prefixes=("app",), sqlstate=lambda e: "57014" if e["cause"] == cause else ""
    )
    assert result.failure_reason == "STEP_FAILURE"
    assert result.step_key_normalized == "fetch"
    assert result.sqlstate == "57014"
    assert result.app_frame == "app.db:save"


@pytest.mark.parametrize("raw,expected", [("5", True), ("5.001", False), ("invalid", False)])
def test_timeout_boundary_and_explicit_missing_end(raw, expected):
    node = {
        "__typename": "Run",
        "status": "CANCELED",
        "tags": [{"key": "dagster/max_runtime", "value": raw}],
    }
    facts = run_facts(RUN, {"runOrError": node})
    assert facts.duration_ms == 5000
    assert canceled_by_max_runtime(facts) is expected
    result = run_failure_components(facts, app_prefixes=(), sqlstate=lambda _: "")
    assert result.failure_reason == "CANCELED"
    node["endTime"] = None
    assert not canceled_by_max_runtime(run_facts(RUN, {"runOrError": node}))
    assert run_facts(RUN, {}).status == RUN.status


def test_tail_retries_survive_rollback_without_caching_events():
    monitor = TerminalRunMonitor(unavailable_retries=3)
    graphql = AsyncMock()
    cursor = base64.b64encode(b'{"type":"STORAGE_ID","value":3100}').decode()
    metadata = {"__typename": "Run", "parentRunId": "p"}
    node = {**metadata, "eventConnection": {"events": ["private"]}}

    def load(events):
        graphql.execute.return_value = {
            "logsForRun": {"__typename": "EventConnection", "events": events}
        }
        asyncio.run(
            monitor.load_tail(
                graphql, "Tail", run_id="r", node=node, cursor=cursor, limit=1000
            )
        )

    with pytest.raises(DagsterUnavailable, match="RUN_TAIL_UNAVAILABLE"):
        load(None)
    assert monitor.fallback("r") is None
    assert monitor.fallback("other") is None
    assert monitor.fallback("r") is None
    assert monitor.fallback("r") == {"runOrError": metadata}
    load(["private"])
    operation, variables = graphql.execute.await_args.args
    assert operation == "Tail"
    assert variables["runId"] == "r" and variables["limit"] == 1000
    assert json.loads(base64.b64decode(variables["afterCursor"]))["value"] == 2100
    assert node["eventConnection"]["events"] == ["private"]
    assert monitor.fallback("r") == {"runOrError": metadata}
    assert monitor.fallback("other") is None
    assert monitor.fallback("other") == {"runOrError": None}
    monitor.batch_committed()
    assert monitor.fallback("r") is None
    assert monitor.fallback("r") is None
    assert monitor.fallback("r") == {"runOrError": None}
