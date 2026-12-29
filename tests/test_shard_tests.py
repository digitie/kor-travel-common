# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""시험 조각: 나눈 합이 전체와 같지 않으면 실패한다."""

import contextlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from tools import shard_tests as st

IDS = ["t/b.py::one", "t/b.py::two", "t/a.py::one", "t/c.py::one[x y]"]


def listing(ids, count=None):
    return "\n".join(ids) + f"\n\nwarnings: t/b.py::one\n\n{len(ids) if count is None else count} tests collected in 0.1s\n"


class ShardTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def record(self, number, executed, collected=IDS, seconds=10):
        folder = self.root / "records" / f"shard-{number}"
        folder.mkdir(parents=True)
        (folder / "collected.txt").write_text(listing(collected), encoding="utf-8")
        (folder / "record.json").write_text(json.dumps(
            {"executed": executed, "durations": {"t/b.py": 1.0}, "seconds": seconds}), encoding="utf-8")

    def verify(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = st.main(["verify", "--records", str(self.root / "records"), "--shards", "2"])
        return code, out.getvalue()

    def test_plan_covers_every_file_once_and_keeps_order(self):
        plan = st.build_plan(IDS, {"t/b.py": 9, "t/a.py": 5, "t/c.py": 5}, 2)
        self.assertEqual(plan, [["t/b.py"], ["t/a.py", "t/c.py"]])
        self.assertEqual(st.build_plan(IDS, {}, 1), [["t/b.py", "t/a.py", "t/c.py"]])
        with self.assertRaises(ValueError):
            st.build_plan(IDS, {}, 4)

    def test_no_history_respects_consumer_estimate(self):
        ids = [f"{file}::{n}" for file, count in zip("abcd", [5, 3, 2, 1]) for n in range(count)]
        self.assertEqual(st.build_plan(ids, {}, 2), [["a", "d"], ["b", "c"]])
        self.assertEqual(st.build_plan(ids, {}, 2, default_seconds_per_test=0.7), [["a"], ["b", "c", "d"]])
        with self.assertRaises(ValueError):
            st.build_plan(ids, {}, 0)

    def test_collected_list_must_match_its_own_summary(self):
        path = self.root / "collected.txt"
        path.write_text(listing(IDS), encoding="utf-8")
        self.assertEqual(st.read_collected(path), IDS)
        for text in (listing(IDS, 5), listing(IDS + IDS[:1]), "INTERNALERROR> x\n" + listing(IDS), "", listing([])):
            path.write_text(text, encoding="utf-8")
            with self.subTest(text[:20]), self.assertRaises(ValueError):
                st.read_collected(path)

    def test_union_equal_to_full_list_passes(self):
        self.record(1, IDS[:2])
        self.record(2, IDS[2:])
        self.assertEqual(self.verify()[0], 0)

    def test_missing_extra_and_repeated_tests_fail(self):
        for name, second, message in (("missing", IDS[2:3], "돌지 않은 시험 1개"), ("extra", [*IDS[2:], "t/z.py::x"], "전체 목록에 없는"),
                                      ("twice", IDS[1:], "두 번 돈 시험 1개")):
            with self.subTest(name):
                self.record(1, IDS[:2])
                self.record(2, second)
                code, text = self.verify()
                self.assertEqual(code, 1)
                self.assertIn(message, text)
                self.root = self.root / name

    def test_missing_shard_or_different_collection_fails(self):
        self.record(1, IDS[:2])
        self.assertEqual(self.verify()[0], 1)
        self.record(2, IDS[2:], collected=IDS[:3])
        self.assertIn("목록이 다르다", self.verify()[1])

    def test_unbalanced_shards_warn(self):
        self.record(1, IDS[:2], seconds=30)
        self.record(2, IDS[2:], seconds=10)
        code, text = self.verify()
        self.assertEqual(code, 0)
        self.assertIn("::warning title=조각 균형", text)

    def test_recorder_counts_each_test_once(self):
        recorder = st._Recorder(str(self.root / "record.json"))
        recorder.pytest_sessionstart(None)
        for when in ("setup", "call", "teardown"):
            recorder.pytest_runtest_logreport(SimpleNamespace(nodeid=IDS[0], when=when, duration=0.5))
        recorder.pytest_runtest_logreport(SimpleNamespace(nodeid=IDS[1], when="setup", duration=0.0))
        recorder.pytest_sessionfinish(None)
        saved = json.loads((self.root / "record.json").read_text(encoding="utf-8"))
        self.assertEqual((saved["executed"], saved["durations"]), (IDS[:2], {"t/b.py": 1.5}))


if __name__ == "__main__":
    unittest.main()
