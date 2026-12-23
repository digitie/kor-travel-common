# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""압축 폭주·chunked 누적·trickle 응답과 오류 응답의 동일 상한을 검증한다."""

import asyncio

import httpx
import pytest

from kortravelcommon.http import BoundedResponseError, bounded_request


class Chunks(httpx.AsyncByteStream):
    def __init__(self, chunks, delay=0):
        self.chunks = chunks
        self.delay = delay
        self.reads = 0
        self.closed = False

    async def __aiter__(self):
        for chunk in self.chunks:
            self.reads += 1
            if self.delay:
                await asyncio.sleep(self.delay)
            yield chunk

    async def aclose(self):
        self.closed = True


def run(stream, *, headers=None, status=200, **options):
    async def request():
        def handler(req):
            assert req.headers["Accept-Encoding"] == "identity"
            return httpx.Response(status, stream=stream, headers=headers)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await bounded_request(client, "POST", "http://example.test/graphql", **options)

    return asyncio.run(request())


def test_chunked_limit_and_close():
    stream = Chunks([b"x" * 65536] * 100)
    with pytest.raises(BoundedResponseError, match="크기 상한"):
        run(stream, max_response_bytes=65536)
    assert stream.reads == 2 and stream.closed


@pytest.mark.parametrize("encoding", ["gzip", "br", "deflate", "gzip, identity"])
def test_compression_rejected_before_decode(encoding):
    stream = Chunks([b"invalid compressed payload"])
    with pytest.raises(BoundedResponseError, match="압축"):
        run(stream, headers={"Content-Encoding": encoding})
    assert stream.reads == 0 and stream.closed


@pytest.mark.parametrize("length", ["100000000", "-1", "bad"])
def test_declared_size_rejected_before_read(length):
    stream = Chunks([b"x"])
    with pytest.raises(BoundedResponseError):
        run(stream, headers={"Content-Length": length})
    assert stream.reads == 0 and stream.closed


def test_trickle_response_has_total_deadline():
    stream = Chunks([b"x"] * 100, delay=0.02)
    with pytest.raises(httpx.ReadTimeout, match="전체 대기"):
        run(stream, total_timeout_seconds=0.06)
    assert stream.reads < 100 and stream.closed


def test_error_status_is_returned_with_same_size_bound():
    response = run(Chunks([b'{"error":"unauthorized"}']), status=401)
    assert response.status_code == 401 and response.json()["error"] == "unauthorized"
    with pytest.raises(BoundedResponseError):
        run(Chunks([b"x" * 65536] * 2), status=500, max_response_bytes=65536)


def test_redirect_is_not_followed():
    response = run(Chunks([b""]), status=302, headers={"Location": "http://other.test"})
    assert response.status_code == 302


@pytest.mark.parametrize("value", [0, -1, True, 1.5])
def test_invalid_body_limit(value):
    with pytest.raises(ValueError):
        run(Chunks([]), max_response_bytes=value)


@pytest.mark.parametrize("value", [0, -1, True, float("nan"), float("inf")])
def test_invalid_total_deadline(value):
    with pytest.raises(ValueError):
        run(Chunks([]), total_timeout_seconds=value)


def test_digest_challenge_does_not_read_unbounded_intermediate_response():
    stream = Chunks([b"x" * 65536] * 100)
    calls = 0

    async def request():
        def handler(req):
            nonlocal calls
            calls += 1
            return httpx.Response(
                401,
                headers={
                    "WWW-Authenticate": (
                        'Digest realm="test", nonce="abc", qop="auth", algorithm=MD5'
                    )
                },
                stream=stream,
            )

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler), auth=httpx.DigestAuth("admin", "test")
        ) as client:
            return await bounded_request(
                client, "GET", "http://example.test", max_response_bytes=1024
            )

    with pytest.raises(BoundedResponseError):
        asyncio.run(request())
    assert calls == 1 and stream.reads == 1 and stream.closed


def test_response_hook_cannot_read_body_before_cap():
    called = False

    async def hook(response):
        nonlocal called
        called = True
        await response.aread()

    async def request():
        async with httpx.AsyncClient(event_hooks={"response": [hook]}) as client:
            await bounded_request(client, "GET", "http://example.test")

    with pytest.raises(BoundedResponseError, match="hook"):
        asyncio.run(request())
    assert not called


def test_slow_cooperative_cleanup_has_separate_bounded_budget():
    import time

    class SlowClose(Chunks):
        async def aclose(self):
            await asyncio.sleep(1)
            self.closed = True

    stream = SlowClose([b"x"] * 100, delay=0.02)
    start = time.monotonic()
    with pytest.raises(httpx.ReadTimeout) as caught:
        run(stream, total_timeout_seconds=0.04)
    assert caught.value.request.url == "http://example.test/graphql"
    assert time.monotonic() - start < 0.25


def test_complete_response_is_returned_even_if_cleanup_is_late():
    import time

    class SlowClose(Chunks):
        async def aclose(self):
            await asyncio.sleep(1)
            self.closed = True

    stream = SlowClose([b"{}"])
    start = time.monotonic()
    assert run(stream).json() == {}
    assert time.monotonic() - start < 0.5
    assert not stream.closed


@pytest.mark.parametrize("body_delay", [0, 0.02])
def test_raw_cleanup_exception_keeps_the_result_of_the_request(body_delay):
    class BrokenClose(Chunks):
        async def aclose(self):
            raise OSError("synthetic transport cleanup failure")

    stream = BrokenClose([b"{}"], delay=body_delay)
    if body_delay:
        with pytest.raises(httpx.ReadTimeout):
            run(stream, total_timeout_seconds=0.01)
    else:
        assert run(stream, total_timeout_seconds=1).content == b"{}"


def test_cancel_during_cleanup_is_not_swallowed():
    class SlowClose(Chunks):
        async def aclose(self):
            closing.set()
            await asyncio.sleep(1)

    async def scenario():
        transport = httpx.MockTransport(lambda _: httpx.Response(200, stream=SlowClose([b"{}"])))
        async with httpx.AsyncClient(transport=transport) as client:
            task = asyncio.create_task(bounded_request(client, "GET", "http://example.test"))
            await closing.wait()
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task

    closing = asyncio.Event()
    asyncio.run(scenario())


class Server:
    """연결을 유지하는 서버. 요청마다 몇 번째 연결인지 답하고 끊긴 연결을 센다."""

    def __init__(self):
        self.opened = 0
        self.closed = 0

    async def __call__(self, reader, writer):
        self.opened += 1
        body = str(self.opened).encode()
        while True:
            try:
                head = await reader.readuntil(b"\r\n\r\n")
            except (asyncio.IncompleteReadError, ConnectionError):
                break
            if b"/chunked" in head:
                writer.write(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n14\r\n")
                writer.write(b"x" * 20 + b"\r\n")
                continue
            if b"/declared" in head or b"/hang" in head:
                writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 20\r\n\r\n")
                continue
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n%s" % (len(body), body))
        self.closed += 1
        writer.close()


async def _with_pool(scenario):
    server = Server()
    async with await asyncio.start_server(server, "127.0.0.1", 0) as listening:
        url = f"http://127.0.0.1:{listening.sockets[0].getsockname()[1]}/"
        limits = httpx.Limits(max_connections=1, max_keepalive_connections=1)
        async with httpx.AsyncClient(limits=limits, timeout=2, trust_env=False) as client:
            result = await scenario(client, url)
            for _ in range(100):
                if server.closed >= server.opened - 1:
                    break
                await asyncio.sleep(0.01)
            return result, server.opened, server.closed


def _slow_close(monkeypatch, seconds):
    from httpcore._async.http11 import AsyncHTTP11Connection

    original = AsyncHTTP11Connection._response_closed

    async def slow(self):
        await asyncio.sleep(seconds)
        await original(self)

    monkeypatch.setattr(AsyncHTTP11Connection, "_response_closed", slow)


async def _six(client, url):
    async def one():
        return (await bounded_request(client, "GET", url)).text

    one_by_one = [await one() for _ in range(3)]
    return one_by_one + await asyncio.gather(one(), one(), one())


@pytest.mark.parametrize("loop", ["asyncio", "uvloop"])
def test_connection_with_late_cleanup_is_dropped_and_frees_its_place(monkeypatch, loop):
    # 자리가 하나뿐인 풀이다. 버린 연결이 자리를 붙잡으면 다음 요청이 PoolTimeout이다.
    # 그 연결을 다시 쓰면 번호가 같다.
    _slow_close(monkeypatch, 0.12)
    factory = pytest.importorskip("uvloop").new_event_loop if loop == "uvloop" else None
    with asyncio.Runner(loop_factory=factory) as runner:
        result, opened, closed = runner.run(_with_pool(_six))
    assert sorted(result) == ["1", "2", "3", "4", "5", "6"]
    assert opened == 6 and closed >= 5


@pytest.mark.parametrize("path", ["declared", "chunked", "hang", "cancel"])
def test_failed_request_with_late_cleanup_frees_its_place(monkeypatch, path):
    """거절, 시간 초과, 취소의 결과는 그대로이고 다음 요청이 새 연결로 간다."""
    _slow_close(monkeypatch, 0.12)

    async def scenario(client, url):
        if path == "cancel":
            task = asyncio.create_task(bounded_request(client, "GET", f"{url}hang"))
            await asyncio.sleep(0.05)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        elif path == "hang":
            with pytest.raises(httpx.ReadTimeout, match="전체 대기"):
                await bounded_request(client, "GET", f"{url}hang", total_timeout_seconds=0.05)
        else:
            with pytest.raises(BoundedResponseError, match="크기 상한"):
                await bounded_request(client, "GET", f"{url}{path}", max_response_bytes=10)
        return (await bounded_request(client, "GET", url)).text

    assert asyncio.run(_with_pool(scenario)) == ("2", 2, 1)


def test_connection_with_timely_cleanup_is_reused(monkeypatch):
    _slow_close(monkeypatch, 0)
    result, opened, _ = asyncio.run(_with_pool(_six))
    assert result == ["1"] * 6 and opened == 1


def test_connection_already_given_to_the_next_request_is_not_dropped(monkeypatch):
    # 연결은 이미 풀려 다음 요청이 쓸 수 있고 풀의 나머지 정리만 늦은 때다.
    from httpcore import AsyncConnectionPool

    original = AsyncConnectionPool._close_connections

    async def slow(self, closing):
        await asyncio.sleep(0.12)
        await original(self, closing)

    monkeypatch.setattr(AsyncConnectionPool, "_close_connections", slow)
    result, opened, _ = asyncio.run(_with_pool(_six))
    assert result == ["1"] * 6 and opened == 1


def test_trace_given_by_the_caller_still_runs():
    seen = []

    async def trace(name, info):
        seen.append(name)

    async def scenario(client, url):
        return await bounded_request(client, "GET", url, extensions={"trace": trace})

    asyncio.run(_with_pool(scenario))
    assert "http11.response_closed.complete" in seen
