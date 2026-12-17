# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""run 완주 게이트의 순수 판정과 탐침 job의 성질."""

import json

import pytest
from dagster import DagsterInstance

from kortravelcommon import dagster_run_completion as gate_module
from kortravelcommon.dagster_probe_job import heartbeat_probe_job
from kortravelcommon.dagster_run_completion import (
    Gate,
    GateTarget,
    ReclaimBounds,
    check_daemons,
    check_live_config,
    exceeds_reclaim_bound,
    run_bound_seconds,
)

GOOD_CONFIG = {
    "local_artifact_storage": {"config": {"base_dir": "/opt/dagster/state/artifacts"}},
    "compute_logs": {"config": {"base_dir": "/opt/dagster/state/compute_logs"}},
    "storage": {"postgres": {"should_autocreate_tables": False}},
    "run_monitoring": {
        "enabled": True,
        "max_runtime_seconds": 21600,
        "start_timeout_seconds": 300,
        "cancel_timeout_seconds": 300,
    },
    "concurrency": {"runs": {"max_concurrent_runs": 10}},
}


def test_good_live_config_is_green_and_returns_bounds() -> None:
    gate = Gate()
    bounds = check_live_config(gate, GOOD_CONFIG)
    assert gate.failed == []
    assert bounds == ReclaimBounds(21600, 300, 300)


def test_sealed_home_incident_is_red() -> None:
    # 2026-09-11: 로컬 쓰기 두 자리를 선언하지 않아 봉인된 DAGSTER_HOME 아래로 썼다.
    dropped = {"local_artifact_storage", "compute_logs"}
    config = {k: v for k, v in GOOD_CONFIG.items() if k not in dropped}
    gate = Gate()
    check_live_config(gate, config)
    assert {check.name for check in gate.failed} == {
        "live-config/local_artifact_storage",
        "live-config/compute_logs",
    }


@pytest.mark.parametrize(
    ("path", "ok"),
    [
        ("/opt/dagster/state/logs", True),
        ("/opt/dagster/state", False),
        ("/opt/dagster/state/../home", False),
        ("/opt/dagster/stateful/x", False),
        ("relative/state", False),
        (7, False),
    ],
)
def test_state_root_containment(path, ok) -> None:
    config = GOOD_CONFIG | {"compute_logs": {"config": {"base_dir": path}}}
    gate = Gate()
    check_live_config(gate, config)
    assert ("live-config/compute_logs" not in {c.name for c in gate.failed}) is ok


def test_unbounded_or_malformed_monitoring_is_red() -> None:
    config = GOOD_CONFIG | {"run_monitoring": "yes", "concurrency": {"runs": []}, "storage": None}
    gate = Gate()
    bounds = check_live_config(gate, config)
    assert {c.name for c in gate.failed} >= {
        "live-config/run-monitoring",
        "live-config/run-timeout-bounded",
        "live-config/queue-cap-declared",
        "live-config/storage-is-postgres",
    }
    assert bounds == ReclaimBounds(0, 0, 0)


def test_run_bound_prefers_job_tag_then_global() -> None:
    assert run_bound_seconds("7200", 21600) == 7200
    assert run_bound_seconds(None, 21600) == 21600
    assert run_bound_seconds("abc", 21600) == 21600
    assert run_bound_seconds("0", 21600) == 21600
    assert run_bound_seconds("inf", 21600) == 21600
    assert run_bound_seconds(None, 0) == float("inf")


def test_reclaim_bound_per_status() -> None:
    bounds = ReclaimBounds(max_runtime=21600, start_timeout=300, cancel_timeout=300)
    # launcher가 죽어 STARTING에 갇힌 run은 start timeout으로 잰다(6시간이 아니라).
    assert exceeds_reclaim_bound("STARTING", 0, 300 + 601, None, bounds)
    assert not exceeds_reclaim_bound("STARTING", 0, 300 + 599, None, bounds)
    assert exceeds_reclaim_bound("CANCELING", 0, 901, None, bounds)
    # STARTED는 job tag 상한으로, start_time부터 잰다.
    assert exceeds_reclaim_bound("STARTED", 7200 + 601, 10, "7200", bounds)
    assert not exceeds_reclaim_bound("STARTED", 7200 + 599, 10**6, "7200", bounds)
    assert not exceeds_reclaim_bound("STARTED", None, None, None, bounds)
    unbounded = ReclaimBounds(0, 0, 0)
    assert not exceeds_reclaim_bound("STARTING", 0, 10**9, None, unbounded)
    assert not exceeds_reclaim_bound("STARTED", 10**9, 0, None, unbounded)


def test_daemons_are_counted_by_name() -> None:
    gate = Gate()
    check_daemons(gate, ["SCHEDULER", "SENSOR", "QUEUED_RUN_COORDINATOR", "ASSET"])
    assert [c.observed for c in gate.failed] == ["missing:MONITORING", "3/4"]
    gate = Gate()
    check_daemons(gate, gate_module.REQUIRED_DAEMON_TYPES)
    assert gate.failed == []


def test_probe_job_does_no_work_and_completes_in_process() -> None:
    probe = heartbeat_probe_job("app_run_heartbeat", tags={"dagster/priority": "0"})
    assert probe.name == "app_run_heartbeat"
    assert probe.tags["dagster/max_runtime"] == "300"
    assert probe.tags["dagster/priority"] == "0"
    # 기본 io_manager 말고는 resource를 요구하지 않는다.
    assert set(probe.required_resource_keys) <= {"io_manager"}
    with DagsterInstance.ephemeral() as instance:
        result = probe.execute_in_process(instance=instance)
    assert result.success
    with pytest.raises(ValueError):
        heartbeat_probe_job("app", tags={"dagster/max_runtime": "60"})
    with pytest.raises(ValueError):
        heartbeat_probe_job("bad name")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"location": ""},
        {"probe_job": " x"},
        {"gate_tag": "dagster/gate"},
        {"gate_tag": "has space"},
        {"state_root": "/"},
        {"state_root": "state"},
        {"required_daemons": ()},
    ],
)
def test_target_rejects_bad_configuration(kwargs) -> None:
    base = {"location": "loc", "probe_job": "probe", "gate_tag": "app.gate_kind"}
    with pytest.raises(ValueError):
        GateTarget(**(base | kwargs))


def test_main_exit_codes_without_environment(monkeypatch, capsys, tmp_path) -> None:
    args = ["--location", "loc", "--probe-job", "probe", "--gate-tag", "app.gate",
            "--dsn-env", "KT_GATE_DSN", "--port-env", "KT_GATE_PORT"]
    monkeypatch.delenv("KT_GATE_DSN", raising=False)
    assert gate_module.main(args) == 2
    monkeypatch.setenv("KT_GATE_DSN", "postgresql://u:" + "secret@db/x")
    monkeypatch.setenv("KT_GATE_PORT", "not-a-port")
    assert gate_module.main(args) == 2
    monkeypatch.setenv("KT_GATE_PORT", "12702")
    monkeypatch.setenv("DAGSTER_HOME", str(tmp_path))
    assert gate_module.main(args) == 2  # dagster.yaml 없음
    (tmp_path / "dagster.yaml").write_text("x: [", encoding="utf-8")
    assert gate_module.main(args) == 2
    assert "secret" not in capsys.readouterr().err


def test_main_unobservable_and_json_report(monkeypatch, capsys, tmp_path) -> None:
    (tmp_path / "dagster.yaml").write_text(json.dumps(GOOD_CONFIG), encoding="utf-8")
    monkeypatch.setenv("KT_GATE_DSN", "postgresql://u@db/x")
    monkeypatch.setenv("KT_GATE_PORT", "12702")
    monkeypatch.setenv("DAGSTER_HOME", str(tmp_path))
    args = ["--location", "loc", "--probe-job", "probe", "--gate-tag", "app.gate",
            "--dsn-env", "KT_GATE_DSN", "--port-env", "KT_GATE_PORT", "--json"]

    def unobservable(*_a, **_k):
        raise gate_module.GateUnobservable("GraphQL 도달 실패: URLError")

    monkeypatch.setattr(gate_module, "run_gate", unobservable)
    assert gate_module.main(args) == 3

    def red(target, **_k):
        gate = Gate()
        gate.require("probe/reaches-success", "FAILURE", "SUCCESS")
        return gate, {"location": target.location}, {"status": "FAILURE"}

    monkeypatch.setattr(gate_module, "run_gate", red)
    capsys.readouterr()
    assert gate_module.main(args) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["result"] == "failed" and report["counts"] == {"total": 1, "failed": 1}


def test_unreachable_database_is_unobservable_not_red() -> None:
    target = GateTarget(location="loc", probe_job="probe", gate_tag="app.gate")
    with pytest.raises(gate_module.GateUnobservable) as caught:
        gate_module.run_gate(
            target, dsn="postgresql+psycopg2://u:" + "secret@127.0.0.1:1/x",
            endpoint="http://127.0.0.1:1/graphql", config=GOOD_CONFIG,
        )
    assert "secret" not in str(caught.value)


def test_probe_module_imports_only_dagster_and_typing() -> None:
    import ast
    import inspect

    from kortravelcommon import dagster_probe_job

    tree = ast.parse(inspect.getsource(dagster_probe_job))
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            roots.add((node.module or "").split(".")[0])
    assert roots <= {"dagster", "collections", "typing", "__future__"}
