# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""고정한 Common 카탈로그와 CI 제작본으로 소비자의 기존 프런트 핀만 갱신한다."""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tarfile
import tempfile

TOKENS, UI, TOAST = ("@kor-travel/" + name for name in ("tokens", "ui", "toast"))
NAMES = (TOKENS, UI, TOAST)
CHART_UI_VERSIONS = {"1.1.0", "1.2.0", "1.3.0", "1.3.1", "1.4.0", "1.5.0"}
CHART_PEERS = {"echarts": "6.1.0", "motion": "14.13.0"}
SHA = r"[0-9a-f]{40}"
VERSION = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}"
PACK = rf"kor-travel-(?:tokens|ui|toast)-{VERSION}\.tgz"
GUARD = "digitie/kor-travel-common/.github/workflows/frontend-consumer-guard.yml@"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def directory(root: Path, value: str) -> Path:
    if value == ".":
        return root
    for part in value.split("/"):
        require(re.fullmatch(r"[A-Za-z0-9_@-][A-Za-z0-9_.@-]*", part)
                and part != "node_modules", f"허용하지 않는 하위 경로: {value}")
        root /= part
        require(not root.is_symlink() and root.is_dir(), f"실제 디렉터리가 아님: {root}")
    return root


def read(path: Path) -> bytes:
    require(not path.is_symlink() and path.is_file(), f"일반 파일 필요: {path}")
    return path.read_bytes()


def parse(data: bytes) -> dict:
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "JSON 키 중복")
        return obj

    obj = json.loads(data.decode(), object_pairs_hook=unique)
    require(isinstance(obj, dict), "JSON 객체 필요")
    return obj


def git(common: Path, *args: str) -> bytes:
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-C", str(common), *args],
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""},
    )


def catalog(common: Path, sha: str) -> dict:
    require(re.fullmatch(SHA, sha), "카탈로그 SHA는 소문자 40자리여야 합니다")
    require(git(common, "rev-parse", "HEAD").decode().strip() == sha,
            "Common HEAD와 카탈로그 SHA 불일치")
    data = read(common / "frontend-artifacts.json")
    require(git(common, "show", sha + ":frontend-artifacts.json") == data,
            "작업 중인 카탈로그가 고정 커밋과 다릅니다")
    return parse(data)


def checksums(path: Path, pattern: str) -> dict:
    result = {}
    for line in read(path).decode().splitlines():
        match = re.fullmatch(pattern, line)
        require(match and match["file"] not in result, f"{path.name} 형식 오류 또는 중복")
        result[match["file"]] = match["digest"]
    return result


def record(ledger: dict, name: str) -> dict:
    entry = ledger["packages"][name]
    version = entry["version"]
    require(re.fullmatch(VERSION, version)
            and entry["filename"] == f"{name[1:].replace('/', '-')}-{version}.tgz",
            f"{name} 버전 또는 파일명 오류")
    return entry


def metadata(data: bytes, name: str, entry: dict) -> dict:
    sri = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
    require(sri == entry["integrity"], f"{name} SHA-512 불일치")
    manifest = None
    seen = set()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for member in archive:
            parts = member.name.split("/")
            require(member.name not in seen and parts[0] == "package" and not set(parts) & {"", ".", ".."}
                    and "\\" not in member.name and (member.isfile() or member.isdir()),
                    f"{name} tar 경로 또는 파일 종류 오류")
            seen.add(member.name)
            if member.name == "package/package.json":
                require(manifest is None and member.isfile() and member.size <= 1024 * 1024,
                        f"{name} tar 명세 오류")
                manifest = parse(archive.extractfile(member).read())
    require(manifest and manifest.get("name") == name and manifest.get("version") == entry["version"],
            f"{name} tar 이름 또는 버전 불일치")
    return manifest


def packs(folder: Path, canonical: dict, installed: list[str]) -> dict:
    source = read(folder / "SOURCE_SHA").decode().strip()
    require(re.fullmatch(SHA, source) and source == canonical["sources"]["common"],
            "SOURCE_SHA와 카탈로그 제작 커밋 불일치")
    sha256 = checksums(folder / "SHA256SUMS", rf"(?P<digest>[a-f0-9]{{64}})  (?:\./)?(?P<file>{PACK})")
    sri = checksums(folder / "SRI", rf"(?P<file>{PACK}) (?P<digest>sha512-[A-Za-z0-9+/]{{86}}==)")
    require(sha256.keys() == sri.keys(), "SHA256SUMS와 SRI 파일 목록 불일치")
    result = {}
    for name in installed:
        if name == TOAST:
            require(canonical["sources"]["kor-travel-toast"] == source, "toast 제작 커밋 불일치")
        entry = record(canonical, name)
        filename = entry["filename"]
        data = read(folder / filename)
        require(sha256.get(filename) == hashlib.sha256(data).hexdigest()
                and sri.get(filename) == entry["integrity"], f"{name} CI 해시 불일치")
        result[name] = data, metadata(data, name, entry)
    return result


def workflow(data: bytes, old: str, new: str, jobs=()) -> bytes:
    """최상위 jobs 아래 재사용 워크플로 호출과 바로 그 작업의 with 입력만 짝지어 바꾼다."""
    require(re.fullmatch(SHA, old), "--old-ref는 소문자 40자리여야 합니다")
    lines = data.decode().splitlines(keepends=True)
    path = []
    calls = {}
    refs = {}
    for i, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        while path and path[-1][0] >= indent:
            path.pop()
        key, _, value = stripped.partition(":")
        keys = [k for _, k in path]
        if len(keys) >= 2 and keys[0] == "jobs" and keys[1]:
            job = keys[1]
            if len(keys) == 2 and key == "uses" and GUARD in value:
                require(job not in calls, "중복된 guard 호출")
                calls[job] = i
            if keys[2:] == ["with"] and key == "common-ref":
                refs.setdefault(job, []).append(i)
        # 블록 문자열·셸 명령 속 YAML처럼 보이는 줄은 작업이나 with로 인정하지 않는다.
        mapping = stripped.split("#", 1)[0].rstrip().endswith(":")
        path.append((indent, key if mapping else None))
    if jobs:
        require(len(set(jobs)) == len(jobs) and set(calls) == set(jobs), "모든 guard 작업 이름을 한 번씩 지정하세요")
    else:
        require(len(calls) == 1, "프런트 guard 작업 하나가 필요합니다")
    for job, call in calls.items():
        require(len(refs.get(job, [])) == 1, "같은 guard 작업의 common-ref 하나가 필요합니다")
        for i, key, prefix in [(call, "uses", GUARD), (refs[job][0], "common-ref", "")]:
            match = re.fullmatch(rf""" *{key}: +(["']?){re.escape(prefix)}({SHA})\1(?:[ \t]+#.*)?""",
                                 lines[i].rstrip())
            require(match and match[2] == old, f"guard의 {key}가 --old-ref와 다릅니다")
            lines[i] = lines[i][:match.start(2)] + new + lines[i][match.end(2):]
    return "".join(lines).encode()


def resolve_entry(packages: dict, workspace: str, name: str) -> dict:
    parts = workspace.split("/") if workspace else []
    for depth in range(len(parts), -1, -1):
        if depth and parts[depth - 1] == "node_modules":
            continue
        key = "/".join([*parts[:depth], "node_modules", name])
        if key in packages:
            return packages[key]
    raise ValueError(f"{name} 설치 항목 없음")


def installed_entry(packages: dict, workspace: str, name: str) -> dict:
    entry = resolve_entry(packages, workspace, name)
    require(not entry.get("link") and entry.get("name", name) == name,
            f"{name} 별칭 또는 링크 설치는 지원하지 않습니다")
    return entry


def check_chart_peers(packages: dict, workspace: str, location: str):
    # motion만 쓰는 앱도 있다. ECharts가 보이면 차트의 두 정적 import가
    # 앱 하위 설치에 의존하지 않고 실제 UI 패키지에서 모두 해석돼야 한다.
    visible = {workspace: set(), location: set()}
    for name, version in CHART_PEERS.items():
        for base in visible:
            try:
                peer = resolve_entry(packages, base, name)
            except ValueError:
                owner = packages[workspace]
                require(base != workspace or not any(name in owner.get(section, {})
                        for section in ("dependencies", "devDependencies")), f"{name} 직접 설치 항목 누락")
                continue
            require(not peer.get("link") and peer.get("name", name) == name
                    and peer.get("version") == version, f"UI 선택 피어 {name} 설치 불일치")
            visible[base].add(name)
    if "echarts" in visible[workspace] | visible[location]:
        require(visible[location] == CHART_PEERS.keys(), "UI 설치 위치에서 차트 피어를 모두 찾을 수 없습니다")


def compatible(name: str, entry: dict, before: dict, after: dict, old: dict, new: dict) -> bool:
    # UI 1.0.0에서 검증한 차트 버전으로 이동할 때만 두 선택 피어를 추가한다.
    migrate = name == UI and before["version"] == "1.0.0" and after["version"] in CHART_UI_VERSIONS
    if migrate:
        require("peerDependenciesMeta" not in before and "peerDependenciesMeta" not in entry,
                "기존 UI 선택 피어 메타데이터 불일치")
    else:
        require(before.get("peerDependenciesMeta") == after.get("peerDependenciesMeta")
                == entry.get("peerDependenciesMeta"), f"{name} peerDependenciesMeta 변경 또는 lock 불일치")
    for key in ("dependencies", "optionalDependencies", "engines",
                "os", "cpu", "bin", "bundleDependencies", "bundledDependencies"):
        require(before.get(key) == after.get(key) == entry.get(key),
                f"{name} {key} 변경 또는 lock 불일치")
    for key in ("preinstall", "install", "postinstall"):
        require(not after.get("scripts", {}).get(key), f"{name} 설치 스크립트는 지원하지 않습니다")
    require(before.get("license") == after.get("license"), f"{name} 라이선스 변경")
    peers = before.get("peerDependencies", {})
    require(peers == entry.get("peerDependencies", {}), f"{name} 기존 peerDependencies 불일치")
    expected = peers.copy()
    if name == UI:
        require(peers.get(TOKENS) == record(old, TOKENS)["version"], "기존 UI의 tokens 피어 불일치")
        expected[TOKENS] = record(new, TOKENS)["version"]
    if migrate:
        require(not CHART_PEERS.keys() & peers.keys(), "기존 UI에 차트 피어가 이미 있습니다")
    if name == UI and after["version"] in CHART_UI_VERSIONS:
        # 재실행에서도 숫자 1을 JSON true로 인정하지 않는다.
        for source in ((after,) if migrate else (before, entry, after)):
            require(all(source.get("peerDependencies", {}).get(key) == version
                        for key, version in CHART_PEERS.items()), "UI 차트 피어 버전 불일치")
            meta = source.get("peerDependenciesMeta", {})
            require(isinstance(meta, dict) and meta.keys() == CHART_PEERS.keys()
                    and all(isinstance(v, dict) and list(v) == ["optional"] and v["optional"] is True
                            for v in meta.values()), "UI 선택 피어 메타데이터 불일치")
    target = expected | CHART_PEERS if migrate else expected
    require(after.get("peerDependencies", {}) == target, f"{name} 새 peerDependencies 불일치")
    if expected:
        entry["peerDependencies"] = expected
    return migrate


def encode(original: bytes, obj: dict) -> bytes:
    """기존 키와 문자열 값의 순서가 유지되는 핀 변경만 허용하고 원문 공백을 보존한다."""
    strings = re.compile(r'"(?:[^"\\]|\\.)*"')
    updated = strings.finditer(json.dumps(obj, ensure_ascii=False, allow_nan=False))

    def substitute(match):
        target = next(updated, None)
        require(target is not None, "JSON 구조가 바뀌었습니다")
        current = match[0]
        if "\\" in current and json.loads(current) == json.loads(target[0]):
            return current
        return target[0]

    result = strings.sub(substitute, original.decode()).encode()
    require(parse(result) == obj, "기존 JSON 문자열 값만 갱신할 수 있습니다")
    return result


def add_chart_peers(data: bytes, location: str) -> bytes:
    """기존 핀 갱신 뒤 해당 UI의 피어 필드만 확장하고 나머지 원문은 보존한다."""
    lock = parse(data)
    entry = lock["packages"][location]
    text = data.decode()
    keys = list(re.finditer(re.escape(json.dumps(location)) + r"\s*:\s*(?=\{)", text))
    require(len(keys) == 1, "UI 설치 경로가 모호합니다")
    start = keys[0].end()
    decoder = json.JSONDecoder()
    item, end = decoder.raw_decode(text, start)
    require(item == entry, "UI 설치 항목 불일치")
    fields = list(re.finditer(r'"peerDependencies"\s*:\s*(?=\{)', text[start:end]))
    require(len(fields) == 1, "UI 피어 필드가 모호합니다")
    field = start + fields[0].start()
    _, stop = decoder.raw_decode(text, start + fields[0].end())
    entry["peerDependencies"].update(CHART_PEERS)
    entry["peerDependenciesMeta"] = {name: {"optional": True} for name in CHART_PEERS}
    patch = {key: entry[key] for key in ("peerDependencies", "peerDependenciesMeta")}
    # npm의 들여쓰기와 줄바꿈을 따르고 한 줄 lock도 한 줄로 유지한다.
    prefix = text[text.rfind("\n", 0, field) + 1:field]
    if prefix and prefix.isspace():
        indent = "\t" if prefix.startswith("\t") else " " * (len(prefix) // 3)
        newline = "\r\n" if "\r\n" in text else "\n"
        lines = json.dumps(patch, indent=indent).splitlines()[1:-1]
        body = (newline + prefix).join(line[len(indent):] for line in lines)
    else:
        body = json.dumps(patch, separators=(",", ":"))[1:-1]
    result = (text[:field] + body + text[stop:]).encode()
    require(parse(result) == lock, "UI 피어 외 lock 변경")
    return result


def local_pins(root, app, workspace, paths, package, packages, installed, old, canonical, protected):
    """install-links로 복사한 로컬 패키지의 정확한 핀만 원본과 함께 바꾼다."""
    selected = {directory(root, value) for value in paths}
    require(len(selected) == len(paths), "로컬 패키지 중복")
    for path in selected:
        require(all(not path.is_relative_to(d) and not d.is_relative_to(path) for d in protected),
                "로컬 패키지와 보호 경로가 겹칩니다")
    changes = {}
    declarations = ((section, name, spec)
                    for section in ("dependencies", "devDependencies", "optionalDependencies")
                    for name, spec in package.get(section, {}).items())
    for section, name, spec in declarations:
        if not spec.startswith("file:") or name in installed or spec.endswith(".tgz"):
            continue
        # 경로는 CLI가 지정한 저장소 하위 디렉터리에서만 얻는다. lock 경로를 열지 않는다.
        key = "node_modules/" + name
        entry = resolve_entry(packages, workspace, name)
        if entry.get("link"):
            continue
        deps = entry.get("dependencies", {})
        pins = installed.keys() & deps.keys()
        target = next((d for d in selected if spec == "file:" + Path(
            os.path.relpath(d, app)).as_posix()), None)
        if target is None:
            for pin in sorted(pins):
                require(not re.fullmatch(VERSION, deps[pin])
                        or deps[pin] == record(canonical, pin)["version"],
                        f"{name}에 이전 {pin} 핀이 있습니다. --local-package 경로를 확인하세요")
            continue
        require(not workspace and target != app and pins and not entry.get("link")
                and entry.get("resolved") == spec and entry.get("name", name) == name
                and packages[""].get(section, {}).get(name) == spec,
                f"{name} 루트 직접 복사 설치만 지원합니다")
        path = target / "package.json"
        data = read(path)
        local = parse(data)
        require(local.get("name") == name and local.get("version")
                and local["version"] == entry.get("version") and local.get("dependencies") == deps,
                f"{name} 로컬 선언과 lock 불일치")
        for pin in sorted(pins):
            require(deps[pin] == record(old, pin)["version"]
                    and not any(k.startswith(key + "/node_modules/") and k.endswith("/" + pin)
                                for k in packages), f"{name}의 {pin} 버전 또는 중첩 설치 확인 필요")
            local["dependencies"][pin] = deps[pin] = record(canonical, pin)["version"]
        changes[path] = (data, encode(data, local))
        selected.remove(target)
    require(not selected, "지정한 로컬 패키지를 직접 의존성에서 찾을 수 없습니다")
    return changes


def checkout(data, job, old, new):
    """표준 steps의 단일 Common checkout과 그 경로를 검사하는 독립 명령만 바꾼다."""
    require(re.fullmatch(r"[A-Za-z_][\w-]*", job), "checkout 작업 이름 오류")
    lines = data.decode().splitlines(keepends=True)
    active = [i for i, line in enumerate(lines) if line.strip() and not line.lstrip().startswith("#")]
    roots = [i for i in active if lines[i].rstrip() == "jobs:"]
    starts = [i for i in active if lines[i].rstrip() == "  " + job + ":"]
    require(len(roots) == len(starts) == 1 and roots[0] < starts[0]
            and not any(roots[0] < i < starts[0] and not lines[i].startswith(" ") for i in active),
            "유일한 checkout 작업을 찾을 수 없습니다")
    start = starts[0]
    end = next((i for i in active if i > start and re.match(r"^ {0,2}\S", lines[i])), len(lines))
    body = [i for i in active if start < i < end]
    steps = [i for i in body if lines[i].rstrip() == "    steps:"]
    require(len(steps) == 1, "표준 steps 블록 필요")
    blocks = []
    for i in body:
        if i <= steps[0]:
            continue
        if lines[i].startswith("      - "):
            blocks.append([])
        else:
            require(blocks and lines[i].startswith("        "), "표준 단계만 지원합니다")
        blocks[-1].append(i)

    common = "digitie/kor-travel-common"
    repos = [i for i in body if common in lines[i].lower()]
    require(len(repos) == 1 and lines[repos[0]].rstrip() == "          repository: " + common,
            "선택한 작업에 Common checkout 한 개가 필요합니다")
    block = next((step for step in blocks if repos[0] in step), [])
    prefix = "      - "
    if block and re.fullmatch(r"      - name: [^|> ].*", lines[block[0]].rstrip()):
        prefix = "        "
        block = block[1:]
    require(len(block) >= 3 and re.fullmatch(
        prefix + r"uses: actions/checkout@[\w.-]+(?: +#.*)?", lines[block[0]].rstrip()
    ) and lines[block[1]].rstrip() == "        with:", "표준 Common checkout 단계 필요")
    fields = {}
    for i in block[2:]:
        match = re.fullmatch(r"          ([\w-]+): (.+)", lines[i].rstrip())
        require(match and match[1] not in fields, "복잡하거나 중복된 checkout 입력")
        fields[match[1]] = i
    require("ref" in fields and lines[fields["ref"]].rstrip() == "          ref: " + old,
            "Common checkout 기존 고정값 불일치")
    lines[fields["ref"]] = lines[fields["ref"]].replace(old, new)

    checks = [i for i in body if "rev-parse" in lines[i]]
    if checks:
        require(len(checks) == 1 and checks[0] > block[-1] and "path" in fields,
                "checkout 뒤의 단일 HEAD 검증만 지원합니다")
        path = lines[fields["path"]].split(": ", 1)[1].rstrip()
        require(re.fullmatch(r"\.?[A-Za-z0-9_][\w.-]*", path), "검증 대상 checkout 경로 오류")
        i = checks[0]
        step = next(step for step in blocks if i in step)
        before = [lines[j].rstrip() for j in step if j < i]
        if before and before[-1] == "          set -euo pipefail":
            before.pop()
        if before and re.fullmatch(r"      - name: [^|> ].*", before[0]):
            before = before[1:]
        require(before in (["      - run: |"], ["        run: |"], ["        shell: bash", "        run: |"])
                and lines[i].rstrip("\r\n") in {
                    f'          test "$(git -C {path} rev-parse HEAD)" = {old}',
                    f'          test "$(git -C "$GITHUB_WORKSPACE/{path}" rev-parse HEAD)" = {old}',
                }, "Common HEAD 검증 형식·경로·기존 SHA 불일치")
        command, _, ending = lines[i].rpartition(old)
        lines[i] = command + new + ending
    require(old == new or not any(old in lines[i] for i in body),
            "선택한 작업에 이전 SHA가 남습니다. 별도 검증식도 확인하세요")
    return "".join(lines).encode()


def workflow_changes(root, args, *, allow_current):
    """여러 정책 파일과 별도 checkout 작업도 같은 원본 검증·일괄 복구 계획에 넣는다."""
    files = args.workflow
    require(bool(files) == (args.old_ref is not None), "--workflow와 --old-ref를 함께 지정하세요")
    require(files or not (args.guard_job or args.checkout_job), "정책 워크플로가 필요합니다")
    if not files:
        return {}
    require(re.fullmatch(SHA, args.old_ref), "--old-ref는 소문자 40자리여야 합니다")
    require(len(set(files)) == len(files), "중복된 정책 워크플로")
    guards = {file: [] for file in files}
    checkouts = {}
    for specs, selected in ((args.guard_job, guards), (args.checkout_job, checkouts)):
        for spec in specs:
            file, sep, job = spec.rpartition(":")
            if not sep:
                file = files[0]
            require(selected is checkouts or file in guards, "guard 작업에는 --workflow 지정 필요")
            jobs = selected.setdefault(file, [])
            require(job and job not in jobs, "비어 있거나 중복된 작업")
            jobs.append(job)

    folder = root / ".github" / "workflows"
    require(not (root / ".github").is_symlink() and not folder.is_symlink(),
            "워크플로 디렉터리 링크는 허용하지 않습니다")
    originals = {}
    for file in dict.fromkeys([*files, *checkouts]):
        require(re.fullmatch(r"\.github/workflows/[A-Za-z0-9_-][A-Za-z0-9_.-]*\.ya?ml", file),
                "저장소 기준 .github/workflows 아래 YAML 파일을 지정하세요")
        originals[file] = read(root / file)
        require(file in guards or GUARD.encode() not in originals[file],
                "guard 호출이 있는 파일은 --workflow에도 지정하세요")

    def prepare(old):
        changes = {}
        for file, raw in originals.items():
            updated = workflow(raw, old, args.catalog_sha, guards[file]) if file in guards else raw
            for job in checkouts.get(file, []):
                updated = checkout(updated, job, old, args.catalog_sha)
            changes[root / file] = (raw, updated)
        return changes

    # 같은 명령을 재실행할 때만 전체가 이미 목표 SHA인지 검사한다. 혼합 상태는 거부한다.
    if allow_current and args.old_ref != args.catalog_sha:
        try:
            return prepare(args.catalog_sha)
        except ValueError:
            pass
    return prepare(args.old_ref)


def update_ledger(ledger, location, vendor, installed, old, canonical):
    for name in installed:
        entry = record(ledger, name)
        before = record(old, name)
        target = record(canonical, name)
        require(all(entry[k] == before[k] for k in ("version", "filename", "integrity")),
                f"{name} 공유 원장 불일치")
        if "file" in entry:
            prefix = "file:" + Path(os.path.relpath(vendor, location)).as_posix() + "/"
            require(entry["file"] == prefix + before["filename"], f"{name} 원장 경로 불일치")
            entry["file"] = prefix + target["filename"]
        entry.update({k: target[k] for k in ("version", "filename", "integrity")})
    for source, names in (("common", (UI, TOKENS)), ("kor-travel-toast", (TOAST,))):
        if set(names) & set(installed):
            require(ledger["sources"][source] == old["sources"][source], "공유 제작 커밋 불일치")
            ledger["sources"][source] = canonical["sources"][source]
    if "candidate" in canonical and "candidate" in ledger:
        ledger["candidate"] = canonical["candidate"]


def shared_pins(lock_root, vendor, packages, selected, workspace, installed, old, canonical):
    """루트 lock에서 하나의 설치본을 공유하는 앱만 함께 갱신한다."""
    require(len(set(selected)) == len(selected) and workspace not in selected, "공유 앱 중복")
    changes = {}
    if not selected:
        return changes
    require(workspace and "." not in selected, "공유 앱에는 루트 lock과 workspace가 필요합니다")
    for name in selected:
        folder = directory(lock_root, name)
        path = folder / "package.json"
        raw = read(path)
        pkg = parse(raw)
        locked = packages[name]
        updated = set()
        for section in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
            for dep in installed:
                spec = pkg.get(section, {}).get(dep)
                require(spec == locked.get(section, {}).get(dep), "공유 앱 선언과 lock 불일치")
                if spec is None:
                    continue
                prefix = "file:" + Path(os.path.relpath(vendor, folder)).as_posix() + "/"
                require(section in ("dependencies", "devDependencies") and dep not in updated
                        and spec == prefix + record(old, dep)["filename"]
                        and installed_entry(packages, name, dep) is installed_entry(packages, workspace, dep),
                        f"{dep} 단일 공유 설치본 필요")
                pkg[section][dep] = locked[section][dep] = prefix + record(canonical, dep)["filename"]
                updated.add(dep)
        require(updated, "공유 패키지 선언 없음")
        changes[path] = (raw, encode(raw, pkg))
    for location in [lock_root, *(directory(lock_root, name) for name in selected)]:
        path = location / "common-artifacts.json"
        raw = read(path)
        ledger = parse(raw)
        update_ledger(ledger, location, vendor, installed, old, canonical)
        changes[path] = (raw, encode(raw, ledger))
    return changes


def plan(args) -> dict:
    for supplied in (args.consumer, args.common, args.packs):
        require(not supplied.is_symlink() and supplied.is_dir(), f"실제 디렉터리 필요: {supplied}")
    root = args.consumer.resolve(strict=True)
    lock_root = directory(root, args.frontend)
    app = directory(lock_root, args.workspace)
    workspace = "" if app == lock_root else args.workspace
    vendor = directory(app, "vendor")
    common = args.common.resolve(strict=True)
    folder = args.packs.resolve(strict=True)
    require(not root.is_relative_to(common) and not folder.is_relative_to(vendor),
            "소비자 대상과 Common 또는 제작본 경로가 겹칩니다")
    canonical = catalog(common, args.catalog_sha)
    package_path = app / "package.json"
    lock_path = lock_root / "package-lock.json"
    if not lock_path.exists():
        # lock이 위에 있으면(npm workspace) 앱 경로를 --frontend에 준 것이다. 맞는 인자를 알려 준다.
        for parent in lock_root.parents:
            if not parent.is_relative_to(root):
                break
            if (parent / "package-lock.json").is_file():
                raise ValueError(f"package-lock.json이 상위 폴더에 있습니다. --frontend {parent.relative_to(root).as_posix()} "
                                 f"--workspace {app.relative_to(parent).as_posix()}로 지정하세요")
    ledger_path = app / "common-artifacts.json"
    originals = {p: read(p) for p in (package_path, lock_path, ledger_path)}
    package, lock, old = (parse(data) for data in originals.values())
    require(lock.get("lockfileVersion") == 3, "npm lockfileVersion 3 필요")
    packages = lock["packages"]
    owner = packages[workspace]
    installed = {}
    for name in NAMES:
        for section in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
            declared = package.get(section, {})
            locked = owner.get(section, {})
            require(declared.get(name) == locked.get(name), f"{name} 선언과 lock 불일치")
            if name in declared:
                require(name not in installed and section in ("dependencies", "devDependencies"),
                        f"{name} 중복 또는 미지원 선언")
                installed[name] = section
    require(installed and (UI not in installed or TOKENS in installed),
            "대상 패키지가 없거나 UI의 직접 tokens 선언이 없습니다")
    verified = packs(folder, canonical, list(installed))
    changes = local_pins(root, app, workspace, args.local_package, package, packages, installed,
                         old, canonical, (common, folder, vendor))
    changes.update(shared_pins(lock_root, vendor, packages, args.shared_workspace, workspace,
                               installed, old, canonical))
    manifests = [*originals, *changes]
    chart_location = None
    for name, section in installed.items():
        current = record(old, name)
        target = record(canonical, name)
        src = vendor / current["filename"]
        dst = vendor / target["filename"]
        entry = installed_entry(packages, workspace, name)
        spec = "file:vendor/" + src.name
        resolved = "file:" + src.relative_to(lock_root).as_posix()
        require(package[section][name] == spec and entry["resolved"] == resolved
                and entry["version"] == current["version"] and entry["integrity"] == current["integrity"],
                f"{name} 설치 경로·버전·무결성 불일치")
        previous = read(src)
        before = metadata(previous, name, current)
        data, after = verified[name]
        migrate = compatible(name, entry, before, after, old, canonical)
        if name == UI and after["version"] in CHART_UI_VERSIONS:
            location = next(key for key, value in packages.items() if value is entry)
            check_chart_peers(packages, workspace, location)
            # shared_pins에서 같은 UI 설치본을 확인해도 앱별 하위 피어는 다를 수 있다.
            for shared in args.shared_workspace:
                if any(UI in packages[shared].get(section, {}) for section in ("dependencies", "devDependencies")):
                    check_chart_peers(packages, shared, location)
            if migrate:
                chart_location = location
        if dst.exists() or dst.is_symlink():
            require(read(dst) == data, f"같은 파일명에 다른 내용: {dst.name}")
        else:
            changes[dst] = (None, data)
        if src != dst:
            changes[src] = (previous, None)
        package[section][name] = owner[section][name] = "file:vendor/" + dst.name
        entry.update(version=target["version"], integrity=target["integrity"],
                     resolved="file:" + dst.relative_to(lock_root).as_posix())
    update_ledger(old, app, vendor, installed, old, canonical)
    for path, obj in zip(originals, (package, lock, old)):
        result = encode(originals[path], obj)
        if path == lock_path and chart_location:
            result = add_chart_peers(result, chart_location)
        changes[path] = (originals[path], result)
    for path, (_, result) in changes.items():
        if result is None:
            require(all(path.name.encode() not in changes[p][1] for p in manifests),
                    f"이전 제작본을 참조하는 항목이 남았습니다: {path.name}")
    changes.update(workflow_changes(root, args, allow_current=all(a == b for a, b in changes.values())))
    return {p: pair for p, pair in changes.items() if pair[0] != pair[1]}


def replace(path: Path, data: bytes | None):
    if data is None:
        path.unlink()
        return
    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644
    file = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    tmp = Path(file.name)
    try:
        with file:
            file.write(data)
        tmp.chmod(mode)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def matches_state(path: Path, expected: bytes | None) -> bool:
    """삭제한 경로는 계속 비어 있어야 하고, 링크는 파일이나 빈 경로로 인정하지 않는다."""
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return expected is None
    return expected is not None and stat.S_ISREG(mode) and read(path) == expected


def apply(changes: dict):
    # 모든 검증을 마친 후 새 파일, 명세, 옛 파일 순으로 반영한다.
    done = []
    try:
        for path in sorted(changes, key=lambda p: changes[p][1] is None):
            before, after = changes[path]
            require(matches_state(path, before), f"계획 이후 파일이 바뀌었습니다: {path}")
            replace(path, after)
            done.append(path)
    except (OSError, ValueError):
        for path in reversed(done):
            before, after = changes[path]
            try:
                if not matches_state(path, after):
                    print(f"복구 충돌: 반영 이후 상태가 바뀌어 건너뜁니다: {path}", file=sys.stderr)
                    continue
                replace(path, before)
            except (OSError, ValueError) as exc:
                print(f"복구 실패: {path} ({exc})", file=sys.stderr)
        raise


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--common", type=Path, default=Path(__file__).resolve().parents[1],
                        help="신뢰하는 Common 체크아웃 (기본값은 도구의 저장소)")
    parser.add_argument("--catalog-sha", required=True, help="카탈로그가 들어 있는 Common HEAD 40자리")
    parser.add_argument("--packs", required=True, type=Path, help="미리 받은 CI 제작본 디렉터리")
    parser.add_argument("--consumer", required=True, type=Path, help="소비자 저장소 루트")
    parser.add_argument("--frontend", default=".", help="소비자 기준 package-lock.json 디렉터리 (앱 폴더가 아니라 lock이 있는 폴더)")
    parser.add_argument("--workspace", default=".", help="lock 디렉터리 기준 앱 상대 경로. package-lock.json이 저장소 루트에 있으면 앱 경로를 여기에 준다")
    parser.add_argument("--local-package", action="append", default=[],
                        help="소비자 기준 복사 설치한 로컬 패키지 경로 (반복 가능)")
    parser.add_argument("--shared-workspace", action="append", default=[], help="같은 vendor 사용 앱과 루트 원장")
    parser.add_argument("--guard-job", action="append", default=[], metavar="[FILE:]JOB",
                        help="여러 guard 작업의 전체 이름 (파일 생략 시 첫 --workflow)")
    parser.add_argument("--checkout-job", action="append", default=[], metavar="[FILE:]JOB",
                        help="Common checkout 작업 (별도 파일은 저장소 상대 경로:작업, 반복 가능)")
    parser.add_argument("--workflow", action="append", default=[], metavar="FILE",
                        help="소비자 기준 프런트 정책 호출 워크플로 (반복 가능)")
    parser.add_argument("--old-ref", help="현재 프런트 guard의 40자리 SHA")
    parser.add_argument("--apply", action="store_true", help="검증한 계획을 실제 반영")
    args = parser.parse_args(argv)
    try:
        changes = plan(args)
        print("반영 계획" if args.apply else "미리 보기 (저장하지 않음)", args.catalog_sha)
        for path, (before, after) in changes.items():
            print("추가" if before is None else "삭제" if after is None else "수정",
                  path.relative_to(args.consumer.resolve()))
        if not changes:
            print("변경 없음")
        elif args.apply:
            apply(changes)
            print("반영 완료")
        return 0
    except (ValueError, OSError, KeyError, TypeError, AttributeError, EOFError,
            tarfile.TarError, subprocess.CalledProcessError) as exc:
        print(f"프런트 산출물 갱신 실패: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
