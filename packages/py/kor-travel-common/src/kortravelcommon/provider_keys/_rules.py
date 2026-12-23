# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
# Origin: kor-travel-forest@a66dff2a0ac5b7657015092ca15aa02a1b035d6c backend/app/services/runtime_settings.py
# Derived-From: normalize_update, update_provider_keys, rotate_provider_keys, load_overrides
# Modified: 2026-12-23 — 앱의 설정 모델과 표 모델을 걷어내고, 동기·비동기가 함께 쓰는 SQL 함수와
#   표 단위 쓰기 잠금, 값이 없는 오류 종류로 바꿨다.
"""외부 API 키 저장의 규칙과 SQL. 동기 연결(``Connection``)만 받는다.

비동기 쪽은 ``AsyncConnection.run_sync``로 같은 함수를 부른다. 여기 있는 함수는 commit하지 않는다.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Final, Literal

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    MetaData,
    String,
    Table,
    Text,
    delete,
    insert,
    select,
    text,
    update,
)
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.sql.elements import conv

from ..secrets import (
    SECRET_DECRYPT_FAILED,
    SECRET_KEY_MISSING,
    SecretCipher,
    SecretDecryptError,
    SecretKeyMissing,
)
from ..settings import SecretStatus

#: 아직 DB를 한 번도 읽지 못했다는 코드. 저장한 값이 있는지 모르므로 환경 설정으로 대신하지 않는다.
PROVIDER_KEYS_NOT_LOADED: Final = "PROVIDER_KEYS_NOT_LOADED"
INVALID_PROVIDER_KEY: Final = "INVALID_PROVIDER_KEY"
PROVIDER_KEYS_UNAVAILABLE: Final = "PROVIDER_KEYS_UNAVAILABLE"
PROVIDER_KEYS_BUSY: Final = "PROVIDER_KEYS_BUSY"

KeySource = Literal["db", "env", "none"]
KeyAction = Literal["set", "clear", "rotate"]

_NAME = re.compile(r"[a-z][a-z0-9_-]{0,63}")
#: 저장할 수 있는 값. 공백과 제어 문자가 없는 ASCII 8~1024자다.
_VALUE = re.compile(r"[!-~]{8,1024}")
_STATEMENT_TIMEOUT_MS: Final = 5_000
_LOCK_NOT_AVAILABLE: Final = "55P03"


@dataclass(frozen=True, slots=True)
class ProviderKey:
    """관리 화면에서 바꿀 수 있는 키 하나.

    ``env_visible=False``는 이 프로세스가 그 환경 변수를 볼 수 없다는 뜻이다(수집 서버만 쓰는 키를
    API가 보일 때). 저장한 값이 없으면 화면은 "키가 없다"가 아니라 "저장하지 않았다"고 말해야 한다.
    """

    name: str
    label: str
    env_var: str
    env_visible: bool = True

    def __post_init__(self) -> None:
        if _NAME.fullmatch(self.name) is None:
            raise ValueError("키 이름은 소문자로 시작하는 소문자·숫자·_·- 64자 이하여야 합니다")


@dataclass(frozen=True, slots=True)
class ProviderKeyChange:
    """바뀐 키 하나. 감사 기록 함수에 넘기는 전부다(값·암호문·힌트는 없다)."""

    name: str
    action: KeyAction
    actor: str | None


@dataclass(frozen=True, slots=True)
class ProviderKeyStatus:
    """관리 화면이 보는 상태. 값과 암호문은 담지 않는다."""

    key: ProviderKey
    source: KeySource
    status: SecretStatus
    updated_at: datetime | None = None
    updated_by: str | None = None


class ProviderKeyError(RuntimeError):
    """이 모듈 오류의 기반. 문구에 값·암호문·모르는 이름·접속 정보를 싣지 않는다.

    ``code``와 ``status``는 앱의 오류 봉투에 그대로 옮긴다.
    """

    code: str = PROVIDER_KEYS_UNAVAILABLE
    status: int = 503
    retry_after: int | None = None


class ProviderKeyUnavailable(ProviderKeyError):
    """그 키를 지금 쓸 수 없다. 환경 설정이나 표본 자료로 대신하지 말고 그 작업만 멈춘다."""

    def __init__(self, name: str, code: str) -> None:
        self.name = name
        self.code = code
        reason = (
            "저장한 키를 아직 읽지 못했습니다"
            if code == PROVIDER_KEYS_NOT_LOADED
            else "저장한 키를 풀 수 없습니다"
        )
        super().__init__(f"{name}: {reason}({code}). 환경 설정의 값으로 대신하지 않습니다")

    def __reduce__(self) -> Any:
        return (type(self), (self.name, self.code))


class InvalidProviderKeyUpdate(ProviderKeyError):
    """허용하지 않는 이름이거나 값의 형식이 틀렸다. 문구를 화면에 그대로 보여도 된다."""

    code = INVALID_PROVIDER_KEY
    status = 422


class ProviderKeyStoreError(ProviderKeyError):
    """DB에서 읽거나 쓰지 못했다. 원문에는 암호문과 접속 정보가 있을 수 있어 종류만 담는다."""

    retry_after = 5

    def __init__(self, error: str, sqlstate: str | None = None) -> None:
        self.error = error
        self.sqlstate = sqlstate
        if sqlstate == _LOCK_NOT_AVAILABLE:
            self.code = PROVIDER_KEYS_BUSY
            message = "다른 요청이 키를 바꾸는 중입니다. 잠시 뒤 다시 시도하세요"
        else:
            message = f"키 저장소에 접근하지 못했습니다({error}, sqlstate={sqlstate})"
        super().__init__(message)

    def __reduce__(self) -> Any:
        return (type(self), (self.error, self.sqlstate))


class ProviderKeyRotationError(ProviderKeyError):
    """어느 암호화 키로도 풀리지 않는 값이 있어 아무것도 바꾸지 않았다."""

    code = SECRET_DECRYPT_FAILED

    def __init__(self, names: Iterable[str]) -> None:
        self.names = tuple(names)
        super().__init__(
            f"풀리지 않는 키가 {len(self.names)}개 있어 아무것도 바꾸지 않았습니다: "
            + ", ".join(self.names)
        )

    def __reduce__(self) -> Any:
        return (type(self), (self.names,))


def provider_key_table(
    metadata: MetaData, *, name: str = "runtime_settings", schema: str | None = None
) -> Table:
    """소비자 migration이 소유하는 표의 SQLAlchemy 선언. 열은 모든 앱이 같고 이름만 앱이 정한다.

    Fernet token은 늘 ``gAAAAA``로 시작한다. 평문이 들어오는 것을 DB의 CHECK로도 막는다.
    """
    existing = metadata.tables.get(f"{schema}.{name}" if schema else name)
    if existing is not None:
        if set(existing.columns.keys()) != set(_COLUMNS):
            raise ValueError(f"{name} 표의 열이 공용 선언과 다릅니다")
        return existing
    return Table(
        name,
        metadata,
        Column("key", String(64), primary_key=True),
        Column("ciphertext", Text, nullable=False),
        Column("hint", String(8), nullable=True),
        Column("updated_at", DateTime(timezone=True), nullable=False),
        Column("updated_by", String(200), nullable=True),
        # conv: 앱의 이름 규칙(naming_convention)이 접두를 한 번 더 붙이지 않게 한다.
        CheckConstraint("ciphertext LIKE 'gAAAAA%'", name=conv(f"ck_{name}_ciphertext")),
        schema=schema,
    )


_COLUMNS: Final = ("key", "ciphertext", "hint", "updated_at", "updated_by")


def plain(value: object) -> str | None:
    """``SecretStr``도 받는다. 앞뒤 공백을 떼고 빈 값은 ``None``이다."""
    reveal = getattr(value, "get_secret_value", None)
    raw = reveal() if callable(reveal) else value
    return raw.strip() or None if isinstance(raw, str) else None


@dataclass(frozen=True, slots=True)
class Changes:
    """검사를 마친 저장 요청. ``repr``에 값이 나오지 않는다."""

    writes: Mapping[str, str] = field(repr=False)
    clears: tuple[str, ...]


def parse_changes(values: Mapping[str, object], keys: Mapping[str, ProviderKey]) -> Changes:
    """이름별 값을 저장할 것과 지울 것으로 나눈다. 빈 값은 그대로 두고 ``None``은 지운다.

    하나라도 틀리면 아무것도 쓰지 않는다. 잘못 붙여 넣은 값이 되돌아가지 않도록 모르는 이름은
    문구에 싣지 않는다.
    """
    if not set(values) <= set(keys):
        raise InvalidProviderKeyUpdate("지원하지 않는 키 이름이 있습니다")
    writes: dict[str, str] = {}
    wrong: str | None = None
    for name, raw in values.items():
        value = plain(raw)
        text_like = isinstance(raw, str) or hasattr(raw, "get_secret_value")
        if value is None and (raw is None or text_like):
            continue
        if value is None or _VALUE.fullmatch(value) is None:
            wrong = keys[name].label
            break
        writes[name] = value
    if wrong is not None:
        # 지역 변수를 모으는 오류 보고기에 값이 실리지 않게 지운다.
        writes.clear()
        del raw, value, values
        raise InvalidProviderKeyUpdate(f"{wrong}: 공백 없는 영문·숫자·기호 8~1024자로 입력하세요")
    return Changes(writes, tuple(sorted(name for name, raw in values.items() if raw is None)))


@dataclass(frozen=True, slots=True)
class StoredKey:
    key: str
    ciphertext: str = field(repr=False)
    hint: str | None
    updated_at: datetime
    updated_by: str | None


def seal(
    writes: Mapping[str, str], cipher: SecretCipher | None, key_env: str | None, actor: str | None
) -> list[StoredKey]:
    """DB를 건드리기 전에 암호화한다. 암호화 키가 없으면 ``SecretKeyMissing``이다."""
    if not writes:
        return []
    if cipher is None:
        raise SecretKeyMissing(key_env)
    at = datetime.now(UTC)
    who = actor[:200] if actor else None
    return [
        StoredKey(name, cipher.encrypt(writes[name]), SecretStatus.from_value(writes[name]).hint,
                  at, who)
        for name in sorted(writes)
    ]


def unseal(token: str, cipher: SecretCipher | None) -> tuple[str | None, str | None]:
    """(값, 풀 수 없는 까닭) 가운데 하나만 채운다."""
    if cipher is None:
        return None, SECRET_KEY_MISSING
    try:
        value = cipher.decrypt(token)
    except SecretDecryptError:
        return None, SECRET_DECRYPT_FAILED
    return (value, None) if value else (None, SECRET_DECRYPT_FAILED)


# ── SQL ────────────────────────────────────────────────────────────────────


def _is_postgresql(conn: Connection) -> bool:
    return conn.dialect.name == "postgresql"


def read_rows(conn: Connection, table: Table) -> dict[str, StoredKey]:
    if _is_postgresql(conn):
        # 표가 잠겨 있어도 읽는 쪽이 오래 멈추지 않게 한다.
        conn.execute(text(f"SET LOCAL statement_timeout = {_STATEMENT_TIMEOUT_MS}"))
    rows = conn.execute(select(*(table.c[name] for name in _COLUMNS)))
    return {row.key: StoredKey(*row) for row in rows}


def _lock_writers(conn: Connection, table: Table) -> None:
    """저장·지우기·교체를 한 줄로 세운다. 읽기는 막지 않는다.

    행만 잠그면 교체하는 동안 새로 들어온 행을 놓치고, 정렬 순서가 다른 두 요청이 서로를 기다릴 수
    있다. 행이 몇 개뿐이고 드물게 바뀌는 표라 표 전체를 잠근다. UPDATE나 DELETE 권한이면 된다.
    """
    if _is_postgresql(conn):
        conn.execute(text(f"SET LOCAL lock_timeout = {_STATEMENT_TIMEOUT_MS}"))
        target = conn.dialect.identifier_preparer.format_table(table)
        conn.execute(text(f"LOCK TABLE {target} IN EXCLUSIVE MODE"))


def write_rows(
    conn: Connection, table: Table, sealed: Sequence[StoredKey], clears: Iterable[str],
    actor: str | None,
) -> tuple[ProviderKeyChange, ...]:
    """저장하고 지운 뒤 실제로 바뀐 것을 돌려준다. 없는 행을 지운 것은 바뀐 것이 아니다."""
    _lock_writers(conn, table)
    stored = set(conn.scalars(select(table.c.key)))
    changes: list[ProviderKeyChange] = []
    for row in sealed:
        values = {name: getattr(row, name) for name in _COLUMNS}
        conn.execute(
            update(table).where(table.c.key == row.key).values(values)
            if row.key in stored
            else insert(table).values(values)
        )
        changes.append(ProviderKeyChange(row.key, "set", actor))
    for name in clears:
        if name in stored:
            conn.execute(delete(table).where(table.c.key == name))
            changes.append(ProviderKeyChange(name, "clear", actor))
    return tuple(changes)


def rotate_rows(
    conn: Connection, table: Table, cipher: SecretCipher, actor: str | None
) -> tuple[ProviderKeyChange, ...]:
    """첫 키로 암호화하지 않은 값을 모두 다시 암호화한다. 하나라도 풀리지 않으면 바꾸지 않는다.

    목록에서 빠진 이름의 행도 함께 바꾼다. 바꾼 때와 사람은 그대로 둔다.
    """
    _lock_writers(conn, table)
    tokens: dict[str, str] = {}
    broken: list[str] = []
    for name, row in sorted(read_rows(conn, table).items()):
        if cipher.uses_first_key(row.ciphertext):
            continue
        try:
            tokens[name] = cipher.rotate(row.ciphertext)
        except SecretDecryptError:
            broken.append(name)
    if broken:
        raise ProviderKeyRotationError(broken)
    for name, token in tokens.items():
        conn.execute(update(table).where(table.c.key == name).values(ciphertext=token))
    return tuple(ProviderKeyChange(name, "rotate", actor) for name in tokens)


def pending_rotation(conn: Connection, table: Table, cipher: SecretCipher) -> tuple[str, ...]:
    """첫 키만으로 풀리지 않는 행의 이름. 비어 있어야 옛 키를 지울 수 있다."""
    return tuple(
        name for name, row in sorted(read_rows(conn, table).items())
        if not cipher.uses_first_key(row.ciphertext)
    )


def store_error(exc: Exception) -> ProviderKeyStoreError | None:
    """DB 오류를 종류만 남긴 오류로 바꾼다. DB 오류가 아니면(앱의 감사 함수 등) ``None``이다.

    호출자는 ``except`` 밖에서 던진다. ``from None``은 ``__context__``를 지우지 않아 원문이 로그로
    나갈 수 있다. asyncpg는 연결할 때의 오류를 SQLAlchemy 오류로 감싸지 않는다.
    """
    origin = getattr(exc, "orig", None) or exc
    driver = type(origin).__module__.partition(".")[0]
    if not isinstance(exc, (SQLAlchemyError, OSError)) and driver not in {
        "asyncpg", "psycopg", "psycopg2",
    }:
        return None
    sqlstate = getattr(origin, "sqlstate", None) or getattr(origin, "pgcode", None)
    return ProviderKeyStoreError(type(origin).__name__, sqlstate)


Environment = Callable[[str], object]
