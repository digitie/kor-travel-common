# SPDX-License-Identifier: GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-geo@a75deb2f54dbd572d038ccbd294d5e5b07658db8 src/kortravelgeo/api/ops_rest.py
# Modified: 2026-12-14 — 저장소·위치와 앱 상태 조건을 주입하고 실행·스케줄·센서 제어를 공용화.
"""공유 Dagster에서 서버가 지정한 저장소의 실행·스케줄·센서만 제어한다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from ..dagster_ops import (
    OPS_RUN_ACTION_NAMES,
    GraphQL,
    RunAction,
    RunControlError,
    execute_run_action,
    run_allowed_actions,
    supports_full_reexecution,
)
from .action_handler import ActionAccess, ActionDecision
from .action_store import ActionRecord
from .models import OpsActionRequest, OpsAllowedAction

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
DAGSTER_TARGETS = {name: name.split(".")[0] for name in (*_RUNS, *_SWITCHES)}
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


@dataclass(frozen=True)
class DagsterActions:
    location: str
    repository: str
    app_state_tags: frozenset[str] = frozenset()
    app_state_jobs: frozenset[str] = frozenset()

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
            return await graphql(document, variables)

        try:
            if req.action in _SWITCHES:
                return await self._switch(call, req)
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

    async def observe(self, graphql: GraphQL, record: ActionRecord) -> ActionDecision | None:
        """이미 원하는 상태면 변경 없이 확정한다. 대체 실행이 없을 때만 재전송 후보다."""
        unknown = ActionDecision("unknown")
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
