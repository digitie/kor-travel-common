# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""이미지 빌드에서만 명시적으로 stdlib·앱 소스 bytecode를 준비한다.

- `--stdlib`: 현재 interpreter의 stdlib(site-packages·test 트리 제외).
- `--source DIR`(여러 번): 이미지에 넣은 앱 소스 디렉터리. editable 설치 소스는 pip/uv가
  컴파일하지 않고, 실행 중에는 `PYTHONDONTWRITEBYTECODE`가 cache를 쓰지 않아 Dagster run
  worker·step·API 프로세스가 뜰 때마다 소스를 다시 컴파일한다(2026-12-11 odroid Weather code
  server 실측: 프로세스당 CPU 2.9초). 이미지 안에서 바뀌지 않는 소스라 한 번 만든다.

`--source`는 그 디렉터리 아래 모든 `.py`(test·fixture 트리 포함, 제외 없음)를 컴파일하고 하나라도
구문 오류면 실패한다. 그래서 import 경로의 소스 루트(`src`, 패키지 디렉터리)를 가리키고 저장소 루트·
test 디렉터리·의도적으로 깨진 fixture가 있는 트리는 넘기지 않는다. 실패하면 compileall이 stdout에 파일과
오류를 출력하고 stderr에 실패한 `--source` 디렉터리를 적는다.

둘 다 checked-hash(소스 해시를 확인해 소스가 바뀐·마운트된 경우 낡은 bytecode를 쓰지 않는다)·
optimize 0·force이고 컴파일 실패는 0이 아닌 종료 코드다. 디렉터리 밖을 가리키는 symlink 소스와
cache 목적지는 거절하거나 건너뛴다.
"""

from __future__ import annotations

import argparse
import compileall
import importlib.util
import os
import py_compile
import re
import sys
import sysconfig
from pathlib import Path

_EXCLUDED = frozenset({"site-packages", "dist-packages", "test", "tests", "idle_test"})


def _walk_error(error: OSError) -> None:
    raise error


def _check_destinations(root: Path, *, excluded: frozenset[str] = _EXCLUDED) -> None:
    """외부 cache 경로와 조용히 생략될 읽기 실패를 컴파일 전에 거절한다."""
    if sys.pycache_prefix is not None:
        raise ValueError("별도 pycache prefix는 지원하지 않습니다.")
    count = 0
    for directory, dirs, files in os.walk(root, followlinks=False, onerror=_walk_error):
        parent = Path(directory)
        dirs[:] = [
            name
            for name in dirs
            if name not in excluded
            and name != "__pycache__"
            and not (parent / name).is_symlink()
        ]
        for name in files:
            source = parent / name
            if not name.endswith(".py") or not source.is_file():
                continue
            # compileall의 limit_sl_dest도 같은 외부 source 링크를 생략한다.
            if not source.resolve(strict=True).is_relative_to(root):
                continue
            target = Path(importlib.util.cache_from_source(str(source), optimization=""))
            if target.is_symlink() or not target.resolve().is_relative_to(root):
                raise ValueError("bytecode 목적지가 컴파일 범위를 벗어납니다.")
            count += 1
    if not count:
        raise ValueError("컴파일할 소스가 없습니다.")


def _compile_stdlib() -> bool:
    root = Path(sysconfig.get_path("stdlib")).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("stdlib 경로가 디렉터리가 아닙니다.")
    _check_destinations(root)
    return compileall.compile_dir(
        str(root),
        workers=1,
        force=True,
        quiet=2,
        optimize=0,
        invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH,
        rx=re.compile(
            r"^" + re.escape(str(root))
            + r"[\\/](?:.*[\\/])?(?:site-packages|dist-packages|test|tests|idle_test)(?:[\\/]|$)"
        ),
        limit_sl_dest=str(root),
    )


def _compile_source(directory: str) -> bool:
    """명시한 앱 소스 디렉터리 하나를 전부(test 트리 포함) checked-hash로 컴파일한다."""
    if not os.path.isabs(directory):
        raise ValueError("앱 소스 경로는 절대 경로여야 합니다.")
    root = Path(directory).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("앱 소스 경로가 디렉터리가 아닙니다.")
    _check_destinations(root, excluded=frozenset())
    return compileall.compile_dir(
        str(root),
        workers=0,
        force=True,
        quiet=1,
        optimize=0,
        invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH,
        limit_sl_dest=str(root),
    )


def main(argv: list[str] | None = None) -> int:
    """명시한 대상(stdlib·앱 소스 디렉터리)만 컴파일한다. 대상이 없으면 사용 오류(2)다."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stdlib", action="store_true", help="현재 interpreter의 stdlib 준비"
    )
    parser.add_argument(
        "--source",
        action="append",
        default=[],
        metavar="DIR",
        help="앱 import 소스 루트(절대 경로, 여러 번). 아래 모든 .py를 컴파일한다(test 트리 포함)",
    )
    args = parser.parse_args(argv)
    if not args.stdlib and not args.source:
        parser.error("--stdlib 또는 --source DIR 중 하나 이상이 필요합니다.")
    if args.stdlib:
        try:
            success = _compile_stdlib()
        except (OSError, ValueError):
            success = False
        if not success:
            print("표준 라이브러리 bytecode 준비에 실패했습니다.", file=sys.stderr)
            return 1
    for directory in args.source:
        try:
            success = _compile_source(directory)
        except (OSError, ValueError):
            success = False
        if not success:
            print(
                f"앱 소스 bytecode 준비에 실패했습니다: {directory} "
                "(구문 오류 파일은 위 compileall 출력, --source는 import 소스 루트만 가리킨다)",
                file=sys.stderr,
            )
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
