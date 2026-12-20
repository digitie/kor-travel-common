# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""소비 저장소의 common 모듈 바이트 동일 사본을 고정 common 커밋과 대조한다.

common을 런타임 의존으로 둘 수 없는 소비자(독립 실행 스크립트, 의존 금지 backend)는 common
파일을 그대로 복사해 쓴다. 매니페스트(`kor-travel-common.vendored.json`)가 사본마다 원본
경로와 SHA-256을 선언하고, 이 도구가 다음을 확인한다.

1. 매니페스트 형식(미지 키·경로·SHA 형식·중복)
2. 소비자 사본이 일반 파일이고(링크 금지) 선언한 SHA-256과 같다
3. `--common-root`를 주면 그 checkout에서 `common_commit:source`가 같은 SHA-256이다.
   `--common-branch`를 함께 주면 `common_commit`이 그 브랜치(보통 main)의 조상이어야 한다
4. `referenced_by` 파일에 SHA-256 리터럴이 실제로 적혀 있다(런타임 자기 검증 상수와 동기)
5. 서로 상대 import로 묶인 원본(`COUPLED_SOURCES`, 백업 엔진 `db_backup.py`·`db_restore_swap.py`)은
   한 매니페스트(= 같은 common 커밋)에 **둘 다** 있고 사본이 **같은 디렉터리**에 있으며
   원본과 **같은 파일 이름**(`db_backup.py`·`db_restore_swap.py`)을 쓴다(`from .db_backup import …`)

    python tools/check_vendored_copies.py --root <consumer> \
        --manifest kor-travel-common.vendored.json --common-root <common checkout>

내용은 출력하지 않고 경로와 판정만 낸다. exit 0 통과, 1 불일치, 2 입력 오류.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys


SCHEMA = "kor-travel-common.vendored.v1"
DEFAULT_MANIFEST = "kor-travel-common.vendored.json"
_SHA256 = re.compile(r"[0-9a-f]{64}")
_COMMIT = re.compile(r"[0-9a-f]{40}")
MAX_BYTES = 8 * 1024 * 1024
# 상대 import(`from .db_backup import …`)로 묶여 한 쌍으로만 동작하는 원본. 한쪽만 옛 커밋이면 깨진다.
_CORE = "packages/py/kor-travel-common/src/kortravelcommon/"
COUPLED_SOURCES = (_CORE + "db_backup.py", _CORE + "db_restore_swap.py")


class InputError(ValueError):
    """매니페스트·경로 입력 오류(exit 2)."""


def relative(value: object, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise InputError(f"{label}: 경로 문자열이 필요하다")
    if ("\\" in value or ":" in value or PurePosixPath(value).is_absolute()
            or any(part in ("", ".", "..") for part in value.split("/"))):
        raise InputError(f"{label}: 정규 POSIX 상대 경로가 아니다")
    return value


def parse_manifest(data: object) -> dict:
    if not isinstance(data, dict):
        raise InputError("매니페스트는 JSON 객체여야 한다")
    unknown = sorted(set(data) - {"$schema", "schema", "common_commit", "copies"})
    if unknown:
        raise InputError(f"알 수 없는 키 {unknown}")
    if data.get("schema") != SCHEMA:
        raise InputError(f"schema는 {SCHEMA}여야 한다")
    if not isinstance(data.get("common_commit"), str) or not _COMMIT.fullmatch(data["common_commit"]):
        raise InputError("common_commit은 40자 소문자 commit SHA여야 한다")
    copies = data.get("copies")
    if not isinstance(copies, list) or not copies:
        raise InputError("copies는 비지 않은 배열이어야 한다")
    seen: set[str] = set()
    for index, copy in enumerate(copies):
        label = f"copies[{index}]"
        if not isinstance(copy, dict):
            raise InputError(f"{label}: 객체여야 한다")
        extra = sorted(set(copy) - {"path", "source", "sha256", "referenced_by"})
        if extra:
            raise InputError(f"{label}: 알 수 없는 키 {extra}")
        path = relative(copy.get("path"), f"{label}.path")
        relative(copy.get("source"), f"{label}.source")
        if not isinstance(copy.get("sha256"), str) or not _SHA256.fullmatch(copy["sha256"]):
            raise InputError(f"{label}.sha256: 64자 소문자 hex")
        references = copy.get("referenced_by", [])
        if not isinstance(references, list):
            raise InputError(f"{label}.referenced_by: 배열이어야 한다")
        for position, reference in enumerate(references):
            relative(reference, f"{label}.referenced_by[{position}]")
        if path.casefold() in seen:
            raise InputError(f"{label}.path: 중복")
        seen.add(path.casefold())
    return data


def read_regular(root: Path, name: str) -> bytes | None:
    """root 안의 링크 없는 일반 파일 바이트. 없거나 링크·특수 파일이면 None."""
    current = root
    for part in name.split("/"):
        current = current / part
        if current.is_symlink():
            return None
    if not current.is_file() or current.stat().st_size > MAX_BYTES:
        return None
    return current.read_bytes()


def common_blob(common: Path, commit: str, source: str) -> bytes | None:
    resolved = subprocess.run(["git", "-C", str(common), "rev-parse", "--verify", "--quiet",
                               "--end-of-options", commit + "^{commit}"], capture_output=True, text=True)
    if resolved.returncode or resolved.stdout.strip() != commit:
        raise InputError("common checkout에 common_commit이 없다 — 그 커밋을 fetch한다")
    mode = subprocess.run(["git", "-C", str(common), "ls-tree", "-z", commit, "--", source],
                          capture_output=True)
    if mode.returncode or not mode.stdout.startswith(b"100644 blob ") and not mode.stdout.startswith(
            b"100755 blob "):
        return None
    blob = subprocess.run(["git", "-C", str(common), "cat-file", "blob", f"{commit}:{source}"],
                          capture_output=True)
    return None if blob.returncode else blob.stdout


def coupled_problems(copies: list[dict]) -> list[str]:
    """묶음 원본(`COUPLED_SOURCES`)이 한 매니페스트에 모두 있고 같은 디렉터리·같은 이름인지."""
    chosen = {copy["source"]: copy["path"] for copy in copies if copy["source"] in COUPLED_SOURCES}
    if not chosen:
        return []
    names = ", ".join(PurePosixPath(source).name for source in COUPLED_SOURCES)
    renamed = [f"{path}: 파일 이름이 원본({PurePosixPath(source).name})과 달라 상대 import가 깨진다 — "
               "이름을 바꾸지 않는다"
               for source, path in chosen.items()
               if PurePosixPath(path).name != PurePosixPath(source).name]
    if renamed:
        return renamed
    missing = [PurePosixPath(source).name for source in COUPLED_SOURCES if source not in chosen]
    if missing:
        return [f"{', '.join(missing)}: 사본이 없다 — {names}는 같은 common 커밋의 한 묶음이다"]
    folders = {str(PurePosixPath(path).parent) for path in chosen.values()}
    if len(folders) > 1:
        return [f"{names}: 사본이 서로 다른 디렉터리에 있다 — 상대 import로 묶여 한 디렉터리여야 한다"]
    return []


def check(root: Path, manifest: dict, common: Path | None, branch: str | None = None) -> list[str]:
    commit = manifest["common_commit"]
    problems: list[str] = []
    if common is not None and branch:
        ancestor = subprocess.run(["git", "-C", str(common), "merge-base", "--is-ancestor",
                                   "--end-of-options", commit, branch], capture_output=True)
        if ancestor.returncode == 1:
            problems.append(f"common_commit {commit[:12]}이 {branch}에 머지된 커밋이 아니다")
        elif ancestor.returncode:
            raise InputError(f"common checkout에서 {branch}를 해석하지 못했다")
    problems += coupled_problems(manifest["copies"])
    for copy in manifest["copies"]:
        path, expected = copy["path"], copy["sha256"]
        data = read_regular(root, path)
        if data is None:
            problems.append(f"{path}: 없거나 링크·특수 파일이다")
        elif hashlib.sha256(data).hexdigest() != expected:
            if hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest() == expected:
                problems.append(f"{path}: 줄끝(CRLF)만 다르다 — .gitattributes에 `{path} -text`를 두고 "
                                "다시 checkout한다")
            else:
                problems.append(f"{path}: 선언한 sha256과 다르다 — common@{commit[:12]} 원본을 그대로 "
                                "복사한다")
        if common is not None:
            source = common_blob(common, commit, copy["source"])
            if source is None:
                problems.append(f"{path}: common@{commit[:12]}에 {copy['source']} 일반 파일이 없다")
            elif hashlib.sha256(source).hexdigest() != expected:
                problems.append(f"{path}: 선언한 sha256이 common@{commit[:12]}:{copy['source']}와 다르다")
        for reference in copy.get("referenced_by", []):
            text = read_regular(root, reference)
            if text is None:
                problems.append(f"{reference}: 없거나 링크·특수 파일이다")
            elif expected.encode() not in text:
                problems.append(f"{reference}: {path}의 sha256 리터럴이 없다 — 런타임 검증 상수를 갱신한다")
    return problems


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="common 모듈 사본 동기화 검사")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="소비 저장소 루트")
    parser.add_argument("--manifest", default=DEFAULT_MANIFEST, help="저장소 상대 매니페스트 경로")
    parser.add_argument("--common-root", type=Path, help="common_commit을 담은 common Git checkout")
    parser.add_argument("--common-branch", help="common_commit이 조상이어야 할 common ref(예: origin/main)")
    parser.add_argument("--print-commit", action="store_true", help="형식 검사 뒤 common_commit만 출력")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        name = relative(args.manifest, "--manifest")
        raw = read_regular(root, name)
        if raw is None:
            raise InputError(f"{name}: 매니페스트가 없거나 링크다")
        try:
            manifest = parse_manifest(json.loads(raw.decode("utf-8")))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise InputError(f"{name}: JSON을 읽지 못했다") from None
        if args.print_commit:
            print(manifest["common_commit"])
            return 0
        problems = check(root, manifest, args.common_root.resolve() if args.common_root else None,
                         args.common_branch)
    except InputError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    for problem in problems:
        print(problem, file=sys.stderr)
    if not problems:
        scope = "사본·common 원본" if args.common_root else "사본"
        print(f"{len(manifest['copies'])}개 {scope} 일치 (common@{manifest['common_commit'][:12]})")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
