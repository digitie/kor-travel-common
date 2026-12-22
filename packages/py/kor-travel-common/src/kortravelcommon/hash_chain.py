# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: pinvi@d64c3fe apps/api/app/services/hash_chain.py
# Derived-From: GENESIS_HASH, compute_content_hash, sha256_hex; 검증 루프는
#   apps/api/app/api/v1/admin/audit.py verify_chain·구간 검증 본문
# Modified: 2026-12-17 — 앱 표·응답 형식을 걷어내고 전체 사슬 검증과 구간 검증을
#   순수 함수로 분리했다.
"""감사 원장의 content hash 사슬(표준 라이브러리만).

행마다 `content_hash = SHA-256(prev_hash + canonical JSON(payload))`를 저장하고 `prev_hash`에
직전 행의 `content_hash`를 둔다. 첫 행의 `prev_hash`는 `GENESIS_HASH`(0 64개)다. 행 하나를
고치거나 지우면 그 뒤 사슬이 어긋난다.

canonical JSON은 `sort_keys=True`, `separators=(",", ":")`, `ensure_ascii=False`,
`default=str`이다. **이 직렬화 규칙은 이미 저장된 사슬과 바이트 단위로 같아야 하므로 바꾸지
않는다.** `default=str` 때문에 datetime·UUID·Decimal은 `str()` 값으로 들어간다 — 시각은
호출자가 `isoformat()`으로 정규화해 넣는 편이 안전하다(같은 시각이 다른 문자열이 되지 않게).

사슬은 변조 **탐지**다. 저장소 쓰기 권한을 가진 쪽이 사슬 전체를 다시 계산해 쓰면 막지 못한다 —
마지막 hash를 원장 밖(경보·외부 저장)에 주기적으로 남기는 일은 소비자가 맡는다.
행 저장·잠금(동시에 두 행이 같은 prev_hash를 잡지 않게 하는 직렬화)도 소비자가 맡는다.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any, TypeVar

__all__ = [
    "GENESIS_HASH",
    "ChainVerification",
    "canonical_json",
    "compute_content_hash",
    "sha256_hex",
    "verify_chain",
    "verify_window",
]

GENESIS_HASH = "0" * 64

_Row = TypeVar("_Row")
_Key = TypeVar("_Key")


def canonical_json(payload: Mapping[str, Any]) -> str:
    """사슬 hash 입력의 정규 직렬화. 저장된 사슬과 호환되도록 규칙을 고정한다.

    "정규"는 dict 키 순서까지만이다. payload를 만드는 쪽이 지킬 것:

    - set·frozenset은 `default=str`로 `str()`이 되어 순서가 실행마다 달라질 수 있다 — 정렬한
      list로 넣는다.
    - `NaN`·`Infinity`는 표준 JSON이 아닌 토큰으로 나온다. 다른 언어 검증기와 맞추려면 넣지 않는다.
    - 키는 모두 `str`이어야 한다. 섞인 형식(`1`과 `"a"`)은 `sort_keys`가 `TypeError`를 낸다.
    - 문자열은 유니코드 정규화를 하지 않는다. NFC·NFD로 다르게 저장된 같은 글자는 다른 hash다 —
      입력에서 정규화(보통 NFC)한다.
    """
    return json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str
    )


def compute_content_hash(prev_hash: str, payload: Mapping[str, Any]) -> str:
    """`SHA-256(prev_hash + canonical_json(payload))`의 16진 소문자 64자."""
    return hashlib.sha256((prev_hash + canonical_json(payload)).encode("utf-8")).hexdigest()


def sha256_hex(value: str) -> str:
    """문자열의 SHA-256 16진 값.

    주의: 소금(salt) 없는 hash다. IPv4 주소·전화번호처럼 값의 공간이 작은 입력은 전수 대입으로
    되돌릴 수 있으므로 "가림"으로 보지 않는다. 가림이 목적이면 `kortravelcommon.pii_masking`을
    쓰거나 소비자 비밀 키로 HMAC을 건다.
    """
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ChainVerification[Key]:
    """검증 결과. `broken_at`은 처음 어긋난 행의 key(없으면 None).

    `rows_checked`는 **실제로 검사한 행 수**다 — 어긋난 행에서 멈추므로 그 행까지 센다. PinVi
    `verify-chain` 응답의 `rows_checked`는 읽은 전체 행 수(`len(rows)`)였다. 응답 의미를
    유지하려면 호출자가 `len(rows)`를 따로 넣는다.
    """

    valid: bool
    broken_at: _Key | None
    rows_checked: int


def verify_chain[Row, Key](
    rows: Iterable[_Row],
    *,
    key: Callable[[_Row], _Key],
    prev_hash: Callable[[_Row], str],
    content_hash: Callable[[_Row], str],
    payload: Callable[[_Row], Mapping[str, Any]],
    anchor: str = GENESIS_HASH,
) -> ChainVerification[_Key]:
    """원장 순서대로 정렬된 **연속** 행의 사슬을 검증한다. 처음 어긋난 행에서 멈춘다.

    각 행은 `prev_hash == 직전 content_hash`(첫 행은 `anchor`)이고
    `content_hash == compute_content_hash(prev_hash, payload(row))`여야 한다. 보존 기간으로 앞쪽
    행을 지운 원장은 `anchor`에 지운 마지막 행의 `content_hash`(보관본)를 준다.

    `payload`는 쓰기 쪽과 **같은 함수**여야 한다. 필드 목록을 여기와 쓰기 쪽에 따로 두면 열이 늘 때
    한쪽만 바뀌어 정상 행이 변조로 판정된다.
    """
    expected_prev = anchor
    checked = 0
    for row in rows:
        checked += 1
        stored_prev = prev_hash(row)
        stored = content_hash(row)
        if stored_prev != expected_prev or stored != compute_content_hash(
            stored_prev, payload(row)
        ):
            return ChainVerification(False, key(row), checked)
        expected_prev = stored
    return ChainVerification(True, None, checked)


def verify_window[Row, Key](
    rows: Iterable[_Row],
    *,
    anchor_prev: str,
    key: Callable[[_Row], _Key],
    prev_hash: Callable[[_Row], str],
    content_hash: Callable[[_Row], str],
    payload: Callable[[_Row], Mapping[str, Any]],
) -> ChainVerification[_Key]:
    """필터로 골라 **비연속일 수 있는** 행 묶음을 검증한다(원장 순서로 정렬해 넘긴다).

    - 첫 행의 `prev_hash`가 `anchor_prev`(원장에서 그 행 바로 앞 행의 `content_hash`, 없으면
      `GENESIS_HASH`)와 같은지 한 번 본다.
    - 각 행이 자기 `prev_hash`로 다시 계산한 `content_hash`와 같은지 본다(필드 변조 탐지).

    행 사이 연결은 보지 않는다(필터 때문에 비연속이다). 행 **삭제**는 연속 구간의
    `verify_chain`만 잡는다.
    """
    checked = 0
    for row in rows:
        checked += 1
        stored_prev = prev_hash(row)
        if checked == 1 and stored_prev != anchor_prev:
            return ChainVerification(False, key(row), checked)
        if content_hash(row) != compute_content_hash(stored_prev, payload(row)):
            return ChainVerification(False, key(row), checked)
    return ChainVerification(True, None, checked)
