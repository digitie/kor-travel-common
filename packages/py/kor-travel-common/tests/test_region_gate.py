# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-concierge@6944497 backend/tests/test_etl_region_gate.py
# Modified: 2026-12-17 — 원본 사례를 유지하고 조사·붙여 쓰기·알려진 한계 사례를 더했다.
"""행정구역(시도) 교차 검증 게이트."""

import pytest

from kortravelcommon.region_gate import SIDO_ALIASES, region_conflict, sido_of


def test_sido_of_extracts_full_and_abbreviated_forms() -> None:
    assert sido_of("서울특별시 강남구 테헤란로") == "서울"
    assert sido_of("부산광역시 해운대구") == "부산"
    assert sido_of("제주특별자치도 서귀포시") == "제주"
    assert sido_of("대구 동성로") == "대구"
    assert sido_of("전북 전주 한옥마을") == "전북"
    assert sido_of("강원특별자치도 강릉시") == sido_of("강원도 강릉시") == "강원"
    assert sido_of("전북특별자치도 전주시") == sido_of("전라북도") == "전북"


def test_alias_maps_to_same_canonical() -> None:
    assert sido_of("대구") == sido_of("대구광역시")
    assert sido_of("전북") == sido_of("전라북도")
    assert set(SIDO_ALIASES) == {
        "서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종",
        "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주",
    }


def test_first_region_token_wins() -> None:
    assert sido_of("경기도 광주시 오포읍") == "경기"
    assert sido_of("서울 중구 세종대로") == "서울"


@pytest.mark.parametrize("text", ["동성로 맛집", None, "", "   "])
def test_sido_of_returns_none_without_region_token(text) -> None:
    assert sido_of(text) is None


@pytest.mark.parametrize(
    ("text", "sido"),
    [
        ("대구에 있는 카페", "대구"),
        ("제주도에서", "제주"),
        ("서울시청 근처", "서울"),
        ("서울특별시중구", "서울"),
        ("부산진구 서면", "부산"),
        ("대구동성로", "대구"),
        ("세종대로 맛집", "세종"),  # 알려진 한계(모듈 docstring)
    ],
)
def test_attached_particles_and_known_limit(text, sido) -> None:
    assert sido_of(text) == sido


def test_region_conflict_cases() -> None:
    assert region_conflict("대구 동성로", "서울특별시 중구 세종대로") is True
    assert region_conflict("대구 동성로", "대구광역시 중구 동성로") is False
    assert region_conflict("동성로 카페", "서울특별시 중구") is False
    assert region_conflict("대구 동성로", "중구 동성로2가") is False
    assert region_conflict("대구 동성로", None, "서울특별시 중구 을지로") is True
    # 시도 없는 도로명 뒤 지번 주소에서 찾는다.
    assert region_conflict("서울 시청", "중구 태평로", "서울특별시 중구 태평로1가 31") is False
    # 알려진 한계: 시도 접두 없는 "세종대로"는 세종으로 읽힌다(원본 동작 유지).
    assert region_conflict("서울 시청", "세종대로 110", "서울특별시 중구 태평로1가 31") is True
    assert region_conflict("대구 동성로") is False
