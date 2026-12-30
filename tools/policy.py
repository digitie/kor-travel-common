# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""앱의 공통 정책 검사를 한 번에 돌린다(CI-48). CI의 `policy` job과 push 전 확인이 같은 명령을 쓴다.

앱 저장소에서, common checkout이 옆에 있을 때:
    python ../kor-travel-common/tools/policy.py

무엇을 검사할지는 앱 루트의 `kor-travel-common.policy.toml`이 정한다. 하나가 실패해도 나머지를 모두 돌리고,
실패한 검사의 이름과 출력을 마지막에 모아 보인다. 로컬에서는 앱의 workflow가 고정한 common 커밋을 내려받아
그 판의 검사기를 쓴다. 옆 checkout이 최신이어도 CI와 결과가 같다.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import tomllib

COMMON = Path(__file__).resolve().parents[1]
CONFIG = "kor-travel-common.policy.toml"
SCHEMA = "kor-travel-common.policy.v1"
SOURCE = "https://github.com/digitie/kor-travel-common"
# 한 커밋이어야 하는 참조: policy, common의 action, 도구를 쓰려고 받는 common checkout.
PIN = re.compile(r"digitie/kor-travel-common/\.github/(?:workflows/policy-check\.yml|actions/[\w-]+)@([0-9a-f]{40})\b")
CHECKOUT = re.compile(r"^( +)repository:\s*['\"]?digitie/kor-travel-common['\"]?\s*(?:#.*)?$")
PROMTOOL = "prom/prometheus:v2.53.1"
TIMEOUT = 600
# common의 selftest만 .github/workflows 밖의 예시를 검사한다.
FIXTURE = "common-ci-report-fixture"
# 표 이름 → (필수 키, 선택 키). 모르는 표와 키는 오타로 보고 거절한다.
TABLES = {
    "gate": ((), ("workflow", "outside", "exceptions")),
    "adoption": (("app", "lock", "palette", "ux"), ("tokens-only", "tools-only", "token-file", "external")),
    "python": ((), ("root", "constraints", "build-tools", "python-version")),
    "frontend": (("package", "lock"), ("workspace", "profile", "root", "toolchain-manifests", "node-dockerfiles")),
    "migrations": ((), ("config", "require-path-literals")),
    "deployed": (("versions", "list"), ("suffixes", "max-pending")),
    "fragments": ((), ("config",)),
    "ledger": ((), ("config",)),
    "vendored": ((), ("manifest",)),
    "redaction": ((), ("scope", "patterns", "changed-only")),
    "links": ((), ()),
    "alerts": ((), ("root", "config", "promtool-image")),
    "own": (("name", "run"), ("pull-request-only",)),
}


class ConfigError(ValueError):
    """설정이나 실행 조건이 잘못됐다."""


@dataclass
class Check:
    name: str
    commands: list[list[str]]
    cwd: Path
    env: dict[str, str] = field(default_factory=dict)
    needs: tuple[str, ...] = ()


@dataclass
class Result:
    name: str
    state: str  # 통과, 실패, 못 돌림
    seconds: float
    output: str


def git(root: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        raise ConfigError(f"git {args[0]} 실패: {done.stderr.strip()}")
    return done.stdout.strip()


def inside(root: Path, value: object, label: str) -> str:
    """저장소 안의 상대 경로만 받는다."""
    text = value.rstrip("/") if isinstance(value, str) else ""
    if text != "." and (not text or "\\" in text or Path(text).is_absolute() or text.startswith("/")
                        or any(part in ("", ".", "..") for part in text.split("/"))):
        raise ConfigError(f"{label}: 저장소 안의 상대 경로가 아닙니다: {value!r}")
    root = root.resolve()
    target = (root / text).resolve()
    if target != root and root not in target.parents:
        raise ConfigError(f"{label}: 저장소 밖을 가리킵니다: {value!r}")
    if not target.exists():
        raise ConfigError(f"{label}: 없습니다: {value!r}")
    return text


def read_config(text: str) -> tuple[str, dict[str, list[dict]]]:
    data = tomllib.loads(text)
    if data.pop("schema", None) != SCHEMA:
        raise ConfigError(f"schema는 {SCHEMA!r}이어야 합니다")
    repo = data.pop("repo", None)
    if not isinstance(repo, str) or not repo:
        raise ConfigError("repo가 없습니다")
    tables: dict[str, list[dict]] = {}
    for name, value in data.items():
        if name not in TABLES:
            raise ConfigError(f"모르는 항목입니다: {name}")
        rows = value if isinstance(value, list) else [value]
        required, optional = TABLES[name]
        for row in rows:
            if not isinstance(row, dict):
                raise ConfigError(f"[{name}]은 표여야 합니다")
            missing, unknown = set(required) - set(row), set(row) - set(required) - set(optional)
            if missing or unknown:
                raise ConfigError(f"[{name}] 빠진 키 {sorted(missing)}, 모르는 키 {sorted(unknown)}")
        if not rows or name in ("gate", "adoption", "links") and len(rows) != 1:
            raise ConfigError(f"[{name}]은 하나만 있어야 합니다")
        tables[name] = rows
    return repo, tables


def job_blocks(text: str) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """workflow를 최상위 키와 job별 줄로 나눈다.

    의존성 없이 돌아야 해서 YAML을 다 읽지 않는다. 대신 **표준 모양이 아니면 거절한다.** 최상위 키는 들여쓰지 않고, job 이름은
    두 칸, job의 설정은 네 칸이며 `키: 값`으로 적는다. job의 설정에는 따옴표, 콜론 앞 공백, 한 줄 표기를 쓰지 않는다. 읽지 못한
    줄을 넘기면 건너뛰는 조건이나 부르는 파일을 놓친다.
    """
    top: dict[str, list[str]] = {}
    jobs: dict[str, list[str]] = {}
    current: list[str] | None = None
    section, keys = "", set()
    for number, raw in enumerate(text.splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        where = f"workflow {number}행"
        indent = len(raw) - len(raw.lstrip(" "))
        if raw[indent] == "\t":
            raise ConfigError(f"{where}: 탭 들여쓰기는 읽지 못합니다")
        if indent == 0:
            key = re.fullmatch(r"(['\"]?)([A-Za-z][\w-]*)\1:( .*)?", raw)
            if not key or key[2] in top:
                raise ConfigError(f"{where}: 최상위 키를 읽지 못하거나 두 번 있습니다")
            section = key[2]
            current = top[section] = [key[3] or ""]
        elif section == "jobs" and indent < 4:
            key = re.fullmatch(r"  ([A-Za-z_][\w-]*):(?:\s+#.*)?", raw)
            if not key or key[1] in jobs:
                raise ConfigError(f"{where}: job은 두 칸 들여쓰고 `이름:`만 적습니다. 같은 이름은 한 번만 씁니다")
            current, keys = jobs.setdefault(key[1], []), set()
        elif section == "jobs":
            if current is None or current is top["jobs"]:
                raise ConfigError(f"{where}: job 이름이 없습니다")
            key = re.fullmatch(r"    ([a-z][a-z-]*):( .*)?", raw)
            if indent == 4 and (not key or key[1] in keys) or not keys and not key:
                raise ConfigError(f"{where}: job의 설정은 네 칸 들여쓰고 `키: 값`으로 적습니다. 따옴표를 쓰거나 두 번 적지 않습니다")
            if key:
                keys.add(key[1])
            current.append(raw)
        elif current is None:
            raise ConfigError(f"{where}: 최상위 키가 없습니다")
        else:
            current.append(raw)
    if not jobs:
        raise ConfigError("workflow에서 job을 찾지 못했습니다")
    return top, jobs


def job_value(lines: list[str], name: str) -> str | None:
    """job 바로 아래 키의 값. 여러 줄 목록은 쉼표로 잇는다."""
    for index, line in enumerate(lines):
        found = re.fullmatch(rf" {{4}}{re.escape(name)}:(.*)", line)
        if not found:
            continue
        parts = [re.sub(r"\s+#.*$", "", found[1]).strip()]
        for follow in lines[index + 1:]:
            if re.match(r" {4}[A-Za-z_]", follow):
                break
            parts.append(re.sub(r"\s+#.*$", "", follow).strip().removeprefix("- "))
        head, rest = parts[0], [part.strip(",") for part in parts[1:]]
        return (head + " " + ", ".join(rest)).strip() if head else ", ".join(rest)
    return None


EXPRESSION_NEEDS = r"\$\{\{ toJSON\(needs\) \}\}"
GATE_STEP = (r"    steps:\n      - uses: {action}\n        with:\n          needs: " + EXPRESSION_NEEDS
             + r"(?:\n          skippable: \|((?:\n            [\w-]+: [\w-]+(?:, [\w-]+)*)+))?")
APP_ACTION = r"digitie/kor-travel-common/\.github/actions/gate@[0-9a-f]{40}"
# common은 자기 판의 action을 쓰므로 먼저 checkout한다.
OWN_ACTION = (r"actions/checkout@[0-9a-f]{40}\n        with:\n          persist-credentials: false\n"
              r"      - uses: \./\.github/actions/gate")
NOT_CANCELLED = re.compile(r"(['\"]?)\$\{\{\s*!cancelled\(\)\s*\}\}\1")


def hides_failure(lines: list[str]) -> bool:
    """continue-on-error가 false가 아니면 참. 따옴표나 한 줄 표기도 본다. 주석과 문자열을 가리지 않고 찾는다."""
    return any(re.search(r"continue-on-error(?!['\"]?\s*:\s*false\s*(?:[,}]|\s#|$))", line) for line in lines)


def named_gate(lines: list[str]) -> bool:
    """이름이 gate가 되는 job인지. `"gate"`나 `${{ 'gate' }}`도 같다."""
    return re.sub(r"[\s'\"${}]", "", job_value(lines, "name") or "") == "gate"


def gate_steps(lines: list[str], action: str) -> dict[str, list[str]] | None:
    """gate job의 step이 표준 모양과 똑같으면 skippable을, 다르면 None을 돌려준다."""
    # 표준 모양에는 따옴표가 없어 공백 뒤의 `#`은 늘 주석이다.
    text = "\n".join(re.sub(r"\s+#.*$", "", line).rstrip() for line in lines)
    start = text.find("    steps:\n")
    found = re.fullmatch(GATE_STEP.replace("{action}", action), text[start:]) if start >= 0 else None
    if not found:
        return None
    rows = (line.strip().split(": ", 1) for line in (found[1] or "").splitlines() if line.strip())
    # gate.parse_skippable과 같은 규칙이다. 중복 키를 덮어쓰면 로컬에서는 통과하고 집계 때 실패한다.
    rules: dict[str, list[str]] = {}
    for job, names in rows:
        if job in rules or job == "changes":
            return None
        rules[job] = names.split(", ")
    return rules


def check_gate(text: str, outside: list[str], *, own: bool = False) -> list[str]:
    """gate가 다른 job을 모두 기다리고 늘 도는지, 실패를 감추는 설정이 없는지 본다. own은 common 자신일 때다."""
    top, jobs = job_blocks(text)
    if "gate" not in jobs:
        return ["gate job이 없다"]
    problems = []
    gate = jobs["gate"]
    needs = {name for name in re.split(r"[\s,\[\]]+", job_value(gate, "needs") or "") if name}
    expected = set(jobs) - {"gate"} - set(outside)
    if missing := sorted(expected - needs):
        problems.append(f"gate의 needs에 없는 job: {', '.join(missing)}")
    if extra := sorted(needs & set(outside)):
        problems.append(f"outside에 적은 job을 gate가 기다린다: {', '.join(extra)}")
    if unknown := sorted((needs | set(outside)) - set(jobs)):
        problems.append(f"없는 job 이름: {', '.join(unknown)}")
    if not NOT_CANCELLED.fullmatch(job_value(gate, "if") or ""):
        problems.append("gate에는 `if: ${{ !cancelled() }}`가 있어야 한다. 없으면 건너뛴 gate를 GitHub가 성공으로 치고, "
                        "always()면 취소된 실행의 gate가 새 실행을 늦춘다")
    keys = {found[1] for line in gate if (found := re.match(r" {4}([a-z-]+):", line))}
    if odd := sorted(keys - {"name", "needs", "if", "runs-on", "timeout-minutes", "permissions", "steps"}):
        problems.append(f"gate job에 쓰지 않는 설정이 있다: {', '.join(odd)}")
    if job_value(gate, "name") not in (None, "gate"):
        problems.append("gate의 이름은 gate여야 한다")
    skippable = gate_steps(gate, OWN_ACTION if own else APP_ACTION)
    if skippable is None:
        problems.append("gate의 step은 표준 모양과 똑같아야 한다: common의 gate action(40자 커밋) 하나, "
                        "`needs: ${{ toJSON(needs) }}`, 필요하면 `skippable: |`")
    if skippable and "changes" not in needs:
        problems.append("skippable을 쓰려면 gate의 needs에 changes가 있어야 한다")
    # 다른 PR 위에서도 건너뛸 수 있는 유일한 경우는 수동으로만 실행하는 운영 시험이다.
    if skippable and skippable.get("live-e2e") == ["live"]:
        definitions = [line.strip() for line in jobs.get("changes", []) if re.match(r"^      live:", line)]
        if definitions != ["live: ${{ github.event_name == 'workflow_dispatch' }}"]:
            problems.append("live-e2e는 changes가 수동 실행만 고를 때만 건너뛸 수 있다")
    for job, outputs in (skippable or {}).items():
        if job not in needs:
            problems.append(f"skippable에 적은 {job}이 gate의 needs에 없다")
        used = set(re.findall(r"\bneeds\.changes\.outputs\.([\w-]+)", job_value(jobs.get(job, []), "if") or ""))
        if used != set(outputs):
            problems.append(f"{job}: `if`가 보는 changes 출력({', '.join(sorted(used)) or '없음'})과 "
                            f"skippable({', '.join(outputs)})이 다르다")
    for name, lines in jobs.items():
        if name != "gate" and named_gate(lines):
            problems.append(f"{name}: 이름이 gate인 다른 job이 있다")
        if hides_failure(lines):
            problems.append(f"{name}: continue-on-error는 실패를 성공으로 보이게 한다")
    if odd := sorted(set(top) - {"name", "run-name", "on", "permissions", "concurrency", "jobs"}):
        problems.append(f"gate가 있는 workflow의 최상위에 쓰지 않는 설정이 있다: {', '.join(odd)}. "
                        "BASH_ENV 같은 값은 gate의 판정까지 바꾼다. 쓰는 job으로 옮긴다")
    triggers = "\n".join(re.sub(r"\s+#.*$", "", line) for line in top.get("on", []))
    if not re.search(r"\bpull_request\b", triggers):
        problems.append("pull_request에서 돌지 않는다")
    if re.search(r"\bpaths(-ignore)?\b", triggers):
        problems.append("경로 필터가 있으면 gate가 생기지 않는 PR이 있다. changes job으로 판정한다")
    return problems


def local_calls(jobs: dict[str, list[str]]) -> set[str]:
    """이 저장소의 workflow를 부르는 job의 파일. 읽지 못하는 표기는 거절한다."""
    found = set()
    for name, lines in jobs.items():
        value = job_value(lines, "uses")
        if value is None:
            continue
        if not (path := re.fullmatch(r"(['\"]?)([\w./@-]+)\1", value)):
            raise ConfigError(f"{name}: uses는 한 줄에 경로만 적습니다: {value!r}")
        if path[2].startswith("."):
            if not re.fullmatch(r"\./\.github/workflows/[\w.-]+", path[2]):
                raise ConfigError(f"{name}: 부를 수 없는 경로입니다: {path[2]}")
            found.add(path[2].removeprefix("./"))
    return found


def gate_check(root: Path, row: dict, repo: str = "", *, own: bool = False) -> int:
    path = inside(root, row.get("workflow", ".github/workflows/ci.yml"), "[gate] workflow")
    if not path.startswith(".github/workflows/") and repo != FIXTURE:
        raise ConfigError(f"[gate] workflow는 .github/workflows 아래에 있어야 합니다: {path}")
    allowed: dict[tuple[str, str, str], bool] = {}
    for entry in row.get("exceptions", []):
        if not isinstance(entry, list) or len(entry) != 4 or not all(isinstance(part, str) and part.strip() for part in entry) \
                or entry[2] not in ("if", "continue-on-error"):
            raise ConfigError("[gate] exceptions는 [파일, job, if 또는 continue-on-error, 이유]의 목록이어야 합니다")
        allowed[entry[0], entry[1], entry[2]] = False

    def read(name: str) -> tuple[str, dict[str, list[str]]]:
        text = (root / inside(root, name, "workflow")).read_text(encoding="utf-8")
        try:
            return text, job_blocks(text)[1]
        except ConfigError as error:
            raise ConfigError(f"{name}: {error}") from None

    text, jobs = read(path)
    problems = [f"{path}: {problem}" for problem in check_gate(text, row.get("outside", []), own=own)]
    waiting, seen = local_calls(jobs), set()
    while waiting - seen:
        called = min(waiting - seen)
        seen.add(called)
        body, jobs = read(called)
        waiting |= local_calls(jobs)
        if re.search(r"^\s+group:.*github\.workflow\b", body, re.M):
            problems.append(f"{called}: concurrency group의 github.workflow는 부른 쪽 이름이라 서로 취소할 수 있다. "
                            "파일마다 다른 이름을 적거나 concurrency를 지운다(CI-8)")
        for name, lines in jobs.items():
            condition = job_value(lines, "if")
            found = []
            if condition is not None and not NOT_CANCELLED.fullmatch(condition):
                found.append(("if", "불린 workflow 안에서 건너뛴 job은 gate에 성공으로 보인다. `if`를 부르는 쪽의 changes로 옮긴다"))
            if hides_failure(lines):
                found.append(("continue-on-error", "continue-on-error는 실패를 성공으로 보이게 한다"))
            for kind, problem in found:
                if (key := (Path(called).name, name, kind)) in allowed:
                    allowed[key] = True
                else:
                    problems.append(f"{called}: {name}: {problem}")
    problems += [f"[gate] exceptions에 쓰이지 않는 항목: {' '.join(key)}" for key, used in allowed.items() if not used]
    for other in sorted((root / path).parent.glob("*.y*ml")):
        name = other.relative_to(root).as_posix()
        if name != path and any(job == "gate" and job_value(lines, "name") is None or named_gate(lines)
                                for job, lines in read(name)[1].items()):
            problems.append(f"{name}: 이름이 gate인 job이 또 있다. GitHub는 필수 검사를 이름으로 찾는다")
    for problem in problems:
        print(problem)
    if not problems:
        print(f"{path}: gate가 다른 job을 모두 기다린다")
    return 1 if problems else 0


def tool(name: str, *args: str) -> list[str]:
    return [sys.executable, "-B", "-X", "utf8", str(COMMON / "tools" / name), *args]


def numbered(name: str, rows: list[dict], label: str) -> str:
    return f"{name} ({label})" if len(rows) > 1 else name


def had_table(root: Path, base: str, config: str, name: str) -> bool:
    """이 branch가 갈라진 자리의 설정에 그 항목이 있었는지. 그 뒤에 main에 더해진 것은 보지 않는다."""
    fork = subprocess.run(["git", "-C", str(root), "merge-base", base, "HEAD"], capture_output=True, text=True)
    if fork.returncode:
        raise ConfigError(f"기준과 갈라진 커밋을 찾지 못했습니다: {base}")
    before = subprocess.run(["git", "-C", str(root), "show", f"{fork.stdout.strip()}:{config}"], capture_output=True)
    try:
        return before.returncode == 0 and name in tomllib.loads(before.stdout.decode("utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError):
        return False


def build(root: Path, repo: str, tables: dict[str, list[dict]], base: str, *, pull_request: bool, ci: bool,
          config: str, stacked: bool = False) -> list[Check]:
    checks: list[Check] = []
    # 다른 branch에 쌓은 PR은 바뀐 파일을 main과 비교한다. base를 main으로 바꿔도 검사가 다시 돌지 않는다.
    since = git(root, "rev-parse", "origin/main") if stacked else base
    # PR 하나의 규칙(조각, 앱의 검사)은 둘 다와 비교한다. base만 보면 아래 PR의 잘못을, main만 보면 이 PR이 빠뜨린 것을 놓친다.
    bases = list(dict.fromkeys([base, since]))

    def add(name: str, *commands: list[str], cwd: Path = root, needs: tuple[str, ...] = (), **env: str) -> None:
        checks.append(Check(name, list(commands), cwd, env, needs))

    if "gate" in tables:
        add("gate 구성", tool("policy.py", "--root", str(root), "--config", config, "--gate-only"))
    for row in tables.get("adoption", []):
        args = ["--base", since, "--repo", repo, "--app", row["app"]]
        for key in ("lock", "palette"):
            for entry in row[key]:
                args += [f"--{key}", *entry]
        for key in ("tokens-only", "tools-only", "ux", "token-file", "external"):
            for entry in row.get(key, []):
                args += [f"--{key}", entry]
        add("공통 적용", tool("consumer_adoption.py", *args))
    rows = tables.get("python", [])
    for row in rows:
        where = inside(root, row.get("root", "."), "[python] root")
        args = [str(root / where), "--repo", repo, "--strict-python-application", "--no-step-summary"]
        for entry in row.get("constraints", []):
            args += ["--constraints", entry]
        if row.get("build-tools"):
            args.append("--python-build-tools")
        if "python-version" in row:
            args += ["--python-version", row["python-version"]]
        add(numbered("Python 의존성", rows, where), tool("check_versions.py", *args))
    rows = tables.get("frontend", [])
    for row in rows:
        where = root / inside(root, row.get("root", "."), "[frontend] root")
        package, lock = (where / inside(where, row[key], f"[frontend] {key}") for key in ("package", "lock"))
        dependencies = [
            "node", str(COMMON / "tools/check_frontend_dependencies.mjs"), "--package", str(package), "--lock", str(lock),
            "--workspace", row.get("workspace", ""), "--profile", row.get("profile", "web"),
            "--artifacts", str(package.parent / "common-artifacts.json"),
            "--policy", str(COMMON / "frontend-dependencies.json"), "--canonical", str(COMMON / "frontend-artifacts.json")]
        # npm run이어야 실행 중인 npm 판을 읽을 수 있다. 로컬의 Node·npm은 다를 수 있어 CI에서만 확인한다.
        runner = ["npm", "run", "--silent", "check:toolchain", "--"] if ci else ["node", "tools/check_node_toolchain.mjs"]
        toolchain = [*runner, "--root", str(where), "--registry", str(COMMON / "versions.json"), "--manifest", row["package"],
                     "--manifests", json.dumps(row.get("toolchain-manifests", [])),
                     "--dockerfiles", json.dumps(row.get("node-dockerfiles", []))]
        add(numbered("프런트엔드 의존성과 도구", rows, row["package"]), dependencies, toolchain, cwd=COMMON,
            needs=("node", "npm"), KT_REQUIRE_CANONICAL="1")
    for row in tables.get("migrations", []):
        extra = ["--require-path-literals"] if row.get("require-path-literals") else []
        add("migration 규칙", tool("alembic_lint.py", "--root", str(root), "--config", row.get("config", "alembic-lint.toml"), *extra))
    # 설정에서 모두 지운 PR도 검사해서 실패하게 한다.
    if "deployed" in tables or any(had_table(root, one, config, "deployed") for one in bases):
        add("배포한 migration", tool("deployed_migrations.py", "--root", str(root), "--config", config, "check",
                                  *(part for one in bases for part in ("--base", one))))
    rows = tables.get("fragments", [])
    for row in rows:
        setting = row.get("config", "docs/fragments.toml")
        head = tool("fragments.py", "--root", str(root), "--config", setting)
        commands = [[*head, "check"]] + ([[*head, "policy", "--base", one] for one in bases] if pull_request else [])
        add(numbered("작업 기록 조각", rows, setting), *commands)
    rows = tables.get("ledger", [])
    for row in rows:
        setting = row.get("config", "docs/task-ledger.toml")
        head = tool("task_ledger.py", "--root", str(root), "--config", setting)
        add(numbered("할 일 목록", rows, setting), [*head, "lint"],
            [*head, "deletions", "--base", base, "--base", "origin/main"])
    rows = tables.get("vendored", [])
    for row in rows:
        manifest = inside(root, row.get("manifest", "kor-travel-common.vendored.json"), "[vendored] manifest")
        add(numbered("common 사본", rows, manifest),
            tool("check_vendored_copies.py", "--root", str(root), "--manifest", manifest, "--common-root", str(COMMON),
                 "--common-branch", "refs/remotes/origin/main"))
    rows = tables.get("redaction", [])
    for row in rows:
        scope = inside(root, row.get("scope", "."), "[redaction] scope")
        patterns = inside(root, row.get("patterns", ".prod-redaction-patterns"), "[redaction] patterns")
        mode = ["--all"]
        if row.get("changed-only") and pull_request:
            start = git(root, "merge-base", since, "HEAD")
            changed = git(root, "diff", "--name-only", "--no-renames", "--diff-filter=ACMT", start, "HEAD", "--", scope)
            if not git(root, "diff", "--name-only", "--no-renames", start, "HEAD", "--", patterns):
                mode = ["--base", start] if changed else []
        name = numbered("운영 정보", rows, scope)
        if mode:
            add(name, tool("check_prod_redaction.py", "--root", str(root), "--patterns", patterns, "--scope", scope, *mode))
        else:
            add(name)
    if "links" in tables:
        add("문서 링크", tool("validate_document_links.py", str(root)))
    rows = tables.get("alerts", [])
    for row in rows:
        where = inside(root, row.get("root", "."), "[alerts] root")
        image = row.get("promtool-image", PROMTOOL)
        if not re.fullmatch(r"prom/prometheus:v\d+\.\d+\.\d+", image):
            raise ConfigError("[alerts] promtool-image는 prom/prometheus의 release tag여야 합니다")
        folder, setting = root / where, row.get("config", "prometheus-rules-lint.toml")
        lint = tool("prometheus_rules_lint.py", "--root", str(folder), "--config", setting)
        printed = subprocess.run([*lint, "--print-paths"], capture_output=True, text=True, encoding="utf-8")
        paths = dict(line.split("=", 1) for line in printed.stdout.splitlines() if "=" in line)
        name = numbered("경보 규칙", rows, setting)
        if printed.returncode or not {"rules", "tests"} <= set(paths):
            add(name, lint)
            continue
        rules, tests = ((folder / paths[key]).resolve() for key in ("rules", "tests"))
        run = ["docker", "run", "--rm", "--network", "none", "--entrypoint", "promtool",
               "-v", f"{rules.parent}:/etc/prometheus:ro"]
        add(name, lint, [*run, image, "check", "rules", f"/etc/prometheus/{rules.name}"],
            [*run, "-v", f"{tests.parent}:/tests:ro", image, "test", "rules", f"/tests/{tests.name}"], needs=("docker",))
    for row in tables.get("own", []):
        if row.get("pull-request-only") and not pull_request:
            continue
        command = row["run"]
        if not isinstance(command, list) or not command or not all(isinstance(part, str) for part in command):
            raise ConfigError("[own] run은 비어 있지 않은 문자열 목록이어야 합니다")
        if command[0] in ("python", "python3"):
            command = [sys.executable, *command[1:]]
        # 자리표는 {base} 하나다. 쓰지 않는 명령은 한 번만 돈다.
        commands = [list(one) for one in dict.fromkeys(tuple(part.replace("{base}", value) for part in command) for value in bases)]
        add(row["name"], *commands, KT_POLICY_BASE=since, KT_COMMON_ROOT=str(COMMON))
    names = [check.name for check in checks]
    if len(set(names)) != len(names):
        raise ConfigError("같은 이름의 검사가 있습니다")
    return checks


def run(check: Check, ci: bool) -> Result:
    started = time.monotonic()
    lost = [name for name in check.needs if not shutil.which(name)]
    if lost:
        return Result(check.name, "실패" if ci else "못 돌림", 0, f"{', '.join(lost)} 명령이 없다")
    if not check.commands:
        return Result(check.name, "통과", 0, "범위 안에 바뀐 파일이 없다")
    output, state = [], "통과"
    for command in check.commands:
        try:
            done = subprocess.run([shutil.which(command[0]) or command[0], *command[1:]], cwd=check.cwd,
                                  env={**os.environ, "PYTHONUTF8": "1", **check.env}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, timeout=TIMEOUT)
            output.append(done.stdout.decode("utf-8", "replace").rstrip())
            failed = done.returncode != 0
        except (OSError, subprocess.TimeoutExpired) as error:
            output.append(f"{type(error).__name__}: {command[0]}")
            failed = True
        if failed:
            state = "실패"
    return Result(check.name, state, time.monotonic() - started, "\n".join(part for part in output if part))


def prepare(tables: dict[str, list[dict]]) -> None:
    """검사기가 읽을 common 쪽 자료를 준비한다. 여러 검사가 함께 쓰므로 먼저 한 번만 한다."""
    if "frontend" in tables and shutil.which("npm") and not (COMMON / "node_modules/.package-lock.json").is_file():
        # 검사기가 쓰는 패키지는 root에 있다. UI 패키지의 의존성은 필요 없다.
        done = subprocess.run([shutil.which("npm"), "ci", "--ignore-scripts", "--no-audit", "--no-fund", "--workspaces=false",
                               *([] if os.environ.get("GITHUB_ACTIONS") else ["--engine-strict=false"])],
                              cwd=COMMON, capture_output=True, text=True, encoding="utf-8")
        if done.returncode:
            lines = [line for line in done.stderr.splitlines() if line.startswith(("npm error", "npm ERR!"))]
            raise ConfigError("검사기 설치 실패\n" + "\n".join(lines[:10]))
    if "vendored" in tables:
        # 사본의 고정 커밋이 common main에 병합된 것인지 보려면 이력이 필요하다.
        shallow = ["--unshallow"] if git(COMMON, "rev-parse", "--is-shallow-repository") == "true" else []
        git(COMMON, "fetch", "--quiet", "--no-tags", *shallow, "--filter=blob:none", "origin",
            "+refs/heads/main:refs/remotes/origin/main")


def checkout_refs(text: str) -> list[str]:
    """common을 checkout하는 step의 ref. repository와 같은 들여쓰기의 이웃 줄에서 찾는다."""
    lines, found = text.splitlines(), []
    for index, line in enumerate(lines):
        if not (start := CHECKOUT.match(line)):
            continue
        for step in (-1, 1):
            near = index + step
            while 0 <= near < len(lines) and (not lines[near].strip() or lines[near].startswith(start[1])):
                if ref := re.fullmatch(rf"{start[1]}ref:\s*['\"]?([0-9a-f]{{40}})['\"]?\s*(?:#.*)?", lines[near]):
                    found.append(ref[1])
                near += step
    return found


def pinned(root: Path) -> str | None:
    """workflow가 고정한 common 커밋. 여러 곳에 적은 값이 다르면 판정과 도구가 서로 다른 판이 되므로 거절한다."""
    found: dict[str, set[str]] = {}
    for path in sorted((root / ".github/workflows").glob("*.y*ml")):
        text = path.read_text(encoding="utf-8")
        for commit in [*PIN.findall(text), *checkout_refs(text)]:
            found.setdefault(commit, set()).add(path.name)
    if len(found) > 1:
        where = "; ".join(f"{commit[:8]}({', '.join(sorted(names))})" for commit, names in sorted(found.items()))
        raise ConfigError(f"workflow가 서로 다른 common 커밋을 고정했습니다: {where}")
    return next(iter(found), None)


def checkout(commit: str) -> Path:
    """고정한 판의 검사기를 사용자 cache에 한 번만 내려받는다."""
    target = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "kor-travel-common" / commit
    if not (target / "tools/policy.py").is_file():
        print(f"common {commit[:8]}의 검사기를 내려받는다: {target}", flush=True)
        partial = target.with_name(f"{commit}.{os.getpid()}")
        partial.mkdir(parents=True)
        git(partial, "init", "--quiet")
        git(partial, "remote", "add", "origin", SOURCE)
        git(partial, "fetch", "--quiet", "--no-tags", "--filter=blob:none", "origin", commit)
        git(partial, "-c", "advice.detachedHead=false", "checkout", "--quiet", commit)
        partial.rename(target)
    return target


def escape(text: str) -> str:
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def report(results: list[Result], ci: bool) -> int:
    failed = [result for result in results if result.state == "실패"]
    lost = [result for result in results if result.state == "못 돌림"]
    for result in results:
        if result.state == "통과" and ci:
            print(f"::group::통과: {result.name}\n{result.output}\n::endgroup::")
    # 통과한 검사의 출력은 접히거나 찍히지 않으므로, 사람이 볼 것만 따로 알린다.
    for result in results:
        for line in result.output.splitlines() if result.state == "통과" else ():
            if line.startswith("사람이 확인할 것: "):
                print(f"::warning title={result.name}::{escape(line)}" if ci else f"{result.name}: {line}")
    for result in failed:
        print(f"\n===== 실패: {result.name} =====\n{result.output}")
    print()
    for result in results:
        print(f"{result.state:<5} {result.seconds:6.1f}초  {result.name}")
    if ci:
        for result in failed:
            print(f"::error title=정책 검사 실패: {result.name}::{escape(result.output[-1500:]) or '출력 없음'}")
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            lines = ["| 정책 검사 | 결과 | 초 |", "|---|---|---|"]
            lines += [f"| {r.name} | {'**실패**' if r.state == '실패' else r.state} | {r.seconds:.1f} |" for r in results]
            with open(summary, "a", encoding="utf-8") as handle:
                handle.write("\n".join(lines) + "\n")
    for result in lost:
        print(f"못 돌린 검사: {result.name}({result.output}). CI에서 확인한다")
    print(f"\n정책 검사 {len(results)}개 중 실패 {len(failed)}개" + (f": {', '.join(r.name for r in failed)}" if failed else ""))
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, help="앱 저장소(기본: 지금 폴더의 저장소)")
    parser.add_argument("--config", default=CONFIG)
    parser.add_argument("--base", help="비교 기준(기본: origin/main)")
    parser.add_argument("--event", choices=("pull_request", "push"), default="pull_request")
    parser.add_argument("--stacked", action="store_true", help="base가 기본 branch가 아닌 PR. main과도 비교한다")
    parser.add_argument("--this-common", action="store_true", help="고정한 판 대신 이 checkout의 검사기를 쓴다")
    parser.add_argument("--gate-only", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ci = os.environ.get("GITHUB_ACTIONS") == "true"
    try:
        root = (args.root or Path(git(Path.cwd(), "rev-parse", "--show-toplevel"))).resolve()
        config = root / inside(root, args.config, "--config")
        repo, tables = read_config(config.read_text(encoding="utf-8"))
        if args.gate_only:
            return gate_check(root, tables.get("gate", [{}])[0], repo)
        commit = pinned(root)
        if not ci and not args.this_common:
            if commit and commit != git(COMMON, "rev-parse", "HEAD"):
                again = [sys.executable, str(checkout(commit) / "tools/policy.py"), "--root", str(root), "--this-common",
                         "--config", args.config, "--event", args.event, *(["--base", args.base] if args.base else []),
                         *(["--stacked"] if args.stacked else [])]
                return subprocess.run(again).returncode
        # push의 첫 커밋처럼 앞 커밋이 없으면 main과 비교한다.
        base = args.base if args.base and set(args.base) != {"0"} else "origin/main"
        base = git(root, "rev-parse", "--verify", "--end-of-options", base + "^{commit}")
        pull_request = args.event == "pull_request"
        if not ci and git(root, "status", "--porcelain"):
            print("커밋하지 않은 변경이 있다. 일부 검사는 커밋한 내용만 본다.")
        prepare(tables)
        checks = build(root, repo, tables, base, pull_request=pull_request, ci=ci, config=args.config,
                       stacked=args.stacked)
        if "gate" not in tables:
            print(f"{'::warning title=gate::' if ci else ''}[gate]가 없다. gate job의 구성은 확인하지 않는다")
        before = subprocess.run(["git", "-C", str(root), "show", f"{base}:{args.config}"], capture_output=True)
        if before.returncode == 0:
            try:
                gone = {(key, json.dumps(row, sort_keys=True, ensure_ascii=False)) for key, rows in read_config(before.stdout.decode("utf-8"))[1].items()
                        for row in rows} - {(key, json.dumps(row, sort_keys=True, ensure_ascii=False)) for key, rows in tables.items() for row in rows}
            except (ConfigError, tomllib.TOMLDecodeError, UnicodeDecodeError):
                gone = set()
            for key, row in sorted(gone):
                print(f"{'::warning title=정책 설정 변경::' if ci else '설정 변경: '}[{key}] {row}가 바뀌거나 빠졌다")
    except (ConfigError, tomllib.TOMLDecodeError, OSError) as error:
        print(f"{'::error title=정책 설정::' if ci else '정책 설정 오류: '}{escape(str(error))}")
        return 1
    with ThreadPoolExecutor(4) as pool:
        return report(list(pool.map(lambda check: run(check, ci), checks)), ci)


if __name__ == "__main__":
    raise SystemExit(main())
