# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""아웃바운드 호출 로그(설계 §9.4, ADR-023 결정 4) — 관측만, 손실 허용.

- `instrument(client, target=..., sink=...)`: 일반 httpx client에 event hook을 단다(응답을 받은
  호출을 기록). 응답 없이 끝난 호출(timeout·연결 실패)까지 남기려면 client를 만들 때
  `CallLogTransport`/`AsyncCallLogTransport`로 감싼다(두 경로의 기록 모양은 같다).
- `kortravelcommon.http.bounded_request`는 hook 금지를 유지하고 `sink=` 인자로 같은 기록을
  낸다(소유자 결정 Q7 A안). hook이 달린 client는 `bounded_request`가 거절한다.
- `target`은 문자열 하나이거나 요청을 받아 이름을 돌려주는 함수다. 한 client로 여러 원천을
  부르는 앱은 `host_target({"googleapis.com": "youtube", ...})`처럼 요청 host로 정한다.
- `QueueCallSink`: 프로세스별 메모리 큐(상한 1024·batch 100·0.25초 flush·일시 오류 1회
  재시도). 넘치거나 DB가 실패하면 버리고 `dropped`로 센다 — 업무 호출을 느리게 하거나 실패시키지
  않는다. 재시도·circuit·timeout 정책은 넣지 않는다(ADR-020 #11).

본문은 저장하지 않는다. URL은 `ops.redaction`으로 가린 뒤 기록한다. 상관 키는 contextvar
(`request_id`·`run_id`·`step_key`)에서 읽는다. PinVi `api_call_logging`은 라이선스 gate(B1) 때문에
이식하지 않았고 설계 §9.4의 동작 명세로 새로 작성했다.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import threading
import time
import uuid
from collections import deque
from collections.abc import Awaitable, Callable, Mapping
from datetime import datetime, timedelta, timezone
from typing import Any, Protocol

import httpx

from .context import (  # noqa: F401 — 하위 호환 재수출(정의는 context 하나)
    bind_call_context,
    request_id_var,
    run_id_var,
    step_key_var,
    writing_var,
)
from .redaction import redact_text

__all__ = [
    "AsyncCallLogTransport",
    "CallLogTransport",
    "CallSink",
    "QueueCallSink",
    "bind_call_context",
    "build_call_record",
    "host_target",
    "instrument",
    "record_call",
    "record_error_count",
    "request_id_var",
    "run_id_var",
    "step_key_var",
]

logger = logging.getLogger("kortravelcommon.ops.calllog")

#: 기록 하나의 대상 이름 — 고정 문자열이거나 요청(`httpx.Request`)에서 정하는 함수.
CallTarget = str | Callable[[Any], str]
_MAX_TARGET = 200


def _target_of(target: CallTarget, request: Any) -> str:
    """대상 이름. 함수가 실패하거나 빈 값을 주면 `unknown`(기록을 버리지 않는다)."""
    if isinstance(target, str):
        return target
    try:
        name = target(request)
    except Exception:
        return "unknown"
    return name[:_MAX_TARGET] if isinstance(name, str) and name else "unknown"


def _ascii_host(host: str) -> str:
    """httpx가 보이는 꼴(소문자·IDNA punycode)로 맞춘다."""
    host = host.strip().strip(".").lower()
    try:
        return host.encode("idna").decode("ascii")
    except UnicodeError:
        return host


def host_target(
    hosts: Mapping[str, str], *, fallback: Callable[[str], str] | None = None
) -> Callable[[Any], str]:
    """요청 host로 대상 이름을 정하는 함수(`target=`에 준다).

    `hosts`는 `host 또는 상위 도메인 → 이름`이다. host가 그 값과 같거나 `.값`으로 끝나면 그 이름을
    쓰고, 겹치면 더 긴(구체적인) 도메인이 이긴다. 맞는 것이 없으면 `fallback(host)`, 없으면 host
    자체(소문자, 200자)다. host가 없으면 `unknown`. 경로·query·키는 이름에 들어가지 않는다.
    호출 host가 무한히 많은 앱(CDN·bucket별 presigned host)은 `fallback=lambda host: "other"`처럼
    묶어 대상 이름 수를 제한한다. 한글 도메인 키는 IDNA(punycode)로 맞춘다.
    """
    rules = sorted(
        ((_ascii_host(key), name) for key, name in hosts.items() if key.strip(". ")),
        key=lambda item: len(item[0]),
        reverse=True,
    )

    def resolve(request: Any) -> str:
        host = (getattr(getattr(request, "url", None), "host", "") or "").lower().rstrip(".")
        if not host:
            return "unknown"
        for suffix, name in rules:
            if host == suffix or host.endswith("." + suffix):
                return name
        return fallback(host) if fallback is not None else host[:_MAX_TARGET]

    return resolve

class CallSink(Protocol):
    def submit(self, record: dict[str, Any]) -> None:
        """기록 하나를 넘긴다. 막지 않고, 실패를 호출자에게 올리지 않는다."""


_KST = timezone(timedelta(hours=9), "KST")


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, _KST).isoformat(timespec="milliseconds")


def build_call_record(
    *,
    target: str,
    method: str,
    url: str,
    started: float,
    ended: float,
    status: int | None = None,
    bytes_in: int | None = None,
    error: BaseException | None = None,
    operation: str | None = None,
    result_code: str | None = None,
    attempt: int = 1,
) -> dict[str, Any]:
    """`ops_call_log` 한 행(설계 §9.2, `models.CallRecord`와 같은 모양)."""
    return {
        "call_id": "c_" + uuid.uuid4().hex,
        "direction": "outbound",
        "request_id": request_id_var.get(),
        "run_id": run_id_var.get(),
        "step_key": step_key_var.get(),
        "target": target,
        "operation": operation,
        "method": method.upper(),
        "url": redact_text(str(url)),  # 구조 유지 가림(userinfo·공인 IP host·query·경로)
        "status": status,
        "result_code": result_code,
        "duration_ms": max(0, int((ended - started) * 1000)),
        "bytes_in": bytes_in,
        "attempt": attempt,
        "error_class": None if error is None else _error_class(error),
        "started_at": _iso(started),
        "ended_at": _iso(ended),
    }


def _error_class(error: BaseException) -> str:
    return f"{type(error).__module__}.{type(error).__qualname__}"


_record_errors = 0
_record_errors_lock = threading.Lock()


def record_error_count() -> int:
    """기록을 만들거나(가림 포함) 넘기다 실패해 버린 호출 기록 수(프로세스 누계, 지표용).

    싱크의 `dropped`(큐 넘침)와 섞지 않는다."""
    return _record_errors


def _count_error(sink: Any) -> None:
    global _record_errors
    with _record_errors_lock:
        _record_errors += 1


def _quiet_debug(message: str) -> None:
    with contextlib.suppress(Exception):  # 로깅 필터가 던져도 호출 경로로 올리지 않는다
        logger.debug(message, exc_info=True)


def _safe_submit(sink: CallSink, record: dict[str, Any]) -> None:
    try:
        sink.submit(record)
    except Exception:  # 호출 로그 때문에 업무 호출이 실패하지 않는다
        _count_error(sink)
        _quiet_debug("호출 기록 제출 실패")


def record_call(
    sink: CallSink,
    *,
    operation_of: Callable[[Any], str | None] | None = None,
    request: Any = None,
    **fields: Any,
) -> None:
    """기록을 만들고(가림 포함) 넘긴다. 어떤 예외도 호출 경로로 올리지 않는다 — 세고 버린다.

    hook·transport·`bounded_request(sink=)`가 모두 이 한 함수를 거친다(PinVi #873: 가림 뒤 URL
    파싱 실패가 httpx hook 안에서 실제 아웃바운드 호출을 실패시킨 사고).
    """
    try:
        if operation_of is not None and request is not None:
            fields["operation"] = operation_of(request)
        record = build_call_record(**fields)
    except Exception:
        _count_error(sink)
        _quiet_debug("호출 기록 생성 실패")
        return
    _safe_submit(sink, record)


def _content_length(headers: Any) -> int | None:
    value = headers.get("content-length")
    try:
        return int(value) if value is not None else None
    except ValueError:
        return None


_CANCELLED = (asyncio.CancelledError,)


class _Tracker:
    """응답 하나의 기록을 본문이 끝난 시점에 한 번만 확정한다(다운로드 시간·실제 바이트 포함).

    - 본문을 끝까지 읽음 → status 그대로, `bytes_in` = 실제 받은 바이트.
    - 읽는 중 예외(끊김·timeout·취소) → 그 예외를 `error_class`로, `result_code`
      `BODY_INCOMPLETE`(취소면 `CANCELLED`) — 200이 성공으로 남지 않는다.
    - 일부를 읽고 닫음(호출자가 스트림을 버림) → `BODY_INCOMPLETE`. 한 조각도 읽지 않고 닫음(HEAD·
      204·뒤 hook의 `raise_for_status`)은 헤더 시점 기록(`bytes_in` = Content-Length).
    - `send(stream=True)`로 받고 닫지 않은 응답은 기록되지 않는다(httpx 규약대로 닫아야 한다).
    """

    def __init__(self, emit: Callable[..., None], response: Any) -> None:
        self._emit = emit
        self._status = getattr(response, "status_code", None)
        self._declared = _content_length(getattr(response, "headers", {}))
        self.bytes = 0
        self.chunks = 0
        self.done = False

    def chunk(self, data: bytes) -> None:
        self.chunks += 1
        self.bytes += len(data)

    def finish(self, error: BaseException | None = None, *, complete: bool) -> None:
        if self.done:
            return
        self.done = True
        if isinstance(error, GeneratorExit):  # 소비자가 반복을 멈췄다 — 오류가 아니다
            error = None
        if error is None and not complete and self.chunks == 0:
            # 한 조각도 안 읽고 닫음(HEAD·204·뒤 hook의 raise_for_status) — 헤더 시점 기록
            self._emit(status=self._status, bytes_in=self._declared)
            return
        code = None
        if error is not None:
            code = "CANCELLED" if isinstance(error, _CANCELLED) else "BODY_INCOMPLETE"
        elif not complete:
            code = "BODY_INCOMPLETE"
        self._emit(status=self._status, bytes_in=self.bytes, error=error, result_code=code)


class _SyncStream(httpx.SyncByteStream):
    def __init__(self, inner: Any, tracker: _Tracker) -> None:
        self._inner, self._tracker = inner, tracker

    def __iter__(self) -> Any:
        try:
            for data in self._inner:
                self._tracker.chunk(data)
                yield data
        except BaseException as exc:
            self._tracker.finish(exc, complete=False)
            raise
        self._tracker.finish(complete=True)

    def close(self) -> None:
        try:
            close = getattr(self._inner, "close", None)
            if close is not None:
                close()
        finally:
            self._tracker.finish(complete=False)


class _AsyncStream(httpx.AsyncByteStream):
    def __init__(self, inner: Any, tracker: _Tracker) -> None:
        self._inner, self._tracker = inner, tracker

    async def __aiter__(self) -> Any:
        try:
            async for data in self._inner:
                self._tracker.chunk(data)
                yield data
        except BaseException as exc:
            self._tracker.finish(exc, complete=False)
            raise
        self._tracker.finish(complete=True)

    async def aclose(self) -> None:
        try:
            aclose = getattr(self._inner, "aclose", None)
            if aclose is not None:
                await aclose()
        finally:
            self._tracker.finish(complete=False)


def _wrap_stream(response: Any, emit: Callable[..., None], *, is_async: bool) -> bool:
    """응답 본문 스트림을 기록 래퍼로 감싼다. 못 감싸면 False(헤더 시점 기록으로 대신).

    `httpx.ByteStream`(이미 메모리에 있는 본문)은 동기·비동기 둘 다라 client 종류로 고른다."""
    try:
        try:
            content = response.content  # 이미 메모리에 읽힌 본문(transport가 다 읽어 줌)
        except httpx.ResponseNotRead:
            content = None
        if content is not None:
            # 이미 읽힌 본문: 전송 바이트(압축 그대로)는 Content-Length, 없으면 본문 길이
            declared = _content_length(response.headers)
            emit(status=response.status_code,
                 bytes_in=declared if declared is not None else len(content))
            return True
        tracker = _Tracker(emit, response)
        stream = response.stream
        if is_async and isinstance(stream, httpx.AsyncByteStream):
            response.stream = _AsyncStream(stream, tracker)
        elif not is_async and isinstance(stream, httpx.SyncByteStream):
            response.stream = _SyncStream(stream, tracker)
        else:
            return False
        return True
    except Exception:
        return False


def instrument(
    client: Any,
    *,
    target: CallTarget,
    sink: CallSink,
    operation_of: Callable[[Any], str | None] | None = None,
) -> Any:
    """`httpx.Client`·`AsyncClient`에 request·response hook을 단다(같은 client를 돌려준다).

    기록은 응답 본문이 끝난 시점에 확정한다(다운로드 시간·실제 바이트, 읽다 끊기면
    `BODY_INCOMPLETE`). 응답 없는 실패(연결 실패·timeout·취소)는 transport 래퍼를 쓴다.
    """
    is_async = isinstance(client, httpx.AsyncClient)

    def on_request(request: httpx.Request) -> None:
        try:
            request.extensions["kt_call_started"] = time.time()
        except Exception:
            _count_error(sink)

    def on_response(response: httpx.Response) -> None:
        try:
            request = response.request
            started = request.extensions.get("kt_call_started", time.time())
            base = {"target": _target_of(target, request), "method": request.method,
                    "url": request.url, "started": started}
        except Exception:
            _count_error(sink)
            return

        def emit(**result: Any) -> None:
            record_call(sink, operation_of=operation_of, request=request, ended=time.time(),
                        **base, **result)

        if not _wrap_stream(response, emit, is_async=is_async):
            emit(status=getattr(response, "status_code", None),
                 bytes_in=_content_length(response.headers))

    if is_async:

        async def a_request(request: httpx.Request) -> None:
            on_request(request)

        async def a_response(response: httpx.Response) -> None:
            on_response(response)

        client.event_hooks["request"].append(a_request)
        client.event_hooks["response"].append(a_response)
    else:
        client.event_hooks["request"].append(on_request)
        client.event_hooks["response"].append(on_response)
    return client


class _TransportMixin:
    _is_async: bool

    def __init__(
        self,
        inner: Any,
        *,
        target: CallTarget,
        sink: CallSink,
        operation_of: Callable[[Any], str | None] | None = None,
    ) -> None:
        self._inner = inner
        self._target = target
        self._sink = sink
        self._operation_of = operation_of

    def _record(
        self, request: Any, started: float, response: Any = None, error: Any = None
    ) -> None:
        """응답이 있으면 본문이 끝날 때, 없으면(예외·취소) 지금 기록한다."""
        try:
            base = {"target": _target_of(self._target, request), "method": request.method,
                    "url": request.url, "started": started}
        except Exception:
            _count_error(self._sink)
            return

        def emit(**result: Any) -> None:
            record_call(self._sink, operation_of=self._operation_of, request=request,
                        ended=time.time(), **base, **result)

        if response is None:
            emit(error=error, result_code="CANCELLED" if isinstance(error, _CANCELLED) else None)
        elif not _wrap_stream(response, emit, is_async=self._is_async):
            emit(status=response.status_code, bytes_in=_content_length(response.headers))


class CallLogTransport(_TransportMixin, httpx.BaseTransport):
    """응답 없는 실패(timeout 등)까지 기록하는 동기 transport 래퍼."""

    _is_async = False

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        started = time.time()
        try:
            response = self._inner.handle_request(request)
        except BaseException as exc:  # KeyboardInterrupt 등도 기록하고 그대로 올린다
            self._record(request, started, error=exc)
            raise
        self._record(request, started, response=response)
        return response

    def close(self) -> None:
        self._inner.close()


class AsyncCallLogTransport(_TransportMixin, httpx.AsyncBaseTransport):
    """응답 없는 실패(timeout 등)까지 기록하는 비동기 transport 래퍼."""

    _is_async = True

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        started = time.time()
        try:
            response = await self._inner.handle_async_request(request)
        except BaseException as exc:  # wait_for 타임아웃·run 종료의 CancelledError도 기록
            self._record(request, started, error=exc)
            raise
        self._record(request, started, response=response)
        return response

    async def aclose(self) -> None:
        await self._inner.aclose()


class QueueCallSink:
    """손실 허용 비동기 배치 싱크. `writer(records)`가 앱 DB에 INSERT한다(앱 소유)."""

    def __init__(
        self,
        writer: Callable[[list[dict[str, Any]]], Awaitable[None]],
        *,
        max_queue: int = 1024,
        batch: int = 100,
        flush_seconds: float = 0.25,
    ) -> None:
        self._writer = writer
        self._queue: deque[dict[str, Any]] = deque()
        self._max = max_queue
        self._batch = batch
        self._flush = flush_seconds
        self._wake: asyncio.Event | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._task: asyncio.Task[None] | None = None
        self._closed = False
        self.dropped = 0
        self.written = 0

    def submit(self, record: dict[str, Any]) -> None:
        """어느 스레드에서 불러도 된다(deque append). 깨우기는 이벤트 루프 스레드에서만 —
        다른 스레드의 기록은 주기 flush가 가져간다."""
        if self._closed or len(self._queue) >= self._max:
            self.dropped += 1
            return
        self._queue.append(record)
        if self._wake is not None and len(self._queue) >= self._batch:
            try:
                running = asyncio.get_running_loop()
            except RuntimeError:
                running = None
            if running is not None and running is self._loop:
                self._wake.set()

    def start(self) -> None:
        """두 번 불러도 task는 하나다."""
        if self._task is None or self._task.done():
            self._closed = False
            self._loop = asyncio.get_running_loop()
            self._wake = asyncio.Event()
            self._task = asyncio.create_task(self._run(), name="kt-ops-calllog")

    async def stop(self, *, timeout: float = 5.0) -> None:
        """작업자 대기와 마지막 저장에 같은 제한 시간을 적용하고 미저장 기록을 센다."""
        self._closed = True
        task, self._task = self._task, None
        try:
            async with asyncio.timeout(timeout):
                if task is not None:
                    if self._wake is not None:
                        self._wake.set()
                    try:
                        await task
                    except asyncio.CancelledError:
                        current = asyncio.current_task()
                        if current is not None and current.cancelling():
                            raise
                await self.flush()
        except TimeoutError:
            self.dropped += len(self._queue)
            self._queue.clear()

    async def flush(self) -> None:
        reset_to = writing_var.set(True)
        try:
            while self._queue:
                n = min(self._batch, len(self._queue))
                records = [self._queue.popleft() for _ in range(n)]
                for attempt in range(2):
                    try:
                        await self._writer(records)
                        self.written += len(records)
                        break
                    except asyncio.CancelledError:
                        self._queue.extendleft(reversed(records))  # 취소돼도 잃지 않는다
                        raise
                    except Exception:
                        if attempt == 1:
                            await self._write_one_by_one(records)
        finally:
            writing_var.reset(reset_to)

    async def _write_one_by_one(self, records: list[dict[str, Any]]) -> None:
        """묶음이 두 번 실패하면 한 건씩 — 직렬화 불가 기록 하나가 묶음 전체를 버리지 않게."""
        if len(records) == 1:
            self.dropped += 1
            logger.warning("기록 1건을 버림", exc_info=True)
            return
        for index, record in enumerate(records):
            try:
                await self._writer([record])
                self.written += 1
            except asyncio.CancelledError:
                self._queue.extendleft(reversed(records[index:]))
                raise
            except Exception:
                self.dropped += 1
                logger.warning("기록 1건을 버림", exc_info=True)

    async def _run(self) -> None:
        assert self._wake is not None
        while not self._closed:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._wake.wait(), timeout=self._flush)
            self._wake.clear()
            await self.flush()
