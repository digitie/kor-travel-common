# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""사용자가 선택한 모델로 한 번만 웹 검색을 요청한다."""

import json
from dataclasses import replace

import httpx

from . import providers
from .choices import search_choice_groups, search_choices
from .contracts import SearchError, SearchResult, model_options, parse_result, validate_request
from .matches import ChoiceMatch, search_choice_matches

__all__ = [
    "ChoiceMatch",
    "search_choice_matches",
    "SearchError",
    "SearchResult",
    "model_options",
    "search",
    "search_choice_groups",
    "search_choices",
]


async def search(
    *,
    model: str,
    api_key: str,
    prompt: str,
    max_sources: int = 8,
    transport: httpx.AsyncBaseTransport | None = None,
) -> SearchResult:
    """설정과 상한을 먼저 검사한다. 다른 모델로 대체하거나 자동 재시도하지 않는다."""
    validate_request(model=model, api_key=api_key, prompt=prompt, max_sources=max_sources)
    try:
        payload, citations = await providers.fetch(
            model=model, api_key=api_key, prompt=prompt, transport=transport
        )
    except SearchError:
        raise
    except Exception:
        # 하위 전송 오류의 요청 주소·헤더·원문을 호출자에게 전달하지 않는다.
        pass
    else:
        result = parse_result(payload, citations, max_sources)
        if result.opening_hours and api_key in json.dumps(result.opening_hours, ensure_ascii=False):
            result = replace(result, opening_hours=None)
        # JSON 이스케이프를 푼 뒤에도 인증 정보가 본문에 노출되지 않아야 한다.
        if api_key not in result.detailed_research_content and api_key not in (
            result.gemini_enriched_description or ""
        ):
            return result
    raise SearchError("검색 서비스 요청을 완료하지 못했습니다.")
