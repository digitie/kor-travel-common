#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-transport@87627e930900b75707c23c7622c94c2d59c37dd5 scripts/dagster-transport-quiesce.py
# Derived-From: kor-travel-map@e8caa4662ad0606936622c87e92bb26a422668b1 scripts/n150/dagster-freeze.py
# Modified: 2026-12-25 — 멈춤이 남을 때까지 확인하고, 실패하면 되살리며, reset을 쓰지 않는 한 도구로 고쳤다.
"""배포할 때 한 앱의 Dagster 일정과 감지기를 멈추고, 배포한 뒤 원래대로 되살린다.

    dagster_quiesce.py --location L status
    dagster_quiesce.py --location L --code-server C pause   --state /절대/경로.json [--expect-stopped 이름]...
    dagster_quiesce.py --location L --code-server C check   --state /절대/경로.json
    dagster_quiesce.py --location L                 restore --state /절대/경로.json

pause    처음 상태를 파일에 적고 모두 멈춘 뒤, 돌던 실행과 확인이 끝나고 멈춤이 그대로 남았는지 두 번 이어서 본다.
         실패하거나 시간을 넘기거나 중단되면 멈춘 것을 바로 되살린다. 같은 파일로 다시 부르면 이어서 한다.
check    교체하기 직전에 같은 조건을 한 번 본다.
restore  원래 켜져 있던 것만 다시 켜고, 켜진 채 남았는지 두 번 이어서 본다. 끝나면 파일 이름을 바꿔 보관한다.

원래 꺼져 있던 이름은 `--expect-stopped`로 모두 적는다. 다르면 앞 배포의 멈춤이 남은 것일 수 있어 거절한다.

되살릴 때 `reset`을 쓰지 않는다. 멈춘 동안 놓친 시각이 바로 실행될 수 있기 때문이다. 대신 되살린 것은 "직접 켬"으로 남아,
나중에 코드의 기본값을 꺼짐으로 바꿔도 저절로 꺼지지 않는다. 멈춘 동안 놓친 시각은 실행하지 않고 이름과 시각만 적는다.

종료 코드: 0 성공, 1 check 미통과, 2 오류, 3 시간 초과. 사용법은 common의 `docs/runbooks/dagster-quiesce.md`에 있다.
표준 라이브러리만 쓴다. 옆에 `dagster_deploy_runs.py`가 있어야 한다. 이 앱이 아닌 위치의 일정은 읽기만 한다.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import http.client
import itertools
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
from urllib.parse import urlsplit
import urllib.request


FORMAT = "kor-travel-dagster-quiesce/v1"
DEFAULT_URL = "http://127.0.0.1:11002/graphql"
VERDICT_SHA256 = "521768d8c7dfe11bee4a613c3bd1b2308a73c859f85b75f060b61e39448c0649"
TERMINAL_RUN_STATUSES = {"SUCCESS", "FAILURE", "CANCELED"}
RUN_LIMIT = 1000
RESPONSE_LIMIT = 8 * 1024 * 1024
# 이보다 오래 STARTED인 회차는 컨테이너가 죽어 남은 기록으로 본다. 회차 하나는 gRPC 상한(6분)을 넘지 못한다.
STALE_TICK_SECONDS = 900
RESTORE_TIMEOUT = 300
# daemon은 일정을 1분마다 확인한다. 되살린 것이 꺼지면 아무도 모르므로 다음 확인까지 지나는 것을 본다.
PAUSE_SETTLE, RESTORE_SETTLE = 30, 90
KST = timezone(timedelta(hours=9), "KST")

# 코드 서버 컨테이너 안에서 도는 실행의 PID. Manager의 배포 검사와 같다.
WORKER_PROBE = r"""
import os,pathlib,json
rows=[]
for p in pathlib.Path('/proc').iterdir():
 if not p.name.isdigit() or int(p.name)==os.getpid():continue
 try:
  args=(p/'cmdline').read_bytes().split(b'\0')
  if b'execute_run' in args or any(a.startswith(b'from multiprocessing.spawn import spawn_main') for a in args):rows.append(int(p.name))
 except (FileNotFoundError,ProcessLookupError):pass
print(json.dumps(rows))
"""

CATALOG_QUERY = """{repositoriesOrError{__typename ... on RepositoryConnection{nodes{name location{name}
 schedules{id name defaultStatus canReset cronSchedule pipelineName scheduleState{status}}
 sensors{id name defaultStatus canReset targets{pipelineName} sensorState{status}}}}}}"""
TICKS_QUERY = """query($s:RepositorySelector!){repositoryOrError(repositorySelector:$s){__typename ... on Repository{
 schedules{name scheduleState{ticks(limit:1){status timestamp}}}
 sensors{name sensorState{ticks(limit:1){status timestamp}}}}}}"""
STATUSES_QUERY = '{__type(name:"RunStatus"){enumValues{name}}}'
RUNS_QUERY = """query($f:RunsFilter!,$n:Int!){runsOrError(filter:$f,limit:$n){__typename ... on Runs{results{
 runId status pipelineName repositoryOrigin{repositoryLocationName} tags{key value}}}}}"""
MISSED_QUERY = """query($s:ScheduleSelector!,$c:Float!,$u:Float!){scheduleOrError(scheduleSelector:$s){
 __typename ... on Schedule{futureTicks(cursor:$c,until:$u,limit:100){results{timestamp}}}}}"""
MUTATIONS = {
    ("schedule", "stop"): ("mutation($v:String){stopRunningSchedule(id:$v){__typename ... on PythonError{message}}}",
                           "ScheduleStateResult"),
    ("sensor", "stop"): ("mutation($v:String){stopSensor(id:$v){__typename ... on PythonError{message}}}",
                         "StopSensorMutationResult"),
    ("schedule", "start"): ("mutation($v:ScheduleSelector!){startSchedule(scheduleSelector:$v){"
                            "__typename ... on PythonError{message}}}", "ScheduleStateResult"),
    ("sensor", "start"): ("mutation($v:SensorSelector!){startSensor(sensorSelector:$v){"
                          "__typename ... on PythonError{message}}}", "Sensor"),
}
RECEIPT_FIELDS = ("location", "repository", "kind", "name", "status")
SAVED_FIELDS = ("kind", "name", "status", "default_status", "explicit", "cron", "jobs")


class QuiesceError(RuntimeError):
    """사람이 원인을 봐야 하는 오류."""


class TransientError(QuiesceError):
    """잠시 뒤 다시 보면 풀릴 수 있는 실패."""


class DeadlineError(QuiesceError):
    """시간 안에 끝나지 않았다."""


class Interrupted(BaseException):
    """SIGINT, SIGTERM, SIGHUP."""


def say(text: str) -> None:
    """접속이 끊겨 출력할 곳이 없어도 되살리기는 계속한다."""
    try:
        print(text, flush=True)
    except OSError:
        pass


def load_verdict() -> tuple[Callable, type[Exception]]:
    here = Path(__file__).resolve().parent
    packaged = here.parent / "packages/py/kor-travel-common/src/kortravelcommon"
    for folder in (here, packaged):
        path = folder / "dagster_deploy_runs.py"
        if path.is_file():
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != VERDICT_SHA256:
                raise SystemExit(f"{path}가 이 도구와 짝이 맞는 버전이 아니다")
            space = {"__name__": "dagster_deploy_runs"}
            exec(compile(data, str(path), "exec", dont_inherit=True), space)  # noqa: S102 - 해시를 확인한 파일이다
            return space["assess_active_runs"], space["IncompleteActiveRuns"]
    raise SystemExit("옆에 dagster_deploy_runs.py가 없다. 두 파일을 함께 둔다")


assess_active_runs, IncompleteActiveRuns = load_verdict()


class Dagster:
    def __init__(self, url: str, location: str, code_server: str | None) -> None:
        parts = urlsplit(url)
        if parts.scheme != "http" or parts.hostname not in {"127.0.0.1", "localhost"}:
            raise QuiesceError("Dagster 주소는 이 서버 안의 http 주소만 받는다")
        self.url = url
        self.location = location
        self.code_server = code_server
        self._active: list[str] | None = None
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def graphql(self, query: str, variables: dict | None = None) -> dict:
        request = urllib.request.Request(
            self.url, data=json.dumps({"query": query, "variables": variables or {}}).encode(),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        try:
            with self._opener.open(request, timeout=30) as response:
                raw = response.read(RESPONSE_LIMIT + 1)
            if len(raw) > RESPONSE_LIMIT:
                raise QuiesceError("Dagster 응답이 너무 크다")
            payload = json.loads(raw)
        except urllib.error.HTTPError as exc:
            kind = TransientError if exc.code >= 500 else QuiesceError
            with exc:
                body = exc.read(300).decode(errors="replace")
            raise kind(f"Dagster HTTP {exc.code}: {body}") from None
        except (OSError, http.client.HTTPException, ValueError) as exc:
            raise TransientError(f"Dagster 응답을 받지 못했다: {type(exc).__name__}") from None
        if not isinstance(payload, dict) or payload.get("errors") or not isinstance(payload.get("data"), dict):
            errors = payload.get("errors") if isinstance(payload, dict) else None
            raise QuiesceError(f"Dagster 오류: {json.dumps(errors, ensure_ascii=False)[:400]}")
        return payload["data"]

    def catalog(self) -> list[dict]:
        """모든 위치의 일정과 감지기. 이 앱의 위치가 아직 없으면 잠시 뒤 다시 볼 일로 본다."""
        found = self.graphql(CATALOG_QUERY)["repositoriesOrError"]
        if found.get("__typename") != "RepositoryConnection":
            raise TransientError("일정과 감지기 목록을 읽지 못했다")
        rows = []
        for repo in found["nodes"]:
            for kind in ("schedule", "sensor"):
                for item in repo[kind + "s"]:
                    jobs = ([item.get("pipelineName")] if kind == "schedule"
                            else [t.get("pipelineName") for t in item.get("targets") or []])
                    rows.append({
                        "location": repo["location"]["name"], "repository": repo["name"], "kind": kind,
                        "name": item["name"], "status": item[kind + "State"]["status"], "id": item["id"],
                        "default_status": item["defaultStatus"], "explicit": bool(item["canReset"]),
                        "cron": item.get("cronSchedule"), "jobs": sorted({j for j in jobs if j}),
                    })
        count = sum(repo["location"]["name"] == self.location for repo in found["nodes"])
        if count == 0:
            raise TransientError(f"{self.location}이 아직 목록에 없다")
        if count > 1 or len({key(r) for r in rows}) != len(rows) or any(
            r["status"] not in {"RUNNING", "STOPPED"} for r in rows
        ):
            raise QuiesceError("일정과 감지기 목록이 올바르지 않다")
        return rows

    def repository(self, rows: list[dict]) -> str:
        return next(r["repository"] for r in rows if r["location"] == self.location)

    def change(self, action: str, row: dict) -> None:
        kind = row["kind"]
        query, expected = MUTATIONS[kind, action]
        value = row["id"] if action == "stop" else self.selector(row)
        result = next(iter(self.graphql(query, {"v": value}).values()))
        if result.get("__typename") != expected:
            raise QuiesceError(f"{label(row)}: {result.get('__typename')} {str(result.get('message'))[:200]}")

    def selector(self, row: dict) -> dict:
        return {"repositoryLocationName": self.location, "repositoryName": row["repository"],
                f"{row['kind']}Name": row["name"]}

    def runs(self) -> list[dict]:
        """이 앱의 것이거나 주인을 알 수 없는, 끝나지 않은 실행."""
        if self._active is None:
            # 상태 이름은 Dagster 버전마다 다르다. 모르는 이름으로 물으면 조회 전체가 거절된다.
            names = {v["name"] for v in self.graphql(STATUSES_QUERY)["__type"]["enumValues"]}
            if not {"QUEUED", "STARTED", *TERMINAL_RUN_STATUSES} <= names:
                raise QuiesceError("실행 상태의 종류를 알 수 없다")
            self._active = sorted(names - TERMINAL_RUN_STATUSES)
        found = self.graphql(RUNS_QUERY, {"f": {"statuses": self._active}, "n": RUN_LIMIT})["runsOrError"]
        try:
            verdicts = assess_active_runs(found, location=self.location, limit=RUN_LIMIT)
        except IncompleteActiveRuns:
            raise TransientError("도는 실행을 모두 확인하지 못했다") from None
        return [{"id": row["runId"], "status": row.get("status"), "job": row.get("pipelineName"), "owner": verdict}
                for row, verdict in zip(found["results"], verdicts, strict=True) if verdict != "other"]

    def started_ticks(self, repository: str) -> list[str]:
        """지금 도는 일정과 감지기의 확인(회차)."""
        selector = {"repositoryLocationName": self.location, "repositoryName": repository}
        repo = self.graphql(TICKS_QUERY, {"s": selector})["repositoryOrError"]
        if repo.get("__typename") != "Repository":
            raise TransientError("도는 확인을 읽지 못했다")
        oldest = time.time() - STALE_TICK_SECONDS
        return sorted(
            f"{KINDS[kind]} {item['name']}" for kind in ("schedule", "sensor") for item in repo[kind + "s"]
            for tick in item[kind + "State"]["ticks"] if tick["status"] == "STARTED" and tick["timestamp"] > oldest
        )

    def workers(self) -> int:
        try:
            done = subprocess.run(["docker", "exec", str(self.code_server), "python", "-I", "-c", WORKER_PROBE],
                                  stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60, check=False)
            if done.returncode == 0:
                return len(json.loads(done.stdout))
            reason = done.stderr.strip()[:200]
        except (OSError, subprocess.TimeoutExpired, ValueError, TypeError) as exc:
            reason = type(exc).__name__
        raise TransientError(f"코드 서버의 실행을 확인하지 못했다: {reason}")

    def missed(self, row: dict, since: float) -> list[float]:
        found = self.graphql(MISSED_QUERY, {"s": self.selector(row), "c": since, "u": time.time()})["scheduleOrError"]
        if found.get("__typename") != "Schedule":
            raise TransientError("놓친 시각을 읽지 못했다")
        return [tick["timestamp"] for tick in found["futureTicks"]["results"]]


KINDS = {"schedule": "일정", "sensor": "감지기"}


def key(row: dict) -> tuple[str, str, str, str]:
    return row["location"], row["repository"], row["kind"], row["name"]


def label(row: dict) -> str:
    return f"{KINDS[row['kind']]} {row['name']}"


def names(rows: list[dict]) -> str:
    return ", ".join(sorted(label(r) for r in rows)) or "없음"


# --- 상태 파일 ---------------------------------------------------------------------------------------------


def write_state(path: Path, dagster: Dagster, rows: list[dict]) -> dict:
    """처음 상태를 한 번만 적는다. 이미 있으면 덮어쓰지 않는다."""
    state = {
        "format": FORMAT, "location": dagster.location, "code_server": dagster.code_server, "taken_at": time.time(),
        # Manager의 배포 receipt에 그대로 넣는 값이다. 모든 위치를 담는다.
        "instigators": [{f: r[f] for f in RECEIPT_FIELDS} for r in rows],
        "saved": [{f: r[f] for f in SAVED_FIELDS} for r in rows if r["location"] == dagster.location],
    }
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)  # 권한은 0600이다
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(state, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, path)
    finally:
        os.unlink(temporary)
    _sync_folder(path.parent)
    return state


def _sync_folder(folder: Path) -> None:
    if os.name == "posix":
        fd = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def read_state(path: Path, location: str) -> dict:
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
        if state["format"] != FORMAT or not state["saved"] or not state["instigators"]:
            raise ValueError
        for row in state["saved"]:
            if not set(SAVED_FIELDS) <= set(row) or row["kind"] not in KINDS:
                raise ValueError
        for row in state["instigators"]:
            if not set(RECEIPT_FIELDS) <= set(row):
                raise ValueError
        float(state["taken_at"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise QuiesceError(f"상태 파일을 읽지 못했다: {path} ({type(exc).__name__})") from None
    if state["location"] != location:
        raise QuiesceError(f"{path}는 {state['location']}의 파일이다")
    return state


def archive(path: Path) -> None:
    stamp = datetime.now(KST).strftime("%Y%m%dT%H%M%S.%f")
    kept = path.with_name(f"{path.name}.restored-{stamp}")
    os.rename(path, kept)
    say(f"상태 파일 보관: {kept}")


def refuse_old(state: dict, hours: float) -> None:
    age = (time.time() - state["taken_at"]) / 3600
    if age > hours:
        raise QuiesceError(f"상태 파일이 {age:.0f}시간 전 것이다. 그 뒤에 일부러 바꾼 일정이 없는지 보고 --max-age-hours를 늘린다")


@contextmanager
def only_one(location: str):
    """같은 서버에서 같은 위치에 둘이 함께 돌지 못하게 한다. 프로세스가 죽으면 저절로 풀린다."""
    if not sys.platform.startswith("linux"):
        raise QuiesceError("Linux 서버에서만 쓴다")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as lock:
        digest = hashlib.sha256(location.encode()).hexdigest()[:32]
        try:
            lock.bind(f"\0kor-travel-dagster-quiesce-{digest}")
        except OSError:
            raise QuiesceError(f"{location}에 이 도구가 이미 돌고 있다") from None
        yield


# --- 멈추기 ------------------------------------------------------------------------------------------------


def _minutes(field: str) -> set[int]:
    """cron 분 필드. 읽지 못하면 빈 집합이다(짧은 주기로 보지 않는다)."""
    result: set[int] = set()
    try:
        for part in field.split(","):
            base, _, step = part.partition("/")
            low, _, high = base.partition("-")
            start = 0 if base == "*" else int(low)
            end = 59 if base == "*" or (step and not high) else int(high or low)
            result.update(range(start, end + 1, int(step or 1)))
    except ValueError:
        return set()
    return result if all(0 <= m <= 59 for m in result) else set()


def short_cadence(cron: str | None, max_minutes: int) -> bool:
    """매시간 같은 분에 돌고, 이어지는 두 시각의 간격이 `max_minutes` 이하인가."""
    fields = str(cron or "").split()
    minutes = sorted(_minutes(fields[0])) if len(fields) == 5 and fields[1:] == ["*"] * 4 else []
    if not minutes:
        return False
    return max([b - a for a, b in itertools.pairwise(minutes)] + [minutes[0] + 60 - minutes[-1]]) <= max_minutes


def kept_first(saved: list[dict], keep: list[str], max_minutes: int) -> tuple[set[tuple[str, str]], set[str]]:
    """먼저 멈추지 않을 (종류, 이름)과 그 일정의 작업. 긴 작업을 하나라도 띄우는 감지기는 먼저 멈춘다."""
    unknown = set(keep) - {r["name"] for r in saved}
    if unknown:
        raise QuiesceError("--keep에 없는 이름이 있다: " + ", ".join(sorted(unknown)))
    schedules = [r for r in saved if r["kind"] == "schedule" and r["status"] == "RUNNING"
                 and (r["name"] in keep or short_cadence(r["cron"], max_minutes))]
    jobs = {job for r in schedules for job in r["jobs"]}
    sensors = [r for r in saved if r["kind"] == "sensor" and r["status"] == "RUNNING"
               and (r["name"] in keep or set(r["jobs"]) <= jobs)]
    return {(r["kind"], r["name"]) for r in schedules + sensors}, jobs


def refuse_changed(state: dict, rows: list[dict], location: str) -> None:
    """상태 파일을 만든 뒤 이 앱의 목록이 바뀌었거나 꺼 둔 것이 켜졌으면 멈춘다. 그대로 끄면 되살리지 못한다."""
    saved = {(r["kind"], r["name"]): r["status"] for r in state["saved"]}
    now = {(r["kind"], r["name"]): r["status"] for r in rows if r["location"] == location}
    if saved.keys() != now.keys():
        changed = ", ".join(sorted(f"{KINDS[k]} {n}" for k, n in saved.keys() ^ now.keys()))
        raise QuiesceError(f"상태 파일을 만든 뒤 이름이 달라졌다: {changed}")
    turned_on = [f"{KINDS[k]} {n}" for (k, n), s in sorted(now.items()) if s == "RUNNING" and saved[k, n] == "STOPPED"]
    if turned_on:
        raise QuiesceError("원래 꺼져 있던 것이 켜졌다: " + ", ".join(turned_on))


def others_changed(state: dict, rows: list[dict], location: str) -> list[str]:
    """다른 위치가 달라지면 Manager의 배포 검사도 거절한다."""
    saved = {key(r): r["status"] for r in state["instigators"] if r["location"] != location}
    now = {key(r): r["status"] for r in rows if r["location"] != location}
    return [f"다른 위치가 달라졌다: {'/'.join(k)} {saved.get(k, '없음')} → {now.get(k, '없음')}"
            for k in sorted(saved.keys() | now.keys()) if saved.get(k) != now.get(k)]


def activity(dagster: Dagster, state: dict, rows: list[dict]) -> list[str]:
    """교체하기 전에 남아 있으면 안 되는 것."""
    found = [f"아직 켜져 있다: {label(r)}" for r in rows if r["location"] == dagster.location and r["status"] == "RUNNING"]
    found += others_changed(state, rows, dagster.location)
    found += [f"도는 확인: {name}" for name in dagster.started_ticks(dagster.repository(rows))]
    found += [f"실행 {r['id']} {r['status']}" + ("" if r["owner"] == "target" else " (주인을 알 수 없음)")
              for r in dagster.runs()]
    workers = dagster.workers()
    return found + ([f"코드 서버에서 도는 실행 {workers}개"] if workers else [])


def stop_all(dagster: Dagster, state: dict, *, timeout: float, settle: float, interval: float,
             keep: set[tuple[str, str]] = frozenset(), short_jobs: set[str] = frozenset()) -> None:
    """`keep` 말고 모두 멈추고 조용해질 때까지 기다린다.

    돌던 확인은 끝나면서 전에 읽은 상태를 다시 적어 멈춤을 덮어쓸 수 있다. 그래서 켜진 것은 볼 때마다 다시 멈추고,
    `settle`초 넘게 떨어진 두 번의 확인이 이어서 깨끗해야 끝낸다.
    """
    deadline = time.monotonic() + timeout
    clean_since = None
    stopped: set[tuple] = set()
    while True:
        try:
            rows = dagster.catalog()
            refuse_changed(state, rows, dagster.location)
            for row in rows:
                if row["location"] != dagster.location or row["status"] != "RUNNING" or (row["kind"], row["name"]) in keep:
                    continue
                say(f"  {'다시 켜져서 또 멈춤' if key(row) in stopped else '멈춤'}: {label(row)}")
                dagster.change("stop", row)
                stopped.add(key(row))
                clean_since = None
            if keep:
                left = [f"실행 {r['id']} {r['job']}" for r in dagster.runs()
                        if r["owner"] != "target" or r["job"] not in short_jobs]
            else:
                left = activity(dagster, state, dagster.catalog())
        except TransientError as exc:
            left = [str(exc)]
        now = time.monotonic()
        if left:
            clean_since = None
        elif clean_since is None:
            clean_since = now
        elif now - clean_since >= settle:
            return
        if now >= deadline:
            raise DeadlineError(f"{timeout:.0f}초 안에 조용해지지 않았다: " + "; ".join(left[:10] or ["확인을 마치지 못했다"]))
        if left:
            say(f"  기다림 {len(left)}건: " + "; ".join(left[:3]))
        time.sleep(min(interval, max(0.0, deadline - now)))


def cmd_pause(dagster: Dagster, args) -> int:
    resumed = args.state.exists()
    rows = dagster.catalog()
    if resumed:
        state = read_state(args.state, dagster.location)
        if state["code_server"] != dagster.code_server:
            raise QuiesceError(f"상태 파일의 코드 서버({state['code_server']})와 다르다")
        refuse_old(state, args.max_age_hours)
        refuse_changed(state, rows, dagster.location)
        saved = state["saved"]
    else:
        saved = [r for r in rows if r["location"] == dagster.location]
    if not saved:
        raise QuiesceError("이 위치에 일정과 감지기가 없다")
    stopped, expected = {r["name"] for r in saved if r["status"] == "STOPPED"}, set(args.expect_stopped)
    if stopped != expected:
        raise QuiesceError(
            "원래 꺼져 있던 이름이 --expect-stopped와 다르다. 적지 않은 이름: "
            + (", ".join(sorted(stopped - expected)) or "없음") + " / 꺼져 있지 않은 이름: "
            + (", ".join(sorted(expected - stopped)) or "없음") + ". 앞 배포의 상태 파일이 남았으면 그것으로 먼저 restore한다"
        )
    keep, jobs = kept_first(saved, args.keep, args.short_max_minutes) if args.long_first else (set(), set())
    dagster.workers()  # 코드 서버 이름이 틀렸으면 멈추기 전에 안다
    try:
        if resumed:
            say(f"이어서 멈춘다: {args.state}")
        else:
            state = write_state(args.state, dagster, rows)
            say(f"처음 상태를 적었다: {args.state}")
        if keep:
            say("긴 수집부터 비운다. 계속 도는 것: " + ", ".join(sorted(f"{KINDS[k]} {n}" for k, n in keep)))
            stop_all(dagster, state, timeout=args.long_timeout, settle=args.settle or PAUSE_SETTLE, interval=args.interval,
                     keep=keep, short_jobs=jobs)
        stop_all(dagster, state, timeout=args.timeout, settle=args.settle or PAUSE_SETTLE, interval=args.interval)
    except BaseException as exc:
        ignore_signals()
        if not args.state.exists():
            raise
        reason = "중단됐다" if isinstance(exc, (Interrupted, KeyboardInterrupt)) else f"{exc}" or type(exc).__name__
        say(f"pause 실패: {reason}")
        say("멈춘 것을 되살린다. 끝날 때까지 기다린다")
        if undo(dagster, args.state, settle=args.settle or RESTORE_SETTLE, interval=args.interval):
            return 3 if isinstance(exc, DeadlineError) else 2
        return 2
    say("pause 완료: 모두 꺼져 있고 도는 실행과 확인이 없다. 교체한 뒤 restore한다")
    return 0


def undo(dagster: Dagster, path: Path, *, settle: float, interval: float) -> bool:
    try:
        result = revive(dagster, read_state(path, dagster.location), timeout=RESTORE_TIMEOUT, settle=settle, interval=interval)
        problems = result.problems()
        for line in problems:
            say(line)
        if not problems:
            archive(path)
            say("되살렸다: 처음 상태와 같다")
            return True
    except Exception as exc:  # noqa: BLE001 - 무엇이 실패해도 남은 이름과 파일을 알린다
        say(f"되살리기 오류: {exc}")
        report_off(path, dagster.location)
    say(f"되살리기 실패. 원인을 본 뒤 다시 한다: restore --state {path}")
    return False


def cmd_check(dagster: Dagster, args) -> int:
    state = read_state(args.state, dagster.location)
    if state["code_server"] != dagster.code_server:
        raise QuiesceError(f"상태 파일의 코드 서버({state['code_server']})와 다르다")
    rows = dagster.catalog()
    refuse_changed(state, rows, dagster.location)
    left = activity(dagster, state, rows)
    for line in left:
        say(line)
    say("check 통과" if not left else f"check 미통과 {len(left)}건")
    return 1 if left else 0


# --- 되살리기 ----------------------------------------------------------------------------------------------


class Restored:
    """마지막으로 본 목록과 상태 파일의 차이."""

    def __init__(self, state: dict) -> None:
        self.saved = {(r["kind"], r["name"]): r for r in state["saved"]}
        self.now: dict[tuple[str, str], dict] | None = None
        self.settled = False
        self.errors: dict[tuple[str, str], str] = {}
        self.last_error = ""

    def look(self, rows: list[dict], location: str) -> None:
        self.now = {(r["kind"], r["name"]): r for r in rows if r["location"] == location}

    def _both(self, status: str) -> list[tuple[dict, dict]]:
        return [(old, self.now[k]) for k, old in self.saved.items() if old["status"] == status and k in (self.now or {})]

    def lowered(self) -> list[dict]:
        """켜져 있었지만 새 버전이 기본값을 꺼짐으로 내린 것. 코드의 결정을 따라 켜지 않는다."""
        return [new for old, new in self._both("RUNNING")
                if old["default_status"] == "RUNNING" and new["default_status"] == "STOPPED"]

    def off(self) -> list[dict]:
        """켜져 있어야 하는데 꺼진 것. 목록을 한 번도 읽지 못했으면 켜져 있던 것 모두다."""
        if self.now is None:
            return [old for old in self.saved.values() if old["status"] == "RUNNING"]
        lowered = [(r["kind"], r["name"]) for r in self.lowered()]
        return [new for _, new in self._both("RUNNING")
                if new["status"] != "RUNNING" and (new["kind"], new["name"]) not in lowered]

    def turned_on(self) -> list[dict]:
        return [new for _, new in self._both("STOPPED") if new["status"] == "RUNNING"]

    def removed(self) -> list[dict]:
        return [] if self.now is None else [old for k, old in self.saved.items() if k not in self.now]

    def added(self) -> list[dict]:
        return [new for k, new in (self.now or {}).items() if k not in self.saved]

    def problems(self, *, removed=(), added=(), lowered=()) -> list[str]:
        found = []
        if self.off():
            found.append(("꺼진 채 남았다: " if self.now is not None else "켜졌는지 확인하지 못했다: ") + names(self.off()))
        found += [f"  {KINDS[k]} {n}: {text}" for (k, n), text in sorted(self.errors.items())]
        if not self.settled and not self.off():
            found.append("켜진 상태가 그대로 남는지 끝까지 확인하지 못했다" + (f": {self.last_error}" if self.last_error else ""))
        if self.turned_on():
            found.append("원래 꺼져 있던 것이 켜져 있다. 누가 켰는지 확인한다: " + names(self.turned_on()))
        for what, rows, expected, option in (
            ("없어진 이름", self.removed(), removed, "--expect-removed"),
            ("새로 생긴 이름", self.added(), added, "--expect-added"),
            ("새 버전이 기본값을 꺼짐으로 내려 켜지 않은 이름", self.lowered(), lowered, "--expect-lowered"),
        ):
            if {r["name"] for r in rows} != set(expected):
                found.append(f"{what}이 {option}와 다르다. 실제: {names(rows)} / 준 이름: {', '.join(sorted(set(expected))) or '없음'}")
        gone = [r for r in self.removed() if r["status"] == "RUNNING"]
        if gone:
            found.append("켜져 있던 것이 없어졌다: " + names(gone))
        new = [r for r in self.added() if r["kind"] == "schedule" and r["status"] == "RUNNING"]
        if new:
            found.append("새로 생긴 일정이 켜져 있다. 멈춘 뒤 확인한다: " + names(new))
        return found


def revive(dagster: Dagster, state: dict, *, timeout: float, settle: float, interval: float) -> Restored:
    """원래 켜져 있던 것을 켜고, `settle`초 넘게 떨어진 두 번의 확인에서 켜져 있을 때까지 본다.

    일정을 확인하던 daemon이 전에 읽은 "꺼짐"을 다시 적을 수 있어, 켠 뒤에도 꺼지면 또 켠다.
    """
    result = Restored(state)
    deadline = time.monotonic() + timeout
    clean_since = None
    while True:
        try:
            result.look(dagster.catalog(), dagster.location)
            result.last_error = ""
            # 새 버전이 기본값을 켜짐으로 올려 저절로 켜진 것은 원래대로 끈다. 누가 직접 켠 것은 두고 알린다.
            raised = [r for r in result.turned_on() if not r["explicit"]]
            wrong = [("start", r) for r in result.off()] + [("stop", r) for r in raised]
            for action, row in wrong:
                place = (row["kind"], row["name"])
                try:
                    dagster.change(action, row)
                    result.errors.pop(place, None)
                    say(f"  {'켬' if action == 'start' else '원래대로 끔'}: {label(row)}")
                except QuiesceError as exc:
                    result.errors[place] = str(exc)
        except Exception as exc:  # noqa: BLE001 - 어떤 실패든 시간 안에서는 다시 해 본다
            wrong = [exc]
            result.last_error = str(exc) or type(exc).__name__
            say(f"  다시 본다: {result.last_error}")
        now = time.monotonic()
        if wrong:
            clean_since = None
        elif clean_since is None:
            clean_since = now
        elif now - clean_since >= settle:
            result.settled = True
            result.errors.clear()
            return result
        if now >= deadline:
            return result
        time.sleep(min(interval, max(0.0, deadline - now)))


def report_off(path: Path, location: str) -> None:
    """목록을 읽지 못했을 때 켜져 있어야 하는 이름을 파일에서 읽어 알린다."""
    try:
        say("켜졌는지 확인하지 못했다: " + names(Restored(read_state(path, location)).off()))
    except QuiesceError as exc:
        say(str(exc))


def cmd_restore(dagster: Dagster, args) -> int:
    if not args.state.exists():
        kept = sorted(args.state.parent.glob(f"{args.state.name}.restored-*"))
        if not kept:
            raise QuiesceError(f"상태 파일이 없다: {args.state}")
        say(f"이미 되살렸다. 아무것도 바꾸지 않는다: {kept[-1]}")
        return 0
    state = read_state(args.state, dagster.location)
    refuse_old(state, args.max_age_hours)
    try:
        result = revive(dagster, state, timeout=args.timeout, settle=args.settle or RESTORE_SETTLE, interval=args.interval)
    except (Interrupted, KeyboardInterrupt):
        ignore_signals()
        say(f"중단됐다. 같은 명령으로 다시 이어서 한다: restore --state {args.state}")
        report_off(args.state, dagster.location)
        return 2
    report_missed(dagster, state, result)
    problems = result.problems(removed=args.expect_removed, added=args.expect_added, lowered=args.expect_lowered)
    if problems:
        for line in problems:
            say(line)
        say(f"restore 미완료. 원인을 본 뒤 같은 명령을 다시 쓴다: restore --state {args.state}")
        return 2
    archive(args.state)
    say("restore 완료: 원래 켜져 있던 것이 모두 켜져 있다")
    return 0


def report_missed(dagster: Dagster, state: dict, result: Restored) -> None:
    """멈춘 동안 지나간 시각. 실행하지 않고 알리기만 한다."""
    for old, new in result._both("RUNNING"):
        if new["kind"] != "schedule" or new["status"] != "RUNNING":
            continue
        try:
            ticks = dagster.missed(new, state["taken_at"])
        except QuiesceError as exc:
            say(f"멈춘 동안 놓친 시각을 읽지 못했다: {label(new)} ({exc})")
            continue
        if ticks:
            last = datetime.fromtimestamp(ticks[-1], KST).strftime("%m-%d %H:%M KST")
            say(f"멈춘 동안 지나간 시각 {len(ticks)}번, 마지막 {last}: {label(new)}. 필요하면 손으로 실행한다")


def cmd_status(dagster: Dagster, args) -> int:
    rows = dagster.catalog()
    if not any(r["location"] == dagster.location for r in rows):
        say("일정과 감지기가 없다")
        return 0
    for row in sorted((r for r in rows if r["location"] == dagster.location), key=key):
        how = "직접 정함" if row["explicit"] else "코드 기본값"
        say(f"{row['status']:7} {label(row)} ({how})")
    for name in dagster.started_ticks(dagster.repository(rows)):
        say(f"도는 확인: {name}")
    for run in dagster.runs():
        say(f"실행 {run['id']} {run['status']} {run['job']}")
    return 0


# --- 명령 --------------------------------------------------------------------------------------------------


def _interrupt(*_: object) -> None:
    raise Interrupted


def _signals() -> list[signal.Signals]:
    return [getattr(signal, n) for n in ("SIGINT", "SIGTERM", "SIGHUP") if hasattr(signal, n)]


def ignore_signals() -> None:
    for number in _signals():
        signal.signal(number, signal.SIG_IGN)


def _absolute(value: str) -> Path:
    path = Path(value)
    if not path.is_absolute():
        raise argparse.ArgumentTypeError("절대 경로로 적는다")
    return path


def _positive(value: str) -> float:
    number = float(value)
    if not 0 < number < 1e7:
        raise argparse.ArgumentTypeError("0보다 큰 수로 적는다")
    return number


def parse(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--graphql-url", default=DEFAULT_URL)
    parser.add_argument("--location", required=True, help="이 앱의 Dagster 위치 이름")
    parser.add_argument("--code-server", help="이 앱의 코드 서버 컨테이너 이름(pause와 check에 필요)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="지금 상태를 읽는다")
    pause = sub.add_parser("pause", help="모두 멈추고 조용해질 때까지 기다린다")
    check = sub.add_parser("check", help="멈춘 상태인지 한 번 본다")
    restore = sub.add_parser("restore", help="원래 켜져 있던 것을 되살린다")
    for command in (pause, check, restore):
        command.add_argument("--state", type=_absolute, required=True, help="처음 상태를 적는 파일(절대 경로)")
    for command in (pause, restore):
        command.add_argument("--settle", type=_positive,
                             help=f"두 확인 사이의 가장 짧은 시간(초). 기본은 멈출 때 {PAUSE_SETTLE}, 되살릴 때 {RESTORE_SETTLE}")
        command.add_argument("--interval", type=_positive, default=10, help="다시 보는 간격(초)")
        command.add_argument("--max-age-hours", type=_positive, default=48)
    pause.add_argument("--timeout", type=_positive, default=1800, help="모두 멈춘 뒤 기다리는 시간(초)")
    pause.add_argument("--expect-stopped", action="append", default=[], metavar="이름")
    pause.add_argument("--long-first", action="store_true", help="짧은 주기는 돌게 두고 긴 수집부터 비운다")
    pause.add_argument("--long-timeout", type=_positive, default=3 * 3600)
    pause.add_argument("--short-max-minutes", type=int, default=15)
    pause.add_argument("--keep", action="append", default=[], metavar="이름", help="--long-first에서 함께 돌게 둘 이름")
    restore.add_argument("--timeout", type=_positive, default=RESTORE_TIMEOUT)
    for option, text in (("removed", "새 버전에서 없어진"), ("added", "새 버전에 생긴"),
                         ("lowered", "새 버전이 기본값을 꺼짐으로 내린")):
        restore.add_argument(f"--expect-{option}", action="append", default=[], metavar="이름", help=text + " 이름")
    args = parser.parse_args(argv)
    if args.command in {"pause", "check"} and not args.code_server:
        parser.error("--code-server가 필요하다")
    if args.command == "pause" and args.keep and not args.long_first:
        parser.error("--keep은 --long-first와 함께 쓴다")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse(argv)
    try:
        dagster = Dagster(args.graphql_url, args.location, args.code_server)
        if args.command == "status":
            return cmd_status(dagster, args)
        if args.command == "check":
            return cmd_check(dagster, args)
        with only_one(args.location):
            for number in _signals():
                if signal.getsignal(number) != signal.SIG_IGN:  # nohup으로 부른 것은 그대로 둔다
                    signal.signal(number, _interrupt)
            return {"pause": cmd_pause, "restore": cmd_restore}[args.command](dagster, args)
    except Exception as exc:  # noqa: BLE001 - 모르는 오류도 1(check 미통과)로 끝내지 않는다
        say(f"{args.command}: {exc}" if isinstance(exc, QuiesceError) else f"{args.command}: {type(exc).__name__} {exc}")
    except Interrupted:
        say(f"{args.command}: 중단됐다")
    if args.command == "pause" and args.state.exists():
        say(f"앞에서 멈춘 것이 남아 있을 수 있다. 되살리려면: restore --state {args.state}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
