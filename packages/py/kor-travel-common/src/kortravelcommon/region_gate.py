# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-concierge@6944497 backend/ktc/etl/region_gate.py
# Modified: 2026-12-17 — 부분 문자열 대신 어절 단위 일치로 바꿔 "세종대로" 같은 오검출을 막았다.
"""행정구역(시도) 교차 검증 게이트(순수 함수, 표준 라이브러리만).

지역 힌트(사용자 입력·원천 소재지 문구)의 시도와 지오코딩 확정 주소의 시도를 대조해 시도
수준의 불일치("대구 동성로"인데 서울 좌표로 확정)를 자동 확정 전에 잡는다. 역지오코딩 추가
호출 없이 응답에 이미 있는 주소 문자열만 쓴다.

- 축약 별칭("대구"↔"대구광역시", "전북"↔"전라북도"↔"전북특별자치도")은
  ``SIDO_ALIASES``로 정규화한다.
- 어절(공백·구두점으로 나눈 토큰)이 별칭 표기와 **정확히 같을 때만** 시도로 본다. 부분
  문자열로 찾으면 "서울 중구 세종대로"의 "세종대로"가 세종시로, "부산진구"가 부산으로
  잡힌다(원본 Concierge 구현은 공백을 지운 뒤 부분 문자열로 찾았다). 붙여 쓴
  "대구동성로"는 신호 없음(통과)이다 — 정밀도 우선.
- 여러 어절이 시도면 앞의 것을 택한다("경기도 광주시"는 경기). 단독 "광주시"는
  광주광역시로 본다(경기 광주시와 구별할 정보가 없다).

게이트 정책: 힌트나 확정 주소에서 시도를 못 뽑으면 신호가 없으므로 **통과**한다. 둘 다 있고
다르면 **불일치**다. 시군구 수준은 동음 지명 오검출이 잦아 차단 신호로 쓰지 않는다.
"""

from __future__ import annotations

import re

#: canonical 시도 key → 허용 표기. 표기는 어절과 정확히 같아야 한다.
SIDO_ALIASES: dict[str, tuple[str, ...]] = {
    "서울": ("서울특별시", "서울시", "서울"),
    "부산": ("부산광역시", "부산시", "부산"),
    "대구": ("대구광역시", "대구시", "대구"),
    "인천": ("인천광역시", "인천시", "인천"),
    "광주": ("광주광역시", "광주시", "광주"),
    "대전": ("대전광역시", "대전시", "대전"),
    "울산": ("울산광역시", "울산시", "울산"),
    "세종": ("세종특별자치시", "세종시", "세종"),
    "경기": ("경기도", "경기"),
    "강원": ("강원특별자치도", "강원도", "강원"),
    "충북": ("충청북도", "충북"),
    "충남": ("충청남도", "충남"),
    "전북": ("전북특별자치도", "전라북도", "전북"),
    "전남": ("전라남도", "전남"),
    "경북": ("경상북도", "경북"),
    "경남": ("경상남도", "경남"),
    "제주": ("제주특별자치도", "제주도", "제주"),
}

_LOOKUP: dict[str, str] = {
    surface: canonical for canonical, surfaces in SIDO_ALIASES.items() for surface in surfaces
}
_SPLIT = re.compile(r"[\s,()\[\]{}<>/·|;:\"'`]+")
_MAX_CHARS = 2000


def sido_of(text: str | None) -> str | None:
    """텍스트의 첫 시도 어절의 canonical key. 없으면 None."""
    if not isinstance(text, str) or not text:
        return None
    for token in _SPLIT.split(text[:_MAX_CHARS]):
        canonical = _LOOKUP.get(token)
        if canonical is not None:
            return canonical
    return None


def region_conflict(location_hint: str | None, *address_texts: str | None) -> bool:
    """힌트 시도와 확정 주소 시도가 모두 있고 서로 다르면 True(불일치).

    주소는 앞에서부터 시도를 찾은 첫 문자열을 쓴다(도로명에 시도가 없으면 지번 주소). 어느 쪽이든
    시도를 못 뽑으면 신호가 없으므로 False(통과)다.
    """
    hint = sido_of(location_hint)
    if hint is None:
        return False
    for text in address_texts:
        result = sido_of(text)
        if result is not None:
            return hint != result
    return False
