# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""task 원장 도구의 파서·삭제 게이트·절 분리 검산을 임시 Git 저장소로 검증한다."""

from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/task_ledger.py"
sys.path.insert(0, str(ROOT / "tools"))

import task_ledger  # noqa: E402


CONFIG = """version = 1
[ledger]
active_markers = [" ", "~"]
done_min_chars = 10
watched = ["docs/tasks-acceptance.md"]
"""
ACCEPTANCE = """# 해제 조건

> 과거 기록 아카이브
> | 절 | 파일 | 크기 |
> |---|---|---|

## T-ALPHA — 첫 작업

1. [ ] 조건 하나
2. [x] 조건 둘

## T-BETA — 둘째 작업

```markdown
- [x] T-QUOTED — 인용일 뿐
```

- [ ] B1 기준
"""


class ParserTests(unittest.TestCase):
    def setUp(self):
        self.parser = task_ledger.Parser(task_ledger.Config())

    def test_numbered_clauses_inherit_section_and_fences_are_invisible(self):
        items = self.parser.checkboxes(ACCEPTANCE, source="a")
        self.assertEqual([i.clause_id for i in items[:2]], ["T-ALPHA#1", "T-ALPHA#2"])
        ids = self.parser.watched_ids(ACCEPTANCE, source="a")
        self.assertIn("T-BETA", ids)
        self.assertIn("B1", ids)
        self.assertNotIn("T-QUOTED", ids)

    def test_malformed_checkbox_fails_closed(self):
        for line in ("- [y] T-X", "-[ ] T-X", "1.[ ] T-X"):
            with self.subTest(line=line), self.assertRaises(task_ledger.MalformedCheckboxError):
                self.parser.checkboxes(line, source="a")

    def test_custom_task_ids(self):
        config = task_ledger.parse_config({"version": 1, "ids": {"task": "[A-Z]+(?:-[A-Z0-9]+)+",
                                                                 "criterion": ""}})
        items = task_ledger.Parser(config).checkboxes("- [ ] **PARKING-0062 / P1** 배포", source="t")
        self.assertEqual(items[0].task_id, "PARKING-0062")
        self.assertIsNone(items[0].criterion_id)

    def test_config_rejections(self):
        bad = [{"version": 2}, {"version": 1, "ids": {"task": "(T)-\\d"}},
               {"version": 1, "ledger": {"active": "../x.md"}},
               {"version": 1, "ledger": {"active_markers": ["?"]}},
               {"version": 1, "archive": {"stub": "{nope}"}}, {"version": 1, "extra": 1},
               {"version": 1, "ids": {"task": "^T-[A-Z]+$"}}, {"version": 1, "ids": {"task": "(?i)t-x"}},
               {"version": 1, "ledger": {"watched": ["docs/acc.md", "docs/acc-x.md"]}}]
        for data in bad:
            with self.subTest(data=data), self.assertRaises(task_ledger.ConfigError):
                task_ledger.parse_config(data)

    def test_templates_parse(self):
        for path in sorted((ROOT / "templates/task-ledger").glob("*.toml")):
            with self.subTest(path=path.name):
                task_ledger.parse_config(tomllib.loads(path.read_text(encoding="utf-8")))


class LedgerRepo(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="kt-ledger-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "core.autocrlf", "false")
        self.write("docs/task-ledger.toml", CONFIG)
        self.write("docs/tasks.md", "# 할 일\n\n- [ ] T-ALPHA — 첫 작업\n- [~] T-BETA — 둘째 작업\n")
        self.write("docs/tasks-done.md", "# 완료\n")
        self.write("docs/tasks-acceptance.md", ACCEPTANCE)
        self.commit()
        self.git("checkout", "-q", "-b", "pr")

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args], capture_output=True,
                              check=True).stdout.decode()

    def commit(self):
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "c")

    def run_tool(self, *args):
        return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), "--root", str(self.root),
                               *args], capture_output=True, text=True, encoding="utf-8")

    def test_lint_markers(self):
        self.assertEqual(self.run_tool("lint").returncode, 0)
        self.write("docs/tasks.md", "- [x] T-ALPHA — 끝\n")
        result = self.run_tool("lint")
        self.assertEqual(result.returncode, 1)
        self.assertIn("쓸 수 없는 마커", result.stderr)

    def test_removed_task_needs_substantive_done_entry(self):
        self.write("docs/tasks.md", "# 할 일\n\n- [~] T-BETA — 둘째 작업\n")
        self.commit()
        result = self.run_tool("deletions", "--base", "main")
        self.assertIn("이관 엔트리가 없다", result.stderr)
        self.write("docs/tasks-done.md", "# 완료\n\n- [x] T-ALPHA — 짧음\n")
        self.commit()
        self.assertIn("너무 짧다", self.run_tool("deletions", "--base", "main").stderr)
        self.write("docs/tasks-done.md", "# 완료\n\n- [x] T-ALPHA — 배포와 검증을 모두 마쳤다\n")
        self.commit()
        result = self.run_tool("deletions", "--base", "main")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_clause_deletion_and_fenced_forgery(self):
        self.write("docs/tasks-acceptance.md", ACCEPTANCE.replace("2. [x] 조건 둘\n", ""))
        self.commit()
        result = self.run_tool("deletions", "--base", "main")
        self.assertIn("T-ALPHA#2", result.stderr)
        forged = ACCEPTANCE.replace("2. [x] 조건 둘\n", "") + "\n```\n- [x] T-ALPHA#2 — 폐기\n```\n"
        self.write("docs/tasks-acceptance.md", forged)
        self.commit()
        self.assertIn("T-ALPHA#2", self.run_tool("deletions", "--base", "main").stderr)
        self.write("docs/tasks-acceptance.md", ACCEPTANCE.replace("2. [x] 조건 둘\n", "")
                   + "\n- [x] T-ALPHA#2 — 폐기: 범위에서 뺐다\n")
        self.commit()
        result = self.run_tool("deletions", "--base", "main")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_archive_split_keeps_watch_and_checkbox_multiset(self):
        check = self.run_tool("archive", "T-ALPHA — 첫 작업", "--to", "tasks-acceptance-alpha.md",
                              "--date", "2026-12-17")
        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertFalse((self.root / "docs/archive/tasks-acceptance-alpha.md").exists())
        applied = self.run_tool("archive", "T-ALPHA — 첫 작업", "--to", "tasks-acceptance-alpha.md",
                                "--date", "2026-12-17", "--apply")
        self.assertEqual(applied.returncode, 0, applied.stderr)
        live = (self.root / "docs/tasks-acceptance.md").read_text(encoding="utf-8")
        self.assertIn("archive/tasks-acceptance-alpha.md", live)
        self.assertIn("> | `T-ALPHA — 첫 작업` (완료)", live)
        self.commit()
        self.assertEqual(self.run_tool("deletions", "--base", "main").returncode, 0)
        archive = self.root / "docs/archive/tasks-acceptance-alpha.md"
        archive.write_text(archive.read_text(encoding="utf-8").replace("2. [x] 조건 둘\n", ""),
                           encoding="utf-8", newline="\n")
        self.commit()
        self.assertIn("T-ALPHA#2", self.run_tool("deletions", "--base", "main").stderr)

    def test_archive_refuses_fence_crossing_section(self):
        self.write("docs/tasks-acceptance.md", "## T-ONE — 하나\n\n```\n- [ ] 열린 fence\n\n"
                   "## T-TWO — 둘\n\n```\n- [ ] T-TWO 조건\n")
        result = self.run_tool("archive", "T-ONE — 하나", "--to", "x.md")
        self.assertEqual(result.returncode, 1)
        self.assertIn("fence", result.stderr)

    def test_stale_pr_compares_against_merge_base(self):
        self.git("checkout", "-q", "main")
        self.write("docs/tasks.md", "# 할 일\n\n- [ ] T-ALPHA — 첫 작업\n- [~] T-BETA — 둘째 작업\n- [ ] T-NEW — 새것\n")
        self.commit()
        self.git("checkout", "-q", "pr")
        self.write("src.py", "x = 1\n")
        self.commit()
        result = self.run_tool("deletions", "--base", "main")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_base_config_is_used_for_deletions(self):
        self.write("docs/task-ledger.toml", CONFIG.replace('watched = ["docs/tasks-acceptance.md"]', "watched = []"))
        self.write("docs/tasks-acceptance.md", ACCEPTANCE.replace("- [ ] B1 기준\n", ""))
        self.commit()
        self.assertIn("B1", self.run_tool("deletions", "--base", "main").stderr)

    def test_ledger_symlink_is_rejected(self):
        target = self.root / "docs/copy.md"
        target.write_text(ACCEPTANCE, encoding="utf-8")
        (self.root / "docs/tasks-acceptance.md").unlink()
        try:
            (self.root / "docs/tasks-acceptance.md").symlink_to("copy.md")
        except OSError:
            self.skipTest("심볼릭 링크를 만들 수 없음")
        self.git("-c", "core.symlinks=true", "add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "c")
        self.assertIn("일반 파일", self.run_tool("deletions", "--base", "main").stderr)
        self.assertEqual(self.run_tool("lint").returncode, 1)

    def test_fenced_done_entry_is_not_evidence(self):
        self.write("docs/tasks.md", "# 할 일\n\n- [~] T-BETA — 둘째 작업\n")
        self.write("docs/tasks-done.md", "# 완료\n\n```\n- [x] T-ALPHA — 배포와 검증을 모두 마쳤다\n```\n")
        self.commit()
        self.assertIn("T-ALPHA", self.run_tool("deletions", "--base", "main").stderr)

    def test_lint_reports_counts_and_unmatched_ids(self):
        result = self.run_tool("lint")
        self.assertIn("task ID 2개", result.stdout)
        self.write("docs/task-ledger.toml", CONFIG + '\n[ids]\ntask = "ZZZ-[0-9]+"\n')
        result = self.run_tool("lint")
        self.assertEqual(result.returncode, 1)
        self.assertIn("ID가 하나도 없다", result.stderr)

    def test_report(self):
        result = self.run_tool("report")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("절 2개", result.stdout)


if __name__ == "__main__":
    unittest.main()
