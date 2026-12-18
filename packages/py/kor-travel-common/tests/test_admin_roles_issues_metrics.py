# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""역할 형식 오류 보고 카운터 도우미(web.admin_roles_issues_metrics)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from prometheus_client import CollectorRegistry, generate_latest

from kortravelcommon.admin_roles import ADMIN_ROLES_ISSUES
from kortravelcommon.web.admin_roles_issues import make_admin_roles_issue_router
from kortravelcommon.web.admin_roles_issues_metrics import admin_roles_issue_counters


def _text(registry: CollectorRegistry) -> str:
    return generate_latest(registry).decode()


def test_zero_initializes_the_closed_children_and_dropped() -> None:
    registry = CollectorRegistry()
    admin_roles_issue_counters("kt_zero", registry=registry)
    text = _text(registry)
    for issue in ADMIN_ROLES_ISSUES:
        assert f'kt_zero_admin_roles_issues_total{{issue="{issue}"}} 0.0' in text
    assert "kt_zero_admin_roles_issue_reports_dropped_total 0.0" in text


def test_report_counts_only_known_issues_and_dropped_ignores_non_positive() -> None:
    registry = CollectorRegistry()
    counters = admin_roles_issue_counters("kt_count", registry=registry)
    counters.report(["missing", "missing", "future-kind", "constructor"])
    counters.dropped(3)
    counters.dropped(0)
    counters.dropped(-2)
    text = _text(registry)
    assert 'kt_count_admin_roles_issues_total{issue="missing"} 2.0' in text
    assert "future-kind" not in text and "constructor" not in text
    assert "kt_count_admin_roles_issue_reports_dropped_total 3.0" in text


def test_creation_is_idempotent_per_registry_and_prefix() -> None:
    first, second = CollectorRegistry(), CollectorRegistry()
    a = admin_roles_issue_counters("kt_idem", registry=first)
    assert admin_roles_issue_counters("kt_idem", registry=first) is a
    assert admin_roles_issue_counters("kt_idem", registry=second) is not a
    assert admin_roles_issue_counters("kt_idem_other", registry=first) is not a
    a.report(["missing"])
    admin_roles_issue_counters("kt_idem", registry=first).report(["missing"])
    assert 'kt_idem_admin_roles_issues_total{issue="missing"} 2.0' in _text(first)


@pytest.mark.parametrize("prefix", ["", "Bad", "1abc", "a-b", "a b", "a.b", "a\n", "경로", None, 5])
def test_prefix_is_validated(prefix: object) -> None:
    with pytest.raises(ValueError):
        admin_roles_issue_counters(prefix, registry=CollectorRegistry())  # type: ignore[arg-type]


def test_router_callbacks_feed_the_counters_end_to_end() -> None:
    registry = CollectorRegistry()
    counters = admin_roles_issue_counters("kt_e2e", registry=registry)
    app = FastAPI()
    app.include_router(
        make_admin_roles_issue_router(
            path="/r", operation_id="r", subject_guard=lambda: "u1",
            allowed_origins=lambda: ["https://web.example.com"],
            on_report=counters.report, on_dropped=counters.dropped,
        )
    )
    client = TestClient(app)
    headers = {"origin": "https://web.example.com", "content-type": "text/plain"}
    assert client.post("/r", content=b'{"issues":["unknown-role","future-kind"]}', headers=headers).status_code == 204
    text = _text(registry)
    assert 'kt_e2e_admin_roles_issues_total{issue="unknown-role"} 1.0' in text
    assert "kt_e2e_admin_roles_issue_reports_dropped_total 1.0" in text


def test_multiprocess_mode_exports_zero_children_before_any_report(tmp_path: Path) -> None:
    script = (
        "from prometheus_client import CollectorRegistry, generate_latest\n"
        "from prometheus_client.multiprocess import MultiProcessCollector\n"
        "from kortravelcommon.web.admin_roles_issues_metrics import admin_roles_issue_counters\n"
        "c = admin_roles_issue_counters('kt_mp', registry=CollectorRegistry())\n"
        "c.report(['missing'])\n"
        "reg = CollectorRegistry(); MultiProcessCollector(reg)\n"
        "print(generate_latest(reg).decode())\n"
    )
    src = Path(__file__).resolve().parents[1] / "src"
    env = {**os.environ, "PROMETHEUS_MULTIPROC_DIR": str(tmp_path), "PYTHONPATH": str(src)}
    result = subprocess.run(
        [sys.executable, "-c", script], env=env, capture_output=True, text=True, check=True
    )
    text = result.stdout
    assert 'kt_mp_admin_roles_issues_total{issue="missing"} 1.0' in text
    for issue in ADMIN_ROLES_ISSUES[1:]:
        assert f'kt_mp_admin_roles_issues_total{{issue="{issue}"}} 0.0' in text
    assert "kt_mp_admin_roles_issue_reports_dropped_total 0.0" in text
