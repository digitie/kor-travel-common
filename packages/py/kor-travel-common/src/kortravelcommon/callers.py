# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""API를 부른 쪽. 서버끼리의 키와 외부에 발급한 키가 같은 모양을 돌려준다(표준 라이브러리만).

외부 키가 내부 기능에 닿지 않게 두 종류의 권한 이름을 나눈다. 외부 키의 권한은 모두 ``public:``으로
시작하고, 내부 권한은 그럴 수 없다. 이 규칙은 만들 때 검사하므로 DB의 행이 잘못돼도 외부 호출자가
내부 권한을 갖지 못한다.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Final, Literal

__all__ = [
    "EXTERNAL",
    "EXTERNAL_SCOPE_PREFIX",
    "PUBLIC_READ",
    "SERVER",
    "Caller",
    "CallerKind",
    "external_scopes",
    "server_scopes",
]

CallerKind = Literal["server", "external"]
SERVER: Final = "server"
EXTERNAL: Final = "external"
EXTERNAL_SCOPE_PREFIX: Final = "public:"
#: 외부 키의 기본 권한. 공개 자료를 읽는다.
PUBLIC_READ: Final = "public:read"

_SCOPE = re.compile(r"[a-z0-9][a-z0-9:._-]{0,63}")


def _scopes(values: Iterable[str]) -> frozenset[str]:
    if isinstance(values, str):
        raise ValueError("권한은 문자열 하나가 아니라 목록입니다")
    found = frozenset(values)
    if any(not isinstance(item, str) or _SCOPE.fullmatch(item) is None for item in found):
        raise ValueError("권한 이름은 소문자나 숫자로 시작하는 64자 이하의 소문자·숫자·:._- 입니다")
    return found


def server_scopes(values: Iterable[str]) -> frozenset[str]:
    """내부 권한 목록. ``public:`` 권한이 섞이면 ``ValueError``."""
    found = _scopes(values)
    if any(item.startswith(EXTERNAL_SCOPE_PREFIX) for item in found):
        raise ValueError("public: 권한은 외부 키에만 줍니다")
    return found


def external_scopes(values: Iterable[str]) -> frozenset[str]:
    """외부 키의 권한 목록. 하나 이상이고 모두 ``public:``이어야 한다."""
    found = _scopes(values)
    if not found or not all(item.startswith(EXTERNAL_SCOPE_PREFIX) for item in found):
        raise ValueError("외부 키의 권한은 public:으로 시작하는 것 하나 이상입니다")
    return found


@dataclass(frozen=True, slots=True)
class Caller:
    """확인을 통과한 호출자. 키의 값이나 해시는 없다.

    ``name``은 서버 키의 이름이나 외부 키의 번호다. ``actor``는 요청 기록과 감사 기록에 남길 이름이고,
    외부 키는 늘 ``external:``로 시작한다. ``slot``은 서버 키가 지금 키인지 다음 키인지다.
    """

    kind: CallerKind
    name: str
    scopes: frozenset[str]
    actor: str
    slot: Literal["current", "next"] | None = None

    def __post_init__(self) -> None:
        external = self.kind == EXTERNAL
        if self.kind not in (SERVER, EXTERNAL) or not self.name:
            raise ValueError("호출자의 종류와 이름이 필요합니다")
        if external:
            external_scopes(self.scopes)
        else:
            server_scopes(self.scopes)
        if self.actor.startswith("external:") != external or not self.actor:
            raise ValueError("외부 키의 기록 이름만 external:로 시작합니다")
