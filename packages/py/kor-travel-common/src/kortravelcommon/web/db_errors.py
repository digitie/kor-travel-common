# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-weather@b54d0535 packages/kor-travel-weather-api/src/kortravelweather_api/db_errors.py
# 원천 경로를 정확히 보존하는 출처 주석은 한 줄 길이 예외다.
# ruff: noqa: E501
# Derived-From: kor-travel-transport@2a85eb67 backend/app/core/problems.py
# Modified: 2026-12-17 — 두 앱의 분류를 합치고 읽기 경합 포함 여부를 호출자 선택으로 바꿨다.
#           2026-12-18 — SQLSTATE 표를 kortravelcommon.pg_errors 정본에서 가져온다(값 그대로).
"""DB 예외의 일시 장애 분류. 메시지·SQL 원문으로 응답을 만들지 않는다.

두 층으로 나눈다.

- **연결 불가**(:func:`is_connection_loss`): class 08(단 ``08P01`` protocol_violation 제외),
  ``57P01``·``57P02``(관리자·충돌 종료), ``57P03``(기동 중), ``53300``(접속 수 초과),
  SQLAlchemy가 단절로 판정한 ``connection_invalidated``, SQLSTATE 없는 ``OperationalError``
  (접속 거부·끊김). 단 인증·접속 규칙·없는 DB 같은 설정 오류
  (:data:`PERMANENT_CONNECT_FAILURE_MARKERS`)는 기다려도 같으므로 뺀다.
- **읽기 경합**(:data:`CONTENTION_SQLSTATES`): ``57014`` statement timeout, ``55P03`` lock
  timeout, ``40P01`` deadlock, ``40001`` 직렬화 실패.

:func:`is_transient_db_error`는 pool checkout timeout과 연결 불가를 항상 일시 장애로 본다.
읽기 경합은 ``contention=True``(기본)일 때만이다. 문장 상한(57014)을 따로 code로 가르는 앱은
``contention=False``로 부르고 57014를 직접 처리한다.

SQLSTATE는 ``exc.orig``부터 명시적 ``__cause__`` 사슬만 본다. 처리 중 새로 난 다른 예외
(``__context__``)가 분류를 바꾸지 않게 한다.
"""

from __future__ import annotations

from sqlalchemy.exc import DBAPIError, OperationalError, SQLAlchemyError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError

from kortravelcommon.pg_errors import (
    CONNECTION_LOSS_SQLSTATES,
    NON_TRANSIENT_CONNECTION_SQLSTATES,
    RETRYABLE_CONTENTION_SQLSTATES,
    STATEMENT_TIMEOUT_SQLSTATE,
    explicit_pg_chain,
    is_connection_loss_sqlstate,
)

__all__ = [
    "CONNECTION_LOSS_SQLSTATES",
    "CONTENTION_SQLSTATES",
    "NON_TRANSIENT_CONNECTION_SQLSTATES",
    "PERMANENT_CONNECT_FAILURE_MARKERS",
    "driver_error_name",
    "is_connection_loss",
    "is_permanent_connect_failure",
    "is_transient_db_error",
    "sqlstate",
    "transient_cause",
]

# 연결 불가 표(CONNECTION_LOSS_SQLSTATES·NON_TRANSIENT_CONNECTION_SQLSTATES)는 pg_errors 정본이다.
#: 읽기 경합(pg_errors 경합 표 + statement timeout). 권한(28)·디스크(53100)·I/O(58)·결함(42 등)은
#: 일시 장애가 아니다.
CONTENTION_SQLSTATES = RETRYABLE_CONTENTION_SQLSTATES | {STATEMENT_TIMEOUT_SQLSTATE}
#: SQLSTATE 없는 접속 실패 중 기다려도 같은 설정 오류의 서버·libpq 원문 조각(소문자).
#: psycopg 3은 접속 실패를 SQLSTATE 없이 올린다. 서버 ``lc_messages``가 영어가 아니면 맞지
#: 않아 일시 장애로 남는다(보수적으로 재시도 쪽).
PERMANENT_CONNECT_FAILURE_MARKERS = (
    "authentication failed",
    "no pg_hba.conf entry",
    "pg_hba.conf rejects",
    "is not permitted to log in",
    "does not exist",
    "permission denied",
    "no password supplied",
)
_CHAIN_LIMIT = 8


def _valid(value: object) -> str | None:
    if isinstance(value, str) and len(value) == 5 and value.isalnum() and value.upper() == value:
        return value
    return None


def sqlstate(exc: BaseException) -> str | None:
    """``orig``→``__cause__`` 사슬에서 처음 만난 SQLSTATE(5자 형식만). 없으면 None."""
    for item in explicit_pg_chain(exc, limit=_CHAIN_LIMIT):
        for name in ("sqlstate", "pgcode"):
            try:
                found = _valid(getattr(item, name, None))
            except Exception:  # noqa: BLE001 - driver 속성 접근 실패가 분류를 막지 않는다.
                found = None
            if found is not None:
                return found
    return None


def driver_error_name(exc: BaseException) -> str:
    """로그용 DBAPI 예외 class 이름(예: ``ConnectionTimeout``). 원문·주소·계정은 담지 않는다."""
    orig = getattr(exc, "orig", None)
    return type(orig).__name__ if orig is not None else "-"


def is_permanent_connect_failure(exc: BaseException) -> bool:
    """SQLSTATE 없는 접속 실패가 인증·접속 규칙·없는 DB/role·CONNECT 권한 오류면 참이다."""
    orig = getattr(exc, "orig", None)
    if orig is None:
        return False
    message = str(orig).lower()
    return any(marker in message for marker in PERMANENT_CONNECT_FAILURE_MARKERS)


def is_connection_loss(exc: BaseException) -> bool:
    """DB 연결이 끊겼거나 서버가 지금 연결을 받을 수 없으면 참이다."""
    if not isinstance(exc, SQLAlchemyError):
        return False
    state = sqlstate(exc)
    if state in NON_TRANSIENT_CONNECTION_SQLSTATES:
        return False
    if isinstance(exc, DBAPIError) and exc.connection_invalidated:
        return True
    if state is not None:
        return is_connection_loss_sqlstate(state)
    return isinstance(exc, OperationalError) and not is_permanent_connect_failure(exc)


def is_transient_db_error(
    exc: BaseException,
    *,
    contention: bool = True,
    extra_types: tuple[type[BaseException], ...] = (),
) -> bool:
    """잠시 뒤 다시 부르면 풀릴 수 있는 DB 오류인가.

    ``extra_types``는 앱이 접속 단계 실패를 감싸는 자기 예외(예: asyncpg 접속 ``OSError``를
    감싼 ``DatabaseConnectError``)다. 원인 불명 DB 오류·문장 오류는 False(계속 500)다.
    """
    if isinstance(exc, PoolTimeoutError) or (extra_types and isinstance(exc, extra_types)):
        return True
    if is_connection_loss(exc):
        return True
    return contention and isinstance(exc, SQLAlchemyError) and sqlstate(exc) in CONTENTION_SQLSTATES


def transient_cause(exc: BaseException) -> str:
    """로그용 원인 요약: 사슬에서 처음 만난 driver·OS 예외의 종류와 errno. 원문은 싣지 않는다."""
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if isinstance(current, OSError) and current is not exc:
            return f"{type(current).__qualname__}(errno={current.errno})"
        orig = getattr(current, "orig", None)
        if isinstance(orig, BaseException) and orig is not current:
            # SQLAlchemy asyncpg adapter 오류는 원래 asyncpg 예외를 __cause__에 둔다.
            driver = orig
            while driver.__cause__ is not None and id(driver.__cause__) not in seen:
                seen.add(id(driver))
                driver = driver.__cause__
            return type(driver).__qualname__
        current = current.__cause__ or current.__context__
    if isinstance(exc, OSError):
        return f"{type(exc).__qualname__}(errno={exc.errno})"
    return type(exc).__qualname__
