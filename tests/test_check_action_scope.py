# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)

from pathlib import Path
import sys
import tempfile
import unittest


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import check_action_scope as tool  # noqa: E402


class ActionScopeTests(unittest.TestCase):
    def test_reads_without_an_account_condition_are_found(self) -> None:
        for source in (
            'q = "SELECT 1 FROM ops_action WHERE state = 1"\n',
            'q = f"SELECT 1 FROM {s}.ops_action a WHERE a.id > :id"\n',
            'q = ("SELECT 1 "\n     "from app.ops_action")\n',
            'q = "SELECT 1 FROM x JOIN ops.ops_action USING (id)"\n',
        ):
            self.assertEqual(tool.problems(source), [1], source)

    def test_scoped_marked_and_unrelated_statements_pass(self) -> None:
        for source in (
            'q = f"SELECT 1 FROM ops_action WHERE {ACTION_VISIBLE_SQL}"\n',
            'q = "SELECT 1 FROM ops_action WHERE actor = :me"\n',
            '# ops-action: 보존 기간이 지난 기록을 지운다\nq = "SELECT 1 FROM ops_action"\n',
            'q = "SELECT 1 FROM ops_action"  # ops-action: 관리자만 여는 화면\n',
            'q = "SELECT 1 FROM ops_action_guard()"\n',
            'q = "DELETE FROM ops_action WHERE id IN (SELECT id FROM ops_action)"\n',
            'q = "INSERT INTO ops_action VALUES (1)"\n',
            'def f():\n    """예: SELECT 1 FROM ops_action"""\n',
        ):
            self.assertEqual(tool.problems(source), [], source)

    def test_one_statement_does_not_excuse_another(self) -> None:
        source = (
            "def f():\n"
            '    a = f"SELECT 1 FROM ops_action WHERE {ACTION_VISIBLE_SQL}"\n'
            '    b = "SELECT 2 FROM ops_action"\n'
        )
        self.assertEqual(tool.problems(source), [3])

    def test_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            self.assertEqual(tool.main([str(root)]), 2)
            (root / "a.py").write_text('q = "SELECT 1 FROM ops_action"\n', "utf-8")
            self.assertEqual(tool.main([str(root)]), 1)
            (root / "a.py").write_text("q = 1\n", "utf-8")
            self.assertEqual(tool.main([str(root)]), 0)
            self.assertEqual(tool.main([str(root / "none")]), 2)


if __name__ == "__main__":
    unittest.main()
