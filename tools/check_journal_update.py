# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-map@b4489a1d7f75d4784286048c20edd6677270133b scripts/check_journal_update.py
# Modified: 2026-12-17 — 조각 디렉터리·감시 경로를 인자로 받고 PR diff(--base) 모드를 더했다.
"""소스·시험을 바꾼 변경에 journal 조각이 함께 있는지 본다.

    python tools/check_journal_update.py --root <repo> --staged          # pre-commit
    python tools/check_journal_update.py --root <repo> --base <sha>      # PR diff

감시 경로(`--watch`, fnmatch glob, 여러 번)와 조각 디렉터리(`--fragment-dir`)는 인자로 받는다.
조각은 그 디렉터리 바로 아래에 새로 만든(`A`) `README.md`가 아닌 `*.md` 중 공백이 아닌 줄이
있는 것만 인정한다(기존 조각 이름 변경·빈 줄 추가는 기록이 아니다). `BYPASS=1`은 일회성 우회다.
"""

from __future__ import annotations

import argparse
import fnmatch
import os
from pathlib import Path
import subprocess
import sys


DEFAULT_WATCH = ("src/*", "tests/*", "*/src/*", "*/tests/*")


def git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", "-C", str(root), "-c", "core.quotepath=off", *args],
                            capture_output=True)
    if result.returncode:
        raise SystemExit(f"git {args[0]} 실패")
    return result.stdout.decode("utf-8", "replace")


def is_fragment(path: str, directory: str) -> bool:
    name = path[len(directory) + 1:] if path.startswith(directory + "/") else ""
    return bool(name) and "/" not in name and name.endswith(".md") and name != "README.md"


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="소스 변경에 journal 조각 요구")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--fragment-dir", default="docs/journal.d")
    parser.add_argument("--watch", action="append", help="감시 glob(기본 src·tests)")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--staged", action="store_true", help="index(pre-commit) 기준")
    mode.add_argument("--base", help="merge-base(base, HEAD)..HEAD 기준")
    args = parser.parse_args(argv)
    if os.environ.get("BYPASS") == "1":
        return 0
    root = args.root.resolve()
    directory = args.fragment_dir.strip("/")
    watch = tuple(args.watch or DEFAULT_WATCH)
    span = ["--cached"] if args.staged else [git(root, "merge-base", args.base, "HEAD").strip(), "HEAD"]
    paths = [p for p in git(root, "diff", *span, "--name-only", "-z", "--diff-filter=ACMR").split("\0") if p]
    created = [p for p in git(root, "diff", *span, "--name-only", "-z", "-M", "--diff-filter=A",
                              "--", directory).split("\0") if p and is_fragment(p, directory)]
    recorded = False
    for path in created:  # 새로 만든 조각에 공백이 아닌 줄이 있어야 기록이다(이름 변경·빈 줄 추가 제외)
        patch = git(root, "diff", *span, "-U0", "--no-renames", "--", path)
        if any(line.startswith("+") and not line.startswith("+++") and line[1:].strip()
               for line in patch.splitlines()):
            recorded = True
            break
    watched = [p for p in paths if any(fnmatch.fnmatchcase(p, glob) for glob in watch)]
    if recorded or not watched:
        return 0
    print(f"소스·시험 변경에는 journal 조각({directory}/<브랜치>.md)이 필요하다. "
          "일회성 우회는 BYPASS=1.", file=sys.stderr)
    for path in watched[:20]:
        print(f"  - {path}", file=sys.stderr)
    if len(watched) > 20:
        print(f"  … 외 {len(watched) - 20}개", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
