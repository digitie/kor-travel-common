# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""tools/prometheus_rules_lint.py — 표준 라이브러리만으로 도는 시험(PyYAML 대조는 있을 때만)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("kor_travel_prometheus_rules_lint", ROOT / "tools/prometheus_rules_lint.py")
assert SPEC is not None and SPEC.loader is not None
LINT = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = LINT
SPEC.loader.exec_module(LINT)

GOOD = ROOT / "tests/fixtures/prometheus/good"
RULES = "deploy/prometheus/alerts.yml"
TESTS = "tests/prometheus/alerts_test.yml"
CONFIG = "prometheus-rules-lint.toml"


class Workspace:
    """good fixture 사본에 문자열 치환을 가해 결함 하나를 만든다."""

    def __init__(self, test: unittest.TestCase) -> None:
        self.dir = Path(tempfile.mkdtemp())
        test.addCleanup(shutil.rmtree, self.dir, True)
        shutil.copytree(GOOD, self.dir, dirs_exist_ok=True)

    def edit(self, relative: str, old: str, new: str) -> "Workspace":
        path = self.dir / relative
        text = path.read_text(encoding="utf-8")
        assert old in text, old
        path.write_text(text.replace(old, new, 1), encoding="utf-8")
        return self

    def codes(self, config: str = CONFIG) -> list[str]:
        loaded = LINT.load_config(self.dir, config)
        _count, problems = LINT.lint(self.dir, loaded)
        return sorted({problem.code for problem in problems})

    def problems(self) -> list[str]:
        _count, problems = LINT.lint(self.dir, LINT.load_config(self.dir, CONFIG))
        return [problem.render() for problem in problems]


class GoodFixtureTest(unittest.TestCase):
    def test_good_fixture_passes(self) -> None:
        config = LINT.load_config(GOOD, CONFIG)
        count, problems = LINT.lint(GOOD, config)
        self.assertEqual([p.render() for p in problems], [])
        self.assertEqual(count, 7)

    def test_cli_exit_codes(self) -> None:
        self.assertEqual(LINT.main(["--root", str(GOOD), "--config", CONFIG]), 0)
        self.assertEqual(LINT.main(["--root", str(GOOD), "--config", "missing.toml"]), 2)
        ws = Workspace(self)
        ws.edit(RULES, "severity: warning", "severity: info")
        self.assertEqual(LINT.main(["--root", str(ws.dir), "--config", CONFIG]), 1)


    def test_print_paths_feeds_the_workflow(self) -> None:
        import contextlib
        import io

        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = LINT.main(["--root", str(GOOD), "--config", CONFIG, "--print-paths"])
        self.assertEqual(code, 0)
        self.assertEqual(buffer.getvalue().splitlines(), [f"rules={RULES}", f"tests={TESTS}"])


class RuleDefectTest(unittest.TestCase):
    def test_prl001_structure(self) -> None:
        self.assertIn("PRL001", Workspace(self).edit(RULES, "groups:", "group:").codes())
        self.assertIn("PRL001", Workspace(self).edit(RULES, "        for: 5m\n        labels:\n          severity: critical\n        annotations:\n          summary: \"Demo API metrics", "        for: 5m\n        bogus: 1\n        labels:\n          severity: critical\n        annotations:\n          summary: \"Demo API metrics").codes())

    def test_prl001_non_mapping_documents_do_not_crash(self) -> None:
        for body in ("", "# only a comment\n", "- alert: X\n- alert: Y\n", "just text\n"):
            ws = Workspace(self)
            (ws.dir / RULES).write_text(body, encoding="utf-8")
            self.assertEqual(ws.codes(), ["PRL001"], repr(body))
            count, problems = LINT.lint(ws.dir, LINT.load_config(ws.dir, CONFIG))
            self.assertEqual(count, 0)
            self.assertTrue(problems)
            self.assertEqual(LINT.main(["--root", str(ws.dir), "--config", CONFIG]), 1)

    def test_prl001_unreadable_yaml_fails_closed(self) -> None:
        ws = Workspace(self).edit(RULES, "      - alert: KorTravelDemoScrapeDown", "      - alert: &a KorTravelDemoScrapeDown")
        self.assertEqual(ws.codes(), ["PRL001"])

    def test_prl002_name_prefix_and_duplicates(self) -> None:
        ws = Workspace(self).edit(RULES, "alert: KorTravelDemoScrapeDown", "alert: OtherScrapeDown")
        self.assertIn("PRL002", ws.codes())
        ws = Workspace(self).edit(RULES, "alert: KorTravelDemoQueueStuck", "alert: KorTravelDemoScrapeDown")
        self.assertIn("PRL002", ws.codes())

    def test_prl003_severity(self) -> None:
        self.assertIn("PRL003", Workspace(self).edit(RULES, "severity: warning", "severity: page").codes())
        ws = Workspace(self).edit(RULES, "          severity: warning\n        annotations:\n          summary: \"Demo has pending", "        annotations:\n          summary: \"Demo has pending")
        self.assertIn("PRL003", ws.codes())

    def test_prl004_annotations(self) -> None:
        ws = Workspace(self).edit(RULES, 'summary: "Demo cannot read a stored secret"', 'summary: ""')
        self.assertIn("PRL004", ws.codes())
        ws = Workspace(self).edit(RULES, 'description: "Pending runs exist and none has been claimed for 30 minutes."\n', "")
        self.assertIn("PRL004", ws.codes())

    def test_prl005_durations(self) -> None:
        self.assertIn("PRL005", Workspace(self).edit(RULES, "for: 30m", "for: 30min").codes())
        self.assertIn("PRL005", Workspace(self).edit(RULES, "keep_firing_for: 15m\n        labels:\n          severity: critical", "keep_firing_for: soon\n        labels:\n          severity: critical").codes())
        self.assertNotIn("PRL005", Workspace(self).edit(RULES, "for: 30m", "for: 1h30m").codes())

    def test_prl006_labels_must_survive_aggregation(self) -> None:
        ws = Workspace(self).edit(RULES, "max by (code) (demo_secret_unreadable", "max (demo_secret_unreadable")
        self.assertIn("PRL006", ws.codes())
        ws = Workspace(self).edit(RULES, "max by (code) (demo_secret_unreadable", "max without (instance) (demo_secret_unreadable")
        self.assertIn("PRL006", ws.codes())
        # 집계가 없는 규칙의 $labels는 통과한다(ScrapeDown).
        self.assertNotIn("PRL006", Workspace(self).codes())

    def test_prl007_closed_by_labels(self) -> None:
        ws = Workspace(self).edit(RULES, "max by (code) (demo_secret_unreadable", "max by (code, route) (demo_secret_unreadable")
        self.assertIn("PRL007", ws.codes())
        ws.edit(CONFIG, "version = 1", 'version = 1\nby_labels = ["route"]')
        self.assertNotIn("PRL007", ws.codes())

    def test_prl008_jobs(self) -> None:
        self.assertIn("PRL008", Workspace(self).edit(RULES, 'up{job="kor-travel-demo-api"}', 'up{job="kor-travel-other"}').codes())
        self.assertIn("PRL008", Workspace(self).edit(RULES, 'up{job="kor-travel-demo-api"}', "up").codes())
        ws = Workspace(self).edit(RULES, 'demo_secret_unreadable{job="kor-travel-demo-api"}', 'demo_secret_unreadable{job=~"kor-travel-demo-.*"}')
        self.assertNotIn("PRL008", ws.codes())
        ws = Workspace(self).edit(RULES, 'demo_secret_unreadable{job="kor-travel-demo-api"}', 'demo_secret_unreadable{job=~"nope-.*"}')
        self.assertIn("PRL008", ws.codes())

    def test_prl008_matcher_forms_cannot_slip_through(self) -> None:
        up = 'up{job="kor-travel-demo-api"}'
        # 모든 따옴표 꼴을 읽는다: 맞는 값은 통과하고 틀린 값은 어떤 꼴이든 실패한다.
        for good in ("up{job='kor-travel-demo-api'}", "up{job=`kor-travel-demo-api`}"):
            self.assertNotIn("PRL008", Workspace(self).edit(RULES, up, good).codes(), good)
        for bad in ("up{job='kor-travel-other'}", "up{job=`kor-travel-other`}",
                    "up{job=~'nope-.*'}", 'up{job=~`nope-.*`}'):
            self.assertIn("PRL008", Workspace(self).edit(RULES, up, bad).codes(), bad)
        # 부정 선택자는 조용히 통과하지 않는다. `up`은 양 선택자로 job을 골라야 한다.
        for negated in ('up{job!="kor-travel-other"}', "up{job!~'x.*'}",
                        'up{job!="x",host="odroid"}'):
            ws = Workspace(self).edit(RULES, up, negated)
            self.assertIn("PRL008", ws.codes(), negated)
            self.assertTrue(any("up" in line or "부정" in line for line in ws.problems()))
        # 부정 선택자가 다른 지표에 붙어도 같다.
        ws = Workspace(self).edit(RULES, 'demo_secret_unreadable{job="kor-travel-demo-api"}',
                                  'demo_secret_unreadable{job!="kor-travel-other"}')
        self.assertTrue(any("부정" in line for line in ws.problems()))
        info = LINT.analyze_expr('up{job!="a"} unless up{job=~\'b\'} or up{job=`c`}')
        self.assertEqual(info.job_matchers, [("!=", "a"), ("=~", "b"), ("=", "c")])

    def test_prl006_ignoring_labels_do_not_survive(self) -> None:
        ws = Workspace(self).edit(RULES, "max by (code) (demo_secret_unreadable{job=\"kor-travel-demo-api\"}) == 1",
                                  "max (demo_secret_unreadable{job=\"kor-travel-demo-api\"}) == ignoring(code) 1")
        self.assertIn("PRL006", ws.codes())
        # by()에 든 라벨은 ignoring()에도 들어 있어도 살아남는다.
        ws = Workspace(self).edit(RULES, "max by (code) (demo_secret_unreadable{job=\"kor-travel-demo-api\"}) == 1",
                                  "max by (code) (demo_secret_unreadable{job=\"kor-travel-demo-api\"}) == ignoring(code) 1")
        self.assertNotIn("PRL006", ws.codes())

    def test_prl006_absent_keeps_only_equality_matcher_labels(self) -> None:
        old = "The API omits the freshness gauges"
        # 동등 matcher 라벨(job)은 남는다.
        ws = Workspace(self).edit(RULES, old, "{{ $labels.job }} omits the freshness gauges")
        self.assertNotIn("PRL006", ws.codes())
        # 선택자에 없는 라벨·정규식 matcher 라벨은 absent가 지운다.
        ws = Workspace(self).edit(RULES, old, "{{ $labels.provider }} omits the freshness gauges")
        self.assertIn("PRL006", ws.codes())
        ws = Workspace(self).edit(RULES, old, "{{ $labels.job }} omits the freshness gauges")
        ws.edit(RULES, 'absent(demo_sync_state_pairs{job="kor-travel-demo-api"})',
                'absent(demo_sync_state_pairs{job=~"kor-travel-demo-api"})')
        self.assertIn("PRL006", ws.codes())
        info = LINT.analyze_expr('absent(m{a="1",b=~"2",c!="3",d!~"4"})')
        self.assertTrue(info.has_absent)
        self.assertEqual(info.absent_labels, {"a"})

    def test_prl009_computed_gauge_needs_keep_firing_and_companion(self) -> None:
        ws = Workspace(self).edit(RULES, "        for: 5m\n        keep_firing_for: 15m\n        labels:\n          severity: warning\n        annotations:\n          summary: \"Demo collection", "        for: 5m\n        labels:\n          severity: warning\n        annotations:\n          summary: \"Demo collection")
        self.assertIn("PRL009", ws.codes())
        ws = Workspace(self).edit(RULES, "absent(demo_sync_state_pairs", "absent(demo_other_pairs")
        self.assertIn("PRL009", ws.codes())

    def test_prl010_counter_first_event_policy_must_be_declared(self) -> None:
        ws = Workspace(self).edit(CONFIG, 'preinitialized_counters = ["demo_provider_schema_drift_total"]', "preinitialized_counters = []")
        self.assertIn("PRL010", ws.codes())
        ws = Workspace(self).edit(CONFIG, 'traffic_counters = ["demo_http_requests_total"]', "traffic_counters = []")
        self.assertIn("PRL010", ws.codes())

    def test_prl011_tests_are_mandatory_and_name_every_rule(self) -> None:
        ws = Workspace(self)
        (ws.dir / TESTS).unlink()
        self.assertIn("PRL011", ws.codes())
        ws = Workspace(self).edit(TESTS, "alertname: KorTravelDemoQueueStuck", "alertname: KorTravelDemoQueueStuckX")
        self.assertIn("PRL011", ws.codes())
        ws = Workspace(self).edit(TESTS, "/etc/prometheus/alerts.yml", "/etc/prometheus/rules.yml")
        self.assertIn("PRL011", ws.codes())

    def test_prl011_empty_exp_alerts_do_not_count_as_a_test(self) -> None:
        fires = ('        exp_alerts:\n          - exp_labels: {severity: warning, job: kor-travel-demo-api}\n'
                 '            exp_annotations:\n              summary: "Demo has not reported sync states"\n'
                 '              description: "The API omits the freshness gauges when its read fails, '
                 'which would silence KorTravelDemoCollectionStalled."\n')
        ws = Workspace(self).edit(TESTS, fires, "        exp_alerts: []\n")
        self.assertIn("PRL011", ws.codes())
        self.assertTrue(any("KorTravelDemoSyncStateUnknown" in p and "exp_alerts" in p for p in ws.problems()))
        # exp_alerts가 아예 없어도 같다. 같은 규칙의 다른 시험에 울림 사례가 있으면 통과한다.
        ws = Workspace(self).edit(TESTS, fires, "")
        self.assertIn("PRL011", ws.codes())
        self.assertNotIn("PRL011", Workspace(self).codes())
        names = ["A"]
        rules = "alerts.yml"
        only_empty = "rule_files:\n  - /etc/prometheus/alerts.yml\ntests:\n  - alert_rule_test:\n      - alertname: A\n        exp_alerts: []\n"
        self.assertEqual([p.code for p in LINT.check_tests(only_empty, names, rules, "t.yml")], ["PRL011"])
        with_alert = only_empty.replace("[]", "[{exp_labels: {severity: warning}}]")
        self.assertEqual(LINT.check_tests(with_alert, names, rules, "t.yml"), [])
        both = only_empty + "      - alertname: A\n        exp_alerts:\n          - exp_labels: {severity: warning}\n"
        self.assertEqual(LINT.check_tests(both, names, rules, "t.yml"), [])

    def test_prl011_unreadable_or_foreign_test_structure_fails_closed(self) -> None:
        ws = Workspace(self).edit(TESTS, "evaluation_interval: 1m", "evaluation_interval: &a 1m")
        self.assertEqual(ws.codes(), ["PRL011"])
        ws = Workspace(self)
        (ws.dir / TESTS).write_text("rule_files:\n  - /etc/prometheus/alerts.yml\n", encoding="utf-8")
        self.assertEqual(ws.codes(), ["PRL011"])

    def test_prl012_dagster_run_failure_rules_are_banned(self) -> None:
        ws = Workspace(self).edit(RULES, "sum(demo_runs{state=\"pending\"})", "sum(dagster_run_failure_total)")
        self.assertIn("PRL012", ws.codes())

    def test_config_errors(self) -> None:
        for body in ('version = 2\nalert_prefix = "A"\njobs = ["j"]', 'version = 1\njobs = ["j"]',
                     'version = 1\nalert_prefix = "A"\njobs = []', 'version = 1\nalert_prefix = "A"\njobs = ["j"]\nextra = 1',
                     'version = 1\nalert_prefix = "A"\njobs = ["j"]\nrules = "../x.yml"'):
            import tomllib

            with self.assertRaises(LINT.ConfigError, msg=body):
                LINT.parse_config(tomllib.loads(body))


class ExprAnalysisTest(unittest.TestCase):
    def test_metrics_exclude_functions_labels_clauses_and_durations(self) -> None:
        info = LINT.analyze_expr(
            '(sum by (a) (rate(foo_total{x="1",y=~"2"}[5m] offset 1h)) / clamp_min(bar, 1e-9)) > on(a) baz or vector(0)')
        names = sorted(name for name, _ in info.metrics)
        self.assertEqual(names, ["bar", "baz", "foo_total"])
        self.assertTrue(info.has_aggregation)
        self.assertEqual(info.clause_labels, {"by": {"a"}, "on": {"a"}})
        self.assertEqual(info.counter_arguments, ["foo_total"])

    def test_selectors_and_job_matchers(self) -> None:
        info = LINT.analyze_expr('up{job="a"} == 0 unless on(host) up{job=~"b.*"} == 0')
        self.assertEqual([(n, bool(s)) for n, s in info.metrics], [("up", True), ("up", True)])
        self.assertEqual(info.job_matchers, [("=", "a"), ("=~", "b.*")])
        self.assertFalse(info.has_aggregation)

    def test_count_over_time_is_not_an_aggregation(self) -> None:
        self.assertFalse(LINT.analyze_expr("count_over_time(m[1h]) > 0").has_aggregation)
        self.assertTrue(LINT.analyze_expr("count by (x) (m) > 0").has_aggregation)

    def test_strings_do_not_leak_identifiers(self) -> None:
        info = LINT.analyze_expr('m{a="not_a_metric (sum by (z)"}')
        self.assertEqual([n for n, _ in info.metrics], ["m"])
        self.assertEqual(info.clause_labels, {})


class YamlSubsetTest(unittest.TestCase):
    def test_reads_the_constructs_rule_files_use(self) -> None:
        text = (
            "# comment\n"
            "groups:\n"
            "  - name: g   # trailing\n"
            "    rules:\n"
            "      - alert: A\n"
            "        expr: |\n"
            "          up == 0\n"
            "\n"
            "            and x\n"
            "        for: 5m\n"
            "        labels: {severity: warning, team: \"a b\"}\n"
            "        annotations:\n"
            "          summary: 'it''s'\n"
            "          description: \"x \\\" y # not a comment\"\n"
            "      - alert: B\n"
            "        expr: >-\n"
            "          a\n"
            "          b\n"
            "        keep_firing_for: 1h\n"
        )
        data = LINT.parse_yaml(text)
        group = data["groups"][0]
        self.assertEqual(group["name"], "g")
        rule_a, rule_b = group["rules"]
        self.assertEqual(rule_a["expr"], "up == 0\n\n  and x\n")
        self.assertEqual(rule_a["labels"], {"severity": "warning", "team": "a b"})
        self.assertEqual(rule_a["annotations"]["summary"], "it's")
        self.assertEqual(rule_a["annotations"]["description"], 'x " y # not a comment')
        self.assertEqual(rule_b["expr"], "a b")
        self.assertEqual(rule_a.key_lines["expr"], 6)
        self.assertEqual(group["rules"].item_lines, [5, 15])

    def test_unreadable_constructs_fail_closed(self) -> None:
        cases = {
            "duplicate": "a: 1\na: 2\n",
            "anchor": "a: &x 1\n",
            "alias": "a: *x\n",
            "tag": "a: !!str 1\n",
            "tab": "a:\n\tb: 1\n",
            "multiline plain": "a: one\n  two\n",
            "multiline quoted": 'a: "one\n  two"\n',
            "unclosed flow": "a: {b: 1\n",
            "colon in plain": "a: b: c\n",
            "documents": "a: 1\n---\nb: 2\n",
            "bad indent": "a:\n  b: 1\n c: 2\n",
        }
        for label, text in cases.items():
            with self.assertRaises(LINT.YamlError, msg=label):
                LINT.parse_yaml(text)

    @unittest.skipUnless(importlib.util.find_spec("yaml"), "PyYAML이 없다")
    def test_matches_pyyaml_on_fixtures(self) -> None:
        import yaml

        def plain(value):
            if isinstance(value, dict):
                return {k: plain(v) for k, v in value.items()}
            if isinstance(value, list):
                return [plain(v) for v in value]
            return value

        for path in sorted((ROOT / "tests/fixtures/prometheus").rglob("*.yml")):
            text = path.read_text(encoding="utf-8")
            ours = plain(LINT.parse_yaml(text))
            theirs = yaml.safe_load(text)
            self.assertEqual(_stringify(ours), _stringify(theirs), path.name)


def _stringify(value):
    if isinstance(value, dict):
        return {str(k): _stringify(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_stringify(v) for v in value]
    if value is None:
        return None
    return str(value)


class WorkflowWiringTest(unittest.TestCase):
    def test_promtool_image_matches_the_python_helper_and_the_workflow(self) -> None:
        helper = (ROOT / "packages/py/kor-travel-common/src/kortravelcommon/testing/prometheus.py").read_text(encoding="utf-8")
        workflow = (ROOT / ".github/workflows/prometheus-rules-check.yml").read_text(encoding="utf-8")
        from_helper = re.search(r'PROMTOOL_IMAGE\s*(?::\s*Final\s*)?=\s*"([^"]+)"', helper)
        from_workflow = re.search(r"promtool-image:\s*\n(?:\s+.*\n)*?\s+default:\s*\"?([^\"\n]+)\"?", workflow)
        self.assertIsNotNone(from_helper)
        self.assertIsNotNone(from_workflow)
        self.assertEqual(from_helper.group(1), from_workflow.group(1).strip())
        self.assertRegex(from_helper.group(1), r"^prom/prometheus:v\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
