# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""운영 SQL 고정본은 DB 연결이나 생성 파일 import 없이 검사한다."""

import ast

import pytest

from kortravelcommon.ops import sql_freeze
from kortravelcommon.ops.events import LedgerConfig, ledger_downgrade_sql, ledger_upgrade_sql
from kortravelcommon.ops.store import store_downgrade_sql, store_upgrade_sql


def test_freeze_order_and_layout():
    cfg = LedgerConfig(namespace_key=41, schema="custom")
    header = "# 앱 머리말\n"
    text = sql_freeze.render_ops_console_sql(cfg, header=header)
    assert text.startswith(header + "\nOPS_CONSOLE_UPGRADE_SQL: tuple[str, ...] = (\n")
    assert text.endswith('""",\n)\n')
    upgrade, downgrade = ast.parse(text).body
    assert upgrade.target.id == "OPS_CONSOLE_UPGRADE_SQL"
    assert downgrade.target.id == "OPS_CONSOLE_DOWNGRADE_SQL"
    assert ast.literal_eval(upgrade.value) == (*ledger_upgrade_sql(cfg), *store_upgrade_sql(cfg))
    assert ast.literal_eval(downgrade.value) == (
        *store_downgrade_sql(cfg),
        *ledger_downgrade_sql(cfg),
    )


def test_role_grant_ending_in_quote_is_not_silently_changed():
    cfg = LedgerConfig(namespace_key=41, runtime_roles=("reader",))
    with pytest.raises(ValueError, match="삼중"):
        sql_freeze.render_ops_console_sql(cfg, header="")


@pytest.mark.parametrize("unsafe", ['a"""b', "a\\b", 'a"', "a\rb", "a\0b"])
def test_unsafe_sql(monkeypatch, unsafe):
    monkeypatch.setattr(sql_freeze, "ledger_downgrade_sql", lambda cfg: [unsafe])
    with pytest.raises(ValueError, match="삼중"):
        sql_freeze.render_ops_console_sql(LedgerConfig(namespace_key=1), header="")


def test_check_missing_does_not_create_directory(tmp_path, capsys):
    target = tmp_path / "missing" / "module.py"
    assert sql_freeze.ops_console_sql_cli(target, lambda: "", ["--check"]) == 1
    assert not target.parent.exists()
    assert capsys.readouterr().err == f"{target} is stale — run scripts/gen_ops_console_sql.py\n"


@pytest.mark.parametrize("old", [b"\xff", b"raise AssertionError()", "# 한글\r\n".encode()])
def test_check_is_byte_exact_and_read_only(tmp_path, old):
    target = tmp_path / "module.py"
    target.write_bytes(old)

    def render():
        return "# 한글\n"

    cli = sql_freeze.ops_console_sql_cli
    assert cli(target, render, ["--check"]) == 1
    assert target.read_bytes() == old
    assert cli(target, render, []) == 0
    assert target.read_bytes() == render().encode()
    assert cli(target, render, ["--check"]) == 0
