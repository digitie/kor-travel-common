# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""CI 시간 측정 도구의 묶음 판정과 대기열 계산."""

import unittest

from tools import ci_timing as ci


def run(number, start, end, conclusion="success", sha="a", event="pull_request"):
    return {"id": number, "repo": "map", "path": ".github/workflows/ci.yml", "event": event, "status": "completed",
            "conclusion": conclusion, "head_sha": sha, "created_at": f"2026-12-21T{start}Z",
            "run_started_at": f"2026-12-21T{start}Z", "updated_at": f"2026-12-21T{end}Z", "run_attempt": 1}


def job(name, created, started, finished, conclusion="success", labels=("ubuntu-24.04",)):
    return {"name": name, "conclusion": conclusion, "labels": list(labels), "steps": [],
            "created_at": f"2026-12-21T{created}Z", "started_at": f"2026-12-21T{started}Z",
            "completed_at": f"2026-12-21T{finished}Z"}


class CiTimingTests(unittest.TestCase):
    def test_batches_split_later_runs_of_same_commit(self):
        # draft를 해제해 5시간 뒤 더해진 실행이 첫 push의 대기 시간을 늘리지 않는다.
        found = ci.batches([run(1, "01:00:00", "01:10:00"), run(2, "01:00:05", "01:07:00"),
                            run(3, "06:00:00", "06:01:00"), run(4, "01:00:00", "01:00:01", "skipped")], "pull_request")
        self.assertEqual([[item["id"] for item in batch] for batch in found], [[1, 2], [3]])
        self.assertEqual([ci.batch_seconds(batch) for batch in found], [600, 60])

    def test_verdict_counts_cancel_and_failure_apart_from_success(self):
        good, bad, stopped = (run(n, "01:00:00", "01:01:00", state) for n, state in
                              enumerate(("success", "failure", "cancelled")))
        self.assertEqual(ci.verdict([good]), "성공")
        self.assertEqual(ci.verdict([good, bad]), "실패")
        self.assertEqual(ci.verdict([good, bad, stopped]), "취소")
        self.assertEqual(ci.verdict([good, {**good, "conclusion": None}]), "진행 중")

    def test_only_explicit_success_counts_towards_wait_times(self):
        good = run(1, "01:00:00", "01:01:00")
        for state in ("action_required", "neutral", "stale", "unknown"):
            with self.subTest(state=state):
                other = run(2, "01:00:10", "01:02:00", conclusion=state)
                self.assertEqual(ci.verdict([good, other]), "기타")

    def test_quantile(self):
        self.assertEqual(ci.quantile([10], .9), 10)
        self.assertEqual(ci.quantile([0, 10, 20], .5), 10)
        self.assertEqual(ci.quantile([0, 10], .9), 9)

    def test_replay_waits_for_a_slot_and_for_the_previous_job(self):
        runs = [run(1, "01:00:00", "01:03:10"), run(2, "01:00:00", "01:02:00", sha="b")]
        jobs = {"1": [job("changes", "01:00:00", "01:00:00", "01:01:00"),
                      job("backend", "01:01:02", "01:01:02", "01:03:02"),
                      job("mac", "01:00:00", "01:00:00", "01:09:00", labels=("macos-latest",)),
                      job("skip", "01:00:00", "01:00:00", "01:00:00", "skipped")],
                "2": [job("backend", "01:00:00", "01:00:00", "01:02:00")]}
        plan = ci.replay_jobs(runs, jobs, "2026-12-21T01", "2026-12-21T02")
        self.assertEqual([(item["name"], item["after"]) for item in plan["1"]["jobs"]],
                         [("changes", None), ("backend", "changes")])
        waited, ends = ci.replay(plan, 2, gap=0)
        self.assertEqual(max(waited), 0)
        self.assertEqual(ends["1"] - plan["1"]["created"], 182)
        waited, ends = ci.replay(plan, 1, gap=0)
        self.assertEqual(sorted(waited), [0, 60, 118])
        self.assertEqual(ends["1"] - plan["1"]["created"], 300)

    def test_replay_drops_a_job_cancelled_before_it_could_start(self):
        runs = [run(1, "01:00:00", "01:10:00"), run(2, "01:00:01", "01:01:00", "cancelled", "b")]
        jobs = {"1": [job("long", "01:00:00", "01:00:00", "01:10:00")],
                "2": [job("gone", "01:00:01", "01:00:01", "01:01:00", "cancelled")]}
        waited, ends = ci.replay(ci.replay_jobs(runs, jobs, "2026-12-21T01", "2026-12-21T02"), 1, gap=0)
        self.assertEqual(waited, [0])
        self.assertEqual(list(ends), ["1"])

    def test_replay_runs_the_gate_last_and_holds_the_next_run_until_the_cancelled_one_ends(self):
        def item(number, name, created, length, after=None, kept=True, finish=0):
            return {"name": f"{number}{name}", "created": created, "length": length, "finish": finish, "kept": kept,
                    "after": after, "lag": 0.0}

        def plan(gate):
            old = [item(1, "test", 0, 60, kept=False, finish=60), item(1, "late", 0, 30, "1test", False, 60)]
            return {"other": {"jobs": [item(3, "long", 0, 100)]},
                    "old": {"jobs": old + ([item(1, "gate", 0, 10, ci.ALL)] if gate else [])},
                    "new": {"behind": "old", "jobs": [item(2, "test", 50, 20), item(2, "gate", 0, 10, ci.ALL)]}}

        # 자리가 둘이면 옛 실행의 gate가 끝난 70초에야 새 실행이 시작한다. gate가 없으면 60초다.
        self.assertEqual(ci.replay(plan(True), 2, gap=0)[1], {"old": 70, "new": 100, "other": 100})
        self.assertEqual(ci.replay(plan(False), 2, gap=0)[1], {"old": 60, "new": 90, "other": 100})


if __name__ == "__main__":
    unittest.main()
