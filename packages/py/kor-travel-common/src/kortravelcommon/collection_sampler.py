# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""코드 위치 프로세스 안에서 수집 실행의 CPU, 메모리, 디스크, DB 사용을 잰다(Linux 전용).

``DefaultRunLauncher``에서 실행은 code server의 자식 프로세스다. 그래서 code server 하나가 자기
자식만 재면 되고, 새 포트나 권한이 필요 없다. 실행이 강제로 죽어도 마지막까지 잰 값이 남는다.

앱이 할 일은 둘이다::

    # 코드 위치 모듈. code server가 아니면 아무 일도 하지 않는다.
    start_collection_sampler(engine_factory, collection_load_tables(metadata))

    # 실행이 시작될 때 한 번(DB 자원을 만드는 곳). DB 연결의 application_name도 이미
    # ``dagster-run:<run_id 앞 8자>``여야 한다.
    mark_current_run(context.run_id, context.job_name)

간격은 `/proc` 읽기가 5초, DB 쓰기가 15초다. 실시간 화면을 보는 동안만 DB 쓰기도 5초다. 도는 실행이
없으면 DB에 연결하지 않는다. 측정 실패는 로그만 남기고 수집에 영향을 주지 않는다.
"""

from __future__ import annotations

import contextlib
import json
import logging
import os
import stat
import tempfile
import threading
import time
from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .collection_load import LoadSample, save_samples
from .process_role import is_code_server_process

if TYPE_CHECKING:  # pragma: no cover
    from sqlalchemy import Connection, Engine, Table

__all__ = ["CollectionSampler", "mark_current_run", "start_collection_sampler"]

_LOG = logging.getLogger(__name__)
_RUN_WORKER = b"from multiprocessing.spawn import spawn_main"
_APPLICATION_PREFIX = "dagster-run:"
SCAN_SECONDS = 5.0
SAVE_SECONDS = 15.0


def marker_dir() -> Path:
    return Path(tempfile.gettempdir()) / f"kt-collection-runs-{os.getuid()}"


# /proc ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class _Process:
    pid: int
    parent: int
    started_ticks: int
    cpu_ticks: int
    """이 프로세스와 이미 끝난 자식이 쓴 CPU. 살아 있는 자식은 따로 센다."""


def _stat(proc: Path, pid: int) -> _Process | None:
    try:
        fields = (proc / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()
        return _Process(pid, int(fields[1]), int(fields[19]), sum(map(int, fields[11:15])))
    except (OSError, ValueError, IndexError):
        return None


def _numbers(path: Path, names: Mapping[str, int]) -> dict[str, int]:
    """``이름: 값`` 줄에서 필요한 값만 읽는다. 읽지 못하면 빈 dict다."""
    found = {}
    try:
        for line in path.read_text().splitlines():
            name, _, rest = line.partition(":")
            if name in names:
                found[name] = int(rest.split()[0]) * names[name]
    except (OSError, ValueError, IndexError):
        pass
    return found


def _is_run_worker(proc: Path, pid: int) -> bool:
    try:
        words = (proc / str(pid) / "cmdline").read_bytes().split(b"\0")
    except OSError:
        return False
    return any(word.startswith(_RUN_WORKER) for word in words)


def _run_root(proc: Path, pid: int) -> _Process | None:
    """``pid``의 조상 가운데 가장 위의 run worker. multiprocess step도 자기 실행에 묶인다."""
    own = current = _stat(proc, pid)
    root = None
    while current is not None and current.pid > 1:
        if _is_run_worker(proc, current.pid):
            root = current
        current = _stat(proc, current.parent)
    return root or own


def mark_current_run(run_id: str, job_name: str, *, proc: Path = Path("/proc")) -> bool:
    """이 프로세스가 어느 실행인지 code server에 알린다. 측정할 수 없는 곳에서는 ``False``다."""
    try:
        root = _run_root(proc, os.getpid())
        if root is None:
            return False
        folder = marker_dir()
        folder.mkdir(mode=0o700, exist_ok=True)
        info = folder.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
            return False
        body = {"run_id": run_id, "job_name": job_name, "started_ticks": root.started_ticks}
        temporary = folder / f".{root.pid}.{os.getpid()}"
        temporary.write_text(json.dumps(body))
        temporary.replace(folder / f"{root.pid}.json")
        return True
    except (OSError, AttributeError):
        # AttributeError: Windows에는 getuid가 없다. 개발 PC의 단독 실행은 재지 않는다.
        _LOG.debug("수집 실행 표시를 남기지 못했습니다.", exc_info=True)
        return False


# 실행별 합계 -----------------------------------------------------------------------
@dataclass(slots=True)
class _Run:
    run_id: str
    job_name: str
    started_ticks: int
    started_at: datetime
    samples: int = 0
    cpu: float = 0.0
    peak_rss: int = 0
    rss: int = 0
    read: int = 0
    write: int = 0
    cpu_rate: float = 0.0
    read_rate: float = 0.0
    write_rate: float = 0.0
    scanned: float | None = None
    db_sampled: float | None = None
    db_active: float = 0.0
    db_lock: float = 0.0
    db_counters: dict[tuple[int, Any], tuple[int, int]] = field(default_factory=dict)
    sessions: tuple[int, int, int] = (0, 0, 0)
    finished: bool = False

    def sample(self) -> LoadSample:
        counters = self.db_counters.values()
        return LoadSample(
            run_id=self.run_id, job_name=self.job_name, started_at=self.started_at,
            finished=self.finished, samples=self.samples, cpu_seconds=self.cpu,
            peak_rss_bytes=self.peak_rss, read_bytes=self.read, write_bytes=self.write,
            db_active_seconds=self.db_active, db_lock_seconds=self.db_lock,
            db_read_bytes=sum(c[0] for c in counters), db_wal_bytes=sum(c[1] for c in counters),
            now_cpu_cores=self.cpu_rate, now_rss_bytes=self.rss,
            now_read_per_second=self.read_rate, now_write_per_second=self.write_rate,
            now_db_sessions=self.sessions[0], now_db_active=self.sessions[1],
            now_db_waiting=self.sessions[2],
        )


_SESSIONS = """
SELECT a.application_name AS name, a.pid, a.backend_start,
       a.state = 'active' AS active,
       a.state = 'active' AND a.wait_event_type = 'Lock' AS waiting,
       (SELECT coalesce(sum(read_bytes), 0)::bigint FROM pg_stat_get_backend_io(a.pid)) AS read,
       (SELECT coalesce(wal_bytes, 0)::bigint FROM pg_stat_get_backend_wal(a.pid)) AS wal
FROM pg_stat_activity a
WHERE a.datname = current_database() AND a.usename = current_user
  AND a.application_name = ANY(:names)
"""


class CollectionSampler:
    """`tick`을 5초마다 부른다. 상태는 메모리에만 있고 스레드 하나에서만 쓴다."""

    def __init__(
        self,
        engine: Callable[[], Engine],
        tables: tuple[Table, Table],
        *,
        proc: Path = Path("/proc"),
        folder: Path | None = None,
        server_pid: int | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._engine, self._tables, self._proc, self._clock = engine, tables, proc, clock
        self._folder = marker_dir() if folder is None else folder
        self._server = os.getpid() if server_pid is None else server_pid
        self._hertz = os.sysconf("SC_CLK_TCK")
        self._runs: dict[int, _Run] = {}
        # 끝났지만 아직 저장하지 못한 실행. DB가 오래 끊겨도 메모리가 계속 늘지 않게 100개만 둔다.
        self._ended: deque[_Run] = deque(maxlen=100)
        self._saved: float | None = None
        self._watched = False

    def tick(self) -> None:
        now = self._clock()
        self._scan(now)
        if not self._runs and not self._ended:
            self._watched = False
            return
        wait = SCAN_SECONDS if self._watched else SAVE_SECONDS
        if self._saved is not None and now - self._saved < wait - 0.5:
            return
        self._saved = now
        self._save(now)
        self._ended.clear()

    # /proc
    def _scan(self, now: float) -> None:
        processes = {}
        for entry in os.listdir(self._proc):
            if entry.isdigit() and (found := _stat(self._proc, int(entry))) is not None:
                processes[found.pid] = found
        children: dict[int, list[int]] = {}
        for process in processes.values():
            children.setdefault(process.parent, []).append(process.pid)
        mine = self._tree(children, self._server)
        for pid, run in list(self._runs.items()):
            root = processes.get(pid)
            if root is None or root.started_ticks != run.started_ticks:
                run.finished = True
                run.cpu_rate = run.read_rate = run.write_rate = 0.0
                run.rss, run.sessions = 0, (0, 0, 0)
                self._ended.append(self._runs.pop(pid))
        self._find_new(processes, mine)
        for pid, run in self._runs.items():
            self._measure(run, [processes[p] for p in self._tree(children, pid)], now)

    @staticmethod
    def _tree(children: Mapping[int, list[int]], root: int) -> set[int]:
        found, waiting = {root}, [root]
        while waiting:
            for child in children.get(waiting.pop(), ()):
                if child not in found:
                    found.add(child)
                    waiting.append(child)
        return found

    def _find_new(self, processes: Mapping[int, _Process], mine: set[int]) -> None:
        try:
            markers = [path for path in self._folder.iterdir() if path.suffix == ".json"]
        except OSError:
            return
        for path in markers:
            try:
                pid, body = int(path.stem), json.loads(path.read_text())
                ticks = int(body["started_ticks"])
                run_id, job_name = str(body["run_id"])[:36], str(body["job_name"])[:200]
            except (OSError, ValueError, KeyError, TypeError):
                continue
            process = processes.get(pid)
            if process is None or process.started_ticks != ticks:
                # 끝난 실행의 표시. 같은 번호를 새 프로세스가 받아도 시작 시각이 다르다.
                with contextlib.suppress(OSError):
                    path.unlink()
            elif pid in mine and pid != self._server and pid not in self._runs:
                self._runs[pid] = _Run(run_id, job_name, ticks, self._started_at(ticks))

    def _started_at(self, ticks: int) -> datetime:
        uptime = float((self._proc / "uptime").read_text().split()[0])
        return datetime.fromtimestamp(time.time() - uptime + ticks / self._hertz, UTC)

    def _measure(self, run: _Run, processes: list[_Process], now: float) -> None:
        cpu = sum(p.cpu_ticks for p in processes) / self._hertz
        rss = read = write = 0
        for process in processes:
            folder = self._proc / str(process.pid)
            rss += _numbers(folder / "status", {"VmRSS": 1024}).get("VmRSS", 0)
            io = _numbers(folder / "io", {"read_bytes": 1, "write_bytes": 1})
            read += io.get("read_bytes", 0)
            write += io.get("write_bytes", 0)
        # 프로세스가 끝나는 순간에는 부모에 합쳐지기 전이라 합이 잠깐 줄 수 있다. 줄이지 않는다.
        cpu, read, write = max(cpu, run.cpu), max(read, run.read), max(write, run.write)
        if run.scanned is not None and now > run.scanned:
            seconds = now - run.scanned
            run.cpu_rate = (cpu - run.cpu) / seconds
            run.read_rate = (read - run.read) / seconds
            run.write_rate = (write - run.write) / seconds
        run.cpu, run.read, run.write, run.rss, run.scanned = cpu, read, write, rss, now
        run.peak_rss = max(run.peak_rss, rss)
        run.samples += 1

    # DB
    def _save(self, now: float) -> None:
        from sqlalchemy import text

        with self._engine().begin() as conn:
            conn.execute(text("SET LOCAL statement_timeout = '3s'"))
            conn.execute(text("SET LOCAL lock_timeout = '1s'"))
            self._read_sessions(conn, now)
            samples = [run.sample() for run in (*self._ended, *self._runs.values())]
            self._watched = save_samples(conn, self._tables, samples)

    def _read_sessions(self, conn: Connection, now: float) -> None:
        from sqlalchemy import text

        by_name = {
            _APPLICATION_PREFIX + run.run_id[:8]: run
            for run in self._runs.values()
        }
        if not by_name:
            return
        counts = {name: [0, 0, 0] for name in by_name}
        for row in conn.execute(text(_SESSIONS), {"names": list(by_name)}).mappings():
            run, count = by_name[row["name"]], counts[row["name"]]
            count[0] += 1
            count[1] += bool(row["active"])
            count[2] += bool(row["waiting"])
            key = (row["pid"], row["backend_start"])
            run.db_counters[key] = (row["read"] or 0, row["wal"] or 0)
        for name, run in by_name.items():
            total, active, waiting = counts[name]
            run.sessions = (total, active, waiting)
            # 앞선 표본이 없으면 셀 수 없다. 오래 끊겼으면 그 사이를 다 일로 치지 않는다.
            elapsed = 0.0 if run.db_sampled is None else min(now - run.db_sampled, 30.0)
            run.db_sampled = now
            run.db_active += active * elapsed
            run.db_lock += waiting * elapsed


def _loop(sampler: CollectionSampler, stop: threading.Event) -> None:
    failing: str | None = None
    while not stop.wait(SCAN_SECONDS):
        try:
            sampler.tick()
            failing = None
        except Exception as error:  # noqa: BLE001 - 측정 실패가 code server를 멈추면 안 된다.
            kind = type(error).__name__
            if kind != failing:
                # 접속 정보가 섞일 수 있어 예외 원문은 남기지 않는다.
                _LOG.warning("수집 부하를 재지 못했습니다(%s). 계속 다시 시도합니다.", kind)
                failing = kind


def start_collection_sampler(
    engine: Callable[[], Engine],
    tables: tuple[Table, Table],
    *,
    is_code_server: Callable[[], bool] = is_code_server_process,
) -> threading.Event | None:
    """code server에서만 측정 스레드를 띄운다. 돌려준 ``Event``를 켜면 멈춘다.

    ``engine``은 앱 DB의 동기 연결이며 첫 실행이 돌 때 처음 부른다. 연결 하나면 된다.
    """
    if not is_code_server() or not os.path.isdir("/proc/self"):
        return None
    stop = threading.Event()
    sampler = CollectionSampler(engine, tables)
    threading.Thread(
        target=_loop, args=(sampler, stop), name="kortravelcommon-collection-sampler", daemon=True
    ).start()
    return stop
