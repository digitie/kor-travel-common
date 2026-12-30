# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""실제 Dagster code server로 저장한 주기의 반영을 본다. 설계 §2의 사실을 실행으로 확인한다."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

pytest.importorskip("dagster_graphql")
pytestmark = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux code server")

DEFINITIONS = '''
import json, time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from dagster import Definitions, ScheduleDefinition, job, op
from kortravelcommon.collection_sampler import mark_current_run
from kortravelcommon.collection_spec import CollectionSpec, EditRule, Recommendation
from kortravelcommon.dagster_schedule_settings import load_schedule_settings
from kortravelcommon.schedule_settings import ScheduleSetting

HERE = Path(__file__).parent
if (HERE / "broken").exists():
    raise RuntimeError("broken")

def read():
    found = {}
    for name, (cron, revision) in json.loads((HERE / "settings.json").read_text()).items():
        now = datetime.now(UTC)
        found[name] = ScheduleSetting(
            name, cron, "0 3 * * *", revision, None, None, None, now, "k", "r")
    return found

SPEC = CollectionSpec(
    schedule="ferry", label="x", kind="timetable", provides="x",
    recommended=Recommendation(cron="0 3 * * *", reason="x"),
    edit=EditRule(editable=frozenset({"interval", "time"}), min_interval=timedelta(hours=1),
                  max_interval=timedelta(days=2)))
settings = load_schedule_settings(read, [SPEC])

@op
def work(context):
    mark_current_run(context.run_id, context.job_name)
    for _ in range(300):
        if (HERE / "finish").exists():
            return
        time.sleep(0.2)

@job(tags={"group": "slow"})
def ferry_job():
    work()

defs = Definitions(jobs=[ferry_job], schedules=[ScheduleDefinition(
    name="ferry", job=ferry_job, cron_schedule=settings.cron("ferry", "0 3 * * *"),
    execution_timezone="Asia/Seoul", metadata=settings.metadata("ferry"),
    should_execute=settings.should_execute("ferry"))])
'''


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def location(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Path, int, int]]:
    home = tmp_path / "home"
    home.mkdir()
    # code server는 TMPDIR에 Unix 소켓을 만든다. 경로가 107자를 넘으면 뜨지 못하므로, pytest의 임시
    # 폴더가 깊어도 짧은 곳을 쓴다.
    short = tempfile.TemporaryDirectory(prefix="kt-", dir="/tmp")
    (tmp_path / "temporary").symlink_to(short.name)
    (home / "dagster.yaml").write_text(
        "telemetry:\n  enabled: false\n"
        "run_coordinator:\n  module: dagster.core.run_coordinator\n"
        "  class: DefaultRunCoordinator\n"
    )
    (tmp_path / "defs.py").write_text(DEFINITIONS)
    (tmp_path / "settings.json").write_text("{}")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    source = str(Path(__file__).parents[1] / "src")
    monkeypatch.setenv("DAGSTER_HOME", str(home))
    env = {**os.environ, "PYTHONPATH": source, "TMPDIR": short.name}
    server = subprocess.Popen(
        [sys.executable, "-m", "dagster", "code-server", "start", "-h", "127.0.0.1", "-p",
         str(port), "-f", str(tmp_path / "defs.py"), "--location-name", "ours"],
        env=env, cwd=tmp_path, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(200):
            try:
                socket.create_connection(("127.0.0.1", port), 1).close()
                break
            except OSError:
                assert server.poll() is None
                time.sleep(0.2)
        yield tmp_path, port, server.pid
    finally:
        (tmp_path / "finish").touch()
        server.terminate()
        try:
            server.wait(20)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()
        short.cleanup()


@pytest.mark.anyio
async def test_change_reload_failure_and_recovery(location: tuple[Path, int, int]) -> None:
    from dagster import DagsterInstance
    from dagster._core.workspace.context import WorkspaceProcessContext
    from dagster._core.workspace.load_target import GrpcServerTarget
    from dagster_graphql.schema import create_schema

    from kortravelcommon.collection_sampler import _stat
    from kortravelcommon.schedule_apply import (
        ScheduleApplier,
        ScheduleReloadError,
        read_run_history,
        read_run_limits,
        read_schedules,
    )
    from kortravelcommon.schedule_settings import ScheduleSetting

    folder, port, _server = location
    schema = create_schema()
    marks: list[tuple[str, int, str]] = []
    stored: dict[str, ScheduleSetting] = {}

    def save(cron: str | None, revision: int) -> None:
        from datetime import UTC, datetime

        now = datetime.now(UTC)
        stored["ferry"] = ScheduleSetting(
            "ferry", cron, "0 3 * * *", revision, None, None, None, now, "kim", "x"
        )
        (folder / "settings.json").write_text(json.dumps({"ferry": [cron, revision]}))

    async def read() -> dict[str, ScheduleSetting]:
        return stored

    async def mark(*args: object) -> None:
        marks.append(args)  # type: ignore[arg-type]

    target = GrpcServerTarget(host="127.0.0.1", port=port, socket=None, location_name="ours")
    with DagsterInstance.get() as instance, WorkspaceProcessContext(instance, target) as process:

        async def graphql(query: str, variables: dict[str, object]) -> dict[str, object]:
            context = process.create_request_context()
            result = await schema.execute_async(query, variables=variables, context_value=context)
            assert result.errors is None, result.errors
            assert result.data is not None
            return {"data": result.data}

        async def current():  # noqa: ANN202
            return next(iter(await read_schedules(graphql)), None)

        applier = ScheduleApplier(graphql, location="ours", read=read, mark=mark)
        first = await current()
        assert first is not None and (first.cron, first.running, first.source) == (
            "0 3 * * *", False, "default"
        )
        # `tags`만 준 job의 실행 tag는 GraphQL의 `runTags`에 나오지 않는다.
        assert first.run_tags["group"] == "slow"
        # 동시 실행 제한과 실행 기록도 실제 Dagster에서 그대로 읽힌다.
        limits = await read_run_limits(graphql)
        assert (limits.total, limits.slots({}, [])) == (None, ())
        assert await read_run_history(graphql, since=0.0) == []
        selector = {
            "repositoryLocationName": "ours", "repositoryName": first.repository,
            "scheduleName": "ferry",
        }
        await graphql(
            "mutation($s: ScheduleSelector!) "
            "{ startSchedule(scheduleSelector: $s) { __typename } }",
            {"s": selector},
        )

        # 도는 실행은 다시 읽어도 멈추지 않는다.
        launched = await graphql(
            "mutation($p: ExecutionParams!) { launchRun(executionParams: $p) { __typename "
            "... on LaunchRunSuccess { run { runId } } } }",
            {"p": {"selector": {
                "repositoryLocationName": "ours", "repositoryName": first.repository,
                "jobName": "ferry_job"}, "runConfigData": {}}},
        )
        run_id = launched["data"]["launchRun"]["run"]["runId"]  # type: ignore[index]
        found: dict[int, str] = {}
        for _ in range(150):
            found = {
                int(path.stem): json.loads(path.read_text())["run_id"]
                for path in (folder / "temporary").glob("kt-collection-runs-*/*.json")
            }
            if found:
                break
            time.sleep(0.2)
        worker, = found
        assert found[worker] == run_id
        running = _stat(Path("/proc"), worker)
        assert running is not None
        parent = Path(f"/proc/{running.parent}/cmdline").read_bytes().split(b"\0")
        assert b"grpc" in parent  # 실행은 code server(api grpc)의 자식이다.

        # 바꾸면 cron과 번호가 실리고 켜짐 상태는 남는다.
        save("5 */6 * * *", 1)
        assert await applier.apply() == []
        changed = await current()
        assert changed is not None and (changed.cron, changed.running, changed.revision) == (
            "5 */6 * * *", True, 1
        )
        assert marks == [("ferry", 1, "5 */6 * * *")]
        assert _stat(Path("/proc"), worker) is not None

        # 잘못된 값은 그 일정만 기본값이 된다.
        save("* * * * *", 2)
        assert await applier.apply() == ["ferry"]
        invalid = await current()
        assert invalid is not None and (invalid.cron, invalid.source) == ("0 3 * * *", "invalid")
        assert len(marks) == 1

        # 다시 읽기에 실패하면 옛 정의로 돌아가지 않는다. 고친 뒤 다시 읽으면 켜짐 상태도 그대로다.
        save("5 */8 * * *", 3)
        (folder / "broken").touch()
        with pytest.raises(ScheduleReloadError):
            await applier.apply()
        assert await current() is None and not await applier.ready()
        (folder / "broken").unlink()
        assert await applier.reload() == []
        recovered = await current()
        assert recovered is not None and (recovered.cron, recovered.running) == (
            "5 */8 * * *", True
        )

        (folder / "finish").touch()
        for _ in range(150):
            run = instance.get_run_by_id(run_id)
            assert run is not None
            if run.is_finished:
                break
            time.sleep(0.2)
        assert run.is_success
