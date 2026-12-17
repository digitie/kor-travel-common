# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-weather@b54d0535 packages/kor-travel-weather-api/src/kortravelweather_api/prewarm.py
# 원천 경로를 정확히 보존하는 출처 주석은 한 줄 길이 예외다.
# ruff: noqa: E501
# Derived-From: kor-travel-transport@2a85eb67 backend/app/services/startup_warmup.py
# Modified: 2026-12-17 — 앱 읽기 단계를 주입받는 단계 실행기·상태·/ready 본문과 pool 미리 채우기로 일반화했다.
"""API 기동 직후 한 번 도는 best-effort warmup과 ``/ready`` 상태.

배포 직후 첫 요청은 빈 pool·지연 import·plan cache·PG 버퍼가 한꺼번에 몰려 느리다. 포트 열기를
막지 않는 task 하나가 앱이 준 단계(:class:`WarmupStep`)를 차례로 밟는다.

- **예산**: 전체 ``budget_seconds``. 단계마다 남은 예산을 ``asyncio.timeout``으로 건다. 넘으면 그
  단계는 ``failed``, 남은 단계는 ``skipped``(사유 ``budget``)다. worker thread에서 도는 단계는
  asyncio 취소로 멈추지 않으므로 단계가 스스로 문장 상한(예:
  :func:`~kortravelcommon.web.read_budget.read_deadline`)을 건다.
- **양보**: ``busy()``가 참이면(사용자 요청이 처리 중) 남은 단계를 생략한다(사유 ``busy``).
  :class:`RequestActivityMiddleware`가 처리 중 요청 수를 센다.
- **치명 단계**: ``fatal=True`` 단계(예: 첫 연결)가 실패하면 남은 단계를 생략한다(사유 ``error``).
- **종료**: :func:`stop_warmup`이 task를 취소하고 ``grace_seconds``까지 기다린다(사유 ``shutdown``).
- 예외는 로그로만 남긴다(종류만, 원문은 SQL·주소를 담을 수 있어 남기지 않는다). 기동·요청을
  막지 않는다.

``/ready``: :meth:`WarmupState.readiness`가 본문을, :func:`readiness_status`가 상태 코드를 준다.
warmup 중이면 기본은 503(준비 안 됨)이다. 끝났거나(``done``·``skipped``) 꺼져 있으면(``disabled``)
200이다. 다른 필수 점검(:func:`kortravelcommon.health.bounded_probe`)과 AND로 합친다.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Awaitable, Callable, Iterable, Sequence
from dataclasses import dataclass, field
from time import monotonic
from typing import Any, Literal

from starlette.types import ASGIApp, Receive, Scope, Send

__all__ = [
    "RequestActivity",
    "RequestActivityMiddleware",
    "StartupWarmup",
    "StepResult",
    "WarmupState",
    "WarmupStep",
    "prefill_pool",
    "readiness_status",
    "stop_warmup",
]

logger = logging.getLogger(__name__)

WarmStatus = Literal["disabled", "running", "done", "skipped"]
SkipReason = Literal["budget", "busy", "error", "shutdown"]
StepOutcome = Literal["ok", "failed", "skipped"]
#: 단계 함수의 반환값. None은 ok. 나눠 읽는 단계는 ``(outcome, (warmed, planned))``.
StepReport = StepOutcome | None | tuple[StepOutcome, tuple[int, int]]


@dataclass(frozen=True, slots=True)
class WarmupStep:
    name: str
    run: Callable[[], Awaitable[StepReport]]
    fatal: bool = False


@dataclass(frozen=True, slots=True)
class StepResult:
    name: str
    outcome: StepOutcome
    elapsed_ms: int
    warmed: int | None = None
    planned: int | None = None


@dataclass
class WarmupState:
    """프로세스 하나의 warmup 상태. ``/ready``가 읽는다."""

    status: WarmStatus = "disabled"
    reason: SkipReason | None = None
    started_at: float | None = None
    finished_at: float | None = None
    steps: list[StepResult] = field(default_factory=list)

    @property
    def ready(self) -> bool:
        return self.status != "running"

    def elapsed_ms(self) -> int | None:
        if self.started_at is None:
            return None
        end = monotonic() if self.finished_at is None else self.finished_at
        return max(0, int((end - self.started_at) * 1000))

    def readiness(self, *checks: bool) -> dict[str, Any]:
        """``/ready`` 본문. ``checks``는 다른 필수 점검의 성공 여부(bool)다. ``ready``는 AND다."""
        return {
            "ready": self.ready and all(checks),
            "warm": self.status,
            "reason": self.reason,
            "elapsed_ms": self.elapsed_ms(),
            "steps": [
                {"name": s.name, "outcome": s.outcome, "elapsed_ms": s.elapsed_ms,
                 "warmed": s.warmed, "planned": s.planned}
                for s in self.steps
            ],
        }


def readiness_status(state: WarmupState, *checks: bool) -> int:
    """warmup과 다른 필수 점검(bool)을 AND로 합친 ``/ready`` 상태 코드.

    :func:`kortravelcommon.health.readiness_status_code`에 합친 결과를 넘긴 것과 같다.
    ``bounded_probe`` 결과는 ``isinstance(result, ProbeSuccess)``로 bool을 만들어 넘긴다(결과 객체를
    그대로 넘기면 실패도 참으로 읽힌다).
    """
    from kortravelcommon.health import readiness_status_code

    if not all(isinstance(check, bool) for check in checks):
        raise TypeError("checks는 bool이어야 합니다.")
    return readiness_status_code(state.ready and all(checks))


class RequestActivity:
    """처리 중인 사용자 요청 수. event loop에서만 바뀐다."""

    def __init__(self) -> None:
        self.active = 0


class RequestActivityMiddleware:
    """``path_prefixes``(비면 모든 HTTP) 요청을 처리하는 동안 ``activity.active``를 올린다."""

    def __init__(
        self, app: ASGIApp, *, activity: RequestActivity, path_prefixes: Iterable[str] = (),
    ) -> None:
        self.app = app
        self.activity = activity
        self.path_prefixes = tuple(path_prefixes)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or (
            self.path_prefixes and not str(scope.get("path", "")).startswith(self.path_prefixes)
        ):
            await self.app(scope, receive, send)
            return
        self.activity.active += 1
        try:
            await self.app(scope, receive, send)
        finally:
            self.activity.active -= 1


def _parse_report(report: object) -> tuple[StepOutcome, int | None, int | None]:
    """단계 반환값 검사. 형식이 틀리면 ``ValueError``(그 단계는 ``failed``)."""
    if report is None:
        return "ok", None, None
    if isinstance(report, str) and report in ("ok", "failed", "skipped"):
        return report, None, None  # type: ignore[return-value]
    if (isinstance(report, tuple) and len(report) == 2 and report[0] in ("ok", "failed", "skipped")
            and isinstance(report[1], tuple) and len(report[1]) == 2
            and all(isinstance(n, int) and n >= 0 for n in report[1])):
        return report[0], report[1][0], report[1][1]
    raise ValueError("warmup 단계 반환값 형식 오류")


class StartupWarmup:
    """lifespan이 :meth:`start`로 시작하는 1회 warmup."""

    def __init__(
        self,
        steps: Sequence[WarmupStep],
        *,
        state: WarmupState,
        budget_seconds: float = 30.0,
        busy: Callable[[], bool] | None = None,
        name: str = "api-warmup",
    ) -> None:
        if not budget_seconds > 0:
            raise ValueError("budget_seconds는 양수여야 합니다.")
        names = [step.name for step in steps]
        if len(set(names)) != len(names):
            raise ValueError("단계 이름이 겹칩니다.")
        self.steps = tuple(steps)
        self.state = state
        self.budget_seconds = budget_seconds
        self.busy = busy
        self.name = name
        self._deadline = 0.0

    def remaining_seconds(self) -> float:
        """남은 예산(초). 단계가 자기 문장 상한을 정할 때 쓴다."""
        return max(0.0, self._deadline - monotonic())

    def start(self) -> asyncio.Task[None]:
        """상태를 running으로 두고 task를 만든다. 포트 열기를 기다리게 하지 않는다."""
        state = self.state
        state.status, state.reason, state.finished_at, state.steps = "running", None, None, []
        state.started_at = monotonic()
        self._deadline = state.started_at + self.budget_seconds
        return asyncio.create_task(self.run(), name=self.name)

    def _stop_reason(self) -> SkipReason | None:
        if monotonic() >= self._deadline:
            return "budget"
        if self.busy is not None and self.busy():
            return "busy"
        return None

    def _record(self, result: StepResult) -> None:
        self.state.steps.append(result)
        logger.info(
            "%s_step step=%s outcome=%s elapsed_ms=%d warmed=%s planned=%s", self.name,
            result.name, result.outcome, result.elapsed_ms, result.warmed, result.planned,
        )

    async def _run_step(self, step: WarmupStep) -> tuple[StepOutcome, bool]:
        """(결과, 예산 초과였는가)."""
        started = monotonic()
        warmed = planned = None
        expired = False
        timeout = asyncio.timeout(self.remaining_seconds())
        try:
            async with timeout:
                report = await step.run()
            outcome, warmed, planned = _parse_report(report)
        except TimeoutError as exc:
            outcome: StepOutcome = "failed"
            expired = timeout.expired()
            if not expired:
                self._log_failure(step.name, exc)
        except Exception as exc:
            outcome = "failed"
            self._log_failure(step.name, exc)
        self._record(StepResult(step.name, outcome, int((monotonic() - started) * 1000),
                                warmed, planned))
        return outcome, expired

    def _log_failure(self, name: str, exc: BaseException) -> None:
        from .db_errors import sqlstate

        logger.warning("%s_step_failed step=%s type=%s sqlstate=%s", self.name, name,
                       type(exc).__name__, sqlstate(exc) or "-")

    async def run(self) -> None:
        reason: SkipReason | None = None
        try:
            for index, step in enumerate(self.steps):
                reason = self._stop_reason()
                if reason is None:
                    outcome, expired = await self._run_step(step)
                    if expired:
                        reason = "budget"
                    elif outcome == "failed" and step.fatal:
                        reason = "error"
                    else:
                        continue
                    index += 1
                for rest in self.steps[index:]:
                    self._record(StepResult(rest.name, "skipped", 0))
                break
        except asyncio.CancelledError:
            reason = "shutdown"
            raise
        finally:
            self._finish(reason)

    def _finish(self, reason: SkipReason | None) -> None:
        state = self.state
        state.finished_at = monotonic()
        state.reason = reason
        state.status = "done" if reason is None else "skipped"
        counts = {"ok": 0, "failed": 0, "skipped": 0}
        for step in state.steps:
            counts[step.outcome] += 1
        # 완료 요약은 성공도 WARNING이다. 운영 uvicorn은 앱 logger에 handler가 없어 WARNING 미만을
        # 버린다 — "warm 전 도착"과 "warm 실패"를 가르려면 성공 줄도 남아야 한다.
        logger.warning(
            "%s_finished warm=%s reason=%s elapsed_ms=%s ok=%d failed=%d skipped=%d",
            self.name, state.status, reason or "-", state.elapsed_ms(), counts["ok"],
            counts["failed"], counts["skipped"],
        )


async def stop_warmup(task: asyncio.Task[None] | None, *, grace_seconds: float = 6.0) -> None:
    """종료 시 warmup task를 취소하고 ``grace_seconds``까지 기다린다."""
    if task is None or task.done():
        return
    task.cancel()
    done, _ = await asyncio.wait({task}, timeout=grace_seconds)
    if not done:
        logger.warning("warmup shutdown pending grace_seconds=%s", grace_seconds)


async def prefill_pool(engine: Any, *, timeout_seconds: float = 3.0, size: int | None = None) -> int:
    """``AsyncEngine`` pool을 ``size``(기본 pool_size)까지 **동시에** 채운다. 새로 연 연결 수를 돌려준다.

    이미 checkout된 연결이 있으면(기동 직후 요청이 들어왔으면) 아무것도 하지 않는다 — 채우기가
    자리를 쥔 동안 요청이 pool을 기다리지 않게 한다. 연결마다 ``SELECT 1`` 뒤 나머지가 모두 도착할
    때까지 쥐었다가 함께 돌려준다(하나씩 열고 돌려주면 같은 연결만 재사용돼 하나만 남는다).
    실패·상한 초과는 무시한다(best-effort). PostgreSQL이 아니거나 크기를 모르는 pool이면 0.
    """
    from sqlalchemy import text

    pool = engine.pool
    pool_size = getattr(pool, "size", None)
    if engine.dialect.name != "postgresql" or not callable(pool_size):
        return 0
    checked_out = getattr(pool, "checkedout", None)
    if callable(checked_out) and checked_out() > 0:
        return 0
    checked_in = getattr(pool, "checkedin", None)
    target = int(pool_size()) if size is None else min(size, int(pool_size()))
    idle = int(checked_in()) if callable(checked_in) else 0
    if target - idle <= 0:
        return 0
    # pool은 쉬는 연결을 먼저 내주므로 빈 자리만큼만 쥐면 덜 찬다. target개를 동시에 쥔다.
    count = target
    all_arrived = asyncio.Event()
    arrived = opened = 0

    def arrive() -> None:
        nonlocal arrived
        arrived += 1
        if arrived >= count:
            all_arrived.set()

    async def hold_one() -> None:
        nonlocal opened
        counted = False
        try:
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
                opened += 1
                counted = True
                arrive()
                await all_arrived.wait()
        except Exception:  # noqa: BLE001 - best-effort. 실패한 checkout도 도착으로 센다.
            if not counted:
                arrive()

    with contextlib.suppress(TimeoutError):
        async with asyncio.timeout(timeout_seconds):
            await asyncio.gather(*(hold_one() for _ in range(count)))
    return max(0, opened - idle)
