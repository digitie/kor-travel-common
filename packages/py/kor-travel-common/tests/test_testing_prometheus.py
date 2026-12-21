# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
import importlib.util
import sys
from pathlib import Path
from unittest import SkipTest

import pytest

pytest.importorskip("prometheus_client")
pytest.importorskip("yaml")

from prometheus_client import (  # noqa: E402
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

from kortravelcommon.prometheus_http import initialize_closed_labels  # noqa: E402
from kortravelcommon.testing import prometheus as kt  # noqa: E402

REPO = Path(__file__).resolve().parents[4]
GOOD = REPO / "tests/fixtures/prometheus/good"
RULES = GOOD / "deploy/prometheus/alerts.yml"
HAS_REPO = RULES.is_file()


def _demo_registry() -> CollectorRegistry:
    registry = CollectorRegistry()
    requests = Counter("demo_http_requests", "r", ("path", "status"), registry=registry)
    requests.labels("/v1/x", "200").inc()
    runs = Gauge("demo_runs", "r", ("state",), registry=registry)
    runs.labels("pending").set(1)
    secret = Gauge("demo_secret_unreadable", "s", ("code",), registry=registry)
    initialize_closed_labels(secret, {"code": ["SECRET_KEY_MISSING", "SECRET_DECRYPT_FAILED"]})
    drift = Counter("demo_provider_schema_drift", "d", ("provider", "dataset"), registry=registry)
    initialize_closed_labels(drift, [("p", "d")])
    for name in ("demo_sync_last_success_age_seconds", "demo_sync_stall_threshold_seconds"):
        Gauge(name, "g", ("provider", "dataset"), registry=registry).labels("p", "d").set(1)
    Gauge("demo_sync_state_pairs", "g", registry=registry).set(1)
    return registry


def _text(registry: CollectorRegistry) -> str:
    return generate_latest(registry).decode()


@pytest.mark.skipif(not HAS_REPO, reason="저장소 fixture가 없다(sdist)")
def test_complete_exposition_passes():
    kt.assert_rules_metrics_exposed(RULES, _text(_demo_registry()))


@pytest.mark.skipif(not HAS_REPO, reason="저장소 fixture가 없다(sdist)")
def test_missing_metric_and_wrong_label_are_reported_together():
    registry = CollectorRegistry()
    requests = Counter("demo_http_requests", "r", ("route", "status"), registry=registry)
    requests.labels("/v1/x", "200").inc()
    with pytest.raises(AssertionError) as raised:
        kt.assert_rules_metrics_exposed(RULES, _text(registry))
    message = str(raised.value)
    assert "demo_runs가 노출에 없다" in message
    assert "라벨 path가 없다" in message
    assert "demo_sync_state_pairs" in message


@pytest.mark.skipif(not HAS_REPO, reason="저장소 fixture가 없다(sdist)")
def test_ignore_skips_other_process_metrics():
    registry = _demo_registry()
    text = _text(registry).replace("demo_runs", "demo_runs_renamed")
    with pytest.raises(AssertionError):
        kt.assert_rules_metrics_exposed(RULES, text)
    kt.assert_rules_metrics_exposed(RULES, text, ignore=["demo_runs"])


def _bucket_rules(tmp_path: Path, literal: str) -> Path:
    path = tmp_path / "alerts.yml"
    path.write_text(
        "groups:\n  - name: g\n    rules:\n      - alert: A\n        expr: |\n"
        f"          sum(rate(demo_wait_seconds_bucket{{le=\"{literal}\"}}[5m]))"
        " / sum(rate(demo_wait_seconds_count[5m])) > 0.01\n"
        "        labels: {severity: warning}\n",
        encoding="utf-8",
    )
    return path


def test_le_literals_must_match_bucket_boundaries_exactly(tmp_path):
    registry = CollectorRegistry()
    Histogram("demo_wait_seconds", "w", buckets=(0.5, 1.0, 10.0), registry=registry)
    text = _text(registry)
    kt.assert_rules_metrics_exposed(_bucket_rules(tmp_path, "1.0"), text)
    kt.assert_rules_metrics_exposed(_bucket_rules(tmp_path, "10.0"), text)
    with pytest.raises(AssertionError, match="le='1'"):
        kt.assert_rules_metrics_exposed(_bucket_rules(tmp_path, "1"), text)
    with pytest.raises(AssertionError, match="le='2.0'"):
        kt.assert_rules_metrics_exposed(_bucket_rules(tmp_path, "2.0"), text)


def test_labelled_histogram_without_children_cannot_verify_le(tmp_path):
    registry = CollectorRegistry()
    histogram = Histogram("demo_wait_seconds", "w", ("surface",), buckets=(1.0,), registry=registry)
    with pytest.raises(AssertionError, match="버킷 샘플이 없어"):
        kt.assert_rules_metrics_exposed(_bucket_rules(tmp_path, "1.0"), _text(registry))
    histogram.labels("public").observe(0.1)
    kt.assert_rules_metrics_exposed(_bucket_rules(tmp_path, "1.0"), _text(registry))


def test_rules_without_selectors_fail_instead_of_passing_vacuously(tmp_path):
    path = tmp_path / "alerts.yml"
    path.write_text("groups: []\n", encoding="utf-8")
    with pytest.raises(AssertionError, match="항진"):
        kt.assert_rules_metrics_exposed(path, "")


def test_counter_preinitialized_detects_missing_and_nonzero_children():
    registry = CollectorRegistry()
    counter = Counter("app_issues", "i", ("issue",), registry=registry)
    initialize_closed_labels(counter, ["a", "b"])
    kt.assert_counter_preinitialized(_text(registry), "app_issues_total", {"issue": ["a", "b"]})
    with pytest.raises(AssertionError, match="issue': 'c'"):
        kt.assert_counter_preinitialized(_text(registry), "app_issues_total", {"issue": ["a", "c"]})
    counter.labels("a").inc()
    with pytest.raises(AssertionError, match="0이 아니다"):
        kt.assert_counter_preinitialized(_text(registry), "app_issues_total", [{"issue": "a"}])
    kt.assert_counter_preinitialized(_text(registry), "app_issues_total", [{"issue": "a"}], expect_zero=False)


def test_exposition_parser_handles_escapes_and_timestamps():
    parsed = kt.parse_exposition(
        '# TYPE x_total counter\nx_total{a="q\\"r",b="2"} 3 1700000000\n# HELP y h\ny 1.5\n')
    assert parsed.samples["x_total"] == [({"a": 'q"r', "b": "2"}, 3.0)]
    assert parsed.samples["y"] == [({}, 1.5)]
    assert parsed.has_family("x_total") and not parsed.has_family("z")
    with pytest.raises(ValueError):
        kt.parse_exposition("not a sample line !\n")


def test_selector_scanner_skips_functions_clauses_numbers_and_strings():
    selectors = kt._scan_selectors(
        'sum by (a) (rate(m_total{x="{y}",z=~"a.*"}[5m] offset 1h)) / clamp_min(n, 1e-9) > on (a) o or vector(0)', "R")
    assert [(s.metric, s.matchers) for s in selectors] == [
        ("m_total", (("x", "=", "{y}"), ("z", "=~", "a.*"))), ("n", ()), ("o", ())]


def test_promtool_helpers_skip_without_docker(monkeypatch):
    monkeypatch.setattr(kt.shutil, "which", lambda name: None)
    with pytest.raises(SkipTest):
        kt.run_promtool_check("alerts.yml")


@pytest.mark.skipif(not HAS_REPO, reason="저장소 fixture가 없다(sdist)")
def test_promtool_runs_the_pinned_image_on_the_fixture():
    # docker·이미지가 없으면 SkipTest(NOT_RUN) — 있으면 운영 이미지로 실제 실행한다.
    kt.assert_promtool_rules(RULES, GOOD / "tests/prometheus/alerts_test.yml")


@pytest.mark.skipif(not HAS_REPO, reason="저장소 fixture가 없다(sdist)")
def test_scanner_agrees_with_the_repo_lint_tool_on_metric_names():
    tool = REPO / "tools/prometheus_rules_lint.py"
    spec = importlib.util.spec_from_file_location("kt_lint_parity", tool)
    lint = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = lint
    spec.loader.exec_module(lint)
    document = lint.parse_yaml(RULES.read_text(encoding="utf-8"))
    ours = {(s.rule, s.metric) for s in kt.rule_selectors(RULES)}
    theirs = {(rule["alert"], name)
              for group in document["groups"] for rule in group["rules"]
              for name, _ in lint.analyze_expr(rule["expr"]).metrics}
    assert ours == theirs


def test_promtool_pair_checks_before_testing_and_propagates_failure(monkeypatch):
    calls = []

    def run(*paths, image, pull):
        calls.append((paths, image, pull))
        return kt.PromtoolResult(int(len(paths) == 2), "", "fixture")

    monkeypatch.setattr(kt, "run_promtool_check", run)
    monkeypatch.setattr(kt, "run_promtool_test", run)
    with pytest.raises(AssertionError, match="fixture"):
        kt.assert_promtool_rules(RULES, "tests.yml", image="pinned", pull=False)
    assert calls == [((RULES,), "pinned", False), ((RULES, "tests.yml"), "pinned", False)]


def test_promtool_pair_stops_on_invalid_rules(monkeypatch):
    monkeypatch.setattr(kt, "run_promtool_test", lambda *a, **kw: pytest.fail("시험 순서 오류"))
    monkeypatch.setattr(kt, "run_promtool_check", lambda *a, **kw: kt.PromtoolResult(1, "", "bad"))
    with pytest.raises(AssertionError, match="bad"):
        kt.assert_promtool_rules(RULES, "tests.yml")


def test_promtool_pair_propagates_missing_tool(monkeypatch):
    monkeypatch.setattr(kt.shutil, "which", lambda _: None)
    with pytest.raises(SkipTest):
        kt.assert_promtool_rules(RULES, "tests.yml")
