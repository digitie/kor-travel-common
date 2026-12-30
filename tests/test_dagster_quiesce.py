# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""가짜 Dagster로 멈추기와 되살리기의 실패 경로를 본다. 실제 Dagster 시험은 tests/live에 있다."""

import contextlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import dagster_quiesce as tool  # noqa: E402


LOC = "app.definitions"
FAST = ["--settle", "0.05", "--interval", "0.02"]


class Fake:
    """일정과 감지기의 상태만 흉내 낸다. `on`에 넣은 함수는 요청마다 먼저 불린다."""

    def __init__(self):
        self.items = {}
        self.changes = []
        self.runs = []
        self.ticks = {}
        self.due = []  # 모든 일정의 지나간 시각
        self.fail = {}  # 이름 -> 몇 번 실패할지(-1은 계속)
        self.on = lambda what: None
        self.loaded = time.time() - 50  # webserver가 목록을 읽은 때
        self.swap = None  # 코드 서버가 바뀌었지만 webserver가 아직 읽지 않은 새 버전
        self.can_reload = True
        self.down = 0
        self.missing = 0
        for kind, name, status, default, cron, jobs in (
            ("schedule", "monthly", "RUNNING", "RUNNING", "0 3 1 * *", ["monthly_job"]),
            ("schedule", "five", "RUNNING", "STOPPED", "*/5 * * * *", ["five_job"]),
            ("schedule", "off", "STOPPED", "RUNNING", "0 1 * * *", ["off_job"]),
            ("sensor", "retry_five", "RUNNING", "RUNNING", None, ["five_job"]),
            ("sensor", "retry_monthly", "RUNNING", "RUNNING", None, ["monthly_job"]),
        ):
            self.add(kind, name, status, default, cron, jobs, explicit=status != default)
        self.add("schedule", "other", "RUNNING", "RUNNING", "0 0 * * *", ["x"], location="other.definitions")

    def add(self, kind, name, status, default, cron=None, jobs=(), explicit=False, location=LOC):
        self.items[location, kind, name] = {"status": status, "default": default, "cron": cron, "jobs": list(jobs),
                                            "explicit": explicit}

    def status(self, name, location=LOC):
        return next(v["status"] for (loc, _, n), v in self.items.items() if n == name and loc == location)

    def set(self, name, status, explicit=True):
        for (loc, _, n), v in self.items.items():
            if n == name and loc == LOC:
                v.update(status=status, explicit=explicit)

    def nodes(self):
        nodes = []
        for loc in sorted({k[0] for k in self.items}):
            if loc == LOC and self.missing:
                continue
            node = {"name": "__repository__", "location": {"name": loc}, "schedules": [], "sensors": []}
            for (where, kind, name), v in self.items.items():
                if where != loc:
                    continue
                row = {"id": f"{kind}/{name}", "name": name, "defaultStatus": v["default"], "canReset": v["explicit"],
                       f"{kind}State": {"status": v["status"]}}
                if kind == "schedule":
                    row |= {"cronSchedule": v["cron"], "pipelineName": v["jobs"][0]}
                else:
                    row["targets"] = [{"pipelineName": j} for j in v["jobs"]]
                node[kind + "s"].append(row)
            nodes.append(node)
        return nodes

    def answer(self, query, variables):
        if "workspaceLocationEntryOrError" in query:
            return {"workspaceLocationEntryOrError": {
                "__typename": "WorkspaceLocationEntry", "loadStatus": "LOADED", "updatedTimestamp": self.loaded,
                "locationOrLoadError": {"__typename": "PythonError" if self.missing else "RepositoryLocation"}}}
        if "reloadRepositoryLocation" in query:
            self.on("reload")
            if self.can_reload:
                self.loaded = time.time()
                self.missing = max(0, self.missing - 1)
                if self.swap:
                    self.swap()
            return {"reloadRepositoryLocation": {"__typename": "WorkspaceLocationEntry"}}
        if "repositoriesOrError" in query:
            self.on("catalog")
            nodes = self.nodes()
            self.missing = max(0, self.missing - 1)
            return {"repositoriesOrError": {"__typename": "RepositoryConnection", "nodes": nodes}}
        if "repositoryOrError" in query:
            self.on("ticks")
            node = {"__typename": "Repository", "schedules": [], "sensors": []}
            for (loc, kind, name) in self.items:
                if loc == LOC:
                    node[kind + "s"].append({"name": name, f"{kind}State": {"ticks": self.ticks.get(name, [])}})
            return {"repositoryOrError": node}
        if '"RunStatus"' in query:
            return {"__type": {"enumValues": [{"name": n} for n in (
                "QUEUED", "STARTED", "SUSPENDED", "SUCCESS", "FAILURE", "CANCELED")]}}
        if "runsOrError" in query:
            assert "SUSPENDED" in variables["f"]["statuses"] and "SUCCESS" not in variables["f"]["statuses"]
            self.on("runs")
            return {"runsOrError": {"__typename": "Runs", "results": list(self.runs)}}
        if "beforeTimestamp" in query:
            ticks = self.ticks.get(variables["s"]["scheduleName"], [])
            return {"scheduleOrError": {"__typename": "Schedule", "scheduleState": {"ticks": ticks}}}
        if "futureTicks" in query:
            found = [{"timestamp": t} for t in self.due if variables["c"] <= t < variables["u"]][:variables["n"]]
            return {"scheduleOrError": {"__typename": "Schedule", "futureTicks": {"results": found}}}
        action = "stop" if "stop" in query else "start"
        assert action in query and "reset" not in query.lower()
        value = variables["v"]
        kind, name = value.split("/") if action == "stop" else (
            ("schedule", value["scheduleName"]) if "scheduleName" in value else ("sensor", value["sensorName"]))
        self.on(f"{action} {name}")
        field = {"stopschedule": "stopRunningSchedule"}.get(action + kind, f"{action}{kind.title()}")
        left = self.fail.get((action, name), 0)
        if left:
            self.fail[action, name] = left - 1
            return {field: {"__typename": "PythonError", "message": "boom"}}
        self.changes.append((action, name))
        self.set(name, "STOPPED" if action == "stop" else "RUNNING")
        return {field: {"__typename": {"stopsensor": "StopSensorMutationResult", "startsensor": "Sensor"}.get(
            action + kind, "ScheduleStateResult")}}


def run_row(run_id, job, location=LOC):
    return {"runId": run_id, "status": "STARTED", "pipelineName": job, "tags": [],
            "repositoryOrigin": {"repositoryLocationName": location} if location else None}


class Case(unittest.TestCase):
    def setUp(self):
        fake = self.fake = Fake()

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if fake.down:
                    fake.down -= 1
                    return self.send_error(500)
                data = json.dumps({"data": fake.answer(body["query"], body["variables"])}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.state = Path(folder.name) / "state.json"
        self.workers = 0
        self.out = ""
        self.enterContext(mock.patch.object(tool.Dagster, "workers", lambda _: self.workers))
        self.started = time.time() - 100
        self.enterContext(mock.patch.object(tool.Dagster, "code_server_started", lambda _: self.started))
        self.enterContext(mock.patch.object(tool, "only_one", lambda _: contextlib.nullcontext()))
        self.enterContext(mock.patch.object(tool.signal, "signal", lambda *_: None))

    def call(self, *args):
        out = self.out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = tool.main(["--graphql-url", f"http://127.0.0.1:{self.server.server_port}/graphql", "--location", LOC,
                              "--code-server", "c", *args])
        self.out = out.getvalue()
        return code

    def pause(self, *args, stopped=("off",)):
        names = [part for name in stopped for part in ("--expect-stopped", name)]
        return self.call("pause", "--state", str(self.state), "--timeout", "3", *FAST, *names, *args)

    def restore(self, *args, timeout="3"):
        return self.call("restore", "--state", str(self.state), "--timeout", timeout, *FAST, *args)

    def replace_code_server(self, swap=lambda: None):
        """새 컨테이너는 떴지만 webserver에는 옛 목록이 남아 있다."""
        self.started, self.fake.swap = time.time(), swap

    def statuses(self):
        return {name: v["status"] for (loc, _, name), v in self.fake.items.items() if loc == LOC}

    ORIGINAL = {"monthly": "RUNNING", "five": "RUNNING", "off": "STOPPED", "retry_five": "RUNNING", "retry_monthly": "RUNNING"}
    PAUSED = dict.fromkeys(ORIGINAL, "STOPPED")

    def archived(self):
        return list(self.state.parent.glob("state.json.restored-*"))


class ObserverTransitionTest(unittest.TestCase):
    def setUp(self):
        self.calls = []

    def pause(self, *, fail="", runs=()):
        active = iter(runs)

        def step(name):
            self.calls.append(name)
            return name != fail

        def busy():
            if not step("active"):
                raise TimeoutError
            return next(active, False)

        return tool.pause_with_observers(
            ["launcher"], stop=lambda group: step("stop " + group[0]),
            drain=lambda: step("drain"), observers=lambda: ["observer"],
            catch_up=lambda group: step("tick " + group[0]), active=busy,
            recover=lambda group: step("recover " + group[0]),
        )

    def test_completion_run_restarts_drain_and_tick_barrier(self):
        self.assertTrue(self.pause(runs=[True, False, False]))
        self.assertEqual(self.calls, [
            "stop launcher", "drain", "tick observer", "active",
            "drain", "tick observer", "active", "stop observer", "active",
        ])

    def test_failure_before_final_stop_leaves_observers_running(self):
        for failed in ("stop launcher", "drain", "tick observer"):
            with self.subTest(failed=failed):
                self.calls.clear()
                self.assertFalse(self.pause(fail=failed))
                self.assertNotIn("stop observer", self.calls)

    def test_partial_stop_or_late_run_recovers_observers_only(self):
        for failed, runs in [("stop observer", []), ("", [False, True])]:
            self.calls.clear()
            self.assertFalse(self.pause(fail=failed, runs=runs))
            self.assertEqual(self.calls[-1], "recover observer")

    def test_lost_final_read_never_reports_success(self):
        active = mock.Mock(side_effect=[False, TimeoutError])
        recovered = mock.Mock()
        with self.assertRaises(TimeoutError):
            tool.pause_with_observers(
                [], stop=lambda group: True, drain=lambda: True, observers=lambda: ["watch"],
                catch_up=lambda group: True, active=active, recover=recovered,
            )
        recovered.assert_called_once_with(["watch"])

    def test_no_observers_still_checks_for_late_runs(self):
        self.assertFalse(tool.pause_with_observers(
            ["job"], stop=lambda group: True, drain=lambda: True, observers=list,
            catch_up=lambda group: self.fail("no observer"), active=lambda: True,
            recover=lambda group: self.fail("nothing to recover"),
        ))

    def test_restore_preserves_overrides_legacy_and_disabled_entries(self):
        saved = {key: {"status": "RUNNING", "default_status": "RUNNING"} for key in (
            "sensor:regular", "sensor:watch", "schedule:before", "sensor:gone",
            "sensor:manual", "schedule:lowered", "sensor:live", "sensor:off",
        )}
        saved["sensor:off"]["status"] = "STOPPED"
        saved["sensor:manual"]["stored"] = True
        saved["schedule:lowered"]["stored"] = False
        current = {key: key for key in saved if key != "sensor:gone"}
        current["sensor:new"] = "sensor:new"
        self.assertEqual(tool.restore_plan(
            saved, current, running=lambda name: name == "sensor:live",
            default=lambda name: "STOPPED", observer=lambda name: name == "sensor:watch",
        ), (["sensor:gone"], ["schedule:lowered"], [
            "sensor:watch", "sensor:manual", "sensor:regular", "schedule:before",
        ]))


class PauseTest(Case):
    def test_round_trip_restores_only_what_was_running(self):
        self.assertEqual(self.pause(), 0, self.out)
        self.assertEqual(self.statuses(), self.PAUSED)
        self.assertEqual(self.fake.status("other", "other.definitions"), "RUNNING")
        saved = json.loads(self.state.read_text(encoding="utf-8"))
        self.assertEqual(len(saved["instigators"]), 6)
        self.assertEqual(set(saved["instigators"][0]), {"location", "repository", "kind", "name", "status"})
        if os.name == "posix":
            self.assertEqual(self.state.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.call("check", "--state", str(self.state)), 0)
        self.assertEqual(self.restore(), 0, self.out)
        self.assertEqual(self.statuses(), self.ORIGINAL)
        self.assertNotIn(("start", "off"), self.fake.changes)
        self.assertNotIn("지나간 시각", self.out)
        self.assertEqual(len(self.archived()), 1)

    def test_refuses_unknown_stopped_and_changes_nothing(self):
        self.assertEqual(self.pause(stopped=()), 2)
        self.assertIn("적지 않은 이름: off", self.out)
        self.assertEqual(self.pause(stopped=("off", "five")), 2)
        self.assertEqual(self.fake.changes, [])
        self.assertFalse(self.state.exists())

    def test_evaluation_that_overwrites_the_stop_is_stopped_again(self):
        """돌던 확인이 끝나며 전에 읽은 '켜짐'을 다시 적는다. 두 번째로 볼 때 늦게 덮는 경우도 본다."""
        for late in (1, 2, 3):
            with self.subTest(late=late):
                self.fake.__init__()
                seen = []

                def overwrite(what, seen=seen, late=late):
                    if what == "catalog" and ("stop", "retry_five") in self.fake.changes:
                        seen.append(1)
                        if len(seen) == late:
                            self.fake.set("retry_five", "RUNNING")

                self.fake.on = overwrite
                self.assertEqual(self.pause(), 0, self.out)
                self.assertGreaterEqual(len(seen), late)
                self.assertEqual(self.fake.changes.count(("stop", "retry_five")), 2)
                self.assertEqual(self.statuses(), self.PAUSED)
                self.assertEqual(self.restore(), 0)

    def test_waits_for_running_ticks_runs_and_workers(self):
        for what in ("tick", "run", "ownerless", "worker"):
            with self.subTest(what=what):
                self.fake.__init__()
                looks = []
                if what == "tick":
                    self.fake.ticks["retry_five"] = [{"status": "STARTED", "timestamp": time.time()}]
                elif what == "worker":
                    self.workers = 1
                else:
                    self.fake.runs = [run_row("r1", "j", None if what == "ownerless" else LOC)]

                def finish(where, looks=looks):
                    looks.append(where)
                    if looks.count("runs") == 3:
                        self.fake.ticks, self.fake.runs, self.workers = {}, [], 0

                self.fake.on = finish
                self.assertEqual(self.pause(), 0, self.out)
                self.assertGreaterEqual(looks.count("runs"), 4)
                self.assertEqual(self.restore(), 0)

    def test_leftover_tick_and_other_apps_run_do_not_block(self):
        self.fake.ticks["retry_five"] = [{"status": "STARTED", "timestamp": time.time() - 4000}]
        self.fake.runs = [run_row("r9", "x", "other.definitions")]
        self.assertEqual(self.pause(), 0, self.out)

    def test_timeout_restores_and_exits_3(self):
        self.fake.runs = [run_row("r1", "monthly_job")]
        self.fake.due = [time.time() + 0.15]
        self.assertEqual(self.pause("--timeout", "0.4"), 3)
        self.assertEqual(self.statuses(), self.ORIGINAL)
        self.assertEqual(len(self.archived()), 1)
        self.assertIn("지나간 시각 1번", self.out)
        self.fake.runs = []
        self.assertEqual(self.pause(), 0, self.out)  # 같은 경로로 다시 시작한다

    def test_failure_at_every_request_restores(self):
        """몇 번째 요청에서 오류나 중단이 나도 처음 상태로 돌아온다."""
        for error in (tool.QuiesceError("x"), tool.Interrupted(), RuntimeError("x")):
            step = 0
            while True:
                step += 1
                self.fake.__init__()
                calls, original = [], tool.Dagster.graphql

                def flaky(dagster, *args, calls=calls, step=step, error=error, original=original):
                    calls.append(1)
                    # 상태는 바뀌었는데 응답만 잃은 경우를 함께 본다.
                    result = original(dagster, *args)
                    if len(calls) == step:
                        raise error
                    return result

                with mock.patch.object(tool.Dagster, "graphql", flaky):
                    code = self.pause()
                if len(calls) < step:
                    self.assertEqual(code, 0)
                    self.restore()
                    break
                # 첫 요청은 상태 파일을 적기 전이라 멈춘 것이 없다.
                self.assertEqual((step, code), (step, tool.REFUSED if step == 1 else tool.UNDONE))
                self.assertEqual(self.statuses(), self.ORIGINAL, f"{error!r} {step}")
                self.assertFalse(self.state.exists())
            self.assertGreater(step, 10)

    def test_failed_undo_names_what_stays_off(self):
        self.fake.fail = {("stop", "retry_monthly"): -1, ("start", "monthly"): -1}
        with mock.patch.object(tool, "RESTORE_TIMEOUT", 0.3):
            self.assertEqual(self.pause(), tool.LEFT_OFF)
        self.assertIn("꺼진 채 남았다: 일정 monthly\n", self.out)
        self.assertIn("되살리기 실패", self.out)
        self.assertTrue(self.state.exists())
        self.fake.fail = {}
        self.assertEqual(self.restore(), 0)
        self.assertEqual(self.statuses(), self.ORIGINAL)

    def test_undo_without_dagster_names_everything_that_was_on(self):
        def gone(what):
            if what == "runs":
                self.fake.down = 10**6

        self.fake.on = gone
        with mock.patch.object(tool, "RESTORE_TIMEOUT", 0.3):
            self.assertEqual(self.pause("--timeout", "0.3"), tool.LEFT_OFF)
        self.assertIn("확인하지 못했다: 감지기 retry_five, 감지기 retry_monthly, 일정 five, 일정 monthly", self.out)

    def test_timeout_with_failed_undo_is_not_reported_as_restored(self):
        self.fake.runs = [run_row("r1", "monthly_job")]
        self.fake.fail = {("start", "five"): -1}
        with mock.patch.object(tool, "RESTORE_TIMEOUT", 0.3):
            self.assertEqual(self.pause("--timeout", "0.1"), tool.LEFT_OFF)
        self.assertIn("꺼진 채 남았다: 일정 five\n", self.out)

    def test_second_pause_continues_with_the_first_state(self):
        self.assertEqual(self.pause(), 0, self.out)
        before = self.state.read_bytes()
        self.fake.set("five", "RUNNING")
        self.assertEqual(self.pause(), 0, self.out)
        self.assertEqual(self.state.read_bytes(), before)
        self.assertEqual(self.statuses(), self.PAUSED)
        self.fake.set("off", "RUNNING")
        self.assertEqual(self.pause(), tool.LEFT_OFF)
        self.assertIn("원래 꺼져 있던 것이 켜졌다: 일정 off", self.out)
        self.assertIn("restore --state", self.out)
        self.assertEqual(self.fake.status("off"), "RUNNING")

    def test_other_location_change_ends_at_once_in_both_phases(self):
        """다른 앱이 그사이 멈추거나 되살리면 기다려도 풀리지 않는다."""
        for option in ((), ("--long-first",)):
            with self.subTest(option=option):
                self.fake.__init__()
                self.fake.runs = [run_row("long", "monthly_job")]

                def other(what):
                    if what == "runs":
                        self.fake.items["other.definitions", "schedule", "other"]["status"] = "STOPPED"

                self.fake.on = other
                begun = time.monotonic()
                self.assertEqual(self.pause("--timeout", "60", *option), tool.UNDONE, self.out)
                self.assertLess(time.monotonic() - begun, 20)
                self.assertIn("다른 앱의 일정이나 감지기가 바뀌어", self.out)
                self.assertEqual(self.statuses(), self.ORIGINAL)

    def test_other_location_that_blinks_is_waited_for(self):
        looks = []

        def blink(what):
            if what == "catalog" and self.fake.changes:
                looks.append(1)
                self.fake.items["other.definitions", "schedule", "other"]["status"] = "STOPPED" if len(looks) == 2 else "RUNNING"

        self.fake.on = blink
        self.assertEqual(self.pause(), 0, self.out)

    def test_continuing_does_not_hide_what_an_operator_turned_off(self):
        self.fake.fail = {("start", "monthly"): 10**6}
        self.assertEqual(self.pause(), 0)
        self.assertEqual(self.restore(timeout="0.3"), tool.LEFT_OFF)
        self.fake.fail = {}
        self.assertEqual(self.restore("--expect-added", "없는이름"), tool.DIFFERENT)  # 모두 켰지만 파일이 남는다
        self.fake.set("five", "STOPPED")  # 운영자가 끈다
        self.fake.changes.clear()
        self.assertEqual(self.pause(), tool.LEFT_OFF)
        self.assertIn("이 도구가 끄지 않았는데 꺼져 있다: 일정 five", self.out)
        self.assertEqual(self.fake.changes, [])
        self.assertEqual(self.restore(), tool.LEFT_OFF)
        self.assertIn("켜지 않았다: 일정 five", self.out)
        self.assertEqual(self.fake.status("five"), "STOPPED")
        self.assertEqual(self.restore("--turn-on", "없는이름"), tool.LEFT_OFF)
        self.assertEqual(self.restore("--leave-off", "monthly"), tool.LEFT_OFF)
        self.assertIn("--leave-off에 적은 것이 켜져 있다", self.out)
        self.assertEqual(self.fake.changes, [])
        self.assertEqual(self.restore("--leave-off", "five"), 0, self.out)
        self.assertEqual(self.fake.status("five"), "STOPPED")

    def test_undo_does_not_hide_what_an_operator_turned_off(self):
        """짧은 일정이 도는 긴 대기에서 운영자가 끈 것은 도구가 끈 기록이 없다."""
        self.fake.runs = [run_row("long", "monthly_job")]
        self.fake.on = lambda what: self.fake.set("five", "STOPPED") if what == "stop monthly" else None
        self.assertEqual(self.pause("--long-first", "--long-timeout", "0.3"), tool.LEFT_OFF)
        self.assertIn("꺼져 있어 켜지 않았다: 일정 five", self.out)
        self.assertNotIn(("start", "five"), self.fake.changes)
        self.assertEqual(self.statuses(), self.ORIGINAL | {"five": "STOPPED"})
        self.fake.on = lambda what: None
        self.assertEqual(self.restore("--turn-on", "five"), 0, self.out)
        self.assertEqual(self.statuses(), self.ORIGINAL)

    def test_leftover_changes_are_not_mixed_with_a_new_state(self):
        self.assertEqual(self.pause(), 0)
        self.state.unlink()
        for name in self.ORIGINAL:
            self.fake.set(name, self.ORIGINAL[name])
        self.fake.runs = [run_row("long", "monthly_job")]
        self.fake.on = lambda what: self.fake.set("five", "STOPPED") if what == "stop monthly" else None
        self.assertEqual(self.pause("--long-first", "--long-timeout", "0.3"), tool.LEFT_OFF)
        self.assertEqual(self.fake.status("five"), "STOPPED")

    def test_turn_on_by_name(self):
        self.assertEqual(self.pause(), 0)
        self.assertEqual(self.restore("--expect-added", "없는이름"), tool.DIFFERENT)
        self.fake.set("five", "STOPPED")
        self.assertEqual(self.restore("--turn-on", "five"), 0, self.out)
        self.assertEqual(self.statuses(), self.ORIGINAL)

    def test_pause_does_not_continue_after_the_code_server_was_replaced(self):
        self.assertEqual(self.pause(), 0)
        self.replace_code_server()
        self.assertEqual(self.pause(), tool.LEFT_OFF)
        self.assertIn("코드 서버가 새로 떴다", self.out)

    def test_other_location_change_blocks_check(self):
        self.assertEqual(self.pause(), 0, self.out)
        self.fake.items["other.definitions", "schedule", "other"]["status"] = "STOPPED"
        self.assertEqual(self.call("check", "--state", str(self.state)), 1)
        self.assertIn("다른 위치가 달라졌다", self.out)

    def test_long_first_keeps_short_schedules_until_long_runs_end(self):
        self.fake.runs = [run_row("long", "monthly_job"), run_row("short", "five_job")]
        order = []

        def watch(what):
            order.append(what)
            if what == "runs" and "stop five" not in order:
                self.assertEqual(self.fake.status("five"), "RUNNING")
                self.assertEqual(self.fake.status("retry_five"), "RUNNING")
                self.assertEqual(self.fake.status("retry_monthly"), "STOPPED")
                if order.count("runs") == 3:
                    self.fake.runs.pop(0)
            if what == "stop five":
                self.fake.runs = []

        self.fake.on = watch
        self.assertEqual(self.pause("--long-first"), 0, self.out)
        self.assertIn("stop five", order)
        self.assertEqual(self.statuses(), self.PAUSED)

    def test_short_cadence(self):
        for cron, expected in (("*/5 * * * *", True), ("7,22,37,52 * * * *", True), ("0-59/10 * * * *", True),
                               ("0 * * * *", False), ("*/5 3 * * *", False), ("*/0 * * * *", False), ("@hourly", False),
                               (None, False), ("0,5 * * * *", False), ("70 * * * *", False)):
            self.assertIs(tool.short_cadence(cron, 15), expected, cron)


class RestoreTest(Case):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.pause(), 0, self.out)
        self.fake.changes.clear()

    def test_twice_changes_nothing(self):
        self.assertEqual(self.restore(), 0)
        self.fake.changes.clear()
        self.assertEqual(self.restore(), 0)
        self.assertIn("이미 되살렸다", self.out)
        self.fake.set("five", "STOPPED")
        self.assertEqual(self.restore(), tool.LEFT_OFF)
        self.assertIn("꺼진 채 남았다: 일정 five\n", self.out)
        self.assertEqual(self.fake.changes, [])

    def test_stale_stop_after_start_is_started_again(self):
        seen = []

        def overwrite(what):
            if what == "catalog" and ("start", "monthly") in self.fake.changes:
                seen.append(1)
                if len(seen) == 2:
                    self.fake.set("monthly", "STOPPED")

        self.fake.on = overwrite
        self.assertEqual(self.restore(), 0)
        self.assertEqual(self.statuses(), self.ORIGINAL)
        self.assertEqual(self.fake.changes.count(("start", "monthly")), 2)

    def test_waits_until_the_new_code_server_is_loaded(self):
        self.fake.missing, self.fake.down = 3, 2
        self.replace_code_server()
        self.assertEqual(self.restore(), 0, self.out)
        self.assertEqual(self.statuses(), self.ORIGINAL)

    def lower_monthly(self):
        self.fake.items[LOC, "schedule", "monthly"]["default"] = "STOPPED"
        self.fake.add("schedule", "new", "STOPPED", "STOPPED", "0 0 * * *", ["n"])

    def test_old_list_is_read_again_before_anything_is_started(self):
        order = []
        self.fake.on = order.append
        self.replace_code_server(self.lower_monthly)
        self.assertEqual(self.restore("--expect-lowered", "monthly", "--expect-added", "new"), 0, self.out)
        self.assertLess(order.index("reload"), order.index("start five"))
        self.assertNotIn("start monthly", order)
        self.assertEqual(self.fake.status("monthly"), "STOPPED")

    def test_nothing_is_started_while_only_the_old_list_is_visible(self):
        self.replace_code_server(self.lower_monthly)
        self.fake.can_reload = False
        self.assertEqual(self.restore(timeout="0.3"), tool.LEFT_OFF)
        self.assertEqual(self.fake.changes, [])
        self.assertIn("새 목록을 확인하지 못해 아무것도 켜지 않았다", self.out)
        self.assertIn("꺼진 채 남았다: 감지기 retry_five, 감지기 retry_monthly, 일정 five, 일정 monthly", self.out)
        self.assertTrue(self.state.exists())

    def test_failed_start_names_it_and_can_be_repeated(self):
        self.fake.fail = {("start", "retry_five"): -1}
        self.assertEqual(self.restore(timeout="0.3"), tool.LEFT_OFF)
        self.assertIn("꺼진 채 남았다: 감지기 retry_five\n", self.out)
        self.assertIn("boom", self.out)
        self.assertEqual(self.fake.status("monthly"), "RUNNING")
        self.fake.fail = {}
        self.assertEqual(self.restore(), 0)

    def test_timeout_during_first_attempt_observes_changes_without_another_start(self):
        self.fake.fail = {("start", "retry_five"): -1}
        with mock.patch.object(tool, "time", wraps=time) as clock:
            clock.monotonic.side_effect = lambda: 10 if ("start", "monthly") in self.fake.changes else 0
            self.assertEqual(self.restore(timeout="0.3"), tool.LEFT_OFF)
        self.assertIn("꺼진 채 남았다: 감지기 retry_five\n", self.out)
        self.assertEqual(self.fake.changes.count(("start", "monthly")), 1)
        self.assertTrue(self.state.exists())

    def test_timeout_does_not_consider_one_last_read_settled(self):
        with mock.patch.object(tool, "time", wraps=time) as clock:
            clock.monotonic.side_effect = lambda: 10 if ("start", "monthly") in self.fake.changes else 0
            self.assertEqual(self.restore(timeout="0.3"), tool.LEFT_OFF)
        self.assertIn("끝까지 확인하지 못했다", self.out)
        self.assertNotIn("꺼진 채 남았다", self.out)
        self.assertTrue(self.state.exists())

    def test_timeout_and_failed_final_read_never_report_a_stale_list(self):
        catalog = tool.Dagster.catalog

        def read(dagster):
            if ("start", "monthly") in self.fake.changes:
                raise tool.QuiesceError("마지막 읽기 실패")
            return catalog(dagster)

        with mock.patch.object(tool.Dagster, "catalog", read), mock.patch.object(tool, "time", wraps=time) as clock:
            clock.monotonic.side_effect = lambda: 10 if ("start", "monthly") in self.fake.changes else 0
            self.assertEqual(self.restore(timeout="0.3"), tool.LEFT_OFF)
        self.assertIn("마지막 읽기 실패", self.out)
        self.assertIn("켜졌는지 확인하지 못했다", self.out)
        self.assertNotIn("꺼진 채 남았다", self.out)
        self.assertTrue(self.state.exists())

    def test_lowered_default_stays_off_and_needs_its_name(self):
        self.fake.items[LOC, "schedule", "monthly"]["default"] = "STOPPED"
        self.assertEqual(self.restore(), tool.DIFFERENT)
        self.assertIn("--expect-lowered와 다르다. 실제: 일정 monthly", self.out)
        self.assertEqual(self.statuses(), self.ORIGINAL | {"monthly": "STOPPED"})
        self.assertEqual(self.restore("--expect-lowered", "monthly"), 0, self.out)
        self.assertEqual(self.fake.status("monthly"), "STOPPED")

    def test_started_from_the_old_list_is_stopped_when_the_new_default_appears(self):
        def load(what):
            if what == "start five":  # 확인한 뒤에 한 번 더 바뀌는 드문 경우
                self.fake.items[LOC, "schedule", "monthly"]["default"] = "STOPPED"

        self.fake.on = load
        self.assertEqual(self.restore("--expect-lowered", "monthly"), 0, self.out)
        self.assertIn(("start", "monthly"), self.fake.changes)
        self.assertEqual(self.fake.status("monthly"), "STOPPED")

    def test_lowered_default_left_on_by_someone_else_fails(self):
        self.fake.items[LOC, "schedule", "monthly"]["default"] = "STOPPED"
        self.fake.set("monthly", "RUNNING")
        self.assertEqual(self.restore("--expect-lowered", "monthly"), tool.DIFFERENT)
        self.assertIn("내렸는데 켜져 있다. 멈춘 뒤 다시 한다: 일정 monthly", self.out)

    def test_missed_times_start_after_the_last_tick(self):
        now = time.time()
        self.fake.due = [now + 0.02, now + 0.04]
        self.fake.ticks = {"five": [{"status": "SUCCESS", "timestamp": now + 0.03 - 1}],
                           "monthly": [{"status": "SUCCESS", "timestamp": now + 0.05 - 1}]}
        time.sleep(0.1)
        self.assertEqual(self.restore(), 0)
        self.assertRegex(self.out, "지나간 시각 1번, 마지막 .*: 일정 five")
        self.assertNotRegex(self.out, "지나간 시각 .*일정 monthly")

    def test_more_missed_times_than_the_limit(self):
        self.fake.due = [time.time() + n / 1e4 for n in range(200)]
        time.sleep(0.1)
        self.assertEqual(self.restore(), 0)
        self.assertIn("지나간 시각 100번 넘게: 일정 five", self.out)

    def test_restore_refuses_another_code_server(self):
        self.replace_code_server(self.lower_monthly)
        self.started = 0  # 먼저 떠 있던 다른 컨테이너
        saved = json.loads(self.state.read_text(encoding="utf-8"))
        self.state.write_text(json.dumps(saved | {"code_server": "other"}), encoding="utf-8")
        self.fake.changes.clear()
        self.assertEqual(self.restore(), tool.LEFT_OFF)
        self.assertIn("상태 파일의 코드 서버(other)와 다르다", self.out)
        self.assertEqual(self.fake.changes, [])

    def test_restore_that_could_not_look_is_not_reported_as_nothing_off(self):
        self.assertEqual(self.call("restore", "--state", str(self.state) + ".typo"), tool.LEFT_OFF)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = tool.main(["--graphql-url", "http://example.com/graphql", "--location", LOC,
                              "restore", "--state", str(self.state)])
        self.assertEqual(code, tool.LEFT_OFF)
        self.assertIn("켜졌는지 확인하지 못했다: 감지기 retry_five, 감지기 retry_monthly, 일정 five, 일정 monthly", out.getvalue())

    def test_refusal_names_what_is_off(self):
        saved = json.loads(self.state.read_text(encoding="utf-8"))
        self.state.write_text(json.dumps(saved | {"taken_at": time.time() - 200000}), encoding="utf-8")
        for call in (self.restore, self.pause):
            self.assertEqual(call(), tool.LEFT_OFF)
            self.assertIn("꺼진 채 남았다: 감지기 retry_five, 감지기 retry_monthly, 일정 five, 일정 monthly", self.out)

    def test_removed_and_added_names(self):
        del self.fake.items[LOC, "schedule", "off"]
        self.fake.add("schedule", "new", "STOPPED", "STOPPED", "0 0 * * *", ["n"])
        self.fake.add("sensor", "new_retry", "RUNNING", "RUNNING", None, ["n"])
        self.assertEqual(self.restore(), tool.DIFFERENT)
        self.assertEqual(self.fake.status("monthly"), "RUNNING")
        names = ["--expect-removed", "off", "--expect-added", "new", "--expect-added", "new_retry"]
        self.assertEqual(self.restore(*names), 0, self.out)
        self.assertEqual(self.fake.status("new"), "STOPPED")

    def test_running_name_that_disappeared_and_new_running_schedule_fail(self):
        del self.fake.items[LOC, "schedule", "five"]
        self.fake.add("schedule", "new", "RUNNING", "RUNNING", "0 0 * * *", ["n"])
        self.assertEqual(self.restore("--expect-removed", "five", "--expect-added", "new"), tool.DIFFERENT)
        self.assertIn("켜져 있던 것이 없어졌다: 일정 five", self.out)
        self.assertIn("새로 생긴 일정이 켜져 있다", self.out)

    def test_originally_off_is_kept_off_when_the_default_was_raised(self):
        self.fake.set("off", "RUNNING", explicit=False)
        self.assertEqual(self.restore(), 0, self.out)
        self.assertEqual(self.fake.status("off"), "STOPPED")
        self.assertIn("원래 꺼져 있어 끈 것: 일정 off", self.out)

    def test_someone_turned_on_an_originally_off_schedule(self):
        self.fake.set("off", "RUNNING")
        self.assertEqual(self.restore(), tool.DIFFERENT)
        self.assertIn("누가 켰는지 확인한다: 일정 off", self.out)
        self.assertEqual(self.fake.status("off"), "RUNNING")

    def test_old_broken_or_foreign_state_is_refused(self):
        saved = json.loads(self.state.read_text(encoding="utf-8"))
        for change in ({"taken_at": time.time() - 200000}, {"location": "x"}, {"saved": []}, {"saved": [{}]}, {"format": "v0"}):
            self.state.write_text(json.dumps(saved | change), encoding="utf-8")
            self.assertEqual(self.restore(), tool.LEFT_OFF)
        self.state.write_text("{", encoding="utf-8")
        self.assertEqual(self.restore(), tool.LEFT_OFF)
        self.assertEqual(self.fake.changes, [])


class TransportRetryTest(Case):
    JOBS = ("realtime_collection_job", "rest_area_reference_collection_job", "rest_area_food_collection_job")
    MERGED = ("transport_infra_retry",)
    SPLIT = tuple(f"transport_infra_retry_{job}" for job in JOBS)

    def setUp(self):
        super().setUp()
        old = LOC
        self.enterContext(mock.patch(__name__ + ".LOC", "kor-travel-transport"))
        self.fake.items = {(LOC if loc == old else loc, kind, name): value
                           for (loc, kind, name), value in self.fake.items.items()}

    def install(self, names, status, default):
        for name in names:
            jobs = self.JOBS if name in self.MERGED else [name.removeprefix("transport_infra_retry_")]
            self.fake.add("sensor", name, status, default, jobs=jobs, location=LOC)

    def swap(self, *, reverse=False, status="RUNNING"):
        old, new = (self.MERGED, self.SPLIT) if reverse else (self.SPLIT, self.MERGED)
        self.install(old, status, "RUNNING")
        stopped = ("off", *old) if status == "STOPPED" else ("off",)
        self.assertEqual(self.pause(stopped=stopped), tool.DONE, self.out)
        self.assertEqual(self.call("check", "--state", str(self.state)), tool.DONE, self.out)
        self.original = self.state.read_bytes()
        self.changes = tool.changes_file(self.state)
        self.stops = self.changes.read_bytes()
        self.fake.changes.clear()
        for name in old:
            del self.fake.items[LOC, "sensor", name]
        self.install(new, "STOPPED", "STOPPED")
        self.flags = [arg for option, group in (("--expect-removed", old), ("--expect-added", new))
                      for name in group for arg in (option, name)]

    def round_trip(self, reverse, status):
        self.swap(reverse=reverse, status=status)
        expected = self.SPLIT if reverse else self.MERGED
        self.assertEqual(self.restore(*self.flags), tool.DONE, self.out)
        self.assertEqual(self.statuses(), {**self.ORIGINAL, **dict.fromkeys(expected, status)})
        self.assertEqual(self.archived()[0].read_bytes(), self.original)
        record = next(self.state.parent.glob("state.json.changes-*")).read_bytes()
        self.assertTrue(record.startswith(self.stops))
        for name in expected:
            self.assertNotIn(("stop", name), self.fake.changes)
            self.assertEqual(self.fake.changes.count(("start", name)), int(status == "RUNNING"))
        self.fake.changes.clear()
        self.assertEqual(self.restore(*self.flags), tool.DONE, self.out)
        self.fake.set(expected[0], "STOPPED" if status == "RUNNING" else "RUNNING")
        self.assertEqual(self.restore(*self.flags), tool.LEFT_OFF, self.out)
        self.assertFalse(self.fake.changes)

    def test_merge_running(self):
        self.round_trip(False, "RUNNING")

    def test_merge_stopped(self):
        self.round_trip(False, "STOPPED")

    def test_rollback_running(self):
        self.round_trip(True, "RUNNING")

    def test_rollback_stopped(self):
        self.round_trip(True, "STOPPED")

    def test_no_inferred_permission_if_one_stop_missing(self):
        self.swap()
        self.changes.write_bytes(b"".join(line for line in self.stops.splitlines(keepends=True)
                                         if json.loads(line)["name"] != self.SPLIT[0]))
        self.assertEqual(self.restore(*self.flags), tool.LEFT_OFF, self.out)
        self.assertEqual(self.fake.status(self.MERGED[0], LOC), "STOPPED")
        self.assertIn(self.MERGED[0], self.out)
        self.assertEqual(self.state.read_bytes(), self.original)
        self.assertEqual(self.restore(*self.flags, "--turn-on", self.MERGED[0]), tool.DONE, self.out)

    def test_failed_restore_then_manual_stop_is_respected(self):
        self.swap(reverse=True)
        self.fake.fail["start", self.SPLIT[2]] = -1
        self.assertEqual(self.restore(*self.flags, timeout="0.2"), tool.LEFT_OFF, self.out)
        self.fake.fail.clear()
        self.fake.set(self.SPLIT[0], "STOPPED")
        self.fake.changes.clear()
        self.assertEqual(self.restore(*self.flags), tool.LEFT_OFF, self.out)
        self.assertEqual(self.fake.changes, [("start", self.SPLIT[2])])
        self.assertEqual(self.restore(*self.flags, "--leave-off", self.SPLIT[0]), tool.DONE, self.out)

    def test_no_automatic_restart_after_a_prior_start_or_corrupt_log(self):
        self.swap()
        for tail in (b"{", json.dumps({"kind": "sensor", "name": self.SPLIT[0], "action": "start"}).encode()):
            self.changes.write_bytes(self.stops + tail + b"\n")
            self.assertEqual(self.restore(*self.flags), tool.LEFT_OFF, self.out)
            self.assertNotIn(("start", self.MERGED[0]), self.fake.changes)

    def test_change_between_catalog_reads_aborts_before_first_start(self):
        self.swap()
        reads = []

        def drift(what):
            if what == "catalog":
                reads.append(1)
                if len(reads) == 2:
                    self.fake.items[LOC, "sensor", self.MERGED[0]]["jobs"] = ["other_job"]

        self.fake.on = drift
        self.assertNotEqual(self.restore(*self.flags), tool.DONE)
        self.assertFalse(self.fake.changes)
        self.assertTrue(self.state.exists())

    def test_stopped_sensor_that_started_unexpectedly_blocks_restore(self):
        self.swap(status="STOPPED")
        self.fake.set(self.MERGED[0], "RUNNING")
        self.assertNotEqual(self.restore(*self.flags), tool.DONE)
        self.assertFalse(self.fake.changes)
        self.assertTrue(self.state.exists())

    def test_mixed_receipt_rejected_before_any_change(self):
        self.swap()
        state = json.loads(self.original)
        for row in state["saved"] + state["instigators"]:
            if row["name"] == self.SPLIT[1]:
                row["status"] = "STOPPED"
        self.state.write_text(json.dumps(state), encoding="utf-8")
        self.assertNotEqual(self.restore(*self.flags), tool.DONE)
        self.assertFalse(self.fake.changes)

    def test_wrong_flags_and_catalog_drift_do_not_start_anything(self):
        self.swap()
        for flags in ([], self.flags[:-2], [*self.flags, "--expect-added", "extra"]):
            self.assertNotEqual(self.restore(*flags), tool.DONE)
        sensor = self.fake.items[LOC, "sensor", self.MERGED[0]]
        for change in ({"jobs": self.JOBS[:2]}, {"default": "RUNNING"}):
            with mock.patch.dict(sensor, change):
                self.assertNotEqual(self.restore(*self.flags), tool.DONE)
        self.fake.add("sensor", "extra", "STOPPED", "STOPPED", location=LOC)
        self.assertNotEqual(self.restore(*self.flags), tool.DONE)
        self.assertFalse(self.fake.changes)
        self.assertEqual(self.changes.read_bytes(), self.stops)
        self.assertEqual(self.state.read_bytes(), self.original)


class FileTest(unittest.TestCase):
    def test_verdict_copy_matches_the_package(self):
        source = ROOT / "packages/py/kor-travel-common/src/kortravelcommon/dagster_deploy_runs.py"
        self.assertEqual(tool.hashlib.sha256(source.read_bytes()).hexdigest(), tool.VERDICT_SHA256)

    def test_missing_pair_file_is_not_a_failed_check(self):
        with tempfile.TemporaryDirectory() as folder:
            alone = Path(folder) / "dagster_quiesce.py"
            alone.write_bytes((ROOT / "tools/dagster_quiesce.py").read_bytes())
            done = subprocess.run([sys.executable, str(alone), "--location", "x", "status"], capture_output=True, check=False)
            self.assertEqual(done.returncode, tool.REFUSED)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux 서버에서만 쓴다")
    def test_closed_output_does_not_change_the_exit_code(self):
        program = ("import sys;sys.path.insert(0,sys.argv[1]);import dagster_quiesce as t\n"
                   "t.cmd_status=lambda d,a:[t.say('x'*70000) for _ in range(5)] and 0\n"
                   "sys.exit(t.main(['--location','x','status']))")
        with subprocess.Popen([sys.executable, "-c", program, str(ROOT / "tools")], stdout=subprocess.PIPE) as child:
            child.stdout.close()
            self.assertEqual(child.wait(20), 0)

    def test_code_server_start_time(self):
        for text, expected in (("true 2026-12-25T10:00:00.123456789Z", 1798192800.123456), ("false 2026-12-25T10:00:00Z", None),
                               ("true 2026-12-25T10:00:00Z", 1798192800.0), ("", None)):
            with mock.patch.object(tool.subprocess, "run", return_value=mock.Mock(stdout=text)):
                dagster = tool.Dagster(tool.DEFAULT_URL, LOC, "c")
                if expected is None:
                    self.assertRaises(tool.TransientError, dagster.code_server_started)
                else:
                    self.assertAlmostEqual(dagster.code_server_started(), expected, 5)

    def test_address_must_be_local(self):
        for url in ("https://127.0.0.1/graphql", "http://example.com/graphql"):
            with self.assertRaises(tool.QuiesceError):
                tool.Dagster(url, LOC, None)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux 서버에서만 쓴다")
    def test_lock_and_signal(self):
        with tool.only_one(LOC), self.assertRaises(tool.QuiesceError), tool.only_one(LOC):
            pass
        with tool.only_one(LOC), tool.only_one("another"):
            pass
        program = ("import signal,sys,time;signal.signal(signal.SIGHUP,signal.SIG_DFL);sys.path.insert(0,sys.argv[1]);import dagster_quiesce as t\n"
                   "def slow(d,a):\n try: print('ready',flush=True); time.sleep(20)\n"
                   " except t.Interrupted: print('caught',flush=True); raise\n"
                   "t.cmd_restore=slow;sys.exit(t.main(['--location','sig','restore','--state','/x']))")
        for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            with subprocess.Popen([sys.executable, "-c", program, str(ROOT / "tools")], stdout=subprocess.PIPE, text=True) as child:
                self.assertEqual(child.stdout.readline(), "ready\n")
                child.send_signal(number)
                self.assertIn("caught", child.stdout.read())
                self.assertEqual(child.wait(10), tool.LEFT_OFF)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux 서버에서만 쓴다")
    def test_second_signal_does_not_stop_the_undo(self):
        program = ("import os,signal,sys;signal.signal(signal.SIGHUP,signal.SIG_DFL);sys.path.insert(0,sys.argv[1])\n"
                   "import dagster_quiesce as t\n"
                   "def slow(d,a):\n try:\n  signal.pthread_sigmask(signal.SIG_BLOCK,t._signals())\n"
                   "  os.kill(os.getpid(),signal.SIGHUP);os.kill(os.getpid(),signal.SIGTERM)\n"
                   "  signal.pthread_sigmask(signal.SIG_UNBLOCK,t._signals());sum(range(10**6))\n"
                   " except t.Interrupted:\n  sum(range(10**6));print('undone',flush=True);return 2\n"
                   "t.cmd_pause=slow;sys.exit(t.main(['--location','two','--code-server','c','pause','--state','/x']))")
        for _ in range(5):
            done = subprocess.run([sys.executable, "-c", program, str(ROOT / "tools")], capture_output=True, text=True)
            self.assertEqual((done.stdout, done.returncode), ("undone\n", 2), done.stderr)


if __name__ == "__main__":
    unittest.main()
