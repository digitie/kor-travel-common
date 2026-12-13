# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Dagster 종료 상세에서 단계 원인·취소 사유·작업 범위를 확인한다."""

import pytest

from kortravelcommon.ops.dagster_bridge import BridgeRun, DagsterUnavailable
from kortravelcommon.ops.failure_observation import observe_terminal_run


class GraphQL:
    def __init__(self, *pages, location="concierge"):
        self.pages = iter(pages)
        self.location = location
        self.calls = []

    async def execute(self, operation, variables):
        assert operation == "KtOpsTerminalRun"
        self.calls.append(variables)
        result = {
            "__typename": "Run",
            "runId": "r1",
            "jobName": "sync",
            "repositoryOrigin": {"repositoryLocationName": self.location},
            "tags": [{"key": "dagster/schedule_name", "value": "nightly"}],
        }
        if variables["includeEvents"]:
            result["eventConnection"] = next(self.pages)
        return {"pipelineRunOrError": result}


def run(status):
    return BridgeRun("r1", "concierge", "sync", status, 20, 10, 19)


@pytest.mark.anyio
async def test_step_cause_across_pages():
    event = {
        "__typename": "ExecutionStepFailureEvent",
        "stepKey": "fetch[item-01].2",
        "message": "step failed",
        "error": {
            "className": "DagsterExecutionStepExecutionError",
            "message": "wrapper",
            "stack": [],
            "errorChain": [
                {
                    "isExplicitLink": True,
                    "error": {
                        "className": "RuntimeError",
                        "message": "underlying error",
                        "stack": ['File "/app/ktc/etl/download.py", line 11, in fetch'],
                    },
                }
            ],
        },
    }
    graphql = GraphQL(
        {"events": [], "hasMore": True, "cursor": "p1"},
        {"events": [event], "hasMore": False},
    )
    detail = await observe_terminal_run(graphql, run("FAILURE"), app_prefixes=("ktc",))
    assert (detail.trigger_kind, detail.trigger_name) == ("schedule", "nightly")
    assert detail.failure is not None
    assert detail.failure.sample_message == "underlying error"
    components = detail.failure.components
    assert components.step_key_normalized == "fetch"
    assert components.root_error_class == "RuntimeError"
    assert components.app_frame == "ktc.etl.download:fetch"
    assert [call["afterCursor"] for call in graphql.calls] == [None, "p1"]


@pytest.mark.anyio
async def test_max_runtime_and_scope_validation():
    graphql = GraphQL(
        {
            "events": [
                {
                    "__typename": "EngineEvent",
                    "message": "Canceling due to exceeding maximum runtime of 60 seconds.",
                }
            ],
            "hasMore": False,
        }
    )
    detail = await observe_terminal_run(graphql, run("CANCELED"))
    assert detail.failure is not None and detail.failure.canceled_by_max_runtime
    with pytest.raises(DagsterUnavailable, match="SCOPE"):
        await observe_terminal_run(GraphQL(location="geo"), run("SUCCESS"))
    graphql = GraphQL()
    success = await observe_terminal_run(graphql, run("SUCCESS"))
    assert success.trigger_kind == "schedule"
    assert success.failure is None and graphql.calls[0]["includeEvents"] is False


@pytest.mark.anyio
async def test_structured_cause_metadata_disambiguates_signature():
    event = {
        "__typename": "ExecutionStepFailureEvent",
        "stepKey": "fetch",
        "failureMetadata": {
            "metadataEntries": [
                {"label": "ops.error_class", "text": "store.errors.UniqueViolation"},
                {"label": "ops.sqlstate", "text": "23505"},
                {"label": "ops.upstream_target", "text": "partner"},
                {"label": "ops.upstream_status", "text": "409"},
                {"label": "ops.upstream_result_code", "text": "Bearer synthetic-secret"},
            ]
        },
    }
    detail = await observe_terminal_run(
        GraphQL({"events": [event], "hasMore": False}),
        run("FAILURE"),
    )
    assert detail.failure is not None
    signature = detail.failure.components
    assert signature.root_error_class == "store.errors.UniqueViolation"
    assert signature.sqlstate == "23505"
    assert signature.upstream == "partner:4xx"
