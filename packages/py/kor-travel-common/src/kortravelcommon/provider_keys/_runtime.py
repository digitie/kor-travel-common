# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
# Origin: kor-travel-forest@a66dff2a0ac5b7657015092ca15aa02a1b035d6c backend/app/services/runtime_settings.py
# Derived-From: _State, apply_overrides, refresh, fail_closed, secret_values, provider_key_statuses
# Modified: 2026-12-23 — 앱의 설정 객체를 고치지 않고 이름으로 값을 준다. 동기·비동기 두 벌과
#   엔진이 소유하는 트랜잭션, 읽기를 시작한 때부터 세는 30초로 바꿨다.
"""프로세스마다 하나 두는 외부 API 키 저장소. 규칙은 :mod:`._rules`가 갖는다."""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from collections.abc import Awaitable, Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC
from typing import TYPE_CHECKING, Any, Final, Literal

from sqlalchemy import Table
from sqlalchemy.engine import Connection, Engine

from ..secrets import SecretCipher, SecretKeyMissing
from ..settings import SecretStatus
from . import _rules
from ._rules import (
    PROVIDER_KEYS_NOT_LOADED,
    Environment,
    ProviderKey,
    ProviderKeyChange,
    ProviderKeyStatus,
    ProviderKeyUnavailable,
    StoredKey,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

_LOG = logging.getLogger("kortravelcommon.provider_keys")

#: 다른 프로세스에 바뀐 키를 전파하는 목표 시간(초). 지난 읽기 시작부터 센다.
REFRESH_SECONDS: Final = 30.0
#: 비동기 읽기와 쓰기의 제한 시간(초). 동기 읽기에는 합산 제한을 강제하지 않는다.
READ_TIMEOUT_SECONDS: Final = 5.0
WRITE_TIMEOUT_SECONDS: Final = 10.0
#: 동기 읽기에서는 풀 대기와 연결 수립을 포함한 갱신 전체에 5초를 남긴다.
_CACHE_SECONDS: Final = REFRESH_SECONDS - READ_TIMEOUT_SECONDS
#: 읽지 못했을 때 다시 읽기까지의 간격(초).
RETRY_SECONDS: Final = 5.0
#: ``watch``가 읽는 간격(초). 읽는 시간을 더해도 ``REFRESH_SECONDS``를 넘지 않는다.
WATCH_SECONDS: Final = 20.0

KeyState = Literal["available", "unset", "not_loaded", "unreadable"]
Changed = frozenset[str]
SyncAudit = Callable[[Connection, tuple[ProviderKeyChange, ...]], None]
AsyncAudit = Callable[["AsyncConnection", tuple[ProviderKeyChange, ...]], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class _Snapshot:
    """한 번 읽은 결과. 통째로 바꿔 끼우므로 읽는 쪽은 잠그지 않는다."""

    values: Mapping[str, str] = field(repr=False)
    blocked: Mapping[str, str]
    rows: Mapping[str, StoredKey] = field(default_factory=dict, repr=False)


class _Keys:
    """동기·비동기가 함께 쓰는 상태. DB는 건드리지 않는다."""

    def __init__(
        self, table: Table, keys: Iterable[ProviderKey], *, environment: Environment,
        cipher: SecretCipher | None, key_env: str | None,
        on_change: Callable[[Changed], None] | None, clock: Callable[[], float],
    ) -> None:
        self._table = table
        specs = tuple(keys)
        self._keys = {key.name: key for key in specs}
        if len(self._keys) != len(specs):
            raise ValueError("키 이름이 겹칩니다")
        self._cipher = cipher
        self._key_env = key_env
        self._on_change = on_change
        self._clock = clock
        # 환경 설정은 한 번만 읽는다. 옮기는 동안 Settings를 고쳐도 원래 값이 남는다.
        found = {name: _rules.plain(environment(name)) for name in self._keys}
        self._env = {name: value for name, value in found.items() if value}
        self._seen = frozenset(self._env.values())
        self._due_at = clock()
        self._read_failed = False
        self._bound: list[tuple[Any, frozenset[str]]] = []
        # 저장한 값이 있는지 아직 모르므로 모두 막아 둔다.
        self._now = _Snapshot({}, dict.fromkeys(self._keys, PROVIDER_KEYS_NOT_LOADED))

    def __repr__(self) -> str:
        return f"{type(self).__name__}(keys={len(self._keys)}, loaded={self.loaded})"

    def __reduce__(self) -> Any:
        raise TypeError("외부 API 키 저장소는 직렬화할 수 없습니다(값 보호)")

    # ── 메모리에 있는 값(DB를 읽지 않는다) ─────────────────────────────────

    @property
    def keys(self) -> tuple[ProviderKey, ...]:
        """화면 순서의 허용 목록."""
        return tuple(self._keys.values())

    @property
    def writable(self) -> bool:
        """암호화 키가 있어 새 값을 저장할 수 있는가. 지우기는 없어도 된다."""
        return self._cipher is not None

    @property
    def loaded(self) -> bool:
        """DB를 한 번이라도 읽었는가."""
        return PROVIDER_KEYS_NOT_LOADED not in self._now.blocked.values()

    @property
    def read_failed(self) -> bool:
        """마지막 읽기가 실패했는가. 아직 읽어 보지 않았으면 거짓이다."""
        return self._read_failed

    def peek(self, name: str) -> str | None:
        """마지막으로 읽은 실효 값. 설정이 없으면 ``None``, 쓸 수 없으면 ``ProviderKeyUnavailable``.

        다시 읽지 않는다. 비동기 앱의 동기 코드가 쓴다. 30초를 지키려면 ``watch``를 함께 띄운다.
        """
        now = self._now
        if name not in self._keys:
            raise KeyError("허용 목록에 없는 키 이름입니다")
        code = now.blocked.get(name)
        if code is not None:
            raise ProviderKeyUnavailable(name, code)
        return now.values.get(name)

    def state(self, name: str) -> KeyState:
        """값 있음, 설정 없음, 아직 읽지 못함, 풀 수 없음 가운데 하나."""
        try:
            return "unset" if self.peek(name) is None else "available"
        except ProviderKeyUnavailable as exc:
            return "not_loaded" if exc.code == PROVIDER_KEYS_NOT_LOADED else "unreadable"

    def blocked(self) -> dict[str, str]:
        """쓸 수 없는 키 이름과 까닭. 표본 자료로 대신하면 안 되는 키를 가릴 때 쓴다."""
        return dict(self._now.blocked)

    def secret_values(self) -> tuple[str, ...]:
        """로그 가림 목록에 더할 값: 지금 값과 이 프로세스가 전에 읽은 값.

        바뀌기 전의 키를 쥔 client가 남아 있을 수 있어 옛 값도 계속 준다. ``on_change``에서 다시
        불러 가림 목록을 갱신한다.
        """
        return tuple(sorted(self._seen))

    def bind_settings(self, settings: Any, *, secret_fields: Iterable[str] = ()) -> None:
        """**옮기는 동안만** 쓴다. 같은 이름의 ``settings`` 필드에 실효 값을 넣어 준다.

        쓸 수 없는 키는 ``None``으로 비운다. 부르는 즉시 한 번 넣으므로 아직 읽지 못했으면 모두
        비워진다. ``secret_fields``의 필드에는 ``SecretStr``로 넣는다.
        """
        self._bound.append((settings, frozenset(secret_fields)))
        self._push(self._bound[-1:])

    def _push(self, targets: list[tuple[Any, frozenset[str]]]) -> None:
        for settings, secret_fields in targets:
            for name in self._keys:
                value: Any = self._now.values.get(name)
                if value is not None and name in secret_fields:
                    from pydantic import SecretStr

                    value = SecretStr(value)
                setattr(settings, name, value)

    # ── 읽은 결과 적용 ──────────────────────────────────────────────────────

    def _due(self) -> bool:
        return self._clock() >= self._due_at

    def _apply(self, rows: Mapping[str, StoredKey], started: float) -> Changed:
        values = dict(self._env)
        blocked: dict[str, str] = {}
        for name in self._keys:
            row = rows.get(name)
            if row is None:
                continue
            value, code = _rules.unseal(row.ciphertext, self._cipher)
            values.pop(name, None)
            if value is not None:
                values[name] = value
            elif code is not None:
                blocked[name] = code
        before, self._now = self._now, _Snapshot(values, blocked, rows)
        self._seen |= set(values.values())
        self._due_at = started + _CACHE_SECONDS
        self._read_failed = False
        if blocked and blocked != before.blocked:
            _LOG.warning(
                "provider_key_unreadable %s",
                " ".join(f"{name}={code}" for name, code in sorted(blocked.items())),
            )
        self._push(self._bound)
        return frozenset(
            name for name in self._keys
            if (before.values.get(name), before.blocked.get(name))
            != (values.get(name), blocked.get(name))
        )

    def _failed(self, exc: Exception) -> None:
        # 예외 원문에는 접속 정보가 있을 수 있어 종류만 남긴다. 마지막 값은 그대로 둔다.
        _LOG.warning("provider_key_refresh_failed error=%s", type(exc).__name__)
        self._read_failed = True
        self._due_at = self._clock() + RETRY_SECONDS

    def _notify(self, changed: Changed) -> None:
        if not changed or self._on_change is None:
            return
        try:
            self._on_change(changed)
        except Exception as exc:  # 앱의 알림 처리가 키 읽기를 막지 않게 한다.
            _LOG.error("provider_key_on_change_failed error=%s", type(exc).__name__)

    def _statuses(self) -> tuple[ProviderKeyStatus, ...]:
        now = self._now
        return tuple(self._status(key, now) for key in self._keys.values())

    def _status(self, key: ProviderKey, now: _Snapshot) -> ProviderKeyStatus:
        row = now.rows.get(key.name)
        if row is None:
            env = self._env.get(key.name)
            return ProviderKeyStatus(key, "env" if env else "none", SecretStatus.from_value(env))
        # 손으로 고친 행의 힌트에 원문이 있을 수 있어 네 자를 넘으면 버린다.
        hint = row.hint if row.hint and len(row.hint) <= 4 else None
        code: Any = now.blocked.get(key.name)
        status = SecretStatus.unreadable(code, hint=hint) if code else SecretStatus(True, hint)
        at = row.updated_at if row.updated_at.tzinfo else row.updated_at.replace(tzinfo=UTC)
        return ProviderKeyStatus(key, "db", status, at, row.updated_by)

    def _require_cipher(self) -> SecretCipher:
        if self._cipher is None:
            raise SecretKeyMissing(self._key_env)
        return self._cipher


class ProviderKeys(_Keys):
    """동기 저장소(``Engine``). 여러 스레드가 함께 써도 된다.

    만들 때 DB를 읽지 않으므로 DB가 멈춰 있어도 앱은 뜬다. 30초 전파 목표를 지키려면 지난
    읽기 시작 25초 뒤부터 다음 ``get`` 호출까지의 지연, 잠금과 연결 풀 대기, 연결 수립, 조회,
    값 적용까지 합쳐 5초 이내여야 한다. 앱의 ``pool_timeout``과 ``connect_timeout``, PostgreSQL의
    ``statement_timeout``은 각각 해당 단계에만 적용된다. 동기 저장소는 합산 시간을 제한하지 않는다.

    ``audit``은 저장과 같은 트랜잭션에서 불리며, 예외가 나면 저장도 취소된다. 감사 기록을
    남기지 않는 앱만 ``None``을 넘긴다.
    """

    def __init__(
        self, engine: Engine, table: Table, keys: Iterable[ProviderKey], *,
        environment: Environment, cipher: SecretCipher | None, audit: SyncAudit | None,
        key_env: str | None = None, on_change: Callable[[Changed], None] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        super().__init__(table, keys, environment=environment, cipher=cipher, key_env=key_env,
                         on_change=on_change, clock=clock)
        self.engine = engine
        self._audit = audit
        self._lock = threading.Lock()

    def get(self, name: str) -> str | None:
        """외부 호출 직전에 쓸 값. 캐시 유효 시간이 지났으면 다시 읽는다. 결과는 :meth:`peek`과 같다."""
        self.refresh()
        return self.peek(name)

    def refresh(self, *, force: bool = False) -> Changed:
        """지난 읽기 시작 후 25초가 지났으면(또는 ``force``) 다시 읽고 바뀐 이름을 돌려준다.

        DB 오류는 던지지 않는다. 한 번 읽은 뒤에는 마지막 값을 쓰고, 처음이면 계속 막아 둔다.
        """
        if not force and not self._due():
            return frozenset()
        with self._lock:
            if not force and not self._due():
                return frozenset()
            started = self._clock()
            try:
                rows = self._read()
            except Exception as exc:
                self._failed(exc)
                return frozenset()
            changed = self._apply(rows, started)
        self._notify(changed)
        return changed

    def statuses(self) -> tuple[ProviderKeyStatus, ...]:
        """관리 화면의 상태. DB를 바로 읽는다. 읽지 못하면 ``ProviderKeyStoreError``다."""
        with self._lock:
            started = self._clock()
            rows = self._guard(self._read)
            changed = self._apply(rows, started)
            result = self._statuses()
        self._notify(changed)
        return result

    def save(
        self, values: Mapping[str, object], *, actor: str | None
    ) -> tuple[ProviderKeyStatus, ...]:
        """이름별 값을 저장한다. 빈 값은 그대로 두고 ``None``은 지운다. 이 프로세스는 바로 쓴다."""
        changes = _rules.parse_changes(values, self._keys)
        sealed = _rules.seal(changes.writes, self._cipher, self._key_env, actor)
        if not sealed and not changes.clears:
            return self.statuses()
        self._write(
            lambda conn: _rules.write_rows(conn, self._table, sealed, changes.clears, actor)
        )
        return self._statuses()

    def clear_stored(self, name: str, *, actor: str | None) -> bool:
        """저장한 행 하나를 지운다. 허용 목록에서 빠진 이름도 된다(교체 명령용)."""
        return bool(self._write(
            lambda conn: _rules.write_rows(conn, self._table, (), (name,), actor)
        ))

    def rotate(self, *, actor: str | None) -> tuple[str, ...]:
        """저장한 값을 모두 첫 암호화 키로 다시 암호화하고 바꾼 이름을 돌려준다."""
        cipher = self._require_cipher()
        done = self._write(lambda conn: _rules.rotate_rows(conn, self._table, cipher, actor))
        return tuple(change.name for change in done)

    def pending_rotation(self) -> tuple[str, ...]:
        """첫 암호화 키만으로 풀리지 않는 이름. 비어 있어야 옛 키를 지울 수 있다."""
        cipher = self._require_cipher()

        def work() -> tuple[str, ...]:
            with self.engine.connect() as conn:
                return _rules.pending_rotation(conn, self._table, cipher)

        return self._guard(work)

    def _read(self) -> dict[str, StoredKey]:
        with self.engine.connect() as conn:
            return _rules.read_rows(conn, self._table)

    def _write(
        self, change: Callable[[Connection], tuple[ProviderKeyChange, ...]]
    ) -> tuple[ProviderKeyChange, ...]:
        def work() -> tuple[tuple[ProviderKeyChange, ...], dict[str, StoredKey]]:
            with self.engine.begin() as conn:
                changes = change(conn)
                if changes and self._audit is not None:
                    self._audit(conn, changes)
                return changes, _rules.read_rows(conn, self._table)

        with self._lock:
            started = self._clock()
            try:
                changes, rows = self._guard(work)
            except BaseException:
                # commit이 됐는지 모를 수 있다. 다음에 쓸 때 다시 읽는다.
                self._due_at = started
                raise
            changed = self._apply(rows, started)
        self._notify(changed)
        return changes

    @staticmethod
    def _guard[T](work: Callable[[], T]) -> T:
        try:
            return work()
        except Exception as exc:
            failure = _rules.store_error(exc)
            if failure is None:
                raise
        raise failure


class AsyncProviderKeys(_Keys):
    """비동기 저장소(``AsyncEngine``). 이벤트 루프 하나에서 쓴다. 규칙은 ``ProviderKeys``와 같다."""

    def __init__(
        self, engine: AsyncEngine, table: Table, keys: Iterable[ProviderKey], *,
        environment: Environment, cipher: SecretCipher | None, audit: AsyncAudit | None,
        key_env: str | None = None, on_change: Callable[[Changed], None] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        super().__init__(table, keys, environment=environment, cipher=cipher, key_env=key_env,
                         on_change=on_change, clock=clock)
        self.engine = engine
        self._audit = audit
        self._lock = asyncio.Lock()

    async def get(self, name: str) -> str | None:
        """외부 호출 직전에 쓸 값. 캐시 유효 시간이 지났으면 다시 읽는다. 결과는 :meth:`peek`과 같다."""
        await self.refresh()
        return self.peek(name)

    async def refresh(self, *, force: bool = False) -> Changed:
        """``ProviderKeys.refresh``와 같다."""
        if not force and not self._due():
            return frozenset()
        async with self._lock:
            if not force and not self._due():
                return frozenset()
            started = self._clock()
            try:
                rows = await self._read()
            except Exception as exc:
                self._failed(exc)
                return frozenset()
            changed = self._apply(rows, started)
        self._notify(changed)
        return changed

    async def watch(self) -> None:
        """앱이 떠 있는 동안 계속 읽는다. task로 띄우고 앱을 끝낼 때 취소한다."""
        while True:
            await self.refresh(force=True)
            await asyncio.sleep(RETRY_SECONDS if self.read_failed else WATCH_SECONDS)

    async def statuses(self) -> tuple[ProviderKeyStatus, ...]:
        """``ProviderKeys.statuses``와 같다."""
        async with self._lock:
            started = self._clock()
            rows = await self._guard(self._read)
            changed = self._apply(rows, started)
            result = self._statuses()
        self._notify(changed)
        return result

    async def save(
        self, values: Mapping[str, object], *, actor: str | None
    ) -> tuple[ProviderKeyStatus, ...]:
        """``ProviderKeys.save``와 같다."""
        changes = _rules.parse_changes(values, self._keys)
        sealed = _rules.seal(changes.writes, self._cipher, self._key_env, actor)
        if not sealed and not changes.clears:
            return await self.statuses()
        await self._write(
            lambda conn: _rules.write_rows(conn, self._table, sealed, changes.clears, actor)
        )
        return self._statuses()

    async def clear_stored(self, name: str, *, actor: str | None) -> bool:
        """``ProviderKeys.clear_stored``와 같다."""
        return bool(await self._write(
            lambda conn: _rules.write_rows(conn, self._table, (), (name,), actor)
        ))

    async def rotate(self, *, actor: str | None) -> tuple[str, ...]:
        """``ProviderKeys.rotate``와 같다."""
        cipher = self._require_cipher()
        done = await self._write(
            lambda conn: _rules.rotate_rows(conn, self._table, cipher, actor)
        )
        return tuple(change.name for change in done)

    async def pending_rotation(self) -> tuple[str, ...]:
        """``ProviderKeys.pending_rotation``과 같다."""
        cipher = self._require_cipher()

        async def work() -> tuple[str, ...]:
            async with asyncio.timeout(READ_TIMEOUT_SECONDS), self.engine.connect() as conn:
                return await conn.run_sync(_rules.pending_rotation, self._table, cipher)

        return await self._guard(work)

    async def _read(self) -> dict[str, StoredKey]:
        async with asyncio.timeout(READ_TIMEOUT_SECONDS), self.engine.connect() as conn:
            return await conn.run_sync(_rules.read_rows, self._table)

    async def _write(
        self, change: Callable[[Connection], tuple[ProviderKeyChange, ...]]
    ) -> tuple[ProviderKeyChange, ...]:
        async def work() -> tuple[tuple[ProviderKeyChange, ...], dict[str, StoredKey]]:
            async with asyncio.timeout(WRITE_TIMEOUT_SECONDS), self.engine.begin() as conn:
                changes = await conn.run_sync(change)
                if changes and self._audit is not None:
                    await self._audit(conn, changes)
                return changes, await conn.run_sync(_rules.read_rows, self._table)

        async with self._lock:
            started = self._clock()
            try:
                changes, rows = await self._guard(work)
            except BaseException:
                # 취소되거나 commit이 됐는지 모를 수 있다. 다음에 쓸 때 다시 읽는다.
                self._due_at = started
                raise
            changed = self._apply(rows, started)
        self._notify(changed)
        return changes

    @staticmethod
    async def _guard[T](work: Callable[[], Awaitable[T]]) -> T:
        try:
            return await work()
        except Exception as exc:
            failure = _rules.store_error(exc)
            if failure is None:
                raise
        raise failure
