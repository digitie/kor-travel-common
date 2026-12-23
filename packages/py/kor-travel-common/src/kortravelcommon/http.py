# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""공용 Dagster 조회의 압축·응답 크기·전체 대기 예산을 제한한다.

인증, URL 허용목록, GraphQL 계약과 재시도 여부는 소비자가 소유한다.
"""

from __future__ import annotations

import asyncio
import math
import socket
import time
from typing import TYPE_CHECKING, Any

import httpx

if TYPE_CHECKING:  # pragma: no cover
    from .ops.calllog import CallSink

DEFAULT_RESPONSE_LIMIT = 4 * 1024 * 1024
DEFAULT_TOTAL_TIMEOUT_SECONDS = 10.0
_CLEANUP_SECONDS = 0.05

# event loop는 task를 약하게만 붙잡는다. 늦은 정리가 도중에 사라지지 않게 한다.
_late_cleanups: set[asyncio.Task[None]] = set()


class BoundedResponseError(httpx.RequestError):
    """본문을 누적하기 전에 압축·크기 상한 위반을 알린다."""


async def bounded_request(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    *,
    max_response_bytes: int = DEFAULT_RESPONSE_LIMIT,
    total_timeout_seconds: float = DEFAULT_TOTAL_TIMEOUT_SECONDS,
    sink: CallSink | None = None,
    call_target: str | None = None,
    call_operation: str | None = None,
    **kwargs: Any,
) -> httpx.Response:
    """작은 plain HTTP 응답만 읽는다. redirect·자동 재시도는 허용하지 않는다.

    성공/오류 status 모두 같은 body cap을 갖는다. HTTP status와 JSON 의미 판정은
    호출자가 맡는다. 압축 헤더는 디코더가 body를 읽기 전에 거부한다. 소켓 timeout과
    별개인 전체 deadline으로 매번 조금씩 도착하는 응답도 무한 대기하지 않는다.
    정리는 50ms까지만 기다린다. 본문을 다 받았으면 정리가 늦거나 실패해도 응답을 돌려주고,
    그 연결은 다시 쓰지 않는다. 늦은 정리는 뒤에서 끝나 풀의 자리를 비운다.
    표준 HTTPX 또는 취소에 협조하는 transport만 지원하며 취소를 억제하는 임의 transport의
    종료는 보장할 수 없다. HTTPX auth flow와
    response hook는 허용하지 않으며 인증 header·client 수명은 소비자가 관리한다.

    `sink`(운영 호출 로그, `kortravelcommon.ops.calllog.CallSink`)를 주면 끝난 호출 하나를
    `instrument()` hook과 같은 모양으로 기록한다(hook 금지는 그대로 — 소유자 결정 Q7 A안).
    `call_target`은 그때 필수다. 기록 실패는 호출 결과에 영향을 주지 않는다.
    """
    if sink is not None and not call_target:
        raise ValueError("sink를 주면 call_target이 필요합니다.")
    if sink is None:
        return await _bounded_request(
            client, method, url, max_response_bytes=max_response_bytes,
            total_timeout_seconds=total_timeout_seconds, **kwargs,
        )
    from .ops.calllog import record_call

    started = time.time()
    try:
        response = await _bounded_request(
            client, method, url, max_response_bytes=max_response_bytes,
            total_timeout_seconds=total_timeout_seconds, **kwargs,
        )
    except BaseException as exc:
        # wait_for 타임아웃·run 종료로 취소된 호출(CancelledError)도 남긴다.
        if isinstance(exc, Exception | asyncio.CancelledError):
            record_call(
                sink, target=call_target, method=method, url=url, started=started,
                ended=time.time(), error=exc, operation=call_operation,
                result_code="CANCELLED" if isinstance(exc, asyncio.CancelledError) else None,
            )
        raise
    try:
        fields = {
            "url": response.request.url, "status": response.status_code,
            "bytes_in": len(response.content),
        }
    except Exception:
        fields = {"url": url}
    record_call(
        sink, target=call_target, method=method, started=started, ended=time.time(),
        operation=call_operation, **fields,
    )
    return response


async def _bounded_request(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    *,
    max_response_bytes: int,
    total_timeout_seconds: float,
    **kwargs: Any,
) -> httpx.Response:
    if type(max_response_bytes) is not int or max_response_bytes <= 0:
        raise ValueError("응답 상한은 양의 정수여야 합니다.")
    if (
        isinstance(total_timeout_seconds, bool)
        or not isinstance(total_timeout_seconds, (int, float))
        or not math.isfinite(total_timeout_seconds)
        or total_timeout_seconds <= 0
    ):
        raise ValueError("전체 timeout은 유한한 양수여야 합니다.")
    if client.event_hooks.get("response"):
        # response hook는 send(stream=True)에서도 cap 검사보다 먼저 본문을 읽을 수 있다.
        raise BoundedResponseError("응답 hook가 있는 client는 허용하지 않습니다.")
    if kwargs.pop("auth", None) is not None:
        raise BoundedResponseError("인증은 요청 header로 주입해야 합니다.")
    headers = httpx.Headers(kwargs.pop("headers", None))
    headers["Accept-Encoding"] = "identity"
    kwargs.pop("follow_redirects", None)
    request = client.build_request(method, url, headers=headers, **kwargs)
    released = _watch_release(request)
    response: httpx.Response | None = None
    completed = False
    try:
        async with asyncio.timeout(total_timeout_seconds):
            # 기본 DigestAuth 등은 중간 401 body를 cap 이전에 materialize한다.
            response = await client.send(request, auth=None, follow_redirects=False, stream=True)
            encoding = response.headers.get("content-encoding", "identity")
            if encoding.strip().lower() not in {"", "identity"}:
                raise BoundedResponseError("압축 응답은 허용하지 않습니다.", request=request)
            length = response.headers.get("content-length")
            if length is not None:
                try:
                    declared = int(length)
                except ValueError as exc:
                    raise BoundedResponseError(
                        "응답 길이 헤더가 올바르지 않습니다.", request=request
                    ) from exc
                if declared < 0 or declared > max_response_bytes:
                    raise BoundedResponseError("응답이 크기 상한을 초과했습니다.", request=request)
            content = bytearray()
            # Response.aiter_bytes는 EOF에서 aclose를 내부 await하므로 raw stream을
            # 직접 소비하고 close는 별도의 작은 예산으로 실행한다(identity만 허용).
            stream = response.stream
            if not isinstance(stream, httpx.AsyncByteStream):
                raise BoundedResponseError("비동기 응답 stream이 아닙니다.", request=request)
            async for chunk in stream:
                if len(content) + len(chunk) > max_response_bytes:
                    raise BoundedResponseError("응답이 크기 상한을 초과했습니다.", request=request)
                content.extend(chunk)
            completed = True
            return httpx.Response(
                response.status_code,
                headers=response.headers,
                content=bytes(content),
                request=request,
            )
    except TimeoutError as exc:
        raise httpx.ReadTimeout("응답 전체 대기 상한을 초과했습니다.", request=request) from exc
    finally:
        if response is not None and completed:
            await _finish(response, released)
        elif response is not None:
            # 읽기 예산과 별도로 정리에 최대 50ms를 허용한다. 소비자는 표준 HTTPX
            # transport 또는 취소에 협조하는 transport를 사용하고 client 수명을 관리한다.
            try:
                await asyncio.wait_for(response.aclose(), timeout=_CLEANUP_SECONDS)
            except Exception:
                # 본문 실패/외부 취소는 원래 예외를 보존한다. 소비자는 RequestError 뒤
                # client를 폐기하므로 이 경로를 정상 응답·재사용 가능 상태로 해석하지 않는다.
                pass


def _watch_release(request: httpx.Request) -> asyncio.Event:
    """연결이 이 요청에서 풀려나면 켜지는 표시. 그 뒤의 연결은 다음 요청의 것일 수 있다."""
    released = asyncio.Event()
    given = request.extensions.get("trace")

    async def trace(name: str, info: dict[str, Any]) -> None:
        if name == "http11.response_closed.complete":
            released.set()
        if given is not None:
            await given(name, info)

    request.extensions = {**request.extensions, "trace": trace}
    return released


async def _finish(response: httpx.Response, released: asyncio.Event) -> None:
    """다 받은 응답의 연결을 정리한다. 늦거나 실패하면 그 연결을 버린다."""
    # 정리를 취소하면 httpcore가 풀의 자리를 비우지 못한다. 기다리기만 그만두고 끝까지 돌게 둔다.
    task = asyncio.create_task(response.aclose())
    _late_cleanups.add(task)
    task.add_done_callback(_forget)
    done, _ = await asyncio.wait({task}, timeout=_CLEANUP_SECONDS)
    if (not done or task.cancelled() or task.exception() is not None) and not released.is_set():
        _disconnect(response)


def _forget(task: asyncio.Task[None]) -> None:
    _late_cleanups.discard(task)
    if not task.cancelled():
        task.exception()  # 읽어 두지 않으면 asyncio가 경고를 남긴다.


def _disconnect(response: httpx.Response) -> None:
    """소켓을 바로 끊는다. 풀은 끊긴 연결을 다음 요청에 주지 않고 닫는다."""
    stream = response.extensions.get("network_stream")
    # HTTP/2 연결은 다른 요청과 함께 쓴다.
    if stream is None or response.http_version == "HTTP/2":
        return
    try:
        raw = stream.get_extra_info("socket")
        # asyncio와 uvloop이 주는 소켓에는 `shutdown`이 없을 수 있어 같은 연결을 새로 연다.
        with socket.fromfd(raw.fileno(), raw.family, raw.type) as own:
            own.shutdown(socket.SHUT_RDWR)
    except Exception:
        return  # 이미 끊긴 연결이다.
