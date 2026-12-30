# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""필수 검사 gate의 판정. 틀리면 실패한 PR이 병합된다."""

import contextlib
import io
import json
import os
from pathlib import Path
import unittest
from unittest import mock

from tools import gate


def needs(result="success", changes="success", value="false", **more):
    return {"changes": {"result": changes, "outputs": {"backend": value} if value is not None else {}},
            "policy": {"result": "success", "outputs": {}},
            "backend": {"result": result, "outputs": {}}, **more}


SKIP = {"backend": ["backend"]}


class GateTests(unittest.TestCase):
    def passes(self, state, skippable=SKIP):
        return all(passed for _, passed, _ in gate.judge(state, skippable))

    def test_stacked_pr_refuses_changed_path_skips(self):
        for base, default, expected in (("main", "main", 0), ("next", "main", 1),
                                        ("Main", "main", 1), ("", "", 1), ("main", "", 1)):
            with self.subTest(base=base, default=default), mock.patch.dict(
                os.environ, dict(NEEDS=json.dumps(needs("skipped")), SKIPPABLE="backend: backend",
                                 GATE_PR="true", GATE_BASE=base, GATE_DEFAULT=default), clear=True
            ), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(gate.main(), expected)

    def test_stacked_pr_permits_only_declared_manual_live_job(self):
        state = needs(**{"live-e2e": {"result": "skipped"}})
        state["changes"]["outputs"]["live"] = "false"
        for output, expected in (("live", True), ("backend", False)):
            rows = gate.judge(state, {"live-e2e": [output]}, stacked=True)
            self.assertEqual(all(ok for _, ok, _ in rows), expected)

    def test_success_passes_even_if_scope_said_not_needed(self):
        self.assertTrue(self.passes(needs("success", value="true")))
        self.assertTrue(self.passes(needs("success", value="false")))

    def test_failure_and_cancel_block(self):
        for result in ("failure", "cancelled", None, "", "Success", "neutral"):
            with self.subTest(result):
                self.assertFalse(self.passes(needs(result)))

    def test_skip_passes_only_when_scope_job_said_not_needed(self):
        self.assertTrue(self.passes(needs("skipped", value="false")))
        for value in ("true", None, "", "False", "0"):
            with self.subTest(value=value):
                self.assertFalse(self.passes(needs("skipped", value=value)))
        for changes in ("failure", "cancelled", "skipped"):
            with self.subTest(changes=changes):
                self.assertFalse(self.passes(needs("skipped", changes=changes)))

    def test_skip_without_declaration_blocks(self):
        self.assertFalse(self.passes(needs("skipped"), {}))
        self.assertFalse(self.passes(needs(policy={"result": "skipped", "outputs": {}})))

    def test_skip_needs_every_linked_output_to_be_false(self):
        state = needs("skipped")
        state["changes"]["outputs"] = {"backend": "false", "image": "true"}
        self.assertFalse(self.passes(state, {"backend": ["backend", "image"]}))
        state["changes"]["outputs"]["image"] = "false"
        self.assertTrue(self.passes(state, {"backend": ["backend", "image"]}))

    def test_every_blocked_job_is_reported(self):
        rows = gate.judge(needs("failure", policy={"result": "cancelled"}), SKIP)
        self.assertEqual([job for job, passed, _ in rows if not passed], ["policy", "backend"])

    def test_bad_input_is_rejected(self):
        for state, skippable in (({}, {}), ([], {}), (needs(), {"other": ["backend"]}),
                                 ({"backend": {"result": "skipped"}}, SKIP)):
            with self.subTest(state=state), self.assertRaises(ValueError):
                gate.judge(state, skippable)
        for text in ("backend", "backend:", ": backend", "backend: a,", "backend: a\nbackend: b", "changes: a"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                gate.parse_skippable(text)
        self.assertEqual(gate.parse_skippable("\n  # 이유\n  e2e: e2e # 뒤\nimage: backend, frontend\n"),
                         {"e2e": ["e2e"], "image": ["backend", "frontend"]})

    def test_action_does_not_swallow_the_exit_code(self):
        text = (Path(__file__).resolve().parents[1] / ".github/actions/gate/action.yml").read_text(encoding="utf-8")
        self.assertTrue(text.endswith("""runs:
  using: composite
  steps:
    - shell: bash
      env:
        GATE_PR: ${{ github.event_name == 'pull_request' && github.job == 'gate' }}
        GATE_BASE: ${{ github.base_ref }}
        GATE_DEFAULT: ${{ github.event.repository.default_branch }}
        NEEDS: ${{ inputs.needs }}
        SKIPPABLE: ${{ inputs.skippable }}
      run: python3 -IB -X utf8 "$GITHUB_ACTION_PATH/../../../tools/gate.py"
"""))

    def test_exit_code_and_annotations(self):
        def call(**env):
            out = io.StringIO()
            with mock.patch.dict(os.environ, env, clear=True), contextlib.redirect_stdout(out):
                return gate.main(), out.getvalue()
        self.assertEqual(call(NEEDS=json.dumps(needs("skipped")), SKIPPABLE="backend: backend")[0], 0)
        code, text = call(NEEDS=json.dumps(needs("failure")))
        self.assertEqual(code, 1)
        self.assertIn("::error title=gate: backend::실패", text)
        for broken in ({}, {"NEEDS": ""}, {"NEEDS": "null"}, {"NEEDS": "{"}):
            self.assertEqual(call(**broken)[0], 1)


if __name__ == "__main__":
    unittest.main()
