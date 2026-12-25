# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""패키지가 `requires-python`에 적은 가장 낮은 버전에서 쓸 수 있는 문법과 표준 라이브러리만 쓴다.

CI는 새 버전으로만 돌아서, 나중 버전에 생긴 함수나 인자를 써도 시험이 통과한다. 코드를 실행하지
않고 훑는 검사라 그 버전에서 돌린 시험을 대신하지는 않는다.
"""

from __future__ import annotations

import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).parents[1]
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))


def _minimum() -> str:
    """검사 기준. 따로 적지 않고 `requires-python`에서 읽는다."""
    found = re.fullmatch(r">=(3\.\d+)", PROJECT["project"]["requires-python"])
    assert found is not None, "requires-python은 >=3.x로 적는다."
    return found[1]


def _check(path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", "from vermin import main; main()", "--no-config-file", "--no-tips",
         "--violations", f"--target={_minimum()}-", str(path)],
        capture_output=True, text=True, encoding="utf-8", timeout=120, check=False,
    )


def test_the_package_runs_on_the_oldest_python_it_promises() -> None:
    result = _check(ROOT / "src")
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"Minimum required versions: {_minimum()}" in result.stdout  # 파일을 실제로 읽었다.


def test_ruff_looks_at_the_same_version() -> None:
    assert PROJECT["tool"]["ruff"]["target-version"] == f"py{_minimum().replace('.', '')}"


def test_a_newer_argument_is_caught(tmp_path: Path) -> None:
    """함수는 3.12에 있고 인자만 3.13에 생긴 것도 잡는다."""
    code = "from itertools import batched\n\nparts = list(batched([1, 2], 1{}))\n"
    path = tmp_path / "sample.py"
    path.write_text(code.format(""), "utf-8")
    assert _check(path).returncode == 0
    path.write_text(code.format(", strict=False"), "utf-8")
    result = _check(path)
    assert result.returncode == 1 and "itertools.batched(strict)" in result.stdout
