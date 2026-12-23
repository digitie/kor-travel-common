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
    LEGACY_KEY,
    LEGACY_PLAIN,
    LEGACY_SEALED,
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
    assert main(database.make(mode)(new, {}), ["status"]) == 0
    assert main(database.make(mode)(old, {}), ["status"]) == 1
    assert main(database.make(mode)(None, {}), ["rotate"]) == 1
    assert main(database.make(mode)(None, {}), ["clear", NAMES[0]]) == 0
    assert main(database.make(mode)(None, {}), ["clear", NAMES[0]]) == 1
    out = capsys.readouterr()
    names = " ".join(NAMES)
    assert out.out.splitlines() == [
        f"pending=2 {names}", f"rotated=2 {names}", "pending=0",
        *(f"{name}=available source=db" for name in NAMES),
        *(f"{name}=unreadable source=db" for name in NAMES),
        f"cleared=1 {NAMES[0]}", "cleared=0",
    ]
    assert "FAKE_KEY" in out.err and "fake-provider-key" not in out.out + out.err


#: 이름 열이 ``name``이던 앱의 표 두 모양과, 공용 모양으로 바꾸고 되돌리는 문장(채택 안내 §2).
OLD_TABLES = {
    "length-check": (
        "name text PRIMARY KEY CHECK (name ~ '^[a-z][a-z0-9_]{0,62}$'),"
        " ciphertext text NOT NULL CONSTRAINT old_ciphertext"
        " CHECK (char_length(ciphertext) BETWEEN 1 AND 8192),"
        " hint text CHECK (hint IS NULL OR char_length(hint) BETWEEN 1 AND 4)"
    ),
    "token-check": (
        "name text PRIMARY KEY, ciphertext text NOT NULL CONSTRAINT old_ciphertext"
        " CHECK (ciphertext LIKE 'gAAAAA%'), hint text CHECK (char_length(hint) = 4)"
    ),
}
UPGRADE = (
    "ALTER TABLE {t} RENAME COLUMN name TO key",
    "ALTER TABLE {t} ALTER COLUMN key TYPE varchar(64), ALTER COLUMN hint TYPE varchar(8),"
    " ALTER COLUMN updated_by TYPE varchar(200) USING left(updated_by, 200),"
    " ADD CONSTRAINT ck_provider_keys_ciphertext CHECK (ciphertext LIKE 'gAAAAA%')",
)
DOWNGRADE = (
    "ALTER TABLE {t} DROP CONSTRAINT ck_provider_keys_ciphertext, ALTER COLUMN key TYPE text,"
    " ALTER COLUMN hint TYPE text, ALTER COLUMN updated_by TYPE text",
    "ALTER TABLE {t} RENAME COLUMN key TO name",
)
FINGERPRINT = (
    "SELECT {name}, encode(sha256(convert_to(ciphertext, 'UTF8')), 'hex'), hint, updated_at,"
    " updated_by FROM {t} ORDER BY 1"
)


@pytest.mark.parametrize("mode", ["sync", "async"])
@pytest.mark.parametrize("shape", OLD_TABLES)
def test_stored_keys_survive_the_move_to_the_shared_table(
    shape, mode, database: Database, capsys
) -> None:
    """앱이 이미 저장한 키를 옮긴 뒤에도 그대로 읽는다. 암호문은 풀지도 바꾸지도 않는다."""
    target = f"{database.table.schema}.provider_keys"
    engine = create_engine(database.sync_url)

    def run(*statements):
        with engine.begin() as conn:
            for statement in statements:
                conn.execute(text(statement.replace("{t}", target)))

    def fingerprint(name):
        with engine.connect() as conn:
            return conn.execute(text(
                    FINGERPRINT.replace("{name}", name).replace("{t}", target))).all()

    try:
        run(
            "DROP TABLE {t}",
            f"CREATE TABLE {target} ({OLD_TABLES[shape]},"
            " updated_at timestamptz NOT NULL DEFAULT now(), updated_by text)",
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON {target} TO {database.role}",
        )
        with engine.begin() as conn:
            conn.execute(
                text(f"INSERT INTO {target} (name, ciphertext, hint, updated_by)"
                     " VALUES (:name, :ciphertext, :hint, 'admin')"),
                [{"name": name, "ciphertext": LEGACY_SEALED, "hint": LEGACY_PLAIN[-4:]}
                 for name in NAMES],
            )
        before = fingerprint("name")
        run(*UPGRADE)
        assert fingerprint("key") == before
        make = database.make(mode)
        environment = dict.fromkeys(NAMES, "fake-environment-key-0009")
        assert main(make(LEGACY_KEY, environment), ["status"]) == 0
        assert capsys.readouterr().out.splitlines() == [
            f"{name}=available source=db" for name in NAMES]
        reader = database.make("sync")(LEGACY_KEY, environment)
        assert {reader.get(name) for name in NAMES} == {LEGACY_PLAIN}
        reader.engine.dispose()
        run(*DOWNGRADE)
        assert fingerprint("name") == before
        # 옮긴 표에서 앱용 계약 시험도 통과한다.
        run(*UPGRADE)
        for case in PROVIDER_KEY_CASES:
            run_provider_key_case(case, make, names=NAMES, audit_count=database.count_audits)
    finally:
        engine.dispose()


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
