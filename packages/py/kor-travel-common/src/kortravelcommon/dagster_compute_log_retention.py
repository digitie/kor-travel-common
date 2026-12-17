# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-transport@2a85eb67 backend/app/dagster/compute_log_retention.py
# Modified: 2026-12-17 — location·project·보류 tag·상태 경로·보존 기간을 정책으로 주입받게 했다.
"""code server의 로컬 state mount에 쌓인 Dagster compute log 중 만료된 것만 지운다.

``LocalComputeLogManager``는 run마다 ``<state>/compute_logs/<run_id>/compute_logs/<key>.<suffix>``를
남기고 지우지 않는다. 이 sweep은 다음이 **모두** 증명된 파일만 지운다.

- run metadata가 있고 소유가 정책의 location·project와 정확히 같다(remote origin·
  ``dagster/code_location`` tag·``kortravelcommon/project`` tag 셋 다). 보류 tag가 없다.
- run이 terminal이고 ``end_time``이 보존 기간보다 오래됐다.
- 파일 key가 그 run의 ``LOGS_CAPTURED`` 이벤트에 로컬 key로 기록돼 있다(외부 URL key는 제외).
- 파일이 같은 장치의 단일 링크 일반 파일이고 ``WRITE_GRACE`` 동안 mtime·ctime이 바뀌지 않았다.
  복원으로 옛 mtime이 보존돼도 ctime이 새로우면 미룬다.
- ``apply``에서는 지우기 직전에 run 기록과 디렉터리·파일 identity를 다시 읽어 바뀌었으면 건너뛴다.

디렉터리는 ``O_NOFOLLOW``로 한 단계씩 연다(심볼릭 링크 거부). namespace 디렉터리에 ``flock``을
잡아 동시에 두 sweep이 돌지 않는다. run 기록·event log는 지우지 않는다.

출력은 JSON 한 줄(``schema_version: 1``·``mode``·``ok``·계수)이며 Manager의 유지보수 실행기가
이 형태를 검사한다. 앱은 정책 하나를 둔 얇은 모듈을 만들고 ``python -I -m <앱 모듈> --dry-run``으로
부른다::

    POLICY = RetentionPolicy(location="kor-travel-transport", project="transport",
                             hold_tag="kortraveltransport/compute-log-retention-hold")

    def main() -> int:
        return run_cli(POLICY)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import sys
from collections import Counter, defaultdict
from collections.abc import Iterator, Sequence
from contextlib import ExitStack, contextmanager, redirect_stdout
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from math import isfinite
from pathlib import Path, PurePosixPath
from typing import Any

from dagster import DagsterEventType, DagsterInstance, DagsterRunStatus, RunsFilter
from dagster._core.storage.local_compute_log_manager import LocalComputeLogManager

from .dagster import PROJECT_TAG

LOCATION_TAG = "dagster/code_location"
TERMINAL = frozenset(
    {DagsterRunStatus.SUCCESS, DagsterRunStatus.FAILURE, DagsterRunStatus.CANCELED}
)
RUN_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
FILE_KEY = re.compile(r"[A-Za-z0-9_-]{1,128}")
SUFFIXES = ("out", "err", "out.partial", "err.partial", "complete")
_BATCH = 200
SCHEMA_VERSION = 1


def _name(value: object, what: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"{what}은 앞뒤 공백 없는 비어 있지 않은 문자열이어야 합니다.")
    return value


@dataclass(frozen=True)
class RetentionPolicy:
    """앱 하나의 compute log 보존 정책. ``state_root``는 그 code server 전용 mount다."""

    location: str
    project: str
    hold_tag: str
    state_root: PurePosixPath = PurePosixPath("/opt/dagster/state")
    namespace: str = "compute_logs"
    retention: timedelta = timedelta(hours=168)
    write_grace: timedelta = timedelta(hours=1)
    #: state_root가 이 프로세스의 mount namespace에 실제 mount인지 확인한다(없으면 실패).
    require_mount: bool = True

    def __post_init__(self) -> None:
        _name(self.location, "location")
        _name(self.project, "project")
        _name(self.hold_tag, "hold_tag")
        if self.hold_tag in {LOCATION_TAG, PROJECT_TAG}:
            raise ValueError("hold_tag는 소유권 tag와 달라야 합니다.")
        root = PurePosixPath(self.state_root)
        if not root.is_absolute() or ".." in root.parts or len(root.parts) < 2:
            raise ValueError("state_root는 루트가 아닌 절대 경로여야 합니다.")
        object.__setattr__(self, "state_root", root)
        if not FILE_KEY.fullmatch(_name(self.namespace, "namespace")):
            raise ValueError("namespace는 경로 구분자 없는 이름이어야 합니다.")
        for value, what in ((self.retention, "retention"), (self.write_grace, "write_grace")):
            if not isinstance(value, timedelta) or value <= timedelta(0):
                raise ValueError(f"{what}은 양의 timedelta여야 합니다.")
        if type(self.require_mount) is not bool:
            raise ValueError("require_mount는 boolean이어야 합니다.")


@dataclass
class Report:
    mode: str
    runs_seen: int = 0
    eligible_keys: int = 0
    eligible_files: int = 0
    eligible_bytes: int = 0
    removed_files: int = 0
    removed_bytes: int = 0
    skipped_runs: Counter[str] = field(default_factory=Counter)
    skipped_keys: Counter[str] = field(default_factory=Counter)
    skipped_entries: Counter[str] = field(default_factory=Counter)

    def __post_init__(self) -> None:
        if self.mode not in {"dry-run", "apply"}:
            raise ValueError("mode는 dry-run 또는 apply입니다.")


class RetentionUnavailable(RuntimeError):
    pass


@contextmanager
def _directory(name: str, parent: int | None = None) -> Iterator[int]:
    fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    try:
        yield fd
    finally:
        os.close(fd)


def _run_skip(record: Any, cutoff: float, policy: RetentionPolicy) -> str | None:
    if record is None:
        return "missing_metadata"
    run = record.dagster_run
    origin = run.remote_job_origin
    if (
        origin is None
        or origin.location_name != policy.location
        or run.tags.get(LOCATION_TAG) != policy.location
        or run.tags.get(PROJECT_TAG) != policy.project
    ):
        return "ambiguous_owner"
    if policy.hold_tag in run.tags:
        return "held"
    if run.status not in TERMINAL:
        return "active"
    end = record.end_time
    if end is None or not isfinite(end) or end <= 0:
        return "missing_end_time"
    return "within_retention" if end >= cutoff else None


def _local_keys(instance: Any, run_id: str) -> set[str]:
    local, external = set(), set()
    records = instance.get_records_for_run(run_id, of_type=DagsterEventType.LOGS_CAPTURED).records
    for record in records:
        entry = record.event_log_entry
        event = entry.dagster_event
        if entry.run_id == run_id and event is not None:
            data = event.logs_captured_data
            if data.external_url or data.external_stdout_url or data.external_stderr_url:
                external.add(data.file_key)
            else:
                local.add(data.file_key)
    return local - external


def _stat(name: str, directory: int) -> os.stat_result | None:
    try:
        return os.stat(name, dir_fd=directory, follow_symlinks=False)
    except FileNotFoundError:
        return None


def _identity(info: os.stat_result) -> tuple[int, int]:
    return info.st_dev, info.st_ino


def _same_directory(name: str, parent: int, opened: int) -> bool:
    info = _stat(name, parent)
    return (
        info is not None
        and stat.S_ISDIR(info.st_mode)
        and _identity(info) == _identity(os.fstat(opened))
    )


def _snapshot(key: str, directory: int) -> dict[str, os.stat_result]:
    return {
        name: info
        for suffix in SUFFIXES
        if (info := _stat(name := f"{key}.{suffix}", directory)) is not None
    }


def _unchanged(before: os.stat_result, after: os.stat_result | None) -> bool:
    # 읽기가 만료를 미루지 않도록 atime은 보지 않는다.
    return (
        after is not None
        and _identity(before) == _identity(after)
        and before.st_mode == after.st_mode
        and before.st_nlink == after.st_nlink
        and before.st_size == after.st_size
        and before.st_mtime_ns == after.st_mtime_ns
        and before.st_ctime_ns == after.st_ctime_ns
    )


def _sweep_run(
    instance: Any,
    policy: RetentionPolicy,
    state_dir: int,
    root: int,
    run_id: str,
    record: Any,
    cutoff: float,
    quiet_before_ns: int,
    report: Report,
) -> None:
    namespace = policy.namespace
    with ExitStack() as opened:
        try:
            run_dir = opened.enter_context(_directory(run_id, root))
            directory = opened.enter_context(_directory(namespace, run_dir))
        except FileNotFoundError:
            report.skipped_runs["missing_log_directory"] += 1
            return
        except NotADirectoryError:
            # O_NOFOLLOW|O_DIRECTORY에서 Linux는 심볼릭 링크도 ENOTDIR로 알린다.
            report.skipped_runs["unsafe_log_directory"] += 1
            return

        device = os.fstat(root).st_dev
        if os.fstat(run_dir).st_dev != device or os.fstat(directory).st_dev != device:
            report.skipped_runs["unsafe_log_directory"] += 1
            return
        names = os.listdir(directory)
        reason = _run_skip(record, cutoff, policy) if names else "empty_log_directory"
        if reason:
            report.skipped_runs[reason] += 1
            return

        event_keys = _local_keys(instance, run_id)
        names_by_key: dict[str, list[str]] = defaultdict(list)
        for name in names:
            key, _, suffix = name.partition(".")
            if FILE_KEY.fullmatch(key) and suffix in SUFFIXES and key in event_keys:
                names_by_key[key].append(name)
            else:
                report.skipped_entries["unproven_log_file"] += 1

        for key, listed in sorted(names_by_key.items()):
            files = _snapshot(key, directory)
            if set(files) != set(listed):
                report.skipped_keys["files_changed"] += 1
                continue
            if any(
                not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_dev != device
                for info in files.values()
            ):
                report.skipped_keys["unsafe_file"] += 1
                continue
            if any(
                max(info.st_mtime_ns, info.st_ctime_ns) >= quiet_before_ns
                for info in files.values()
            ):
                report.skipped_keys["recent_write"] += 1
                continue
            if report.mode == "apply":
                # 디스크와 이벤트를 본 뒤 run 상태·소유·보류를 다시 읽는다.
                fresh = instance.get_run_record_by_id(run_id)
                if (
                    fresh is None
                    or record is None
                    or _run_skip(fresh, cutoff, policy)
                    or fresh.end_time != record.end_time
                ):
                    report.skipped_keys["run_changed"] += 1
                    continue
                latest = _snapshot(key, directory)
                if (
                    not _same_directory(namespace, state_dir, root)
                    or not _same_directory(run_id, root, run_dir)
                    or not _same_directory(namespace, run_dir, directory)
                    or files.keys() != latest.keys()
                    or any(not _unchanged(info, latest[name]) for name, info in files.items())
                ):
                    report.skipped_keys["files_changed"] += 1
                    continue
            report.eligible_keys += 1
            report.eligible_files += len(files)
            report.eligible_bytes += sum(info.st_size for info in files.values())
            if report.mode == "apply":
                for name, info in files.items():
                    if not _unchanged(info, _stat(name, directory)):
                        report.skipped_keys["files_changed"] += 1
                        break
                    os.unlink(name, dir_fd=directory)
                    report.removed_files += 1
                    report.removed_bytes += info.st_size


def sweep(
    instance: Any,
    policy: RetentionPolicy,
    now: datetime,
    report: Report,
    *,
    state: Path | None = None,
) -> None:
    """``state``(기본 ``policy.state_root``) 아래 namespace를 한 번 훑는다."""
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now에는 timezone이 필요합니다.")
    state = Path(state if state is not None else policy.state_root)
    cutoff = (now - policy.retention).timestamp()
    quiet_before_ns = int((now - policy.write_grace).timestamp() * 1_000_000_000)
    with ExitStack() as opened:
        state_dir = opened.enter_context(_directory(state.anchor))
        for component in state.parts[1:]:  # 심볼릭 링크를 따르지 않고 한 단계씩 연다.
            state_dir = opened.enter_context(_directory(component, state_dir))
        try:
            root = opened.enter_context(_directory(policy.namespace, state_dir))
        except FileNotFoundError:
            return
        if os.fstat(root).st_dev != os.fstat(state_dir).st_dev:
            raise RetentionUnavailable("compute-log directory is on a different device")
        import fcntl

        try:
            fcntl.flock(root, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RetentionUnavailable("another retention sweep is running") from exc
        entries = os.listdir(root)
        run_ids = sorted(name for name in entries if RUN_ID.fullmatch(name))
        report.skipped_entries["unrecognized_run_entry"] += len(entries) - len(run_ids)
        for offset in range(0, len(run_ids), _BATCH):
            batch = run_ids[offset : offset + _BATCH]
            records = {
                record.dagster_run.run_id: record
                for record in instance.get_run_records(filters=RunsFilter(run_ids=batch))
            }
            for run_id in batch:
                report.runs_seen += 1
                _sweep_run(
                    instance, policy, state_dir, root, run_id, records.get(run_id), cutoff,
                    quiet_before_ns, report,
                )


def require_local_manager(instance: Any, policy: RetentionPolicy) -> None:
    """instance의 compute log manager가 정책 경로의 기본 로컬 배치인지 확인한다."""
    manager = instance.compute_log_manager
    if (
        type(manager) is not LocalComputeLogManager
        or manager.inst_data is None
        or manager.inst_data.config_dict.get("base_dir")
        != str(policy.state_root / policy.namespace)
        or list(manager.build_log_key_for_run("run-id", "file-key"))
        != ["run-id", policy.namespace, "file-key"]
    ):
        raise RetentionUnavailable("unexpected compute-log manager or key layout")


def _mounted(path: PurePosixPath) -> bool:
    mounts = Path("/proc/self/mountinfo").read_text().splitlines()
    return any(len(line.split()) > 4 and line.split()[4] == str(path) for line in mounts)


def run_cli(policy: RetentionPolicy, argv: Sequence[str] | None = None) -> int:
    """``--dry-run``(기본)·``--apply``. JSON 한 줄을 stdout에, 진단을 stderr에 쓴다."""
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="지울 수 있는 파일만 센다(기본)")
    mode.add_argument("--apply", action="store_true", help="만료된 compute log를 지운다")
    args = parser.parse_args(argv)
    report = Report("apply" if args.apply else "dry-run")
    error = None
    try:
        # 전용 mount가 이 namespace에 있어야 한다. volume identity·driver는 배포 쪽 증명이 맡는다.
        if policy.require_mount and not _mounted(policy.state_root):
            raise RetentionUnavailable("dedicated state mount is absent")
        with redirect_stdout(sys.stderr), DagsterInstance.get() as instance:
            require_local_manager(instance, policy)
            sweep(instance, policy, datetime.now(UTC), report)
    except Exception as exc:
        # 예외 문장에는 경로·DSN이 섞일 수 있어 형식 이름만 남긴다(고정 문구 예외는 문구).
        error = str(exc) if isinstance(exc, RetentionUnavailable) else type(exc).__name__
        print(f"{policy.project} compute-log retention stopped: {error}", file=sys.stderr)
    print(
        json.dumps(
            vars(report) | {"schema_version": SCHEMA_VERSION, "ok": error is None}, sort_keys=True
        )
    )
    return 1 if error is not None else 0
