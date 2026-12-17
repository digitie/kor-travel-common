# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-weather@b54d053 src/kortravelweather/guc.py
# Derived-From: settings_ms, ddl_lock_timeout_ms, set_local_ddl_lock_timeout,
#   set_local_statement_limits, startup_options
# Modified: 2026-12-17 — 앱 시작 옵션(JIT)과 앱 사연을 걷어내고 상한 인자 검증을 더했다.
"""연결의 시간 GUC를 ms로 읽고 transaction 상한을 한 왕복에 거는 도우미(extra `pg`).

`pg_settings` 뷰는 이름 하나를 찾을 때도 서버 GUC 전체(수백 개)를 펼친다. CPU가 포화된 ARM
보드에서 한 번에 약 11 ms였고, transaction마다 읽던 Weather는 2주에 760만 번·88,000초를 썼다.
`current_setting(name)`은 이름 하나를 hash로 찾는다. 값은 매번 서버에서 읽는다(프로세스 cache
없음) — `statement_timeout`·`lock_timeout`은 session·transaction마다, `deadlock_timeout`은
reload로 바뀐다.

`connection`은 SQLAlchemy 동기 `Connection`이나 `Session`이다. asyncpg 등 비동기 엔진은
`await async_conn.run_sync(settings_ms, "lock_timeout")`처럼 부른다(드라이버 무관).
`set_local_*`은 transaction 안에서만 의미가 있다(`SET LOCAL`과 같은 `set_config(..., true)`).
"""

from __future__ import annotations

import os
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import make_url

__all__ = [
    "DDL_LOCK_TIMEOUT_DEADLOCK_FACTOR",
    "DDL_LOCK_TIMEOUT_FLOOR_MS",
    "ddl_lock_timeout_ms",
    "set_local_ddl_lock_timeout",
    "set_local_statement_limits",
    "settings_ms",
    "startup_options",
]

#: `current_setting(n)`을 ms 정수로. 시간 GUC는 0이면 단위 없이 `0`, 아니면 나누어떨어지는 가장
#: 큰 단위로 보인다(`1s`, `1500ms`, `1min`). 단위 없는 정수는 이미 기본 단위(ms)다.
_MS = (
    "CASE WHEN current_setting({n}) ~ '^-?[0-9]+$' THEN current_setting({n})::bigint "
    "ELSE round(extract(epoch FROM current_setting({n})::interval) * 1000)::bigint END"
)

#: DDL·쓰기 transaction의 lock 대기 상한: `deadlock_timeout`의 세 배, 최소 2초.
#: autovacuum이 막은 lock 요청은 대기자가 `deadlock_timeout`을 넘겨 기다려야 그 deadlock 검사가
#: autovacuum을 취소한다. 더 짧은 lock_timeout은 매번 먼저 포기해 autovacuum을 영영 이기지 못한다.
DDL_LOCK_TIMEOUT_FLOOR_MS = 2000
DDL_LOCK_TIMEOUT_DEADLOCK_FACTOR = 3
_DDL_LOCK_TIMEOUT_MS = (
    f"greatest({DDL_LOCK_TIMEOUT_FLOOR_MS}, "
    f"{DDL_LOCK_TIMEOUT_DEADLOCK_FACTOR} * {_MS.format(n=repr('deadlock_timeout'))})"
)


def startup_options(database_url: str, defaults: tuple[str, ...] = ()) -> dict[str, str]:
    """`connect_args`에 줄 libpq `options`: 기본값, `PGOPTIONS`, URL `options` 순서로 잇는다.

    libpq는 `options` 인자가 있으면 `PGOPTIONS` 환경 변수를 읽지 않고, SQLAlchemy는
    `connect_args`가 URL의 같은 인자를 덮어쓴다. 셋을 이어 붙이면 같은 설정은 뒤의 것이 이기므로
    운영자가 `PGOPTIONS`나 URL로 준 값이 기본값보다 우선한다. libpq 계열(psycopg) 드라이버용이다.
    """
    parts = list(defaults)
    environment = os.environ.get("PGOPTIONS", "").strip()
    if environment:
        parts.append(environment)
    given = make_url(database_url).query.get("options")
    if isinstance(given, tuple):
        given = " ".join(given)
    if given:
        parts.append(given)
    return {"options": " ".join(parts)} if parts else {}


def settings_ms(connection: Any, *names: str) -> dict[str, int]:
    """시간 GUC `names`의 현재 값(ms). 이름은 bind 값으로 보낸다(SQL에 끼워 넣지 않는다)."""
    rows = connection.execute(
        text(f"SELECT n, {_MS.format(n='n')} FROM unnest(CAST(:names AS text[])) AS n"),
        {"names": list(names)},
    ).all()
    return {str(name): int(value) for name, value in rows}


def ddl_lock_timeout_ms(connection: Any) -> int:
    """`deadlock_timeout`의 세 배(최소 2초)를 ms로."""
    return int(connection.execute(text(f"SELECT {_DDL_LOCK_TIMEOUT_MS}")).scalar_one())


def set_local_ddl_lock_timeout(connection: Any) -> None:
    """이 transaction의 `lock_timeout`을 `ddl_lock_timeout_ms`로 — 읽기와 쓰기를 한 왕복에."""
    connection.execute(
        text(f"SELECT set_config('lock_timeout', ({_DDL_LOCK_TIMEOUT_MS})::text || 'ms', true)")
    )


def _cap(value: int, name: str) -> int:
    if type(value) is not int or value <= 0:
        raise ValueError(f"{name}는 양의 정수(ms)여야 합니다.")
    return value


def set_local_statement_limits(
    connection: Any, *, statement_cap_ms: int, idle_cap_ms: int
) -> None:
    """이 transaction의 문장·유휴 상한을 연결의 지금 값과 상한 중 더 엄격한 값으로 — 한 왕복.

    지금 값 0(무제한)은 상한으로 바꾼다. 운영자가 더 짧게 둔 값은 늘리지 않는다.
    """
    statement = _MS.format(n="'statement_timeout'")
    idle = _MS.format(n="'idle_in_transaction_session_timeout'")
    connection.execute(
        text(
            "SELECT set_config('statement_timeout', (CASE WHEN s = 0 THEN :statement_cap "
            "ELSE least(s, :statement_cap) END)::text || 'ms', true), "
            "set_config('idle_in_transaction_session_timeout', (CASE WHEN i = 0 THEN :idle_cap "
            "ELSE least(i, :idle_cap) END)::text || 'ms', true) "
            f"FROM (SELECT {statement} AS s, {idle} AS i) AS current_limits"
        ),
        {
            "statement_cap": _cap(statement_cap_ms, "statement_cap_ms"),
            "idle_cap": _cap(idle_cap_ms, "idle_cap_ms"),
        },
    )
