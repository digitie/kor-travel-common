# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""기존 풀의 관측 메서드만 읽는다. 연결 획득과 지표 등록은 하지 않는다."""

from typing import Literal, NamedTuple

PoolIssue = Literal["uninitialized", "unsupported", "error", "invalid"]


class PoolStatus(NamedTuple):
    size: int | None
    checkedin: int | None
    checkedout: int | None
    overflow: int | None
    unavailable: dict[str, PoolIssue]


def read_pool_status(pool: object | None) -> PoolStatus:
    """풀 객체에서 항목별 원값을 읽는다. 음수 overflow도 그대로 둔다.

    관측 시점은 항목마다 다를 수 있다. 실패한 값은 None이며 사유에 예외 본문은 넣지 않는다.
    """
    unavailable: dict[str, PoolIssue] = {}

    def read(name: str) -> int | None:
        if pool is None:
            unavailable[name] = "uninitialized"
            return None
        try:
            method = getattr(pool, name, None)
            if not callable(method):
                unavailable[name] = "unsupported"
                return None
            value = method()
        except Exception:
            unavailable[name] = "error"
            return None
        if type(value) is not int or (value < 0 and name != "overflow"):
            unavailable[name] = "invalid"
            return None
        return value

    return PoolStatus(
        read("size"), read("checkedin"), read("checkedout"), read("overflow"), unavailable
    )
