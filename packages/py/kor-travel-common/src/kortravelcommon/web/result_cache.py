# SPDX-License-Identifier: GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-geo@fa8f1e7b src/kortravelgeo/infra/result_cache.py
# Modified: 2026-12-17 — 직렬화·캐시 가능 판정·관측을 주입받고 release 포함 키 생성기를 더했다.
# Modified: 2026-12-18 — 적재의 요청 계수(SQL·pool)를 적재를 맡은 요청에 넘기고
#   대기 요청에 대기 표시를 남긴다.
"""release로 키를 나누는 프로세스 안 응답 캐시(바이트 예산 LRU + 같은 키 동시 적재 합치기).

- **키에 serving release를 넣는다**(:func:`cache_key`). 데이터·코드 release가 바뀌면 옛 결과를
  비우지 않아도 다시 읽히지 않는다. 키에는 결과를 바꾸는 질의 옵션도 모두 넣는다.
- **바이트 예산**: 인코딩한 bytes·키·항목 고정 부담을 센다. 넘으면 오래된 것부터 버린다. 예산보다
  큰 결과는 저장하지 않는다. ``max_bytes=0``이면 캐시를 쓰지 않는다(bypass).
- **합치기**: 같은 키를 동시에 적재하면 한 번만 부른다. 기다리던 요청이 모두 끊기면 적재를
  취소한다. 동시 적재 수가 ``max_in_flight``를 넘으면 합치지 않고 바로 부른다(bypass).
- **결과 격리**: 항목은 bytes로 두고 꺼낼 때마다 새로 decode한다. 처음 적재한 요청도 decode한 값을
  받는다(적중과 값 모양이 같다). 적재는 빈 문맥에서 돈다 — 요청 관측·읽기 마감을 물려받지 않는다.
- **적재 비용 귀속**(``web.timing_context``): 적재를 시작한 요청이 관측 중이면 적재는 자기
  전용 ``RequestTiming``으로 문장·SQL·pool을 센다. 적재가 끝나면(성공·예외 모두) 그 계수는
  **한 요청에만** 더해진다 — 적재를 시작한 요청(owner), owner가 먼저 떠났으면 끝을 본 첫 대기
  요청. 받은 요청은 ``cache_loads``·``cache_load_seconds``가 오르고, 나머지 합쳐진 요청은 SQL
  없이 ``cache_waits``·``cache_wait_seconds``(기다린 시간)만 오른다. 모두 떠나 적재가 취소되면
  마지막으로 떠난 요청이 그때까지 센 만큼을 받는다. owner가 관측 중이 아니었으면 적재는 세지
  않고, 관측 중인 대기 요청은 대기 표시만 받는다. ``bypass``는 loader가 호출자 문맥에서 돌아
  원래대로 호출자에 잡힌다.
- 캐시를 쓰지 않는 경우(``max_bytes=0``·동시 적재 상한 초과 bypass)는 loader 값을 그대로 준다.
- ``cacheable(value)``가 거짓인 결과(일시 장애로 줄어든 답 등)는 저장하지 않는다.
- :meth:`ResultCache.clear`는 진행 중 적재 결과가 저장되지 않게 세대를 올린다.

event loop 하나에서만 쓴다. 여러 worker는 각자 캐시를 갖는다.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import sys
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from time import perf_counter
from typing import Any, Generic, Literal, TypeVar

from .timing_context import RequestTiming, credit_load, detached_context, record_load_wait

__all__ = ["CacheOutcome", "ResultCache", "cache_key"]

T = TypeVar("T")
CacheOutcome = Literal["hit", "miss", "coalesced", "bypass"]
_ENTRY_OVERHEAD_BYTES = 256


def cache_key(namespace: str, release: str, /, **options: Any) -> str:
    """``namespace``·``release``·옵션으로 만든 결정적 키. 옵션 순서는 키를 바꾸지 않는다."""
    if not release:
        raise ValueError("release가 비었습니다(배포 식별자 없이 캐시하지 않는다).")
    body = json.dumps(options, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                      default=str)
    return f"{namespace}:{release}:{hashlib.blake2b(body.encode(), digest_size=16).hexdigest()}"


def _json_encode(value: Any) -> bytes:
    # 날짜 등 JSON 밖 값은 문자열로 둔다. 모든 호출자가 decode한 값을 받으므로 일관된다.
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str).encode()


@dataclass(frozen=True, slots=True)
class _Entry:
    payload: bytes
    expires_at: float
    weight: int


@dataclass(slots=True)
class _Flight:
    task: asyncio.Task[bytes]
    #: 적재 전용 계수. 적재를 시작한 요청이 관측 중이 아니면 ``None``(세지 않는다).
    timing: RequestTiming | None
    started: float
    waiters: int = 0
    finished: float | None = None
    #: 적재를 시작한 요청이 아직 기다리는가. 떠나면 끝을 본 첫 대기 요청이 비용을 받는다.
    owner_waiting: bool = True
    credited: bool = False

    def settle(self, *, owner: bool, waited: float) -> None:
        """호출자가 이 적재에서 떠날 때 비용 귀속을 정한다(이 요청 문맥에서 부른다)."""
        if owner:
            self.owner_waiting = False
        done = self.task.done() and not self.task.cancelled()
        last = self.waiters == 0
        if self.timing is not None and not self.credited and (
            (done and (owner or not self.owner_waiting)) or (not done and last)
        ):
            # 끝난 적재는 맡은 요청이, 모두 떠나 취소될 적재는 마지막 요청이
            # 그때까지 센 만큼을 받는다.
            self.credited = True
            end = self.finished if self.finished is not None else perf_counter()
            credit_load(self.timing, end - self.started)
        else:
            # 비용은 다른 요청 몫이다. SQL 없이 기다린 시간만 남긴다(요청 밖이면 no-op).
            record_load_wait(waited)


class ResultCache(Generic[T]):
    def __init__(
        self,
        max_bytes: int,
        *,
        ttl_seconds: float = 300.0,
        max_in_flight: int = 128,
        encode: Callable[[T], bytes] = _json_encode,
        decode: Callable[[bytes], T] = json.loads,
        cacheable: Callable[[T], bool] = lambda value: True,
        on_outcome: Callable[[CacheOutcome], None] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if max_bytes < 0 or ttl_seconds <= 0 or max_in_flight < 1:
            raise ValueError("max_bytes≥0, ttl_seconds>0, max_in_flight≥1이어야 합니다.")
        self._max_bytes = max_bytes
        self._ttl = ttl_seconds
        self._max_in_flight = max_in_flight
        self._encode = encode
        self._decode = decode
        self._cacheable = cacheable
        self._on_outcome = on_outcome
        self._clock = clock
        self._entries: OrderedDict[str, _Entry] = OrderedDict()
        self._size = 0
        self._generation = 0
        self._flights: dict[tuple[int, str], _Flight] = {}
        self._tasks: set[asyncio.Task[bytes]] = set()

    @property
    def size_bytes(self) -> int:
        return self._size

    def __len__(self) -> int:
        return len(self._entries)

    def _emit(self, outcome: CacheOutcome) -> None:
        if self._on_outcome is not None:
            self._on_outcome(outcome)

    def clear(self) -> None:
        self._generation += 1
        self._entries.clear()
        self._size = 0

    async def aclose(self) -> None:
        self.clear()
        tasks = tuple(self._tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def get_or_load(self, key: str, loader: Callable[[], Awaitable[T]]) -> tuple[T, bool]:
        """``(값, 캐시·합치기로 얻었는가)``. 적재 예외는 그대로 올라가고 저장하지 않는다."""
        if self._max_bytes == 0:
            self._emit("bypass")
            return await loader(), False
        entry = self._entries.get(key)
        if entry is not None:
            if self._clock() < entry.expires_at:
                self._entries.move_to_end(key)
                self._emit("hit")
                return self._decode(entry.payload), True
            del self._entries[key]
            self._size -= entry.weight
        flight_key = (self._generation, key)
        flight = self._flights.get(flight_key)
        shared = flight is not None
        if flight is None:
            if len(self._tasks) >= self._max_in_flight:
                self._emit("bypass")
                return await loader(), False
            # 빈 문맥에서 적재한다. 첫 요청의 문맥(요청 관측·마감)을 합쳐진 적재가 물려받지 않게.
            # 첫 요청이 관측 중이면 적재 전용 계수만 걸어 둔다(끝나면 한 요청에 넘긴다).
            load_context, load_timing = detached_context()
            task = asyncio.get_running_loop().create_task(
                self._load(key, loader, self._generation), context=load_context,
            )
            flight = _Flight(task, load_timing, perf_counter())
            self._flights[flight_key] = flight
            self._tasks.add(task)

            def finished(done: asyncio.Task[bytes], f: _Flight = flight) -> None:
                f.finished = perf_counter()
                self._tasks.discard(done)
                if self._flights.get(flight_key) is f:
                    del self._flights[flight_key]
                if not done.cancelled():
                    done.exception()  # 기다리던 요청이 모두 끊겨도 경고를 남기지 않는다.

            task.add_done_callback(finished)
        self._emit("coalesced" if shared else "miss")
        flight.waiters += 1
        waiting_since = perf_counter()
        try:
            payload = await asyncio.shield(flight.task)
        finally:
            flight.waiters -= 1
            flight.settle(owner=not shared, waited=perf_counter() - waiting_since)
            if flight.waiters == 0 and not flight.task.done():
                if self._flights.get(flight_key) is flight:
                    del self._flights[flight_key]
                flight.task.cancel()
        # 모든 호출자가 decode한 사본을 받는다(첫 요청과 적중의 값 모양이 같다).
        return self._decode(payload), shared

    async def _load(
        self, key: str, loader: Callable[[], Awaitable[T]], generation: int,
    ) -> bytes:
        value = await loader()
        payload = self._encode(value)
        weight = sys.getsizeof(key) + sys.getsizeof(payload) + _ENTRY_OVERHEAD_BYTES
        if generation == self._generation and weight <= self._max_bytes and self._cacheable(value):
            payload = bytes(memoryview(payload))  # 남는 할당을 붙들지 않게 정확한 크기로 복사
            previous = self._entries.pop(key, None)
            if previous is not None:
                self._size -= previous.weight
            while self._entries and self._size + weight > self._max_bytes:
                _, evicted = self._entries.popitem(last=False)
                self._size -= evicted.weight
            self._entries[key] = _Entry(payload, self._clock() + self._ttl, weight)
            self._size += weight
        return payload
