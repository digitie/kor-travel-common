# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Heartbeat 파일 — 프로세스가 자기 serving 경로를 점검하고 Docker healthcheck은 신선도만 본다.

점검마다 Python 인터프리터(+grpc import)를 새로 띄우는 Docker healthcheck은 4코어 ARM 호스트가
포화일 때 그 자체가 timeout으로 끝나 건강한 서비스를 unhealthy로 만든다. 이 모듈은 판정을 **이미
떠 있는 프로세스 안으로** 옮긴다.

- 프로세스 안 스레드가 ``interval_seconds``마다 probe를 실행하고, 성공했을 때만 파일을 원자적으로
  갱신한다 (같은 디렉터리 임시 파일 → ``os.replace``). 실패·예외면 갱신하지 않는다.
- Docker healthcheck은 파일 mtime만 본다 — 셸·인터프리터 없이 GNU find 한 번(약 1 ms)::

      ["CMD", "find", "/tmp/kt-heartbeat", "-mmin", "+2", "-exec", "false", "{}", "+"]

파일이 2분보다 오래됐으면 ``false``가 실행되어 find가 1로 끝나고, 파일이 없으면 find가 오류(1)로
끝나며, 신선하면 0이다. (``-mmin`` 단독은 일치 여부와 관계없이 0으로 끝나므로 ``-exec false {}
+``가 필요하다. GNU find는 ``+1.5`` 같은 소수 분도 받는다. busybox find는 정수 분만 받고 경계를
내림하므로 한 단계 크게 잡는다.)

**정지(hang)를 왜 잡는가.** 옆 스레드가 시계만 보고 파일을 쓰면 본 서비스가 멈춰도 파일은 계속
신선하다. 그래서 probe는 서비스가 **바깥에 내놓은 serving 경로를 실제로 한 바퀴 돈다** — 자기
listen 소켓으로 gRPC ``Check``나 HTTP GET을 보내고, 응답은 서비스 자신의 worker 스레드·event
loop가 만든다. 그 경로가 막히면(deadlock, worker pool 고갈, event loop 차단, GIL을 쥔 채 멈춘 C
호출 — 마지막은 이 스레드도 함께 멈춘다) probe가 예산(기본 4초) 안에 성공하지 못해 파일이 낡는다.
프로세스가 죽으면 쓸 주체가 없다. heartbeat 스레드 자체가 예기치 않게 끝나도 파일이 낡으므로
결과는 unhealthy다(fail-safe). 즉 "파일이 신선하다" = "최근 ``max-age`` 안에 serving 경로가
성공했다".

프로세스 재시작은 같은 컨테이너의 ``/tmp``를 남기므로 시작할 때 옛 파일을 먼저
지운다(``Heartbeat.start``).

CLI(래퍼)::

    python -m kortravelcommon.heartbeat run --file /tmp/kt-heartbeat \\
        (--grpc-port PORT | --http-port PORT [--http-path /health] | --probe module:factory) \\
        [--interval 30] [--startup-interval 5] [--timeout-seconds 4] \\
        -- dagster code-server start -h 127.0.0.1 -p PORT ...

``--`` 뒤는 같은 프로세스에서 실행한다(새 프로세스가 아니다): console script 이름이면 그 entry
point를, ``-m module``이면 ``runpy``로 실행한다. ``sys.argv``는 대상 명령행으로 바뀐다. ``--probe
module:factory``는 ``sys.argv``를 대상 명령행으로 바꾼 뒤 factory를 한 번 불러 probe callable(인자
없음, ``True``면 갱신)을 받는다 — 대상 명령행(port·location)이 필요한 probe는 factory에서
``sys.argv``를 읽는다(예: ``kortravelcommon.dagster_heartbeat:code_server_probe``). ``check --file
F --max-age S``는 시험·수동 확인용이다(Docker healthcheck에는 find를 쓴다).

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
import sys
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path

__all__ = [
    "Heartbeat",
    "clear_heartbeat",
    "grpc_live_probe",
    "heartbeat_age_seconds",
    "http_probe",
    "is_fresh",
    "main",
    "write_heartbeat",
]

# `python -m` 실행 때 __name__은 "__main__"이다 — dagster_heartbeat와 같은 이름으로 고정한다.
_LOG = logging.getLogger("kortravelcommon.heartbeat")

Probe = Callable[[], bool]


def _positive(name: str, value: float, *, upper: float = 86400.0) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or not 0 < value <= upper
    ):
        raise ValueError(f"{name}는 0 초과 {upper:g} 이하의 유한한 수여야 합니다.")
    return float(value)


def write_heartbeat(path: str | os.PathLike[str]) -> None:
    """파일을 원자적으로 갱신한다(mtime = 지금). 내용은 사람이 읽을 epoch 초다.

    같은 디렉터리의 임시 파일에 쓰고 ``os.replace``로 바꾸므로 읽는 쪽은 반쯤 쓴 파일을 보지 않는다.
    liveness 신호라 fsync는 하지 않는다.
    """
    target = Path(path)
    temporary = target.with_name(f".{target.name}.{os.getpid()}.{secrets.token_hex(4)}.tmp")
    try:
        with open(temporary, "w", encoding="ascii") as stream:
            stream.write(f"{time.time():.3f}\n")
        os.replace(temporary, target)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def clear_heartbeat(path: str | os.PathLike[str]) -> None:
    """옛 heartbeat를 지운다 — 재시작한 프로세스가 앞 생애의 신선한 파일로 healthy가 되지 않게."""
    Path(path).unlink(missing_ok=True)


def heartbeat_age_seconds(path: str | os.PathLike[str]) -> float | None:
    """마지막 갱신 뒤 지난 초. 파일이 없으면 ``None``."""
    try:
        modified = os.stat(path).st_mtime
    except FileNotFoundError:
        return None
    return max(0.0, time.time() - modified)


def is_fresh(path: str | os.PathLike[str], max_age_seconds: float) -> bool:
    """파일이 있고 ``max_age_seconds`` 안에 갱신됐는가."""
    limit = _positive("max_age_seconds", max_age_seconds)
    age = heartbeat_age_seconds(path)
    return age is not None and age <= limit


def grpc_live_probe(port: int, *, timeout_seconds: float = 4.0) -> Probe:
    """Dagster code server 생존 probe(gRPC ``DagsterApi`` SERVING, ``grpc_health``와 같다)."""
    from .grpc_health import grpc_code_server_is_live

    _positive("timeout_seconds", timeout_seconds, upper=4.0)
    return lambda: grpc_code_server_is_live(port, timeout_seconds=timeout_seconds)


def http_probe(port: int, path: str = "/health", *, timeout_seconds: float = 4.0) -> Probe:
    """loopback HTTP strict 2xx probe — ``http_health``와 같은 판정."""
    from .http_health import check_http_health

    _positive("timeout_seconds", timeout_seconds, upper=60.0)
    return lambda: check_http_health(port=port, path=path, timeout_seconds=timeout_seconds)


class Heartbeat:
    """probe가 성공할 때마다 heartbeat 파일을 갱신하는 daemon 스레드.

    첫 성공 전에는 ``startup_interval_seconds``마다(기동을 빨리 알린다), 그 뒤에는
    ``interval_seconds``마다 probe를 실행한다. probe 예외는 실패로 본다. 상태가 바뀔 때만
    한 줄 기록한다(실패가 이어지는 동안 로그를 채우지 않는다).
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

    def start(self) -> Heartbeat:
        clear_heartbeat(self.path)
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
            except Exception:  # 파일 쓰기 실패도 다음 주기에 다시 한다.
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
    result = matches[0].load()()
    return result if isinstance(result, int) else 0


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
    run.add_argument("--timeout-seconds", type=float, default=4.0)
    check = commands.add_parser("check", help="heartbeat 파일이 신선한가(0) 아닌가(1)")
    check.add_argument("--file", required=True)
    check.add_argument("--max-age", type=float, required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    target: list[str] = []
    if "--" in arguments:
        split = arguments.index("--")
        arguments, target = arguments[:split], arguments[split + 1:]
    options = _parser().parse_args(arguments)
    if options.command == "check":
        if target:
            return 2
        return 0 if is_fresh(options.file, options.max_age) else 1
    if not target:
        _parser().error("run에는 -- 뒤 대상 명령이 필요합니다.")
    if options.grpc_port is not None:
        probe = grpc_live_probe(options.grpc_port, timeout_seconds=options.timeout_seconds)
    elif options.http_port is not None:
        probe = http_probe(
            options.http_port, options.http_path, timeout_seconds=options.timeout_seconds
        )
    else:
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
