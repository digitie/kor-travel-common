# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""common PR의 검사 범위. 필요한 검사를 건너뛰면 gate가 성공으로 본다."""

import contextlib
import io
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from tools import ci_changes, policy

ROOT = Path(__file__).resolve().parents[1]


class ChangesTests(unittest.TestCase):
    def test_scope_by_path(self):
        cases = {
            "docs/journal.md": "", "README.md": "", "docs/standards/frontend-libraries.md": "frontend",
            "docs/architecture/schedule-settings.md": "python", "docs/architecture/architecture.md": "",
            "packages/ui/src/index.ts": "frontend", "packages/ui/README.md": "frontend",
            "packages/ui/src/ops-contract.schema.json": "frontend python",
            "packages/py/kor-travel-common/src/kortravelcommon/web/x.py": "python",
            "packages/py/kor-travel-common/src/kortravelcommon/ops/redaction.json": "frontend python",
            "packages/py/kor-travel-common/src/kortravelcommon/admin_roles.py": "frontend python",
            "tools/policy.py": "frontend python selftest", "tools/ci_changes.py": "frontend python selftest",
            "tools/ci_changed_paths.py": "frontend python selftest",
            "tools/gate.py": "frontend python selftest", ".github/actions/gate/action.yml": "frontend python selftest",
            "tools/shard_tests.py": "selftest", "packages/tokens/tokens.css": "frontend selftest", "docs/줄\n바꿈.md": "", "tools/check_node_toolchain.mjs": "frontend selftest", "tests/test_gate.py": "",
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

    def test_changed_preserves_path_bytes_and_explicit_head(self):
        names = ["src/한글\t파일.ts", "docs/줄\n바꿈", "src/이름\r\n끝"]
        raw = ("\0".join(names) + "\0").encode()
        with mock.patch.object(subprocess, "run", return_value=mock.Mock(stdout=raw)) as run:
            self.assertEqual(ci_changes.changed("base", ROOT, head="tip"), names)
        self.assertEqual(run.call_args.args[0][-3:], ["base", "tip", "--"])
        self.assertEqual(run.call_args.kwargs["cwd"], ROOT)

    def test_empty_diff_is_distinct_from_a_missing_parent(self):
        self.assertEqual(ci_changes.changed("HEAD", ROOT, head="HEAD"), [])
        with self.assertRaises(subprocess.CalledProcessError):
            ci_changes.changed("HEAD", ROOT, head="no-such-ref")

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
        # selftest는 gate가 막는지 보려고 일부러 건너뛰고 실패한다. 결과는 같은 job의 다음 step이 확인한다.
        exceptions = [["workflows-selftest.yml", "gate-skipped", "if", "건너뛴 job을 만드는 fixture"],
                      ["workflows-selftest.yml", "gate-fixture", "continue-on-error", "막히는지 보려고 실패를 받아 확인한다"]]
        self.assertEqual(policy.gate_check(ROOT, {"exceptions": exceptions}, own=True), 0)
        text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        for name in ci_changes.RULES:
            self.assertIn(f"{name}: ${{{{ steps.scope.outputs.{name} }}}}", text)
            self.assertIn(f"if: needs.changes.outputs.{name} == 'true'", text)
            self.assertIn(f"            {name}: {name}\n", text)

    def test_scope_is_narrowed_only_against_the_default_branch(self):
        """base를 바꿔도 검사가 다시 돌지 않는다. 다른 branch에 쌓은 PR에서 건너뛰면 main으로 옮긴 뒤에도 성공으로 남는다."""
        _, jobs = policy.job_blocks((ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
        steps = "\n".join(jobs["changes"]).split("    steps:\n")[1]
        self.assertRegex(steps, r"""\A      - uses: actions/checkout@[0-9a-f]{40} # v[\d.]+
        with:
          fetch-depth: 2
          persist-credentials: false
      - id: scope
        env:
          BASE: \$\{\{ github\.base_ref == github\.event\.repository\.default_branch && 'HEAD\^1' \|\| '' \}\}
        run: python3 -IB -X utf8 tools/ci_changes\.py --base "\$BASE"\Z""")
        with mock.patch.dict(os.environ, {"GITHUB_OUTPUT": ""}), contextlib.redirect_stdout(io.StringIO()) as out, \
                mock.patch.object(ci_changes, "changed", side_effect=AssertionError):
            self.assertEqual(ci_changes.main(["--base", ""]), 0)
        self.assertNotIn("false", out.getvalue())

    def test_only_documents_and_tool_tests_run_nothing(self):
        """규칙을 잘못 좁히면 여기서 드러난다. 저장소의 모든 파일을 본다."""
        tracked = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True, encoding="utf-8").stdout
        for path in filter(None, tracked.split("\0")):
            result = ci_changes.decide([path])
            document = path.startswith("docs/") or ("/" not in path and path.endswith(".md"))
            with self.subTest(path):
                self.assertTrue(any(result.values()) or document or re.fullmatch(r"tests/\w+\.py", path))
                if path.startswith((".github/workflows/", ".github/actions/")):
                    self.assertTrue(all(result.values()))
                if path.startswith(("packages/ui/", "packages/tokens/", "packages/toast/")):
                    self.assertTrue(result["frontend"])
                if path.startswith("packages/py/"):
                    self.assertTrue(result["python"])
                if path.startswith(("tools/", "tests/fixtures/")):
                    self.assertTrue(result["selftest"])

    def test_push_to_main_uses_the_same_selftest_paths(self):
        text = (ROOT / ".github/workflows/workflows-selftest.yml").read_text(encoding="utf-8")
        listed = re.findall(r"^      - '([^']+)'$", text.split("\npermissions:")[0], re.M)
        self.assertEqual(sorted(listed), sorted(ci_changes.RULES["selftest"]))


if __name__ == "__main__":
    unittest.main()
