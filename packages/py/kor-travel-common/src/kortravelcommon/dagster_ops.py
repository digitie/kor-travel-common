# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)

"""Dagster 운영 UI의 상태 조회 및 실행 단위 제어 계약."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterable
from enum import StrEnum
from typing import Any, TypedDict
from uuid import NAMESPACE_URL, UUID, uuid5

from .dagster_diagnostics import TERMINAL_RUN_STATUSES, UNFINISHED_RUN_STATUSES

GraphQL = Callable[[str, dict[str, object]], Awaitable[dict[str, Any]]]
"""Dagster에 질의를 보내고 응답 본문 전체(``{"data": …, "errors": …}``)를 돌려주는 앱의 함수.

``data`` 안쪽만 돌려주지 않는다. 공용 코드가 ``errors``를 보고 일부만 성공한 응답을 가려낸다.
"""


class GraphQLShapeError(TypeError):
    """앱의 GraphQL 함수가 응답 본문 전체를 돌려주지 않았다. 연결부를 고쳐야 한다."""

    def __init__(self) -> None:
        super().__init__(
            "graphql 함수는 Dagster 응답 본문 전체({'data': …, 'errors': …})를 돌려줘야 합니다. "
            "data 안쪽만 돌려주고 있는지 확인하세요."
        )


class GraphQLResponseError(RuntimeError):
    """Dagster가 전부 또는 일부를 오류로 답했다. 원문에는 내부 주소가 있을 수 있어 싣지 않는다."""

    def __init__(self) -> None:
        super().__init__("Dagster가 질의에 오류로 답했습니다.")


def graphql_body(payload: Any) -> dict[str, Any]:
    """응답 본문 전체인지 확인한다. ``data`` 안쪽만 왔으면 `GraphQLShapeError`다."""
    if not isinstance(payload, dict) or not {"data", "errors"} & payload.keys():
        raise GraphQLShapeError
    return payload


def graphql_data(payload: Any) -> dict[str, Any]:
    """응답 본문에서 ``data``를 꺼낸다. 일부라도 실패했으면 `GraphQLResponseError`다."""
    body = graphql_body(payload)
    if body.get("errors") or not isinstance(body.get("data"), dict):
        raise GraphQLResponseError
    found: dict[str, Any] = body["data"]
    return found


DAEMON_HEALTH_FIELDS = """
  instance {
    daemonHealth {
      allDaemonStatuses {
        daemonType required healthy lastHeartbeatTime
        lastHeartbeatErrors { className }
      }
    }
  }
"""

_RUN = """
query DagsterOperatorRun($runId: ID!) {
  runOrError(runId: $runId) {
    __typename
    ... on Run {
      runId status canTerminate jobName
      mode solidSelection stepKeysToExecute assetSelectionCount assetCheckSelectionCount
      repositoryOrigin { repositoryLocationName repositoryName }
      tags { key }
    }
  }
}
"""

_ACTIVE_CHILDREN = """
query DagsterOperatorActiveRetry($parentId: String!) {
  runsOrError(filter: {
    tags: [{key: "dagster/parent_run_id", value: $parentId}]
  }, limit: 100) {
    __typename
    ... on Runs { results { runId status } }
  }
}
"""

_TERMINATE = """
mutation DagsterOperatorTerminate($runId: String!) {
  terminateRun(runId: $runId, terminatePolicy: %s) {
    __typename
    ... on TerminateRunSuccess { run { runId } }
  }
}
"""
_CANCEL = _TERMINATE % "SAFE_TERMINATE"
_FORCE_CANCEL = _TERMINATE % "MARK_AS_CANCELED_IMMEDIATELY"

_REEXECUTE_INPUT = """
query DagsterOperatorReplayConfig($runId: ID!) {
  runOrError(runId: $runId) {
    __typename
    ... on Run {
      runId status runConfig
      repositoryOrigin { repositoryLocationName repositoryName }
    }
  }
}
"""

_FULL_PLAN = """
query DagsterOperatorFullPlan($pipeline: PipelineSelector!, $config: RunConfigData) {
  executionPlanOrError(pipeline: $pipeline, mode: "default", runConfigData: $config) {
    __typename
    ... on ExecutionPlan { steps { key } }
  }
}
"""

_REEXECUTE = """
mutation DagsterOperatorReexecute($requestId: String!, $params: ExecutionParams!) {
  launchIdempotentRun(requestId: $requestId, executionParams: $params) {
    __typename
    ... on IdempotentLaunchRunSuccess { run { runId } }
  }
}
"""

_LINEAGE_TAGS = frozenset(
    {
        "dagster/partition",
        "dagster/partition_set",
        "dagster/backfill",
        "dagster/root_run_id",
        "dagster/parent_run_id",
    }
)


class RunAction(StrEnum):
    CANCEL = "cancel"
    FORCE_CANCEL = "force-cancel"
    REEXECUTE = "reexecute"


OPS_RUN_ACTION_NAMES: dict[RunAction, str] = {
    RunAction.CANCEL: "run.cancel",
    RunAction.FORCE_CANCEL: "run.force_terminate",
    RunAction.REEXECUTE: "run.reexecute",
}
"""운영 콘솔 동작 이름(설계 §4.9) — tier는 `ops.actions.DEFAULT_ACTION_TIERS`."""

_CANCELABLE = frozenset({"QUEUED", "STARTING", "STARTED", "SUSPENDED"})
_IN_PROGRESS = UNFINISHED_RUN_STATUSES


class RunControlError(RuntimeError):
    """실제 GraphQL 오류 본문 없이 운영 API가 반환할 오류 분류."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _record(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


class DaemonStatus(TypedDict):
    daemon_type: str
    required: bool
    healthy: bool | None
    last_heartbeat_time: float | None
    error_classes: list[str]


def parse_daemon_statuses(instance: object) -> list[DaemonStatus]:
    """앱의 공용 운영 화면에 데몬 상태와 오류 유형만 전달한다."""
    statuses = _record(_record(instance).get("daemonHealth")).get("allDaemonStatuses")
    if not isinstance(statuses, list):
        return []
    result: list[DaemonStatus] = []
    for status in statuses:
        daemon = _record(status)
        name = daemon.get("daemonType")
        if not isinstance(name, str) or not name:
            continue
        healthy = daemon.get("healthy")
        heartbeat = daemon.get("lastHeartbeatTime")
        errors = daemon.get("lastHeartbeatErrors")
        error_classes = []
        if isinstance(errors, list):
            for error in errors:
                error_class = _record(error).get("className")
                if isinstance(error_class, str) and error_class:
                    error_classes.append(error_class)
        result.append(
            DaemonStatus(
                daemon_type=name,
                required=daemon.get("required") is True,
                healthy=healthy if isinstance(healthy, bool) else None,
                last_heartbeat_time=(
                    float(heartbeat)
                    if isinstance(heartbeat, int | float)
                    and not isinstance(heartbeat, bool)
                    and abs(heartbeat) <= 8.64e12
                    else None
                ),
                error_classes=error_classes,
            )
        )
    return result


def _result(payload: dict[str, Any], field: str) -> dict[str, Any]:
    value = _record(_record(payload.get("data")).get(field))
    if payload.get("errors") or not value:
        raise RunControlError("dagster_error")
    return value


def supports_full_reexecution(run: dict[str, Any], tag_keys: Iterable[str]) -> bool:
    """선택 범위와 파티션을 잃을 수 있는 실행은 전체 재실행 대상에서 뺀다."""
    return (
        run.get("mode") == "default"
        and "solidSelection" in run
        and run["solidSelection"] is None
        and "stepKeysToExecute" in run
        and (
            run["stepKeysToExecute"] is None
            or (
                isinstance(run["stepKeysToExecute"], list)
                and all(isinstance(step, str) for step in run["stepKeysToExecute"])
            )
        )
        and type(run.get("assetSelectionCount")) is int
        and run["assetSelectionCount"] == 0
        and type(run.get("assetCheckSelectionCount")) is int
        and run["assetCheckSelectionCount"] == 0
        and _LINEAGE_TAGS.isdisjoint(tag_keys)
    )


def run_actions(status: str, *, can_terminate: bool, has_app_state: bool) -> tuple[RunAction, ...]:
    """현재 확인한 상태에서 가능한 작업을 돌려준다.

    - 정상 취소(`CANCEL`, Dagster `SAFE_TERMINATE`): 대기·실행 중이고 Dagster가 종료를 허락할 때.
      run worker에 종료 신호를 보내고 정리를 기다린다 — run은 `CANCELING`을 거쳐 `CANCELED`가 된다.
    - 강제 종료(`FORCE_CANCEL`, `MARK_AS_CANCELED_IMMEDIATELY`): 끝나지 않은 모든 run. 먼저 정상
      취소를 쓰고, 그것이 멈추거나(`CANCELING`에 머묾) 실패했을 때(컨테이너가 이미 없는 좀비
      `STARTED` — launcher가 종료를 거절한다) 쓴다. worker 정리를 기다리지 않고 기록만
      `CANCELED`로 바꾸므로 worker가 살아 있을 수 있다(tier 3, 확인 문구).
    - 재실행(`REEXECUTE`): 앱 상태를 갖지 않는 실패 run 전체.
    """
    if status in _IN_PROGRESS:
        if status in _CANCELABLE and can_terminate:
            return (RunAction.CANCEL, RunAction.FORCE_CANCEL)
        return (RunAction.FORCE_CANCEL,)
    if status == "FAILURE" and not has_app_state:
        return (RunAction.REEXECUTE,)
    return ()


def run_allowed_actions(
    status: str, *, run_id: str, can_terminate: bool, has_app_state: bool
) -> list[dict[str, object]]:
    """run 상세의 `allowed_actions`(설계 §4.3 `OpsAllowedAction` 모양) — 세 동작을 늘 싣고,
    지금 못 하는 것은 `disabled_reason`으로 보인다(목록에 없는 동작은 UI가 숨긴다).

    사유 코드: `NOT_RUNNING`(끝난 run), `NOT_TERMINABLE`(진행 중이지만 Dagster가 정상 종료를
    허락하지 않음 — 강제 종료를 쓴다), `NOT_FAILED`·`APP_STATE`(재실행 불가). 역할 판정은 앱이
    이 목록을 걸러서 한다.
    """
    from .ops.actions import DEFAULT_ACTION_TIERS, force_terminate_phrase

    available = run_actions(status, can_terminate=can_terminate, has_app_state=has_app_state)
    reasons = {
        RunAction.CANCEL: "NOT_TERMINABLE" if status in _IN_PROGRESS else "NOT_RUNNING",
        RunAction.FORCE_CANCEL: "NOT_RUNNING",
        RunAction.REEXECUTE: "APP_STATE" if status == "FAILURE" else "NOT_FAILED",
    }
    result: list[dict[str, object]] = []
    for action, name in OPS_RUN_ACTION_NAMES.items():
        entry: dict[str, object] = {
            "action": name,
            "tier": DEFAULT_ACTION_TIERS[name],
            "disabled_reason": None if action in available else reasons[action],
        }
        if action is RunAction.FORCE_CANCEL:
            entry["confirm_phrase"] = force_terminate_phrase(run_id)
        result.append(entry)
    return result


async def execute_run_action(
    graphql: GraphQL,
    *,
    run_id: UUID,
    action: RunAction,
    location_name: str,
    repository_name: str,
    app_state_tags: Iterable[str] = (),
    app_state_jobs: Iterable[str] = (),
) -> UUID:
    """공용 instance에서 호출자의 저장소에 속하는 실행만 변경한다.

    실제 요청 직전 상태를 읽는다. 전체 재실행을 원본 실행으로
    식별하는 키가 고정되므로 프로세스가 여러 개여도 같은 대체 실행을 돌려준다.
    """
    if not isinstance(action, RunAction):
        raise RunControlError("action_unavailable")
    if not all(
        isinstance(value, str) and value.strip() for value in (location_name, repository_name)
    ):
        raise RunControlError("dagster_error")
    protected = (
        frozenset((app_state_tags,))
        if isinstance(app_state_tags, str)
        else frozenset(app_state_tags)
    )
    if any(not isinstance(key, str) or not key or key.startswith(".dagster/") for key in protected):
        raise RunControlError("dagster_error")
    identifier = str(run_id)
    run = _result(await graphql(_RUN, {"runId": identifier}), "runOrError")
    if run.get("__typename") == "RunNotFoundError":
        raise RunControlError("run_not_found")
    if run.get("__typename") != "Run":
        raise RunControlError("dagster_error")
    origin = _record(run.get("repositoryOrigin"))
    if (
        run.get("runId") != identifier
        or origin.get("repositoryLocationName") != location_name
        or origin.get("repositoryName") != repository_name
    ):
        raise RunControlError("run_not_found")
    status = run.get("status")
    tags = run.get("tags")
    if not isinstance(status, str) or not isinstance(tags, list):
        raise RunControlError("dagster_error")
    known_keys: set[str] = set()
    for tag in tags:
        key = _record(tag).get("key")
        if not isinstance(key, str) or key in known_keys:
            raise RunControlError("dagster_error")
        known_keys.add(key)
    if action not in run_actions(
        status,
        can_terminate=run.get("canTerminate") is True,
        has_app_state=(
            run.get("jobName") in app_state_jobs
            or not known_keys.isdisjoint(protected)
            or not supports_full_reexecution(run, known_keys)
        ),
    ):
        raise RunControlError("action_unavailable")

    if action in (RunAction.CANCEL, RunAction.FORCE_CANCEL):
        mutation = _CANCEL if action is RunAction.CANCEL else _FORCE_CANCEL
        response = await graphql(mutation, {"runId": identifier})
        result = _result(response, "terminateRun")
        if result.get("__typename") == "TerminateRunFailure":
            raise RunControlError("action_unavailable")
        expected = "TerminateRunSuccess"
    else:
        children = _result(await graphql(_ACTIVE_CHILDREN, {"parentId": identifier}), "runsOrError")
        if children.get("__typename") != "Runs" or not isinstance(children.get("results"), list):
            raise RunControlError("dagster_error")
        # 상태를 읽지 못한 실행은 도는 것으로 본다.
        if any(
            _record(child).get("status") not in TERMINAL_RUN_STATUSES
            for child in children["results"]
        ):
            raise RunControlError("action_unavailable")
        job_name = run.get("jobName")
        config = _result(await graphql(_REEXECUTE_INPUT, {"runId": identifier}), "runOrError")
        config_origin = _record(config.get("repositoryOrigin"))
        if (
            not isinstance(job_name, str)
            or not job_name
            or config.get("__typename") != "Run"
            or config.get("runId") != identifier
            or config.get("status") != "FAILURE"
            or config_origin.get("repositoryLocationName") != location_name
            or config_origin.get("repositoryName") != repository_name
            or not isinstance(config.get("runConfig"), dict)
        ):
            raise RunControlError("dagster_error")
        params: dict[str, object] = {
            "selector": {
                "repositoryLocationName": location_name,
                "repositoryName": repository_name,
                "jobName": job_name,
            },
            "runConfigData": config["runConfig"],
        }
        selected = run["stepKeysToExecute"]
        if isinstance(selected, list):
            plan = _result(
                await graphql(
                    _FULL_PLAN,
                    {
                        "pipeline": {
                            "repositoryLocationName": location_name,
                            "repositoryName": repository_name,
                            "pipelineName": job_name,
                        },
                        "config": config["runConfig"],
                    },
                ),
                "executionPlanOrError",
            )
            steps = plan.get("steps")
            if plan.get("__typename") != "ExecutionPlan" or not isinstance(steps, list):
                raise RunControlError("dagster_error")
            keys = [_record(step).get("key") for step in steps]
            if any(not isinstance(key, str) for key in keys):
                raise RunControlError("dagster_error")
            if set(selected) != set(keys):
                raise RunControlError("action_unavailable")
        params["executionMetadata"] = {
            "tags": [
                {"key": "dagster/code_location", "value": location_name},
                {"key": "kortravel/operator-source-run", "value": identifier},
            ],
        }
        response = await graphql(
            _REEXECUTE,
            {
                "requestId": str(uuid5(NAMESPACE_URL, "kortravel:dagster:reexecute:" + identifier)),
                "params": params,
            },
        )
        result = _result(response, "launchIdempotentRun")
        expected = "IdempotentLaunchRunSuccess"

    if result.get("__typename") != expected:
        raise RunControlError("dagster_error")
    observed = _record(result.get("run")).get("runId")
    try:
        result_id = UUID(observed)
    except (TypeError, ValueError, AttributeError) as exc:
        raise RunControlError("dagster_error") from exc
    if (action is not RunAction.REEXECUTE) != (result_id == run_id):
        raise RunControlError("dagster_error")
    return result_id
