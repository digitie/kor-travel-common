# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""parity §3(Map·PinVi 옛 운영 화면 동등성): 매개변수 명세·확장 동작·감사 이력·운영자 확정·Dagster
실행기·읽기 router."""

from __future__ import annotations

import ast
import asyncio
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kortravelcommon.ops import collection_console
from kortravelcommon.ops.action_handler import (
    UNRESOLVED_SAME_SCHEDULE,
    ActionAccess,
    ActionDecision,
    build_action_router,
)
from kortravelcommon.ops.action_params import validate_action_params, validate_cron
from kortravelcommon.ops.action_store import ActionBegin, ActionRecord
from kortravelcommon.ops.actions import action_tiers, dagster_submission_key, is_extension_action
from kortravelcommon.ops.context import action_id_var
from kortravelcommon.ops.cursor import CursorCodec, CursorTampered
from kortravelcommon.ops.dagster_actions import DagsterActions, LaunchSpec, validate_dagster_action
from kortravelcommon.ops.models import (
    OpsActionParam,
    OpsActionRequest,
    OpsActionTarget,
    OpsSourceStatus,
    OpsStatusPanel,
    OpsStatusPanelList,
    OpsWorkItem,
    OpsWorkItemList,
)
from kortravelcommon.ops.read_router import (
    OpsReadError,
    OpsReaders,
    OpsReadResult,
    build_ops_read_router,
)

KEY = "bdeeb570-0762-43c0-aa83-d23db925d079"
RUN = "a6dae546-b869-400a-8656-bb495772fd78"
NOW = datetime(2026, 12, 17, 1, 0, tzinfo=UTC)


def P(**values) -> OpsActionParam:  # noqa: N802
    return OpsActionParam.model_validate({"label": values.get("name", "x"), **values})


SPEC = [
    P(
        name="scope_type",
        kind="select",
        required=True,
        options=[{"value": "dataset", "label": "데이터셋"}, {"value": "ids", "label": "ID"}],
    ),
    P(
        name="dataset",
        kind="select",
        required=True,
        when={"scope_type": ["dataset"]},
        options=[{"value": "1", "label": "a"}, {"value": "2", "label": "b"}],
    ),
    P(
        name="sync_scope",
        kind="select",
        when={"scope_type": ["dataset"]},
        options=[
            {"value": "all", "label": "전체"},
            {"value": "grid", "label": "격자", "when": {"dataset": ["2"]}},
        ],
    ),
    P(
        name="ids",
        kind="list",
        required=True,
        max_items=2,
        max_length=4,
        when={"scope_type": ["ids"]},
    ),
    P(name="priority", kind="integer", min=0, max=1000),
    P(name="cron", kind="cron", min_minute_step=10),
    P(name="now", kind="boolean"),
    P(name="note", kind="text", max_length=5),
]


class TestParams:
    def test_cron(self) -> None:
        assert validate_cron("0 * * * *")
        assert validate_cron("*/15 1-5 * * 1,3", min_minute_step=10)
        assert not validate_cron("*/5 * * * *", min_minute_step=10)
        assert not validate_cron("60 * * * *")
        assert not validate_cron("5-1 * * * *")
        assert not validate_cron("0 * * *")
        assert not validate_cron("0 0 * * 8")

    @pytest.mark.parametrize(
        ("params", "code"),
        [
            ({"scope_type": "dataset", "dataset": "1"}, None),
            ({"scope_type": "dataset", "dataset": "2", "sync_scope": "grid"}, None),
            (
                {"scope_type": "dataset", "dataset": "1", "sync_scope": "grid"},
                "PARAM_INVALID_OPTION",
            ),
            ({"scope_type": "dataset"}, "PARAM_REQUIRED"),
            ({"scope_type": "ids", "ids": ["a", "b"]}, None),
            ({"scope_type": "ids", "ids": ["a", "b"], "dataset": "1"}, "BAD_PARAMS"),
            ({"scope_type": "ids", "ids": ["a", "a"]}, "BAD_PARAMS"),
            ({"scope_type": "ids", "ids": ["a", "b", "c"]}, "PARAM_OUT_OF_RANGE"),
            ({"scope_type": "ids", "ids": ["abcde"]}, "PARAM_OUT_OF_RANGE"),
            ({"scope_type": "ids", "ids": ["a"], "priority": 1001}, "PARAM_OUT_OF_RANGE"),
            ({"scope_type": "ids", "ids": ["a"], "priority": 1.5}, "BAD_PARAMS"),
            ({"scope_type": "ids", "ids": ["a"], "priority": True}, "BAD_PARAMS"),
            ({"scope_type": "ids", "ids": ["a"], "cron": "*/5 * * * *"}, "PARAM_INVALID_CRON"),
            ({"scope_type": "ids", "ids": ["a"], "now": "yes"}, "BAD_PARAMS"),
            ({"scope_type": "ids", "ids": ["a"], "note": "123456"}, "PARAM_OUT_OF_RANGE"),
            ({"scope_type": "ids", "ids": ["a"], "note": ""}, "BAD_PARAMS"),
            ({"scope_type": "ids", "ids": ["a"], "note": None}, None),
            ({"scope_type": "ids", "ids": ["a"], "extra": 1}, "BAD_PARAMS"),
        ],
    )
    def test_validate(self, params, code) -> None:
        assert validate_action_params(SPEC, params) == code

    def test_spec_errors_and_empty_spec(self) -> None:
        assert validate_action_params(None, {}) is None
        assert validate_action_params([], {"a": 1}) == "BAD_PARAMS"
        with pytest.raises(ValueError, match="앞선"):
            validate_action_params(
                [P(name="a", kind="text", when={"b": ["x"]}), P(name="b", kind="text")], {}
            )
        with pytest.raises(ValueError, match="겹친다"):
            validate_action_params([P(name="a", kind="text"), P(name="a", kind="text")], {})


class TestTiers:
    def test_extension_names(self) -> None:
        assert is_extension_action("x.map.dataset_preview")
        assert not is_extension_action("map.preview")
        tiers = action_tiers({"x.map.dataset_preview": 0})
        assert tiers["x.map.dataset_preview"] == 0 and tiers["request.create"] == 1
        for bad in ({"run.cancel": 0}, {"map.preview": 1}, {"x.map.p": 4}):
            with pytest.raises(ValueError):
                action_tiers(bad)


TARGETS = {
    "dataset.refresh": "dataset",
    "x.map.dataset_preview": "dataset",
    "schedule.set_cron": "schedule",
}
TIERS = action_tiers({"x.map.dataset_preview": 0})
CALLER = ActionAccess("op", frozenset({"ops:read"}), frozenset(TARGETS), TIERS)


def record(**values):
    base = dict(
        actor="op",
        action_id=KEY,
        action="schedule.set_cron",
        target_kind="schedule",
        target_id="sync",
        state="done",
        result="blocked",
        effect=None,
        reason_code="OPERATOR_CONFIRMED_NOT_APPLIED",
        http_status=409,
        tier=2,
        dry_run=False,
        reason="사유",
        attempt=1,
        request_id=None,
        created_at=NOW,
        updated_at=NOW,
        resolved_by="operator",
        resolution_actor="op2",
        resolution_reason="확인",
        request_fingerprint="f" * 64,
        lease_until=None,
        params={},
        recovered_request_id=None,
    )
    base.update(values)
    return ActionRecord(**base)


@pytest.fixture
def api():
    store = AsyncMock()
    store.begin.return_value = ActionBegin("new", None, "token")
    store.complete.return_value = record(
        action="dataset.refresh",
        target_kind="dataset",
        result="accepted",
        http_status=200,
        reason_code=None,
    )
    seen: list[str | None] = []

    async def execute(caller, req):
        seen.append(action_id_var.get())
        return ActionDecision("accepted", effect={"plan": []})

    codec = CursorCodec({"k1": b"c" * 32}, "k1")
    app = FastAPI()

    async def auth():
        return app.state.caller

    app.state.caller = CALLER
    app.include_router(
        build_action_router(
            store,
            authenticate=auth,
            targets=TARGETS,
            execute=execute,
            validate=lambda req: None,
            extra_tiers={"x.map.dataset_preview": 0},
            history_cursor=codec,
        )
    )
    with TestClient(app, headers={"Idempotency-Key": KEY}) as client:
        yield client, store, seen, codec


class TestRouter:
    def test_unknown_tiers_are_rejected_at_build(self) -> None:
        with pytest.raises(ValueError):
            build_action_router(
                AsyncMock(),
                authenticate=AsyncMock(),
                targets={"x.a.b": "k"},
                execute=AsyncMock(),
                validate=lambda r: None,
            )

    def test_dry_run_supported_and_extension_action(self, api) -> None:
        client, store, seen, _ = api
        dry = {
            "action": "dataset.refresh",
            "target": {"kind": "dataset", "id": "d"},
            "dry_run": True,
        }
        response = client.post("/actions", json=dry)
        assert response.status_code == 200, response.json()
        assert seen == [KEY]  # 실행기는 동작 키를 contextvar로 받는다
        assert action_id_var.get() is None
        ext = {"action": "x.map.dataset_preview", "target": {"kind": "dataset", "id": "d"}}
        assert client.post("/actions", json=ext).status_code == 200
        assert store.begin.await_args.kwargs["tier"] == 0
        not_dry = {
            "action": "schedule.set_cron",
            "target": {"kind": "schedule", "id": "s"},
            "dry_run": True,
        }
        assert client.post("/actions", json=not_dry).json()["code"] == "DRY_RUN_UNSUPPORTED"

    def test_resolve(self, api) -> None:
        client, store, _, _ = api
        store.resolve_by_operator.return_value = ("resolved", record())
        body = {"resolution": "not_applied", "reason": "  cron 그대로  "}
        response = client.post(f"/actions/{KEY}/resolve", json=body)
        assert response.status_code == 200
        data = response.json()["data"]
        assert (
            data["result"] == "blocked" and data["reason_code"] == "OPERATOR_CONFIRMED_NOT_APPLIED"
        )
        kwargs = store.resolve_by_operator.await_args.kwargs
        assert kwargs["resolver"] == "op" and kwargs["reason"] == "cron 그대로"
        assert kwargs["targets"] == TARGETS
        assert store.resolve_by_operator.await_args.args == ("op", KEY)
        client.post(f"/actions/{KEY}/resolve", json=body | {"actor": "other"})
        assert store.resolve_by_operator.await_args.args == ("other", KEY)
        # 기록을 볼 수 없는 계정의 동작은 없는 동작과 똑같이 답한다.
        whole = client.app.state.caller
        client.app.state.caller = replace(whole, all_actors=False)
        store.resolve_by_operator.reset_mock()
        hidden = client.post(f"/actions/{KEY}/resolve", json=body | {"actor": "other"})
        assert (hidden.status_code, hidden.json()["code"]) == (404, "NOT_FOUND")
        store.resolve_by_operator.assert_not_awaited()
        for own in (body, body | {"actor": "op"}):
            assert client.post(f"/actions/{KEY}/resolve", json=own).status_code == 200
            assert store.resolve_by_operator.await_args.args == ("op", KEY)
        client.app.state.caller = whole
        assert (
            client.post(
                f"/actions/{KEY}/resolve", json={"resolution": "applied", "reason": "짧음"}
            ).json()["code"]
            == "REASON_REQUIRED"
        )
        assert (
            client.post(
                f"/actions/{KEY}/resolve", json={"resolution": "maybe", "reason": "충분한 사유"}
            ).status_code
            == 422
        )
        assert client.post("/actions/nope/resolve", json=body).status_code == 404
        for state, status, code in [
            ("not_found", 404, "NOT_FOUND"),
            ("in_progress", 409, "IDEMPOTENCY_IN_PROGRESS"),
            ("not_unknown", 409, "ACTION_NOT_UNKNOWN"),
            ("dry_run", 409, "ACTION_NOT_RESOLVABLE"),
        ]:
            store.resolve_by_operator.return_value = (
                state,
                None if state == "not_found" else record(),
            )
            response = client.post(f"/actions/{KEY}/resolve", json=body)
            assert (response.status_code, response.json()["code"]) == (status, code)
        client.app.state.caller = ActionAccess("op", frozenset({"ops:read"}), frozenset(), TIERS)
        assert client.post(f"/actions/{KEY}/resolve", json=body).status_code == 403

    def test_history(self, api) -> None:
        client, store, _, codec = api
        store.list_for_target.return_value = ([record()], ("2026-12-17T01:00:00+00:00", 7))
        response = client.get("/actions", params={"target_kind": "schedule", "target_id": "sync"})
        assert response.status_code == 200
        payload = response.json()
        item = payload["data"]["items"][0]
        assert item["resolved_by"] == "operator" and item["created_at"].endswith("+09:00")
        assert store.list_for_target.await_args.kwargs["allowed_actions"] == frozenset(
            {"schedule.set_cron"}
        )
        cursor = payload["meta"]["page"]["next_cursor"]
        store.list_for_target.return_value = ([], None)
        client.get(
            "/actions", params={"target_kind": "schedule", "target_id": "sync", "cursor": cursor}
        )
        assert store.list_for_target.await_args.kwargs["before"] == ("2026-12-17T01:00:00+00:00", 7)
        assert store.list_for_target.await_args.kwargs["actor"] is None
        whole = client.app.state.caller
        client.app.state.caller = replace(whole, all_actors=False)
        client.get("/actions", params={"target_kind": "schedule", "target_id": "sync"})
        assert store.list_for_target.await_args.kwargs["actor"] == whole.actor
        client.app.state.caller = whole
        other = client.get(
            "/actions", params={"target_kind": "schedule", "target_id": "other", "cursor": cursor}
        )
        assert other.status_code == 422 and other.json()["code"] == CursorTampered.code
        forged = codec.encode(kind="ops.actions", fingerprint="x", key=[1, 2])
        assert (
            client.get(
                "/actions",
                params={"target_kind": "schedule", "target_id": "sync", "cursor": forged},
            ).status_code
            == 422
        )
        client.app.state.caller = ActionAccess("op", frozenset({"ops:read"}), frozenset(), TIERS)
        assert (
            client.get(
                "/actions", params={"target_kind": "schedule", "target_id": "sync"}
            ).status_code
            == 403
        )


class FakeGraphQL:
    def __init__(self, responses: dict[str, list[dict]]):
        self.responses = responses
        self.calls: list[tuple[str, dict]] = []

    async def __call__(self, document: str, variables: dict) -> dict:
        name = document.split("(")[0].split()[-1]
        self.calls.append((name, variables))
        return self.responses[name].pop(0)


REPO = {
    "data": {
        "repositoryOrError": {
            "__typename": "Repository",
            "name": "repo",
            "location": {"name": "site"},
            "schedules": [{"name": "sync", "scheduleState": {"id": "s1", "status": "RUNNING"}}],
            "sensors": [],
        }
    }
}
ORIGIN = {"repositoryLocationName": "site", "repositoryName": "repo"}
CONTROLS = DagsterActions(
    "site", "repo", launchable={"sync": LaunchSpec({"ops": {}}, {"team": "x"})}
)
ALL = ActionAccess(
    "op",
    frozenset({"ops:read"}),
    frozenset({"job.launch", "schedule.reset", "sensor.reset", "location.reload"}),
)


def run_with_key(coro):
    async def wrapped():
        bound = action_id_var.set(KEY)
        try:
            return await coro
        finally:
            action_id_var.reset(bound)

    return asyncio.run(wrapped())


class TestDagsterActions:
    def test_validation(self) -> None:
        req = OpsActionRequest(
            action="job.launch", target=OpsActionTarget(kind="job", id="site:sync")
        )
        assert validate_dagster_action(req) is None
        assert (
            validate_dagster_action(req.model_copy(update={"dry_run": True}))
            == "DRY_RUN_UNSUPPORTED"
        )
        bad = OpsActionRequest(action="job.launch", target=OpsActionTarget(kind="schedule", id="x"))
        assert validate_dagster_action(bad) == "UNKNOWN_ACTION"

    def test_launch_allowed_overrides_target(self) -> None:
        [entry] = CONTROLS.launch_allowed(ALL, "sync")
        assert entry.target == OpsActionTarget(kind="job", id="site:sync") and entry.tier == 2
        assert CONTROLS.launch_allowed(ALL, "other") == []

    def test_launch_new_existing_and_unknown(self) -> None:
        req = OpsActionRequest(
            action="job.launch", target=OpsActionTarget(kind="job", id="site:sync")
        )
        empty = {"data": {"runsOrError": {"__typename": "Runs", "results": []}}}
        found = {
            "data": {
                "runsOrError": {
                    "__typename": "Runs",
                    "results": [{"runId": RUN, "repositoryOrigin": ORIGIN}],
                }
            }
        }
        success = {"__typename": "IdempotentLaunchRunSuccess", "run": {"runId": RUN}}
        gql = FakeGraphQL({"OpsLaunchRun": [{"data": {"change": success}}]})
        decision = run_with_key(CONTROLS.execute(gql, ALL, req))
        assert (decision.result, decision.effect) == ("accepted", {"run_id": RUN})
        assert gql.calls[0][1]["requestId"] == dagster_submission_key("site", "op", KEY)
        params = gql.calls[0][1]["params"]
        tags = {t["key"]: t["value"] for t in params["executionMetadata"]["tags"]}
        assert tags["kortravel/action_id"] == KEY and tags["team"] == "x"
        assert params["selector"]["jobName"] == "sync" and params["runConfigData"] == {"ops": {}}
        del empty, found
        found_run = {
            "data": {
                "runsOrError": {
                    "__typename": "Runs",
                    "results": [{"runId": RUN, "repositoryOrigin": ORIGIN}],
                }
            }
        }
        gql = FakeGraphQL(
            {
                "OpsLaunchRun": [
                    {"data": {"change": {"__typename": "ConflictingExecutionParamsError"}}}
                ],
                "OpsRunByAction": [found_run],
            }
        )
        replay = run_with_key(CONTROLS.execute(gql, ALL, req))
        assert (replay.result, replay.effect) == ("unchanged", {"run_id": RUN})
        tags = {t["key"] for t in gql.calls[0][1]["params"]["executionMetadata"]["tags"]}
        assert "kortravel/request_id" not in tags  # 제출 키 digest를 흔들지 않는다
        for change, result in [
            ({"__typename": "RunConfigValidationInvalid"}, "blocked"),
            ({"__typename": "PythonError"}, "unknown"),
            (None, "unknown"),
        ]:
            gql = FakeGraphQL({"OpsLaunchRun": [{"data": {"change": change}}]})
            assert run_with_key(CONTROLS.execute(gql, ALL, req)).result == result
        gql = FakeGraphQL({"OpsLaunchRun": [{"errors": [{}], "data": None}]})
        assert run_with_key(CONTROLS.execute(gql, ALL, req)).result == "unknown"
        other = req.model_copy(update={"target": OpsActionTarget(kind="job", id="other:sync")})
        assert run_with_key(CONTROLS.execute(FakeGraphQL({}), ALL, other)).code == "NOT_FOUND"

    def test_observe_launch(self) -> None:
        rec = SimpleNamespace(
            action="job.launch",
            action_id=KEY,
            target_kind="job",
            target_id="site:sync",
            actor="op",
        )
        found = {
            "data": {
                "runsOrError": {
                    "__typename": "Runs",
                    "results": [{"runId": RUN, "repositoryOrigin": ORIGIN}],
                }
            }
        }
        gql = FakeGraphQL({"OpsRunByAction": [found]})
        decision = asyncio.run(CONTROLS.observe(gql, rec))
        assert decision is not None and decision.result == "accepted"
        tags = {t["key"]: t["value"] for t in gql.calls[0][1]["filter"]["tags"]}
        assert tags["kortravel/actor"] == "op"
        empty = {"data": {"runsOrError": {"__typename": "Runs", "results": []}}}
        assert asyncio.run(CONTROLS.observe(FakeGraphQL({"OpsRunByAction": [empty]}), rec)) is None

    def test_reset_and_reload(self) -> None:
        reset = OpsActionRequest(
            action="schedule.reset", target=OpsActionTarget(kind="schedule", id="sync")
        )
        gql = FakeGraphQL(
            {
                "OpsControls": [REPO],
                "OpsResetSchedule": [{"data": {"change": {"__typename": "ScheduleStateResult"}}}],
            }
        )
        assert asyncio.run(CONTROLS.execute(gql, ALL, reset)).result == "accepted"
        assert gql.calls[1][1]["selector"]["scheduleName"] == "sync"
        missing = reset.model_copy(update={"target": OpsActionTarget(kind="schedule", id="nope")})
        assert (
            asyncio.run(CONTROLS.execute(FakeGraphQL({"OpsControls": [REPO]}), ALL, missing)).code
            == "NOT_FOUND"
        )
        reload = OpsActionRequest(
            action="location.reload", target=OpsActionTarget(kind="location", id="site")
        )
        gql = FakeGraphQL(
            {
                "OpsReloadLocation": [
                    {
                        "data": {
                            "change": {
                                "__typename": "WorkspaceLocationEntry",
                                "name": "site",
                                "locationOrLoadError": {"__typename": "RepositoryLocation"},
                            }
                        }
                    }
                ]
            }
        )
        assert asyncio.run(CONTROLS.execute(gql, ALL, reload)).result == "accepted"
        gql = FakeGraphQL(
            {
                "OpsReloadLocation": [
                    {
                        "data": {
                            "change": {
                                "__typename": "WorkspaceLocationEntry",
                                "name": "site",
                                "locationOrLoadError": {"__typename": "PythonError"},
                            }
                        }
                    }
                ]
            }
        )
        assert asyncio.run(CONTROLS.execute(gql, ALL, reload)).code == "LOCATION_LOAD_FAILED"
        other = reload.model_copy(update={"target": OpsActionTarget(kind="location", id="else")})
        assert asyncio.run(CONTROLS.execute(FakeGraphQL({}), ALL, other)).code == "NOT_FOUND"


def _item() -> OpsWorkItem:
    return OpsWorkItem(kind="update_request", item_id="r1", status="running", created_at=NOW)


class TestReadRouter:
    @pytest.fixture
    def client(self):
        seen: list = []

        async def work_items(q):
            seen.append(q)
            if q.query.get("status") == ["bad"]:
                raise OpsReadError(422, "INVALID_FILTER")
            if q.cursor == "forged":
                raise CursorTampered("x")
            return OpsReadResult(
                OpsWorkItemList(items=[_item()]),
                next_cursor="n1",
                sources=[OpsSourceStatus(name="dagster", status="stale", checked_at=NOW)],
                live_cursor="12",
                ledger_id="L1",
                generated_at=NOW,
            )

        async def panels(q):
            if q.path:
                raise AssertionError
            return OpsReadResult(
                OpsStatusPanelList(
                    items=[
                        OpsStatusPanel(key="outbox", label="메일", state="warning", checked_at=NOW)
                    ]
                )
            )

        async def work_item(q):
            raise OpsReadError(403, "SCOPE_DENIED")

        async def wrong(q):
            return OpsReadResult(OpsStatusPanelList(items=[]))

        app = FastAPI()

        async def auth():
            return app.state.principal

        app.state.principal = object()
        app.include_router(
            build_ops_read_router(
                OpsReaders(
                    work_items=work_items, panels=panels, work_item=work_item, catalog=wrong
                ),
                authenticate=auth,
                request_id=lambda request: "rid",
                denied_status=404,
            ),
            prefix="/v1/ops",
        )
        with TestClient(app, raise_server_exceptions=False) as c:
            yield c, seen

    def test_only_given_routes(self, client) -> None:
        c, _ = client
        paths = set(c.app.openapi()["paths"])
        assert "/v1/ops/work-items" in paths and "/v1/ops/datasets" not in paths
        assert c.get("/v1/ops/datasets").status_code == 404

    def test_collection_statuses_are_in_openapi(self) -> None:
        """수집 화면의 코드가 던지는 상태를 경로마다 모아 OpenAPI와 견준다."""
        tree = ast.parse(Path(collection_console.__file__).read_text(encoding="utf-8"))
        [console] = [n for n in tree.body if getattr(n, "name", "") == "CollectionConsole"]
        methods = {n.name: n for n in console.body
                   if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)}

        def calls(root: ast.AST) -> int:
            return sum(getattr(getattr(n, "func", None), "id", "") == "OpsReadError"
                       for n in ast.walk(root))

        assert calls(tree) == sum(map(calls, methods.values()))  # 메서드 밖에서 던지면 못 찾는다

        def raised(name: str) -> set[int]:
            seen, left, found = set(), [name], set()
            while left:
                if (now := left.pop()) in seen or now not in methods:
                    continue
                seen.add(now)
                for node in ast.walk(methods[now]):
                    if isinstance(node, ast.Attribute):
                        left.append(node.attr)
                    elif getattr(getattr(node, "func", None), "id", "") == "OpsReadError":
                        found.add(ast.literal_eval(node.args[0]))
            return found

        async def reader(_query):
            raise AssertionError

        app = FastAPI()
        app.include_router(build_ops_read_router(
            OpsReaders(collections=reader, collection=reader, collection_timeline=reader,
                       collection_live=reader, collection_preview=reader),
            authenticate=lambda: None, request_id=lambda request: "rid",
        ))
        paths = app.openapi()["paths"]
        for method, path, expected in [
            ("read_list", "/collections", {503}),
            ("read_detail", "/collections/{schedule}", {404, 503}),
            ("read_timeline", "/collections/timeline", {503}),
            ("read_live", "/collections/live", {503}),
            ("read_preview", "/collections/{schedule}/preview", {404, 409, 422, 503}),
        ]:
            assert expected <= raised(method), method  # 찾는 코드가 멈추면 알린다
            responses = paths[path]["get"]["responses"]
            assert raised(method) <= {int(status) for status in responses}, path
            assert "application/problem+json" in responses["503"]["content"]

    def test_envelope_and_query(self, client) -> None:
        c, seen = client
        response = c.get(
            "/v1/ops/work-items",
            params=[("status", "running"), ("status", "queued"), ("page_size", "20")],
        )
        assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
        body = response.json()
        assert body["data"]["items"][0]["created_at"] == "2026-12-17T10:00:00.000+09:00"
        meta = body["meta"]
        assert meta["page"] == {"page_size": 20, "next_cursor": "n1"}
        assert (meta["live_cursor"], meta["ledger_id"], meta["request_id"]) == ("12", "L1", "rid")
        assert meta["sources"][0]["status"] == "stale"
        assert seen[-1].query == {"status": ["running", "queued"]} and seen[-1].page_size == 20
        assert c.get("/v1/ops/panels").json()["meta"].get("page") is None

    def test_errors(self, client) -> None:
        c, _ = client
        for params, code in [
            ({"page_size": "0"}, "INVALID_QUERY"),
            ({"page_size": "x"}, "INVALID_QUERY"),
            ({"cursor": "forged"}, "CURSOR_TAMPERED"),
            ({"status": "bad"}, "INVALID_FILTER"),
        ]:
            response = c.get("/v1/ops/work-items", params=params)
            assert response.status_code == 422 and response.json()["code"] == code
            assert response.headers["content-type"] == "application/problem+json"
        denied = c.get("/v1/ops/work-items/update_request/r1")
        assert denied.status_code == 404  # denied_status로 숨김
        assert denied.json()["code"] == "NOT_FOUND"  # 거절 코드를 흘리지 않는다
        assert c.get("/v1/ops/dagster/catalog").status_code == 500  # 모델이 틀린 reader는 서버 오류


class TestRouterGuards:
    def _app(self, store, *, specs=None, denied=403, conflicts=None, all_actors=True):
        app = FastAPI()

        async def auth():
            return app.state.caller

        app.state.caller = replace(CALLER, all_actors=all_actors)
        app.include_router(
            build_action_router(
                store,
                authenticate=auth,
                targets=TARGETS,
                execute=AsyncMock(return_value=ActionDecision("accepted")),
                validate=lambda req: None,
                extra_tiers={"x.map.dataset_preview": 0},
                history_cursor=CursorCodec({"k1": b"c" * 32}, "k1"),
                param_specs=specs,
                denied_status=denied,
                unresolved_conflicts=conflicts,
            )
        )
        return TestClient(app, headers={"Idempotency-Key": KEY})

    def _store(self):
        store = AsyncMock()
        store.begin.return_value = ActionBegin("new", None, "token")
        store.complete.return_value = record(result="accepted", http_status=200, reason_code=None)
        store.find_unresolved.return_value = None
        store.get.return_value = None
        return store

    def test_param_specs_enforced_by_router(self) -> None:
        spec = [P(name="cron", kind="cron", required=True, min_minute_step=10)]
        client = self._store()
        app = self._app(client, specs=lambda caller, req: spec)
        cron = {
            "action": "schedule.set_cron",
            "target": {"kind": "schedule", "id": "s"},
            "reason": "야간 부하 분산",
        }
        assert (
            app.post("/actions", json=cron | {"params": {"cron": "*/5 * * * *"}}).json()["code"]
            == "PARAM_INVALID_CRON"
        )
        assert app.post("/actions", json=cron).json()["code"] == "PARAM_REQUIRED"
        ok = app.post("/actions", json=cron | {"params": {"cron": "*/30 * * * *"}})
        assert ok.status_code == 200
        assert client.begin.await_args.kwargs["tier"] == 2

    def test_unresolved_target_blocks_new_intent_only(self) -> None:
        store = self._store()
        app = self._app(store)  # 기본은 잠그지 않는다(opt-in)
        cron = {
            "action": "schedule.set_cron",
            "target": {"kind": "schedule", "id": "s"},
            "reason": "야간 부하 분산",
        }
        assert app.post("/actions", json=cron).status_code == 200
        store.find_unresolved.assert_not_awaited()
        store = self._store()
        store.find_unresolved.return_value = ("other", "1b0f6c1e-4f6a-4d0a-8f1e-2f6c1e4f6a4d")
        app = self._app(store, conflicts=UNRESOLVED_SAME_SCHEDULE)
        response = app.post("/actions", json=cron)
        body = response.json()
        assert response.status_code == 409 and body["code"] == "TARGET_UNRESOLVED"
        assert (body["blocking_actor"], body["blocking_action_id"]) == (
            "other",
            "1b0f6c1e-4f6a-4d0a-8f1e-2f6c1e4f6a4d",
        )
        store.begin.assert_not_awaited()
        # 호출자가 실행할 수 있는 동작만 센다
        assert store.find_unresolved.await_args.kwargs["actions"] == frozenset(
            {"schedule.set_cron"}
        )
        # 볼 수 없는 계정의 동작이면 막기만 하고 누가 한 어떤 동작인지는 답하지 않는다.
        narrow = self._app(store, conflicts=UNRESOLVED_SAME_SCHEDULE, all_actors=False)
        response = narrow.post("/actions", json=cron)
        body = response.json()
        assert response.status_code == 409 and body["code"] == "TARGET_UNRESOLVED"
        assert not {"blocking_actor", "blocking_action_id"} & body.keys()
        assert "other" not in response.text
        store.find_unresolved.return_value = ("op", "1b0f6c1e-4f6a-4d0a-8f1e-2f6c1e4f6a4d")
        assert narrow.post("/actions", json=cron).json()["blocking_actor"] == "op"
        store.begin.assert_not_awaited()
        store.find_unresolved.return_value = ("op", KEY)  # 막는 행이 내 같은 키면 재전송이다
        app.post("/actions", json=cron)
        store.begin.assert_awaited()
        dry = {
            "action": "dataset.refresh",
            "target": {"kind": "dataset", "id": "d"},
            "dry_run": True,
        }
        store.find_unresolved.reset_mock()
        app.post("/actions", json=dry)
        store.find_unresolved.assert_not_awaited()
        assert store.begin.await_args.kwargs["tier"] == 0  # 미리보기는 tier 0으로 남긴다

    def test_same_schedule_rule_does_not_lock_runs(self) -> None:
        run = OpsActionRequest(
            action="run.force_terminate", target=OpsActionTarget(kind="run", id=RUN)
        )
        sched = OpsActionRequest(
            action="schedule.stop", target=OpsActionTarget(kind="schedule", id="s")
        )
        assert UNRESOLVED_SAME_SCHEDULE(run) is None  # 결과 미상 재실행이 강제 종료를 막지 않는다
        assert "schedule.set_cron" in (UNRESOLVED_SAME_SCHEDULE(sched) or ())

    def test_denied_404_and_history_query_problems(self) -> None:
        store = self._store()
        app = self._app(store, denied=404)
        app.app.state.caller = ActionAccess("op", frozenset({"ops:read"}), frozenset(), TIERS)
        for response in (
            app.get("/actions", params={"target_kind": "a", "target_id": "b"}),
            app.post("/actions", json={}),
            app.get(f"/actions/{KEY}"),
        ):
            assert (response.status_code, response.json()["code"]) == (404, "NOT_FOUND")
        app.app.state.caller = CALLER
        for params in (
            {"target_kind": "a"},
            {"target_kind": "a", "target_id": "b", "page_size": "0"},
            {"target_kind": "a", "target_id": "b", "x": "1"},
        ):
            response = app.get("/actions", params=params)
            assert response.status_code == 422
            assert response.headers["content-type"] == "application/problem+json"

    def test_missing_extension_tier_is_a_clear_error(self) -> None:
        access = ActionAccess("op", frozenset({"ops:read"}), frozenset({"x.map.dataset_preview"}))
        with pytest.raises(ValueError, match="tier"):
            access.allowed("x.map.dataset_preview")
