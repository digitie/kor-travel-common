# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-map@d9ab353f22 packages/kor-travel-map-api/src/kortravelmap/api/ops_failures.py
# Modified: 2026-12-14 — 재발 정책과 저장소별 비동기 콜백을 분리했다.
"""운영 콘솔 §8. 서명 전이와 커밋 뒤 전달 순서. 저장소와 발송기는 호출자가 주입한다."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Literal, TypeVar

from ..backoff import backoff_seconds

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

    from .models import AlertState

T = TypeVar("T")


@dataclass(frozen=True)
class Transition:
    state: AlertState
    alert: bool
    mute_until: datetime | None
    reason: str


def transition(
    state: AlertState | None,
    *,
    now: datetime,
    last_alert: datetime | None,
    manual: bool,
    mute_until: datetime | None = None,
    coalesce: timedelta = timedelta(hours=1),
    superseded: bool = False,
    reopened: bool = False,
    strict_window: bool = False,
    repeat_open: bool = True,
    reminder: timedelta | None = None,
) -> Transition:
    """현재 발생의 알림 여부. 저장소에서 이미 재개한 건은 reopened로 전달한다."""
    if superseded:
        return Transition(state or "resolved", False, mute_until, "superseded_by_success")
    if manual:
        return Transition(state or "open", False, mute_until, "manual_cancel")
    if state is None:
        return Transition("open", True, None, "new")
    if mute_until is not None and mute_until > now:
        return Transition("muted", False, mute_until, "muted")
    if state == "acked":
        return Transition("acked", False, None, "acked")
    elapsed = None if last_alert is None else now - last_alert
    due = elapsed is None or (elapsed > coalesce if strict_window else elapsed >= coalesce)
    if state == "muted":
        return Transition("open", due or reopened, None, "mute_expired")
    if state == "resolved":
        return Transition("open", due or reopened, None, "recurrence_after_resolved")
    if reminder is not None and (elapsed is None or elapsed >= reminder):
        return Transition("open", True, None, "infra_reminder")
    return Transition("open", reopened or (repeat_open and due), None, "open_recurrence")


def retry_delay(
    attempt: int,
    *,
    base: timedelta = timedelta(minutes=5),
    cap: timedelta = timedelta(hours=1),
) -> timedelta:
    """첫 시도는 1. 전달 행의 재예약 간격에는 jitter를 적용하지 않는다."""
    seconds = backoff_seconds(
        max(1, attempt), base_seconds=base.total_seconds(), cap_seconds=cap.total_seconds(),
        jitter=0,
    )
    return timedelta(seconds=seconds)


@dataclass(frozen=True)
class DeliveryResult:
    error: str | None

    @property
    def status(self) -> Literal["sent", "failed"]:
        return "sent" if self.error is None else "failed"

    def retry_after(self, attempt: int, maximum: int) -> timedelta | None:
        if self.error is None or attempt >= maximum:
            return None
        return retry_delay(attempt)


async def deliver_claimed[T](
    engine: AsyncEngine,
    batch: Sequence[T],
    send: Callable[[T], Awaitable[str | None]],
    finish: Callable[[AsyncConnection, T, DeliveryResult], Awaitable[bool]],
    *,
    stopping: Callable[[], bool] | None = None,
) -> list[DeliveryResult]:
    """선점이 커밋된 행만 보낸다. 각 결과와 이벤트를 함께 커밋한다."""
    completed = []
    for item in batch:
        if stopping is not None and stopping():
            break
        result = DeliveryResult(await send(item))
        async with engine.begin() as conn:
            if await finish(conn, item, result):
                completed.append(result)
    return completed


async def process_alerts[T](
    engine: AsyncEngine,
    claim: Callable[[AsyncConnection], Awaitable[Sequence[T]]],
    send: Callable[[T], Awaitable[str | None]],
    finish: Callable[[AsyncConnection, T, DeliveryResult], Awaitable[bool]],
    *,
    stopping: Callable[[], bool] | None = None,
) -> list[DeliveryResult]:
    """선점 실패나 커밋 실패 시 발송하지 않는다. 취소 시 기존 lease가 복구를 맡는다."""
    async with engine.begin() as conn:
        batch = await claim(conn)
    return await deliver_claimed(engine, batch, send, finish, stopping=stopping)
