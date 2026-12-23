# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""수집 부하의 평소 범위와 프로세스 측정 시험. 표는 `tests/ops`에서 본다."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from kortravelcommon import collection_sampler
from kortravelcommon.collection_load import LoadSample, unusual_fields, usual_range
from kortravelcommon.collection_sampler import CollectionSampler

linux = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="/proc 필요")


def test_usual_range_ignores_one_spike_and_small_noise() -> None:
    assert usual_range([10, 11, 12, 13]) is None
    steady = usual_range([100.0] * 9 + [900.0])
    assert steady is not None and (steady.typical, steady.high) == (100.0, 125.0)
    wide = usual_range([80, 90, 100, 110, 120])
    assert wide is not None and wide.high == pytest.approx(100 + 3 * 10 * 1.4826)


def test_unusual_fields_need_history_and_a_meaningful_size() -> None:
    history = [{"wall_seconds": 700.0, "cpu_seconds": 1.0} for _ in range(6)]
    latest = {"wall_seconds": 1440.0, "cpu_seconds": 30.0}
    assert list(unusual_fields(latest, history)) == ["wall_seconds"]
    assert unusual_fields(latest, history[:3]) == {}
    assert unusual_fields({"wall_seconds": 720.0}, history) == {}


class Recorder(CollectionSampler):
    """DB 대신 마지막 표본을 모은다."""

    def __init__(self, folder: Path, clock) -> None:  # noqa: ANN001
        super().__init__(lambda: None, (None, None), folder=folder, clock=clock)
        self.saved: list[list[LoadSample]] = []
        self.fail = False

    def _save(self, now: float) -> None:
        if self.fail:
            raise OSError
        self.saved.append([run.sample() for run in (*self._ended, *self._runs.values())])


WORKER = """
import subprocess, sys, time
data = bytearray(60 * 1024 * 1024)
child = subprocess.Popen([sys.executable, "-c", "b = bytearray(40 << 20)\\nwhile True: pass"])
print("ready", flush=True)
sys.stdin.readline()
child.kill(); child.wait()
"""


@linux
def test_sampler_adds_up_one_run_tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(collection_sampler, "marker_dir", lambda: tmp_path)
    clock = [0.0]
    sampler = Recorder(tmp_path, lambda: clock[0])
    sampler.tick()
    assert sampler.saved == []
    worker = subprocess.Popen(
        [sys.executable, "-c", WORKER], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    )
    try:
        assert worker.stdout is not None and worker.stdin is not None
        worker.stdout.readline()
        own = collection_sampler._stat(Path("/proc"), worker.pid)
        assert own is not None
        marker = tmp_path / f"{worker.pid}.json"
        body = {"run_id": "r" * 36, "job_name": "ferry", "started_ticks": own.started_ticks}
        marker.write_text(json.dumps(body))
        stale = tmp_path / "1.json"
        stale.write_text(json.dumps(body | {"started_ticks": -1}))
        for step in range(4):
            clock[0] = step * 5.0
            sampler.tick()
            time.sleep(0.3)
        assert not stale.exists()
        assert len(sampler.saved) == 2  # 0초와 15초. 화면을 보지 않으면 15초마다 쓴다.
        running = sampler.saved[-1][0]
        assert running.job_name == "ferry" and not running.finished and running.samples == 4
        assert running.peak_rss_bytes > 95 * 1024**2
        assert running.cpu_seconds > 0.5
        assert abs(running.started_at.timestamp() - time.time()) < 30
        sampler._watched = True
        clock[0] = 20.0
        sampler.tick()
        assert len(sampler.saved) == 3
        worker.stdin.write(b"\n")
        worker.stdin.flush()
        worker.wait(10)
        # 끝난 뒤 DB가 끊겨 있어도 마지막 값을 다음 차례에 저장한다.
        sampler.fail, clock[0] = True, 40.0
        with pytest.raises(OSError):
            sampler.tick()
        sampler.fail, clock[0] = False, 60.0
        sampler.tick()
        last = sampler.saved[-1][0]
        assert last.finished and last.now_rss_bytes == 0
        assert last.cpu_seconds >= running.cpu_seconds
        assert not marker.exists()
        count = len(sampler.saved)
        clock[0] = 100.0
        sampler.tick()
        assert len(sampler.saved) == count
    finally:
        worker.kill()
        worker.wait()


NESTED = """
import multiprocessing, sys
from pathlib import Path
from kortravelcommon import collection_sampler
def step(folder):
    collection_sampler.marker_dir = lambda: Path(folder)
    assert collection_sampler.mark_current_run("run-1", "job-1")
def run(folder):
    ctx = multiprocessing.get_context("spawn")
    p = ctx.Process(target=step, args=(folder,)); p.start(); p.join(); assert p.exitcode == 0
    print(multiprocessing.current_process().pid, flush=True)
if __name__ == "__main__":
    ctx = multiprocessing.get_context("spawn")
    p = ctx.Process(target=run, args=(sys.argv[1],)); p.start(); p.join(); sys.exit(p.exitcode)
"""


@linux
def test_mark_uses_the_top_run_worker(tmp_path: Path) -> None:
    script = tmp_path / "nested.py"
    script.write_text(NESTED)
    folder = tmp_path / "marks"
    source = str(Path(collection_sampler.__file__).parents[1])
    done = subprocess.run(
        [sys.executable, str(script), str(folder)], capture_output=True, text=True, timeout=60,
        env={**os.environ, "PYTHONPATH": source}, check=True,
    )
    marks = list(folder.iterdir())
    assert [path.stem for path in marks] == [done.stdout.strip()]
    assert json.loads(marks[0].read_text())["run_id"] == "run-1"
    assert folder.stat().st_mode & 0o077 == 0


@linux
def test_only_the_code_server_starts_the_thread() -> None:
    def engine() -> None:
        raise AssertionError

    assert collection_sampler.start_collection_sampler(engine, (None, None)) is None
    stop = collection_sampler.start_collection_sampler(
        engine, (None, None), is_code_server=lambda: True
    )
    assert stop is not None
    stop.set()
