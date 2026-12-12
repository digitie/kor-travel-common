# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Heartbeat 파일 — 프로세스가 자기 serving 경로를 점검하고 Docker healthcheck은 신선도만 본다.

점검마다 Python 인터프리터(+grpc import)를 새로 띄우는 Docker healthcheck은 4코어 ARM 호스트가
포화일 때 그 자체가 timeout으로 끝나 건강한 서비스를 unhealthy로 만든다. 이 모듈은 판정을 **이미
떠 있는 프로세스 안으로** 옮긴다.

- 프로세스 안 스레드가 ``interval_seconds``마다 probe를 실행하고, 성공했을 때만 파일을 원자적으로
  갱신한다(같은 디렉터리 임시 파일 → ``os.replace``). 실패·예외면 갱신하지 않는다.
- Docker healthcheck은 파일 mtime만 본다 — 셸·인터프리터 없이 GNU find 한 번(약 1 ms)::

      ["CMD", "find", "/tmp/kt-heartbeat", "-mmin", "+2", "-exec", "false", "{}", "+"]

파일이 2분보다 오래됐으면 ``false``가 실행되어 find가 1로 끝나고, 파일이 없으면 find가 오류(1)로
끝나며, 신선하면 0이다. (``-mmin`` 단독은 일치 여부와 관계없이 0으로 끝나므로 ``-exec ... +``가
필요하다. GNU find는 ``+1.5`` 같은 소수 분도 받는다. busybox find는 정수 분만 받고 경계를
내림하므로 한 단계 크게 잡는다.)

**정지(hang)를 왜 잡는가.** 옆 스레드가 시계만 보고 파일을 쓰면 본 서비스가 멈춰도 파일은 계속
신선하다. 그래서 probe는 서비스가 **바깥에 내놓은 serving 경로를 실제로 한 바퀴 돈다** — 자기
listen 소켓으로 gRPC ``Check``나 HTTP GET을 보내고, 응답은 서비스 자신의 worker 스레드·event
loop가 만든다. 그 경로가 막히면 probe가 예산(기본 4초) 안에 성공하지 못해 파일이 낡는다.
프로세스가 죽으면 쓸 주체가 없다. 즉 "파일이 신선하다" = "최근 ``max-age`` 안에 serving 경로가
성공했다".

**바깥 escalation(정지한 프로세스는 스스로 재시작하지 못한다).** GIL을 쥔 채 멈추면 이 스레드도
멈추고, Docker는 unhealthy 컨테이너를 재시작하지 않는다. 그래서 healthcheck이 파일이 낡았을 때만
``check``를 실행하고, 그 **별도 프로세스**가 정해진 시간 넘게 낡은 파일을 보면 기록된 writer PID에
SIGKILL을 보낸다(``init: true``의 tini가 자식 종료를 보고 끝나 ``restart`` 정책이 다시 띄운다)::

      ["CMD", "find", "/tmp/kt-heartbeat", "-mmin", "+2", "-exec", "python", "-I", "-m",
       "kortravelcommon.heartbeat", "check", "--max-age", "120", "--escalate-after", "600",
       "--escalate-never-healthy-after", "1800", "--hold-while-run-workers",
       "--escalate-ceiling", "7200", "--file", "{}", "+"]

신선하면 find만 돈다(인터프리터 없음). 낡았을 때(정지·장애·기동 중)만 Python이 뜬다.

파일 내용은 ``<상태> <wall epoch> <CLOCK_BOOTTIME> <writer pid>``다. ``check``는 나이를 호스트
전역 단조 시계(BOOTTIME)로 재므로 wall clock이 앞으로 뛰어 mtime만 낡아 보이면 healthy로 돌려준다.
**알려진 한계**: wall clock이 **뒤로** 뛰면 mtime이 미래가 되어 find가 신선하다고 보고 ``check``가
불리지 않는다 — 다음 갱신(정상이면 30초 안)까지, 프로세스가 그때 정지해 있으면 wall clock이 그
mtime을 지날 때까지.

시작할 때 상태 ``starting``인 **낡은**(mtime 1970) 표지를 쓴다 — 같은 컨테이너 재시작이 남긴 앞
생애의 신선한 파일로 healthy가 되지 않고, 첫 성공 전에 정지한 프로세스도
``--escalate-never-healthy-after``로 잡는다. 대가로 기동 중에는
healthcheck(``start_interval``)마다 ``check``가 뜬다. 표지를 쓸 수 없으면(지울 수 없는 옛 파일 등)
시작을 실패시킨다(fail-fast).

CLI(래퍼)::

    python -m kortravelcommon.heartbeat run --file /tmp/kt-heartbeat \\
        (--grpc-port PORT | --http-port PORT [--http-path /health] | --probe module:factory) \\
        [--interval 30] [--startup-interval 5] [--timeout-seconds 4] \\
        -- dagster code-server start -h 127.0.0.1 -p PORT ...

``--`` 뒤는 같은 프로세스에서 실행한다(새 프로세스가 아니다): console script 이름(경로여도
basename으로)이면 그 entry point를, ``-m module``이면 ``runpy``로 실행한다. ``sys.argv``는 대상
명령행으로 바뀐다. ``--probe module:factory``는 ``sys.argv``를 대상 명령행으로 바꾼 뒤 factory를
한 번 불러 probe callable(인자 없음, ``True``면 갱신)을 받는다(예:
``kortravelcommon.dagster_heartbeat:code_server_probe``). ``--timeout-seconds``는
``--grpc-port``·``--http-port``에만 쓴다(``--probe``는 자기 예산을 갖는다).

표준 라이브러리만 쓴다(``--grpc-port``는 ``grpc``·``grpcio-health-checking``이 설치돼 있어야
한다).
"""

from __future__ import annotations

import argparse
import importlib
import logging
import math
import os
import runpy
import secrets
import shutil
import signal
import sys
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

__all__ = [
    "Heartbeat",
    "HeartbeatState",
    "clear_heartbeat",
    "grpc_live_probe",
    "heartbeat_age_seconds",
    "http_probe",
    "is_fresh",
    "main",
    "read_heartbeat",
    "write_heartbeat",
    "write_starting_marker",
]

# `python -m` 실행 때 __name__은 "__main__"이다 — dagster_heartbeat와 같은 이름으로 고정한다.
_LOG = logging.getLogger("kortravelcommon.heartbeat")

Probe = Callable[[], bool]

_STATE_BEAT = "beat"
_STATE_STARTING = "starting"
_DEFAULT_TIMEOUT = 4.0


def _positive(name: str, value: float, *, upper: float = 86400.0) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or not 0 < value <= upper
    ):
        raise ValueError(f"{name}는 0 초과 {upper:g} 이하의 유한한 수여야 합니다.")
    return float(value)


def _boottime() -> float:
    """호스트 전역 단조 시계(suspend 포함). 컨테이너가 같은 커널 시계를 본다."""
    clock = getattr(time, "CLOCK_BOOTTIME", time.CLOCK_MONOTONIC)
    return time.clock_gettime(clock)


def _atomic_write(path: Path, text: str, *, mtime: float | None = None) -> None:
    temporary = path.with_name(f".{path.name}.{os.getpid()}.{secrets.token_hex(4)}.tmp")
    try:
        with open(temporary, "w", encoding="ascii") as stream:
            stream.write(text)
        if mtime is not None:
            os.utime(temporary, (mtime, mtime))
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def write_heartbeat(path: str | os.PathLike[str]) -> None:
    """파일을 원자적으로 갱신한다(mtime = 지금). 내용은 ``beat <wall> <boottime> <pid>``.

    같은 디렉터리의 임시 파일에 쓰고 ``os.replace``로 바꾸므로 읽는 쪽은 반쯤 쓴 파일을 보지
    않는다. liveness 신호라 fsync는 하지 않는다.
    """
    text = f"{_STATE_BEAT} {time.time():.3f} {_boottime():.3f} {os.getpid()}\n"
    _atomic_write(Path(path), text)


def write_starting_marker(path: str | os.PathLike[str]) -> None:
    """기동 표지: 상태 ``starting``, mtime 1970(낡음) — check는 기동 시각을 안다."""
    text = f"{_STATE_STARTING} {time.time():.3f} {_boottime():.3f} {os.getpid()}\n"
    _atomic_write(Path(path), text, mtime=0)


def clear_heartbeat(path: str | os.PathLike[str]) -> None:
    """heartbeat 파일을 지운다."""
    Path(path).unlink(missing_ok=True)


@dataclass(frozen=True)
class HeartbeatState:
    state: str
    wall: float
    boottime: float
    pid: int


def read_heartbeat(path: str | os.PathLike[str]) -> HeartbeatState | None:
    """파일 내용. 없거나 형식이 다르면 ``None``(옛 형식 epoch 한 줄도 ``None``)."""
    try:
        words = Path(path).read_text(encoding="ascii").split()
    except (OSError, UnicodeError):
        return None
    if len(words) != 4 or words[0] not in (_STATE_BEAT, _STATE_STARTING):
        return None
    try:
        return HeartbeatState(words[0], float(words[1]), float(words[2]), int(words[3]))
    except ValueError:
        return None


def heartbeat_age_seconds(path: str | os.PathLike[str]) -> float | None:
    """마지막 갱신 뒤 지난 초(mtime 기준). 파일이 없으면 ``None``."""
    try:
        modified = os.stat(path).st_mtime
    except FileNotFoundError:
        return None
    return max(0.0, time.time() - modified)


def is_fresh(path: str | os.PathLike[str], max_age_seconds: float) -> bool:
    """파일이 있고 ``max_age_seconds`` 안에 갱신됐는가(mtime 기준)."""
    limit = _positive("max_age_seconds", max_age_seconds)
    age = heartbeat_age_seconds(path)
    return age is not None and age <= limit


def grpc_live_probe(port: int, *, timeout_seconds: float = _DEFAULT_TIMEOUT) -> Probe:
    """Dagster code server 생존 probe(gRPC ``DagsterApi`` SERVING, ``grpc_health``와 같다)."""
    from .grpc_health import grpc_code_server_is_live

    _positive("timeout_seconds", timeout_seconds, upper=4.0)
    return lambda: grpc_code_server_is_live(port, timeout_seconds=timeout_seconds)


def http_probe(
    port: int, path: str = "/health", *, timeout_seconds: float = _DEFAULT_TIMEOUT
) -> Probe:
    """loopback HTTP strict 2xx probe — ``http_health``와 같은 판정."""
    from .http_health import check_http_health

    _positive("timeout_seconds", timeout_seconds, upper=60.0)
    return lambda: check_http_health(port=port, path=path, timeout_seconds=timeout_seconds)


class Heartbeat:
    """probe가 성공할 때마다 heartbeat 파일을 갱신하는 daemon 스레드.

    첫 성공 전에는 ``startup_interval_seconds``마다(기동을 빨리 알린다), 그 뒤에는
    ``interval_seconds``마다 probe를 실행한다. probe 예외는 실패로 본다. 상태가 바뀔 때만
    한 줄 기록하고, 파일 쓰기 실패는 연속 구간마다 처음 한 번만 traceback을 남긴다.
    """

    def __init__(
        self,
        path: str | os.PathLike[str],
        probe: Probe,
        *,
        interval_seconds: float = 30.0,
        startup_interval_seconds: float = 5.0,
        name: str = "kortravelcommon-heartbeat",
    ) -> None:
        if not callable(probe):
            raise TypeError("probe는 인자 없는 callable이어야 합니다.")
        self.path = Path(path)
        self.probe = probe
        self.interval_seconds = _positive("interval_seconds", interval_seconds)
        self.startup_interval_seconds = _positive(
            "startup_interval_seconds", startup_interval_seconds
        )
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name=name, daemon=True)
        self.write_failures = 0

    def start(self) -> Heartbeat:
        # 앞 생애의 신선한 파일을 덮는다. 쓸 수 없으면 여기서 예외로 시작을 실패시킨다(fail-fast).
        write_starting_marker(self.path)
        self._thread.start()
        return self

    def stop(self, timeout: float | None = None) -> None:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout)

    def beat_once(self) -> bool:
        """probe를 한 번 실행하고 성공하면 파일을 갱신한다. 성공 여부를 돌려준다."""
        try:
            healthy = self.probe() is True
        except Exception:
            _LOG.debug("heartbeat probe raised", exc_info=True)
            healthy = False
        if healthy:
            write_heartbeat(self.path)
        return healthy

    def _run(self) -> None:
        seen_healthy = False
        last: bool | None = None
        while not self._stop.is_set():
            try:
                healthy = self.beat_once()
                if self.write_failures:
                    _LOG.warning(
                        "heartbeat write recovered after %d failures: %s",
                        self.write_failures, self.path,
                    )
                    self.write_failures = 0
            except Exception:  # 파일 쓰기 실패도 다음 주기에 다시 한다.
                self.write_failures += 1
                if self.write_failures == 1:
                    _LOG.warning("heartbeat write failed: %s", self.path, exc_info=True)
                healthy = False
            if healthy != last:
                if healthy:
                    _LOG.info("heartbeat: serving path healthy (%s)", self.path)
                elif last is not None:
                    _LOG.warning(
                        "heartbeat: serving path probe failing; %s is not refreshed", self.path
                    )
                last = healthy
            seen_healthy = seen_healthy or healthy
            wait = self.interval_seconds if seen_healthy else self.startup_interval_seconds
            self._stop.wait(wait)


def _load_probe(spec: str) -> Probe:
    """``module:factory``를 import해 factory를 한 번 부르고, 돌려받은 probe callable을 쓴다."""
    module_name, separator, attribute = spec.partition(":")
    if not separator or not module_name or not attribute:
        raise ValueError("--probe는 module:factory 형식이어야 합니다.")
    target: object = importlib.import_module(module_name)
    for part in attribute.split("."):
        target = getattr(target, part)
    if not callable(target):
        raise ValueError(f"--probe {spec}는 callable이 아닙니다.")
    probe = target()
    if not callable(probe):
        raise ValueError(f"--probe {spec}의 factory가 callable probe를 돌려주지 않았습니다.")
    return probe


def _configure_own_logger() -> None:
    # 대상 프로세스(Dagster 등)의 root logging 설정을 건드리지 않는다.
    # 이 모듈 logger에만 stderr handler를 단다.
    if not _LOG.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        _LOG.addHandler(handler)
        _LOG.setLevel(logging.INFO)
        _LOG.propagate = False


def _exit_code(result: object) -> int:
    """console script 반환값을 ``sys.exit``와 같은 규칙으로 종료 코드로 바꾼다."""
    if result is None:
        return 0
    if isinstance(result, bool):
        return int(result)
    if isinstance(result, int):
        return result
    print(result, file=sys.stderr)
    return 1


def _run_target(target: Sequence[str]) -> int:
    """대상 명령을 **이 프로세스에서** 실행한다(console script entry point 또는 ``-m module``)."""
    if target[0] == "-m":
        if len(target) < 2:
            raise ValueError("-m 뒤에 module 이름이 필요합니다.")
        sys.argv = [target[1], *target[2:]]
        runpy.run_module(target[1], run_name="__main__", alter_sys=True)
        return 0
    from importlib.metadata import entry_points

    # `/usr/local/bin/dagster`처럼 경로로 적어도 console script 이름(basename)으로 찾는다.
    name = os.path.basename(target[0])
    matches = [point for point in entry_points(group="console_scripts") if point.name == name]
    if not matches:
        raise ValueError(f"console script를 찾지 못했습니다: {target[0]}")
    sys.argv = [shutil.which(target[0]) or target[0], *target[1:]]
    return _exit_code(matches[0].load()())


# ── 바깥 escalation(check) ─────────────────────────────────────────────────


def _run_workers_in_flight() -> bool:
    from .dagster_heartbeat import runs_in_flight

    return runs_in_flight()


def _escalate(state: HeartbeatState, reason: str, *, kill: Callable[[int, int], None]) -> None:
    message = (
        f"kortravelcommon.heartbeat check: {reason}; SIGKILL writer pid {state.pid} "
        "so that init exits and the restart policy brings the container back"
    )
    try:
        with open("/proc/1/fd/2", "w") as log:  # 컨테이너 로그(PID 1 stderr)로 남긴다.
            print(message, file=log, flush=True)
    except OSError:
        pass
    print(message, file=sys.stderr)
    try:
        kill(state.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


#: PID 1 시작 시각 비교의 여유(초) — clock tick 반올림·`/proc` 읽기 사이 시간.
_PID1_START_SLACK_SECONDS = 2.0


def _pid1_started_boottime(stat_path: str = "/proc/1/stat") -> float | None:
    """PID 1(이 컨테이너 실행)이 시작한 BOOTTIME 초. 읽지 못하면 ``None``.

    ``/proc/<pid>/stat``의 22번째 필드(starttime)는 부팅 뒤 clock tick이고, 이 파일이
    기록하는 ``CLOCK_BOOTTIME``과 같은 기준이다. comm(2번째 필드)에 공백·괄호가 있을 수
    있어 마지막 ``)`` 뒤를 자른다.
    """
    try:
        with open(stat_path) as stream:
            ticks = int(stream.read().rsplit(")", 1)[1].split()[19])
        return ticks / os.sysconf("SC_CLK_TCK")
    except (OSError, ValueError, IndexError, AttributeError):
        return None


def _is_heartbeat_writer(pid: int) -> bool:
    """기록된 PID가 다른 프로그램으로 재사용되지 않았나.

    cmdline을 읽지 못하면 막지 않는다(없는 PID면 kill이 ESRCH로 끝난다).
    """
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as stream:
            return b"kortravelcommon.heartbeat" in stream.read()
    except OSError:
        return True


def check_heartbeat(
    path: str | os.PathLike[str],
    max_age_seconds: float,
    *,
    escalate_after: float | None = None,
    escalate_never_healthy_after: float | None = None,
    escalate_ceiling: float | None = None,
    hold_while_run_workers: bool = False,
    boottime: Callable[[], float] = _boottime,
    pid1_started: Callable[[], float | None] | None = None,
    is_writer: Callable[[int], bool] | None = None,
    in_flight: Callable[[], bool] = _run_workers_in_flight,
    kill: Callable[[int, int], None] = os.kill,
) -> int:
    """신선하면 0, 아니면 1. escalation 조건이면 writer를 SIGKILL하고 1.

    나이는 파일 내용의 BOOTTIME으로 잰다(wall clock 이동에 영향받지 않는다). 내용이 옛 형식이거나
    없으면 mtime으로 판정만 하고 escalation하지 않는다.

    **앞 실행의 파일은 escalation하지 않는다**(dev7). ``/tmp``는 컨테이너 재시작을 넘어
    남고 ``init: true`` 아래 writer PID는 매번 같은 값(예: 7)이라, 새 실행이 표지를 쓰기
    전(entrypoint preflight 등)에 앞 실행의 낡은 파일을 보고 새 프로세스를 죽이는 재시작
    고리가 생긴다. 그래서 파일의 BOOTTIME이 PID 1 시작보다 앞서면(앞 실행이 남긴 것)
    unhealthy(1)만 돌려준다. 기록된 BOOTTIME이 지금보다 앞서면(호스트 재부팅 전 파일) 역시 1만
    돌려준다. 죽이기 직전에는 그 PID가 지금도 heartbeat 래퍼인지
    ``/proc/<pid>/cmdline``으로 한 번 더 확인한다.
    """
    limit = _positive("max_age_seconds", max_age_seconds)
    state = read_heartbeat(path)
    if state is None:
        return 0 if is_fresh(path, limit) else 1
    started = (pid1_started or _pid1_started_boottime)()
    if started is not None and state.boottime + _PID1_START_SLACK_SECONDS < started:
        return 1  # 앞 컨테이너 실행이 남긴 파일 — 이 실행의 writer가 아직 표지를 쓰지 않았다.
    now = boottime()
    if state.boottime > now + _PID1_START_SLACK_SECONDS:
        # 기록된 BOOTTIME이 지금보다 앞선다 — 호스트 재부팅 전(앞 부팅)의 파일이다.
        # 같은 PID라도 다른 프로세스이므로 unhealthy(1)만 돌려주고 escalation하지 않는다.
        return 1
    age = max(0.0, now - state.boottime)
    if state.state == _STATE_BEAT and age <= limit:
        return 0  # wall clock이 앞으로 뛰어 mtime만 낡아 보인다.
    threshold = escalate_after if state.state == _STATE_BEAT else escalate_never_healthy_after
    if threshold is None or age < threshold or state.pid <= 1:
        return 1
    if hold_while_run_workers and (escalate_ceiling is None or age < escalate_ceiling):
        if in_flight():
            return 1
    if not (is_writer or _is_heartbeat_writer)(state.pid):
        return 1  # 기록된 PID가 heartbeat 래퍼가 아니다(이미 죽었거나 재사용됨).
    what = "no heartbeat since" if state.state == _STATE_BEAT else "never healthy for"
    _escalate(state, f"{what} {age:.0f}s", kill=kill)
    return 1


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m kortravelcommon.heartbeat", description=__doc__.splitlines()[0]
    )
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="heartbeat를 켜고 -- 뒤 명령을 같은 프로세스에서 실행")
    run.add_argument("--file", required=True)
    probes = run.add_mutually_exclusive_group(required=True)
    probes.add_argument("--grpc-port", type=int)
    probes.add_argument("--http-port", type=int)
    probes.add_argument("--probe")
    run.add_argument("--http-path", default="/health")
    run.add_argument("--interval", type=float, default=30.0)
    run.add_argument("--startup-interval", type=float, default=5.0)
    run.add_argument("--timeout-seconds", type=float, default=None)
    check = commands.add_parser("check", help="신선하면 0, 아니면 1(조건이면 writer escalation)")
    check.add_argument("--file", required=True)
    check.add_argument("--max-age", type=float, required=True)
    check.add_argument("--escalate-after", type=float)
    check.add_argument("--escalate-never-healthy-after", type=float)
    check.add_argument("--escalate-ceiling", type=float)
    check.add_argument("--hold-while-run-workers", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    target: list[str] = []
    if "--" in arguments:
        split = arguments.index("--")
        arguments, target = arguments[:split], arguments[split + 1:]
    parser = _parser()
    options = parser.parse_args(arguments)
    if options.command == "check":
        if target:
            parser.error("check는 -- 뒤 명령을 받지 않습니다.")
        return check_heartbeat(
            options.file,
            options.max_age,
            escalate_after=options.escalate_after,
            escalate_never_healthy_after=options.escalate_never_healthy_after,
            escalate_ceiling=options.escalate_ceiling,
            hold_while_run_workers=options.hold_while_run_workers,
        )
    if not target:
        parser.error("run에는 -- 뒤 대상 명령이 필요합니다.")
    timeout = _DEFAULT_TIMEOUT if options.timeout_seconds is None else options.timeout_seconds
    if options.grpc_port is not None:
        probe = grpc_live_probe(options.grpc_port, timeout_seconds=timeout)
    elif options.http_port is not None:
        probe = http_probe(options.http_port, options.http_path, timeout_seconds=timeout)
    else:
        if options.timeout_seconds is not None:
            parser.error("--timeout-seconds는 --probe와 함께 쓰지 않습니다(probe 자체 예산).")
        # 대상 명령행을 probe가 읽을 수 있게 먼저 바꾼다(_run_target도 같은 값으로 다시 둔다).
        sys.argv = list(target)
        probe = _load_probe(options.probe)
    _configure_own_logger()
    Heartbeat(
        options.file,
        probe,
        interval_seconds=options.interval,
        startup_interval_seconds=options.startup_interval,
    ).start()
    return _run_target(target)


if __name__ == "__main__":
    raise SystemExit(main())
