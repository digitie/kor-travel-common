# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""개선안을 적용했다고 보고 2026-12-21 혼잡 시간의 대기열을 다시 계산한다(T-518).

저장소 루트에서 `python -X utf8 docs/evidence/ci-2026-12/whatif.py <자료 폴더>`로 실행한다. 자료는
`tools/ci_timing.py collect --window 2026-12-21T01:30 2026-12-21T08:00`으로 받는다.
"""
from collections import defaultdict
import copy
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools import ci_timing as ci  # noqa: E402

WINDOW = ("2026-12-21T01:30", "2026-12-21T08:00")
SMALL = re.compile(r"policy|guard|journal|fragments|ledger|vendored|copies|alert|rules|redaction|alembic|migration|"
                   r"dependencies|adoption|documentation|조각|동기화|정책|Prometheus|Psycopg|contract-pin", re.I)


def relink(item):
    """지운 job을 기다리던 job은 남은 큰 시험을 기다리거나 바로 시작한다."""
    names = {job["name"] for job in item["jobs"]}
    for job in item["jobs"]:
        if job["after"] and job["after"] not in names:
            rest = [other for other in item["jobs"] if re.search(r"Python 3\.12|integration run", other["name"])]
            if rest and job not in rest:
                job["after"] = max(rest, key=lambda other: other["finish"])["name"]
            else:
                job["after"], job["created"] = None, item["created"] + 2


def one_python(plan):
    for item in plan.values():
        if item["run"]["repo"] == "map":
            item["jobs"] = [job for job in item["jobs"] if not re.search(r"Python 3\.1[13]\)", job["name"])]
            relink(item)


def merge_small(plan):
    """90초 미만 정책 검사를 push마다 job 하나로 묶는다. 실행 시간은 합의 60%(최소 45초)로 가정한다."""
    pushes = defaultdict(list)
    for item in plan.values():
        if item["run"]["repo"] != "common":
            pushes[item["run"]["repo"], item["run"]["head_sha"], item["run"]["event"]].append(item)
    for items in pushes.values():
        small = [(item, job) for item in items for job in item["jobs"] if SMALL.search(job["name"]) and job["length"] < 90]
        if len(small) < 2:
            continue
        for item, job in small[1:]:
            item["jobs"].remove(job)
        first, job = small[0]
        job.update(length=max(45, .6 * sum(other["length"] for _, other in small)), after=None, created=first["created"] + 2)
        for item in items:
            relink(item)


def no_waiting_job(plan):
    for item in plan.values():
        if ci.workflow(item["run"]) == "aggregate-ci.yml":
            item["jobs"] = []


def split_map(plan):
    """통합 시험 3개, 단위 시험 2개로 나눈다. 준비 시간 70초는 나눈 job마다 다시 든다."""
    for item in plan.values():
        if item["run"]["repo"] != "map":
            continue
        for job in list(item["jobs"]):
            parts = 3 if "integration run" in job["name"] else 2 if "Python 3.12" in job["name"] else 1
            if parts > 1 and job["length"] > 300:
                job["length"] = 70 + (job["length"] - 70) / parts
                item["jobs"] += [{**job, "name": f"{job['name']} #{n}"} for n in range(1, parts)]


def half_backend(plan):
    """가정: worker별 DB로 병렬 실행하면 세 앱의 시험 시간이 절반이 된다. 재지 않은 값이다."""
    for item in plan.values():
        for job in item["jobs"]:
            if re.search(r"backend-tests \(|python-test \(|integration-test \(", job["name"]) and job["length"] > 120 \
                    and item["run"]["repo"] in ("transport", "weather", "pinvi"):
                job["length"] = 60 + (job["length"] - 60) / 2


def main():
    runs, jobs = ci.load(Path(sys.argv[1]))
    base = ci.replay_jobs(runs, jobs, *WINDOW)
    basic = [one_python, merge_small, no_waiting_job]
    cases = [("현재", []), ("Map Python 하나", [one_python]), ("짧은 검사 묶기", [merge_small]),
             ("기다리기만 하는 job 없애기", [no_waiting_job]), ("위 셋", basic), ("위 셋 + Map 분할", [*basic, split_map]),
             ("위 넷 + 백엔드 병렬(가정)", [*basic, split_map, half_backend])]
    print("| 경우 | 대기열 중앙값 | 대기열 p90 | PR 중앙값 | PR p90 | job 수 | runner 분 |\n|---|---|---|---|---|---|---|")
    for name, changes in cases:
        plan = copy.deepcopy(base)
        for change in changes:
            change(plan)
        waited, ends = ci.replay(plan, 20)
        pushes = defaultdict(list)
        for key, item in plan.items():
            if item["run"]["event"] == "pull_request":
                pushes[item["run"]["repo"], item["run"]["head_sha"]].append((key, item))
        waits = [max(ends[key] for key, _ in items if key in ends) - min(item["created"] for _, item in items)
                 for items in pushes.values()
                 if all(item["run"]["conclusion"] == "success" for _, item in items) and any(key in ends for key, _ in items)]
        numbers = [ci.quantile(waited, .5), ci.quantile(waited, .9), ci.quantile(waits, .5), ci.quantile(waits, .9)]
        total = sum(job["length"] for item in plan.values() for job in item["jobs"]) / 60
        print(f"| {name} | " + " | ".join(f"{number / 60:.1f}" for number in numbers)
              + f" | {sum(len(item['jobs']) for item in plan.values())} | {total:.0f} |")


if __name__ == "__main__":
    main()
