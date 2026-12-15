# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""브리지 소유권 미확정 시 한 실행만 보류하고 원장·경보·실시간 로그를 함께 복구한다."""

from __future__ import annotations

from unittest.mock import Mock

import pytest
from fakedagster import FakeDagster, _cursor
from opspg import _exec_all, drop_ledger, make_ledger
from sqlalchemy import text
from test_ops_bridge_pg import _bridge, _events

from kortravelcommon.ops.dagster_bridge import BridgeRun, DeferBridgeRun
from kortravelcommon.ops.failure_store import failure_store_upgrade_sql, record_run_finished

pytestmark = [pytest.mark.anyio, pytest.mark.pg]

_LOCATION = "kor_travel_map"


class _RunPages(FakeDagster):
    defer_logs = False

    async def execute(self, operation, variables):
        page = await super().execute(operation, variables)
        # 첫 쪽에서 읽은 실패 이벤트도 두 번째 쪽에서 소유권이 어긋나면 보류해야 한다.
        if (self.defer_logs and operation == "KtOpsRunEvents"
                and variables["runId"] == "retry" and variables["afterCursor"] == _cursor(2)):
            if self.defer_logs == "logs":
                raise DeferBridgeRun
            bad = {"runId": "foreign"} if self.defer_logs == "foreign" else {}
            page["logsForRun"]["events"].append(bad)
        return page


@pytest.mark.parametrize("defer_at", ["logs", "prepare", "foreign", "missing"])
@pytest.mark.parametrize("stored", [False, True], ids=["new", "resuming"])
async def test_defer_only_unverified_run_and_recover_once(admin_engine, defer_at, stored):
    fake = _RunPages()
    # 생성 역순으로 보류 대상을 먼저 만난다. 서로 다른 작업이라 경보가 병합되지 않는다.
    fake.add_run("good", location=_LOCATION, job="publish", status="FAILURE", t=200)
    fake.add_run("retry", location=_LOCATION, job="sync", status="FAILURE", t=20)
    fake.next_id = 2
    fake.add_event("retry", "STEP_FAILURE", "parse", 2000)
    fake.add_event("retry", "ENGINE_EVENT", None, 2100)
    fake.add_event("good", "STEP_FAILURE", "send", 3000)
    fake.defer_logs = defer_at if defer_at != "prepare" else False
    defer_prepare = defer_at == "prepare"
    prepared: list[tuple[str, str | None]] = []
    finished: list[str] = []
    final = {"good": _cursor(4), "retry": _cursor(3)}

    async def prepare(run: BridgeRun, cursor: str | None):
        prepared.append((run.run_id, cursor))
        assert cursor == final[run.run_id]
        if defer_prepare and run.run_id == "retry":
            return None
        return {"run": run.run_id, "tail": cursor}

    async def finish(conn, run: BridgeRun):
        assert run.terminal_payload == {"run": run.run_id, "tail": final[run.run_id]}
        assert await record_run_finished(conn, ledger.cfg, run, alerts_enabled=True)
        finished.append(run.run_id)

    ledger = await make_ledger(admin_engine, maintenance=False)
    hub = Mock()
    bridge = _bridge(
        ledger, fake, repositories={_LOCATION: "__repo__"}, hub=hub,
        prepare_finished=prepare, on_run_finished=finish,
        overlap_ids=0, overlap_seconds=0, page_limit=1,
    )
    table = ledger.cfg.q("ops_bridge_run")
    state = ledger.cfg.q("ops_bridge_state")
    start = _cursor(1) if stored else None

    async def check_commit(expected: list[str]) -> None:
        # 별도 연결에서 정상 실행의 커밋과 보류 실행의 기존 위치를 동시에 확인한다.
        assert finished == expected
        rows = [(key, "FAILURE", final[key], True) for key in expected]
        if stored and "retry" not in expected:
            rows.append(("retry", "STARTED", start, False))
        async with ledger.app.connect() as db:
            assert await db.scalar(text(f"SELECT runs_updated_after FROM {state}")) == (
                200 if "retry" in expected else 10
            )
            assert (await db.execute(text(
                f"SELECT run_id, status, log_cursor, finished FROM {table} ORDER BY run_id"
            ))).all() == rows
            for name in ("ops_run_summary", "ops_failure_occurrence"):
                ids = await db.scalars(text(f"SELECT run_id FROM {ledger.cfg.q(name)} ORDER BY 1"))
                assert ids.all() == expected
            alerts = await db.execute(text(
                f"SELECT run_id, status FROM {ledger.cfg.q('ops_alert_delivery')} ORDER BY run_id"
            ))
            assert alerts.all() == [(key, "pending") for key in expected]
        assert [e[2] for e in await _events(ledger, "dagster.run")] == expected
        steps = {"good": "good:send", "retry": "retry:parse"}
        assert [e[2] for e in await _events(ledger, "dagster.step")] == [steps[k] for k in expected]
        signatures = await _events(ledger, "failure.signature")
        assert len(signatures) == len({e[2] for e in signatures}) == len(expected)
        lines = [call.args[-1] for call in hub.publish_volatile.call_args_list]
        expected_lines = [("good", "STEP_FAILURE")]
        if "retry" in expected:
            expected_lines.extend([("retry", "STEP_FAILURE"), ("retry", "ENGINE_EVENT")])
        assert [(line["run_id"], line["event_type"]) for line in lines] == expected_lines

    try:
        await _exec_all(ledger.admin, failure_store_upgrade_sql(ledger.cfg), role=ledger.owner)
        async with ledger.app.begin() as db:
            await db.execute(text(f"UPDATE {state} SET runs_updated_after = 10"))
            if stored:
                await db.execute(text(
                    f"INSERT INTO {table} (run_id, job_key, status, update_time, log_cursor) "
                    "VALUES ('retry', :job, 'STARTED', 10, :cursor)"
                ), {"job": _LOCATION + ":sync", "cursor": start})

        first = await bridge.poll_once()
        assert first is not None and first.run_ids == ["good"]
        assert first.run_events == first.step_events == first.finished == 1
        await check_commit(["good"])

        fake.defer_logs = defer_prepare = False
        recovered = await bridge.poll_once()
        assert recovered is not None and recovered.run_ids == ["retry"]
        assert recovered.run_events == recovered.step_events == recovered.finished == 1
        await check_commit(["good", "retry"])

        idle = await bridge.poll_once()
        assert idle is not None and idle.run_ids == []
        assert idle.run_events == idle.step_events == idle.finished == 0
        await check_commit(["good", "retry"])
        attempts = [("retry", final["retry"])] if defer_at == "prepare" else []
        assert prepared == [*attempts, ("good", final["good"]), ("retry", final["retry"])]
        pages = [(args["runId"], args["afterCursor"]) for op, args in fake.calls
                 if op == "KtOpsRunEvents"]
        retry_pages = [("retry", start), ("retry", _cursor(2))]
        assert pages == [*retry_pages, ("good", None), *retry_pages]
    finally:
        await bridge.step_down()
        await bridge.leader_engine.dispose()
        await drop_ledger(ledger)
