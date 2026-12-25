# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)

import asyncio
from uuid import UUID

import pytest

from kortravelcommon.dagster_ops import (
    RunAction,
    RunControlError,
    execute_run_action,
    parse_daemon_statuses,
    run_actions,
)

PARENT = UUID("1d012606-4215-4f42-8a97-ef106603899f")
CHILD = UUID("2d012606-4215-4f42-8a97-ef106603899f")


def _run(**overrides):
    return {
        "data": {
            "runOrError": {
                "__typename": "Run",
                "runId": str(PARENT),
                "jobName": "test-job",
                "status": "FAILURE",
                "canTerminate": False,
                "tags": [],
                "repositoryOrigin": {"repositoryLocationName": "geo", "repositoryName": "main"},
                "mode": "default",
                "solidSelection": None,
                "stepKeysToExecute": None,
                "assetSelectionCount": 0,
                "assetCheckSelectionCount": 0,
                **overrides,
            }
        }
    }


def test_daemon_statuses_use_typed_health_and_only_error_classes():
    assert parse_daemon_statuses(None) == []
    assert parse_daemon_statuses({"daemonHealth": {"allDaemonStatuses": {}}}) == []
    statuses = [
        {
            "daemonType": "SCHEDULER",
            "required": True,
            "healthy": False,
            "lastHeartbeatTime": 42,
            "lastHeartbeatErrors": [
                {"className": "SchedulerError", "message": "internal details"},
                {"className": None},
            ],
        },
        {"daemonType": "SENSOR", "required": "true", "healthy": 1, "lastHeartbeatTime": True},
        {"daemonType": "MONITOR", "lastHeartbeatTime": float("inf")},
        {},
    ]
    parsed = parse_daemon_statuses({"daemonHealth": {"allDaemonStatuses": statuses}})
    assert parsed == [
        {
            "daemon_type": "SCHEDULER",
            "required": True,
            "healthy": False,
            "last_heartbeat_time": 42,
            "error_classes": ["SchedulerError"],
        },
        {
            "daemon_type": "SENSOR",
            "required": False,
            "healthy": None,
            "last_heartbeat_time": None,
            "error_classes": [],
        },
        {
            "daemon_type": "MONITOR",
            "required": False,
            "healthy": None,
            "last_heartbeat_time": None,
            "error_classes": [],
        },
    ]


def test_cancel_uses_safe_terminate_policy():
    seen = []

    async def graphql(query, variables):
        if "OperatorRun" in query:
            return _run(status="STARTED", canTerminate=True)
        seen.append(query)
        assert "SAFE_TERMINATE" in query and "MARK_AS_CANCELED_IMMEDIATELY" not in query
        return {
            "data": {
                "terminateRun": {"__typename": "TerminateRunSuccess", "run": {"runId": str(PARENT)}}
            }
        }

    assert asyncio.run(execute_run_action(
        graphql, run_id=PARENT, action=RunAction.CANCEL, location_name="geo",
        repository_name="main")) == PARENT
    assert len(seen) == 1


def test_force_cancel_clears_zombie_started_run():
    """컨테이너가 없어 정상 취소가 실패하는 STARTED run도 강제 종료로 정리할 수 있다(리뷰 F1)."""
    async def graphql(query, _variables):
        if "OperatorRun" in query:
            return _run(status="STARTED", canTerminate=True)
        if "SAFE_TERMINATE" in query:
            return {"data": {"terminateRun": {"__typename": "TerminateRunFailure"}}}
        assert "MARK_AS_CANCELED_IMMEDIATELY" in query
        return {"data": {"terminateRun": {"__typename": "TerminateRunSuccess",
                                          "run": {"runId": str(PARENT)}}}}

    with pytest.raises(RunControlError, match="action_unavailable"):
        asyncio.run(execute_run_action(
            graphql, run_id=PARENT, action=RunAction.CANCEL, location_name="geo",
            repository_name="main"))
    assert asyncio.run(execute_run_action(
        graphql, run_id=PARENT, action=RunAction.FORCE_CANCEL, location_name="geo",
        repository_name="main")) == PARENT
    with pytest.raises(RunControlError, match="action_unavailable"):  # 끝난 run은 아니다
        asyncio.run(execute_run_action(
            lambda q, v: _async(_run(status="SUCCESS")), run_id=PARENT,
            action=RunAction.FORCE_CANCEL, location_name="geo", repository_name="main"))


async def _async(value):
    return value


def test_run_allowed_actions_carry_tier_reason_and_phrase():
    from kortravelcommon.dagster_ops import run_allowed_actions

    running = run_allowed_actions("STARTED", run_id=str(PARENT), can_terminate=True,
                                  has_app_state=False)
    assert [(a["action"], a["tier"], a["disabled_reason"]) for a in running] == [
        ("run.cancel", 2, None), ("run.force_terminate", 3, None),
        ("run.reexecute", 1, "NOT_FAILED")]
    stuck = run_allowed_actions("STARTED", run_id=str(PARENT), can_terminate=False,
                                has_app_state=False)
    assert [a["disabled_reason"] for a in stuck] == ["NOT_TERMINABLE", None, "NOT_FAILED"]
    assert running[1]["confirm_phrase"] == str(PARENT)[:8]
    canceling = run_allowed_actions("CANCELING", run_id=str(PARENT), can_terminate=False,
                                    has_app_state=False)
    assert [a["disabled_reason"] for a in canceling] == ["NOT_TERMINABLE", None, "NOT_FAILED"]
    failed = run_allowed_actions("FAILURE", run_id=str(PARENT), can_terminate=False,
                                 has_app_state=True)
    assert [a["disabled_reason"] for a in failed] == ["NOT_RUNNING", "NOT_RUNNING", "APP_STATE"]
    from kortravelcommon.ops.models import OpsAllowedAction

    for entry in running + canceling + failed:
        OpsAllowedAction.model_validate(entry)


def test_force_cancel_uses_native_policy():
    async def graphql(query, variables):
        if "OperatorRun" in query:
            return _run(status="CANCELING", canTerminate=False)
        assert "MARK_AS_CANCELED_IMMEDIATELY" in query
        assert variables == {"runId": str(PARENT)}
        return {
            "data": {
                "terminateRun": {"__typename": "TerminateRunSuccess", "run": {"runId": str(PARENT)}}
            }
        }

    assert (
        asyncio.run(
            execute_run_action(
                graphql,
                run_id=PARENT,
                action=RunAction.FORCE_CANCEL,
                location_name="geo",
                repository_name="main",
            )
        )
        == PARENT
    )


def test_reexecution_replays_config_with_same_request_id():
    request_ids = []

    async def graphql(query, variables):
        if "OperatorRun" in query:
            return _run(stepKeysToExecute=["stage-a", "stage-b"])
        if "ActiveRetry" in query:
            return {"data": {"runsOrError": {"__typename": "Runs", "results": []}}}
        if "ReplayConfig" in query:
            return {
                "data": {
                    "runOrError": {
                        "__typename": "Run",
                        "runId": str(PARENT),
                        "runConfig": {"ops": {}},
                        "status": "FAILURE",
                        "repositoryOrigin": {
                            "repositoryLocationName": "geo",
                            "repositoryName": "main",
                        },
                    }
                }
            }
        if "OperatorFullPlan" in query:
            assert variables == {
                "pipeline": {
                    "repositoryLocationName": "geo",
                    "repositoryName": "main",
                    "pipelineName": "test-job",
                },
                "config": {"ops": {}},
            }
            return {
                "data": {
                    "executionPlanOrError": {
                        "__typename": "ExecutionPlan",
                        "steps": [{"key": "stage-b"}, {"key": "stage-a"}],
                    }
                }
            }
        assert "launchIdempotentRun" in query
        request_ids.append(UUID(variables["requestId"]))
        params = variables["params"]
        assert params["selector"] == {
            "repositoryLocationName": "geo",
            "repositoryName": "main",
            "jobName": "test-job",
        }
        assert params["runConfigData"] == {"ops": {}}
        assert {"key": "kortravel/operator-source-run", "value": str(PARENT)} in params[
            "executionMetadata"
        ]["tags"]
        return {
            "data": {
                "launchIdempotentRun": {
                    "__typename": "IdempotentLaunchRunSuccess",
                    "run": {"runId": str(CHILD)},
                }
            }
        }

    async def request():
        return await execute_run_action(
            graphql,
            run_id=PARENT,
            action=RunAction.REEXECUTE,
            location_name="geo",
            repository_name="main",
        )

    async def concurrent():
        return await asyncio.gather(request(), request())

    assert asyncio.run(concurrent()) == [CHILD, CHILD]
    assert len(set(request_ids)) == 1


@pytest.mark.parametrize(
    "children,blocked",
    [
        ([{"runId": "a", "status": "SUSPENDED"}], True),
        ([{"runId": "a", "status": "FAILURE"}, {"runId": "b", "status": "QUEUED"}], True),
        ([{"runId": "a"}], True),
        ([{"runId": "a", "status": "FAILURE"}, {"runId": "b", "status": "CANCELED"}], False),
    ],
)
def test_unfinished_child_blocks_reexecution(children, blocked):
    seen = []

    async def graphql(query, variables):
        if "OperatorRun" in query:
            return _run()
        if "ActiveRetry" in query:
            assert "statuses" not in query  # 옛 Dagster는 모르는 상태가 든 조건을 거절한다
            return {"data": {"runsOrError": {"__typename": "Runs", "results": children}}}
        seen.append(query)
        return {"data": {"runOrError": {"__typename": "PythonError"}}}

    with pytest.raises(RunControlError) as raised:
        asyncio.run(
            execute_run_action(
                graphql,
                run_id=PARENT,
                action=RunAction.REEXECUTE,
                location_name="geo",
                repository_name="main",
            )
        )
    assert (str(raised.value.code) == "action_unavailable") is blocked
    assert bool(seen) is not blocked


@pytest.mark.parametrize(
    "overrides,code",
    [
        ({"repositoryOrigin": {"repositoryName": "wrong"}}, "run_not_found"),
        ({"tags": [{"key": "geo.load_job"}]}, "action_unavailable"),
        ({"tags": [{"key": "dagster/partition"}]}, "action_unavailable"),
        ({"solidSelection": ["step"]}, "action_unavailable"),
        ({"stepKeysToExecute": ["step", None]}, "action_unavailable"),
        ({"assetSelectionCount": 1}, "action_unavailable"),
        ({"status": "CANCELED"}, "action_unavailable"),
    ],
)
def test_unsupported_reexecution_never_queries_config_or_mutates(overrides, code):
    async def graphql(query, _variables):
        assert "OperatorRun" in query
        return _run(**overrides)

    with pytest.raises(RunControlError, match=code):
        asyncio.run(
            execute_run_action(
                graphql,
                run_id=PARENT,
                action=RunAction.REEXECUTE,
                location_name="geo",
                repository_name="main",
                app_state_tags="geo.load_job",
            )
        )


@pytest.mark.parametrize(
    "action,location,tags,code",
    [
        ("cancel", "geo", (), "action_unavailable"),
        (RunAction.REEXECUTE, "", (), "dagster_error"),
        (RunAction.REEXECUTE, "geo", {".dagster/state"}, "dagster_error"),
    ],
)
def test_invalid_control_parameters_fail_closed(action, location, tags, code):
    async def graphql(_query, _variables):
        pytest.fail("invalid action unexpectedly queried Dagster")

    with pytest.raises(RunControlError, match=code):
        asyncio.run(
            execute_run_action(
                graphql,
                run_id=PARENT,
                action=action,
                location_name=location,
                repository_name="main",
                app_state_tags=tags,
            )
        )


def test_cancelled_run_needs_worker_stop_confirmation():
    assert run_actions("CANCELED", can_terminate=False, has_app_state=False) == ()


def test_suspended_run_can_be_cancelled():
    assert run_actions("SUSPENDED", can_terminate=True, has_app_state=False) == (
        RunAction.CANCEL,
        RunAction.FORCE_CANCEL,
    )
