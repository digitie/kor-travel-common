# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""요청 검증 오류에서 공개할 위치·종류·표준 안내만 새로 구성한다."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any, cast

from pydantic_core import ErrorType, PydanticKnownError

_NAME = re.compile(r"[a-zA-Z_][a-zA-Z0-9_.-]{0,127}")
_LIMITS = ("gt", "ge", "lt", "le", "multiple_of", "min_length", "max_length")


def _message(kind: str, context: object) -> str:
    # msg에도 사용자 정의 검증기의 예외 원문이나 잘못된 태그 값이 들어갈 수 있다.
    limits = {}
    if isinstance(context, Mapping):
        for key in _LIMITS:
            value = context.get(key)
            if type(value) in (int, float):
                limits[key] = value
    try:
        return PydanticKnownError(cast(ErrorType, kind), limits).message()
    except (KeyError, TypeError, ValueError, OverflowError):
        return "요청 값이 올바르지 않습니다."


def safe_validation_errors(
    errors: object,
    *,
    stringify_indices: bool = False,
    public_extra_fields: frozenset[str] = frozenset(),
) -> list[dict[str, Any]]:
    """원본·예외·URL을 제외한다. 미등록 키는 명시한 공개 필드명만 허용한다."""
    if not isinstance(errors, (list, tuple)):
        return []
    result = []
    for error in errors:
        if not isinstance(error, Mapping):
            continue
        kind = error.get("type")
        if not isinstance(kind, str) or not _NAME.fullmatch(kind):
            kind = "value_error"
        location = error.get("loc")
        parts = list(location) if isinstance(location, (list, tuple)) else []
        if kind == "extra_forbidden" and parts:
            if not isinstance(parts[-1], str) or parts[-1] not in public_extra_fields:
                parts.pop()
        if parts and parts[-1] == "[key]":
            del parts[-2:]
        loc: list[str | int] = []
        for part in parts:
            if type(part) is int and 0 <= part <= 2**63 - 1:
                loc.append(str(part) if stringify_indices else part)
            elif isinstance(part, str) and _NAME.fullmatch(part):
                loc.append(part)
            else:
                break
        result.append({"loc": loc, "type": kind, "msg": _message(kind, error.get("ctx"))})
    return result
