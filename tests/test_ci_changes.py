# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""common PR의 검사 범위. 필요한 검사를 건너뛰면 gate가 성공으로 본다."""

from pathlib import Path
import re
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
            "packages/py/kor-travel-common/src/kortravelcommon/admin_roles.py": "frontend python",
            "tools/policy.py": "selftest", "tools/check_node_toolchain.mjs": "frontend selftest", "tests/test_gate.py": "",
            "tests/fixtures/policy/policy.toml": "frontend selftest", ".nvmrc": "frontend python selftest",
            ".github/workflows/docs.yml": "frontend python selftest", "package-lock.json": "frontend selftest",
            "versions.json": "frontend python selftest", "packages/ui/src/admin-roles-issues.ts": "frontend python",
            "tools/prometheus_rules_lint.py": "python selftest",
            "tests/fixtures/prometheus/good/alerts.yml": "frontend python selftest",
            "consumers.pins.json": "frontend selftest", "새폴더/x.bin": "frontend python", "Makefile": "frontend python",
        }
        for path, expected in cases.items():
            with self.subTest(path):
                self.assertEqual({name for name, value in ci_changes.decide([path]).items() if value}, set(expected.split()))

    def test_every_file_the_python_jobs_read_outside_the_package_runs_them(self):
        """패키지 밖 파일을 새로 읽으면서 규칙에 넣지 않으면, 그 파일만 바꾼 PR이 시험 없이 통과한다."""
        workflow = (ROOT / ".github/workflows/python-package.yml").read_text(encoding="utf-8")
        read = set(re.findall(r"\.\./\.\./\.\./([\w./-]+)", workflow))
        self.assertIn("versions.json", read)
        for test in (ROOT / "packages/py/kor-travel-common/tests").rglob("*.py"):
            text = test.read_text(encoding="utf-8")
            # `parents[N] / "a" / "b"`는 저장소 루트나 packages/에서 시작한다. 실제로 있는 쪽을 고른다.
            for tail in re.findall(r'\.parents\[\d\]((?:\s*/\s*"[^"]+")+)', text):
                name = "/".join(re.findall(r'"([^"]+)"', tail))
                read.update(path for path in (name, f"packages/{name}") if (ROOT / path).exists())
            read.update(re.findall(r'\bREPO / "([^"]+)"', text))
        self.assertLessEqual({"packages/ui/src/ops-contract.schema.json", "packages/ui/src/admin-roles-issues.ts",
                              "tools/prometheus_rules_lint.py", "tests/fixtures/prometheus/good"}, read)
        for name in sorted(read):
            with self.subTest(name):
                target = ROOT / name
                self.assertTrue(target.exists())
                path = f"{name}/x" if target.is_dir() else name
                self.assertTrue(ci_changes.decide([path])["python"])

    def test_every_python_file_the_ui_reads_runs_the_ui_tests(self):
        read = set()
        for folder in ("test", "scripts"):
            for path in (ROOT / "packages/ui" / folder).rglob("*"):
                if path.suffix in {".ts", ".tsx", ".mjs", ".cjs"}:
                    read.update(re.findall(r'"\.\./\.\./(py/[^"]+)"', path.read_text(encoding="utf-8")))
        self.assertGreaterEqual(len(read), 4)
        for name in sorted(read):
            with self.subTest(name):
                self.assertTrue((ROOT / "packages" / name).is_file())
                self.assertTrue(ci_changes.decide([f"packages/{name}"])["frontend"])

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
