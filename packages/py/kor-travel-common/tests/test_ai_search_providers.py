# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""과금 요청 없이 공급자별 요청, 본문 조합, 선택적 인용과 전송 경계를 확인한다."""

import asyncio
import json
import traceback

import httpx
import pytest

from kortravelcommon.ai_search import SearchError, providers, search
from kortravelcommon.ai_search.contracts import SYSTEM_INSTRUCTION

_OPENAI = "gpt-6-luna"
_CLAUDE = "claude-haiku-5-5"
_KEY = "fixture-credential-123"
_PROMPT = "가상의 여행지 소개"
_URL = "https://example.org/place"
_TEXT = '{"detailed_research_content":"전통 시장","source_notes":["https://made-up.example/"]}'


def _fetch(model, handler):
    return asyncio.run(
        providers.fetch(
            model=model,
            api_key=_KEY,
            prompt=_PROMPT,
            transport=httpx.MockTransport(handler),
        )
    )


def _response(model, citations=None):
    if model == _OPENAI:
        block = {"type": "output_text", "text": _TEXT}
        if citations is not None:
            block["annotations"] = citations
        return {
            "status": "completed",
            "output": [
                {"type": "message", "role": "assistant", "status": "completed", "content": [block]}
            ],
        }
    block = {"type": "text", "text": "통 시장"}
    if citations is not None:
        block["citations"] = citations
    return {
        "type": "message",
        "role": "assistant",
        "stop_reason": "end_turn",
        "content": [
            {"type": "text", "text": _TEXT.split("통 시장")[0]},
            block,
            {"type": "text", "text": _TEXT.split("통 시장")[1], "citations": None},
        ],
    }


@pytest.mark.parametrize("model", [_OPENAI, _CLAUDE])
def test_provider_request_and_fragmented_answer(model):
    requests = []
    kind = "url_citation" if model == _OPENAI else "web_search_result_location"
    data = _response(model, [{"type": kind, "url": _URL}])
    if model == _OPENAI:
        data["output"].insert(
            0,
            {
                "type": "web_search_call",
                "status": "completed",
                "action": {"type": "search"},
            },
        )
    else:
        data["content"][:0] = [
            {"type": "text", "text": "먼저 검색하겠습니다."},
            {"type": "server_tool_use", "name": "web_search", "id": "call"},
            {
                "type": "web_search_tool_result",
                "tool_use_id": "call",
                "content": [
                    {"type": "web_search_result", "url": _URL},
                    {"type": "web_search_result", "url": "https://uncited.example/"},
                ],
            },
        ]

    def respond(request):
        requests.append(request)
        return httpx.Response(200, json=data)

    assert _fetch(model, respond) == (_TEXT, (_URL,))
    (request,) = requests
    assert request.method == "POST"
    assert request.headers["accept-encoding"] == "identity"
    assert _KEY not in str(request.url) and _KEY.encode() not in request.content
    body = json.loads(request.content)
    assert body["model"] == model
    if model == _OPENAI:
        assert request.url == "https://api.openai.com/v1/responses"
        assert request.headers["authorization"] == f"Bearer {_KEY}"
        assert "x-api-key" not in request.headers
        assert body["instructions"] == SYSTEM_INSTRUCTION and body["input"] == _PROMPT
        assert "include" not in body and "reasoning" not in body
        assert body["tools"] == [{"type": "web_search"}]
        assert body["store"] is False and body["tool_choice"] == "required"
        assert body["max_tool_calls"] == 1 and 0 < body["max_output_tokens"] <= 4096
    else:
        assert request.url == "https://api.anthropic.com/v1/messages"
        assert request.headers["x-api-key"] == _KEY and "authorization" not in request.headers
        assert request.headers["anthropic-version"] == "2023-06-01"
        assert body["system"] == SYSTEM_INSTRUCTION
        assert body["messages"] == [{"role": "user", "content": _PROMPT}]
        (tool,) = body["tools"]
        assert tool["type"] == "web_search_20250305" and tool["name"] == "web_search"
        assert tool["max_uses"] == 1 and 0 < body["max_tokens"] <= 4096


@pytest.mark.parametrize("model", [_OPENAI, _CLAUDE])
@pytest.mark.parametrize("citations", [None, [], {}, [None, {}, {"url": _URL}]])
def test_text_without_usable_citations_is_returned_once(model, citations):
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(200, json=_response(model, citations))

    assert _fetch(model, respond) == (_TEXT, ())
    assert len(calls) == 1


@pytest.mark.parametrize("model", [_OPENAI, _CLAUDE])
def test_only_safe_provider_citations_survive_in_order(model):
    kind = "url_citation" if model == _OPENAI else "web_search_result_location"
    other = "https://example.org/second"
    citations = [{"type": "unknown", "url": "https://unrelated.example/"}, None]
    citations.extend(
        {"type": kind, "url": url}
        for url in [
            None,
            _URL,
            "javascript:alert(1)",
            "http://127.0.0.1/",
            f"{_URL}?q={_KEY}",
            "https://user@example.org",
            other,
            _URL,
        ]
    )
    data = _response(model, citations)
    assert _fetch(model, lambda _: httpx.Response(200, json=data)) == (_TEXT, (_URL, other))


@pytest.mark.parametrize("model", [_OPENAI, _CLAUDE])
def test_public_search_keeps_plain_text_with_incomplete_tool_metadata(model):
    data = _response(model)
    if model == _OPENAI:
        data["output"][0]["content"][0]["text"] = "응답 본문"
        data["output"].insert(0, {"type": "web_search_call"})
    else:
        data["content"] = [
            {"type": "web_search_tool_result", "content": [{"type": "web_search_result"}]},
            {
                "type": "text",
                "text": "응답 ",
                "citations": [{"type": "web_search_result_location"}],
            },
            {"type": "text", "text": "본문"},
        ]
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(200, json=data)

    result = asyncio.run(
        search(
            model=model,
            api_key=_KEY,
            prompt=_PROMPT,
            transport=httpx.MockTransport(respond),
        )
    )
    assert result.detailed_research_content == "응답 본문"
    assert result.source_notes == () and len(calls) == 1


@pytest.mark.parametrize("model", [_OPENAI, _CLAUDE])
@pytest.mark.parametrize("cited", [False, True])
def test_failed_search_keeps_completed_answer_without_sources_or_retry(model, cited):
    kind = "url_citation" if model == _OPENAI else "web_search_result_location"
    data = _response(model, [{"type": kind, "url": _URL}] if cited else None)
    if model == _OPENAI:
        data["output"].insert(0, {"type": "web_search_call", "status": "failed"})
    else:
        data["content"][:0] = [
            {"type": "server_tool_use", "name": "web_search", "id": "call"},
            {
                "type": "web_search_tool_result",
                "tool_use_id": "call",
                "content": {"type": "web_search_tool_result_error", "error_code": "unavailable"},
            },
        ]
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(200, json=data)

    assert _fetch(model, respond) == (_TEXT, ())
    assert len(calls) == 1


@pytest.mark.parametrize("model", [_OPENAI, _CLAUDE])
@pytest.mark.parametrize("failure", ["truncated", "empty", "secret", "error", "top_level_error"])
def test_bad_envelope_or_provider_failure_does_not_return_partial_answer(model, failure):
    data = _response(model)
    if failure == "truncated":
        data.update(status="incomplete", stop_reason="max_tokens")
    elif failure == "empty":
        data.update(output=[], content=[])
    elif failure == "secret":
        if model == _OPENAI:
            data["output"][0]["content"][0]["text"] = _KEY
        else:
            data["content"][0]["text"] = _KEY
    elif failure == "top_level_error":
        data["error"] = {"message": _KEY}
    else:
        data = {"type": "error", "error": {"message": _KEY}}
    with pytest.raises(SearchError) as raised:
        _fetch(model, lambda _: httpx.Response(200, json=data))
    assert _KEY not in str(raised.value)


@pytest.mark.parametrize("failure", ["redirect", "rate", "decode", "size", "transport", "timeout"])
def test_one_bounded_request_with_no_secret_in_errors(monkeypatch, failure):
    calls = []
    if failure == "timeout":
        monkeypatch.setattr(providers, "_TIMEOUT", 0.01)

    async def respond(request):
        calls.append(request)
        if failure == "redirect":
            return httpx.Response(307, headers={"location": f"https://elsewhere.example/{_KEY}"})
        if failure == "rate":
            return httpx.Response(429, text=_KEY)
        if failure == "decode":
            return httpx.Response(200, content=_KEY)
        if failure == "size":
            return httpx.Response(200, json={**_response(_OPENAI), "extra": "a" * (1024 * 1024)})
        if failure == "timeout":
            await asyncio.sleep(1)
            return httpx.Response(200, json=_response(_OPENAI))
        raise httpx.ReadError(f"{_KEY} {_PROMPT}", request=request)

    with pytest.raises(SearchError) as raised:
        _fetch(_OPENAI, respond)
    assert len(calls) == 1
    assert raised.value.__cause__ is raised.value.__context__ is None
    trace = "".join(traceback.format_exception(raised.value))
    assert _KEY not in trace and _PROMPT not in trace


def test_cancelled_request_is_not_retried_or_wrapped():
    async def cancel(request):
        raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        _fetch(_CLAUDE, cancel)


def _with_sources(handler, **overrides):
    request = {"model": _OPENAI, "api_key": _KEY, "prompt": _PROMPT, **overrides}
    return asyncio.run(
        providers.search_with_tool_sources(**request, transport=httpx.MockTransport(handler))
    )


def _tool_call(status, *urls):
    return {
        "type": "web_search_call",
        "status": status,
        "action": {"type": "search", "sources": [{"type": "url", "url": url} for url in urls]},
    }


def test_tool_sources_separate_from_annotations_and_not_cut_off_by_display_limit():
    calls = []
    tools = [f"https://example.org/tool/{i}" for i in range(21)]
    data = _response(_OPENAI, [{"type": "url_citation", "url": _URL}])
    data["output"].insert(
        0,
        _tool_call(
            "completed", None, "http://localhost/", f"{_URL}/{_KEY}", *tools, tools[0] + "#top"
        ),
    )

    def respond(request):
        calls.append(json.loads(request.content))
        return httpx.Response(200, json=data)

    result, sources = _with_sources(respond, max_sources=1, reasoning_effort="low")
    assert result.source_notes == (_URL,)
    assert sources == tuple(tools)
    (body,) = calls
    assert body["include"] == ["web_search_call.action.sources"]
    assert body["reasoning"] == {"effort": "low"}
    assert body["max_tool_calls"] == 1
    assert _fetch(_OPENAI, respond) == (_TEXT, (_URL,))
    assert "include" not in calls[1] and "reasoning" not in calls[1]


@pytest.mark.parametrize("status", ["in_progress", "failed", None])
def test_only_completed_calls_count_as_tool_evidence(status):
    data = _response(_OPENAI, [{"type": "url_citation", "url": _URL}])
    data["output"][:0] = [
        _tool_call(status, _URL + "/other"),
        {**_tool_call("completed", _URL + "/error"), "error": {"message": _KEY}},
        _tool_call("completed", _URL),
    ]
    result, sources = _with_sources(lambda _: httpx.Response(200, json=data))
    assert result.source_notes == ()
    assert sources == (_URL,)


def test_annotations_alone_never_supply_tool_sources():
    data = _response(_OPENAI, [{"type": "url_citation", "url": _URL}])
    result, sources = _with_sources(lambda _: httpx.Response(200, json=data))
    assert result.source_notes == (_URL,)
    assert sources == ()


@pytest.mark.parametrize(
    "override",
    [{"model": _CLAUDE}, {"reasoning_effort": "high"}, {"max_sources": 21}],
)
def test_unsupported_tool_options_fail_before_sending(override):
    with pytest.raises(SearchError):
        _with_sources(lambda _: pytest.fail("허용하지 않은 요청"), **override)


@pytest.mark.parametrize("failure", ["redirect", "oversize", "escaped_key"])
def test_tool_search_is_bounded_and_never_retried(failure):
    calls = []

    def respond(request):
        calls.append(request)
        if failure == "redirect":
            return httpx.Response(307, headers={"location": f"https://example.org/{_KEY}"})
        data = _response(_OPENAI)
        if failure == "oversize":
            data["padding"] = "x" * (1024 * 1024)
        else:
            text = json.dumps({"detailed_research_content": _KEY}).replace("-", r"\u002d")
            data["output"][0]["content"][0]["text"] = text
        return httpx.Response(200, json=data)

    with pytest.raises(SearchError) as raised:
        _with_sources(respond)
    assert len(calls) == 1
    assert _KEY not in str(raised.value)
    assert raised.value.__cause__ is raised.value.__context__ is None
