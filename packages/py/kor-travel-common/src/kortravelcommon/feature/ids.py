# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-map@4cbf0770 src/kortravelmap/core/ids.py
# Modified: 2026-12-21 Common Feature 모듈로 분리하고 의존 경로와 계약을 정리함
"""Map-compatible aliases and UUIDs. Never derive identity from a mutable alias."""

from __future__ import annotations

import hashlib
import os
import time
import uuid
from typing import Final

FEATURE_ID_HASH_LENGTH: Final[int] = 16
"""SHA1 hex digest의 prefix 길이 (16 hex chars = 64 bits)."""

_BJD_FALLBACK: Final[str] = "global"
"""``bjd_code``가 미상일 때 사용하는 placeholder. 행정구역 외 (해상/공해 등)
또는 매핑 실패 시."""


def make_feature_id(
    *,
    bjd_code: str | None,
    kind: str,
    category: str,
    source_type: str,
    source_natural_key: str,
    content_hash: str | None = None,
) -> str:
    """결정적으로 ``feature_id``를 계산한다 (ADR-009 SPEC V8 D-2).

    Parameters
    ----------
    bjd_code
        법정동 코드 (10자리). 미상 시 ``None`` → ``'global'``로 대체.
    kind
        ``FeatureKind.value`` 또는 동등 문자열 (``'place'``/``'event'``/
        ``'notice'``/``'price'``/``'weather'``/``'route'``/``'area'``).
        prefix 1자만 ID에 박힘 (``'p'``/``'e'``/``'n'``/...).
    category
        카테고리 enum value (예: ``'PLACE_RESTAURANT'``,
        ``'EVENT_FESTIVAL'``).
    source_type
        provider 또는 dataset 타입 (예: ``'krex_rest_area'``).
    source_natural_key
        source 시스템 내 자연키 (예: rest area code ``'RA00012'``).
    content_hash
        선택. payload 변경을 ID에 반영하고 싶을 때 사용 (기본 ``None``).
        ``None``이면 같은 자연키는 항상 같은 ID.

    Returns
    -------
    str
        ``f_{bjd_code or 'global'}_{kind[0]}_{sha1(input)[:16]}``.

    Raises
    ------
    ValueError
        ``kind``/``category``/``source_type``/``source_natural_key`` 중 하나라도
        빈 문자열이거나 ``|`` 구분자가 포함된 경우.

    Examples
    --------
    >>> make_feature_id(
    ...     bjd_code="1168010100",
    ...     kind="place",
    ...     category="PLACE_RESTAURANT",
    ...     source_type="krex_rest_area",
    ...     source_natural_key="RA00012",
    ... )
    'f_1168010100_p_5e5e9954c7b19d9e'

    >>> # 같은 입력 → 같은 ID (idempotent)
    >>> a = make_feature_id(bjd_code=None, kind="event", category="EVENT_FESTIVAL",
    ...                     source_type="tour_api", source_natural_key="EVT001")
    >>> b = make_feature_id(bjd_code=None, kind="event", category="EVENT_FESTIVAL",
    ...                     source_type="tour_api", source_natural_key="EVT001")
    >>> a == b
    True
    >>> a.startswith("f_global_e_")
    True
    """
    _validate_component("kind", kind)
    _validate_component("category", category)
    _validate_component("source_type", source_type)
    _validate_component("source_natural_key", source_natural_key)

    bjd_part = bjd_code if bjd_code else _BJD_FALLBACK
    kind_str = str(kind)  # FeatureKind StrEnum도 그대로 처리
    kind_prefix = kind_str[0]

    raw = (
        f"{bjd_part}|{kind_str}|{category}|{source_type}|{source_natural_key}|{content_hash or ''}"
    )
    digest = hashlib.sha1(raw.encode("utf-8"), usedforsecurity=False).hexdigest()
    return f"f_{bjd_part}_{kind_prefix}_{digest[:FEATURE_ID_HASH_LENGTH]}"


def _validate_component(name: str, value: str) -> None:
    """단일 구성요소 검증. 빈 값 또는 ``|`` 포함은 ID 충돌 위험."""
    if not value:
        raise ValueError(f"{name!r}은 비어 있을 수 없음 (ADR-009).")
    if "|" in str(value):
        raise ValueError(
            f"{name!r}에 '|' 문자가 포함됨 — 구분자 충돌로 결정성 깨짐 (ADR-009). value={value!r}"
        )


# ── feature_uuid_from_legacy (T-VN-32A, ADR-068) ───────────────────────────


FEATURE_UUID_NAMESPACE: Final[uuid.UUID] = uuid.uuid5(
    uuid.NAMESPACE_URL, "kor-travel-map:feature-uuid:v1"
)
"""legacy ``f_*`` feature_id → shadow ``feature_uuid`` 파생용 고정 namespace.

파생 근거: ``uuid5(NAMESPACE_URL, 'kor-travel-map:feature-uuid:v1')``
= ``75d60e13-2779-5b06-a920-6b1b892a7c84``. RFC 4122 표준 namespace에서
저장소 식별 문자열로 한 번 더 파생해 다른 시스템의 uuid5 공간과 충돌하지
않는다. **변경 금지** — 값이 바뀌면 backfill된 전 UUID가 갈라진다 (영구 약속,
alembic ``0080_feature_uuid_shadow``의 SQL mirror
``feature.feature_uuid_from_legacy``와 반드시 일치해야 한다).

버전 suffix ``:v1``은 파생 규칙 자체를 재정의해야 할 때(그럴 일이 없어야
한다) 새 namespace임을 명시적으로 드러내기 위한 것이다.
"""


def feature_uuid_from_legacy(feature_id: str) -> uuid.UUID:
    """legacy 문자열 ``feature_id`` → 결정적 shadow ``feature_uuid`` (ADR-068).

    같은 legacy id는 언제 어디서 계산해도 같은 UUID다 — 같은 snapshot에서
    재실행해도, 두 저장소(KTM/PinVi)가 독립 계산해도 동일하다 (T-VN-32C
    checksum 대조의 전제). 입력은 legacy id 문자열 **하나뿐**이며 bjd/category
    등 수정 가능한 속성은 어떤 것도 입력이 아니다 (ADR-068 결정 2의 정신).

    Parameters
    ----------
    feature_id
        legacy feature id (``make_feature_id`` 결과 또는 과거 임의 문자열 id).

    Returns
    -------
    uuid.UUID
        ``uuid5(FEATURE_UUID_NAMESPACE, feature_id)`` — RFC 4122 version 5.

    Raises
    ------
    ValueError
        ``feature_id``가 빈 문자열인 경우.

    Examples
    --------
    >>> str(feature_uuid_from_legacy("f_1168010100_p_3c0c2820e96d28d3"))
    '4232803d-a8a7-57c2-b80b-e13ca8fa1a2a'
    >>> feature_uuid_from_legacy("f_global_e_x") == feature_uuid_from_legacy("f_global_e_x")
    True

    Notes
    -----
    - DB mirror: alembic ``0079``가 만드는 IMMUTABLE SQL 함수
      ``feature.feature_uuid_from_legacy(text)`` (pgcrypto SHA-1 기반 수동
      uuid5 구성)와 결과가 동일하다. 통합 테스트가 고정 벡터로 양쪽을 대조한다.
    - 신규 행의 UUID generator는 본 함수가 **아니다** — T-VN-32C(alembic
      ``0083``)가 비파생 UUIDv7(:func:`make_feature_uuid`)로 결정했다. 본 함수는
      0080 backfill 세대(기존 731,600행)의 값 재현·검증 참조로 존속한다.
    """
    if not feature_id:
        raise ValueError("feature_id는 비어 있을 수 없음 (ADR-068 alias 파생).")
    return uuid.uuid5(FEATURE_UUID_NAMESPACE, feature_id)


def make_feature_uuid(*, _now_ms: int | None = None) -> uuid.UUID:
    """신규 feature의 **비파생** 정본 UUID를 생성한다 (RFC 9562 UUIDv7).

    T-VN-32C 값 전환(0083)부터 신규 행의 ``feature_uuid``는 legacy id 파생
    (:func:`feature_uuid_from_legacy`)이 아니라 본 함수 산출이다 — ADR-068
    결정 1("애플리케이션이 생성하는 UUID surrogate", UUIDv7 채택 시 생성기
    고정)의 그 생성기다.

    설계 고정:

    - **버전 v7**: 상위 48bit = Unix epoch milliseconds, 이후 version(7)·
      variant(0b10) 비트, 나머지 74bit 난수. 시간 정렬성은 **내부 인덱스
      지역성 용도로만** 쓰며 API 계약으로 노출하지 않는다(UUID는 opaque
      string — ADR-068 결정 3).
    - DB mirror: alembic ``0083``의 ``feature.uuid_generate_v7()``(raw SQL
      경로 fill 트리거용 안전망)과 같은 v7 레이아웃 — 통합 테스트가 version/
      variant 비트 동일성을 대조한다.
    - 기존 행의 파생 uuid는 영구 보존된다(0082 identity fence) — 본 함수는
      신규 행 전용이고 :func:`feature_uuid_from_legacy`는 backfill/검증
      참조용으로 존속한다.

    Parameters
    ----------
    _now_ms
        테스트 전용 밀리초 타임스탬프 주입 (기본: 현재 시각).
    """
    now_ms = int(time.time() * 1000) if _now_ms is None else _now_ms
    if now_ms < 0 or now_ms >= 1 << 48:
        raise ValueError("UUIDv7 timestamp가 48bit 범위를 벗어남")
    rand = int.from_bytes(os.urandom(10), "big")  # 80bit 난수 확보
    rand_a = (rand >> 68) & 0x0FFF  # 12bit
    rand_b = rand & ((1 << 62) - 1)  # 62bit
    value = (
        (now_ms << 80)
        | (0x7 << 76)  # version 7
        | (rand_a << 64)
        | (0b10 << 62)  # variant RFC 4122/9562
        | rand_b
    )
    return uuid.UUID(int=value)
