# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""외부 API 키 저장(T-520)을 PostgreSQL 18에서 동기와 비동기로 모두 돌린다."""

from __future__ import annotations

import os
import secrets
from collections.abc import Iterator
from dataclasses import dataclass

import pytest

pytest.importorskip("cryptography")

from sqlalchemy import (  # noqa: E402
    MetaData,
    Table,
    Text,
    column,
    create_engine,
    func,
    insert,
    make_url,
    select,
    table,
    text,
)
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402

from kortravelcommon.provider_keys import (  # noqa: E402
    PROVIDER_KEYS_BUSY,
    AsyncProviderKeys,
    ProviderKey,
    ProviderKeys,
    ProviderKeyStoreError,
    _rules,
    provider_key_table,
)
from kortravelcommon.provider_keys.cli import main  # noqa: E402
from kortravelcommon.secrets import SecretCipher  # noqa: E402
from kortravelcommon.testing.provider_keys import (  # noqa: E402
    PROVIDER_KEY_CASES,
    run_provider_key_case,
)

pytestmark = pytest.mark.pg

NAMES = ("juso_api_key", "juso_coord_api_key")
KEYS = [ProviderKey(name, name, name.upper()) for name in NAMES]


@dataclass
class Database:
    sync_url: str
    async_url: str
    role: str
    table: Table
    audits: object

    def make(self, mode: str):
        def build(encryption_key, environment):
            options = {"environment": environment.get, "key_env": "FAKE_KEY",
                       "cipher": SecretCipher.from_value(encryption_key, required=False)}
            # 앱의 runtime 역할처럼 표의 DML 권한만 있는 역할로 돌린다.
            if mode == "async":
                engine = create_async_engine(
                    self.async_url, connect_args={"server_settings": {"role": self.role}})

                async def audit(conn, changes):
                    await conn.execute(self._audit_insert(changes))

                return AsyncProviderKeys(engine, self.table, KEYS, audit=audit, **options)
            engine = create_engine(self.sync_url, connect_args={"options": f"-c role={self.role}"})
            return ProviderKeys(engine, self.table, KEYS, **options,
                                audit=lambda conn, changes: conn.execute(
                                    self._audit_insert(changes)))

        return build

    def _audit_insert(self, changes):
        return insert(self.audits).values(
            [{"name": c.name, "action": c.action, "actor": c.actor} for c in changes])

    def count_audits(self) -> int:
        engine = create_engine(self.sync_url)
        try:
            with engine.connect() as conn:
                return conn.scalar(select(func.count()).select_from(self.audits))
        finally:
            engine.dispose()


@pytest.fixture
def database() -> Iterator[Database]:
    url = make_url(os.environ["KT_OPS_PG_DSN"])
    sync_url = url.set(drivername="postgresql+psycopg2").render_as_string(hide_password=False)
    tag = secrets.token_hex(4)
    schema, role = f"t_{tag}", f"kt_rt_{tag}"
    declared = provider_key_table(MetaData(), name="provider_keys", schema=schema)
    engine = create_engine(sync_url)
    try:
        with engine.begin() as conn:
            assert conn.dialect.server_version_info[0] == 18
            conn.execute(text(f"CREATE SCHEMA {schema}"))
            conn.execute(text(f"CREATE ROLE {role} NOLOGIN"))
            declared.create(conn)
            conn.execute(text(f"CREATE TABLE {schema}.audits (name text, action text, actor text)"))
            conn.execute(text(f"GRANT USAGE ON SCHEMA {schema} TO {role}"))
            conn.execute(text(
                f"GRANT SELECT, INSERT, UPDATE, DELETE ON {schema}.provider_keys TO {role}"))
            conn.execute(text(f"GRANT INSERT ON {schema}.audits TO {role}"))
        audits = table("audits", *(column(n, Text) for n in ("name", "action", "actor")),
                       schema=schema)
        yield Database(sync_url, url.render_as_string(hide_password=False), role, declared, audits)
    finally:
        with engine.begin() as conn:
            conn.execute(text(f"DROP SCHEMA {schema} CASCADE"))
            conn.execute(text(f"DROP ROLE {role}"))
        engine.dispose()


@pytest.mark.parametrize("mode", ["sync", "async"])
@pytest.mark.parametrize("case", PROVIDER_KEY_CASES, ids=lambda case: case.__name__)
def test_contract(case, mode, database: Database) -> None:
    run_provider_key_case(
        case, database.make(mode), names=NAMES, audit_count=database.count_audits)


@pytest.mark.parametrize("mode", ["sync", "async"])
def test_command_rotates_checks_and_clears(mode, database: Database, capsys) -> None:
    old, new = SecretCipher.generate_key(), SecretCipher.generate_key()
    make = database.make("sync")
    make(old, {}).save({name: "fake-provider-key-0001" for name in NAMES}, actor="admin")
    assert main(database.make(mode)(f"{new},{old}", {}), ["rotate", "--check"]) == 1
    assert main(database.make(mode)(f"{new},{old}", {}), ["rotate"]) == 0
    assert main(database.make(mode)(f"{new},{old}", {}), ["rotate", "--check"]) == 0
    assert main(database.make(mode)(None, {}), ["rotate"]) == 1
    assert main(database.make(mode)(None, {}), ["clear", NAMES[0]]) == 0
    assert main(database.make(mode)(None, {}), ["clear", NAMES[0]]) == 1
    out = capsys.readouterr()
    names = " ".join(NAMES)
    assert out.out.splitlines() == [
        f"pending=2 {names}", f"rotated=2 {names}", "pending=0", f"cleared=1 {NAMES[0]}",
        "cleared=0",
    ]
    assert "FAKE_KEY" in out.err and "fake-provider-key" not in out.out + out.err


def test_lock_wait_is_bounded_and_reads_continue(database: Database, monkeypatch) -> None:
    """다른 요청이 표를 잡고 있으면 오래 기다리지 않고, 읽기는 막히지 않는다."""
    monkeypatch.setattr(_rules, "_STATEMENT_TIMEOUT_MS", 300)
    keys = database.make("sync")(SecretCipher.generate_key(), {})
    keys.save({NAMES[0]: "fake-provider-key-0001"}, actor="admin")
    blocker = create_engine(database.sync_url)
    with blocker.begin() as conn:
        _rules._lock_writers(conn, database.table)
        with pytest.raises(ProviderKeyStoreError) as caught:
            keys.save({NAMES[0]: "fake-provider-key-0002"}, actor="admin")
        assert caught.value.code == PROVIDER_KEYS_BUSY and caught.value.__context__ is None
        keys.refresh(force=True)
        assert not keys.read_failed and keys.peek(NAMES[0]) == "fake-provider-key-0001"
    blocker.dispose()
    keys.engine.dispose()
