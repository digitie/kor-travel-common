# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""가짜 원장과 Dagster로 운영 동작의 권한·멱등·저장 경계를 확인한다."""

from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, call

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kortravelcommon.ops import failure_actions
from kortravelcommon.ops.action_handler import ActionAccess, ActionDecision, build_action_router
from kortravelcommon.ops.action_store import ActionBegin, ActionRecord
from kortravelcommon.ops.cursor import CursorCodec
from kortravelcommon.ops.dagster_actions import (
    DAGSTER_TARGETS,
    DagsterActions,
    validate_dagster_action,
)
from kortravelcommon.ops.events import LedgerConfig
from kortravelcommon.ops.models import OpsActionRequest

RUN = "a6dae546-b869-400a-8656-bb495772fd78"
KEY = "bdeeb570-0762-43c0-aa83-d23db925d079"
BODY = {"action": "run.cancel", "target": {"kind": "run", "id": RUN}, "reason": "운영 확인 완료"}
ADMIN = ActionAccess("operator", frozenset({"ops:read"}), frozenset(DAGSTER_TARGETS))
CONTROLS = DagsterActions("site", "repo", frozenset({"app/id"}), frozenset({"stateful"}))


def record(result="accepted", effect=None, **values):
    return SimpleNamespace(
        actor=ADMIN.actor,
        action_id=KEY, action="run.cancel", target_kind="run", target_id=RUN, state="done",
        result=result, effect=effect, reason_code=None, http_status=200, **values,
    )


@pytest.fixture
def api():
    store = AsyncMock()
    store.begin.return_value = ActionBegin("new", None, "token")
    store.complete.return_value = record()
    store.get.return_value = record()
    execute = AsyncMock(return_value=ActionDecision("accepted"))
    app = FastAPI()

    async def auth():
        return app.state.caller

    app.state.caller = ADMIN
    app.include_router(build_action_router(
        store, authenticate=auth, targets=DAGSTER_TARGETS, execute=execute,
        validate=validate_dagster_action,
    ))
    with TestClient(app, headers={"Idempotency-Key": KEY}) as client:
        yield client, store, execute


@pytest.mark.parametrize(
    ("kind", "status", "code"),
    [("in_progress", 409, "IDEMPOTENCY_IN_PROGRESS"),
     ("mismatch", 409, "IDEMPOTENCY_KEY_MISMATCH"), ("replay", 200, None)],
)
def test_duplicate_never_executes(api, kind, status, code):
    client, store, execute = api
    store.begin.return_value = ActionBegin(kind, record())
    response = client.post("/actions", json=BODY)
    assert response.status_code == status
    assert response.headers["cache-control"] == "no-store"
    if code:
        assert response.json()["code"] == code
    else:
        assert response.headers["idempotency-replayed"] == "true"
    execute.assert_not_awaited()
    store.complete.assert_not_awaited()


def test_confirmation_before_begin_and_revoked_access(api):
    client, store, execute = api
    force = {**BODY, "action": "run.force_terminate"}
    for body, code in [
        ({**BODY, "reason": ""}, "REASON_REQUIRED"),
        (force, "CONFIRM_TEXT_MISMATCH"),
        ({**BODY, "dry_run": True}, "DRY_RUN_UNSUPPORTED"),
        ({**BODY, "params": {"location": "x"}}, "BAD_PARAMS"),
        ({**BODY, "target": {"kind": "run", "id": "other"}}, "BAD_TARGET"),
    ]:
        assert client.post("/actions", json=body).json()["code"] == code
    assert client.post("/actions", json=BODY, headers={"Idempotency-Key": "x"}).status_code == 422
    store.begin.assert_not_awaited()
    client.app.state.caller = ActionAccess("operator", frozenset({"ops:read"}), frozenset())
    assert client.post("/actions", json=BODY).status_code == 403
    assert client.get("/actions/" + KEY).status_code == 403
    store.get.assert_not_awaited()
    execute.assert_not_awaited()


def test_status_owner_and_role_are_checked(api):
    client, store, _ = api
    assert client.get("/actions/" + KEY).json()["data"]["result"] == "accepted"
    store.get.assert_awaited_once_with("operator", KEY, allowed_actions=ADMIN.actions)
    store.get.return_value = None
    assert client.get("/actions/" + KEY).status_code == 404
    store.get.return_value = record()
    client.app.state.caller = ActionAccess(
        "operator", frozenset({"ops:read"}), frozenset({"sensor.start"}),
    )
    assert client.get("/actions/" + KEY).status_code == 404


def test_lost_lease_reads_winning_attempt_without_resubmission(api):
    client, store, execute = api
    store.complete.side_effect = LookupError("stale token")
    store.get.return_value = record("unchanged")
    response = client.post("/actions", json=BODY)
    assert response.json()["data"]["result"] == "unchanged"
    store.get.assert_awaited_once_with(
        "operator", KEY, allowed_actions=frozenset({"run.cancel"}),
    )
    execute.assert_awaited_once()


def test_unknown_has_no_internal_error_and_is_stored(api):
    client, store, execute = api
    execute.side_effect = RuntimeError("private")
    store.complete.return_value = record("unknown")
    store.complete.return_value.http_status = 202
    response = client.post("/actions", json=BODY)
    assert response.status_code == 202 and "private" not in response.text
    claim = store.begin.return_value.token
    assert store.complete.await_args.kwargs == {
        "actor": "operator", "action_id": KEY, "token": claim, "result": "unknown",
        "http_status": 202, "reason_code": "ACTION_FAILED", "effect": None,
    }


def run_node():
    return {
        "__typename": "Run", "runId": RUN, "jobName": "task", "status": "FAILURE", "tags": [],
        "repositoryOrigin": {"repositoryLocationName": "site", "repositoryName": "repo"},
        "mode": "default", "stepKeysToExecute": None, "solidSelection": None,
        "assetSelectionCount": 0, "assetCheckSelectionCount": 0,
    }


@pytest.mark.anyio
@pytest.mark.parametrize("field", ["jobName", "tags", "solidSelection", "repositoryOrigin"])
async def test_stateful_partial_and_foreign_runs_never_reexecute(field):
    node = run_node()
    node[field] = {"jobName": "stateful", "tags": [{"key": "app/id"}],
                   "solidSelection": ["x"], "repositoryOrigin": {}}[field]
    call = AsyncMock(return_value={"data": {"runOrError": node}})
    req = OpsActionRequest.model_validate({**BODY, "action": "run.reexecute"})
    result = await CONTROLS.execute(call, ADMIN, req)
    if field == "repositoryOrigin":
        assert result.rejected_status == 404
    else:
        assert result.result == "blocked"
        actions = CONTROLS.run_allowed(ADMIN, node)
        assert next(a for a in actions if a.action == req.action).disabled_reason
    assert call.await_count == 1


@pytest.mark.anyio
async def test_ambiguous_mutation_is_not_a_preflight_failure():
    node = {**run_node(), "status": "STARTED", "canTerminate": True}
    req = OpsActionRequest.model_validate(BODY)
    call = AsyncMock(side_effect=[TimeoutError(), {"data": {"runOrError": node}}, TimeoutError()])
    assert (await CONTROLS.execute(call, ADMIN, req)).result == "blocked"
    assert (await CONTROLS.execute(call, ADMIN, req)).result == "unknown"
    assert "SAFE_TERMINATE" in call.await_args.args[0]


@pytest.mark.anyio
@pytest.mark.parametrize("kind", ["sensor", "schedule"])
@pytest.mark.parametrize("verb", ["start", "stop"])
async def test_switch_uses_server_identity_and_current_state(kind, verb):
    state = {"id": "server", "status": "RUNNING" if verb == "stop" else "STOPPED"}
    repo = {"__typename": "Repository", "name": "repo", "location": {"name": "site"},
            kind + "s": [{"name": "item", kind + "State": state}]}
    name = "ScheduleStateResult" if kind == "schedule" else (
        "Sensor" if verb == "start" else "StopSensorMutationResult"
    )
    call = AsyncMock(side_effect=[
        {"data": {"repositoryOrError": repo}}, {"data": {"change": {"__typename": name}}},
        {"data": {"repositoryOrError": repo}}, {"data": {"repositoryOrError": repo}},
    ])
    req = OpsActionRequest.model_validate({
        "action": kind + "." + verb, "target": {"kind": kind, "id": "item"},
    })
    assert (await CONTROLS.execute(call, ADMIN, req)).result == "accepted"
    assert call.await_args.args[1] == (
        {"id": "server"} if verb == "stop" else {"selector": {
            "repositoryLocationName": "site", "repositoryName": "repo", kind + "Name": "item",
        }}
    )
    state["status"] = "RUNNING" if verb == "start" else "STOPPED"
    assert (await CONTROLS.execute(call, ADMIN, req)).result == "unchanged"
    repo["location"]["name"] = "foreign"
    assert (await CONTROLS.execute(call, ADMIN, req)).result == "blocked"
    assert call.await_count == 4


@pytest.mark.anyio
@pytest.mark.parametrize(("verb", "state", "updated"), [
    ("ack", "muted", "acked"), ("mute", "open", "muted"), ("unmute", "muted", "open"),
])
async def test_failure_updates_existing_row_and_emits_once(monkeypatch, verb, state, updated):
    actor = ActionAccess("operator", ADMIN.scopes, frozenset(failure_actions.FAILURE_TARGETS))
    req = OpsActionRequest.model_validate({
        "action": "failure." + verb, "target": {"kind": "failure_signature", "id": "sig"},
        "params": {"memo": "=".join(("token", "private-value"))} if verb == "ack" else {},
    })
    engine = MagicMock()
    conn = engine.begin.return_value.__aenter__.return_value = AsyncMock()
    conn.scalar.return_value = state
    cfg = LedgerConfig(namespace_key=1, schema="app")
    emit = AsyncMock()
    monkeypatch.setattr(failure_actions, "_emit_signature", emit)
    result = await failure_actions.execute_failure_action(engine, cfg, actor, req)
    assert result.result == "accepted"
    assert "FOR UPDATE" in str(conn.scalar.await_args.args[0])
    query, params = conn.execute.await_args.args
    assert "app.ops_failure_signature" in str(query) and f"state = '{updated}'" in str(query)
    if verb == "ack":
        assert "mute_until = NULL" in str(query) and params["actor"] == "operator"
        assert "private-value" not in params["memo"]
    if verb == "mute":
        assert params["hours"] == 24
    emit.assert_awaited_once_with(conn, cfg, "sig")


def test_visible_actions_and_records_follow_current_permissions():
    caller = ActionAccess("operator", ADMIN.scopes, frozenset({"run.cancel", "sensor.stop"}))
    names = ["sensor.stop", "schedule.start", "run.cancel"]
    assert caller.visible(iter(names)) == ["sensor.stop", "run.cancel"]
    assert caller.can_read(record())
    assert not ActionAccess("operator", frozenset(), caller.actions).can_read(record())
    assert not ActionAccess("other", caller.scopes, caller.actions).can_read(record())
    assert not ActionAccess("operator", caller.scopes, frozenset()).can_read(record())


def test_cannot_observe_foreign_record_on_store_mismatch(api):
    client, store, execute = api
    other = record()
    other.actor = "other"
    store.get.return_value = other
    assert client.get(f"/actions/{KEY}").status_code == 404
    assert client.post(f"/actions/{KEY}/recover").status_code == 404
    execute.assert_not_awaited()
    store.complete.assert_not_awaited()


def test_partial_revocation_filters_before_status_or_recovery(api):
    client, store, execute = api
    client.app.state.caller = ActionAccess(
        ADMIN.actor, ADMIN.scopes, frozenset({"sensor.start", "failure.ack", "invalid"}),
    )
    store.get.return_value = None
    assert client.get(f"/actions/{KEY}").status_code == 404
    assert client.post(f"/actions/{KEY}/recover").status_code == 404
    expected = call(ADMIN.actor, KEY, allowed_actions=frozenset({"sensor.start"}))
    assert store.get.await_args_list == [expected, expected]
    store.resolve_unknown.assert_not_awaited()
    store.reopen_for_recover.assert_not_awaited()
    execute.assert_not_awaited()


@pytest.mark.parametrize("missing", [False, True])
def test_requery_race_looks_up_only_the_observed_action(missing):
    store = AsyncMock()
    store.get.side_effect = [record("unknown", tier=2), None if missing else record()]
    store.resolve_unknown.return_value = None
    app = FastAPI()

    async def auth():
        return ADMIN

    app.include_router(build_action_router(
        store, authenticate=auth, targets=DAGSTER_TARGETS, execute=AsyncMock(),
        validate=validate_dagster_action,
        observe=AsyncMock(return_value=ActionDecision("accepted")),
    ))
    with TestClient(app) as client:
        response = client.get(f"/actions/{KEY}")
    assert response.status_code == (404 if missing else 200)
    assert store.get.await_args_list == [
        call(ADMIN.actor, KEY, allowed_actions=ADMIN.actions),
        call(ADMIN.actor, KEY, allowed_actions=frozenset({"run.cancel"})),
    ]


def test_requery_keeps_the_account_name():
    store = AsyncMock()
    store.get.return_value = record("unknown", tier=2)
    store.resolve_unknown.return_value = record()
    app = FastAPI()

    async def auth():
        return replace(ADMIN, actor_name="kim")

    app.include_router(build_action_router(
        store, authenticate=auth, targets=DAGSTER_TARGETS, execute=AsyncMock(),
        validate=validate_dagster_action,
        observe=AsyncMock(return_value=ActionDecision("accepted", effect={"revision": 1})),
    ))
    with TestClient(app) as client:
        assert client.get(f"/actions/{KEY}").status_code == 200
    assert store.resolve_unknown.await_args.kwargs["effect"] == {
        "revision": 1, "actor_name": "kim",
    }


@pytest.mark.parametrize("field", ["actor", "action_id", "action"])
def test_lost_lease_never_returns_unrelated_result(api, field):
    client, store, _ = api
    store.complete.side_effect = LookupError("stale token")
    other = record()
    setattr(other, field, "other")
    other.effect = {"private": "hidden"}
    store.get.return_value = other
    response = client.post("/actions", json=BODY)
    assert response.status_code == 409
    assert "hidden" not in response.text


def test_the_account_name_is_saved_with_the_request(api):
    client, store, _ = api
    client.app.state.caller = replace(ADMIN, actor_name="kim")
    store.complete.return_value = record(effect={"actor_name": "kim"})
    response = client.post("/actions", json=BODY)
    assert store.begin.await_args.kwargs["actor_name"] == "kim"
    # 이름만 있으면 결과가 없는 것과 같다.
    assert response.json()["data"]["effect"] is None


@pytest.mark.parametrize(
    ("expired", "shown"), [(False, ("in_progress", None)), (True, ("done", "unknown"))],
)
def test_history_shows_a_lost_action_as_unknown(expired, shown):
    now = datetime.now(UTC)
    row = ActionRecord(
        ADMIN.actor, KEY, "run.cancel", "run", RUN, 2, None, "f" * 64, None, "in_progress",
        None, None, {"actor_name": "kim"}, None, now, now, now, 1, {}, False, None,
        lease_expired=expired,
    )
    store = AsyncMock()
    store.list_for_target.return_value = ([row], None)
    app = FastAPI()

    async def auth():
        return ADMIN

    app.include_router(build_action_router(
        store, authenticate=auth, targets=DAGSTER_TARGETS, execute=AsyncMock(),
        validate=validate_dagster_action, history_cursor=CursorCodec({"k1": b"c" * 32}, "k1"),
    ))
    with TestClient(app) as client:
        [item] = client.get(f"/actions?target_kind=run&target_id={RUN}").json()["data"]["items"]
    assert (item["state"], item["result"]) == shown
    assert item["actor_name"] == "kim" and item["effect"] is None
