# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""컨테이너 재시작으로 유실된 native 실행의 명시적 정산. health에서는 호출하지 않는다.

고아 run을 닫는 곳은 둘이다 — code server heartbeat의 `reap_orphan_runs`(프로세스마다 한 번)와
`native_incarnation_recovery_sensor`(60초마다). 둘 다 `close_orphan_run` 하나로 닫는다: run마다
PostgreSQL advisory lock(`ORPHAN_CLOSE_LOCK_CLASS`, Dagster run storage 연결)을 기다리지 않고 잡고,
잡은 뒤 run을 다시 읽어 아직 같은 시작 시각의 STARTED이고 호출자 판정을 통과할 때만
`report_run_failed`를 부른다. 잠금을 못 잡으면(다른 쪽이 닫는 중) 건너뛴다 — 같은 run에 실패
이벤트가 두 번 쌓이지 않는다(compare-and-set). 잠금은 run storage가 PostgreSQL일 때만 걸린다.
SQLite·메모리 storage(개발·시험)는 다시 읽기만 한다.
결정 기록: `docs/architecture/dagster-orphan-runs.md`.
"""

import ctypes
import json
import logging
import math
import os
import stat
import sys
import time
import uuid
import zlib
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path

_CLOCK_DRIFT_SECONDS = 1.0
#: 고아 run 정산 advisory lock의 class 키('ktor'). 두 번째 키는 run id의 CRC32(int4).
ORPHAN_CLOSE_LOCK_CLASS = 0x6B746F72
_LOG = logging.getLogger("kortravelcommon.dagster_recovery")
_WARNED_NO_LOCK = False


@dataclass(frozen=True)
class ContainerIncarnation:
    """검증된 컨테이너 init과 동기화된 Linux clock의 관측값."""

    boot_id: str
    pid1_start_ticks: int
    ticks_per_second: int
    boot_epoch: float
    clock_error_seconds: float

    def __post_init__(self):
        if str(uuid.UUID(self.boot_id)) != self.boot_id:
            raise ValueError("boot ID가 유효하지 않습니다.")
        if any(
            type(v) is not int or v <= 0 for v in (self.pid1_start_ticks, self.ticks_per_second)
        ):
            raise ValueError("PID1 시작 tick이 유효하지 않습니다.")
        if any(
            type(v) not in (int, float) or not math.isfinite(v)
            for v in (self.boot_epoch, self.clock_error_seconds)
        ):
            raise ValueError("clock 관측이 유효하지 않습니다.")
        if self.boot_epoch <= 0 or not 0 <= self.clock_error_seconds <= 1:
            raise ValueError("clock 오차를 신뢰할 수 없습니다.")

    @property
    def identity(self):
        return self.boot_id, self.pid1_start_ticks, self.ticks_per_second

    @property
    def started_at_lower_bound(self):
        return (
            self.boot_epoch
            + self.pid1_start_ticks / self.ticks_per_second
            - self.clock_error_seconds
            - _CLOCK_DRIFT_SECONDS
        )


def _ntp_error_seconds():
    # Linux 64-bit timex ABI에서 modes=0은 조회만 한다. 다른 ABI는 추정하지 않는다.
    if sys.platform != "linux" or ctypes.sizeof(ctypes.c_long) != 8:
        raise OSError("지원되지 않는 clock ABI입니다.")

    class Timeval(ctypes.Structure):
        _fields_ = [("tv_sec", ctypes.c_long), ("tv_usec", ctypes.c_long)]

    class Timex(ctypes.Structure):
        _fields_ = [
            ("modes", ctypes.c_uint),
            ("offset", ctypes.c_long),
            ("freq", ctypes.c_long),
            ("maxerror", ctypes.c_long),
            ("esterror", ctypes.c_long),
            ("status", ctypes.c_int),
            ("constant", ctypes.c_long),
            ("precision", ctypes.c_long),
            ("tolerance", ctypes.c_long),
            ("time", Timeval),
            ("tick", ctypes.c_long),
            ("ppsfreq", ctypes.c_long),
            ("jitter", ctypes.c_long),
            ("shift", ctypes.c_int),
            ("stabil", ctypes.c_long),
            ("jitcnt", ctypes.c_long),
            ("calcnt", ctypes.c_long),
            ("errcnt", ctypes.c_long),
            ("stbcnt", ctypes.c_long),
            ("tai", ctypes.c_int),
            ("padding", ctypes.c_int * 11),
        ]

    if ctypes.sizeof(Timex) != 208:
        raise OSError("지원되지 않는 timex 크기입니다.")
    value = Timex()
    function = ctypes.CDLL(None, use_errno=True).adjtimex
    function.argtypes = [ctypes.POINTER(Timex)]
    function.restype = ctypes.c_int
    state = function(ctypes.byref(value))
    # leap 진행 중도 보류한다. STA_UNSYNC/STA_CLOCKERR·큰 오차는 정상으로 추정하지 않는다.
    if state != 0 or value.status & (0x40 | 0x1000) or not 0 <= value.maxerror <= 1_000_000:
        raise OSError("clock 동기화가 확인되지 않았습니다.")
    return value.maxerror / 1_000_000


def _clock_sample():
    before = time.clock_gettime(time.CLOCK_BOOTTIME)
    wall = time.time()
    after = time.clock_gettime(time.CLOCK_BOOTTIME)
    if after < before or after - before > 0.1:
        raise OSError("clock 표본의 불확실성이 큽니다.")
    return wall - (before + after) / 2, after


def _start_ticks(raw):
    pid, _, tail = raw.rpartition(")")
    if not pid.startswith("1 ("):
        raise ValueError("PID1 자료가 아닙니다.")
    ticks = int(tail.split()[19])
    if ticks <= 0:
        raise ValueError("PID1 시작 tick이 없습니다.")
    return ticks


def read_container_incarnation():
    """Docker private PID namespace의 Linux init만 읽는다. 불확실하면 None이다.

    host PID namespace를 공유하지 않는 신뢰된 code-server 배포가 선행 조건이다.
    이 함수는 컨테이너 보안 인증이나 과거 NTP 변경 이력을 증명하지 않는다.
    """
    try:
        marker = Path("/.dockerenv").lstat()
        if not stat.S_ISREG(marker.st_mode) or marker.st_uid != 0:
            return None
        proc = Path("/proc")
        if (proc / "1/ns/pid").readlink() != (proc / "self/ns/pid").readlink():
            return None
        group = (proc / "1/cgroup").read_bytes()
        if group != (proc / "self/cgroup").read_bytes() or not group.strip():
            return None
        boot = (proc / "sys/kernel/random/boot_id").read_text().strip()
        # PID1의 leader task를 명시한다. QEMU가 호출 스레드로 rewrite하는 경로는 쓰지 않는다.
        leader_stat = proc / "1/task/1/stat"
        ticks = _start_ticks(leader_stat.read_text())
        error = _ntp_error_seconds()
        epoch, uptime = _clock_sample()
        hz = os.sysconf("SC_CLK_TCK")
        btime = [
            row.split()[1]
            for row in (proc / "stat").read_text().splitlines()
            if row.startswith("btime ")
        ]
        if len(btime) != 1 or abs(epoch - int(btime[0])) > 2:
            return None
        epoch_after, _ = _clock_sample()
        if abs(epoch_after - epoch) > 0.1 or ticks / hz > uptime:
            return None
        if boot != (proc / "sys/kernel/random/boot_id").read_text().strip():
            return None
        if ticks != _start_ticks(leader_stat.read_text()):
            return None
        if group != (proc / "1/cgroup").read_bytes():
            return None
        return ContainerIncarnation(boot, ticks, hz, epoch, error)
    except (OSError, ValueError, AttributeError, IndexError, ZeroDivisionError):
        return None


def _cursor(anchor, after):
    return json.dumps(
        {
            "v": 1,
            "boot": anchor.boot_id,
            "ticks": anchor.pid1_start_ticks,
            "hz": anchor.ticks_per_second,
            "epoch": anchor.boot_epoch,
            "after": after,
        },
        sort_keys=True,
        separators=(",", ":"),
    )


def _decode_cursor(raw):
    if raw is None:
        return None
    value = json.loads(raw)
    if not isinstance(value, dict) or set(value) != {"v", "boot", "ticks", "hz", "epoch", "after"}:
        raise ValueError("복구 cursor 형식이 유효하지 않습니다.")
    if type(value["v"]) is not int or value["v"] != 1:
        raise ValueError("지원하지 않는 복구 cursor입니다.")
    ContainerIncarnation(value["boot"], value["ticks"], value["hz"], value["epoch"], 0)
    if value["after"] is not None and (
        type(value["after"]) is not str or not value["after"] or len(value["after"]) > 128
    ):
        raise ValueError("복구 page cursor가 유효하지 않습니다.")
    return value


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("중복된 launcher 연결 필드입니다.")
        result[key] = value
    return result


def _default_worker_origin(run):
    # DefaultRunLauncher.launch_run_from_grpc_client의 실제 전송 태그 형식만 허용한다.
    raw = run.tags.get(".dagster/grpc_info")
    if type(raw) is not str or len(raw) > 4096:
        return False
    try:
        info = json.loads(raw, object_pairs_hook=_unique_object)
    except (ValueError, TypeError):
        return False
    if type(info) is not dict:
        return False
    location = run.remote_job_origin.repository_origin.code_location_origin
    ssl = getattr(location, "use_ssl", None)
    if ssl is not None and type(ssl) is not bool:
        return False
    expected_ssl = ssl is True
    keys = {"host", "port"} if "port" in info else {"host", "socket"}
    if expected_ssl:
        keys.add("use_ssl")
    if set(info) != keys or ("use_ssl" in info and info["use_ssl"] is not True):
        return False
    host = getattr(location, "host", None)
    if type(host) is not str or not host or info.get("host") != host:
        return False
    port = getattr(location, "port", None)
    sock = getattr(location, "socket", None)
    if port is not None:
        return (
            type(port) is int
            and 1 <= port <= 65535
            and sock is None
            and type(info.get("port")) is int
            and info["port"] == port
        )
    return (
        type(sock) is str
        and bool(sock)
        and "port" not in info
        and type(info.get("socket")) is str
        and info["socket"] == sock
    )


def _owned(run, project, location_name, repository_name, repository_origin_id):
    origin = run.remote_job_origin
    if origin is None:
        return False
    repository = origin.repository_origin
    if (
        repository.get_id() != repository_origin_id
        or repository.code_location_origin.location_name != location_name
        or repository.repository_name != repository_name
        or origin.job_name != run.job_name
        or not _default_worker_origin(run)
    ):
        return False
    # 과거 project 무태그 run도 exact origin과 launcher 태그로 귀속한다.
    # 모순된 태그는 받아들이지 않는다.
    tags = run.tags
    return (
        tags.get("kortravelcommon/project", project) == project
        and tags.get("kortravelcommon/job", f"{project}/{run.job_name}")
        == f"{project}/{run.job_name}"
        and tags.get("dagster/code_location", location_name) == location_name
    )


def _candidate(
    record,
    anchor,
    grace,
    project,
    location,
    repository,
    repository_origin_id,
    started_status,
):
    return (
        record.dagster_run.status == started_status
        and type(record.start_time) in (int, float)
        and math.isfinite(record.start_time)
        and 0 < record.start_time < anchor.started_at_lower_bound - grace
        and _owned(record.dagster_run, project, location, repository, repository_origin_id)
    )


def _orphan_lock_key(run_id):
    value = zlib.crc32(run_id.encode("utf-8")) & 0xFFFF_FFFF
    return value - 2**32 if value >= 2**31 else value


@contextmanager
def _orphan_close_lock(instance, run_id):
    """run 하나의 정산 잠금. "held"(잡음)·"busy"(다른 쪽이 쥠)·"none"(PostgreSQL 아님)을 낸다."""
    storage = getattr(instance, "run_storage", None)
    connect = getattr(storage, "connect", None)
    if not callable(connect):
        _warn_no_lock(type(storage).__name__)
        yield "none"
        return
    with connect() as conn:
        dialect = getattr(getattr(conn, "dialect", None), "name", None)
        if dialect != "postgresql":
            if dialect != "sqlite":
                _warn_no_lock(str(dialect))
            yield "none"
            return
        from sqlalchemy import text

        params = {"cls": ORPHAN_CLOSE_LOCK_CLASS, "key": _orphan_lock_key(run_id)}
        acquired = conn.execute(
            text("SELECT pg_try_advisory_lock(CAST(:cls AS int4), CAST(:key AS int4))"), params
        ).scalar()
        if acquired is not True:
            yield "busy"
            return
        try:
            yield "held"
        finally:
            conn.execute(
                text("SELECT pg_advisory_unlock(CAST(:cls AS int4), CAST(:key AS int4))"), params
            )


def _warn_no_lock(kind):
    global _WARNED_NO_LOCK
    if not _WARNED_NO_LOCK:
        _WARNED_NO_LOCK = True
        _LOG.warning(
            "고아 run 정산 잠금을 쓸 수 없는 run storage(%s) — 다시 읽기만으로 닫는다"
            "(heartbeat reaper와 recovery sensor가 함께 돌면 실패 이벤트가 두 번 쌓일 수 있다)",
            kind,
        )


def close_orphan_run(instance, run_id, *, start_time, still_orphan, message, failure_data=None):
    return (
        close_orphan_run_outcome(
            instance, run_id, start_time=start_time, still_orphan=still_orphan,
            message=message, failure_data=failure_data,
        )
        == "closed"
    )


def close_orphan_run_outcome(
    instance, run_id, *, start_time, still_orphan, message, failure_data=None
):
    """고아 run 하나를 한 번만 실패로 닫는다(heartbeat reaper·recovery sensor 공용). 닫았으면 True.

    run별 advisory lock을 기다리지 않고 잡은 뒤(못 잡으면 False — 다른 정산기가 닫는 중) run을
    다시 읽는다. 시작 시각이 `start_time`과 같고 `still_orphan(record)`가 True일 때만
    `report_run_failed`를 부른다. 이미 끝난 run(다른 쪽이 먼저 닫음·정상 종료)은 건드리지 않는다.
    `still_orphan`은 상태(STARTED)를 포함해 호출자의 귀속 판정을 다시 한다.

    `close_orphan_run`은 닫았는지(bool)만, `close_orphan_run_outcome`은 "closed"·"skipped"
    (끝났거나 귀속이 바뀜)·"busy"(다른 정산기가 잠금을 쥠 — 나중에 다시 볼 것)를 돌려준다.
    """
    with _orphan_close_lock(instance, run_id) as lock:
        if lock == "busy":
            return "busy"
        current = instance.get_run_record_by_id(run_id)
        if current is None or current.start_time != start_time or not still_orphan(current):
            return "skipped"
        if failure_data is None:
            instance.report_run_failed(current.dagster_run, message)
        else:
            instance.report_run_failed(current.dagster_run, message, failure_data)
        return "closed"


def native_incarnation_recovery_sensor(
    *,
    name,
    project,
    location_name,
    repository_origin_id,
    repository_name="__repository__",
    grace_seconds=60,
    page_size=100,
    max_pages_per_tick=5,
):
    """native STARTED의 구 incarnation만 공식 실패 이벤트로 정산한다.

    기본 STOPPED이며 소비자 검증 후 활성화한다. RunRequest·kill·DB 직접 쓰기는 없다.
    최종 재조회와 공식 API 사이 외부 수동 terminal 쓰기는 원자 CAS로 막지 못한다.
    """
    from dagster import (
        DagsterRunStatus,
        DefaultRunLauncher,
        DefaultSensorStatus,
        RunsFilter,
        SensorResult,
        SkipReason,
        sensor,
    )
    from dagster._core.events import JobFailureData, RunFailureReason

    for value in (name, project, location_name, repository_name, repository_origin_id):
        if type(value) is not str or not value or value.strip() != value:
            raise ValueError("복구 scope는 비어 있지 않은 문자열이어야 합니다.")
    for value, maximum in ((grace_seconds, 3600), (page_size, 100), (max_pages_per_tick, 5)):
        if type(value) is not int or not 1 <= value <= maximum:
            raise ValueError("복구 예산이 유효하지 않습니다.")
    if grace_seconds < 60:
        raise ValueError("복구 grace는 최소60초여야 합니다.")

    @sensor(name=name, minimum_interval_seconds=60, default_status=DefaultSensorStatus.STOPPED)
    def recover(context):
        try:
            launcher = context.instance.run_launcher
        except Exception:
            return SkipReason("실행 launcher를 확인하지 못해 정산을 보류합니다.")
        if type(launcher) is not DefaultRunLauncher:
            return SkipReason("컨테이너 내부 DefaultRunLauncher만 정산할 수 있습니다.")
        anchor = read_container_incarnation()
        if anchor is None:
            return SkipReason("컨테이너 init/clock을 확인하지 못해 정산을 보류합니다.")
        saved = _decode_cursor(context.cursor)
        if saved is not None and saved["boot"] == anchor.boot_id:
            if abs(saved["epoch"] - anchor.boot_epoch) > _CLOCK_DRIFT_SECONDS:
                return SkipReason("clock 기준이 변하여 cursor를 보존하고 정산을 보류합니다.")
            # 작은 slew를 매 tick 누적하여 최초 clock 기준을 이동시키지 않는다.
            anchor = replace(anchor, boot_epoch=saved["epoch"])
        identity = (saved["boot"], saved["ticks"], saved["hz"]) if saved else None
        if identity != anchor.identity:
            # 새 init은 첫 tick에 기록만 한다. 재로드된 user-code child는 이 값을 바꾸지 않는다.
            return SensorResult(cursor=_cursor(anchor, None))
        after = saved["after"]
        started = time.monotonic()
        recovered = 0
        for _ in range(max_pages_per_tick):
            if time.monotonic() - started >= 5:
                break
            records = context.instance.get_run_records(
                filters=RunsFilter(statuses=[DagsterRunStatus.STARTED]),
                limit=page_size,
                cursor=after,
            )
            for record in records:
                if time.monotonic() - started >= 5:
                    return SensorResult(cursor=_cursor(anchor, after))
                if _candidate(
                    record,
                    anchor,
                    grace_seconds,
                    project,
                    location_name,
                    repository_name,
                    repository_origin_id,
                    DagsterRunStatus.STARTED,
                ):
                    fresh_anchor = read_container_incarnation()
                    if (
                        fresh_anchor is None
                        or fresh_anchor.identity != anchor.identity
                        or abs(fresh_anchor.boot_epoch - anchor.boot_epoch) > _CLOCK_DRIFT_SECONDS
                    ):
                        raise RuntimeError("정산 직전 incarnation/clock이 변경됐습니다.")
                    if close_orphan_run(
                        context.instance,
                        record.dagster_run.run_id,
                        start_time=record.start_time,
                        still_orphan=lambda current, anchor=fresh_anchor: _candidate(
                            current,
                            anchor,
                            grace_seconds,
                            project,
                            location_name,
                            repository_name,
                            repository_origin_id,
                            DagsterRunStatus.STARTED,
                        ),
                        message="이전 컨테이너 init에 속한 run worker 유실을 확인했습니다.",
                        failure_data=JobFailureData(
                            error=None,
                            failure_reason=RunFailureReason.RUN_WORKER_RESTART,
                        ),
                    ):
                        recovered += 1
                after = record.dagster_run.run_id
            if len(records) < page_size:
                after = None
                break
        context.log.info("구 incarnation native 실행 정산: %s건", recovered)
        return SensorResult(cursor=_cursor(anchor, after))

    return recover
