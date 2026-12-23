# SPDX-License-Identifier: GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-geo@a75deb2f54dbd572d038ccbd294d5e5b07658db8 src/kortravelgeo/api/ops_rest.py
# Modified: 2026-12-14 — 저장소·위치와 앱 상태 조건을 주입하고 실행·스케줄·센서 제어를 공용화.
# Modified: 2026-12-17 — reset·location reload·job 실행(동작 키 tag로 중복 방지) 추가(parity §3.1).
"""공유 Dagster에서 서버가 지정한 저장소의 실행·스케줄·센서만 제어한다."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from ..dagster_ops import (
    OPS_RUN_ACTION_NAMES,
    GraphQL,
    GraphQLShapeError,
    RunAction,
    RunControlError,
    execute_run_action,
    graphql_body,
    run_allowed_actions,
    supports_full_reexecution,
)
from .action_handler import ActionAccess, ActionDecision
from .action_store import ActionRecord
from .actions import dagster_submission_key, run_tags
from .context import action_id_var
from .models import OpsActionRequest, OpsActionTarget, OpsAllowedAction

_RUNS = {name: action for action, name in OPS_RUN_ACTION_NAMES.items()}
_SWITCHES = {
    "schedule.start": (
        """mutation OpsStartSchedule($selector: ScheduleSelector!) {
            change: startSchedule(scheduleSelector: $selector) { __typename } }""",
        "ScheduleStateResult",
    ),
    "schedule.stop": (
        """mutation OpsStopSchedule($id: String!) {
            change: stopRunningSchedule(id: $id) { __typename } }""",
        "ScheduleStateResult",
    ),
    "sensor.start": (
        """mutation OpsStartSensor($selector: SensorSelector!) {
            change: startSensor(sensorSelector: $selector) { __typename } }""",
        "Sensor",
    ),
    "sensor.stop": (
        """mutation OpsStopSensor($id: String!) {
            change: stopSensor(id: $id) { __typename } }""",
        "StopSensorMutationResult",
    ),
}
_RESETS = {
    "schedule.reset": (
        """mutation OpsResetSchedule($selector: ScheduleSelector!) {
            change: resetSchedule(scheduleSelector: $selector) { __typename } }""",
        "ScheduleStateResult",
    ),
    "sensor.reset": (
        """mutation OpsResetSensor($selector: SensorSelector!) {
            change: resetSensor(sensorSelector: $selector) { __typename } }""",
        "Sensor",
    ),
}
_RELOAD = """mutation OpsReloadLocation($name: String!) {
  change: reloadRepositoryLocation(repositoryLocationName: $name) {
    __typename ... on WorkspaceLocationEntry {
      name locationOrLoadError { __typename }
    }
  }
}"""
_LAUNCH = """mutation OpsLaunchRun($requestId: String!, $params: ExecutionParams!) {
  change: launchIdempotentRun(requestId: $requestId, executionParams: $params) {
    __typename ... on IdempotentLaunchRunSuccess { run { runId } }
  }
}"""
# Dagster가 요청을 확정적으로 거절한 응답. 그 밖의 오류 형식(PythonError 등)은 실행 여부를 모른다.
_LAUNCH_REJECTED = frozenset({
    "InvalidSubsetError", "RunConfigValidationInvalid", "PipelineNotFoundError",
    "UnauthorizedError", "InvalidOutputError", "InvalidStepError", "PresetNotFoundError",
    "NoModeProvidedError",
})
# 같은 제출 키의 run이 이미 있다는 뜻일 수 있는 응답 — tag로 찾아 확정하고, 못 찾으면 모름이다.
_LAUNCH_EXISTS = frozenset({"ConflictingExecutionParamsError", "RunConflict"})
_BY_ACTION = """query OpsRunByAction($filter: RunsFilter!) {
  runsOrError(filter: $filter, limit: 2) {
    __typename ... on Runs {
      results { runId repositoryOrigin { repositoryLocationName repositoryName } }
    }
  }
}"""
ACTION_TAG = "kortravel/action_id"
DAGSTER_TARGETS = {
    name: name.split(".")[0] for name in (*_RUNS, *_SWITCHES, *_RESETS)
} | {"location.reload": "location", "job.launch": "job"}


@dataclass(frozen=True)
class LaunchSpec:
    """`job.launch`가 보낼 수 있는 job 하나. 설정은 앱 기본값이고 요청에서 받지 않는다(§4.9)."""

    run_config: Mapping[str, Any] = field(default_factory=dict)
    tags: Mapping[str, str] = field(default_factory=dict)
_REPOSITORY = """query OpsControls($selector: RepositorySelector!) {
  repositoryOrError(repositorySelector: $selector) {
    __typename ... on Repository {
      name location { name }
      schedules { name scheduleState { id status } }
      sensors { name sensorState { id status } }
    }
  }
}"""


_OBSERVE_RUN = """query OpsObserveRun($runId: ID!) {
  runOrError(runId: $runId) {
    __typename ... on Run {
      runId status repositoryOrigin { repositoryLocationName repositoryName }
    }
  }
}"""
_REPLACEMENT = """query OpsReplacement($filter: RunsFilter!) {
  runsOrError(filter: $filter, limit: 2) {
    __typename ... on Runs {
      results { runId repositoryOrigin { repositoryLocationName repositoryName } }
    }
  }
}"""


def validate_dagster_action(req: OpsActionRequest) -> str | None:
    if DAGSTER_TARGETS.get(req.action) != req.target.kind:
        return "UNKNOWN_ACTION"
    if req.params:
        return "BAD_PARAMS"
    if req.dry_run:
        return "DRY_RUN_UNSUPPORTED"
    if req.target.kind == "run":
        try:
            if str(UUID(req.target.id)) != req.target.id:
                return "BAD_TARGET"
        except ValueError:
            return "BAD_TARGET"
    return None


def switch_allowed_actions(caller: ActionAccess, kind: str, status: str) -> list[OpsAllowedAction]:
    if kind not in {"schedule", "sensor"} or status not in {"RUNNING", "STOPPED"}:
        return []
    return caller.allowed(kind + (".stop" if status == "RUNNING" else ".start"))


def job_key(location: str, job_name: str) -> str:
    return f"{location}:{job_name}"


@dataclass(frozen=True)
class DagsterActions:
    location: str
    repository: str
    app_state_tags: frozenset[str] = frozenset()
    app_state_jobs: frozenset[str] = frozenset()
    # `job.launch`를 허용할 job(이름 → 앱 기본 설정). 없으면 그 job은 거절한다.
    launchable: Mapping[str, LaunchSpec] = field(default_factory=dict)

    def launch_allowed(
        self, caller: ActionAccess, job_name: str, *, disabled: str | None = None,
    ) -> list[OpsAllowedAction]:
        """job 실행 항목. 스케줄 행에서 쓰면 대상이 job으로 재정의된다(`target`)."""
        if job_name not in self.launchable:
            return []
        return [
            entry.model_copy(update={"target": OpsActionTarget(
                kind="job", id=job_key(self.location, job_name),
            )})
            for entry in caller.allowed("job.launch", disabled)
        ]

    def reset_allowed(self, caller: ActionAccess, kind: str) -> list[OpsAllowedAction]:
        return caller.allowed(kind + ".reset") if kind in {"schedule", "sensor"} else []
    def run_allowed(self, caller: ActionAccess, run: dict[str, Any]) -> list[OpsAllowedAction]:
        keys = {tag["key"] for tag in run.get("tags", [])}
        items = run_allowed_actions(
            run["status"], run_id=run["runId"], can_terminate=run.get("canTerminate") is True,
            has_app_state=(
                run.get("jobName") in self.app_state_jobs
                or not self.app_state_tags.isdisjoint(keys)
                or not supports_full_reexecution(run, keys)
            ),
        )
        return [
            OpsAllowedAction.model_validate(entry)
            for entry in items if caller.permits(str(entry["action"]))
        ]

    async def execute(
        self, graphql: GraphQL, caller: ActionAccess, req: OpsActionRequest,
    ) -> ActionDecision:
        if not caller.permits(req.action):
            return ActionDecision("rejected", "FORBIDDEN", rejected_status=403)
        if error := validate_dagster_action(req):
            return ActionDecision("rejected", error)
        sent = False

        async def call(document: str, variables: dict[str, object]) -> dict[str, Any]:
            nonlocal sent
            if document.lstrip().startswith("mutation "):
                sent = True
            return graphql_body(await graphql(document, variables))

        try:
            if req.action in _SWITCHES:
                return await self._switch(call, req)
            if req.action in _RESETS:
                return await self._reset(call, req)
            if req.action == "location.reload":
                return await self._reload(call, req)
            if req.action == "job.launch":
                return await self._launch(call, caller, req)
            action = _RUNS[req.action]
            result = await execute_run_action(
                call, run_id=UUID(req.target.id), action=action, location_name=self.location,
                repository_name=self.repository, app_state_tags=self.app_state_tags,
                app_state_jobs=self.app_state_jobs,
            )
            return ActionDecision(
                "accepted", effect={"run_id": str(result)}, asynchronous=action is RunAction.CANCEL,
            )
        except RunControlError as exc:
            if exc.code == "run_not_found":
                return ActionDecision("rejected", "RUN_NOT_FOUND", rejected_status=404)
            if exc.code == "action_unavailable":
                return ActionDecision("blocked", "ACTION_UNAVAILABLE")
        except GraphQLShapeError:
            raise
        except Exception:
            # 네트워크 오류와 잘못된 GraphQL 응답 모두 전송 전후를 구분한다.
            pass
        if sent:
            return ActionDecision("unknown", "DAGSTER_UNKNOWN")
        return ActionDecision("blocked", "DAGSTER_UNAVAILABLE")

    async def _state(
        self, graphql: GraphQL, kind: str, name: str,
    ) -> dict[str, Any] | None:
        selector = {"repositoryLocationName": self.location, "repositoryName": self.repository}
        payload = await graphql(_REPOSITORY, {"selector": selector})
        repo = payload["data"]["repositoryOrError"]
        if (payload.get("errors") or repo["__typename"] != "Repository"
                or not self.location or not self.repository
                or repo["name"] != self.repository or repo["location"]["name"] != self.location):
            raise RunControlError("dagster_error")
        matches = [row for row in repo[kind + "s"] if row["name"] == name]
        return matches[0][kind + "State"] if len(matches) == 1 else None

    def _job_name(self, target_id: str) -> str | None:
        prefix = self.location + ":"
        if not target_id.startswith(prefix):
            return None
        name = target_id[len(prefix):]
        return name if name in self.launchable else None

    async def _run_by_action(
        self, graphql: GraphQL, action_id: str, actor: str,
    ) -> str | None | bool:
        """이 actor의 동작 키 tag가 붙은 run. 없으면 None, 하나면 run_id, 모르면 False."""
        payload = await graphql(_BY_ACTION, {"filter": {"tags": [
            {"key": ".dagster/repository", "value": f"{self.repository}@{self.location}"},
            {"key": ACTION_TAG, "value": action_id},
            {"key": "kortravel/actor", "value": actor},
        ]}})
        results = (payload.get("data") or {}).get("runsOrError") or {}
        if payload.get("errors") or results.get("__typename") != "Runs":
            return False
        rows = results["results"]
        origin = {"repositoryName": self.repository, "repositoryLocationName": self.location}
        if rows == []:
            return None
        if len(rows) != 1 or rows[0]["repositoryOrigin"] != origin:
            return False
        return str(UUID(rows[0]["runId"]))

    async def _launch(
        self, graphql: GraphQL, caller: ActionAccess, req: OpsActionRequest,
    ) -> ActionDecision:
        job_name = self._job_name(req.target.id)
        if job_name is None:
            return ActionDecision("rejected", "NOT_FOUND", rejected_status=404)
        action_id = action_id_var.get()
        if not action_id:
            raise RuntimeError("job.launch는 동작 router 안에서만 실행한다(action_id 없음).")
        spec = self.launchable[job_name]
        # 제출 키 digest에 tag가 들어가므로 요청마다 바뀌는 HTTP 상관 키(request_id)는 싣지 않는다.
        tags = {**spec.tags, **run_tags(action_id=action_id, actor=caller.actor, request_id=None)}
        # launchIdempotentRun: 같은 제출 키(위치·actor·동작 키 파생)는 Dagster가
        # 같은 run을 돌려준다.
        response = await graphql(_LAUNCH, {
            "requestId": dagster_submission_key(self.location, caller.actor, action_id),
            "params": {
            "selector": {
                "repositoryLocationName": self.location, "repositoryName": self.repository,
                "jobName": job_name,
            },
            "runConfigData": dict(spec.run_config),
            "executionMetadata": {"tags": [{"key": k, "value": v} for k, v in tags.items()]},
        }})
        change = (response.get("data") or {}).get("change")
        if response.get("errors") or not isinstance(change, dict):
            return ActionDecision("unknown", "DAGSTER_UNKNOWN")
        if change.get("__typename") in _LAUNCH_REJECTED:
            return ActionDecision("blocked", "DAGSTER_REJECTED")
        if change.get("__typename") in _LAUNCH_EXISTS:
            found = await self._run_by_action(graphql, action_id, caller.actor)
            if isinstance(found, str):
                return ActionDecision("unchanged", effect={"run_id": found})
            return ActionDecision("unknown", "DAGSTER_UNKNOWN")
        if change.get("__typename") != "IdempotentLaunchRunSuccess":
            return ActionDecision("unknown", "DAGSTER_UNKNOWN")
        return ActionDecision(
            "accepted", effect={"run_id": str(UUID(change["run"]["runId"]))}, asynchronous=True,
        )

    async def _reset(self, graphql: GraphQL, req: OpsActionRequest) -> ActionDecision:
        kind = req.target.kind
        if await self._state(graphql, kind, req.target.id) is None:
            return ActionDecision("rejected", "NOT_FOUND", rejected_status=404)
        selector = {
            "repositoryLocationName": self.location, "repositoryName": self.repository,
            kind + "Name": req.target.id,
        }
        document, expected = _RESETS[req.action]
        response = await graphql(document, {"selector": selector})
        if response.get("errors"):
            return ActionDecision("unknown", "DAGSTER_UNKNOWN")
        if response["data"]["change"]["__typename"] != expected:
            return ActionDecision("blocked", "DAGSTER_REJECTED")
        return ActionDecision("accepted")

    async def _reload(self, graphql: GraphQL, req: OpsActionRequest) -> ActionDecision:
        if req.target.id != self.location:
            return ActionDecision("rejected", "NOT_FOUND", rejected_status=404)
        response = await graphql(_RELOAD, {"name": self.location})
        if response.get("errors"):
            return ActionDecision("unknown", "DAGSTER_UNKNOWN")
        change = response["data"]["change"]
        if change["__typename"] != "WorkspaceLocationEntry":
            return ActionDecision("blocked", "DAGSTER_REJECTED")
        loaded = (change.get("locationOrLoadError") or {}).get("__typename")
        if loaded != "RepositoryLocation":
            return ActionDecision("blocked", "LOCATION_LOAD_FAILED")
        return ActionDecision("accepted")

    async def observe(self, graphql: GraphQL, record: ActionRecord) -> ActionDecision | None:
        """이미 원하는 상태면 변경 없이 확정한다. 대체 실행이 없을 때만 재전송 후보다."""
        unknown = ActionDecision("unknown")
        if record.action == "job.launch":
            found = await self._run_by_action(graphql, record.action_id, record.actor)
            if isinstance(found, str):
                return ActionDecision("accepted", effect={"run_id": found}, asynchronous=True)
            return None if found is None else unknown
        if record.action in _SWITCHES:
            state = await self._state(graphql, record.target_kind, record.target_id)
            desired = "RUNNING" if record.action.endswith(".start") else "STOPPED"
            if state and state["status"] == desired:
                return ActionDecision("unchanged")
            return unknown
        if record.action not in _RUNS:
            return unknown
        origin = {"repositoryName": self.repository, "repositoryLocationName": self.location}
        payload = await graphql(_OBSERVE_RUN, {"runId": record.target_id})
        node = payload["data"]["runOrError"]
        if (payload.get("errors") or node["__typename"] != "Run"
                or node["runId"] != record.target_id or node["repositoryOrigin"] != origin):
            return unknown
        if record.action != "run.reexecute":
            if node["status"] == "CANCELED" or (
                record.action == "run.cancel" and node["status"] == "CANCELING"
            ):
                return ActionDecision("unchanged", effect={"run_id": record.target_id})
            return unknown
        if node["status"] != "FAILURE":
            return unknown
        payload = await graphql(_REPLACEMENT, {"filter": {"tags": [
            {"key": ".dagster/repository", "value": f"{self.repository}@{self.location}"},
            {"key": "kortravel/operator-source-run", "value": record.target_id},
        ]}})
        results = payload["data"]["runsOrError"]
        if payload.get("errors") or results["__typename"] != "Runs":
            return unknown
        rows = results["results"]
        if rows == []:
            return None
        if len(rows) != 1 or rows[0]["repositoryOrigin"] != origin:
            return unknown
        replacement = str(UUID(rows[0]["runId"]))
        if replacement == record.target_id:
            return unknown
        return ActionDecision("unchanged", effect={"run_id": replacement})

    async def _switch(self, graphql: GraphQL, req: OpsActionRequest) -> ActionDecision:
        selector = {"repositoryLocationName": self.location, "repositoryName": self.repository}
        kind = req.target.kind
        state = await self._state(graphql, kind, req.target.id)
        if state is None:
            return ActionDecision("rejected", "NOT_FOUND", rejected_status=404)
        start = req.action.endswith(".start")
        if state["status"] not in {"RUNNING", "STOPPED"}:
            return ActionDecision("blocked", "ACTION_UNAVAILABLE")
        if (state["status"] == "RUNNING") == start:
            return ActionDecision("unchanged")
        if not start and (not isinstance(state["id"], str) or not state["id"]):
            return ActionDecision("blocked", "ACTION_UNAVAILABLE")
        document, expected = _SWITCHES[req.action]
        response = await graphql(
            document, {"selector": {**selector, kind + "Name": req.target.id}}
            if start else {"id": state["id"]},
        )
        if response.get("errors"):
            return ActionDecision("unknown", "DAGSTER_UNKNOWN")
        if response["data"]["change"]["__typename"] != expected:
            return ActionDecision("blocked", "DAGSTER_REJECTED")
        return ActionDecision("accepted")
