# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Dagster code server(proxy) heartbeat probe — 옛 inline healthcheck을 프로세스 안으로.

::

    python -m kortravelcommon.heartbeat run --file /tmp/kt-heartbeat \\
        --probe kortravelcommon.dagster_heartbeat:code_server_probe \\
        -- dagster code-server start -h 127.0.0.1 -p PORT ...

옛 inline probe(Manager ``x-dagster-code-server-probe``, Transport 사본)는 Docker가 30~90초마다 새
Python을 띄워 grpc를 import하고, 상태를 ``/tmp`` 파일로 넘겼다. 같은 판정을 code server 프로세스
안 heartbeat 루프에서 한다 — 상태는 프로세스 메모리에 있고(재시작하면 새 프로세스라 처음부터다 —
옛 incarnation 키와 같은 효과), 부수 임무(고아 run 정리, 자식 장기 실패 때 PID 1 종료)도 이 루프가
한다. 판정 규칙은 옛 probe와 같다.

1. **proxy.** ``DagsterApi`` health ``Check``(4초). 아직 한 번도 healthy가 아니면(초기 로딩) 그냥
   실패한다(세지도 죽이지도 않는다). 한 번 healthy였던 뒤의 실패는 2의 실패로 센다.
2. **자식.** proxy의 ``Check``는 고정 SERVING이라 자식에게 전달되는 ``ListRepositories``를 raw
   bytes로 부른다(4초). 실패는 셋: load error(``SerializableErrorInfo``), 닿지 못함(deadline 아닌
   RPC 오류), 시간 초과. 실패가 이어지는 동안 횟수·첫 실패 시각·닿지 못함/시간 초과 구간의 시작을
   둔다(load error가 끼면 구간을 지운다). 성공 한 번이 모두 지운다. 시계는 ``time.monotonic()``.
   3번 이상 본 뒤 다음이면 PID 1에 SIGTERM(``init: true``의 tini → ``restart: unless-stopped``가
   다시 띄운다): load error 90초, 닿지 못함 구간 90초, 시간 초과 구간 5분(한 번도 healthy가 아니면
   30분) — **run worker가 없을 때만**. 천장: 닿지 못함·시간 초과 구간이 2시간이면 run worker가
   있어도 죽인다. run worker는 argv 한 칸이 ``from multiprocessing.spawn import spawn_main``으로
   시작하는 프로세스다.
3. **고아 run 정리 — 프로세스마다 한 번.** 첫 healthy 뒤 별도 스레드에서, 이
   location(``--location-name``/``-l``, 없으면 ``-m``/``--module-name``, ``--x=값`` 꼴도)의
   STARTED run 중 시작 시각이 PID 1 시작보다 앞선 것을 실패로 만든다(``DefaultRunLauncher``는
   worker 소실을 run monitoring이 못 본다). 실패하면 5분 뒤 다시. dagster는 이 스레드에서만
   import한다.

heartbeat 파일은 1·2가 모두 성공했을 때만 갱신된다 — 옛 probe가 exit 0이던 조건과 같다.
"""

from __future__ import annotations

import logging
import os
import signal
import sys
import threading
import time
from collections.abc import Callable, Sequence

__all__ = ["CodeServerProbe", "code_server_probe", "location_from_argv", "port_from_argv"]

_LOG = logging.getLogger("kortravelcommon.heartbeat")
_RPC_SECONDS = 4.0
_REAP_RETRY_SECONDS = 300.0
_RUN_WORKER = b"from multiprocessing.spawn import spawn_main"


def _flag(argv: Sequence[str], *names: str) -> str | None:
    for index, word in enumerate(argv):
        for name in names:
            if word == name and index + 1 < len(argv):
                return argv[index + 1]
            if word.startswith(name + "="):
                return word[len(name) + 1:]
    return None


def location_from_argv(argv: Sequence[str]) -> str | None:
    """옛 reaper·``runtime_topology.code_server_location_name``과 같은 규칙."""
    return _flag(argv, "--location-name", "-l") or _flag(argv, "-m", "--module-name")


def port_from_argv(argv: Sequence[str]) -> int:
    value = _flag(argv, "-p", "--port")
    if value is None or not value.isdigit() or not 1 <= int(value) <= 65535:
        raise ValueError("code server 명령행에 -p/--port가 없다.")
    return int(value)


def runs_in_flight(proc: str = "/proc") -> bool:
    for pid in os.listdir(proc):
        if not pid.isdigit():
            continue
        try:
            with open(os.path.join(proc, pid, "cmdline"), "rb") as stream:
                if any(arg.startswith(_RUN_WORKER) for arg in stream.read().split(b"\0")):
                    return True
        except OSError:
            pass
    return False


def pid1_started_at() -> float:
    """PID 1(컨테이너) 시작 벽시계 시각 — 옛 reaper의 ``since``와 같은 계산."""
    with open("/proc/1/stat") as stream:
        ticks = int(stream.read().rsplit(")", 1)[1].split()[19])
    with open("/proc/uptime") as stream:
        uptime = float(stream.read().split()[0])
    return time.time() - uptime + ticks / os.sysconf("SC_CLK_TCK")


def _grpc_check(port: int) -> str | None:
    """실패 종류(``None``이면 성공): proxy ``Check`` 다음 자식 ``ListRepositories``."""
    import grpc
    from grpc_health.v1 import health_pb2, health_pb2_grpc

    def kind_of(error: grpc.RpcError) -> str:
        code = error.code()
        return "timeout" if code == grpc.StatusCode.DEADLINE_EXCEEDED else str(code)

    with grpc.insecure_channel(
        f"127.0.0.1:{port}", options=(("grpc.enable_http_proxy", 0),)
    ) as channel:
        try:
            reply = health_pb2_grpc.HealthStub(channel).Check(
                health_pb2.HealthCheckRequest(service="DagsterApi"), timeout=_RPC_SECONDS
            )
        except grpc.RpcError as error:
            return "proxy:" + kind_of(error)
        if reply.status != health_pb2.HealthCheckResponse.SERVING:
            return "proxy:NOT_SERVING"
        try:
            raw = channel.unary_unary("/api.DagsterApi/ListRepositories")(
                b"", timeout=_RPC_SECONDS
            )
        except grpc.RpcError as error:
            return kind_of(error)
        return "load error" if b"SerializableErrorInfo" in raw else None


def reap_orphan_runs(location: str, since: float) -> list[str]:
    """이 location의 STARTED run 중 ``since`` 전에 시작한 것을 실패로 만든다. 실패시킨 run id."""
    from dagster import DagsterInstance
    from dagster._core.storage.dagster_run import DagsterRunStatus, RunsFilter

    failed = []
    with DagsterInstance.get() as instance:
        records = instance.get_run_records(
            filters=RunsFilter(
                statuses=[DagsterRunStatus.STARTED], tags={"dagster/code_location": location}
            )
        )
        for record in records:
            if record.start_time is not None and record.start_time < since:
                instance.report_run_failed(
                    record.dagster_run,
                    "run worker lost: this code server container restarted after the run started",
                )
                failed.append(record.dagster_run.run_id)
    return failed


class CodeServerProbe:
    """heartbeat probe(인자 없음 → bool). 상태는 메모리에 있고 부수 임무를 한다."""

    def __init__(
        self,
        port: int,
        location: str | None,
        *,
        check: Callable[[int], str | None] = _grpc_check,
        in_flight: Callable[[], bool] = runs_in_flight,
        terminate: Callable[[], None] = lambda: os.kill(1, signal.SIGTERM),
        reap: Callable[[str, float], list[str]] = reap_orphan_runs,
        since: Callable[[], float] = pid1_started_at,
        clock: Callable[[], float] = time.monotonic,
        wall: Callable[[], float] = time.time,
    ) -> None:
        self.port = port
        self.location = location
        self._check, self._in_flight, self._terminate = check, in_flight, terminate
        self._reap, self._since, self._clock, self._wall = reap, since, clock, wall
        self.seen_healthy = False
        self.count = 0
        self.first: float | None = None
        self.down: float | None = None
        self.reaped = False
        self._reap_tried: float | None = None
        self._reaper: threading.Thread | None = None

    def __call__(self) -> bool:
        now = self._clock()
        try:
            kind = self._check(self.port)
        except Exception as error:  # grpc 밖 오류도 닿지 못함으로 센다.
            kind = type(error).__name__
        if kind is not None and kind.startswith("proxy:"):
            if not self.seen_healthy:
                return False
            kind = kind[len("proxy:"):]
        if kind is None:
            self.count, self.first, self.down = 0, None, None
            self.seen_healthy = True
            self._maybe_reap()
            return True
        self._record_failure(kind, now)
        return False

    def _record_failure(self, kind: str, now: float) -> None:
        self.count += 1
        if self.first is None:
            self.first = now
        if kind == "load error":
            self.down = None
        elif self.down is None:
            self.down = now
        _LOG.warning("code server child %s x%d", kind, self.count)
        down_for = now - self.down if self.down is not None else 0.0
        if kind == "load error":
            due = now - self.first >= 90
        elif kind == "timeout":
            due = down_for >= (300 if self.seen_healthy else 1800)
        else:
            due = down_for >= 90
        if self.count >= 3 and due and (down_for >= 7200 or not self._in_flight()):
            _LOG.error("code server child %s for too long; terminating PID 1 for a restart", kind)
            self._terminate()

    def _maybe_reap(self) -> None:
        if self.reaped or (self._reaper is not None and self._reaper.is_alive()):
            return
        wall = self._wall()
        if self._reap_tried is not None and wall - self._reap_tried < _REAP_RETRY_SECONDS:
            return
        self._reap_tried = wall
        self._reaper = threading.Thread(
            target=self._reap_once, name="kortravelcommon-orphan-reaper", daemon=True
        )
        self._reaper.start()

    def _reap_once(self) -> None:
        if not self.location:
            _LOG.info("orphan reaper: argv names no code location; nothing to reap")
            self.reaped = True
            return
        try:
            for run_id in self._reap(self.location, self._since()):
                _LOG.warning("orphan run failed: %s", run_id)
            self.reaped = True
        except Exception:
            _LOG.warning(
                "orphan reaper failed; retrying in %.0fs", _REAP_RETRY_SECONDS, exc_info=True
            )


def code_server_probe() -> CodeServerProbe:
    """``--probe`` factory — 대상 명령행(``sys.argv``)에서 port·location을 읽는다."""
    return CodeServerProbe(port_from_argv(sys.argv), location_from_argv(sys.argv))
