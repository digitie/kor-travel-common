# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-map@b4489a1d7 scripts/dagster_run_completion_gate.py
# Derived-From: kor-travel-map@b4489a1d7 packages/kor-travel-map-dagster/src/kortravelmap/dagster/run_heartbeat.py (heartbeat_probe_job)
# 원천 경로를 정확히 보존하는 출처 주석은 한 줄 길이 예외다.
# ruff: noqa: E501
# Modified: 2026-12-17 — Map 고정 location·env 이름·탐침 job을 인자로 받고 탐침 job factory를 합쳤다.
"""배포된 Dagster 세대가 **run을 완주시키는지** 실측하는 게이트와 그 탐침 job.

컨테이너 healthy와 "실행 가능"은 다른 사실이다. 2026-09-11 Map prod는 run 이력이 전부 실패였는데
컨테이너는 계속 healthy였다(``dagster.yaml``이 로컬 쓰기 두 자리를 선언하지 않아 봉인된
``DAGSTER_HOME`` 아래에 쓰려 했다). 이 게이트가 그 둘을 가른다. 다섯 축이 각각 독립적으로 빨개진다.

A. 컨테이너 안 live ``$DAGSTER_HOME/dagster.yaml``이 로컬 쓰기 두 자리(``local_artifact_storage``·
   ``compute_logs``)를 상태 경로 아래로 선언하고, postgres storage·autocreate 끔·run monitoring·
   runtime 상한·큐 상한을 선언한다.
B. metadata 표(``runs``·``event_logs``·``daemon_heartbeats``)가 실재한다.
C. 필수 daemon(``MONITORING``·``QUEUED_RUN_COORDINATOR``·``SCHEDULER``·``SENSOR``) heartbeat가 신선하다.
   개수가 아니라 이름을 센다 — 회수 daemon만 죽은 세계에서 개수 하한은 초록이었다.
D. 이 호출이 띄운 새 탐침 run 하나가 ``SUCCESS``에 닿는다. 쌓인 성공 이력이 통과를 사 주지 못한다.
E. 자기 상태의 회수 기준(``STARTING``→start timeout, ``CANCELING``→cancel timeout,
   ``STARTED``→job ``dagster/max_runtime`` 또는 전역 max runtime, ``start_time`` 기준)을 넘긴 run이 없다.

빈 세계(run 0건)가 "위반 없음"으로 초록이 되지 않도록, 게이트가 만든 run을 계보째 뺀 run 수에
하한을 건다. run 수·멈춤 판정은 ``.dagster/repository`` tag로 이 location의 run만 센다.

탐침은 ``heartbeat_probe_job``으로 만든 **일을 하지 않는 job**이어야 한다(resource·run config·
상류 호출·DB 쓰기·pool·retry 없음, in-process). 게이트가 재는 것은 launch → 큐 → launcher → worker →
step → 종결 이벤트라는 경로이고 job 내용이 아니다. 남는 쓰기는 Dagster 자신의 run·event 행과
기본 ``io_manager``가 ``local_artifact_storage`` 아래에 남기는 작은 pickle뿐이며, 그 로컬 쓰기 축을
실측하는 것이 의도다.

실행 위치는 metadata DSN과 GraphQL endpoint가 있는 webserver 컨테이너다::

    docker exec -i "$C" python -I -m kortravelcommon.dagster_run_completion \\
        --location kortravelmap.dagster.definitions --probe-job map_run_heartbeat \\
        --gate-tag kor_travel_map.gate_kind --dsn-env KOR_TRAVEL_MAP_DAGSTER_PG_URL \\
        --port-env KOR_TRAVEL_MAP_DAGSTER_PORT --json

exit code: 0 통과 · 1 판정 실패 · 2 env/config 부재 · 3 관측 불가(GraphQL·location·탐침 job)
"""

from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

#: 살아 있어야 하는 daemon 종류. ASSET·BACKFILL·FRESHNESS는 없어도 정기 적재가 돈다.
REQUIRED_DAEMON_TYPES: tuple[str, ...] = (
    "MONITORING",
    "QUEUED_RUN_COORDINATOR",
    "SCHEDULER",
    "SENSOR",
)
#: 멈춤 판정의 여유. 회수는 poll 간격만큼 늦게 일어난다.
STUCK_GRACE_SECONDS = 600
#: Dagster가 모든 run에 생성 시점에 다는 repository tag(``<repository>@<location>``).
REPOSITORY_TAG = ".dagster/repository"
DEFAULT_STATE_ROOT = "/opt/dagster/state"
_PROBE_MAX_RUNTIME_SECONDS = 300
_TAG = re.compile(r"[A-Za-z0-9_./-]{1,200}")


# --- 탐침 job ---------------------------------------------------------------


def heartbeat_probe_job(name: str, *, tags: Mapping[str, str] | None = None) -> Any:
    """아무것도 읽거나 쓰지 않고 run id만 출력하는 in-process 탐침 job(``[dagster]``).

    ``tags``는 앱의 범위 tag(``dagster/priority`` 등)다. ``dagster/max_runtime``은 300초로 고정한다
    — 수 초면 끝나는 run이 5분을 넘기면 그것 자체가 고장이고 run monitoring이 그 상한으로 슬롯을
    돌려준다. schedule을 두지 않는다(게이트가 필요할 때만 띄운다).
    """
    from dagster import MAX_RUNTIME_SECONDS_TAG, in_process_executor, job, op

    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,127}", name):
        raise ValueError("탐침 job 이름이 올바르지 않습니다.")
    merged = dict(tags or {})
    if MAX_RUNTIME_SECONDS_TAG in merged:
        raise ValueError("탐침 run 상한은 고정이다.")
    merged[MAX_RUNTIME_SECONDS_TAG] = str(_PROBE_MAX_RUNTIME_SECONDS)

    @op(
        name=f"{name}_emit",
        description="아무것도 읽거나 쓰지 않고 run id만 출력한다 — run 실행 경로 탐침.",
    )
    def emit(context) -> dict[str, str]:
        context.log.info("run heartbeat: run_id=%s", context.run_id)
        return {"run_id": context.run_id}

    @job(
        name=name,
        executor_def=in_process_executor,
        tags=merged,
        description=(
            "run 완주 게이트 탐침. resource·run config·상류 호출·DB 쓰기 없이 수 초 안에 끝나며 "
            "launch부터 종결 이벤트까지 run 실행 경로만 지난다. schedule이 없다."
        ),
    )
    def probe() -> None:
        emit()

    return probe


# --- 판정(순수) --------------------------------------------------------------


class GateUnobservable(RuntimeError):
    """관측 자체가 불가능하다 — 판정 실패와 섞지 않는다."""


class GateEnvironmentMissing(RuntimeError):
    """판정에 필요한 env/config가 없다."""


@dataclass(frozen=True)
class Check:
    name: str
    observed: str | None
    expected: str
    detail: str | None = None

    @property
    def ok(self) -> bool:
        return self.observed == self.expected


@dataclass
class Gate:
    checks: list[Check] = field(default_factory=list)

    def require(self, name: str, observed: object, expected: object, detail: object = None) -> None:
        self.checks.append(
            Check(
                name=name,
                observed=None if observed is None else str(observed),
                expected=str(expected),
                detail=None if detail is None else str(detail),
            )
        )

    @property
    def failed(self) -> list[Check]:
        return [check for check in self.checks if not check.ok]


@dataclass(frozen=True)
class ReclaimBounds:
    """Dagster가 상태별로 run을 회수하는 기준(초). 0 이하는 상한 없음이다.

    한 값으로 재면 launcher가 죽어 STARTING에 갇힌 run이 max runtime(6시간) 동안 초록이다.
    """

    max_runtime: int
    start_timeout: int
    cancel_timeout: int


def run_bound_seconds(tag_value: object, global_bound: float) -> float:
    """run이 실제로 받는 runtime 회수 상한. job tag ``dagster/max_runtime`` → 전역값 순서다.

    tag가 숫자가 아니거나 0 이하면 전역값, 전역값이 0 이하면 상한 없음(``inf``)이다.
    """
    fallback = float(global_bound) if global_bound > 0 else float("inf")
    if tag_value is None:
        return fallback
    try:
        parsed = float(str(tag_value))
    except ValueError:
        return fallback
    return parsed if parsed > 0 and parsed != float("inf") else fallback


def exceeds_reclaim_bound(
    status: str,
    since_start: float | None,
    since_transition: float | None,
    max_runtime_tag: object,
    bounds: ReclaimBounds,
    *,
    grace: float = STUCK_GRACE_SECONDS,
) -> bool:
    """run이 자기 상태의 회수 기준을 넘겼는가.

    ``STARTING``·``CANCELING``은 마지막 상태 전이부터, ``STARTED``는 ``start_time``부터 잰다
    (``create_timestamp``로 재면 큐 대기가 섞여 밀린 큐에서 거짓 red가 난다).
    """
    start = float(since_start or 0.0)
    transition = float(since_transition or 0.0)
    if status == "STARTING":
        bound = float(bounds.start_timeout) if bounds.start_timeout > 0 else float("inf")
        return transition > bound + grace
    if status == "CANCELING":
        bound = float(bounds.cancel_timeout) if bounds.cancel_timeout > 0 else float("inf")
        return transition > bound + grace
    return start > run_bound_seconds(max_runtime_tag, bounds.max_runtime) + grace


def _under(value: object, root: str) -> bool:
    if not isinstance(value, str) or not value.startswith("/"):
        return False
    return posixpath.normpath(value).startswith(f"{posixpath.normpath(root)}/")


def _base_dir(config: Mapping[str, Any], key: str) -> Any:
    section = config.get(key)
    if not isinstance(section, Mapping):
        return None
    inner = section.get("config")
    return inner.get("base_dir") if isinstance(inner, Mapping) else None


def _positive_int(value: object) -> int:
    return value if type(value) is int and value > 0 else 0


def check_live_config(
    gate: Gate, config: Mapping[str, Any], *, state_root: str = DEFAULT_STATE_ROOT
) -> ReclaimBounds:
    """A축. 판정 이름은 리터럴이다(루프로 만들면 판정을 지워도 정적 검사가 초록이 된다)."""
    artifacts = _base_dir(config, "local_artifact_storage")
    gate.require(
        "live-config/local_artifact_storage",
        "under-state-root" if _under(artifacts, state_root) else "elsewhere",
        "under-state-root",
        detail=artifacts,
    )
    logs = _base_dir(config, "compute_logs")
    gate.require(
        "live-config/compute_logs",
        "under-state-root" if _under(logs, state_root) else "elsewhere",
        "under-state-root",
        detail=logs,
    )
    storage = config.get("storage")
    postgres = storage.get("postgres") if isinstance(storage, Mapping) else None
    gate.require(
        "live-config/storage-is-postgres",
        "postgres" if isinstance(postgres, Mapping) else "not-postgres",
        "postgres",
    )
    gate.require(
        "live-config/no-autocreate",
        (postgres or {}).get("should_autocreate_tables"),
        False,
    )
    monitoring = config.get("run_monitoring")
    monitoring = monitoring if isinstance(monitoring, Mapping) else {}
    gate.require("live-config/run-monitoring", monitoring.get("enabled"), True)
    runtime_cap = monitoring.get("max_runtime_seconds")
    gate.require(
        "live-config/run-timeout-bounded",
        "bounded" if type(runtime_cap) is int and runtime_cap >= 1 else "unbounded",
        "bounded",
        detail=runtime_cap,
    )
    concurrency = config.get("concurrency")
    runs = concurrency.get("runs") if isinstance(concurrency, Mapping) else None
    queue_cap = runs.get("max_concurrent_runs") if isinstance(runs, Mapping) else None
    gate.require(
        "live-config/queue-cap-declared",
        "declared" if type(queue_cap) is int and queue_cap >= 1 else "inherited",
        "declared",
        detail=queue_cap,
    )
    return ReclaimBounds(
        max_runtime=_positive_int(runtime_cap),
        start_timeout=_positive_int(monitoring.get("start_timeout_seconds")),
        cancel_timeout=_positive_int(monitoring.get("cancel_timeout_seconds")),
    )


def check_daemons(
    gate: Gate,
    fresh_types: Iterable[str],
    *,
    required: Sequence[str] = REQUIRED_DAEMON_TYPES,
) -> None:
    """C축. 필수 종류만 판정한다 — 한 번 떴다 꺼진 daemon의 낡은 heartbeat 행은 영구 잔류한다."""
    fresh = set(fresh_types)
    wanted = set(required)
    missing = sorted(wanted - fresh)
    gate.require(
        "floor/heartbeat-types",
        "all-required-fresh" if not missing else f"missing:{','.join(missing)}",
        "all-required-fresh",
        detail=sorted(wanted),
    )
    gate.require(
        "daemon/heartbeats-fresh",
        f"{len(wanted & fresh)}/{len(wanted)}",
        f"{len(wanted)}/{len(wanted)}",
        detail=missing,
    )


# --- 관측 ------------------------------------------------------------------

_REPOSITORY = """
query($selector: RepositorySelector!) {
  repositoryOrError(repositorySelector: $selector) {
    __typename
    ... on Repository { name location { name } pipelines { name } }
    ... on RepositoryNotFoundError { message }
    ... on PythonError { message }
  }
}
"""

_LAUNCH = """
mutation($params: ExecutionParams!) {
  launchPipelineExecution(executionParams: $params) {
    __typename
    ... on LaunchRunSuccess { run { runId } }
    ... on PythonError { message }
  }
}
"""


@dataclass(frozen=True)
class GateTarget:
    """게이트가 재는 앱 하나."""

    location: str
    probe_job: str
    gate_tag: str
    repository: str = "__repository__"
    state_root: str = DEFAULT_STATE_ROOT
    required_daemons: tuple[str, ...] = REQUIRED_DAEMON_TYPES

    def __post_init__(self) -> None:
        for value, what in (
            (self.location, "location"),
            (self.probe_job, "probe_job"),
            (self.repository, "repository"),
        ):
            if not isinstance(value, str) or not value.strip() or value != value.strip():
                raise ValueError(f"{what}이 필요합니다.")
        if not isinstance(self.gate_tag, str) or not _TAG.fullmatch(self.gate_tag) or (
            self.gate_tag.startswith(("dagster/", ".dagster/"))
        ):
            raise ValueError("gate_tag는 앱 소유 tag key여야 합니다.")
        if not self.state_root.startswith("/") or posixpath.normpath(self.state_root) == "/":
            raise ValueError("state_root는 루트가 아닌 절대 경로여야 합니다.")
        if not self.required_daemons:
            raise ValueError("필수 daemon이 비어 있습니다.")

    @property
    def repository_tag_value(self) -> str:
        return f"{self.repository}@{self.location}"


def _graphql(endpoint: str, query: str, variables: dict[str, Any] | None = None) -> Any:
    payload = json.dumps({"query": query, "variables": variables or {}}).encode("utf-8")
    request = urllib.request.Request(
        endpoint, data=payload, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            document = json.loads(response.read(16 * 1024 * 1024).decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise GateUnobservable(f"GraphQL 도달 실패: {type(exc).__name__}") from exc
    if not isinstance(document, dict) or document.get("errors") or "data" not in document:
        raise GateUnobservable("GraphQL 오류 응답")
    return document["data"]


def _selector_for(endpoint: str, target: GateTarget) -> dict[str, str]:
    selector = {
        "repositoryName": target.repository,
        "repositoryLocationName": target.location,
    }
    data = _graphql(endpoint, _REPOSITORY, {"selector": selector})["repositoryOrError"]
    if data.get("__typename") != "Repository":
        raise GateUnobservable(f"code location을 읽지 못했습니다: {data.get('__typename')}")
    names = {pipeline["name"] for pipeline in data["pipelines"]}
    if target.probe_job not in names:
        raise GateUnobservable(f"배포된 code location에 job이 없습니다: {target.probe_job}")
    return {**selector, "jobName": target.probe_job}


def _launch_probe(endpoint: str, selector: dict[str, str], target: GateTarget) -> str:
    params = {
        "selector": selector,
        "mode": "default",
        "executionMetadata": {
            "tags": [
                {"key": target.gate_tag, "value": "dagster_run_completion"},
                {"key": f"{target.gate_tag}_nonce", "value": uuid.uuid4().hex},
            ]
        },
    }
    result = _graphql(endpoint, _LAUNCH, {"params": params})["launchPipelineExecution"]
    if result.get("__typename") != "LaunchRunSuccess":
        raise GateUnobservable(f"탐침 run을 띄우지 못했습니다: {result.get('__typename')}")
    return str(result["run"]["runId"])


def _live_config(dagster_home: str) -> dict[str, Any]:
    import yaml

    path = posixpath.join(dagster_home, "dagster.yaml")
    try:
        with open(path, encoding="utf-8") as handle:
            document = yaml.safe_load(handle.read())
    except (OSError, yaml.YAMLError) as exc:
        raise GateEnvironmentMissing(f"live config를 읽지 못했습니다: {path}") from exc
    if not isinstance(document, dict):
        raise GateEnvironmentMissing(f"live config가 매핑이 아닙니다: {path}")
    return document


def _require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise GateEnvironmentMissing(f"{name}이 없습니다")
    return value


def run_gate(
    target: GateTarget,
    *,
    dsn: str,
    endpoint: str,
    config: Mapping[str, Any],
    timeout_seconds: float = 600,
    poll_seconds: float = 5,
    heartbeat_tolerance_seconds: int = 1800,
) -> tuple[Gate, dict[str, Any], dict[str, Any]]:
    """다섯 축을 판정한다. 관측 불가는 ``GateUnobservable``이다. (gate, population, probe)."""
    from sqlalchemy import create_engine, text

    gate = Gate()
    bounds = check_live_config(gate, config, state_root=target.state_root)
    population: dict[str, Any] = {
        "kind": "dagster-run-completion",
        "location": target.location,
        "probe_job": target.probe_job,
        "run_timeout_seconds": bounds.max_runtime,
        "start_timeout_seconds": bounds.start_timeout,
    }
    probe: dict[str, Any] = {}
    scope = {"repository_key": REPOSITORY_TAG, "repository_value": target.repository_tag_value}
    engine = create_engine(dsn, pool_size=1, max_overflow=0)
    try:
        with engine.connect() as connection:
            for check_name, table in (
                ("metadata-table/runs", "runs"),
                ("metadata-table/event_logs", "event_logs"),
                ("metadata-table/daemon_heartbeats", "daemon_heartbeats"),
            ):
                exists = connection.execute(
                    text("SELECT to_regclass(:name) IS NOT NULL"), {"name": f"public.{table}"}
                ).scalar()
                gate.require(check_name, bool(exists), True)

        selector = _selector_for(endpoint, target)
        run_id = _launch_probe(endpoint, selector, target)
        probe = {"run_id": run_id, "selector": selector}

        started = time.monotonic()
        status = None
        while time.monotonic() - started < timeout_seconds:
            with engine.connect() as connection:
                status = connection.execute(
                    text("SELECT status FROM runs WHERE run_id = :run_id"), {"run_id": run_id}
                ).scalar()
            if status in {"SUCCESS", "FAILURE", "CANCELED"}:
                break
            time.sleep(poll_seconds)
        probe["waited_seconds"] = round(time.monotonic() - started)
        probe["status"] = status

        # 판정은 단일 read-only snapshot에서 한다.
        with engine.connect() as connection, connection.begin():
            connection.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
            gate.require("probe/reaches-success", status, "SUCCESS")
            # 게이트가 만든 run은 계보째 뺀다 — 빼지 않으면 방금 만든 run이 하한을 채운다.
            other_runs = connection.execute(
                text(
                    "SELECT count(*) FROM runs r WHERE NOT EXISTS ("
                    "  SELECT 1 FROM run_tags t"
                    "  WHERE t.run_id = r.run_id AND t.key = :gate_key"
                    ") AND EXISTS ("
                    "  SELECT 1 FROM run_tags t"
                    "  WHERE t.run_id = r.run_id AND t.key = :repository_key"
                    "    AND t.value = :repository_value"
                    ")"
                ),
                {"gate_key": target.gate_tag, **scope},
            ).scalar()
            population["runs_observed_excluding_gate"] = int(other_runs or 0)
            gate.require(
                "floor/runs-observed",
                "non-empty" if int(other_runs or 0) >= 1 else "empty",
                "non-empty",
                detail=other_runs,
            )
            in_progress = connection.execute(
                text(
                    "SELECT r.run_id, r.status, "
                    "EXTRACT(EPOCH FROM (now() - COALESCE("
                    "  to_timestamp(r.start_time), r.update_timestamp, r.create_timestamp))), "
                    "EXTRACT(EPOCH FROM (now() - COALESCE(r.update_timestamp, r.create_timestamp))), "
                    "(SELECT t.value FROM run_tags t "
                    " WHERE t.run_id = r.run_id AND t.key = 'dagster/max_runtime') "
                    "FROM runs r "
                    "WHERE r.status IN ('STARTING', 'STARTED', 'CANCELING') "
                    "AND EXISTS (SELECT 1 FROM run_tags t "
                    " WHERE t.run_id = r.run_id AND t.key = :repository_key"
                    "   AND t.value = :repository_value)"
                ),
                scope,
            ).all()
            stuck = [
                f"{row[0]}({row[1]})"
                for row in in_progress
                if exceeds_reclaim_bound(str(row[1]), row[2], row[3], row[4], bounds)
            ]
            population["in_progress_runs"] = len(in_progress)
            gate.require("stuck/in-progress-past-bound", len(stuck), 0, detail=stuck[:5])
            beats = connection.execute(
                text(
                    "SELECT daemon_type, "
                    "max(timestamp) > now() - make_interval(secs => :tolerance) "
                    "FROM daemon_heartbeats GROUP BY daemon_type"
                ),
                {"tolerance": heartbeat_tolerance_seconds},
            ).all()
            fresh = {str(row[0]) for row in beats if bool(row[1])}
            observed = {str(row[0]) for row in beats}
            population["daemon_types_observed"] = sorted(observed)
            population["daemon_types_stale"] = sorted(observed - fresh)
            check_daemons(gate, fresh, required=target.required_daemons)
    finally:
        engine.dispose()
    return gate, population, probe


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Dagster run 완주 게이트")
    parser.add_argument("--location", required=True)
    parser.add_argument("--probe-job", required=True)
    parser.add_argument("--gate-tag", required=True)
    parser.add_argument("--repository", default="__repository__")
    parser.add_argument("--state-root", default=DEFAULT_STATE_ROOT)
    parser.add_argument("--dsn-env", required=True, help="metadata DB DSN을 담은 env 이름")
    parser.add_argument("--port-env", required=True, help="loopback GraphQL 포트를 담은 env 이름")
    parser.add_argument("--timeout-seconds", type=int, default=600)
    parser.add_argument("--poll-seconds", type=int, default=5)
    parser.add_argument("--heartbeat-tolerance-seconds", type=int, default=1800)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        target = GateTarget(
            location=args.location, probe_job=args.probe_job, gate_tag=args.gate_tag,
            repository=args.repository, state_root=args.state_root,
        )
        if args.timeout_seconds <= 0 or args.poll_seconds <= 0 or args.heartbeat_tolerance_seconds <= 0:
            raise GateEnvironmentMissing("시간 인자는 양수여야 합니다")
        dsn = _require_env(args.dsn_env)
        port = _require_env(args.port_env)
        if not port.isdecimal() or not 0 < int(port) < 65536:
            raise GateEnvironmentMissing(f"{args.port_env}이 포트가 아닙니다")
        config = _live_config(_require_env("DAGSTER_HOME"))
    except (GateEnvironmentMissing, ValueError) as exc:
        print(f"!! {exc}", file=sys.stderr)
        return 2

    try:
        gate, population, probe = run_gate(
            target, dsn=dsn, endpoint=f"http://127.0.0.1:{int(port)}/graphql", config=config,
            timeout_seconds=args.timeout_seconds, poll_seconds=args.poll_seconds,
            heartbeat_tolerance_seconds=args.heartbeat_tolerance_seconds,
        )
    except GateUnobservable as exc:
        print(f"!! 관측 불가: {exc}", file=sys.stderr)
        return 3

    failed = gate.failed
    if args.json:
        json.dump(
            {
                "checks": [
                    {
                        "name": check.name,
                        "observed": check.observed,
                        "expected": check.expected,
                        "detail": check.detail,
                        "ok": check.ok,
                    }
                    for check in gate.checks
                ],
                "counts": {"total": len(gate.checks), "failed": len(failed)},
                "population": population,
                "probe": probe,
                "result": "failed" if failed else "passed",
                "version": 1,
            },
            sys.stdout,
            ensure_ascii=False,
            sort_keys=True,
        )
        sys.stdout.write("\n")
    else:
        for check in gate.checks:
            mark = "OK " if check.ok else "!! "
            extra = "" if check.detail is None else f"  ({check.detail})"
            print(f"{mark}{check.name}: observed={check.observed} expected={check.expected}{extra}")
        print(f"{len(gate.checks) - len(failed)}/{len(gate.checks)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
