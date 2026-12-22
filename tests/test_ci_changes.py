# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""common PR의 검사 범위. 필요한 검사를 건너뛰면 gate가 성공으로 본다."""

from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from tools import ci_changes, policy

ROOT = Path(__file__).resolve().parents[1]


class ChangesTests(unittest.TestCase):
    def test_scope_by_path(self):
        cases = {
            "docs/journal.md": "", "README.md": "", "docs/standards/frontend-libraries.md": "frontend",
            "packages/ui/src/index.ts": "frontend", "packages/ui/README.md": "frontend",
            "packages/ui/src/ops-contract.schema.json": "frontend python",
            "packages/py/kor-travel-common/src/kortravelcommon/web/x.py": "python",
            "packages/py/kor-travel-common/src/kortravelcommon/ops/redaction.json": "frontend python",
            "tools/policy.py": "selftest", "tools/check_node_toolchain.mjs": "frontend selftest", "tests/test_gate.py": "",
            "tests/fixtures/policy/policy.toml": "frontend selftest", ".nvmrc": "frontend python selftest",
            ".github/workflows/docs.yml": "frontend python selftest", "package-lock.json": "frontend selftest",
            "consumers.pins.json": "frontend selftest", "새폴더/x.bin": "frontend python", "Makefile": "frontend python",
        }
        for path, expected in cases.items():
            with self.subTest(path):
                self.assertEqual({name for name, value in ci_changes.decide([path]).items() if value}, set(expected.split()))

    def test_one_relevant_file_is_enough_and_unknown_diff_runs_all(self):
        self.assertTrue(ci_changes.decide(["docs/a.md", "packages/ui/src/index.ts"])["frontend"])
        self.assertTrue(all(ci_changes.decide([]).values()))

    def test_rename_out_of_a_package_still_counts(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)

            def git(*args):
                subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=root,
                               check=True, capture_output=True)
            git("init", "-q")
            (root / "packages/ui").mkdir(parents=True)
            (root / "docs").mkdir()
            (root / "packages/ui/가.ts").write_text("x\n" * 20, encoding="utf-8")
            git("add", ".")
            git("commit", "-qm", "a")
            git("mv", "packages/ui/가.ts", "docs/가.ts")
            git("commit", "-qm", "b")
            paths = ci_changes.changed("HEAD^1", root)
            self.assertEqual(set(paths), {"packages/ui/가.ts", "docs/가.ts"})
            self.assertTrue(ci_changes.decide(paths)["frontend"])
            with self.assertRaises(subprocess.CalledProcessError):
                ci_changes.changed("no-such-ref", root)

    def test_common_ci_has_the_standard_shape(self):
        self.assertEqual(policy.gate_check(ROOT, {}), 0)
        text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        for name in ci_changes.RULES:
            self.assertIn(f"{name}: ${{{{ steps.scope.outputs.{name} }}}}", text)
            self.assertIn(f"if: needs.changes.outputs.{name} == 'true'", text)
            self.assertIn(f"            {name}: {name}\n", text)


if __name__ == "__main__":
    unittest.main()
