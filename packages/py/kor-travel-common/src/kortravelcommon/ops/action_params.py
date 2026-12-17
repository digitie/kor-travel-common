# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Original implementation for kor-travel-common.
"""동작 매개변수 명세 검사(parity §3.1) — UI `ops-action-params.ts`와 같은 규칙.

서버가 `OpsAllowedAction.params`로 내려 준 명세를 요청 `params`에 다시 적용한다. UI 검사는 편의일
뿐이고 이 검사가 방어선이다. 반환은 거절 코드(UPPER_SNAKE) 또는 None.

- 조건(`when`, 선택지 `when` 포함)은 명세에서 **앞선** 매개변수만 가리킨다
  (UI가 위에서 아래로 그린다).
  어기면 명세 오류(`ValueError`)다.
- 명세에 없는 키, 조건이 맞지 않아 숨은 매개변수의 값은 거절한다(`BAD_PARAMS`).
- 보이는 필수 매개변수가 비면 `PARAM_REQUIRED`.
- 형식이 틀리면 `BAD_PARAMS`, 범위·길이·개수를 넘으면 `PARAM_OUT_OF_RANGE`, 허용되지 않은
  선택지면 `PARAM_INVALID_OPTION`, cron이 틀리면 `PARAM_INVALID_CRON`.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from typing import Any

from .models import OpsActionParam

__all__ = ["param_visible", "validate_action_params", "validate_cron"]

_CRON_RANGES = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))
_CRON_TERM = re.compile(r"^(\*|[0-9]{1,2}(?:-[0-9]{1,2})?)(?:/([0-9]{1,2}))?$")


def validate_cron(expr: str, *, min_minute_step: int | None = None, max_length: int = 120) -> bool:
    """5필드 cron(분 시 일 월 요일). 목록·범위·간격을 허용한다.

    `min_minute_step`을 주면 분 필드는 단일 값이나 `*/N`(N ≥ 값)만 허용한다
    (지나치게 잦은 실행 방지).
    """
    if not isinstance(expr, str) or len(expr) > max_length:
        return False
    fields = expr.split()
    if len(fields) != 5:
        return False
    for index, (field, (low, high)) in enumerate(zip(fields, _CRON_RANGES, strict=True)):
        for term in field.split(","):
            match = _CRON_TERM.match(term)
            if not match:
                return False
            base, step = match.group(1), match.group(2)
            if step is not None and not 1 <= int(step) <= high:
                return False
            if base != "*":
                parts = [int(p) for p in base.split("-")]
                if any(not low <= p <= high for p in parts):
                    return False
                if len(parts) == 2 and parts[0] > parts[1]:
                    return False
        if index == 0 and min_minute_step is not None:
            single = re.fullmatch(r"[0-9]{1,2}", field) is not None
            spaced = re.fullmatch(r"\*/([0-9]{1,2})", field)
            if not single and not (spaced and int(spaced.group(1)) >= min_minute_step):
                return False
    return True


def _as_text(value: Any) -> str | None:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (str, int, float)):
        return str(value)
    return None


def _condition_holds(when: Mapping[str, Sequence[str]] | None, values: Mapping[str, Any]) -> bool:
    if not when:
        return True
    for name, allowed in when.items():
        text = _as_text(values.get(name))
        if text is None or text not in allowed:
            return False
    return True


def param_visible(param: OpsActionParam, values: Mapping[str, Any]) -> bool:
    """`when` 조건이 모두 맞는가(조건이 가리키는 값은 보낸 값 그대로 문자열로 비교)."""
    return _condition_holds(param.when, values)


def _empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip()) or value == []


def _check(param: OpsActionParam, value: Any, values: Mapping[str, Any]) -> str | None:
    kind = param.kind
    if kind in ("text", "textarea", "cron"):
        if not isinstance(value, str):
            return "BAD_PARAMS"
        if param.max_length is not None and len(value) > param.max_length:
            return "PARAM_OUT_OF_RANGE"
        if kind == "cron" and not validate_cron(
            value.strip(), min_minute_step=param.min_minute_step,
            max_length=param.max_length or 120,
        ):
            return "PARAM_INVALID_CRON"
        return None
    if kind in ("integer", "number"):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return "BAD_PARAMS"
        if kind == "integer" and not isinstance(value, int):
            return "BAD_PARAMS"
        if isinstance(value, float) and not math.isfinite(value):
            return "BAD_PARAMS"
        if (param.min is not None and value < param.min) or (
            param.max is not None and value > param.max
        ):
            return "PARAM_OUT_OF_RANGE"
        return None
    if kind == "boolean":
        return None if isinstance(value, bool) else "BAD_PARAMS"
    if kind == "select":
        if not isinstance(value, str):
            return "BAD_PARAMS"
        allowed = [
            option.value for option in param.options or ()
            if _condition_holds(option.when, values)
        ]
        return None if value in allowed else "PARAM_INVALID_OPTION"
    if kind == "list":
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            return "BAD_PARAMS"
        if any(not item.strip() for item in value) or len(set(value)) != len(value):
            return "BAD_PARAMS"
        if param.max_items is not None and len(value) > param.max_items:
            return "PARAM_OUT_OF_RANGE"
        if param.max_length is not None and any(len(item) > param.max_length for item in value):
            return "PARAM_OUT_OF_RANGE"
        return None
    return "BAD_PARAMS"  # pragma: no cover - Literal이 막는다


def validate_action_params(
    spec: Sequence[OpsActionParam] | None, params: Mapping[str, Any],
) -> str | None:
    """명세 `spec`으로 요청 `params`를 검사한다. 명세가 None이면 params가 비어야 한다."""
    if not spec:
        return "BAD_PARAMS" if params else None
    names = {param.name for param in spec}
    if len(names) != len(spec):
        raise ValueError("매개변수 이름이 겹친다.")
    seen: set[str] = set()
    for param in spec:
        refs = set(param.when or {}).union(
            *((option.when or {}).keys() for option in param.options or ())
        )
        if not refs <= seen:
            raise ValueError(f"{param.name}의 조건은 앞선 매개변수만 가리킬 수 있다.")
        seen.add(param.name)
    if not set(params) <= names:
        return "BAD_PARAMS"
    for param in spec:
        present = param.name in params
        if not param_visible(param, params):
            if present:
                return "BAD_PARAMS"
            continue
        value = params.get(param.name)
        if _empty(value):
            if param.required:
                return "PARAM_REQUIRED"
            if present and value is not None:
                return "BAD_PARAMS"  # 빈 문자열·빈 목록 대신 키를 빼거나 null을 보낸다
            continue
        error = _check(param, value, params)
        if error:
            return error
    return None
