# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-forest@b507b7ae206aa3a8ade3fa1242510582005e1304 scripts/ci/deployed_migrations.py
# Modified: 2026-12-25 — 앱의 정책 파일에서 폴더와 목록을 읽고, Git에 든 내용만 견준다.
"""운영에 배포한 migration 파일이 그 뒤에 바뀌지 않았는지 검사한다.

    python tools/deployed_migrations.py --root <앱> record <배포한 커밋>   # 배포한 뒤 한 번
    python tools/deployed_migrations.py --root <앱> check --base <기준>    # CI는 policy.py가 부른다

어느 폴더와 목록을 볼지는 앱의 `kor-travel-common.policy.toml`의 `[[deployed]]`가 정한다. 목록은 `sha256sum`과 같은 모양이고
`#`으로 시작하는 줄은 설명이다. 절차는 `docs/runbooks/repo-tooling.md` §9에 있다.

1. 목록에 있는 파일은 있어야 하고 내용이 같아야 한다.
2. 기준에 있던 줄은 지우거나 바꿀 수 없다. 옛 migration을 하나로 합쳐 파일을 지울 때만 까닭을 적고 줄을 뺀다.
3. `max-pending`을 적었으면 목록에 없는 파일이 그 수를 넘을 수 없다. 배포하고 적는 것을 잊으면 여기서 걸린다.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tomllib

from policy import CONFIG, ConfigError, inside, read_config

LINE = re.compile(r"([0-9a-f]{64})  ([\w-][\w.-]*(?:/[\w-][\w.-]*)*)")
REMOVED = re.compile(r"# 지움 (\S+): \S.*")
FILE = ("100644", "100755")


def git(root: Path, *args: str) -> bytes | None:
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    return done.stdout if done.returncode == 0 else None


def commit(root: Path, name: str) -> str:
    found = git(root, "rev-parse", "--verify", "--end-of-options", name + "^{commit}")
    if found is None:
        raise ConfigError(f"커밋을 찾지 못했습니다: {name}")
    return found.decode().strip()


def tree(root: Path, at: str, path: str) -> dict[str, str]:
    """그 커밋에서 `path`와 그 아래에 있는 것의 종류(mode)."""
    rows = (git(root, "ls-tree", "-r", "-z", "--full-tree", at, "--", path) or b"").decode("utf-8").split("\0")
    return {name: head.split(" ", 1)[0] for head, _, name in (row.partition("\t") for row in rows if row)}


def content(root: Path, at: str, path: str) -> bytes:
    """Git에 든 그대로. checkout이 줄바꿈을 바꿔도 해시가 같다."""
    found = git(root, "cat-file", "blob", f"{at}:{path}")
    if found is None:
        raise ConfigError(f"{at[:12]}에서 읽지 못했습니다: {path}")
    return found


def hashes(root: Path, at: str, row: dict) -> dict[str, str]:
    folder, suffixes = row["versions"], tuple(row.get("suffixes", [".py"]))
    found = {}
    for path, mode in tree(root, at, folder).items():
        name = path.removeprefix(folder + "/")
        if name == path or not name.endswith(suffixes) or name.rpartition("/")[2] == "__init__.py":
            continue
        if mode not in FILE:
            raise ConfigError(f"{path}: 보통 파일이 아닙니다")
        found[name] = hashlib.sha256(content(root, at, path)).hexdigest()
    return found


def parse(text: str, path: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        match = LINE.fullmatch(line)
        if match is None or match[2] in found:
            raise ConfigError(f"{path}:{number}: `<sha256>  <파일>`을 한 줄에 하나씩, 겹치지 않게 적습니다")
        found[match[2]] = match[1]
    return found


def listed(root: Path, at: str, path: str) -> str:
    if tree(root, at, path).get(path) not in FILE:
        raise ConfigError(f"{path}: 목록이 없거나 보통 파일이 아닙니다. 커밋했는지 확인합니다")
    return content(root, at, path).decode("utf-8")


def rows_of(text: str) -> list[dict]:
    return read_config(text)[1].get("deployed", [])


def checked(root: Path, rows: list[dict]) -> list[dict]:
    """설정의 모양을 확인한다. 잘못된 설정이 조용히 통과하지 않게 한다."""
    if not rows:
        raise ConfigError("[[deployed]]가 없습니다")
    result = []
    for row in rows:
        folder, path = (inside(root, row[key], f"[deployed] {key}") for key in ("versions", "list"))
        suffixes, pending = row.get("suffixes", [".py"]), row.get("max-pending")
        if not isinstance(suffixes, list) or not suffixes or not all(isinstance(one, str) and re.fullmatch(r"\.\w+", one) for one in suffixes):
            raise ConfigError("[deployed] suffixes: `.py`처럼 점으로 시작하는 확장자의 목록입니다")
        if pending is not None and (type(pending) is not int or pending < 0):
            raise ConfigError("[deployed] max-pending: 0 이상의 정수입니다")
        result.append({**row, "versions": folder, "list": path})
    if len({row["list"] for row in result}) != len(result):
        raise ConfigError("[deployed] list: 폴더마다 목록을 따로 둡니다")
    return result


def fork(root: Path, base: str, head: str) -> str:
    """갈라진 자리. 그 뒤에 기준에 더해진 줄을 이 branch가 지웠다고 보지 않는다."""
    found = git(root, "merge-base", commit(root, base), head)
    if found is None:
        raise ConfigError(f"기준과 갈라진 커밋을 찾지 못했습니다: {base}")
    return found.decode().strip()


def check(root: Path, rows: list[dict], bases: list[str], config: str) -> tuple[list[str], list[str]]:
    """막을 것과, 막지 않지만 사람이 확인할 것."""
    head, problems, notes = commit(root, "HEAD"), [], []
    starts = [fork(root, base, head) for base in bases]
    now = {row["list"]: row for row in rows}
    for start in starts:
        before = git(root, "show", f"{start}:{config}")
        for old in rows_of(before.decode("utf-8")) if before else ():
            row = now.get(PurePosixPath(old["list"]).as_posix())
            # 견줄 자리가 달라지면 배포한 파일을 고쳐도 알 수 없다.
            if row is None:
                problems.append(f"{config}: [[deployed]]에서 {old['list']}를 빼거나 옮겼다. 목록은 처음 자리에 둔다")
            elif PurePosixPath(old["versions"]).as_posix() != row["versions"]:
                problems.append(f"{config}: {old['list']}의 versions를 바꿨다. 폴더는 처음 자리에 둔다")
            elif lost := set(old.get("suffixes", [".py"])) - set(row.get("suffixes", [".py"])):
                problems.append(f"{config}: {old['list']}의 suffixes에서 {', '.join(sorted(lost))}를 뺐다. 더하기만 한다")
            elif "max-pending" in old and row.get("max-pending", float("inf")) > old["max-pending"]:
                notes.append(f"{config}: {old['list']}의 max-pending을 올리거나 지웠다")
    for row in rows:
        path, folder = row["list"], row["versions"]
        text = listed(root, head, path)
        recorded, files = parse(text, path), hashes(root, head, row)
        if not files:
            raise ConfigError(f"{folder}: 검사할 migration이 없습니다")
        for name, expected in recorded.items():
            if name not in files:
                problems.append(f"{folder}/{name}: 배포한 파일이 없다. 지우거나 이름을 바꾸지 않는다")
            elif files[name] != expected:
                problems.append(f"{folder}/{name}: 배포한 뒤 바뀌었다. 되돌리고, 바꿀 것은 새 migration에 적는다")
        pending = sorted(set(files) - set(recorded))
        if "max-pending" in row and len(pending) > row["max-pending"]:
            problems.append(f"{folder}: 목록에 없는 파일이 {len(pending)}개다({', '.join(pending)}). 배포한 것은 `record`로 적고, "
                            f"배포하지 않은 것은 {row['max-pending']}개까지 모은다")
        removed = {match[1] for line in text.splitlines() if (match := REMOVED.fullmatch(line))}
        for start in starts:
            if not tree(root, start, path):
                continue  # 목록을 처음 만드는 PR
            for name, expected in parse(listed(root, start, path), path).items():
                if name in recorded and recorded[name] != expected:
                    problems.append(f"{path}: {name}의 해시를 바꿨다. 적은 해시는 고치지 않는다")
                elif name not in recorded and (name not in removed or tree(root, head, f"{folder}/{name}")):
                    problems.append(f"{path}: {name}의 줄을 지웠다. 파일도 함께 없앤 것이면 `# 지움 {name}: <까닭>`을 적는다")
                elif name not in recorded:
                    notes.append(f"{path}: 배포한 {name}을 없앴다. 다른 migration이 같은 일을 하는지 본다")
    return list(dict.fromkeys(problems)), list(dict.fromkeys(notes))


def record(root: Path, rows: list[dict], release: str) -> list[str]:
    """배포한 커밋의 파일을 목록에 더한다. 적힌 줄은 건드리지 않는다. 지금 내용이 배포한 내용과 다르면 아무것도 쓰지 않는다."""
    deployed, head = commit(root, release), commit(root, "HEAD")
    if git(root, "merge-base", "--is-ancestor", deployed, head) is None:
        raise ConfigError(f"지금 branch에 배포한 커밋이 없습니다: {release}. 최신 main에서 다시 합니다")
    writes = []
    for row in rows:
        target = root / row["list"]
        recorded, now = parse(target.read_text(encoding="utf-8"), row["list"]), hashes(root, head, row)
        shipped = hashes(root, deployed, row)
        if not shipped:
            raise ConfigError(f"{row['versions']}: 배포한 커밋에 migration이 없습니다")
        changed = sorted(name for name, value in shipped.items() if now.get(name) != value or recorded.get(name, value) != value)
        if changed:
            raise ConfigError(f"{row['versions']}: 배포한 내용과 지금 파일이나 목록이 다릅니다({', '.join(changed)}). "
                              "파일을 배포한 내용으로 되돌리고 바꿀 것은 새 migration에 적습니다")
        writes.append((target, [f"{shipped[name]}  {name}" for name in sorted(set(shipped) - set(recorded))]))
    for target, lines in writes:
        if lines:
            old = target.read_text(encoding="utf-8")
            target.write_text(old + ("" if not old or old.endswith("\n") else "\n") + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return [line for _, lines in writes for line in lines]


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="배포한 migration 파일의 수정을 막는다")
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--config", default=CONFIG)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check").add_argument("--base", action="append", default=[])
    commands.add_parser("record").add_argument("release")
    args = parser.parse_args(argv)
    try:
        root = args.root.resolve()
        rows = checked(root, rows_of((root / args.config).read_text(encoding="utf-8")))
        if args.command == "record":
            print("\n".join(record(root, rows, args.release)) or "더할 것이 없다")
            return 0
        problems, notes = check(root, rows, args.base, args.config)
    except (ConfigError, tomllib.TOMLDecodeError, UnicodeDecodeError, OSError) as error:
        print(f"설정 오류: {error}", file=sys.stderr)
        return 2
    for note in notes:
        print(f"사람이 확인할 것: {note}")
    print("\n".join(problems) or "배포한 migration이 그대로다")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
