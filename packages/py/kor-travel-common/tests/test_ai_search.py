# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""검색 요청과 결과 검증은 공급자를 모의해 실제 호출 없이 확인한다."""

import asyncio
import json
import traceback
from unittest.mock import AsyncMock

import httpx
import pytest

from kortravelcommon.ai_search import SearchError, SearchResult, model_options, providers, search

_KEY = "offline-key"
_REQUEST = {"model": "gpt-6-luna", "api_key": _KEY, "prompt": "공개 자료를 조사해 줘"}
_SOURCE = "https://뉴스.korea.kr/공개?year=2026"
_DETAIL = {"detailed_research_content": "조사 결과"}


@pytest.fixture
def fetch(monkeypatch):
    stub = AsyncMock(return_value=(json.dumps(_DETAIL), (_SOURCE,)))
    monkeypatch.setattr(providers, "fetch", stub)
    return stub


def run(**overrides):
    return asyncio.run(search(**{**_REQUEST, **overrides}))


@pytest.mark.parametrize(("openai", "anthropic"), [(False, False), (True, False), (False, True)])
def test_options_expose_only_explicit_availability(openai, anthropic):
    assert model_options(openai_configured=openai, anthropic_configured=anthropic) == [
        {"id": "gpt-6-luna", "label": "GPT-6 Luna", "available": openai},
        {"id": "claude-haiku-5-5", "label": "Claude Haiku 5.5", "available": anthropic},
    ]


@pytest.mark.parametrize("model", ["gpt-6-luna", "claude-haiku-5-5"])
def test_exact_request_and_only_cited_sources_in_first_seen_order(fetch, model):
    transport = httpx.MockTransport(lambda _: pytest.fail("외부 호출 금지"))
    other = "https://report.korea.kr/"
    fields = {
        "detailed_research_content": "  조사 결과\n",
        "gemini_enriched_description": " 요약 ",
        "source_notes": ["모델 작성", "https://uncited.org"],
    }
    citations = ("bad", _SOURCE + "#a", _SOURCE + "#b", other, "https://third.org")
    fetch.return_value = (json.dumps(fields), citations)
    assert run(model=model, transport=transport, max_sources=2) == SearchResult(
        "조사 결과", "요약", (_SOURCE, other)
    )
    fetch.assert_awaited_once_with(**{**_REQUEST, "model": model, "transport": transport})


def test_default_eight_and_optional_description(fetch):
    urls = tuple(f"https://source.korea.kr/{n}" for n in range(21))
    fetch.return_value = (json.dumps(_DETAIL), urls)
    assert run() == SearchResult("조사 결과", None, urls[:8])
    fetch.return_value = (json.dumps({**_DETAIL, "gemini_enriched_description": None}), urls)
    assert run(max_sources=20).source_notes == urls[:20]


@pytest.mark.parametrize(
    "invalid",
    [
        {"model": "auto"},
        {"model": []},
        {"api_key": ""},
        {"api_key": _KEY + "\nheader"},
        {"api_key": _KEY * 52},
        {"prompt": " "},
        {"prompt": None},
        {"prompt": "a" * 16_385},
        {"prompt": "\ud800"},
        {"prompt": "abc\x00"},
        {"max_sources": 0},
        {"max_sources": 21},
        {"max_sources": True},
        {"max_sources": 1.5},
        {"max_sources": "1"},
    ],
)
def test_invalid_input_never_reaches_provider(fetch, invalid):
    with pytest.raises(SearchError):
        run(**invalid)
    fetch.assert_not_awaited()


@pytest.mark.parametrize(
    "payload",
    [
        None,
        b"{}",
        "",
        "[]",
        "{}",
        "null",
        "{broken",
        "[1, 2,",
        "[13",
        "```json\n{bad\n```",
        json.dumps(_DETAIL) + "{}",
        '다음 결과입니다.\n{"detailed_research_content":"bad"',
        '{"detailed_research_content":"1","detailed_research_content":"2"}',
        "[" * 2000 + "]" * 2000,
        " " * 65_536 + json.dumps(_DETAIL),
        json.dumps({"detailed_research_content": []}),
        json.dumps({"detailed_research_content": "\t"}),
        json.dumps({"detailed_research_content": "\ud800"}),
        "글" * 16_385,
    ],
)
def test_unusable_body_or_broken_json_is_not_displayed(fetch, payload):
    fetch.return_value = (payload, (_SOURCE,))
    with pytest.raises(SearchError):
        run()


@pytest.mark.parametrize("description", [None, 123, [], {}, " ", "요" * 4097, "\ud800"])
def test_optional_fields_and_unsupported_keys_cannot_block_content(fetch, description):
    fields = {
        **_DETAIL,
        "gemini_enriched_description": description,
        "extra": True,
        "source_notes": {"url": "https://forged.org"},
    }
    fetch.return_value = (json.dumps(fields), (_SOURCE,))
    assert run() == SearchResult("조사 결과", None, (_SOURCE,))


@pytest.mark.parametrize("sources", [(), None, "https://one.org", (None,), ("", "http://bad.org")])
def test_missing_citations_never_use_model_urls_or_discard_content(fetch, sources):
    fields = {**_DETAIL, "source_notes": ["https://forged.org/"]}
    fetch.return_value = (json.dumps(fields), sources)
    assert run() == SearchResult("조사 결과", None, ())


@pytest.mark.parametrize("body", ["[1] 교통편", "[2026년 방문 정보]\n이용 시간", "[2-3] 이동 경로"])
def test_numbered_headings_are_plain_text(fetch, body):
    fetch.return_value = (body, ())
    assert run() == SearchResult(body, None, ())


def test_plain_text_and_fenced_json_do_not_need_citations(fetch):
    fetch.return_value = ("  일반 본문\nhttps://model.org  ", ())
    assert run() == SearchResult("일반 본문\nhttps://model.org", None, ())
    fetch.return_value = ("[안내] 공개 자료", ())
    assert run() == SearchResult("[안내] 공개 자료", None, ())
    fetch.return_value = ("```json\n" + json.dumps(_DETAIL) + "\n```", ())
    assert run() == SearchResult("조사 결과", None, ())


@pytest.mark.parametrize(
    "bad",
    [
        None,
        "",
        "//example.org",
        "http://source.org",
        "javascript:alert(1)",
        "file:///tmp/report",
        "https://user@public.org/",
        "https://" + "user:pw" + "@public.org",
        "https://@public.org",
        "https://public.org/?access_token=secret",
        "https://a.org:bad",
        "https://public.org:1234/",
        "https://localhost",
        *[f"https://host.{suffix}/" for suffix in ("internal", "local", "lan")],
        "https://a.LOCALHOST/",
        "https://a.test/",
        "https://a.invalid/",
        "https://a.example/",
        "https://a.home.arpa",
        "https://127.0.0.1/",
        "https://[::1]/",
        "https://0x7f000001/",
        "https://0177.1/",
        "https://169.254.169.254/",
        "https://8.8.8.8",
        "https://bad_host.org",
        "https://bad.org/a\nb",
        "https://bad.org/%zz",
        "https://bad.org\\@evil.org/",
        "https://bad.org/\u202e",
        "https://bad.org/" + "x" * 2048,
        "https://[",
    ],
)
def test_unsafe_provider_citation_does_not_remove_valid_sibling_or_body(fetch, bad):
    fetch.return_value = (json.dumps(_DETAIL), (bad, _SOURCE))
    assert run(max_sources=1) == SearchResult("조사 결과", None, (_SOURCE,))


def test_untrusted_failure_text_is_not_in_traceback_and_no_fallback(fetch):
    fetch.side_effect = httpx.TransportError("offline-key 응답 본문")
    with pytest.raises(SearchError) as failure:
        run()
    trace = "".join(traceback.format_exception(failure.value))
    assert "offline-key" not in trace
    assert "응답 본문" not in trace
    assert failure.value.__context__ is None
    fetch.assert_awaited_once()


def test_cancellation_propagates(fetch):
    fetch.side_effect = asyncio.CancelledError
    with pytest.raises(asyncio.CancelledError):
        run()
    fetch.assert_awaited_once()


def test_decoded_credential_does_not_reach_result(fetch):
    fetch.return_value = (r'{"detailed_research_content":"offline\u002dkey"}', ())
    with pytest.raises(SearchError, match="검색 서비스"):
        run()


@pytest.mark.parametrize("model", ["gpt-6-luna", "claude-haiku-5-5"])
@pytest.mark.parametrize("with_citations", [False, True])
def test_search_through_mock_http_ignores_model_notes(model, with_citations):
    # 실제 공급자 어댑터와 공개 진입점을 함께 거친다. 네트워크는 사용하지 않는다.
    body = json.dumps({**_DETAIL, "source_notes": ["https://forged.org"]})
    urls = ["http://unsafe.org", _SOURCE + "#part"] if with_citations else []
    requests = []

    def respond(request):
        requests.append(request)
        if model == "gpt-6-luna":
            block = {
                "type": "output_text",
                "text": body,
                "annotations": [{"type": "url_citation", "url": u} for u in urls],
            }
            return httpx.Response(
                200,
                json={
                    "status": "completed",
                    "output": [
                        {
                            "type": "message",
                            "role": "assistant",
                            "status": "completed",
                            "content": [block],
                        }
                    ],
                },
            )
        return httpx.Response(
            200,
            json={
                "type": "message",
                "role": "assistant",
                "stop_reason": "end_turn",
                "content": [
                    {
                        "type": "text",
                        "text": body,
                        "citations": [
                            {"type": "web_search_result_location", "url": u} for u in urls
                        ],
                    }
                ],
            },
        )

    result = run(model=model, transport=httpx.MockTransport(respond))
    assert result == SearchResult("조사 결과", None, (_SOURCE,) if with_citations else ())
    assert len(requests) == 1


@pytest.mark.parametrize("model", ["gpt-6-luna", "claude-haiku-5-5"])
def test_optional_opening_hours_preserve_overnight_and_exceptions(fetch, model):
    hours = {
        "timezone": "Asia/Seoul",
        "periods": [{"open": {"day": 5, "time": "2000"}, "close": {"day": 6, "time": "0200"}}],
        "special_days": [{"date": "2026-12-25", "is_closed": True}],
    }
    fetch.return_value = (json.dumps({**_DETAIL, "opening_hours": hours}), ())
    assert run(model=model) == SearchResult("조사 결과", None, (), hours)


@pytest.mark.parametrize("hours", [
    None, {}, [], "휴무", {"timezone": "Asia/Seoul", "periods": []},
    {"timezone": "Asia/Seoul", "periods": [{"open": {"day": 2, "time": "2560"}}]},
    {"timezone": "Asia/Seoul", "source_text": _KEY,
     "periods": [{"open": {"day": 0, "time": "0000"}}]},
])
def test_bad_or_empty_hours_do_not_suppress_the_answer(fetch, hours):
    fetch.return_value = (json.dumps({**_DETAIL, "opening_hours": hours}), ())
    assert run() == SearchResult("조사 결과", None, ())


def test_secret_in_optional_hours_is_not_returned(fetch):
    hours = {"timezone": "Asia/Seoul", "periods": [{"open": {"day": 0, "time": "0000"}}]}
    fetch.return_value = (json.dumps({**_DETAIL, "opening_hours": hours}), ())
    assert run(api_key=hours["timezone"].split("/")[-1]) == SearchResult("조사 결과", None, ())


@pytest.mark.parametrize("zone", ["X" * 300, "a/" * 1100 + "b", "../Europe/Paris", "Asia//Seoul"])
def test_malformed_optional_zone_does_not_discard_body(fetch, zone):
    hours = {"timezone": zone, "periods": [{"open": {"day": 0, "time": "0000"}}]}
    fetch.return_value = (json.dumps({**_DETAIL, "opening_hours": hours}), ())
    assert run() == SearchResult("조사 결과", None, ())
