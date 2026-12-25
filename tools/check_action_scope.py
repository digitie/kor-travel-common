# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""동작 기록(`ops_action`)을 SQL로 직접 읽는 곳에 계정 조건이 있는지 찾는다.

공용 저장소를 거치지 않는 조회에는 `ACTION_VISIBLE_SQL`을 붙여야 관리자가 아닌 계정이 자기
기록만 본다. 문장 하나 안에 `ops_action`을 읽는 SQL이 있는데 계정 조건이 없으면 위치를 적고
실패한다. `DELETE`는 보지 않는다. 모든 계정의 기록을 읽어도 되는 곳(감시, 관리자만 여는 화면)에는 그 문장의
안이나 바로 윗줄에 `# ops-action: 까닭`을 적는다.

    python tools/check_action_scope.py <디렉터리나 파일>...

조건이 있는지만 본다. 값에 `ActionAccess.audit_actor`를 넘기는지는 시험으로 확인한다. 표 이름을
변수로 만든 SQL은 찾지 못한다.
"""

from __future__ import annotations

import argparse
import ast
from pathlib import Path
import re
import sys


READ = re.compile(r"\b(?:from|join)\s+(?:only\s+)?[^\s,();]*\bops_action\b(?!_)", re.IGNORECASE)
SCOPED = re.compile(r"ACTION_VISIBLE_SQL|audit_actor|\bactor\s*=\s*(?::|%\(|\$|CAST)", re.IGNORECASE)
MARK = re.compile(r"#\s*ops-action:\s*\S")
SKIPPED = {".git", ".venv", "node_modules", "tests", "alembic", "migrations"}


def problems(source: str) -> list[int]:
    """계정 조건 없이 읽는 문장이 시작하는 줄."""
    lines, found = source.splitlines(), set()
    tree = ast.parse(source)
    holders = [n for n in ast.walk(tree) if isinstance(n, ast.stmt)]
    docstrings = {
        id(node.body[0].value) for node in ast.walk(tree)
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
        and node.body and isinstance(node.body[0], ast.Expr)
    }
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Constant, ast.JoinedStr)) or id(node) in docstrings:
            continue
        sql = _text(node)
        if not READ.search(sql) or sql.lstrip().upper().startswith("DELETE"):
            continue
        # 이 SQL을 담은 가장 작은 문장
        holder = min(
            (h for h in holders if h.lineno <= node.lineno and node.end_lineno <= h.end_lineno),
            key=lambda h: h.end_lineno - h.lineno,
        )
        part = "\n".join(lines[holder.lineno - 1:holder.end_lineno])
        above = lines[holder.lineno - 2] if holder.lineno > 1 else ""
        if not SCOPED.search(part) and not MARK.search(part) and not MARK.search(above):
            found.add(holder.lineno)
    return sorted(found)


def _text(node: ast.Constant | ast.JoinedStr) -> str:
    if isinstance(node, ast.Constant):
        return node.value if isinstance(node.value, str) else ""
    return "".join(
        str(part.value) if isinstance(part, ast.Constant) else "x" for part in node.values
    )


def files(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    return sorted(
        item for item in path.rglob("*.py") if not SKIPPED & set(item.relative_to(path).parts)
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args(argv)
    checked = count = 0
    for root in args.paths:
        if not root.exists():
            print(f"오류: {root}가 없습니다.", file=sys.stderr)
            return 2
        for path in files(root):
            try:
                lines = problems(path.read_text("utf-8"))
            except (SyntaxError, UnicodeDecodeError):
                print(f"오류: {path.as_posix()}를 읽지 못했습니다.", file=sys.stderr)
                return 2
            checked += 1
            for line in lines:
                count += 1
                print(f"{path.as_posix()}:{line}: ops_action을 계정 조건 없이 읽습니다.")
    if not checked:
        print("오류: 검사한 파일이 없습니다.", file=sys.stderr)
        return 2
    print(f"파일 {checked}개를 보았고 {count}곳을 찾았습니다.")
    return 1 if count else 0


if __name__ == "__main__":
    raise SystemExit(main())
