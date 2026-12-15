# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Dagster 종료 상세에서 단계 원인·취소 사유·작업 범위를 확인한다."""

import pytest

from kortravelcommon.ops.dagster_bridge import BridgeRun, DagsterUnavailable
from kortravelcommon.ops.failure_observation import observe_terminal_run


class GraphQL:
    def __init__(self, *pages, location="concierge", repository=None):
        self.pages = iter(pages)
        self.location = location
        self.repository = repository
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
        if self.repository is not None:
            result["repositoryOrigin"]["repositoryName"] = self.repository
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


@pytest.mark.anyio
@pytest.mark.parametrize("repository", [None, "other", "", 1])
async def test_expected_repository_is_mandatory_on_each_page(repository):
    graphql = GraphQL({"events": [], "hasMore": True, "cursor": "more"}, repository=repository)
    with pytest.raises(DagsterUnavailable, match="SCOPE"):
        await observe_terminal_run(graphql, run("FAILURE"), expected_repository="repo")
    assert len(graphql.calls) == 1


@pytest.mark.anyio
async def test_only_matching_failure_events_and_exact_terminal_identity():
    from dataclasses import replace

    other = {"__typename": "ExecutionStepFailureEvent", "runId": "r2", "stepKey": "foreign"}
    graphql = GraphQL(
        {"events": [other], "hasMore": True, "cursor": "more"},
        {"events": [other | {"runId": "r1", "stepKey": "local"}], "hasMore": False},
        repository="repo",
    )
    with pytest.raises(DagsterUnavailable, match="EVENT_SCOPE"):
        await observe_terminal_run(graphql, run("FAILURE"), expected_repository="repo")
    assert len(graphql.calls) == 1
    detail = await observe_terminal_run(graphql, run("FAILURE"), expected_repository="repo")
    assert detail.failure is not None
    assert detail.failure.components.step_key_normalized == "local"
    assert len(graphql.calls) == 2
    for override in ({"run_id": "r2"}, {"job_name": "other"}, {"location": "other"}):
        with pytest.raises(DagsterUnavailable, match="SCOPE"):
            await observe_terminal_run(
                GraphQL(repository="repo"), replace(run("SUCCESS"), **override),
                expected_repository="repo",
            )


@pytest.mark.anyio
@pytest.mark.parametrize("page", [None, {}, {"events": None}, {"events": [{}]}])
async def test_scoped_missing_terminal_events_cannot_fall_back_to_a_completed_run(page):
    from kortravelcommon.ops.failure_observation import TerminalRunScopeMismatch

    with pytest.raises(TerminalRunScopeMismatch, match="EVENT_SCOPE"):
        await observe_terminal_run(
            GraphQL(page, repository="repo"), run("FAILURE"), expected_repository="repo",
        )
