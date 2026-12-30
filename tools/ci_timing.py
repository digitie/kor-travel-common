# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""여러 저장소의 GitHub Actions 실행 기록을 모아 PR 대기 시간과 대기열을 잰다(T-518).

읽기 전용이다. `collect`가 `gh api`로 받은 자료를 파일로 두고 `report`와 `replay`는 그 파일만 읽는다.

    python tools/ci_timing.py collect --out <폴더> --since 2026-12-18 --until 2026-12-22 --sample 25
    python tools/ci_timing.py report --data <폴더>
    python tools/ci_timing.py collect --out <폴더> --since ... --until ... --window 2026-12-21T01:30 2026-12-21T08:00
    python tools/ci_timing.py replay --data <폴더> --window 2026-12-21T01:30 2026-12-21T08:00
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import heapq
import json
from pathlib import Path
import subprocess
import sys

REPOS = {
    "common": "kor-travel-common", "map": "kor-travel-map", "pinvi": "pinvi",
    "manager": "kor-travel-docker-manager", "geo": "kor-travel-geo",
    "transport": "kor-travel-transport", "weather": "kor-travel-weather",
    "concierge": "kor-travel-concierge", "forest": "kor-travel-forest",
}
RUN_KEYS = ("id", "path", "event", "status", "conclusion", "head_sha", "head_branch", "created_at",
            "run_started_at", "updated_at", "run_attempt")
JOB_KEYS = ("name", "conclusion", "created_at", "started_at", "completed_at", "labels", "steps")
FAILED = {"failure", "timed_out", "startup_failure"}
ALL = "*"
BATCH_SECONDS = 120


def seconds(value: str) -> float:
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()


def quantile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * share
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def minutes(values: list[float]) -> str:
    if not values:
        return "0 | - | - | -"
    parts = (quantile(values, .5), quantile(values, .9), max(values))
    return f"{len(values)} | " + " | ".join(f"{part / 60:.1f}" for part in parts)


def workflow(run: dict) -> str:
    return run["path"].rsplit("/", 1)[-1]


def gh(path: str) -> dict:
    result = subprocess.run(["gh", "api", path], capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise SystemExit(f"{path}: {result.stderr.strip()}")
    return json.loads(result.stdout)


def collect_runs(owner: str, repo: str, day: str) -> list[dict]:
    found: list[dict] = []
    for page in range(1, 11):
        data = gh(f"repos/{owner}/{REPOS[repo]}/actions/runs?per_page=100&page={page}&created={day}")
        found += [{**{key: run[key] for key in RUN_KEYS}, "repo": repo} for run in data["workflow_runs"]]
        if len(found) >= data["total_count"] or not data["workflow_runs"]:
            return found
    print(f"경고: {repo} {day}는 1,000개까지만 받았다(전체 {data['total_count']})", file=sys.stderr)
    return found


def collect_jobs(owner: str, run: dict) -> tuple[str, list[dict]]:
    data = gh(f"repos/{owner}/{REPOS[run['repo']]}/actions/runs/{run['id']}/jobs?per_page=100")
    return str(run["id"]), [{key: job[key] for key in JOB_KEYS} for job in data["jobs"]]


def batches(runs: list[dict], event: str) -> list[list[dict]]:
    """같은 commit에서 함께 시작한 실행을 한 묶음으로 본다. draft 해제처럼 나중에 더해진 실행은 다른 묶음이다."""
    grouped = defaultdict(list)
    for run in runs:
        if run["event"] == event and run["conclusion"] != "skipped":
            grouped[run["repo"], run["head_sha"]].append(run)
    out = []
    for items in grouped.values():
        items.sort(key=lambda run: run["created_at"])
        current = [items[0]]
        for run in items[1:]:
            if seconds(run["created_at"]) - seconds(current[-1]["created_at"]) > BATCH_SECONDS:
                out.append(current)
                current = []
            current.append(run)
        out.append(current)
    return out


def verdict(batch: list[dict]) -> str:
    states = {run["conclusion"] for run in batch}
    if "cancelled" in states:
        return "취소"
    if states & FAILED:
        return "실패"
    if None in states:
        return "진행 중"
    # 승인 대기 등은 실패와 구분하되 첫 시도 성공 표본에도 넣지 않는다.
    return "성공" if states == {"success"} else "기타"


def batch_seconds(batch: list[dict]) -> float:
    return max(seconds(run["updated_at"]) for run in batch) - min(seconds(run["created_at"]) for run in batch)


def ran(job: dict) -> bool:
    return bool(job["conclusion"] != "skipped" and job["started_at"] and job["completed_at"])


def collect(args: argparse.Namespace) -> None:
    args.out.mkdir(parents=True, exist_ok=True)
    limit = gh("rate_limit")["resources"]["core"]
    first, last = dt.date.fromisoformat(args.since), dt.date.fromisoformat(args.until)
    days = [(first + dt.timedelta(n)).isoformat() for n in range((last - first).days + 1)]
    with ThreadPoolExecutor(5) as pool:
        parts = pool.map(lambda key: collect_runs(args.owner, *key), [(repo, day) for repo in REPOS for day in days])
        runs = list({run["id"]: run for part in parts for run in part}.values())
    (args.out / "runs.json").write_text(json.dumps(runs), encoding="utf-8")
    if args.window:
        start, end = args.window
        wanted = [run for run in runs if start <= run["created_at"] < end and run["conclusion"] != "skipped"]
    else:
        wanted = []
        for event, size in (("pull_request", args.sample), ("push", max(1, args.sample // 3))):
            clean = defaultdict(list)
            for batch in batches(runs, event):
                if verdict(batch) == "성공" and all(run["run_attempt"] == 1 for run in batch):
                    clean[batch[0]["repo"]].append(batch)
            for items in clean.values():
                items.sort(key=lambda batch: batch[0]["created_at"])
                step = max(1, len(items) / size)
                for index in range(min(size, len(items))):
                    wanted += items[int(index * step)]
    path = args.out / "jobs.json"
    jobs = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    need = [run for run in wanted if str(run["id"]) not in jobs]
    if len(need) > limit["limit"] // 2 or len(need) > limit["remaining"]:
        raise SystemExit(f"job 조회 {len(need)}회는 시간당 한도의 절반을 넘는다. 기간이나 표본을 줄인다")
    with ThreadPoolExecutor(6) as pool:
        jobs.update(pool.map(lambda run: collect_jobs(args.owner, run), need))
    path.write_text(json.dumps(jobs), encoding="utf-8")
    print(f"실행 {len(runs)}개, job을 받은 실행 {len(jobs)}개")


def load(folder: Path) -> tuple[list[dict], dict[str, list[dict]]]:
    return tuple(json.loads((folder / name).read_text(encoding="utf-8")) for name in ("runs.json", "jobs.json"))


def report(args: argparse.Namespace) -> None:
    runs, jobs = load(args.data)
    by_id = {str(run["id"]): run for run in runs}
    for event in ("pull_request", "push"):
        waits, counts = defaultdict(list), defaultdict(lambda: defaultdict(int))
        for batch in batches(runs, event):
            state = verdict(batch)
            for repo in (batch[0]["repo"], "전체"):
                counts[repo][state] += 1
                if state == "성공" and all(run["run_attempt"] == 1 for run in batch):
                    waits[repo].append(batch_seconds(batch))
        print(f"\n### {event}: 모두 끝날 때까지(분)\n\n| 저장소 | 성공 표본 | 중앙값 | p90 | 최대 | push 수 | 취소 | 실패 |\n|---|---|---|---|---|---|---|---|")
        for repo, count in counts.items():
            total = sum(count.values())
            print(f"| {repo} | {minutes(waits[repo])} | {total} | {count['취소'] / total:.0%} | {count['실패'] / total:.0%} |")
    lengths, queues, steps = defaultdict(list), defaultdict(list), defaultdict(list)
    for key, items in jobs.items():
        run = by_id[key]
        for job in items:
            if not ran(job) or job["conclusion"] != "success" or run["event"] != "pull_request":
                continue
            name = (run["repo"], workflow(run), job["name"])
            lengths[name].append(seconds(job["completed_at"]) - seconds(job["started_at"]))
            queues[name].append(max(0, seconds(job["started_at"]) - seconds(job["created_at"])))
            for step in job.get("steps") or []:
                if step["conclusion"] == "success" and step["started_at"] and step["completed_at"]:
                    steps[(*name, step["name"])].append(seconds(step["completed_at"]) - seconds(step["started_at"]))
    print("\n### PR job 실행 시간(분)\n\n| 저장소 | workflow | job | 표본 | 중앙값 | p90 | 최대 | 대기열 중앙값 | 대기열 p90 |\n|---|---|---|---|---|---|---|---|---|")
    for name in sorted(lengths):
        waited = queues[name]
        print(f"| {' | '.join(name)} | {minutes(lengths[name])} | {quantile(waited, .5) / 60:.1f} | {quantile(waited, .9) / 60:.1f} |")
    print("\n### 중앙값 30초 이상 step\n\n| 저장소 | workflow | job | step | 표본 | 중앙값(초) | p90(초) |\n|---|---|---|---|---|---|---|")
    for name in sorted(steps):
        if quantile(steps[name], .5) >= 30:
            print(f"| {' | '.join(name)} | {len(steps[name])} | {quantile(steps[name], .5):.0f} | {quantile(steps[name], .9):.0f} |")


def replay_jobs(runs: list[dict], jobs: dict[str, list[dict]], start: str, end: str) -> dict[str, dict]:
    """기록에서 job 목록을 만든다. 시작 시각이 같은 실행의 다른 job이 끝난 직후면 그 job을 기다린 것으로 본다."""
    out = {}
    for run in runs:
        key = str(run["id"])
        if key not in jobs or not start <= run["created_at"] < end:
            continue
        born, items = seconds(run["created_at"]), []
        for job in jobs[key]:
            if not ran(job) or any("macos" in label for label in job["labels"]):
                continue
            begin, finish = seconds(job["started_at"]), seconds(job["completed_at"])
            items.append({"name": job["name"], "created": seconds(job["created_at"]), "length": finish - begin,
                          "finish": finish, "kept": job["conclusion"] != "cancelled", "after": None, "lag": 0.0})
        for job in items:
            earlier = [other for other in items if other is not job and -3 <= job["created"] - other["finish"] <= 8]
            if job["created"] - born > 8 and earlier:
                before = max(earlier, key=lambda other: other["finish"])
                job["after"], job["lag"] = before["name"], max(0.0, job["created"] - before["finish"])
        out[key] = {"run": run, "created": born, "jobs": items}
    return out


def replay(plan: dict[str, dict], slots: int, gap: float = 5.0) -> tuple[list[float], dict[str, float]]:
    """job을 만든 순서대로 `slots`개 자리에 넣는다. 대기 시간 목록과 실행별 끝난 시각을 돌려준다.

    `after`가 `ALL`인 job은 그 실행의 나머지가 모두 끝난 뒤 시작한다. 실행의 `behind`는 먼저 끝나야 하는 앞 실행이다.
    """
    arrivals: list = []
    ready: list = []
    busy: list = []
    order = 0
    left = {key: len(item["jobs"]) for key, item in plan.items()}
    held = defaultdict(list)
    for key, item in plan.items():
        names = {job["name"] for job in item["jobs"]} | {ALL}
        for job in item["jobs"]:
            if job["after"] in names:
                continue
            if left.get(item.get("behind")):
                held[item["behind"]].append((key, job))
            else:
                heapq.heappush(arrivals, (job["created"], order, key, job))
                order += 1
    waited, ends = [], {}

    def leave(key: str, job: dict, now: float, done: bool) -> None:
        """끝났거나 시작하지 못하고 취소된 job을 세고, 그것을 기다리던 job을 내놓는다."""
        nonlocal order
        children = [child for child in plan[key]["jobs"] if child["after"] == job["name"]]
        left[key] -= 1
        if done:
            for child in children:
                heapq.heappush(arrivals, (now + child["lag"], order, key, child))
                order += 1
        else:
            for child in children:
                leave(key, child, now, False)
        final = [child for child in plan[key]["jobs"] if child["after"] == ALL]
        if final and job not in final and left[key] == len(final):
            for child in final:
                heapq.heappush(arrivals, (now + child["lag"], order, key, child))
                order += 1
        if not left[key]:
            for other, first in held.pop(key, []):
                heapq.heappush(arrivals, (max(now, first["created"]), order, other, first))
                order += 1

    while arrivals or busy:
        now = min(queue[0][0] for queue in (arrivals, busy) if queue)
        while busy and busy[0][0] <= now:
            _, _, key, job = heapq.heappop(busy)
            slots += 1
            ends[key] = max(ends.get(key, 0), now)
            leave(key, job, now, True)
        while arrivals and arrivals[0][0] <= now:
            created, _, key, job = heapq.heappop(arrivals)
            heapq.heappush(ready, (created, order, key, job))
            order += 1
        while slots and ready:
            created, _, key, job = heapq.heappop(ready)
            length = job["length"]
            if not job["kept"]:
                if now >= job["finish"]:
                    leave(key, job, now, False)
                    continue
                length = max(1, min(length, job["finish"] - now))
            waited.append(now - created)
            slots -= 1
            heapq.heappush(busy, (now + length + gap, order, key, job))
            order += 1
    return waited, ends


def show_replay(args: argparse.Namespace) -> None:
    runs, jobs = load(args.data)
    plan = replay_jobs(runs, jobs, *args.window)
    actual = [max(0, seconds(job["started_at"]) - seconds(job["created_at"]))
              for key in plan for job in jobs[key] if ran(job) and job["completed_at"] > job["started_at"]]
    print(f"실행 {len(plan)}개, job {sum(len(item['jobs']) for item in plan.values())}개")
    print(f"실제 대기열(분): 중앙값 {quantile(actual, .5) / 60:.1f}, p90 {quantile(actual, .9) / 60:.1f}")
    for slots in args.slots:
        waited, _ = replay(plan, slots)
        print(f"동시 {slots}개로 되돌린 값(분): 중앙값 {quantile(waited, .5) / 60:.1f}, p90 {quantile(waited, .9) / 60:.1f}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("collect", help="실행 기록을 받아 파일로 둔다")
    one.add_argument("--out", type=Path, required=True)
    one.add_argument("--owner", default="digitie")
    one.add_argument("--since", required=True)
    one.add_argument("--until", required=True)
    one.add_argument("--sample", type=int, default=25, help="저장소마다 job까지 볼 PR push 수")
    one.add_argument("--window", nargs=2, metavar=("시작", "끝"), help="이 시간에 만든 실행은 모두 job까지 받는다(UTC)")
    one.set_defaults(call=collect)
    two = commands.add_parser("report", help="PR 대기 시간과 job·step 시간 표")
    two.add_argument("--data", type=Path, required=True)
    two.set_defaults(call=report)
    three = commands.add_parser("replay", help="동시 실행 수를 바꿔 대기열을 다시 계산한다")
    three.add_argument("--data", type=Path, required=True)
    three.add_argument("--window", nargs=2, required=True, metavar=("시작", "끝"))
    three.add_argument("--slots", type=int, nargs="+", default=[20, 40])
    three.set_defaults(call=show_replay)
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args.call(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
