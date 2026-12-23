# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""common의 PR에서 어떤 검사가 필요한지 정한다(ci.yml의 changes job).

기본은 실행이다. 결과에 영향이 없다고 확인한 경로만 바뀌었을 때 false를 낸다. 규칙은 GitHub 경로 필터와 같다:
위에서 아래로 보고 마지막에 맞은 줄이 이긴다. 비교할 수 없으면 실패하고, 그러면 gate도 막는다.

범위는 base가 기본 branch일 때만 줄인다. 다른 branch에 쌓은 PR은 `--base`를 비워 모두 돌린다. PR의 base를 바꿔도 검사가
다시 돌지 않아, 옛 base와 비교해 건너뛴 결과가 그대로 남기 때문이다.

    python3 tools/ci_changes.py --base HEAD^1
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import subprocess

RULES = {
    # sync_frontend_policy.mjs는 docs/standards를, UI 시험과 생성기는 Python의 ops 자료와 admin_roles.py를 읽는다.
    "frontend": (
        "**", "!docs/**", "docs/standards/**", "!*.md", "!packages/py/**",
        "packages/py/kor-travel-common/src/kortravelcommon/ops/**", "packages/py/kor-travel-common/tests/ops/**",
        "packages/py/kor-travel-common/src/kortravelcommon/admin_roles.py",
        "!tools/*.py", "!tests/*.py", ".*", ".github/**",
    ),
    # 패키지 밖에서 읽는 파일은 다시 넣는다: UI 계약 둘(test_ops_primitives, test_admin_roles_issues_vocab), Prometheus
    # fixture와 검사 도구(test_testing_prometheus), 지연 판정 문서의 코드(test_cron_period).
    # versions.json은 ops-postgres가 SQLAlchemy 기준으로 읽어 빼지 않는다.
    "python": (
        "**", "!docs/**", "docs/architecture/schedule-settings.md", "!*.md", "!packages/ui/**",
        "packages/ui/src/ops-contract.schema.json", "packages/ui/src/admin-roles-issues.ts",
        "!packages/tokens/**", "!packages/toast/**", "!tools/**", "tools/prometheus_rules_lint.py",
        "!tests/**", "tests/fixtures/prometheus/**", "!vendor/**", "!package.json", "!package-lock.json",
        "!frontend-dependencies.json", "!frontend-artifacts.json", "!consumers.pins.json", ".*", ".github/**",
    ),
    # 재사용 workflow와 action이 읽는 것. 도구의 단위 시험은 docs가 늘 돌린다.
    "selftest": (
        ".github/workflows/**", ".github/actions/**", "tools/**", "tests/fixtures/**", "consumers.pins.json",
        "tests/test_consumer_pins.py", ".nvmrc", ".npmrc", "package.json", "package-lock.json", "versions.json",
        ".prod-redaction-patterns", "packages/tokens/tokens.css", "packages/py/kor-travel-common/pyproject.toml",
        "packages/py/kor-travel-common/uv.lock",
    ),
}
# 범위와 통과를 정하는 도구. 바뀌면 그 판정을 믿지 않고 모두 돌린다.
JUDGES = {"tools/ci_changes.py", "tools/gate.py", "tools/policy.py"}


def matches(pattern: str, path: str) -> bool:
    regex = "".join(".*" if part == "**" else "[^/]*" if part == "*" else re.escape(part)
                    for part in re.split(r"(\*\*|\*)", pattern))
    return re.fullmatch(regex, path, re.DOTALL) is not None


def needed(rules: tuple[str, ...], path: str) -> bool:
    result = False
    for rule in rules:
        if matches(rule.removeprefix("!"), path):
            result = not rule.startswith("!")
    return result


def decide(paths: list[str]) -> dict[str, bool]:
    if not paths or JUDGES & set(paths):
        return dict.fromkeys(RULES, True)
    return {name: any(needed(rules, path) for path in paths) for name, rules in RULES.items()}


def changed(base: str, root: Path = Path(".")) -> list[str]:
    # 이름을 바꾼 파일은 옛 경로와 새 경로를 모두 본다.
    out = subprocess.run(["git", "diff", "--name-only", "--no-renames", "-z", base, "HEAD", "--"], cwd=root, check=True,
                         capture_output=True, encoding="utf-8").stdout
    return [path for path in out.split("\0") if path]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default="", help="비우면 모두 돌린다")
    args = parser.parse_args(argv)
    result = decide(changed(args.base) if args.base else [])
    lines = [f"{name}={str(value).lower()}" for name, value in result.items()]
    print("\n".join(lines))
    if target := os.environ.get("GITHUB_OUTPUT"):
        with open(target, "a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
