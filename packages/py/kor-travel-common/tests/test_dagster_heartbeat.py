# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""code server heartbeat probe — 옛 inline probe(Manager x-dagster-code-server-probe)와 같다."""

import threading
import time

import pytest

from kortravelcommon import dagster_heartbeat as dh


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def make(kinds, *, in_flight=False, reap=None, location="loc"):
    clock = Clock()
    killed = []
    results = iter(kinds)
    probe = dh.CodeServerProbe(
        1234, location,
        check=lambda port: next(results),
        in_flight=lambda: in_flight,
        terminate=lambda: killed.append(clock.now),
        reap=reap or (lambda location, since: []),
        since=lambda: 0.0,
        clock=clock,
        wall=clock,
    )
    return probe, clock, killed


def run(probe, clock, steps, every=30):
    out = []
    for _ in range(steps):
        out.append(probe())
        clock.now += every
    return out


def test_argv_parsing_matches_the_old_reaper_rules():
    argv = ["dagster", "code-server", "start", "-h", "127.0.0.1", "-p", "12306",
            "-m", "app.defs", "--location-name", "kor-travel-transport"]
    assert dh.port_from_argv(argv) == 12306
    assert dh.location_from_argv(argv) == "kor-travel-transport"
    assert dh.location_from_argv(["x", "--module-name=pkg.defs"]) == "pkg.defs"
    assert dh.location_from_argv(["x", "-l", "a", "-m", "b"]) == "a"
    assert dh.location_from_argv(["x"]) is None
    assert dh.port_from_argv(["x", "--port=14005"]) == 14005
    with pytest.raises(ValueError):
        dh.port_from_argv(["x", "-p", "nope"])


def test_proxy_failure_before_first_healthy_neither_counts_nor_kills():
    probe, clock, killed = make(["proxy:timeout"] * 200)
    assert run(probe, clock, 200) == [False] * 200
    assert probe.count == 0 and killed == []


def test_success_refreshes_and_resets_the_failure_streak():
    probe, clock, killed = make([None, "load error", "load error", None, "load error"])
    assert run(probe, clock, 5) == [True, False, False, True, False]
    assert probe.count == 1 and killed == []


@pytest.mark.parametrize(("kind", "seen", "threshold"), [
    ("load error", True, 90),
    ("StatusCode.UNAVAILABLE", True, 90),
    ("timeout", True, 300),
    ("timeout", False, 1800),
])
def test_kills_pid1_only_after_three_failures_and_the_kind_threshold(kind, seen, threshold):
    kinds = ([None] if seen else []) + [kind] * 200
    probe, clock, killed = make(kinds)
    run(probe, clock, 1 if seen else 0)
    start = clock.now
    while not killed and clock.now - start < 4000:
        probe()
        clock.now += 30
    assert killed, kind
    elapsed = killed[0] - start
    assert elapsed == max(60, -(-threshold // 30) * 30)
    assert probe.count >= 3


def test_proxy_failure_after_healthy_counts_as_child_failure():
    probe, clock, killed = make([None] + ["proxy:StatusCode.UNAVAILABLE"] * 10)
    run(probe, clock, 6)
    assert killed and killed[0] - 1030 >= 90


def test_run_worker_blocks_the_kill_until_the_two_hour_ceiling():
    probe, clock, killed = make([None] + ["timeout"] * 400, in_flight=True)
    run(probe, clock, 1)
    start = clock.now
    run(probe, clock, 245)
    assert killed and 7200 <= killed[0] - start < 7230


def test_load_error_has_no_ceiling_while_runs_are_in_flight():
    probe, clock, killed = make([None] + ["load error"] * 400, in_flight=True)
    run(probe, clock, 400)
    assert killed == []


def test_load_error_clears_the_unreachable_window():
    kinds = [None] + ["StatusCode.UNAVAILABLE", "StatusCode.UNAVAILABLE", "load error",
                      "StatusCode.UNAVAILABLE"]
    probe, clock, killed = make(kinds, in_flight=True)
    run(probe, clock, 5)
    assert probe.down == clock.now - 30  # 마지막 닿지 못함부터 새 구간


@pytest.mark.parametrize("seen_healthy", [False, True])
def test_non_grpc_exceptions_fail_without_counting_toward_the_kill(seen_healthy):
    """import 실패 같은 설정 오류는 재시작해도 고쳐지지 않는다 — 세지 않는다(재시작 고리 방지)."""
    killed = []

    def boom(port):
        raise ModuleNotFoundError("grpc")

    clock = Clock()
    probe = dh.CodeServerProbe(1, "loc", check=boom, in_flight=lambda: False,
                               terminate=lambda: killed.append(1), reap=lambda *a: [],
                               since=lambda: 0.0, clock=clock)
    probe.seen_healthy = seen_healthy
    for _ in range(200):
        assert probe() is False
        clock.now += 30
    assert probe.count == 0 and killed == []


def test_location_and_port_are_read_after_the_dagster_subcommand():
    argv = ["-m", "dagster", "code-server", "start", "-p", "1234", "-m", "pkg.defs"]
    assert dh.location_from_argv(argv) == "pkg.defs"
    assert dh.port_from_argv(argv) == 1234
    assert dh.location_from_argv(["python", "-m", "dagster", "api", "grpc", "-m", "x.y"]) == "x.y"


def wait_for(predicate, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and not predicate():
        time.sleep(0.01)
    return predicate()


def test_orphan_reaper_runs_once_after_first_healthy_and_retries_after_failure():
    calls = []
    fail_first = threading.Event()

    def reap(location, since):
        calls.append((location, since))
        if not fail_first.is_set():
            fail_first.set()
            raise RuntimeError("db down")
        return ["run-1"]

    probe, clock, _ = make([None] * 30, reap=reap)
    assert probe() is True
    assert wait_for(lambda: len(calls) == 1 and not probe._reaper.is_alive())
    assert not probe.reaped
    clock.now += 60
    probe()  # 5분 안에는 다시 하지 않는다.
    assert len(calls) == 1
    clock.now += 300
    probe()
    assert wait_for(lambda: probe.reaped)
    assert calls == [("loc", 0.0), ("loc", 0.0)]
    clock.now += 600
    probe()
    assert len(calls) == 2


def test_reaper_without_location_does_nothing():
    calls = []
    probe, _clock, _ = make([None], reap=lambda *a: calls.append(a) or [], location=None)
    probe()
    assert wait_for(lambda: probe.reaped)
    assert calls == []


def test_real_grpc_check_kinds():
    from test_grpc_health import server

    with server() as (port, _calls):
        assert dh._grpc_check(port) is None
    with server(raw=b"...SerializableErrorInfo...") as (port, _calls):
        assert dh._grpc_check(port) == "load error"
    with server(serving=False) as (port, _calls):
        assert dh._grpc_check(port) == "proxy:NOT_SERVING"


def test_runs_in_flight_matches_an_argv_word_prefix(tmp_path):
    (tmp_path / "12").mkdir()
    (tmp_path / "12" / "cmdline").write_bytes(
        b"python\0-c\0from multiprocessing.spawn import spawn_main; x\0"
    )
    (tmp_path / "13").mkdir()
    (tmp_path / "13" / "cmdline").write_bytes(
        b"python\0-c\0print('from multiprocessing.spawn import spawn_main')\0"
    )
    assert dh.runs_in_flight(str(tmp_path))
    (tmp_path / "12" / "cmdline").write_bytes(b"dagster\0api\0grpc\0")
    assert not dh.runs_in_flight(str(tmp_path))
