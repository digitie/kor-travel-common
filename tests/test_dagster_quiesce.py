# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""가짜 Dagster로 멈추기와 되살리기의 실패 경로를 본다. 실제 Dagster 시험은 tests/manual에 있다."""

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
        self.fail = {}  # 이름 -> 몇 번 실패할지(-1은 계속)
        self.on = lambda what: None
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
        if "futureTicks" in query:
            return {"scheduleOrError": {"__typename": "Schedule", "futureTicks": {"results": [{"timestamp": time.time()}]}}}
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

    def statuses(self):
        return {name: v["status"] for (loc, _, name), v in self.fake.items.items() if loc == LOC}

    ORIGINAL = {"monthly": "RUNNING", "five": "RUNNING", "off": "STOPPED", "retry_five": "RUNNING", "retry_monthly": "RUNNING"}
    PAUSED = dict.fromkeys(ORIGINAL, "STOPPED")

    def archived(self):
        return list(self.state.parent.glob("state.json.restored-*"))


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
        self.assertIn("일정 monthly. 필요하면 손으로", self.out)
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
        self.assertEqual(self.pause("--timeout", "0.2"), 3)
        self.assertEqual(self.statuses(), self.ORIGINAL)
        self.assertEqual(len(self.archived()), 1)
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
                self.assertEqual((step, code), (step, 2))
                self.assertEqual(self.statuses(), self.ORIGINAL, f"{error!r} {step}")
                self.assertFalse(self.state.exists())
            self.assertGreater(step, 10)

    def test_failed_undo_names_what_stays_off(self):
        self.fake.fail = {("stop", "retry_monthly"): -1, ("start", "monthly"): -1}
        with mock.patch.object(tool, "RESTORE_TIMEOUT", 0.3):
            self.assertEqual(self.pause(), 2)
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
            self.assertEqual(self.pause("--timeout", "0.3"), 2)
        self.assertIn("확인하지 못했다: 감지기 retry_five, 감지기 retry_monthly, 일정 five, 일정 monthly", self.out)

    def test_timeout_with_failed_undo_is_not_reported_as_restored(self):
        self.fake.runs = [run_row("r1", "monthly_job")]
        self.fake.fail = {("start", "five"): -1}
        with mock.patch.object(tool, "RESTORE_TIMEOUT", 0.3):
            self.assertEqual(self.pause("--timeout", "0.1"), 2)
        self.assertIn("꺼진 채 남았다: 일정 five\n", self.out)

    def test_second_pause_continues_with_the_first_state(self):
        self.assertEqual(self.pause(), 0, self.out)
        before = self.state.read_bytes()
        self.fake.set("five", "RUNNING")
        self.assertEqual(self.pause(), 0, self.out)
        self.assertEqual(self.state.read_bytes(), before)
        self.assertEqual(self.statuses(), self.PAUSED)
        self.fake.set("off", "RUNNING")
        self.assertEqual(self.pause(), 2)
        self.assertIn("원래 꺼져 있던 것이 켜졌다: 일정 off", self.out)
        self.assertIn("restore --state", self.out)
        self.assertEqual(self.fake.status("off"), "RUNNING")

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
        self.fake.set("five", "STOPPED")
        self.assertEqual(self.restore(), 0)
        self.assertIn("이미 되살렸다", self.out)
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
        self.assertEqual(self.restore(), 0, self.out)
        self.assertEqual(self.statuses(), self.ORIGINAL)

    def test_failed_start_names_it_and_can_be_repeated(self):
        self.fake.fail = {("start", "retry_five"): -1}
        self.assertEqual(self.restore(timeout="0.3"), 2)
        self.assertIn("꺼진 채 남았다: 감지기 retry_five\n", self.out)
        self.assertIn("boom", self.out)
        self.assertEqual(self.fake.status("monthly"), "RUNNING")
        self.fake.fail = {}
        self.assertEqual(self.restore(), 0)

    def test_lowered_default_stays_off_and_needs_its_name(self):
        self.fake.items[LOC, "schedule", "monthly"]["default"] = "STOPPED"
        self.assertEqual(self.restore(), 2)
        self.assertIn("--expect-lowered와 다르다. 실제: 일정 monthly", self.out)
        self.assertEqual(self.statuses(), self.ORIGINAL | {"monthly": "STOPPED"})
        self.assertEqual(self.restore("--expect-lowered", "monthly"), 0, self.out)
        self.assertEqual(self.fake.status("monthly"), "STOPPED")

    def test_removed_and_added_names(self):
        del self.fake.items[LOC, "schedule", "off"]
        self.fake.add("schedule", "new", "STOPPED", "STOPPED", "0 0 * * *", ["n"])
        self.fake.add("sensor", "new_retry", "RUNNING", "RUNNING", None, ["n"])
        self.assertEqual(self.restore(), 2)
        self.assertEqual(self.fake.status("monthly"), "RUNNING")
        names = ["--expect-removed", "off", "--expect-added", "new", "--expect-added", "new_retry"]
        self.assertEqual(self.restore(*names), 0, self.out)
        self.assertEqual(self.fake.status("new"), "STOPPED")

    def test_running_name_that_disappeared_and_new_running_schedule_fail(self):
        del self.fake.items[LOC, "schedule", "five"]
        self.fake.add("schedule", "new", "RUNNING", "RUNNING", "0 0 * * *", ["n"])
        self.assertEqual(self.restore("--expect-removed", "five", "--expect-added", "new"), 2)
        self.assertIn("켜져 있던 것이 없어졌다: 일정 five", self.out)
        self.assertIn("새로 생긴 일정이 켜져 있다", self.out)

    def test_originally_off_is_kept_off_when_the_default_was_raised(self):
        self.fake.set("off", "RUNNING", explicit=False)
        self.assertEqual(self.restore(), 0, self.out)
        self.assertEqual(self.fake.status("off"), "STOPPED")

    def test_someone_turned_on_an_originally_off_schedule(self):
        self.fake.set("off", "RUNNING")
        self.assertEqual(self.restore(), 2)
        self.assertIn("누가 켰는지 확인한다: 일정 off", self.out)
        self.assertEqual(self.fake.status("off"), "RUNNING")

    def test_old_broken_or_foreign_state_is_refused(self):
        saved = json.loads(self.state.read_text(encoding="utf-8"))
        for change in ({"taken_at": time.time() - 200000}, {"location": "x"}, {"saved": []}, {"saved": [{}]}, {"format": "v0"}):
            self.state.write_text(json.dumps(saved | change), encoding="utf-8")
            self.assertEqual(self.restore(), 2)
        self.state.write_text("{", encoding="utf-8")
        self.assertEqual(self.restore(), 2)
        self.assertEqual(self.fake.changes, [])


class FileTest(unittest.TestCase):
    def test_verdict_copy_matches_the_package(self):
        source = ROOT / "packages/py/kor-travel-common/src/kortravelcommon/dagster_deploy_runs.py"
        self.assertEqual(tool.hashlib.sha256(source.read_bytes()).hexdigest(), tool.VERDICT_SHA256)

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
                   "def slow(d,a):\n print('ready',flush=True)\n try: time.sleep(20)\n"
                   " except t.Interrupted: print('caught',flush=True); raise\n"
                   "t.cmd_restore=slow;sys.exit(t.main(['--location','sig','restore','--state','/x']))")
        for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            with subprocess.Popen([sys.executable, "-c", program, str(ROOT / "tools")], stdout=subprocess.PIPE, text=True) as child:
                self.assertEqual(child.stdout.readline(), "ready\n")
                child.send_signal(number)
                self.assertIn("caught", child.stdout.read())
                self.assertEqual(child.wait(10), 2)


if __name__ == "__main__":
    unittest.main()
