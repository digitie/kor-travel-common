# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""공개 보강본의 허용 필드와 항목별 출처 계약."""

import json

import pytest
from pydantic import ValidationError

from kortravelcommon.ai_search.contracts import parse_result
from kortravelcommon.public_enrichment import PinviPublicData
from kortravelcommon.public_links import normalize_public_link

_URL = "https://Example.ORG:443/store?q=1&utm_id=2&q=&q=3&gclid=x&FBCLID=y#here"
_NORMAL = "https://example.org/store?q=1&q=&q=3"
_OTHER = "https://example.org/booking"
_SOURCES = [{"id": "s", "title": "본점", "url": _URL}, {"id": "b", "title": "예약", "url": _OTHER}]
_CITED = {"source_ids": ["s"]}
_EXHIBITION = {**_CITED, "id": "e", "title": "전시", "description": "작품", "permanent": True}
_RESERVATION = {**_CITED, "target": "단체", "status": "required"}
_HOURS = {
    "timezone": "Asia/Seoul",
    "periods": [{"open": {"day": 5, "time": "2000"}, "close": {"day": 6, "time": "0200"}}],
}
_HOLIDAY = {"timezone": "Asia/Seoul", "special_days": [{"date": "2026-12-25", "is_closed": True}]}


def test_public_link_and_item_use_the_same_normalization():
    assert normalize_public_link(_URL) == normalize_public_link(_NORMAL) == _NORMAL
    data = PinviPublicData(
        sources=_SOURCES,
        exhibitions=[
            {**_EXHIBITION, "url": _NORMAL, "booking_url": _OTHER, "source_ids": ["b", "s"]}
        ],
        reservations=[{**_RESERVATION, "url": _URL}],
    )
    assert data.sources[0].url == data.reservations[0].url == _NORMAL
    assert data.exhibitions[0].booking_url == _OTHER


@pytest.mark.parametrize(
    "url",
    [
        "http://example.org",
        "https://example.org:444/",
        "https://id@example.org",
        *(f"https://example.{suffix}" for suffix in ("internal", "corp", "lan", "local")),
        "https://127.0.0.1",
        "https://naver.me/short",
        "https://example.org/%aq",
        "https://example.org/\u200b",
        "https://example.org/?%74oken=x",
        "https://example.org/?ReDiRect_Uri=elsewhere",
        "https://example.org/" + "a" * 2029,
    ],
)
def test_bad_public_link(url):
    with pytest.raises(ValueError):
        normalize_public_link(url)


@pytest.mark.parametrize(
    "change",
    [
        {"sources": [_SOURCES[0], _SOURCES[0]]},
        {"visit": {"parking": "무료"}},
        {"visit": {"source_ids": ["missing"]}},
        {"tips": [{"source_ids": ["s", "missing"], "text": "안내"}]},
        {"reservations": [{**_RESERVATION, "url": _OTHER}]},
        {"exhibitions": [{**_EXHIBITION, "booking_url": _OTHER}]},
        {"exhibitions": [{**_EXHIBITION, "url": _OTHER}]},
        {"reservations": [{**_RESERVATION, "notes": "메모"}]},
        {"exhibitions": [{**_EXHIBITION, "photo_ids": []}]},
        {"menus": [{**_CITED, "id": "m", "name": "차", "featured": True, "photo_ids": []}]},
        {"photos": []},
        {"confidence": True},
        {"confidence": 6},
    ],
)
def test_invalid_publication(change):
    with pytest.raises(ValidationError):
        PinviPublicData.model_validate({"sources": _SOURCES, **change})


def test_publication_keeps_legacy_scope():
    assert PinviPublicData().model_dump(exclude_unset=True) == {}
    assert PinviPublicData(visit={}).model_dump(exclude_unset=True) == {"visit": {}}
    # 시간 형식 충돌, 역전된 날짜, 메뉴 참조는 송신자가 검사한다.
    PinviPublicData.model_validate(
        {
            "sources": _SOURCES,
            "visit": {**_CITED, "hours": "저녁", "opening_hours": {**_HOURS, "partial": True}},
            "tips": [
                {
                    **_CITED,
                    "text": "차",
                    "menu_id": "m",
                    "start_date": "2026-11-01",
                    "end_date": "2026-10-01",
                }
            ],
        }
    )


@pytest.mark.parametrize("hours", [_HOURS, _HOLIDAY])
@pytest.mark.parametrize("fields", [{}, {"partial": False}, {"partial": True}])
def test_partial_and_omission_are_distinct(hours, fields):
    schedule = {**hours, **fields}
    body = json.dumps({"detailed_research_content": "안내", "opening_hours": schedule})
    assert parse_result(body, (), 1).opening_hours == schedule
    data = {"sources": _SOURCES, "visit": {**_CITED, "opening_hours": schedule}}
    if not fields:
        with pytest.raises(ValidationError):
            PinviPublicData.model_validate(data)
    else:
        public = PinviPublicData.model_validate(data)
        assert public.visit.opening_hours == schedule


@pytest.mark.parametrize(
    "patch",
    [
        {"partial": "false"},
        {"partial": None},
        {"day_groups": {}},
        {"source_text": "원문"},
        {"timezone": "Invalid/Zone"},
        {"timezone": ""},
        {"periods": []},
    ],
)
def test_malformed_hours_are_dropped_only_for_search(patch):
    schedule = {**_HOURS, "partial": True, **patch}
    body = json.dumps({"detailed_research_content": "안내", "opening_hours": schedule})
    result = parse_result(body, (), 1)
    assert result.detailed_research_content == "안내" and result.opening_hours is None
    with pytest.raises(ValidationError):
        PinviPublicData.model_validate(
            {"sources": _SOURCES, "exhibitions": [{**_EXHIBITION, "opening_hours": schedule}]}
        )


@pytest.mark.parametrize("query", ["%FE", "%FF", "가" * 226])
def test_reject_lossy_or_oversized_normalization(query):
    with pytest.raises(ValueError):
        normalize_public_link("https://example.org/?q=" + query)


def test_normalization_at_limit_is_idempotent():
    prefix = "https://example.org/?q="
    url = prefix + "가" * 225
    normalized = normalize_public_link(url)
    assert len(normalized) == 2048
    assert normalize_public_link(normalized) == normalized
