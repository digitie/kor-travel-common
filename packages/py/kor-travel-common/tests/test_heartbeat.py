# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""heartbeat 파일 쓰기·신선도·스레드·래퍼 CLI와 정지(hang)·사망 판정을 실제 프로세스로 검증한다."""

import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from kortravelcommon import heartbeat as hb

LINUX = sys.platform.startswith("linux")


def wait_for(predicate, timeout=10.0, step=0.05):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(step)
    return predicate()


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def test_write_is_atomic_and_age_tracks_mtime(tmp_path):
    path = tmp_path / "hb"
    assert hb.heartbeat_age_seconds(path) is None
    assert not hb.is_fresh(path, 60)
    hb.write_heartbeat(path)
    state = hb.read_heartbeat(path)
    assert state.state == "beat" and state.pid == os.getpid()
    assert state.wall == pytest.approx(time.time(), abs=5)
    assert hb.is_fresh(path, 60)
    old = time.time() - 300
    os.utime(path, (old, old))
    assert hb.heartbeat_age_seconds(path) == pytest.approx(300, abs=5)
    assert not hb.is_fresh(path, 120)
    assert sorted(item.name for item in tmp_path.iterdir()) == ["hb"]  # 임시 파일이 남지 않는다.


@pytest.mark.parametrize("value", [0, -1, float("nan"), float("inf"), True, "1"])
def test_invalid_intervals_are_rejected(tmp_path, value):
    with pytest.raises(ValueError):
        hb.Heartbeat(tmp_path / "hb", lambda: True, interval_seconds=value)
    with pytest.raises(ValueError):
        hb.is_fresh(tmp_path / "hb", value)


def test_only_successful_probes_refresh_and_exceptions_count_as_failure(tmp_path):
    path = tmp_path / "hb"
    results = iter([False, "yes", RuntimeError("boom"), True])

    def probe():
        value = next(results)
        if isinstance(value, Exception):
            raise value
        return value

    beat = hb.Heartbeat(path, probe, interval_seconds=60)
    assert beat.beat_once() is False and not path.exists()
    assert beat.beat_once() is False and not path.exists()  # True가 아닌 참 값은 성공이 아니다.
    assert beat.beat_once() is False and not path.exists()
    assert beat.beat_once() is True and path.exists()


def test_start_clears_a_previous_life_and_uses_startup_interval_until_first_success(tmp_path):
    path = tmp_path / "hb"
    hb.write_heartbeat(path)
    gate = threading.Event()
    calls = []

    def probe():
        calls.append(time.monotonic())
        return gate.is_set()

    beat = hb.Heartbeat(path, probe, interval_seconds=30, startup_interval_seconds=0.05).start()
    try:
        # 재시작 전 파일로 healthy가 되지 않는다 — 낡은 기동 표지로 덮는다.
        assert hb.read_heartbeat(path).state == "starting" and not hb.is_fresh(path, 60)
        assert wait_for(lambda: len(calls) >= 3)
        gate.set()
        assert wait_for(lambda: hb.is_fresh(path, 60))
        settled = len(calls)
        time.sleep(0.4)
        assert len(calls) == settled  # 첫 성공 뒤에는 긴 주기(30초)다.
    finally:
        beat.stop(timeout=2)
    assert not beat._thread.is_alive()


def test_check_cli(tmp_path):
    path = tmp_path / "hb"
    assert hb.main(["check", "--file", str(path), "--max-age", "60"]) == 1
    hb.write_heartbeat(path)
    assert hb.main(["check", "--file", str(path), "--max-age", "60"]) == 0


@pytest.mark.skipif(shutil.which("find") is None or not LINUX, reason="GNU find가 필요하다.")
def test_documented_find_probe_exit_codes(tmp_path):
    """Docker healthcheck 권장 argv: 신선 0, 낡음 1, 없음 1."""
    path = tmp_path / "hb"

    def probe():
        return subprocess.run(
            ["find", str(path), "-mmin", "+2", "-exec", "false", "{}", "+"],
            capture_output=True, check=False,
        ).returncode

    assert probe() == 1
    hb.write_heartbeat(path)
    assert probe() == 0
    old = time.time() - 125
    os.utime(path, (old, old))
    assert probe() == 1
    old = time.time() - 115
    os.utime(path, (old, old))
    assert probe() == 0


SERVER = (
    "import http.server, sys\n"
    "class H(http.server.BaseHTTPRequestHandler):\n"
    "    def do_GET(self):\n"
    "        self.send_response(200 if self.path == '/health' else 404)\n"
    "        self.end_headers()\n"
    "    def log_message(self, *args):\n"
    "        pass\n"
    "http.server.HTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()\n"
)


@pytest.mark.skipif(not LINUX, reason="SIGSTOP 정지 재현은 Linux에서 한다.")
def test_wrapper_detects_alive_hung_and_dead_serving_path(tmp_path):
    """래퍼가 대상(HTTP 서버)을 같은 프로세스에서 실행한다 — 정지·사망 모두 파일이 낡는다."""
    module = tmp_path / "hb_fixture_server.py"
    module.write_text(SERVER)
    path = tmp_path / "hb"
    port = free_port()
    env = {**os.environ, "PYTHONPATH": str(tmp_path)}
    process = subprocess.Popen(
        [sys.executable, "-m", "kortravelcommon.heartbeat", "run", "--file", str(path),
         "--http-port", str(port), "--interval", "0.2", "--startup-interval", "0.05",
         "--timeout-seconds", "0.5", "--", "-m", "hb_fixture_server", str(port)],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    try:
        assert wait_for(lambda: hb.is_fresh(path, 1.0)), process.stderr
        assert wait_for(lambda: hb.heartbeat_age_seconds(path) < 0.3)
        # 대상이 바로 이 프로세스다(새 자식이 없다).
        children = Path(f"/proc/{process.pid}/task/{process.pid}/children")
        assert not children.exists() or children.read_text().split() == []
        process.send_signal(signal.SIGSTOP)  # 정지 — 스레드 포함 프로세스 전체가 멈춘다.
        time.sleep(1.5)
        assert not hb.is_fresh(path, 1.0)
        process.send_signal(signal.SIGCONT)
        assert wait_for(lambda: hb.is_fresh(path, 0.5))
        process.kill()  # 사망
        process.wait(timeout=5)
        time.sleep(1.2)
        assert not hb.is_fresh(path, 1.0)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)


HUNG_SERVER = (
    "import http.server, sys, threading\n"
    "stuck = threading.Event()\n"
    "class H(http.server.BaseHTTPRequestHandler):\n"
    "    def do_GET(self):\n"
    "        open(sys.argv[2], 'w').close()\n"
    "        stuck.wait()  # 첫 요청부터 serving 경로가 영원히 막힌다(스레드는 그대로).\n"
    "    def log_message(self, *args):\n"
    "        pass\n"
    "http.server.HTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()\n"
)


@pytest.mark.skipif(not LINUX, reason="실제 프로세스 시험은 Linux에서 한다.")
def test_wrapper_does_not_refresh_when_only_the_serving_path_hangs(tmp_path):
    """프로세스·heartbeat 스레드는 살아 있어도 serving 경로가 막히면 파일을 만들지 않는다."""
    (tmp_path / "hb_hung_server.py").write_text(HUNG_SERVER)
    path, reached = tmp_path / "hb", tmp_path / "reached"
    port = free_port()
    process = subprocess.Popen(
        [sys.executable, "-m", "kortravelcommon.heartbeat", "run", "--file", str(path),
         "--http-port", str(port), "--interval", "0.2", "--startup-interval", "0.05",
         "--timeout-seconds", "0.3", "--", "-m", "hb_hung_server", str(port), str(reached)],
        env={**os.environ, "PYTHONPATH": str(tmp_path)},
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    try:
        assert wait_for(reached.exists)
        time.sleep(1.0)
        assert process.poll() is None and not hb.is_fresh(path, 60)
        assert hb.read_heartbeat(path).state == "starting"
    finally:
        process.kill()
        process.wait(timeout=5)


def test_probe_spec_reads_target_argv(tmp_path, monkeypatch):
    """--probe factory는 sys.argv가 대상 명령행으로 바뀐 뒤 한 번 불린다."""
    (tmp_path / "hb_probe_mod.py").write_text(
        "import sys\nSEEN = []\ndef probe():\n    return True\n"
        "def factory():\n    SEEN.extend(sys.argv)\n    return probe\n"
    )
    (tmp_path / "hb_target_mod.py").write_text("import sys\nRESULT = list(sys.argv)\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setattr(sys, "argv", list(sys.argv))
    path = tmp_path / "hb"
    started = []
    monkeypatch.setattr(hb.Heartbeat, "start", lambda self: started.append(self) or self)
    assert hb.main(["run", "--file", str(path), "--probe", "hb_probe_mod:factory",
                    "--", "-m", "hb_target_mod", "a", "b"]) == 0
    import hb_probe_mod

    assert hb_probe_mod.SEEN == ["-m", "hb_target_mod", "a", "b"]
    assert started[0].probe is hb_probe_mod.probe
    assert sys.argv[1:] == ["a", "b"]


def test_console_script_target_runs_in_process(monkeypatch, tmp_path):
    calls = []

    class Point:
        name = "fake-tool"

        @staticmethod
        def load():
            return lambda: calls.append(list(sys.argv)) or 3

    monkeypatch.setattr("importlib.metadata.entry_points", lambda group: [Point()])
    monkeypatch.setattr(sys, "argv", list(sys.argv))
    assert hb._run_target(["fake-tool", "x"]) == 3
    assert calls[0][1:] == ["x"]
    assert hb._run_target(["/usr/local/bin/fake-tool", "y"]) == 3  # 경로로 적어도 이름으로 찾는다.
    assert calls[1] == ["/usr/local/bin/fake-tool", "y"]
    with pytest.raises(ValueError):
        hb._run_target(["missing-tool"])


@pytest.mark.parametrize(
    ("serving", "delay", "expected"), [(True, 0, True), (False, 0, False), (True, 1.0, False)]
)
def test_grpc_live_probe_uses_the_serving_path(serving, delay, expected, tmp_path):
    from test_grpc_health import server

    with server(serving=serving, health_delay=delay) as (port, calls):
        beat = hb.Heartbeat(tmp_path / "hb", hb.grpc_live_probe(port, timeout_seconds=0.5))
        assert beat.beat_once() is expected
        assert (tmp_path / "hb").exists() is expected
        assert calls[:1] == ["Check"]


class FakeBoot:
    def __init__(self, now):
        self.now = now

    def __call__(self):
        return self.now


@pytest.fixture(autouse=True)
def _this_container_run(monkeypatch):
    """단위 테스트의 가짜 BOOTTIME이 실제 PID 1 시작 시각·실제 PID와 섞이지 않게 한다."""
    monkeypatch.setattr(hb, "_pid1_started_boottime", lambda: None)
    monkeypatch.setattr(hb, "_is_heartbeat_writer", lambda pid: True)


def _state_file(path, state, boottime, pid=4242):
    path.write_text(f"{state} {time.time():.3f} {boottime:.3f} {pid}\n")
    os.utime(path, (0, 0))  # find가 낡았다고 본 뒤에만 check가 불린다.


def test_check_escalates_a_stale_heartbeat_from_a_separate_process(tmp_path):
    """GIL을 쥔 채 정지한 프로세스 대신 별도 check가 writer를 SIGKILL한다."""
    path = tmp_path / "hb"
    _state_file(path, "beat", 1000.0)
    killed = []
    kwargs = dict(escalate_after=600, kill=lambda pid, sig: killed.append((pid, sig)))
    assert hb.check_heartbeat(path, 120, boottime=FakeBoot(1100), **kwargs) == 0  # 시계 이동
    assert hb.check_heartbeat(path, 120, boottime=FakeBoot(1300), **kwargs) == 1
    assert killed == []
    assert hb.check_heartbeat(path, 120, boottime=FakeBoot(1601), **kwargs) == 1
    assert killed == [(4242, signal.SIGKILL)]


def test_check_holds_while_run_workers_until_the_ceiling(tmp_path):
    path = tmp_path / "hb"
    _state_file(path, "beat", 0.0)
    killed = []
    kwargs = dict(escalate_after=600, escalate_ceiling=7200, hold_while_run_workers=True,
                  in_flight=lambda: True, kill=lambda pid, sig: killed.append(pid))
    assert hb.check_heartbeat(path, 120, boottime=FakeBoot(3600), **kwargs) == 1
    assert killed == []
    assert hb.check_heartbeat(path, 120, boottime=FakeBoot(7200), **kwargs) == 1
    assert killed == [4242]


def test_check_escalates_a_process_that_never_became_healthy(tmp_path):
    path = tmp_path / "hb"
    _state_file(path, "starting", 0.0)
    killed = []
    kwargs = dict(escalate_after=600, escalate_never_healthy_after=1800,
                  kill=lambda pid, sig: killed.append(pid))
    assert hb.check_heartbeat(path, 120, boottime=FakeBoot(1000), **kwargs) == 1
    assert killed == []
    assert hb.check_heartbeat(path, 120, boottime=FakeBoot(1800), **kwargs) == 1
    assert killed == [4242]


def test_check_never_kills_pid1_or_old_format_files(tmp_path):
    path = tmp_path / "hb"
    _state_file(path, "beat", 0.0, pid=1)
    killed = []
    assert hb.check_heartbeat(path, 120, escalate_after=600, boottime=FakeBoot(9999),
                              kill=lambda pid, sig: killed.append(pid)) == 1
    path.write_text("1797040664.027\n")
    os.utime(path, (0, 0))
    assert hb.check_heartbeat(path, 120, escalate_after=600, boottime=FakeBoot(9999),
                              kill=lambda pid, sig: killed.append(pid)) == 1
    assert killed == []


def test_starting_marker_is_stale_for_find(tmp_path):
    path = tmp_path / "hb"
    hb.write_heartbeat(path)
    hb.write_starting_marker(path)
    assert not hb.is_fresh(path, 120) and hb.read_heartbeat(path).state == "starting"


@pytest.mark.skipif(shutil.which("find") is None or not LINUX, reason="GNU find가 필요하다.")
def test_documented_escalating_healthcheck_runs_check_only_when_stale(tmp_path):
    """문서의 healthcheck argv: 신선하면 find만(0), 낡으면 check가 1을 돌려준다."""
    path = tmp_path / "hb"
    argv = ["find", str(path), "-mmin", "+2", "-exec", sys.executable, "-I", "-m",
            "kortravelcommon.heartbeat", "check", "--max-age", "120", "--escalate-after", "600",
            "--file", "{}", "+"]
    env = {**os.environ}
    hb.write_heartbeat(path)
    assert subprocess.run(argv, capture_output=True, env=env, check=False).returncode == 0
    hb.write_starting_marker(path)
    assert subprocess.run(argv, capture_output=True, env=env, check=False).returncode == 1


def test_write_failures_log_one_traceback_per_streak(tmp_path, caplog):
    beat = hb.Heartbeat(tmp_path / "missing-dir" / "hb", lambda: True,
                        interval_seconds=0.01, startup_interval_seconds=0.01)
    beat._thread.start()  # start()는 표지를 쓰다 실패하므로(fail-fast) 스레드만 돌린다.
    try:
        assert wait_for(lambda: beat.write_failures >= 5)
    finally:
        beat.stop(timeout=2)
    assert sum("heartbeat write failed" in r.getMessage() for r in caplog.records) == 1
    with pytest.raises(OSError):
        hb.Heartbeat(tmp_path / "missing-dir" / "hb", lambda: True).start()


def test_console_script_return_values_follow_sys_exit_rules():
    assert hb._exit_code(None) == 0 and hb._exit_code(3) == 3 and hb._exit_code(True) == 1
    assert hb._exit_code("boom") == 1


def test_timeout_seconds_is_rejected_with_probe_and_check_rejects_a_target():
    with pytest.raises(SystemExit):
        hb.main(["run", "--file", "x", "--probe", "m:f", "--timeout-seconds", "2", "--", "x"])
    with pytest.raises(SystemExit):
        hb.main(["check", "--file", "x", "--max-age", "1", "--", "x"])


@pytest.mark.parametrize("state", ["beat", "starting"])
def test_a_file_left_by_a_previous_container_run_never_escalates(tmp_path, state):
    """리뷰 P1 재현: /tmp는 재시작을 넘어 남고 init: true 아래 writer PID는 매번 7이다.

    앞 실행이 BOOTTIME 1000에 쓴 파일이 남은 채 새 실행(PID 1이 5000에 시작)의 entrypoint가
    preflight를 도는 동안 첫 healthcheck가 오면, 나이(4000 s)가 escalation 문턱을 넘어도 새 writer를
    죽이지 않는다. 새 실행이 표지를 쓴 뒤부터는 평소대로 판정한다.
    """
    path = tmp_path / "hb"
    _state_file(path, state, 1000.0, pid=7)
    killed = []
    kwargs = dict(escalate_after=600, escalate_never_healthy_after=1800,
                  pid1_started=lambda: 5000.0, kill=lambda pid, sig: killed.append(pid))
    for now in (5005.0, 5010.0, 9000.0):
        assert hb.check_heartbeat(path, 120, boottime=FakeBoot(now), **kwargs) == 1
    assert killed == []
    _state_file(path, "beat", 5004.0, pid=7)  # 이번 실행의 writer가 쓴 파일
    assert hb.check_heartbeat(path, 120, boottime=FakeBoot(5100.0), **kwargs) == 0
    assert hb.check_heartbeat(path, 120, boottime=FakeBoot(5700.0), **kwargs) == 1
    assert killed == [7]


def test_a_file_written_just_after_pid1_started_is_this_run(tmp_path):
    path = tmp_path / "hb"
    _state_file(path, "starting", 4999.0)  # tick 반올림 여유 안
    killed = []
    assert hb.check_heartbeat(path, 120, escalate_never_healthy_after=1800,
                              boottime=FakeBoot(7000.0), pid1_started=lambda: 5000.0,
                              kill=lambda pid, sig: killed.append(pid)) == 1
    assert killed == [4242]


def test_a_reused_pid_is_not_killed(tmp_path):
    path = tmp_path / "hb"
    _state_file(path, "beat", 0.0)
    killed = []
    assert hb.check_heartbeat(path, 120, escalate_after=600, boottime=FakeBoot(9999),
                              is_writer=lambda pid: False,
                              kill=lambda pid, sig: killed.append(pid)) == 1
    assert killed == []


@pytest.mark.skipif(not LINUX, reason="SC_CLK_TCK가 필요하다.")
def test_pid1_start_parses_proc_stat_with_spaces_in_comm(tmp_path, monkeypatch):
    stat = tmp_path / "stat"
    fields = ["S"] + [str(n) for n in range(4, 22)] + ["12345"] + ["0"] * 30
    stat.write_text("1 (tini (x) y) " + " ".join(fields) + "\n")
    monkeypatch.undo()
    assert hb._pid1_started_boottime(str(stat)) == 12345 / os.sysconf("SC_CLK_TCK")
    assert hb._pid1_started_boottime(str(tmp_path / "missing")) is None


@pytest.mark.skipif(not LINUX, reason="/proc가 필요하다.")
def test_real_pid1_start_and_writer_cmdline_are_readable(monkeypatch):
    monkeypatch.undo()
    started = hb._pid1_started_boottime()
    assert started is not None and 0 <= started <= hb._boottime()
    assert hb._is_heartbeat_writer(os.getpid()) is False  # pytest는 heartbeat 래퍼가 아니다.
    assert hb._is_heartbeat_writer(2**22 + 1) is True  # 없는 PID: 막지 않고 kill이 ESRCH로 끝난다.


@pytest.mark.parametrize("state", ["beat", "starting"])
def test_a_file_from_before_a_host_reboot_never_escalates(tmp_path, state):
    """리뷰 P2: 재부팅 뒤 BOOTTIME이 0부터 다시 세면 앞 부팅의 파일은 '미래'에 쓰인 것으로 보인다.

    PID 1 시작 시각을 읽지 못해도(``None``) 나이가 음수라 0으로 잘려 신선해 보이거나, 엉뚱한 PID를
    죽이지 않도록 unhealthy(1)만 돌려준다. 여유(2초) 안의 미세한 앞섬은 이번 부팅으로 본다.
    """
    path = tmp_path / "hb"
    _state_file(path, state, 900_000.0, pid=7)  # 앞 부팅에서 오래 돈 writer
    killed = []
    kwargs = dict(escalate_after=600, escalate_never_healthy_after=1800,
                  pid1_started=lambda: None, kill=lambda pid, sig: killed.append(pid))
    for now in (30.0, 5_000.0):
        assert hb.check_heartbeat(path, 120, boottime=FakeBoot(now), **kwargs) == 1
    assert killed == []
    _state_file(path, "beat", 101.0)
    assert hb.check_heartbeat(path, 120, boottime=FakeBoot(100.0), **kwargs) == 0
