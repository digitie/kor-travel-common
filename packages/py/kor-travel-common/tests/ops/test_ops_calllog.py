# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""호출 로그 훅·transport 래퍼·`bounded_request(sink=)`·손실 허용 큐 시험."""

from __future__ import annotations

import asyncio

import httpx
import pytest

from kortravelcommon.http import BoundedResponseError, bounded_request
from kortravelcommon.ops.calllog import (
    AsyncCallLogTransport,
    CallLogTransport,
    QueueCallSink,
    bind_call_context,
    build_call_record,
    instrument,
)

pytestmark = pytest.mark.anyio


class ListSink:
    def __init__(self) -> None:
        self.records: list[dict] = []

    def submit(self, record: dict) -> None:
        self.records.append(record)


class BrokenSink:
    def submit(self, record: dict) -> None:
        raise RuntimeError("sink down")


def _handler(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/boom":
        raise httpx.ConnectTimeout("timeout", request=request)
    return httpx.Response(429 if request.url.path == "/quota" else 200, content=b"abcd")


def test_instrument_sync_records_response_with_redacted_url() -> None:
    sink = ListSink()
    client = instrument(
        httpx.Client(transport=httpx.MockTransport(_handler)),
        target="data-go-kr", sink=sink, operation_of=lambda r: r.url.path.strip("/"),
    )
    with bind_call_context(request_id="req-1", run_id="run-1", step_key="fetch"):
        client.get("https://apis.test/quota?serviceKey=SECRET&nx=60")
    client.get("https://apis.test/ok")
    first, second = sink.records
    assert first["status"] == 429 and first["target"] == "data-go-kr"
    assert first["operation"] == "quota" and first["bytes_in"] == 4
    assert "SECRET" not in first["url"] and "serviceKey=[REDACTED]" in first["url"]
    assert (first["request_id"], first["run_id"], first["step_key"]) == ("req-1", "run-1", "fetch")
    assert second["request_id"] is None  # contextvar가 블록 밖에서 되돌아간다
    assert first["started_at"].endswith("+09:00") and first["call_id"].startswith("c_")


async def test_instrument_async_and_broken_sink_never_fails_call() -> None:
    sink = ListSink()
    client = instrument(httpx.AsyncClient(transport=httpx.MockTransport(_handler)),
                        target="t", sink=sink)
    r = await client.get("https://h.test/ok")
    assert r.status_code == 200 and sink.records[0]["status"] == 200
    broken = instrument(httpx.AsyncClient(transport=httpx.MockTransport(_handler)),
                        target="t", sink=BrokenSink())
    assert (await broken.get("https://h.test/ok")).status_code == 200


async def test_transport_wrappers_record_failures_without_response() -> None:
    sink = ListSink()
    sync = httpx.Client(transport=CallLogTransport(httpx.MockTransport(_handler), target="t",
                                                   sink=sink))
    with pytest.raises(httpx.ConnectTimeout):
        sync.get("https://h.test/boom?token=abc")
    rec = sink.records[-1]
    assert rec["status"] is None and rec["error_class"] == "httpx.ConnectTimeout"
    assert "abc" not in rec["url"]
    client = httpx.AsyncClient(
        transport=AsyncCallLogTransport(httpx.MockTransport(_handler), target="t", sink=sink)
    )
    assert (await client.get("https://h.test/ok")).status_code == 200
    assert sink.records[-1]["status"] == 200


async def test_bounded_request_sink_keeps_hook_ban() -> None:
    sink = ListSink()
    client = httpx.AsyncClient(transport=httpx.MockTransport(_handler))
    r = await bounded_request(client, "GET", "https://h.test/ok?key=VW", sink=sink,
                              call_target="vworld", call_operation="search")
    assert r.content == b"abcd"
    assert sink.records[-1]["bytes_in"] == 4 and sink.records[-1]["operation"] == "search"
    assert "VW" not in sink.records[-1]["url"]
    with pytest.raises(httpx.ConnectTimeout):
        await bounded_request(client, "GET", "https://h.test/boom", sink=sink, call_target="v")
    assert sink.records[-1]["error_class"] == "httpx.ConnectTimeout"
    with pytest.raises(ValueError):
        await bounded_request(client, "GET", "https://h.test/ok", sink=sink)
    hooked = instrument(httpx.AsyncClient(transport=httpx.MockTransport(_handler)),
                        target="t", sink=sink)
    with pytest.raises(BoundedResponseError):  # Q7 A안: hook 금지 유지
        await bounded_request(hooked, "GET", "https://h.test/ok")


async def test_queue_sink_drops_on_overflow_and_retries_once() -> None:
    written: list[list[dict]] = []
    calls = {"n": 0}

    async def flaky(records: list[dict]) -> None:
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("일시 오류")
        written.append(records)

    sink = QueueCallSink(flaky, max_queue=5, batch=2, flush_seconds=0.01)
    for i in range(7):
        sink.submit({"i": i})
    assert sink.dropped == 2
    sink.start()
    await asyncio.sleep(0.1)
    await sink.stop()
    assert [r["i"] for batch in written for r in batch] == [0, 1, 2, 3, 4]
    assert sink.written == 5

    async def down(records: list[dict]) -> None:
        raise RuntimeError("DB down")

    dead = QueueCallSink(down, batch=10)
    dead.submit({"i": 1})
    await dead.flush()
    assert dead.dropped == 1 and dead.written == 0


def test_call_record_redacts_userinfo_and_bot_token_path() -> None:
    """리뷰 B-1: query만이 아니라 userinfo·Telegram bot token 경로도 저장 전에 가린다."""
    from kortravelcommon.ops.calllog import build_call_record

    rec = build_call_record(target="telegram", method="post",
                            url="https://u:pw@api.example.test/bot123:AAbb/sendMessage?x=1",
                            started=0, ended=1)
    assert "pw" not in rec["url"] and "AAbb" not in rec["url"]


@pytest.mark.parametrize("start_worker", [False, True])
async def test_queue_sink_stop_budgets_all_pending_writes(start_worker: bool) -> None:
    started = asyncio.Event()

    async def blocked_writer(_records: list[dict]) -> None:
        started.set()
        await asyncio.Event().wait()

    sink = QueueCallSink(blocked_writer, batch=1)
    if start_worker:
        sink.start()
    sink.submit({"i": 1})
    sink.submit({"i": 2})
    if start_worker:
        await asyncio.wait_for(started.wait(), timeout=1)

    await asyncio.wait_for(sink.stop(timeout=0.02), timeout=1)

    assert sink.dropped == 2
    assert sink.written == 0
    await sink.stop(timeout=0.02)
    assert sink.dropped == 2


async def test_cancelling_stop_preserves_pending_records_and_propagates_cancellation() -> None:
    started = asyncio.Event()
    release = asyncio.Event()
    written: list[dict] = []

    async def writer(records: list[dict]) -> None:
        started.set()
        await release.wait()
        written.extend(records)

    sink = QueueCallSink(writer)
    sink.submit({"i": 1})
    stopping = asyncio.create_task(sink.stop())
    await asyncio.wait_for(started.wait(), timeout=1)
    stopping.cancel()
    with pytest.raises(asyncio.CancelledError):
        await stopping

    assert sink.dropped == 0
    release.set()
    await sink.stop()
    assert written == [{"i": 1}]
    assert sink.written == 1


async def test_queue_sink_stop_drains_and_counts_after_close() -> None:
    """리뷰 A-5: stop은 남은 기록을 비우고 멈춘 뒤 제출은 dropped. start는 두 번 불러도 하나."""
    written: list[dict] = []

    async def slow(records: list[dict]) -> None:
        await asyncio.sleep(0.05)
        written.extend(records)

    sink = QueueCallSink(slow, batch=2, flush_seconds=10)
    sink.start()
    sink.start()
    for i in range(5):
        sink.submit({"i": i})
    await sink.stop()
    assert [r["i"] for r in written] == [0, 1, 2, 3, 4]
    sink.submit({"i": 9})
    assert sink.dropped == 1


class RaisingSink:
    def __init__(self) -> None:
        self.dropped = 0

    def submit(self, record: dict) -> None:
        raise ValueError("sink 고장")


async def test_record_failures_never_break_http_calls(monkeypatch) -> None:
    """PinVi #873: 가림·기록 생성·제출 중 어떤 예외도 실제 HTTP 호출을 실패시키지 않는다."""
    import kortravelcommon.ops.calllog as calllog

    def boom(_url: str) -> str:
        raise ValueError("가림 실패")

    before = calllog.record_error_count()
    monkeypatch.setattr(calllog, "redact_text", boom)
    sink = ListSink()
    sync = instrument(httpx.Client(transport=httpx.MockTransport(_handler)), target="t",
                      sink=sink, operation_of=lambda r: 1 / 0)
    assert sync.get(f"https://{PRIVATE_A}/ok").status_code == 200
    aclient = instrument(httpx.AsyncClient(transport=httpx.MockTransport(_handler)),
                         target="t", sink=sink)
    assert (await aclient.get("https://203.0.113.8/ok")).status_code == 200
    wrapped = httpx.Client(transport=CallLogTransport(httpx.MockTransport(_handler), target="t",
                                                      sink=sink))
    assert wrapped.get("https://h.test/ok").status_code == 200
    with pytest.raises(httpx.ConnectTimeout):  # 원래 예외만 올라온다(기록 예외가 아니라)
        wrapped.get("https://h.test/boom")
    r = await bounded_request(httpx.AsyncClient(transport=httpx.MockTransport(_handler)), "GET",
                              "https://h.test/ok", sink=sink, call_target="t")
    assert r.status_code == 200
    assert sink.records == [] and calllog.record_error_count() - before == 5
    monkeypatch.undo()
    raising = RaisingSink()
    client = instrument(httpx.Client(transport=httpx.MockTransport(_handler)), target="t",
                        sink=raising)
    assert client.get("https://h.test/ok").status_code == 200
    r = await bounded_request(httpx.AsyncClient(transport=httpx.MockTransport(_handler)), "GET",
                              "https://h.test/ok", sink=raising, call_target="t")
    assert r.status_code == 200 and calllog.record_error_count() - before == 7


# 사설 대역 예시 주소는 코드로 만든다(파일 단위 prod-redaction 예외를 두지 않는다).
PRIVATE_A = ".".join(["10", "20", "30", "40"])
PRIVATE_B = ".".join(["192", "168", "1", "10"])


def test_redacted_urls_stay_parseable() -> None:
    """가린 URL은 httpx로 다시 파싱된다(사설 IP host는 그대로, 공인 IP는 redacted.invalid)."""
    from kortravelcommon.ops.redaction import redact_text, redact_url

    cases = {
        f"http://{PRIVATE_B}:8000/v2/reverse?key=K": f"http://{PRIVATE_B}:8000/v2/reverse?key=[REDACTED]",
        "https://203.0.113.8:8443/x": "https://redacted.invalid:8443/x",
        f"postgresql://u:pw@{PRIVATE_A}:5432/db": f"postgresql://redacted@{PRIVATE_A}:5432/db",
        # 비밀스러운 이름의 서비스 host:port를 할당으로 오인하지 않는다(리뷰 A2 B-1)
        "http://token-service:8080/v1/x": "http://token-service:8080/v1/x",
        "http://secrets-api:8080/a?b=1": "http://secrets-api:8080/a?b=1",
        # host:port 뒤 query의 @는 userinfo가 아니다
        f"http://{PRIVATE_A}:8080?email=a@b.com": f"http://{PRIVATE_A}:8080?email=[REDACTED:pii]",
    }
    for raw, expected in cases.items():
        out = redact_url(raw)
        assert out == expected and redact_text(raw) == expected
        httpx.URL(out)  # 파싱 실패 없음
    rec = build_call_record(target="geo", method="get", url=f"http://{PRIVATE_B}:8000/v2/x",
                            started=0, ended=1)
    assert httpx.URL(rec["url"]).host == PRIVATE_B


class _BrokenBody(httpx.AsyncByteStream, httpx.SyncByteStream):
    """두 조각을 준 뒤 끊기는 본문."""

    def __iter__(self):
        yield b"ab"
        yield b"cd"
        raise httpx.ReadError("connection reset")

    async def __aiter__(self):
        yield b"ab"
        yield b"cd"
        raise httpx.ReadError("connection reset")


def _broken_handler(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, headers={"content-length": "100"}, stream=_BrokenBody())


async def test_interrupted_download_is_not_recorded_as_success() -> None:
    """본문을 읽다 끊긴 200은 성공으로 남지 않는다 — 실제 바이트·BODY_INCOMPLETE·다운로드 시간."""
    for make in (
        lambda s: instrument(httpx.AsyncClient(transport=httpx.MockTransport(_broken_handler)),
                             target="t", sink=s),
        lambda s: httpx.AsyncClient(transport=AsyncCallLogTransport(
            httpx.MockTransport(_broken_handler), target="t", sink=s)),
    ):
        sink = ListSink()
        client = make(sink)
        with pytest.raises(httpx.ReadError):
            await client.get("https://h.test/dl")
        (rec,) = sink.records
        assert rec["status"] == 200 and rec["bytes_in"] == 4
        assert rec["result_code"] == "BODY_INCOMPLETE" and rec["error_class"] == "httpx.ReadError"
    sink = ListSink()
    sync = instrument(httpx.Client(transport=httpx.MockTransport(_broken_handler)),
                      target="t", sink=sink)
    with pytest.raises(httpx.ReadError):
        sync.get("https://h.test/dl")
    assert sink.records[0]["result_code"] == "BODY_INCOMPLETE"


class _SlowBody(httpx.AsyncByteStream):
    async def __aiter__(self):
        yield b"ab"
        yield b"cd"


async def test_record_is_fixed_when_body_completes_with_real_bytes() -> None:
    sink = ListSink()
    client = instrument(httpx.AsyncClient(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, stream=_SlowBody()))), target="t", sink=sink)
    async with client.stream("GET", "https://h.test/ok") as response:
        assert sink.records == []  # 헤더만 왔다 — 아직 기록하지 않는다
        assert await response.aread() == b"abcd"
    (rec,) = sink.records
    assert rec["status"] == 200 and rec["bytes_in"] == 4 and rec["result_code"] is None
    # 한 조각도 읽지 않고 닫으면 헤더 시점 기록(본문이 없던 HEAD·204와 같다)
    async with client.stream("GET", "https://h.test/ok"):
        pass
    assert sink.records[-1]["result_code"] is None and sink.records[-1]["status"] == 200
    # 일부만 읽고 닫으면 BODY_INCOMPLETE(실제 바이트)
    async with client.stream("GET", "https://h.test/ok") as response:
        async for _ in response.aiter_raw():
            break
    assert sink.records[-1]["result_code"] == "BODY_INCOMPLETE"
    assert sink.records[-1]["bytes_in"] == 2


async def test_cancelled_calls_are_recorded() -> None:
    """wait_for 타임아웃·run 종료로 취소된 호출도 남는다(transport·bounded_request)."""
    started = asyncio.Event()

    async def slow(request: httpx.Request) -> httpx.Response:
        started.set()
        await asyncio.sleep(10)
        return httpx.Response(200)

    sink = ListSink()
    client = httpx.AsyncClient(transport=AsyncCallLogTransport(
        httpx.MockTransport(slow), target="t", sink=sink))
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(client.get("https://h.test/slow"), 0.05)
    (rec,) = sink.records
    assert rec["result_code"] == "CANCELLED" and rec["status"] is None
    assert rec["error_class"].endswith("CancelledError")
    plain = httpx.AsyncClient(transport=httpx.MockTransport(slow))
    task = asyncio.ensure_future(bounded_request(plain, "GET", "https://h.test/slow", sink=sink,
                                                 call_target="v"))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert sink.records[-1]["result_code"] == "CANCELLED"


def test_unread_body_close_keeps_header_record_and_break_is_not_an_error() -> None:
    """리뷰 F2·F4: 뒤 hook의 raise_for_status로 닫힌 500은 헤더 시점 기록, 반복 멈춤은 오류 아님."""
    sink = ListSink()

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, headers={"content-length": "4"}, stream=_ChunkBody())

    client = instrument(httpx.Client(transport=httpx.MockTransport(handler)), target="t", sink=sink)
    client.event_hooks["response"].append(lambda r: r.raise_for_status())
    with pytest.raises(httpx.HTTPStatusError):
        client.get("https://h.test/x")
    rec = sink.records[-1]
    assert (rec["status"], rec["result_code"], rec["bytes_in"]) == (500, None, 4)
    ok = instrument(httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, stream=_ChunkBody()))), target="t", sink=sink)
    with ok.stream("GET", "https://h.test/y") as response:
        for _ in response.iter_raw():
            break
    rec = sink.records[-1]
    assert rec["result_code"] == "BODY_INCOMPLETE" and rec["error_class"] is None


class _ChunkBody(httpx.SyncByteStream):
    def __iter__(self):
        yield b"ab"
        yield b"cd"


def test_host_target_picks_most_specific_suffix_and_falls_back() -> None:
    from kortravelcommon.ops.calllog import host_target

    resolve = host_target({"googleapis.com": "google", "youtube.googleapis.com": "youtube",
                           "geo.svc.test": "kor-travel-geo"})
    sink = ListSink()
    client = httpx.Client(transport=CallLogTransport(
        httpx.MockTransport(_handler), target=resolve, sink=sink))
    client.get("https://www.youtube.googleapis.com/v3/x?key=SECRET")
    client.get("https://maps.googleapis.com/x")
    client.get("http://GEO.svc.test:12501/v2/reverse")
    client.get("https://other.example/x")
    assert [r["target"] for r in sink.records] == [
        "youtube", "google", "kor-travel-geo", "other.example"]
    assert host_target({}, fallback=lambda host: "external")(
        httpx.Request("GET", "https://a.test")) == "external"
    assert host_target({"한국.kr": "kr"})(httpx.Request("GET", "https://www.한국.kr/x")) == "kr"


async def test_callable_target_failure_records_unknown() -> None:
    sink = ListSink()

    def broken(request: httpx.Request) -> str:
        raise RuntimeError("target bug")

    client = instrument(httpx.AsyncClient(transport=httpx.MockTransport(_handler)),
                        target=broken, sink=sink)
    await client.get("https://apis.test/ok")
    transport = AsyncCallLogTransport(httpx.MockTransport(_handler), target=lambda r: "", sink=sink)
    async with httpx.AsyncClient(transport=transport) as wrapped:
        await wrapped.get("https://apis.test/ok")
    assert [r["target"] for r in sink.records] == ["unknown", "unknown"]
