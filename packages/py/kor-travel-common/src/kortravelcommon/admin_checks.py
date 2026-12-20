# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""앱이 등록한 읽기 전용 점검만 실행한다. 인증과 대상 주소 고정은 앱 책임이다."""

import re
from collections.abc import Awaitable, Callable, Mapping
from typing import Literal, TypedDict

from .health import ProbeFailure, bounded_probe

Check = Callable[[], Awaitable[bool | None]]
Status = Literal["ok", "failed", "timeout", "unconfigured"]


class CheckResult(TypedDict):
    id: str
    status: Status
    elapsed_ms: float


class CheckRegistry:
    """등록 시 서버가 대상과 인증을 고정한다. None은 필수 설정 누락을 뜻한다."""

    def __init__(self, checks: Mapping[str, Check], *, timeout_seconds: float = 2):
        self._checks = dict(checks)
        if any(not re.fullmatch("[a-z][a-z0-9_-]{0,63}", key) for key in self._checks):
            raise ValueError("invalid check id")
        self._timeout = timeout_seconds

    async def run(self, check_id: str) -> CheckResult:
        check = self._checks.get(check_id)
        if check is None:
            raise KeyError("unknown check")
        result = await bounded_probe(check, timeout_seconds=self._timeout)
        status: Status
        if isinstance(result, ProbeFailure):
            status = "timeout" if result.error_type == "TimeoutError" else "failed"
        elif result.value is None:
            status = "unconfigured"
        else:
            status = "ok" if result.value is True else "failed"
        return {"id": check_id, "status": status, "elapsed_ms": result.latency_ms}
