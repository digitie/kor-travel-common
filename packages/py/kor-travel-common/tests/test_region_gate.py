# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-concierge@6944497 backend/tests/test_etl_region_gate.py
# Modified: 2026-12-17 — 원본 사례를 유지하고 어절 단위 일치의 오검출 방지 사례를 더했다.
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
    assert sido_of("(경기) 광주") == "경기"


@pytest.mark.parametrize(
    "text",
    [
        "동성로 맛집",
        None,
        "",
        "세종대로 맛집",  # 서울 중구 세종대로 — 세종시가 아니다
        "부산진구 서면",  # 부산의 구이지만 시도 어절이 없다
        "대구동성로",  # 붙여 쓴 표기는 신호 없음(정밀도 우선)
        "서울숲",
    ],
)
def test_sido_of_returns_none_without_region_token(text) -> None:
    assert sido_of(text) is None


def test_region_conflict_cases() -> None:
    assert region_conflict("대구 동성로", "서울특별시 중구 세종대로") is True
    assert region_conflict("대구 동성로", "대구광역시 중구 동성로") is False
    assert region_conflict("동성로 카페", "서울특별시 중구") is False
    assert region_conflict("대구 동성로", "중구 동성로2가") is False
    assert region_conflict("대구 동성로", None, "서울특별시 중구 을지로") is True
    # 시도 없는 도로명 뒤 지번 주소에서 찾는다.
    assert region_conflict("서울 시청", "세종대로 110", "서울특별시 중구 태평로1가 31") is False
    # 원본 부분 문자열 방식은 "세종대로"를 세종시로 보고 서울 결과와 충돌시켰다.
    assert region_conflict("세종대로 맛집", "서울특별시 중구 세종대로 110") is False
    assert region_conflict("대구 동성로") is False
