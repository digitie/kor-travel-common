# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""외부 API 키 저장의 계약 시험. 앱이 자기 DB, 표, 감사 기록 함수로 돌린다.

    def make(encryption_key, environment):
        return AsyncProviderKeys(
            create_async_engine(TEST_DSN), provider_key_table(Base.metadata), KEYS,
            environment=environment.get, audit=record_change,
            cipher=SecretCipher.from_value(encryption_key, required=False),
        )

    @pytest.mark.parametrize("case", PROVIDER_KEY_CASES, ids=lambda case: case.__name__)
    def test_provider_keys(case, migrated_database):
        run_provider_key_case(case, make, names=("vworld_api_key", "juso_api_key"),
                              audit_count=count_audit_rows)

``make``는 부를 때마다 새 engine을 단 저장소를 준다(프로세스 여러 개를 흉내 낸다). 표는 앱의
migration으로 만든 것이어야 하고, ``names``의 두 행은 시험마다 지운다. 운영 DB에는 쓰지 않는다.
앱의 경로, 인증, 역할은 앱의 시험이 따로 본다.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import traceback
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Final

from pydantic import ValidationError
from sqlalchemy import insert, select, update

from ..provider_keys import (
    PROVIDER_KEYS_NOT_LOADED,
    REFRESH_SECONDS,
    AsyncProviderKeys,
    InvalidProviderKeyUpdate,
    ProviderKeyRotationError,
    ProviderKeys,
    ProviderKeyStoreError,
    ProviderKeyUnavailable,
)
from ..provider_keys.api import ProviderKeyUpdate, provider_key_settings
from ..secrets import SECRET_DECRYPT_FAILED, SECRET_KEY_MISSING, SecretCipher, SecretKeyMissing

__all__ = ["PROVIDER_KEY_CASES", "ProviderKeyContract", "run_provider_key_case"]

Keys = ProviderKeys | AsyncProviderKeys
MakeKeys = Callable[[str | None, Mapping[str, str]], Keys]

#: cryptography 50.0.2가 만든 고정 값(admin-console.md §3). 새로 만든 값으로는 호환을 볼 수 없다.
LEGACY_KEY: Final = "-__-AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxw="
LEGACY_SEALED: Final = (
    "gAAAAABlU_EAAAAAAAAAAAAAAAAAAAAAAFBegPnI8womqYGWWCN08UKQ-vy7GAYhoIDpAZYmBGN0"
    "7DYEWv0U3KWBA3jvH-g_QQW-xDDn3yZvlVWIYuWUAZU="
)
LEGACY_PLAIN: Final = "test-provider-key-0001"

FIRST: Final = "fake-first-key-AAAA"
SECOND: Final = "fake-second-key-BBBB"
ENV: Final = "fake-environment-CCCC"


@dataclass
class ProviderKeyContract:
    """시험 하나가 쓰는 도구. 동기 저장소는 스레드에서 불러 비동기와 같은 시험을 쓴다."""

    make: MakeKeys
    names: tuple[str, str]
    audit_count: Callable[[], Any] | None = None
    made: list[Keys] = field(default_factory=list)

    def open(self, encryption_key: str | None, environment: Mapping[str, str] = {}) -> Keys:  # noqa: B006
        keys = self.make(encryption_key, environment)
        self.made.append(keys)
        return keys

    async def call(self, function: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        if inspect.iscoroutinefunction(function):
            return await function(*args, **kwargs)
        return await asyncio.to_thread(function, *args, **kwargs)

    async def execute(self, keys: Keys, statement: Any) -> list[Any]:
        def work(conn: Any) -> list[Any]:
            result = conn.execute(statement)
            return list(result) if result.returns_rows else []

        if isinstance(keys, AsyncProviderKeys):
            async with keys.engine.begin() as conn:
                return await conn.run_sync(work)

        def run() -> list[Any]:
            with keys.engine.begin() as conn:
                return work(conn)

        return await asyncio.to_thread(run)

    async def audits(self) -> int:
        assert self.audit_count is not None
        return int(await self.call(self.audit_count))

    async def reset(self) -> None:
        keys = self.open(None)
        for name in self.names:
            await self.call(keys.clear_stored, name, actor="contract")

    async def close(self) -> None:
        for keys in self.made:
            await self.call(keys.engine.dispose)


async def _raises(kind: type[Exception], call: Awaitable[Any]) -> Any:
    try:
        await call
    except kind as exc:
        return exc
    raise AssertionError(f"{kind.__name__}가 나야 합니다")


async def _status(t: ProviderKeyContract, keys: Keys, name: str) -> Any:
    return next(item for item in await t.call(keys.statuses) if item.key.name == name)


async def saved_value_wins_in_every_process(t: ProviderKeyContract) -> None:
    key, (name, other) = SecretCipher.generate_key(), t.names
    writer = t.open(key, {name: ENV, other: ENV})
    assert await t.call(writer.get, name) == ENV
    result = await t.call(writer.save, {name: f"  {FIRST} "}, actor="admin")
    item = next(item for item in result if item.key.name == name)
    assert (item.source, item.status.configured, item.status.hint) == ("db", True, FIRST[-4:])
    assert item.updated_by == "admin" and item.updated_at.tzinfo is not None
    # 저장한 프로세스는 다시 읽지 않고 바로 쓴다.
    assert writer.peek(name) == FIRST
    reader = t.open(key, {name: ENV, other: ENV})
    assert await t.call(reader.get, name) == FIRST
    assert await t.call(reader.get, other) == ENV


async def blank_keeps_and_null_clears(t: ProviderKeyContract) -> None:
    name, other = t.names
    keys = t.open(SecretCipher.generate_key(), {name: ENV})
    await t.call(keys.save, {name: FIRST, other: SECOND}, actor="admin")
    await t.call(keys.save, {name: "  "}, actor="admin")
    assert (keys.peek(name), keys.peek(other)) == (FIRST, SECOND)
    await t.call(keys.save, {name: None, other: None}, actor="admin")
    assert (keys.peek(name), keys.peek(other)) == (ENV, None)
    assert (keys.state(name), keys.state(other)) == ("available", "unset")
    assert (await _status(t, keys, name)).source == "env"
    assert (await _status(t, keys, other)).source == "none"


async def wrong_requests_write_nothing(t: ProviderKeyContract) -> None:
    name, other = t.names
    keys = t.open(SecretCipher.generate_key())
    for values in (
        {name: FIRST, "fake_unknown_name": SECOND},
        {name: FIRST, other: "short"},
        {name: FIRST, other: "fake key with spaces"},
        {name: FIRST, other: "x" * 1025},
        {name: FIRST, other: 12345678},
    ):
        exc = await _raises(
            InvalidProviderKeyUpdate, t.call(keys.save, values, actor="admin")
        )
        assert "fake" not in str(exc) and FIRST not in repr(exc)
    assert (await _status(t, keys, name)).source == "none"


async def missing_encryption_key_blocks_only_stored_keys(t: ProviderKeyContract) -> None:
    name, other = t.names
    await t.call(t.open(SecretCipher.generate_key()).save, {name: FIRST}, actor="admin")
    keys = t.open(None, {name: ENV, other: ENV})
    await _raises(SecretKeyMissing, t.call(keys.save, {other: SECOND, name: None}, actor="admin"))
    exc = await _raises(ProviderKeyUnavailable, t.call(keys.get, name))
    assert (exc.name, exc.code) == (name, SECRET_KEY_MISSING)
    assert keys.state(name) == "unreadable" and not keys.writable
    assert await t.call(keys.get, other) == ENV
    item = await _status(t, keys, name)
    assert (item.source, item.status.error, item.status.hint) == (
        "db", SECRET_KEY_MISSING, FIRST[-4:]
    )
    # 지우기는 암호화 키가 없어도 된다. 풀 수 없게 된 값을 없애는 길이다.
    await t.call(keys.save, {name: None}, actor="admin")
    assert await t.call(keys.get, name) == ENV


async def wrong_encryption_key_never_falls_back(t: ProviderKeyContract) -> None:
    name, other = t.names
    await t.call(t.open(SecretCipher.generate_key()).save, {name: FIRST}, actor="admin")
    keys = t.open(SecretCipher.generate_key(), {name: ENV, other: ENV})
    exc = await _raises(ProviderKeyUnavailable, t.call(keys.get, name))
    assert exc.code == SECRET_DECRYPT_FAILED and keys.blocked() == {name: SECRET_DECRYPT_FAILED}
    assert await t.call(keys.get, other) == ENV
    # 화면에서 새 값을 넣으면 다시 쓸 수 있다.
    await t.call(keys.save, {name: SECOND}, actor="admin")
    assert keys.peek(name) == SECOND


async def rotation_moves_every_value_to_the_first_key(t: ProviderKeyContract) -> None:
    old, new = SecretCipher.generate_key(), SecretCipher.generate_key()
    name, other = t.names
    await t.call(t.open(old).save, {name: FIRST, other: SECOND}, actor="admin")
    keys = t.open(f"{new},{old}")
    before = await _status(t, keys, name)
    assert set(await t.call(keys.pending_rotation)) == set(t.names)
    assert set(await t.call(keys.rotate, actor="rotate")) == set(t.names)
    assert await t.call(keys.pending_rotation) == ()
    assert await t.call(keys.rotate, actor="rotate") == ()
    after = await _status(t, keys, name)
    assert (after.updated_at, after.updated_by) == (before.updated_at, before.updated_by)
    only_new = t.open(new)
    assert await t.call(only_new.get, name) == FIRST
    assert await t.call(only_new.get, other) == SECOND


async def rotation_is_all_or_nothing(t: ProviderKeyContract) -> None:
    old, new = SecretCipher.generate_key(), SecretCipher.generate_key()
    name, other = t.names
    await t.call(t.open(old).save, {name: FIRST}, actor="admin")
    await t.call(t.open(SecretCipher.generate_key()).save, {other: SECOND}, actor="admin")
    keys = t.open(f"{new},{old}")
    exc = await _raises(ProviderKeyRotationError, t.call(keys.rotate, actor="rotate"))
    assert exc.names == (other,)
    assert await t.call(t.open(old).get, name) == FIRST


async def concurrent_writers_never_mix_values(t: ProviderKeyContract) -> None:
    old, new = SecretCipher.generate_key(), SecretCipher.generate_key()
    name, other = t.names
    writers = [t.open(f"{new},{old}") for _ in range(4)]
    pairs = {f"fake-writer-{index}-{name}": f"fake-writer-{index}-{other}" for index in range(4)}
    # 빈 표에 한꺼번에 처음 저장해도 뒤에 온 요청이 실패하지 않는다.
    await asyncio.gather(
        *(t.call(keys.save, {name: FIRST, other: SECOND}, actor="admin") for keys in writers)
    )
    await t.call(t.open(old).save, {name: FIRST, other: SECOND}, actor="admin")
    await asyncio.gather(
        *(
            t.call(keys.save, {name: first, other: second}, actor="admin")
            for keys, (first, second) in zip(writers, pairs.items(), strict=True)
        ),
        *(t.call(keys.rotate, actor="rotate") for keys in writers[:2]),
    )
    # 두 이름을 한 요청으로 저장했으므로 둘 다 같은 요청의 값이어야 한다.
    reader = t.open(new)
    assert pairs[await t.call(reader.get, name)] == await t.call(reader.get, other)
    assert await t.call(reader.pending_rotation) == ()


async def failed_audit_cancels_the_change(t: ProviderKeyContract) -> None:
    class AuditFailed(Exception):
        pass

    name, other = t.names
    keys = t.open(SecretCipher.generate_key())
    await t.call(keys.save, {name: FIRST}, actor="admin")
    before = await t.audits() if t.audit_count else 0
    audit: Any = keys._audit
    seen: list[Any] = []

    async def fail_async(conn: Any, changes: Any) -> None:
        if audit is not None:
            await audit(conn, changes)
        seen.extend(changes)
        raise AuditFailed

    def fail_sync(conn: Any, changes: Any) -> None:
        if audit is not None:
            audit(conn, changes)
        seen.extend(changes)
        raise AuditFailed

    keys._audit = fail_async if isinstance(keys, AsyncProviderKeys) else fail_sync
    await _raises(
        AuditFailed, t.call(keys.save, {name: SECOND, other: SECOND}, actor="admin")
    )
    assert {(change.name, change.action, change.actor) for change in seen} == {
        (name, "set", "admin"), (other, "set", "admin"),
    }
    assert FIRST not in repr(seen) and SECOND not in repr(seen)
    keys._audit = audit
    assert await t.call(keys.get, name) == FIRST and await t.call(keys.get, other) is None
    if t.audit_count:
        assert await t.audits() == before
        await t.call(keys.save, {name: SECOND}, actor="admin")
        assert await t.audits() > before


async def other_processes_follow_within_the_limit(t: ProviderKeyContract) -> None:
    key, (name, _other) = SecretCipher.generate_key(), t.names
    writer, reader = t.open(key), t.open(key)
    now = 1000.0
    reader._clock = lambda: now
    reader._due_at = now
    await t.call(writer.save, {name: FIRST}, actor="admin")
    assert await t.call(reader.get, name) == FIRST
    await t.call(writer.save, {name: SECOND}, actor="admin")
    # 30초 중 마지막 5초는 다음 DB 조회에 남긴다.
    now += REFRESH_SECONDS - 5 - 0.1
    assert await t.call(reader.get, name) == FIRST
    now += 0.1
    assert await t.call(reader.get, name) == SECOND
    # 바뀌기 전의 키를 쥔 client가 있을 수 있어 둘 다 가린다.
    assert {FIRST, SECOND} <= set(reader.secret_values())


async def database_outage_blocks_first_and_keeps_last(t: ProviderKeyContract) -> None:
    key, (name, other) = SecretCipher.generate_key(), t.names
    await t.call(t.open(key).save, {name: FIRST}, actor="admin")
    keys = t.open(key, {name: ENV, other: ENV})

    async def broken_async() -> Any:
        raise OSError(FIRST)

    def broken_sync() -> Any:
        raise OSError(FIRST)

    read: Any = keys._read
    broken: Any = broken_async if isinstance(keys, AsyncProviderKeys) else broken_sync
    keys._read = broken
    for blocked in t.names:
        exc = await _raises(ProviderKeyUnavailable, t.call(keys.get, blocked))
        assert exc.code == PROVIDER_KEYS_NOT_LOADED and keys.state(blocked) == "not_loaded"
    failure = await _raises(ProviderKeyStoreError, t.call(keys.statuses))
    assert FIRST not in "".join(traceback.format_exception(failure))
    keys._read = read
    await t.call(keys.refresh, force=True)
    assert (keys.peek(name), keys.peek(other)) == (FIRST, ENV)
    keys._read = broken
    await t.call(keys.refresh, force=True)
    assert keys.read_failed and await t.call(keys.get, name) == FIRST


async def values_never_leak(t: ProviderKeyContract) -> None:
    records: list[str] = []

    class Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record.getMessage())

    name, other = t.names
    key = SecretCipher.generate_key()
    root, handler = logging.getLogger(), Capture(level=logging.DEBUG)
    level = root.level
    root.addHandler(handler)
    root.setLevel(logging.DEBUG)
    try:
        keys = t.open(key, {other: ENV})
        statuses = await t.call(keys.save, {name: FIRST}, actor="admin")
        body = provider_key_settings(keys, statuses).model_dump_json()
        token = (await t.execute(
            keys, select(keys._table.c.ciphertext).where(keys._table.c.key == name)
        ))[0][0]
        errors: list[Exception] = []
        for call in (
            t.call(keys.save, {name: f"{SECOND} {SECOND}"}, actor="admin"),
            t.call(t.open(SecretCipher.generate_key()).get, name),
            t.call(t.open(None).save, {name: SECOND}, actor="admin"),
        ):
            errors.append(await _raises(Exception, call))
        for payload in (
            {"provider_keys": {name: SECOND, other: {"nested": SECOND}}},
            {"provider_key": {name: SECOND}}, [SECOND], SECOND,
            {"provider_keys": {SECOND: 1}},
        ):
            try:
                ProviderKeyUpdate.model_validate(payload)
            except ValidationError as exc:
                errors.append(exc)
                records.append(str(exc.errors()))
            else:
                raise AssertionError("틀린 요청은 거절해야 합니다")
        good = ProviderKeyUpdate.model_validate({"provider_keys": {name: SECOND}})
    finally:
        root.removeHandler(handler)
        root.setLevel(level)
    texts = [
        body, repr(statuses), repr(keys), repr(keys._now), repr(good), *records,
        *("".join(traceback.format_exception(exc)) for exc in errors),
    ]
    # 이 파일의 소스 줄이 traceback에 실려도 값 자체가 아니라 이름만 나온다.
    for text in texts:
        for secret in (FIRST, SECOND, ENV, key, token):
            assert secret not in text


async def older_ciphertext_still_opens(t: ProviderKeyContract) -> None:
    name, _other = t.names
    keys = t.open(LEGACY_KEY, {name: ENV})
    await t.execute(keys, insert(keys._table).values(
        key=name, ciphertext=LEGACY_SEALED, hint=LEGACY_PLAIN[-4:], updated_at=datetime.now(UTC),
        updated_by="admin",
    ))
    assert await t.call(keys.get, name) == LEGACY_PLAIN
    new = SecretCipher.generate_key()
    await t.call(t.open(f"{new},{LEGACY_KEY}").rotate, actor="rotate")
    assert await t.call(t.open(new).get, name) == LEGACY_PLAIN


async def database_rejects_plain_text(t: ProviderKeyContract) -> None:
    name, _other = t.names
    keys = t.open(SecretCipher.generate_key())
    await t.call(keys.save, {name: FIRST}, actor="admin")
    table = keys._table
    await _raises(Exception, t.execute(
        keys, update(table).where(table.c.key == name).values(ciphertext=SECOND)
    ))
    assert await t.call(keys.get, name) == FIRST


#: 앱이 모두 돌릴 시험. 이름이 곧 규칙이다.
PROVIDER_KEY_CASES: Final[tuple[Callable[[ProviderKeyContract], Awaitable[None]], ...]] = (
    saved_value_wins_in_every_process,
    blank_keeps_and_null_clears,
    wrong_requests_write_nothing,
    missing_encryption_key_blocks_only_stored_keys,
    wrong_encryption_key_never_falls_back,
    rotation_moves_every_value_to_the_first_key,
    rotation_is_all_or_nothing,
    concurrent_writers_never_mix_values,
    failed_audit_cancels_the_change,
    other_processes_follow_within_the_limit,
    database_outage_blocks_first_and_keeps_last,
    values_never_leak,
    older_ciphertext_still_opens,
    database_rejects_plain_text,
)


def run_provider_key_case(
    case: Callable[[ProviderKeyContract], Awaitable[None]], make: MakeKeys, *,
    names: tuple[str, str], audit_count: Callable[[], Any] | None = None,
) -> None:
    """시험 하나를 새 이벤트 루프에서 돌린다. 앞뒤로 ``names``의 두 행을 지운다."""

    async def run() -> None:
        t = ProviderKeyContract(make, names, audit_count)
        try:
            await t.reset()
            try:
                await case(t)
            finally:
                await t.reset()
        finally:
            await t.close()

    asyncio.run(run())
