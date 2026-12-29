# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""과금 없이 후보 선택 요청과 검색 근거, 응답 및 인증 오류를 검증한다."""

import asyncio
import json
import traceback

import httpx
import pytest

from kortravelcommon.ai_search import SearchError, search_choices

_KEY = "offline-choices-key"
_PROMPT = "검색으로 확인한 메뉴만 골라 줘"
_CHOICES = ("비빔밥", "불고기", "갈비탕", "냉면")
_DOMAINS = ("naver.com", "kakao.com")
_SOURCE = {"type": "url", "url": "https://foo.naver.com/menu"}


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    async def reject(self, request):
        pytest.fail("외부 호출 금지")

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", reject)


def _response(*choices):
    return {
        "status": "completed",
        "output": [
            {
                "type": "web_search_call",
                "status": "completed",
                "action": {"type": "search", "sources": [_SOURCE]},
            },
            {
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": [{"type": "output_text", "text": json.dumps({"choices": choices})}],
            },
        ],
    }


def _run(
    handler, *, api_key=_KEY, prompt=_PROMPT, choices=_CHOICES, allowed_domains=_DOMAINS, **options
):
    return asyncio.run(
        search_choices(
            api_key=api_key,
            prompt=prompt,
            choices=choices,
            allowed_domains=allowed_domains,
            transport=httpx.MockTransport(handler),
            **options,
        )
    )


def _reject_once(response):
    calls = []

    def respond(request):
        calls.append(request)
        if isinstance(response, Exception):
            raise response
        return response

    with pytest.raises(SearchError) as raised:
        _run(respond)
    assert len(calls) == 1
    assert raised.value.__cause__ is raised.value.__context__ is None
    trace = "".join(traceback.format_exception(raised.value))
    assert _KEY not in trace and _PROMPT not in trace


def test_one_flex_request_with_required_korean_search_and_strict_choices():
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(200, json=_response("냉면", "비빔밥", "갈비탕"))

    assert _run(respond) == ("냉면", "비빔밥", "갈비탕")
    (request,) = calls
    assert request.method == "POST" and request.url == "https://api.openai.com/v1/responses"
    assert request.headers["authorization"] == f"Bearer {_KEY}"
    assert _KEY.encode() not in request.content
    body = json.loads(request.content)
    assert body["model"] == "gpt-6-luna" and body["reasoning"]["effort"] == "medium"
    assert body["service_tier"] == "flex" and body["store"] is False
    assert body["input"] == _PROMPT
    assert body["max_tool_calls"] == 3 and body["tool_choice"] == "required"
    assert "web_search_call.action.sources" in body["include"]
    (tool,) = body["tools"]
    assert tool["type"] == "web_search"
    assert tool["filters"]["allowed_domains"] == list(_DOMAINS)
    assert tool["user_location"]["type"] == "approximate"
    assert tool["user_location"]["country"] == "KR"
    fmt = body["text"]["format"]
    assert fmt["type"] == "json_schema" and fmt["strict"] is True
    schema = fmt["schema"]
    assert schema["type"] == "object" and schema["additionalProperties"] is False
    assert schema["required"] == ["choices"] and set(schema["properties"]) == {"choices"}
    field = schema["properties"]["choices"]
    assert field["type"] == "array" and field.get("minItems", 0) == 0 and field["maxItems"] == 3
    assert field["items"]["type"] == "string" and field["items"]["enum"] == list(_CHOICES)


@pytest.mark.parametrize("selected", [(), ("불고기",), ("불고기", "비빔밥")])
def test_one_approved_source_is_enough_even_for_empty_selection(selected):
    data = _response(*selected)
    data["output"][0]["action"]["sources"] = [
        {"type": "url", "url": "https://elsewhere.org/"},
        {"type": "url", "url": "https://kakao.com/menu"},
    ]
    assert _run(lambda _: httpx.Response(200, json=data)) == selected


@pytest.mark.parametrize(
    "change",
    [
        None,
        {"status": "failed"},
        {"status": "in_progress"},
        {"status": None},
        {"error": {"message": _KEY}},
        {"action": {"type": "open_page", "sources": [_SOURCE]}},
        {"action": {"type": "search"}},
        {"action": {"type": "search", "sources": []}},
        {"action": {"type": "search", "sources": [{"type": "other", "url": _SOURCE["url"]}]}},
    ],
)
def test_citation_cannot_replace_a_completed_search(change):
    data = _response("냉면")
    data["output"][1]["content"][0]["annotations"] = [
        {"type": "url_citation", "url": _SOURCE["url"]}
    ]
    if change is None:
        data["output"].pop(0)
    else:
        data["output"][0].update(change)
    _reject_once(httpx.Response(200, json=data))


def test_successful_search_does_not_hide_another_failed_call():
    data = _response("냉면")
    data["output"].insert(1, {"type": "web_search_call", "status": "failed"})
    _reject_once(httpx.Response(200, json=data))


@pytest.mark.parametrize(
    "url",
    [
        "https://notnaver.com/",
        "https://naver.com.other.org/",
        "https://other.org/?domain=naver.com",
        "https://naver.com@other.org/",
        "https://user@naver.com/",
        "http://foo.naver.com/",
    ],
)
def test_source_must_match_an_approved_host(url):
    data = _response()
    data["output"][0]["action"]["sources"] = [{"type": "url", "url": url}]
    _reject_once(httpx.Response(200, json=data))


@pytest.mark.parametrize(
    "text",
    [
        "{",
        "[]",
        "{}",
        '{"choices":"냉면"}',
        '{"choices":[1]}',
        '{"choices":["없는 후보"]}',
        '{"choices":["냉면","냉면"]}',
        json.dumps({"choices": _CHOICES}),
        '{"choices":[],"extra":true}',
        '{"choices":[],"choices":["냉면"]}',
    ],
)
def test_invalid_selection_is_not_silently_corrected(text):
    data = _response()
    data["output"][1]["content"][0]["text"] = text
    _reject_once(httpx.Response(200, json=data))


@pytest.mark.parametrize("change", [{"status": "incomplete"}, {"error": {"message": _KEY}}])
def test_incomplete_or_failed_response_rejects_valid_choices(change):
    _reject_once(httpx.Response(200, json={**_response("냉면"), **change}))


@pytest.mark.parametrize(
    "invalid",
    [
        *[{"max_tool_calls": n} for n in (True, 0, 4, 1.0, "1", None)],
        {"api_key": ""},
        {"api_key": _KEY + " "},
        {"api_key": _KEY + "\nheader"},
        {"prompt": _PROMPT + _KEY},
        {"choices": (_KEY,)},
        {"choices": ()},
        {"choices": ("냉면", "냉면")},
        {"allowed_domains": ()},
        {"allowed_domains": ("https://naver.com",)},
        {"allowed_domains": (f"{_KEY}.naver.com",)},
    ],
)
def test_invalid_input_never_reaches_provider(invalid):
    with pytest.raises(SearchError) as raised:
        _run(lambda _: pytest.fail("잘못된 입력으로 요청함"), **invalid)
    assert _KEY not in str(raised.value)


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(401, text=_KEY),
        httpx.Response(429, text=_PROMPT),
        httpx.Response(503, text=_KEY),
        httpx.Response(200, content=_KEY),
        httpx.ReadTimeout(f"{_KEY} {_PROMPT}"),
    ],
)
def test_provider_errors_are_sanitized_without_retry(response):
    _reject_once(response)


def test_search_precedes_single_answer_and_tier_matches():
    data = _response("냉면")
    call, answer = data["output"]
    _reject_once(httpx.Response(200, json={**data, "output": [answer, call]}))
    _reject_once(httpx.Response(200, json={**data, "service_tier": "default"}))
    parts = [
        {**answer, "content": [{"type": "output_text", "text": part}]}
        for part in ('{"choices":', '["냉면"]}')
    ]
    _reject_once(httpx.Response(200, json={**data, "output": [call, *parts]}))


@pytest.mark.parametrize(
    "name,host", [("한국.kr", "xn--3e0b707e.kr"), ("xn--3e0b707e.kr", "한국.kr")]
)
def test_idna_sources_and_domains(name, host):
    def respond(request):
        body = json.loads(request.content)
        assert body["tools"][0]["filters"]["allowed_domains"] == ["xn--3e0b707e.kr"]
        data = _response("냉면")
        data["output"][0]["action"]["sources"] = [{"type": "url", "url": f"https://{host}/"}]
        return httpx.Response(200, json=data)

    assert _run(respond, allowed_domains=(name,)) == ("냉면",)


_GROUPS = {
    "000001": ("국밥", "냉면", "갈비탕", "비빔밥"),
    "000002": ("우동", "냉면", "김밥", "라면"),
}


def _run_groups(handler, groups):
    from kortravelcommon.ai_search import search_choice_groups

    return asyncio.run(
        search_choice_groups(
            api_key=_KEY,
            prompt=_PROMPT,
            groups=groups,
            allowed_domains=_DOMAINS,
            transport=httpx.MockTransport(handler),
        )
    )


def _group_response(selected):
    data = _response()
    data["output"][1]["content"][0]["text"] = json.dumps(selected)
    return data


def test_two_groups_share_one_flex_request_and_one_tool_budget():
    calls = []
    selected = {"000002": ("냉면", "라면", "우동"), "000001": ("갈비탕", "냉면", "국밥")}

    def respond(request):
        calls.append(request)
        return httpx.Response(200, json=_group_response(selected))

    assert _run_groups(respond, _GROUPS) == selected
    (request,) = calls
    assert request.method == "POST" and request.url == "https://api.openai.com/v1/responses"
    body = json.loads(request.content)
    assert body["model"] == "gpt-6-luna" and body["reasoning"]["effort"] == "medium"
    assert body["service_tier"] == "flex" and body["store"] is False
    assert body["tool_choice"] == "required" and body["max_tool_calls"] == 3
    assert "web_search_call.action.sources" in body["include"]
    (tool,) = body["tools"]
    assert tool["type"] == "web_search" and tool["user_location"]["country"] == "KR"
    assert tool["filters"]["allowed_domains"] == list(_DOMAINS)
    fmt = body["text"]["format"]
    assert fmt["type"] == "json_schema" and fmt["strict"] is True
    schema = fmt["schema"]
    assert schema["type"] == "object" and schema["additionalProperties"] is False
    assert sorted(schema["required"]) == sorted(_GROUPS)
    assert schema["properties"].keys() == _GROUPS.keys()
    for key, candidates in _GROUPS.items():
        field = schema["properties"][key]
        assert field["type"] == "array" and field["maxItems"] == 3 and field.get("minItems", 0) == 0
        assert field["items"]["type"] == "string"
        assert field["items"]["enum"] == list(candidates)


@pytest.mark.parametrize("second", [(), ("우동",)])
def test_groups_allow_empty_selections_and_boundary_key_lengths(second):
    key = "Aa0_" * 8
    groups = {"1": ("국밥",), key: ("우동",)}
    selected = {"1": (), key: second}
    response = httpx.Response(200, json=_group_response(selected))
    assert _run_groups(lambda _: response, groups) == selected


@pytest.mark.parametrize(
    "selected",
    [
        {"000001": []},
        {"000001": [], "000002": [], "extra": []},
        {"000001": ["우동"], "000002": ["국밥"]},
        {"000001": ["국밥"], "000002": ["냉면", "냉면"]},
        {"000001": _GROUPS["000001"], "000002": []},
        {"000001": [], "000002": "우동"},
    ],
)
def test_invalid_group_answer_rejects_both_without_retry(selected):
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(200, json=_group_response(selected))

    with pytest.raises(SearchError):
        _run_groups(respond, _GROUPS)
    assert len(calls) == 1


@pytest.mark.parametrize(
    "groups",
    [
        {},
        {"a": ("국밥",)},
        {**_GROUPS, "extra": ("우동",)},
        {"a": ("국밥",), "b": ("우동", "우동")},
        {"a": ("국밥",), "b": ()},
        *[{"a": ("국밥",), key: ("우동",)} for key in ("", "a-b", "한글", "a\n", "a" * 33, 2)],
    ],
)
def test_invalid_groups_never_reach_provider(groups):
    with pytest.raises(SearchError):
        _run_groups(lambda _: pytest.fail("잘못된 그룹으로 요청함"), groups)


def test_group_limits_count_candidates_and_characters_across_both_directions():
    # 양쪽에 같은 15자 후보가 있어도 각각 합산하면 정확히 500개, 7,500자다.
    names = tuple(f"메뉴{i:013d}" for i in range(250))
    groups = {"a": names, "b": names}
    response = httpx.Response(200, json=_group_response({"a": [], "b": []}))
    assert _run_groups(lambda _: response, groups) == {"a": (), "b": ()}

    # 개수와 글자 수 중 한쪽만 초과하는 경우를 분리한다.
    short = tuple(str(i) for i in range(251))
    for invalid in (
        {"a": short, "b": short[:-1]},
        {"a": names, "b": (*names[:-1], names[-1] + "면")},
    ):
        with pytest.raises(SearchError):
            _run_groups(lambda _: pytest.fail("합산 한도를 초과해 요청함"), invalid)


@pytest.mark.parametrize("failure", ["rate_limit", "missing_search", "outside_domain"])
def test_group_search_failure_does_not_fall_back_to_separate_requests(failure):
    calls = []

    def respond(request):
        calls.append(request)
        if failure == "rate_limit":
            return httpx.Response(429, text=_KEY)
        data = _group_response({"000001": ["국밥"], "000002": ["우동"]})
        if failure == "missing_search":
            data["output"].pop(0)
        else:
            data["output"][0]["action"]["sources"] = [{"type": "url", "url": "https://other.org/"}]
        return httpx.Response(200, json=data)

    with pytest.raises(SearchError) as raised:
        _run_groups(respond, _GROUPS)
    assert len(calls) == 1
    assert _KEY not in str(raised.value)


@pytest.mark.parametrize("special", ['명품 먹거리 "대야식당" 소고기무국', r"가게\우동"])
def test_special_choices_use_safe_ids_without_changing_names(special):
    choices = (special, "g0_0", "우동")

    def respond(request):
        payload = json.loads(request.content)
        schema = payload["text"]["format"]["schema"]
        ids = schema["properties"]["choices"]["items"]["enum"]
        lookup = json.loads(payload["input"].splitlines()[-1])["choices"]
        assert [lookup[i] for i in ids] == list(choices)
        assert all(i.isascii() and i.replace("_", "").isalnum() for i in ids)
        return httpx.Response(200, json=_response(ids[1], ids[0]))

    assert _run(respond, choices=choices) == ("g0_0", special)


@pytest.mark.parametrize("bad", ["wrong_group", "name", "duplicate"])
def test_encoded_choices_still_check_groups_and_duplicates(bad):
    groups = {"east": ('식당 "우동"',), "west": ("국밥",)}

    def respond(request):
        payload = json.loads(request.content)
        fields = payload["text"]["format"]["schema"]["properties"]
        east, west = (fields[k]["items"]["enum"][0] for k in groups)
        assert east != west
        invalid = {"wrong_group": [west], "name": list(groups["east"]), "duplicate": [east, east]}
        return httpx.Response(200, json=_group_response({"east": invalid[bad], "west": [west]}))

    with pytest.raises(SearchError):
        _run_groups(respond, groups)


def _run_matches(response, groups=None):
    from kortravelcommon.ai_search import search_choice_matches

    def respond(request):
        payload = json.loads(request.content)
        assert payload["service_tier"] == "flex"
        assert payload["max_tool_calls"] == 3
        assert "matched" in payload["instructions"]
        fmt = payload["text"]["format"]
        assert fmt["strict"]
        item = fmt["schema"]["properties"]["choices"]["items"]
        assert item["properties"]["matched"] == {"type": "boolean"}
        assert item["required"] == ["name", "matched"] and not item["additionalProperties"]
        data = _response()
        data["output"][-1]["content"][0]["text"] = json.dumps(response)
        return httpx.Response(200, json=data)

    return asyncio.run(
        search_choice_matches(
            api_key=_KEY,
            prompt=_PROMPT,
            groups=groups or {"choices": _CHOICES},
            allowed_domains=_DOMAINS,
            transport=httpx.MockTransport(respond),
        )
    )


def test_matching_keeps_unlisted_names_separate_and_checks_each_group():
    from kortravelcommon.ai_search import ChoiceMatch

    result = _run_matches(
        {
            "choices": [
                {"name": '한우 "특" 국밥', "matched": True},
                {"name": "도토리묵", "matched": False},
            ],
            "south": [{"name": "칼국수", "matched": False}],
        },
        {"choices": ('한우 "특" 국밥',), "south": ("칼국수",)},
    )
    assert result == {
        "choices": (ChoiceMatch('한우 "특" 국밥', True), ChoiceMatch("도토리묵", False)),
        "south": (ChoiceMatch("칼국수", True),),
    }
    assert _run_matches({"choices": []}) == {"choices": ()}


@pytest.mark.parametrize(
    "invalid",
    [
        {"name": "해장국", "matched": True},
        {"name": "비빔밥", "matched": 1},
        {"name": "비빔밥", "matched": "true"},
        {"name": "비빔밥", "matched": True, "price": 100},
        {"name": _KEY, "matched": False},
        {"name": "https://example.com", "matched": False},
        {"name": "탕\n면", "matched": False},
        {"name": "", "matched": False},
        {"name": "면" * 201, "matched": False},
        "비빔밥",
    ],
)
def test_matching_rejects_invalid_entries(invalid):
    with pytest.raises(SearchError):
        _run_matches({"choices": [invalid]})


def test_matching_rejects_duplicates_too_many_and_wrong_group():
    for entries in [
        [{"name": "우동", "matched": False}] * 2,
        [{"name": name, "matched": True} for name in _CHOICES],
        [{"name": "칼국수", "matched": False}],
    ]:
        with pytest.raises(SearchError):
            _run_matches(
                {"choices": entries, "south": []}, {"choices": _CHOICES, "south": ("칼국수",)}
            )


def test_same_hangul_across_normalizations():
    import unicodedata

    def nfd(name):
        return unicodedata.normalize("NFD", name)

    entry = {"name": nfd("비빔밥"), "matched": False}
    assert _run_matches({"choices": [entry]})["choices"][0].name == "비빔밥"
    with pytest.raises(SearchError):
        _run_matches({"choices": [entry, {"name": "비빔밥", "matched": True}]})
    with pytest.raises(SearchError):
        _run_matches({"choices": [], "other": [entry]}, {"choices": _CHOICES, "other": ("면",)})


@pytest.mark.parametrize("name", ["//example.org", "naver.com/menu", "**우동** (8,000원)"])
def test_no_web_or_price_markup(name):
    with pytest.raises(SearchError):
        _run_matches({"choices": [{"name": name, "matched": False}]})


def test_group_selection_uses_original_request_snapshot():
    from kortravelcommon.ai_search import search_choice_groups

    groups = {"north": _CHOICES, "south": ("칼국수",)}

    def respond(request):
        del groups["south"]
        data = _response()
        data["output"][-1]["content"][0]["text"] = json.dumps({"north": [], "south": ["칼국수"]})
        return httpx.Response(200, json=data)

    assert asyncio.run(
        search_choice_groups(
            api_key=_KEY,
            prompt=_PROMPT,
            groups=groups,
            allowed_domains=_DOMAINS,
            transport=httpx.MockTransport(respond),
        )
    ) == {"north": (), "south": ("칼국수",)}


@pytest.mark.parametrize("budget", [1, 2, 3])
def test_tool_budget_is_independent_of_selection_limit(budget):
    calls = []
    data = _response(*_CHOICES[:3])
    call, answer = data["output"]
    data["output"] = [call] * budget + [answer]

    def respond(request):
        calls.append(json.loads(request.content)["max_tool_calls"])
        return httpx.Response(200, json=data)

    assert _run(respond, max_tool_calls=budget) == _CHOICES[:3]
    data["output"].insert(0, call)
    with pytest.raises(SearchError):
        _run(respond, max_tool_calls=budget)
    assert calls == [budget, budget]
