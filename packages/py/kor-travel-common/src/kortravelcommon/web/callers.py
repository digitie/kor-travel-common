# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""확인을 통과한 호출자를 요청에 남긴다(extra ``web``).

``request.state.actor``는 요청 로그(``ops.request_log``)의 ``actor`` 열이 읽는다. 종류와 권한까지
남기려면 요청 로그를 ``callers=True``로 켠다.
"""

from __future__ import annotations

from starlette.requests import HTTPConnection

from ..callers import Caller
from ..ops.context import actor_var

__all__ = ["note_caller", "request_caller"]


def note_caller(connection: HTTPConnection, caller: Caller) -> None:
    connection.state.caller = caller
    connection.state.actor = caller.actor
    # 비동기 의존성에서 부르면 그 요청의 시스템 로그와 외부 호출 기록에도 이름이 남는다.
    # RequestIdMiddleware와 RequestLogMiddleware가 요청이 끝날 때 되돌린다.
    actor_var.set(caller.actor)


def request_caller(connection: HTTPConnection) -> Caller | None:
    """확인을 거친 호출자. 관리 화면이나 키 없이 열린 경로면 ``None``."""
    found = getattr(connection.state, "caller", None)
    return found if isinstance(found, Caller) else None
