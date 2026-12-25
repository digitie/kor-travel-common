# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""`tools/dagster_quiesce.py`를 일회용 PostgreSQL과 Dagster 컨테이너로 시험한다. 개발 PC(Linux/WSL)에서만 돌린다.

    python3 tests/live/dagster_quiesce/run.py <Dagster 이미지> <비어 있는 작업 폴더>

이미지에는 dagster, dagster-webserver, dagster-postgres가 있어야 한다. 이름이 `PREFIX`로 시작하는 컨테이너만 만들고 끝나면 지운다.
PR 검사에서는 돌지 않는다.
"""

import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.request


HERE = Path(__file__).resolve().parent
TOOL = HERE.parents[2] / "tools/dagster_quiesce.py"
IMAGE, WORK = sys.argv[1], Path(sys.argv[2]).resolve()
PREFIX = f"kt-quiesce-live-{os.getpid()}-"
LOC = "quiesce.live"
failed = []

DAGSTER_YAML = """storage:
  postgres:
    postgres_db: {username: postgres, password: x, hostname: 127.0.0.1, port: 5432, db_name: postgres}
run_coordinator:
  module: dagster.core.run_coordinator
  class: QueuedRunCoordinator
sensors:
  use_threads: true
  num_workers: 4
schedules:
  use_threads: true
  num_workers: 4
telemetry:
  enabled: false
"""


def docker(*args, check=True):
    done = subprocess.run(["docker", *map(str, args)], capture_output=True, text=True, check=False,
                          stdin=subprocess.DEVNULL)
    if check and done.returncode:
        raise SystemExit(f"docker {args[:3]}: {done.stderr[-1000:]}")
    return done.stdout.strip()


def start(name, *command, rev="1", ports=(), image=IMAGE, network=True):
    net = ["--network", f"container:{PREFIX}pg"] if network else []
    mounts = ["-v", f"{WORK}/home:/home-dagster:ro", "-e", "DAGSTER_HOME=/home-dagster", "-e", f"REV={rev}",
              "-v", f"{WORK}/defs.py:/app/defs.py:ro", "--entrypoint", command[0]] if network else []
    docker("run", "-d", "--init", "--name", PREFIX + name, *net, *ports, *mounts, image, *command[1 if network else 0:])


def code_server(rev):
    start("app", "dagster", "code-server", "start", "-h", "127.0.0.1", "-p", "4000", "-f", "/app/defs.py",
          "--location-name", LOC, rev=rev)


def graphql(query, **variables):
    request = urllib.request.Request(URL, json.dumps({"query": query, "variables": variables}).encode(),
                                     {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if payload.get("errors"):
        raise RuntimeError(payload["errors"])
    return payload["data"]


def until(what, function, seconds=180):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if value := function():
                return value
        except Exception as exc:  # 아직 뜨지 않은 동안의 실패
            last = exc
        time.sleep(1)
    raise SystemExit(f"{what}: 시간 초과 {locals().get('last')}")


def items():
    nodes = graphql("""{repositoriesOrError{... on RepositoryConnection{nodes{
      schedules{id name scheduleState{status ticks(limit:50){timestamp status}}}
      sensors{id name sensorState{status ticks(limit:3){timestamp status}}}}}}}""")["repositoriesOrError"]["nodes"]
    return {i["name"]: {"id": i["id"], **(i.get("scheduleState") or i.get("sensorState"))}
            for node in nodes for i in node["schedules"] + node["sensors"]}


def statuses():
    return {name: item["status"] for name, item in items().items()}


def change(field, name, kind="schedule"):
    selector = {"repositoryLocationName": LOC, "repositoryName": "__repository__", f"{kind}Name": name}
    result = graphql(f"mutation($s:{kind.title()}Selector!){{{field}({kind}Selector:$s){{__typename}}}}", s=selector)[field]
    assert result["__typename"] in {"ScheduleStateResult", "Sensor"}, result


def launch_slow():
    selector = {"repositoryLocationName": LOC, "repositoryName": "__repository__", "jobName": "slow"}
    graphql("mutation($p:ExecutionParams!){launchRun(executionParams:$p){__typename}}",
            p={"selector": selector, "mode": "default", "runConfigData": {}})


def run_ids():
    return {r["runId"] for r in graphql("{runsOrError(limit:500){... on Runs{results{runId}}}}")["runsOrError"]["results"]}


def command(*args):
    return [sys.executable, str(TOOL), "--graphql-url", URL, "--location", LOC, "--code-server", PREFIX + "app", *args]


def tool(*args):
    done = subprocess.run(command(*args), capture_output=True, text=True, check=False)
    print("   " + done.stdout.replace("\n", "\n   ") + done.stderr, flush=True)
    return done.returncode, done.stdout


def expect(name, condition, note=""):
    print(("PASS " if condition else "FAIL ") + name + (f" ({note})" if note else ""), flush=True)
    if not condition:
        failed.append(name)


STOPPED = [part for name in ("off_by_hand", "removed_later", "off_check") for part in ("--expect-stopped", name)]


def pause(state, *args):
    return command("pause", "--state", state, "--settle", "15", "--interval", "3", *STOPPED, *args)


def slow_check_running():
    return any(t["status"] == "STARTED" for t in items()["slow_check"]["ticks"])


def scenario():
    graphql_stop = "mutation($i:String){stopRunningSchedule(id:$i){__typename}}"
    change("startSchedule", "on_by_hand")
    graphql(graphql_stop, i=items()["off_by_hand"]["id"])
    original = statuses()
    print(f"처음: 켜짐 {sum(s == 'RUNNING' for s in original.values())} / {len(original)}", flush=True)

    print("1. 돌던 감지기와 실행이 있을 때 멈춘다", flush=True)
    launch_slow()
    until("느린 확인", slow_check_running)
    state = str(WORK / "first.json")
    code, out = tool(*pause(state)[len(command()):])
    ended = time.time()
    expect("pause 성공", code == 0, f"또 멈춘 것 {out.count('다시 켜져서')}건")
    expect("모두 꺼짐", set(statuses().values()) == {"STOPPED"})
    expect("느린 확인이 끝난 뒤에 돌아옴", not slow_check_running())
    before = run_ids()
    time.sleep(150)
    expect("150초 뒤에도 모두 꺼짐", set(statuses().values()) == {"STOPPED"})
    expect("멈춘 동안 새 실행이 없음", run_ids() == before)
    expect("check 통과", tool("check", "--state", state)[0] == 0)
    expect("pause를 다시 불러도 같음", tool(*pause(state)[len(command()):])[0] == 0)

    print("2. 코드 서버를 새 버전으로 바꾸고 되살린다", flush=True)
    docker("rm", "-f", PREFIX + "app")
    code_server("2")
    restored = time.time()  # 새 목록을 읽히는 일은 도구가 한다
    code, out = tool("restore", "--state", state, "--settle", "15", "--interval", "3")
    expect("이름을 주지 않으면 6", code == 6 and "lowered_later" in out and "added_later" in out)
    expect("놓친 시각을 알림", re.search("멈춘 동안 지나간 시각 .*일정 every_two_minutes", out))
    code, out = tool("restore", "--state", state, "--settle", "15", "--interval", "3", "--expect-removed", "removed_later",
                     "--expect-added", "added_later", "--expect-lowered", "lowered_later")
    expect("이름을 주면 성공", code == 0)
    want = {n: s for n, s in original.items() if n != "removed_later"} | {"added_later": "STOPPED", "lowered_later": "STOPPED"}
    time.sleep(130)
    now = items()
    expect("130초 뒤에도 처음 상태", {n: i["status"] for n, i in now.items()} == want)
    for name in ("every_two_minutes", "on_by_hand"):
        stamps = [t["timestamp"] for t in now[name]["ticks"]]
        expect(f"{name}: 멈춘 동안의 시각은 실행하지 않음", not [t for t in stamps if ended < t < restored])
        expect(f"{name}: 다시 돈다", any(t > restored for t in stamps))
    changed = run_ids()
    expect("restore를 또 불러도 성공", tool("restore", "--state", state)[0] == 0 and changed <= run_ids())

    print("3. 대조: 같은 경우에 reset을 쓰면 놓친 시각이 실행된다", flush=True)
    graphql(graphql_stop, i=items()["every_two_minutes"]["id"])
    stopped = time.time()
    time.sleep(130)
    # 예정 시각 직후에 되돌린다. 새 예정 시각이 daemon의 확인보다 먼저 오면 새 것만 돌아 대조가 되지 않는다.
    time.sleep(120 - time.time() % 120 + 5)
    change("resetSchedule", "every_two_minutes")
    reset = time.time()
    time.sleep(75)  # daemon은 일정을 1분마다 확인한다
    ticks = [round(t["timestamp"] - reset) for t in items()["every_two_minutes"]["ticks"]]
    expect("reset은 멈춘 동안의 시각을 실행함", any(stopped - reset < t < -1 for t in ticks), f"reset에서 센 초 {ticks[:3]}")

    print("4. 도중에 끊긴다", flush=True)
    global STOPPED
    STOPPED = [p for n, s in statuses().items() if s == "STOPPED" for p in ("--expect-stopped", n)]
    original = statuses()
    for number, expected in ((signal.SIGTERM, 5), (signal.SIGKILL, -9)):
        state = str(WORK / f"{number.name}.json")
        with subprocess.Popen(pause(state), stdout=subprocess.PIPE, text=True) as child:
            for line in child.stdout:
                if "감지기 fast_check_10" in line:  # 앞의 것은 이미 멈췄다
                    break
            child.send_signal(number)
            child.stdout.read()
        expect(f"{number.name}: 종료 코드", child.returncode == expected, str(child.returncode))
        if number == signal.SIGKILL:
            expect("SIGKILL: 일부가 꺼진 채 파일이 남음", statuses() != original and Path(state).exists())
            expect("SIGKILL: restore 성공", tool("restore", "--state", state, "--settle", "15")[0] == 0)
        expect(f"{number.name}: 처음 상태", statuses() == original)

    print("5. 운영자가 끈 것은 말없이 켜지 않는다", flush=True)
    state = str(WORK / "by-hand.json")
    expect("pause 성공", tool(*pause(state)[len(command()):])[0] == 0)
    expect("이름이 다르면 6", tool("restore", "--state", state, "--settle", "15", "--expect-added", "none")[0] == 6)
    graphql(graphql_stop, i=items()["on_by_hand"]["id"])
    code, out = tool("restore", "--state", state, "--settle", "15")
    expect("이름을 알리고 4", code == 4 and "켜지 않았다: 일정 on_by_hand" in out and statuses()["on_by_hand"] == "STOPPED")
    expect("--turn-on이면 성공", tool("restore", "--state", state, "--settle", "15", "--turn-on", "on_by_hand")[0] == 0)
    expect("처음 상태", statuses() == original)

    print("6. 시간 초과", flush=True)
    launch_slow()
    code, _ = tool(*pause(str(WORK / "late.json"), "--timeout", "5")[len(command()):])
    expect("시간을 넘기면 3", code == 3)
    expect("시간을 넘겨도 처음 상태", statuses() == original)

    print("7. 멈춤이 덮이는 일이 실제로 생기는지 센다(도구 없이 멈추기만 한다)", flush=True)
    flipped = 0
    for _ in range(10):
        targets = {n: i["id"] for n, i in items().items() if n.startswith("fast_check")}
        for identity in targets.values():
            graphql("mutation($i:String){stopSensor(id:$i){__typename}}", i=identity)
        time.sleep(4)
        flipped += sum(statuses()[n] == "RUNNING" for n in targets)
        for name in targets:
            change("startSensor", name, "sensor")
        time.sleep(2)
    print(f"   200번 멈춰서 다시 켜진 것 {flipped}번", flush=True)


def main():
    global URL
    (WORK / "home").mkdir(parents=True)
    (WORK / "home/dagster.yaml").write_text(DAGSTER_YAML)
    (WORK / "home/workspace.yaml").write_text(
        f"load_from:\n  - grpc_server: {{host: 127.0.0.1, port: 4000, location_name: {LOC}}}\n")
    shutil.copy(HERE / "defs.py", WORK / "defs.py")
    subprocess.run(["chmod", "-R", "a+rX", str(WORK)], check=True)
    try:
        start("pg", network=False, image="postgres:18", ports=["-e", "POSTGRES_PASSWORD=x", "-p", "127.0.0.1::3000"])
        until("PostgreSQL", lambda: "accepting" in docker("exec", PREFIX + "pg", "pg_isready", "-h", "127.0.0.1", check=False))
        URL = f"http://{docker('port', PREFIX + 'pg', '3000').splitlines()[0]}/graphql"
        code_server("1")
        start("web", "dagster-webserver", "-h", "0.0.0.0", "-p", "3000", "-w", "/home-dagster/workspace.yaml")
        until("webserver", lambda: "slow_check" in items())
        start("daemon", "dagster-daemon", "run", "-w", "/home-dagster/workspace.yaml")
        until("daemon", lambda: items()["fast_check_0"]["ticks"])
        print("Dagster", graphql("{version}")["version"], flush=True)
        scenario()
        print("실패: " + ", ".join(failed) if failed else "모두 통과", flush=True)
    finally:
        if failed or sys.exc_info()[0]:
            for name in ("app", "web", "daemon"):
                print(f"--- {name}", docker("logs", "--tail", "15", PREFIX + name, check=False)[-1500:])
        docker("rm", "-fv", *[PREFIX + n for n in ("daemon", "web", "app", "pg")], check=False)
    return bool(failed)


URL = ""
if __name__ == "__main__":
    sys.exit(main())
