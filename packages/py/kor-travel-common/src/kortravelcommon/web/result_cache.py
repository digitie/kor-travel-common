# SPDX-License-Identifier: GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-geo@fa8f1e7b src/kortravelgeo/infra/result_cache.py
# Modified: 2026-12-17 — 직렬화·캐시 가능 판정·관측을 주입받고 release 포함 키 생성기를 더했다.
"""release로 키를 나누는 프로세스 안 응답 캐시(바이트 예산 LRU + 같은 키 동시 적재 합치기).

- **키에 serving release를 넣는다**(:func:`cache_key`). 데이터·코드 release가 바뀌면 옛 결과를
  비우지 않아도 다시 읽히지 않는다. 키에는 결과를 바꾸는 질의 옵션도 모두 넣는다.
- **바이트 예산**: 인코딩한 bytes·키·항목 고정 부담을 센다. 넘으면 오래된 것부터 버린다. 예산보다
  큰 결과는 저장하지 않는다. ``max_bytes=0``이면 캐시를 쓰지 않는다(bypass).
- **합치기**: 같은 키를 동시에 적재하면 한 번만 부른다. 기다리던 요청이 모두 끊기면 적재를
  취소한다. 동시 적재 수가 ``max_in_flight``를 넘으면 합치지 않고 바로 부른다(bypass).
- **결과 격리**: 항목은 bytes로 두고 꺼낼 때마다 새로 decode한다. 처음 적재한 요청도 decode한 값을
  받는다(적중과 값 모양이 같다). 적재는 빈 문맥에서 돈다 — 요청 관측·읽기 마감을 물려받지 않는다.
- 캐시를 쓰지 않는 경우(``max_bytes=0``·동시 적재 상한 초과 bypass)는 loader 값을 그대로 준다.
- ``cacheable(value)``가 거짓인 결과(일시 장애로 줄어든 답 등)는 저장하지 않는다.
- :meth:`ResultCache.clear`는 진행 중 적재 결과가 저장되지 않게 세대를 올린다.

event loop 하나에서만 쓴다. 여러 worker는 각자 캐시를 갖는다.
"""

from __future__ import annotations

import asyncio
import contextvars
import hashlib
import json
import sys
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Generic, Literal, TypeVar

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
    waiters: int = 0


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
            task = asyncio.get_running_loop().create_task(
                self._load(key, loader, self._generation), context=contextvars.Context(),
            )
            flight = _Flight(task)
            self._flights[flight_key] = flight
            self._tasks.add(task)

            def finished(done: asyncio.Task[bytes], f: _Flight = flight) -> None:
                self._tasks.discard(done)
                if self._flights.get(flight_key) is f:
                    del self._flights[flight_key]
                if not done.cancelled():
                    done.exception()  # 기다리던 요청이 모두 끊겨도 경고를 남기지 않는다.

            task.add_done_callback(finished)
        self._emit("coalesced" if shared else "miss")
        flight.waiters += 1
        try:
            payload = await asyncio.shield(flight.task)
        finally:
            flight.waiters -= 1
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
