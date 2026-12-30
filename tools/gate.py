# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""필수 검사 `gate`의 판정(ADR-027). `.github/actions/gate`가 부른다.

앞 job이 모두 성공해야 성공한다. 건너뛴 job은 `changes`가 성공했고, 그 job에 연결한 출력이 모두 'false'일 때만
인정한다. 실패, 취소, 이유 없는 건너뜀, 읽을 수 없는 값은 모두 실패다.
"""
from __future__ import annotations

import json
import os
import sys

CHANGES = "changes"


def parse_skippable(text: str) -> dict[str, list[str]]:
    """`job: 출력` 또는 `job: 출력, 출력` 줄을 읽는다. `#` 뒤는 주석이다."""
    found: dict[str, list[str]] = {}
    for raw in text.splitlines():
        line = raw.partition("#")[0].strip()
        if not line:
            continue
        job, separator, names = line.partition(":")
        job, outputs = job.strip(), [name.strip() for name in names.split(",")]
        if not separator or not job or not all(outputs) or job in found or job == CHANGES:
            raise ValueError(f"skippable 줄을 읽을 수 없습니다: {line!r}")
        found[job] = outputs
    return found


def judge(needs: object, skippable: dict[str, list[str]], *, stacked: bool = False) -> list[tuple[str, bool, str]]:
    """job마다 (이름, 통과 여부, 이유)를 돌려준다."""
    if not isinstance(needs, dict) or not needs:
        raise ValueError("needs가 비어 있습니다. gate의 needs에 앞 job을 모두 적습니다")
    unknown = sorted(set(skippable) - set(needs))
    if unknown:
        raise ValueError(f"skippable에 적은 job이 needs에 없습니다: {', '.join(unknown)}")
    if skippable and CHANGES not in needs:
        raise ValueError("skippable을 쓰려면 needs에 changes가 있어야 합니다")
    scope = needs.get(CHANGES) or {}
    outputs = scope.get("outputs") or {}
    rows = []
    for job, state in needs.items():
        result = state.get("result") if isinstance(state, dict) else None
        if result == "success":
            rows.append((job, True, "성공"))
        elif result == "failure":
            rows.append((job, False, "실패"))
        elif result == "cancelled":
            rows.append((job, False, "취소됨"))
        elif result != "skipped":
            rows.append((job, False, f"알 수 없는 결과 {result!r}"))
        elif job not in skippable:
            rows.append((job, False, "건너뜀. 건너뛸 수 있는 job이 아니다"))
        elif stacked and not (job == "live-e2e" and skippable[job] == ["live"]):
            rows.append((job, False, "기본 브랜치 대상 여부가 확인되지 않아 범위를 줄일 수 없다"))
        elif scope.get("result") != "success":
            rows.append((job, False, "건너뜀. 범위 판정(changes)이 성공하지 않았다"))
        else:
            values = {name: outputs.get(name) for name in skippable[job]}
            shown = ", ".join(f"{name}={value!r}" for name, value in values.items())
            if all(value == "false" for value in values.values()):
                rows.append((job, True, f"건너뜀. 바뀐 것이 없다({shown})"))
            else:
                rows.append((job, False, f"건너뜀. 범위 판정은 필요 없다고 하지 않았다({shown})"))
    return rows


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        base = os.environ.get("GATE_BASE")
        stacked = os.environ.get("GATE_PR") == "true" and (not base or base != os.environ.get("GATE_DEFAULT"))
        rows = judge(json.loads(os.environ.get("NEEDS", "")), parse_skippable(os.environ.get("SKIPPABLE", "")),
                     stacked=stacked)
    except ValueError as error:
        print(f"::error title=gate::{error}")
        return 1
    lines = ["| job | 판정 | 이유 |", "|---|---|---|"]
    lines += [f"| {job} | {'통과' if passed else '**막음**'} | {reason} |" for job, passed, reason in rows]
    print("\n".join(lines))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    blocked = [(job, reason) for job, passed, reason in rows if not passed]
    for job, reason in blocked:
        print(f"::error title=gate: {job}::{reason}")
    return 1 if blocked else 0


if __name__ == "__main__":
    raise SystemExit(main())
