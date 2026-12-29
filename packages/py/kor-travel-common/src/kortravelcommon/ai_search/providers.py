# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""고정된 검색 API에 한 번만 요청하고, 답변과 선택적 인용을 구분한다."""

import json
from dataclasses import replace
from typing import Any, Literal

import httpx

from ..http import bounded_request
from .contracts import (
    _MAX_SOURCES,
    SYSTEM_INSTRUCTION,
    SearchError,
    SearchResult,
    _sources,
    _unique_fields,
    parse_result,
    validate_request,
)

# 공식 계약 확인 (2026-12-15)
# https://developers.openai.com/api/docs/guides/tools-web-search
# https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool
# 요청당 검색은 한 번뿐이다. 검색에 실패하면 최종 본문은 보존하고 인용만 버린다.
_MAX_SEARCHES = 1
_MAX_TOKENS = 4096
_MAX_BYTES = 1024 * 1024
_TIMEOUT = 60.0


def _blocks(value: object) -> list[dict[str, Any]]:
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise ValueError
    return value


def _urls(metadata: object, kind: str) -> list[str]:
    # 인용이 없어도 본문은 유효하다. 검색 후보와 모델이 본문에 쓴 주소는 제외한다.
    if not isinstance(metadata, list):
        return []
    return [
        item["url"]
        for item in metadata
        if isinstance(item, dict) and item.get("type") == kind and isinstance(item.get("url"), str)
    ]


def _openai(data: dict[str, Any]) -> tuple[str, list[str]]:
    if data["status"] != "completed" or data.get("error") or data.get("incomplete_details"):
        raise ValueError
    parts: list[str] = []
    urls: list[str] = []
    search_failed = False
    for item in _blocks(data["output"]):
        if item["type"] == "reasoning":
            continue
        if item["type"] == "web_search_call":
            if item.get("status") not in (None, "completed") or item.get("error"):
                search_failed = True
            continue
        if item["status"] != "completed":
            raise ValueError
        if item["type"] != "message" or item["role"] != "assistant":
            raise ValueError
        if item.get("phase") == "commentary":
            continue
        for block in _blocks(item["content"]):
            if block["type"] != "output_text":
                raise ValueError
            parts.append(block["text"])
            urls.extend(_urls(block.get("annotations"), "url_citation"))
    return "".join(parts), [] if search_failed else urls


def _anthropic(data: dict[str, Any]) -> tuple[str, list[str]]:
    if (
        data["type"] != "message"
        or data["role"] != "assistant"
        or data["stop_reason"] != "end_turn"
        or data.get("error")
    ):
        raise ValueError
    parts: list[str] = []
    urls: list[str] = []
    search_failed = False
    for block in _blocks(data["content"]):
        kind = block["type"]
        if kind in ("thinking", "redacted_thinking"):
            continue
        if kind == "server_tool_use":
            if block["name"] != "web_search":
                raise ValueError
            # 도구 호출 전 안내 문구는 최종 답변에서 제외한다.
            parts.clear()
            urls.clear()
        elif kind == "web_search_tool_result":
            # HTTP 200이어도 검색 실패는 목록 대신 오류 객체로 온다.
            content = block.get("content")
            if isinstance(content, dict) and (
                content.get("type") == "web_search_tool_result_error" or "error_code" in content
            ):
                search_failed = True
        elif kind == "text":
            parts.append(block["text"])
            urls.extend(_urls(block.get("citations"), "web_search_result_location"))
        else:
            raise ValueError
    # 인용 경계가 JSON 문자열 한가운데일 수도 있어 공백과 줄바꿈을 그대로 둔다.
    return "".join(parts), [] if search_failed else urls


async def fetch(
    *,
    model: str,
    api_key: str,
    prompt: str,
    transport: httpx.AsyncBaseTransport | None = None,
) -> tuple[str, tuple[str, ...]]:
    """검색 결과 본문과 인용 메타데이터를 분리한다. URL을 직접 방문하지 않는다."""
    text, citations, _ = await _fetch(
        model=model, api_key=api_key, prompt=prompt, transport=transport
    )
    return text, citations


async def search_with_tool_sources(
    *,
    model: str,
    api_key: str,
    prompt: str,
    max_sources: int = 8,
    reasoning_effort: Literal["low"] | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> tuple[SearchResult, tuple[str, ...]]:
    """답변의 인용과 완료된 검색 도구의 출처를 별도로 반환한다.

    max_sources는 답변 인용 수다. 근거 대조에는 1 MiB 이내 응답의 도구 출처 전체를 쓴다.
    """
    if model != "gpt-6-luna" or reasoning_effort not in (None, "low"):
        raise SearchError("지원하지 않는 도구 출처 검색 설정입니다.")
    payload, citations, sources = await _fetch(
        model=model,
        api_key=api_key,
        prompt=prompt,
        transport=transport,
        max_sources=max_sources,
        include_tool_sources=True,
        reasoning_effort=reasoning_effort,
    )
    return _parse_answer(payload, citations, max_sources, api_key), sources


def _parse_answer(
    payload: str, citations: tuple[str, ...], max_sources: int, api_key: str
) -> SearchResult:
    """JSON 이스케이프를 푼 뒤에도 인증 정보가 남지 않게 한다."""
    result = parse_result(payload, citations, max_sources)
    if result.opening_hours and api_key in json.dumps(result.opening_hours, ensure_ascii=False):
        result = replace(result, opening_hours=None)
    if api_key in result.detailed_research_content or api_key in (
        result.gemini_enriched_description or ""
    ):
        raise SearchError("검색 서비스 요청을 완료하지 못했습니다.")
    return result


def _tool_sources(data: dict[str, Any], api_key: str) -> tuple[str, ...]:
    # 일부 호출이 실패해도 완료된 호출의 출처만 독립적으로 확인한다.
    urls = []
    for item in data["output"]:
        if (
            item["type"] == "web_search_call"
            and item.get("status") == "completed"
            and not item.get("error")
            and isinstance(action := item.get("action"), dict)
        ):
            urls.extend(_urls(action.get("sources"), "url"))
    return _sources(tuple(url for url in urls if api_key not in url), len(urls))


async def _fetch(
    *,
    model: str,
    api_key: str,
    prompt: str,
    transport: httpx.AsyncBaseTransport | None,
    max_sources: int = _MAX_SOURCES,
    include_tool_sources: bool = False,
    reasoning_effort: Literal["low"] | None = None,
) -> tuple[str, tuple[str, ...], tuple[str, ...]]:
    validate_request(model=model, api_key=api_key, prompt=prompt, max_sources=max_sources)
    if model == "gpt-6-luna":
        url = "https://api.openai.com/v1/responses"
        headers = {"Authorization": f"Bearer {api_key}"}
        payload = {
            "model": model,
            "instructions": SYSTEM_INSTRUCTION,
            "input": prompt,
            "store": False,
            "tools": [{"type": "web_search"}],
            "tool_choice": "required",
            "max_tool_calls": _MAX_SEARCHES,
            "max_output_tokens": _MAX_TOKENS,
        }
        if include_tool_sources:
            payload["include"] = ["web_search_call.action.sources"]
        if reasoning_effort is not None:
            payload["reasoning"] = {"effort": reasoning_effort}
        extract = _openai
    elif model == "claude-haiku-5-5":
        url = "https://api.anthropic.com/v1/messages"
        headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01"}
        payload = {
            "model": model,
            "system": SYSTEM_INSTRUCTION,
            "messages": [{"role": "user", "content": prompt}],
            "tools": [
                {"type": "web_search_20250305", "name": "web_search", "max_uses": _MAX_SEARCHES}
            ],
            "tool_choice": {"type": "tool", "name": "web_search"},
            "max_tokens": _MAX_TOKENS,
        }
        extract = _anthropic
    else:
        raise SearchError("지원하지 않는 검색 모델입니다.")

    try:
        data = await _post(url, headers, payload, transport, _TIMEOUT)
        text, citations = extract(data)
        if text.strip() and api_key not in text:
            urls = tuple(source for source in citations if api_key not in source)
            sources = _tool_sources(data, api_key) if include_tool_sources else ()
            return text, _sources(urls, max_sources), sources
    except Exception:
        # 전송 예외에는 헤더·요청·응답이 남는다. 취소는 전파하고 예외 연결도 끊는다.
        pass
    raise SearchError("웹 검색 응답을 확인할 수 없습니다.")


async def _post(
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any],
    transport: httpx.AsyncBaseTransport | None,
    timeout: float,
) -> dict[str, Any]:
    """호출처는 외부 예외가 공급자 경계를 넘지 않게 처리한다."""
    async with httpx.AsyncClient(
        transport=transport, trust_env=False, timeout=httpx.Timeout(timeout, connect=5.0)
    ) as client:
        response = await bounded_request(
            client,
            "POST",
            url,
            headers=headers,
            json=payload,
            max_response_bytes=_MAX_BYTES,
            total_timeout_seconds=timeout,
        )
    if response.status_code != 200:
        raise ValueError
    return json.loads(response.content.decode("utf-8"), object_pairs_hook=_unique_fields)
