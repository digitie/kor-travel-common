# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-weather@ab6a2b21 scripts/gen_ops_console_sql.py
# Derived-From: _literal, render, main
# Modified: 2026-12-15 — 앱 설정·머리말을 주입하고 고정본을 UTF-8 바이트로 검사한다.
"""신규 설치용 운영 원장과 저장소의 현재 DDL을 Python 모듈로 고정한다."""

import argparse
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from .events import LedgerConfig, ledger_downgrade_sql, ledger_upgrade_sql
from .store import store_downgrade_sql, store_upgrade_sql

__all__ = ["ops_console_sql_cli", "render_ops_console_sql"]


def _literal(statement: str) -> str:
    if '"""' in statement or statement.endswith('"') or any(c in statement for c in "\\\r\0"):
        raise ValueError("문장을 삼중 따옴표 문자열로 옮길 수 없다")
    return f'    """{statement}""",\n'


def render_ops_console_sql(cfg: LedgerConfig, *, header: str) -> str:
    """앱이 제공한 머리말 뒤에 생성 순서와 역순의 제거 문장을 기록한다."""
    upgrade = (*ledger_upgrade_sql(cfg), *store_upgrade_sql(cfg))
    downgrade = (*store_downgrade_sql(cfg), *ledger_downgrade_sql(cfg))
    return (
        header
        + "\nOPS_CONSOLE_UPGRADE_SQL: tuple[str, ...] = (\n"
        + "".join(map(_literal, upgrade))
        + ")\n\nOPS_CONSOLE_DOWNGRADE_SQL: tuple[str, ...] = (\n"
        + "".join(map(_literal, downgrade))
        + ")\n"
    )


def ops_console_sql_cli(
    target: Path, render: Callable[[], str], argv: Sequence[str] | None = None
) -> int:
    """고정본을 실행하지 않고 검사한다. 검사 모드에서는 파일을 만들지 않는다."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    expected = render().encode("utf-8")
    if not args.check:
        target.write_bytes(expected)
        return 0
    if target.is_file() and target.read_bytes() == expected:
        return 0
    print(f"{target} is stale — run scripts/gen_ops_console_sql.py", file=sys.stderr)
    return 1
