# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""정책 검사 한 job: 하나가 실패해도 모두 돌고, 실패한 이름이 모두 보인다. gate의 모양도 여기서 지킨다."""

import contextlib
import io
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import tomllib
import unittest
from unittest import mock

from tools import policy

ROOT = Path(__file__).resolve().parents[1]
CI = (ROOT / "tests/fixtures/policy/ci.yml").read_text(encoding="utf-8")
HEAD = 'schema = "kor-travel-common.policy.v1"\nrepo = "x"\n'


def own(name, code):
    return f'[[own]]\nname = "{name}"\nrun = ["python3", "-c", "{code}"]\n'


class GateShapeTests(unittest.TestCase):
    def problems(self, old="", new="", outside=("live-e2e",)):
        self.assertIn(old, CI)
        return policy.check_gate(CI.replace(old, new, 1) if old else CI, list(outside))

    def test_standard_shape_passes_in_every_needs_spelling(self):
        self.assertEqual(self.problems(), [])
        line = "    needs: [changes, policy, backend-tests]\n"
        for text in ("    needs:\n      - changes\n      - policy # 정책\n      - backend-tests\n",
                     "    needs: [changes,\n      policy, backend-tests]\n",
                     "    needs:\n      [\n        changes,\n        policy,\n        backend-tests,\n      ]\n"):
            with self.subTest(text):
                self.assertEqual(self.problems(line, text), [])
        self.assertEqual(self.problems("    if: ${{ !cancelled() }}", "    if: \"${{!cancelled()}}\""), [])

    def test_job_missing_from_needs_is_found(self):
        self.assertIn("policy", self.problems("[changes, policy, backend-tests]", "[changes, backend-tests]")[0])
        self.assertIn("live-e2e", self.problems(outside=())[0])

    def test_shapes_that_hide_failures_are_rejected(self):
        for old, new in (("    if: ${{ !cancelled() }}\n", ""), ("    if: ${{ !cancelled() }}", "    if: always()"),
                         ("    if: ${{ !cancelled() }}", "    if: !cancelled()"),
                         ("    if: ${{ !cancelled() }}", "    if: ${{ cancelled() }}"),
                         ("    if: ${{ !cancelled() }}", "    if: ${{ !cancelled() && github.actor != 'x' }}"),
                         ("  pull_request:\n", "  pull_request:\n    paths: ['src/**']\n"),
                         ("  pull_request:\n", "  pull_request:\n    paths-ignore: ['docs/**']\n"),
                         ("  pull_request:\n", ""), ("    needs: changes\n", "    needs: changes\n    continue-on-error: true\n"),
                         ("      - run: \"true\"", "      - run: \"true\"\n        continue-on-error: ${{ true }}"),
                         ("  gate:\n", "  gate:\n    name: other\n"), ("/.github/actions/gate@", "/.github/actions/other@"),
                         ("[changes, policy, backend-tests]", "[changes, policy, backend-tests, nope]")):
            with self.subTest(new=new):
                self.assertTrue(self.problems(old, new))
        self.assertEqual(policy.check_gate("on:\n  pull_request:\njobs:\n  a:\n    runs-on: x\n", []), ["gate job이 없다"])

    def test_called_workflows_are_checked_too(self):
        with TemporaryDirectory() as folder:
            flows = Path(folder) / ".github/workflows"
            flows.mkdir(parents=True)
            (flows / "ci.yml").write_text(CI.replace("  policy:\n", "  tests:\n    uses: ./.github/workflows/tests.yml\n  policy:\n")
                                          .replace("[changes, policy,", "[changes, tests, policy,"), encoding="utf-8")
            for body, code in (("jobs:\n  a:\n    continue-on-error: false\n", 0),
                               ("jobs:\n  a:\n    continue-on-error: true\n", 1),
                               ("concurrency:\n  group: ${{ github.workflow }}-x\n", 1)):
                (flows / "tests.yml").write_text(body, encoding="utf-8")
                with self.subTest(body), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(policy.gate_check(Path(folder), {"outside": ["live-e2e"]}), code)

    def test_unreadable_layout_is_an_error_not_a_pass(self):
        for text in ("on: push\n", "jobs:\n    a:\n      runs-on: x\n   b:\n", "jobs:\n  ? a\n", "jobs:\n\ta:\n"):
            with self.subTest(text), self.assertRaises(policy.ConfigError):
                policy.check_gate(text, [])


class ConfigTests(unittest.TestCase):
    def test_app_templates_are_valid(self):
        names = {path.stem for path in (ROOT / "templates/policy").glob("*.toml")}
        self.assertEqual(names, {"map", "pinvi", "docker-manager", "geo", "transport", "weather", "concierge", "forest"})
        for name in names:
            text = (ROOT / f"templates/policy/{name}.toml").read_text(encoding="utf-8")
            with self.subTest(name):
                policy.read_config(text)
                # gate를 넣을 때 푸는 주석도 읽을 수 있어야 한다.
                opened = re.sub(r"^# (\[gate\]|workflow = |outside = )", r"\1", text, flags=re.M)
                self.assertIn("gate", policy.read_config(opened)[1])

    def test_typos_are_rejected(self):
        for text in ("", 'schema = "v0"\nrepo = "x"', 'schema = "kor-travel-common.policy.v1"', HEAD + "[fragment]\n",
                     HEAD + "[fragments]\nconfigs = 'a'\n", HEAD + "[[own]]\nname = 'a'\n", HEAD + "fragments = []\n",
                     HEAD + "[[links]]\n[[links]]\n", HEAD + "links = true\n"):
            with self.subTest(text), self.assertRaises(policy.ConfigError):
                policy.read_config(text)

    def test_paths_stay_inside_the_app(self):
        for value in ("../x", "/etc", "C:/x", "a\\b", "", None, "a//b", "./tools", "nope"):
            with self.subTest(value), self.assertRaises(policy.ConfigError):
                policy.inside(ROOT, value, "x")
        self.assertEqual(policy.inside(ROOT, "tools/", "x"), "tools")


class RunTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.app = Path(folder.name).resolve()
        self.git("init", "-q", "-b", "main")
        self.commit(HEAD + own("첫째", "pass"))
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.app), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                       check=True, capture_output=True)

    def commit(self, text):
        (self.app / policy.CONFIG).write_text(text, encoding="utf-8")
        self.git("add", policy.CONFIG)
        self.git("commit", "-q", "-m", "x")

    def call(self, *args, ci=True):
        env = {key: value for key, value in os.environ.items() if not key.startswith("GITHUB_")}
        out = io.StringIO()
        with mock.patch.dict(os.environ, {**env, **({"GITHUB_ACTIONS": "true"} if ci else {})}, clear=True), \
                contextlib.redirect_stdout(out):
            code = policy.main(["--root", str(self.app), *args])
        return code, out.getvalue()

    def test_all_checks_run_and_every_failure_is_named(self):
        self.commit(HEAD + own("첫째", "raise SystemExit('나쁜 값 A')") + own("둘째", "print('둘째는 돈다')")
                    + own("셋째", "raise SystemExit('나쁜 값 C')"))
        code, text = self.call()
        self.assertEqual(code, 1)
        self.assertIn("::error title=정책 검사 실패: 첫째::나쁜 값 A", text)
        self.assertIn("::error title=정책 검사 실패: 셋째::나쁜 값 C", text)
        self.assertIn("둘째는 돈다", text)
        self.assertIn("정책 검사 3개 중 실패 2개: 첫째, 셋째", text)

    def test_success_and_changed_settings_notice(self):
        self.assertEqual(self.call()[0], 0)
        self.commit(HEAD + own("둘째", "pass"))
        code, text = self.call()
        self.assertEqual(code, 0)
        self.assertIn("::warning title=정책 설정 변경::[own]", text)

    def test_missing_command_fails_in_ci_but_is_reported_locally(self):
        check = policy.Check("경보", [["no-such-command"]], self.app, needs=("no-such-command",))
        self.assertEqual(policy.run(check, ci=True).state, "실패")
        self.assertEqual(policy.run(check, ci=False).state, "못 돌림")
        self.assertEqual(policy.run(policy.Check("x", [["no-such-command"]], self.app), ci=False).state, "실패")

    def test_second_command_still_runs_after_a_failure(self):
        python = policy.sys.executable
        result = policy.run(policy.Check("x", [[python, "-c", "print('a'); raise SystemExit(3)"], [python, "-c", "print('b')"]], self.app), True)
        self.assertEqual((result.state, result.output.split()), ("실패", ["a", "b"]))

    def test_pull_request_only_checks_and_push_base(self):
        self.commit(HEAD + own("첫째", "pass") + own("PR만", "raise SystemExit(1)") + "pull-request-only = true\n")
        self.assertEqual(self.call()[0], 1)
        self.assertEqual(self.call("--event", "push", "--base", "0" * 40)[0], 0)

    def test_bad_settings_fail(self):
        for text in (HEAD + "[typo]\n", "= ", HEAD + own("같음", "pass") * 2):
            self.commit(text)
            with self.subTest(text):
                code, out = self.call()
                self.assertEqual(code, 1)
                self.assertIn("::error title=정책 설정::", out)

    def test_local_run_uses_the_pinned_checker(self):
        flows = self.app / ".github/workflows"
        flows.mkdir(parents=True)
        line = "    uses: digitie/kor-travel-common/.github/workflows/policy-check.yml@{}\n"
        (flows / "ci.yml").write_text(line.format("a" * 40), encoding="utf-8")
        with mock.patch.object(policy, "checkout", return_value=Path("/pinned")) as checkout, \
                mock.patch.object(policy, "git", side_effect=lambda root, *args: "b" * 40), \
                mock.patch.object(policy.subprocess, "run", return_value=mock.Mock(returncode=7)) as started:
            self.assertEqual(self.call(ci=False)[0], 7)
        checkout.assert_called_once_with("a" * 40)
        self.assertIn("--this-common", started.call_args.args[0])

    def test_every_common_reference_must_be_the_same_commit(self):
        flows = self.app / ".github/workflows"
        flows.mkdir(parents=True)
        same, other = "a" * 40, "c" * 40
        (flows / "ci.yml").write_text(
            f"    uses: digitie/kor-travel-common/.github/workflows/policy-check.yml@{same}\n"
            f"      - uses: digitie/kor-travel-common/.github/actions/gate@{same}\n", encoding="utf-8")
        checkout = "      - uses: actions/checkout@{0}\n        with:\n          {1}\n          path: x\n          {2}\n"
        repository, ref = "repository: digitie/kor-travel-common", "ref: '{}' # main"
        for text, bad in (("    uses: digitie/kor-travel-common/.github/workflows/policy-check.yml@{}\n", True),
                          ("      - uses: digitie/kor-travel-common/.github/actions/setup-python-app@{} # x\n", True),
                          (checkout.format("d" * 40, repository, ref), True), (checkout.format("d" * 40, ref, repository), True),
                          (checkout.format("d" * 40, "repository: digitie/other", ref), False),
                          (checkout.format("d" * 40, repository, "ref: v1") + checkout.format("d" * 40, "repository: x/y", ref), False)):
            with self.subTest(text):
                (flows / "other.yml").write_text(text.replace("{}", same), encoding="utf-8")
                self.assertEqual(policy.pinned(self.app), same)
                (flows / "other.yml").write_text(text.replace("{}", other), encoding="utf-8")
                if not bad:
                    self.assertEqual(policy.pinned(self.app), same)
                    continue
                code, out = self.call()
                self.assertEqual(code, 1)
                self.assertIn("aaaaaaaa(ci.yml); cccccccc(other.yml)", out)


class WiringTests(unittest.TestCase):
    def test_workflow_reads_checkers_from_its_own_commit(self):
        text = (ROOT / ".github/workflows/policy-check.yml").read_text(encoding="utf-8")
        self.assertIn("ref: ${{ job.workflow_sha }}", text)
        self.assertNotIn("concurrency:", text)

    def test_promtool_matches_the_reusable_workflow(self):
        text = (ROOT / ".github/workflows/prometheus-rules-check.yml").read_text(encoding="utf-8")
        self.assertIn(f"default: {policy.PROMTOOL}\n", text)

    def test_fixture_covers_the_tables_that_need_no_app(self):
        tables = set(tomllib.loads((ROOT / "tests/fixtures/policy/policy.toml").read_text(encoding="utf-8"))) - {"schema", "repo"}
        self.assertEqual(set(policy.TABLES) - tables, {"adoption", "python", "frontend", "links"})


if __name__ == "__main__":
    unittest.main()
