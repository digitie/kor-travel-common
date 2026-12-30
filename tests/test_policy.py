# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""정책 검사 한 job: 하나가 실패해도 모두 돌고, 실패한 이름이 모두 보인다. gate의 모양도 여기서 지킨다."""

import contextlib
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
import tomllib
import unittest
from unittest import mock

from tools import consumer_adoption, policy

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
                         ("[changes, policy, backend-tests]", "[changes, policy, backend-tests, nope]"),
                         ("      - run: \"true\"", "      - run: \"true\"\n        'continue-on-error': true"),
                         ("      - run: \"true\"", "      - {run: \"true\", continue-on-error: true}"),
                         ("      - run: \"true\"", "      - {run: \"true\", \"continue-on-error\": yes}"),
                         ("      - run: \"true\"", "      - run: \"true\"\n        continue-on-error:\n          true"),
                         ("      - run: \"true\"", "      - {name: \"a # b\", run: \"true\", continue-on-error: true}"),
                         ("  policy:\n", "  other:\n    name: gate\n    runs-on: x\n  policy:\n"),
                         ("  policy:\n", "  other:\n    name: \"${{ 'gate' }}\"\n    runs-on: x\n  policy:\n"),
                         ("  pull_request:\n", "  pull_request_target:\n"), ("  pull_request:\n", "  push: # pull_request\n"),
                         ("  pull_request:\n", "  pull_request:\n    \"paths\" : [src]\n"),
                         ("jobs:\n", "env:\n  BASH_ENV: x.sh\njobs:\n"), ("jobs:\n", "defaults: {run: {shell: 'true {0}'}}\njobs:\n"),
                         ("            backend-tests: backend\n", "            backend-tests: backend # 이유\n      - run: exit 0\n")):
            with self.subTest(new=new):
                self.assertTrue(self.problems(old, new))
        self.assertEqual(self.problems("      - run: \"true\"", "      - {run: \"true\", continue-on-error: false} # 막는다"), [])
        self.assertEqual(policy.check_gate("on:\n  pull_request:\njobs:\n  a:\n    runs-on: x\n", []), ["gate job이 없다"])

    def test_gate_step_must_be_exactly_the_standard_one(self):
        action = "digitie/kor-travel-common/.github/actions/gate@" + "0" * 40
        self.assertEqual(self.problems(action, action + " # main"), [])
        self.assertEqual(self.problems("            backend-tests: backend\n",
                                       "            # 이유\n            backend-tests: backend # 뒤 주석\n"), [])
        self.assertEqual(self.problems("          skippable: |\n            backend-tests: backend\n", ""), [])
        for old, new in (
                (action, "someone/kor-travel-common/.github/actions/gate@" + "0" * 40),
                (action, "digitie/kor-travel-common/.github/actions/gate@main"),
                (action, action + "0"), (action, "./.github/actions/gate"),
                (f"      - uses: {action}\n", f"      - uses: {action}\n        if: false\n"),
                (f"      - uses: {action}\n", f"      - if: false\n        uses: {action}\n"),
                (f"      - uses: {action}\n", f"      - uses: {action}\n        continue-on-error: true\n"),
                (f"      - uses: {action}\n", f"      - run: exit 0\n      - uses: {action}\n"),
                ("          needs: ${{ toJSON(needs) }}\n", "          needs: '{\"a\": {\"result\": \"success\"}}'\n"),
                ("          needs: ${{ toJSON(needs) }}\n", "          needs: ${{ toJSON(needs.changes) }}\n"),
                ("          needs: ${{ toJSON(needs) }}\n", ""),
                ("            backend-tests: backend\n", "            backend-tests: ${{ 'backend' }}\n"),
                ("            backend-tests: backend\n", "            backend-tests: backend\n      - run: exit 0\n"),
                ("    timeout-minutes: 5\n    steps:\n      - uses: " + action, "    env: {A: b}\n    steps:\n      - uses: " + action),
                ("    if: ${{ !cancelled() }}\n", "    if: ${{ !cancelled() }}\n    defaults: {run: {shell: 'true'}}\n"),
                ("    if: ${{ !cancelled() }}\n", "    if: ${{ !cancelled() }}\n    strategy:\n      matrix: {a: [1]}\n")):
            with self.subTest(new=new):
                self.assertTrue(self.problems(old, new))

    def test_live_skip_requires_dispatch_condition(self):
        text = CI.replace("  live-e2e:", "  manual-e2e:").replace("backend-tests", "live-e2e").replace("backend", "live")
        self.assertIn("live-e2e", "".join(policy.check_gate(text, [])))
        text = text.replace("      live: ${{ steps.scope.outputs.live }}", "      live: ${{ github.event_name == 'workflow_dispatch' }}\n")
        self.assertNotIn("live-e2e는", "".join(policy.check_gate(text, [])))

    def test_skippable_names_the_output_the_job_looks_at(self):
        for old, new in (("            backend-tests: backend\n", "            backend-tests: backend, image\n"),
                         ("            backend-tests: backend\n", "            backend-tests: image\n"),
                         ("            backend-tests: backend\n", "            policy: backend\n"),
                         ("    if: needs.changes.outputs.backend == 'true'\n", "    if: needs.changes.outputs.bakcend == 'true'\n")):
            with self.subTest(new=new):
                self.assertIn("skippable", "".join(self.problems(old, new)))

    def test_skippable_rejects_duplicate_or_unavailable_rules_before_ci(self):
        row = "            backend-tests: backend\n"
        for new in (row + row, "            backend-tests: image\n" + row, "            changes: backend\n"):
            with self.subTest(new=new):
                self.assertIn("skippable", "".join(self.problems(row, new)))
        for missing in ("changes", "backend-tests"):
            with self.subTest(missing=missing):
                needs = ", ".join(job for job in ("changes", "policy", "backend-tests") if job != missing)
                errors = self.problems("needs: [changes, policy, backend-tests]", f"needs: [{needs}]",
                                       ("live-e2e", missing))
                self.assertIn("skippable", "".join(errors))

    def test_one_line_and_repeated_jobs_are_errors(self):
        for new in ("  extra: {runs-on: x, continue-on-error: true}\n  gate:\n", "  gate:\n    runs-on: x\n  gate:\n"):
            with self.subTest(new), self.assertRaises(policy.ConfigError):
                self.problems("  gate:\n", new)

    def test_called_workflows_are_checked_too(self):
        with TemporaryDirectory() as folder:
            flows = Path(folder) / ".github/workflows"
            flows.mkdir(parents=True)
            (flows / "ci.yml").write_text(CI.replace("  policy:\n", "  tests:\n    uses: ./.github/workflows/tests.yml\n  policy:\n")
                                          .replace("[changes, policy,", "[changes, tests, policy,"), encoding="utf-8")
            (flows / "deep.yml").write_text("jobs:\n  z:\n    if: false\n    runs-on: x\n", encoding="utf-8")
            (flows / "unrelated.yml").write_text("jobs:\n  a:\n    if: false\n    steps:\n      - name: gate\n", encoding="utf-8")

            def check(body, **row):
                (flows / "tests.yml").write_text(body, encoding="utf-8")
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    code = policy.gate_check(Path(folder), {"outside": ["live-e2e"], **row})
                return code, out.getvalue()

            job = "jobs:\n  a:\n    runs-on: x\n"
            for body, code in ((job, 0), (job + "    continue-on-error: false\n", 0), (job + "    if: ${{ !cancelled() }}\n", 0),
                               (job + "    continue-on-error: true\n", 1), (job + "    if: github.event_name != 'schedule'\n", 1),
                               (job + "    if: false\n", 1), (job + "    if: always()\n", 1),
                               ("concurrency:\n  group: ${{ github.workflow }}-x\n" + job, 1),
                               (job + "  b:\n    uses: ./.github/workflows/deep.yml\n", 1)):
                with self.subTest(body):
                    self.assertEqual(check(body)[0], code)
            skipped = job + "    if: github.event_name == 'schedule'\n"
            reason = [["tests.yml", "a", "if", "매일 도는 시험"]]
            self.assertEqual(check(skipped, exceptions=reason)[0], 0)
            self.assertIn("쓰이지 않는 항목: tests.yml a if", check(job, exceptions=reason)[1])
            # if의 예외가 같은 job의 continue-on-error까지 허용하지 않는다.
            both = check(skipped + "    continue-on-error: true\n", exceptions=reason)
            self.assertEqual(both[0], 1)
            self.assertNotIn("changes로 옮긴다", both[1])
            for bad in ([["tests.yml", "a", "if"]], [["tests.yml", "a", "if", " "]], [["tests.yml", "a", "x", "이유"]], ["tests.yml"]):
                with self.subTest(bad), self.assertRaises(policy.ConfigError):
                    check(skipped, exceptions=bad)
            # 표준 모양이 아니면 읽지 못한 채 넘기지 않고 거절한다.
            for text in (*(job + line for line in (
                             "    \"if\": false\n", "    'if': false\n", "    if : false\n", "    ? if\n    : false\n",
                             "    <<: *skip\n", "    if:\tfalse\n", "    if: ${{ !cancelled() }}\n    if: false\n", "    }\n")),
                         "jobs:\n  a:\n     if: false\n     runs-on: x\n", "jobs:\n  a:\n      if: false\n      runs-on: x\n",
                         "jobs:\n  a:\n    {if: false, runs-on: x}\n", "jobs:\n  a: {if: false, runs-on: x}\n",
                         "jobs:\n  a: &x\n    runs-on: x\n", "jobs:\n  'a':\n    runs-on: x\n", "jobs: {a: {if: false}}\n",
                         job + "jobs :\n  b:\n    if: false\n", job + "'jobs':\n  b:\n    if: false\n", "--- {jobs: 1}\n" + job,
                         *(f"jobs:\n  a:\n{line}" for line in (
                             "    \"uses\": ./.github/workflows/deep.yml\n", "    uses : ./.github/workflows/deep.yml\n",
                             "    uses: >-\n      ./.github/workflows/deep.yml\n", "      uses: ./.github/workflows/deep.yml\n",
                             "    uses:\n      ./.github/workflows/deep.yml\n      x\n", "    uses: *deep\n",
                             "    uses: \"./.github/workflows/d\\u0065ep.yml\"\n", "    uses: ./.github/../.github/workflows/deep.yml\n"))):
                with self.subTest(text), self.assertRaises(policy.ConfigError):
                    check(text)
            for uses in ("'./.github/workflows/deep.yml'", '"./.github/workflows/deep.yml" # 주석', "\n      ./.github/workflows/deep.yml"):
                with self.subTest(uses):
                    self.assertIn("deep.yml: z", check(f"jobs:\n  a:\n    uses: {uses}\n")[1])
            self.assertEqual(check("jobs:\n  a:\n    uses: someone/x/.github/workflows/y.yml@v1\n")[0], 0)
            for other in ("jobs:\n  gate:\n    runs-on: x\n", "jobs:\n  a:\n    name: 'gate' # 같은 이름\n",
                          "jobs:\n  a:\n    name: ${{ 'gate' }}\n"):
                (flows / "other.yml").write_text(other, encoding="utf-8")
                with self.subTest(other):
                    self.assertIn("other.yml: 이름이 gate인 job이 또 있다", check(job)[1])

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
                opened = re.sub(r"^# (\[gate\]|workflow = |outside = |exceptions = |  \[|\]$)", r"\1", text, flags=re.M)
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

    def test_notes_of_passed_checks_are_shown(self):
        self.commit(HEAD + own("첫째", "print('사람이 확인할 것: 지운 줄')"))
        self.assertIn("::warning title=첫째::사람이 확인할 것: 지운 줄", self.call()[1])
        self.assertIn("첫째: 사람이 확인할 것: 지운 줄", self.call(ci=False)[1])

    def test_dropping_the_deployed_table_fails(self):
        deployed = '\n[[deployed]]\nversions = "alembic/versions"\nlist = "alembic/deployed.sha256"\n'
        self.git("checkout", "-q", "-b", "behind")
        self.git("checkout", "-q", "main")
        self.commit(HEAD + own("첫째", "pass") + deployed)
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.commit(HEAD + own("첫째", "pass"))
        code, text = self.call()
        self.assertEqual(code, 1)
        self.assertIn("정책 검사 2개 중 실패 1개: 배포한 migration", text)
        # main에 더해지기 전에 갈라진 branch는 지운 것이 아니다.
        self.git("checkout", "-q", "behind")
        self.assertEqual(self.call()[0], 0)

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

    def test_renamed_file_is_still_checked_for_production_values(self):
        (self.app / "docs").mkdir()
        (self.app / ".prod-redaction-patterns").write_text("x\n", encoding="utf-8")
        (self.app / "docs/a.md").write_text("줄\n" * 20, encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "a")
        self.git("mv", "docs/a.md", "docs/b.md")
        self.git("commit", "-q", "-m", "b")
        tables = {"redaction": [{"scope": "docs", "changed-only": True}]}
        # 쌓은 PR은 base와 차이가 없어도 main과 비교한다.
        for base, stacked, commands in (("HEAD^1", False, 1), ("HEAD", False, 0), ("HEAD", True, 1)):
            with self.subTest(base, stacked=stacked):
                checks = policy.build(self.app, "x", tables, base, pull_request=True, ci=True, config=policy.CONFIG, stacked=stacked)
                self.assertEqual(len(checks[0].commands), commands)

    def test_stacked_pull_request_is_compared_with_main_too(self):
        # main ← 아래 PR(base) ← 쌓은 PR(HEAD). 아래 PR의 위반은 main과 비교해야 보인다.
        def sha(ref):
            return subprocess.run(["git", "-C", str(self.app), "rev-parse", ref], check=True, capture_output=True, text=True).stdout.strip()
        text = (HEAD + "[redaction]\nscope = 'docs'\nchanged-only = true\n"
                + '[[own]]\nname = "인자"\nrun = ["python3", "-c", "import sys; print(\'인자\', sys.argv[1])", "{base}"]\n'
                + '[[own]]\nname = "환경"\nrun = ["python3", "-c", "import os; print(\'환경\', os.environ[\'KT_POLICY_BASE\'])"]\n')
        (self.app / "docs").mkdir()
        (self.app / ".prod-redaction-patterns").write_text("forbidden-value\n", encoding="utf-8")
        (self.app / "docs/a.md").write_text("처음\n", encoding="utf-8")
        self.git("add", ".")
        self.commit(text)
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        (self.app / "docs/a.md").write_text("forbidden-value\n", encoding="utf-8")
        self.git("commit", "-q", "-am", "아래 PR")
        (self.app / "b.md").write_text("b\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "쌓은 PR")
        below, main = sha("HEAD^1"), sha("origin/main")
        code, out = self.call("--base", below)
        self.assertEqual(code, 0, out)
        self.assertEqual(re.findall(r"(?:인자|환경) \w{40}", out), [f"인자 {below}", f"환경 {below}"])
        code, out = self.call("--base", below, "--stacked")
        self.assertIn("실패 1개: 운영 정보", out)
        self.assertEqual(code, 1)
        self.assertEqual(re.findall(r"(?:인자|환경) \w{40}", out), [f"인자 {below}", f"인자 {main}", f"환경 {main}"])

    def test_stacked_checks_that_take_a_base(self):
        self.git("commit", "-q", "--allow-empty", "-m", "아래 PR")
        base, main = (subprocess.run(["git", "-C", str(self.app), "rev-parse", ref], check=True, capture_output=True,
                                     text=True).stdout.strip() for ref in ("HEAD", "origin/main"))
        tables = {"adoption": [{"app": "a", "lock": [], "palette": [], "ux": []}], "fragments": [{}]}

        def bases(stacked):
            checks = policy.build(self.app, "x", tables, base, pull_request=True, ci=True, config=policy.CONFIG, stacked=stacked)
            return {check.name: [line[line.index("--base") + 1] for line in check.commands if "--base" in line] for check in checks}
        self.assertEqual(bases(False), {"공통 적용": [base], "작업 기록 조각": [base]})
        self.assertEqual(bases(True), {"공통 적용": [main], "작업 기록 조각": [base, main]})

    def test_adoption_passes_every_key(self):
        """앱이 적은 값이 빠짐없이 consumer_adoption.py의 인자가 되고, 그 도구가 받는 인자다."""
        text = HEAD + """[adoption]
app = "web"
lock = [["npm", "package-lock.json", "web"]]
palette = [["web/colors.css", "both", "ink", "muted", "canvas"]]
ux = ["web", "mobile"]
tokens-only = ["mobile"]
tools-only = ["tests"]
token-file = ["web/colors.css", "mobile/colors.css"]
external = ["web/charts"]
"""
        repo, tables = policy.read_config(text)
        checks = policy.build(self.app, repo, tables, "HEAD", pull_request=True, ci=True, config=policy.CONFIG)
        (line,) = next(check.commands for check in checks if check.name == "공통 적용")
        argv = line[next(i for i, part in enumerate(line) if part.endswith("consumer_adoption.py")):]
        seen = {}
        with mock.patch("sys.argv", argv), mock.patch.object(consumer_adoption._scan, "commit", side_effect=StopIteration), \
                mock.patch.object(consumer_adoption.argparse.ArgumentParser, "parse_args", autospec=True,
                                  side_effect=lambda parser: seen.update(vars(parser.parse_known_args()[0])) or mock.Mock()), \
                self.assertRaises(StopIteration):
            consumer_adoption.main()
        self.assertEqual({key: seen[key] for key in ("app", "lock", "palette", "ux", "tokens_only", "tools_only", "token_file", "external")}, {
            "app": "web", "lock": [["npm", "package-lock.json", "web"]],
            "palette": [["web/colors.css", "both", "ink", "muted", "canvas"]], "ux": ["web", "mobile"],
            "tokens_only": ["mobile"], "tools_only": ["tests"], "token_file": ["web/colors.css", "mobile/colors.css"],
            "external": ["web/charts"],
        })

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
        for extra in ([], ["--stacked"]):
            with self.subTest(extra), mock.patch.object(policy, "checkout", return_value=Path("/pinned")) as checkout, \
                    mock.patch.object(policy, "git", side_effect=lambda root, *args: "b" * 40), \
                    mock.patch.object(policy.subprocess, "run", return_value=mock.Mock(returncode=7)) as started:
                self.assertEqual(self.call(*extra, ci=False)[0], 7)
                checkout.assert_called_once_with("a" * 40)
                self.assertIn("--this-common", started.call_args.args[0])
                self.assertEqual("--stacked" in started.call_args.args[0], bool(extra))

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
        self.assertIn("STACKED: ${{ github.event_name == 'pull_request' && github.base_ref != github.event.repository.default_branch"
                      " && '--stacked' || '' }}\n", text)
        self.assertIn('--base "$BASE" $STACKED\n', text)

    def test_gate_workflow_outside_the_workflow_folder_is_only_for_the_fixture(self):
        row = {"workflow": "tests/fixtures/policy/ci.yml", "outside": ["live-e2e"]}
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(policy.gate_check(ROOT, row, policy.FIXTURE), 0)
        with self.assertRaises(policy.ConfigError):
            policy.gate_check(ROOT, row, "x")

    def test_a_skipped_job_in_a_real_called_workflow_is_found(self):
        with TemporaryDirectory() as folder:
            flows = Path(folder) / ".github/workflows"
            shutil.copytree(ROOT / ".github/workflows", flows)
            exceptions = [["workflows-selftest.yml", "gate-skipped", "if", "x"],
                          ["workflows-selftest.yml", "gate-fixture", "continue-on-error", "x"]]
            text = (flows / "docs.yml").read_text(encoding="utf-8")

            def code():
                with contextlib.redirect_stdout(io.StringIO()):
                    return policy.gate_check(Path(folder), {"exceptions": exceptions}, own=True)
            self.assertEqual(code(), 0)
            (flows / "docs.yml").write_text(text.replace("\n  docs:\n", "\n  docs:\n    if: false\n", 1), encoding="utf-8")
            self.assertEqual(code(), 1)
            (flows / "docs.yml").write_text(text.replace("\n  docs:\n", "\n  docs:\n    \"if\": false\n", 1), encoding="utf-8")
            with self.assertRaises(policy.ConfigError):
                code()

    def test_promtool_matches_the_reusable_workflow(self):
        text = (ROOT / ".github/workflows/prometheus-rules-check.yml").read_text(encoding="utf-8")
        self.assertIn(f"default: {policy.PROMTOOL}\n", text)

    def test_fixture_covers_the_tables_that_need_no_app(self):
        tables = set(tomllib.loads((ROOT / "tests/fixtures/policy/policy.toml").read_text(encoding="utf-8"))) - {"schema", "repo"}
        self.assertEqual(set(policy.TABLES) - tables, {"adoption", "python", "frontend", "links"})


if __name__ == "__main__":
    unittest.main()
