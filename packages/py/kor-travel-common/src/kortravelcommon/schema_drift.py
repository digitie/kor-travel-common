# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-transport@2a85eb67 backend/app/services/schema_drift.py
# Modified: 2026-12-17 — 앱 설정·자체 예외 목록·가림을 주입받고 공용 가림을 기본으로 썼다.
"""원천 형식 변경(schema drift) 감지와 기록용 문장(표준 라이브러리만).

provider 라이브러리가 파싱하는 원천은 라이브러리가 같은 검사를 한다
(``<Lib>SchemaDriftError``). 이 모듈은 앱이 원천 응답 dict를 직접 읽는 경로의 키 검사와,
라이브러리 drift 예외를 실행 기록·실패 분류에 남기는 도구를 둔다.

규칙(2026-12-02 휴게소 필드 개명 사고의 재발 방지): 행이 1개 이상인 응답에서, 선언한
필드의 alias가 **모든 행에서 하나도 없으면**(키 부재) 형식 변경이다. 키는 있는데 값이 빈
것과 일부 행에만 없는 것(희소 필드)은 정상이다. 처음 보는 키만으로는 실패시키지 않고 예외
문장에 같이 싣는다. 문장에는 키 이름만 담고 값은 담지 않는다.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any
from urllib.parse import quote, unquote

#: drift 문장에 싣는 "처음 보는 키"의 최대 개수.
UNEXPECTED_KEY_LIMIT = 10
#: 실행 기록에 남기는 문장의 기본 최대 길이.
RUN_ERROR_MESSAGE_LIMIT = 500
#: 형식 변경으로 실패한 실행·op의 고정 오류 코드(Dagster failure metadata ``error_code`` 등).
SOURCE_SCHEMA_DRIFT = "SOURCE_SCHEMA_DRIFT"
#: 원천 전체의 형식 변경으로 판정한 대상 기록의 앞머리. 대상별 실패 대기에 세지 않는다.
SOURCE_WIDE_DRIFT_PREFIX = SOURCE_SCHEMA_DRIFT + ": "
#: 라이브러리 drift 예외의 ``code``. 이름 관례 밖의 예외도 이 code면 형식 변경이다.
DRIFT_CODES = frozenset({"SCHEMA_DRIFT", "ENVELOPE_DRIFT"})
_DRIFT_NAME = re.compile(r"\w*SchemaDriftError\b|\[(?:SCHEMA|ENVELOPE)_DRIFT\]")
_KEY_DISPLAY_CHARS = 80


def _key(value: object) -> str:
    """키 이름도 원천이 보낸 값이므로 길이를 자르고 제어 문자를 지운다."""
    text = "".join(ch for ch in str(value) if ch.isprintable())
    return text[:_KEY_DISPLAY_CHARS]


class SourceSchemaDriftError(ValueError):
    """원천 응답(또는 SDK 모델)의 선언 필드가 응답 전체에서 사라졌다(형식 변경)."""

    def __init__(
        self,
        source: str,
        endpoint: str,
        missing: Mapping[str, tuple[str, ...]],
        unexpected: tuple[str, ...],
    ) -> None:
        self.source = source
        self.endpoint = endpoint
        self.missing = dict(missing)
        self.unexpected = unexpected
        missing_text = ", ".join(
            f"{name}({'|'.join(aliases)})" for name, aliases in self.missing.items()
        )
        super().__init__(
            f"{source} 원천 형식 변경: {endpoint} 응답 모든 행에 필드 {missing_text} 키가 없습니다"
            f"; 처음 보는 키 [{', '.join(unexpected)}]"
        )


def check_schema_drift(
    source: str,
    endpoint: str,
    rows: Sequence[Any],
    fields: Mapping[str, tuple[str, ...]],
    *,
    known: Iterable[str] = (),
) -> None:
    """``fields``(필드 → 원천 키 alias)의 alias가 모든 행에서 없으면 ``SourceSchemaDriftError``.

    ``known``은 읽지는 않지만 원천이 보내는 줄 아는 키다("처음 보는 키" 목록에서만
    뺀다). Mapping 행이 없으면 검사하지 않는다.
    """
    for name, aliases in fields.items():
        if isinstance(aliases, str) or not aliases or not all(isinstance(a, str) for a in aliases):
            raise ValueError(f"{name}: alias는 비어 있지 않은 문자열 tuple이어야 합니다.")
    mappings = [row for row in rows if isinstance(row, Mapping)]
    if not mappings:
        return
    present: set[str] = set()
    for row in mappings:
        present.update(str(key) for key in row)
    missing = {
        name: tuple(aliases) for name, aliases in fields.items() if present.isdisjoint(aliases)
    }
    if not missing:
        return
    expected = {alias for aliases in fields.values() for alias in aliases} | set(known)
    unexpected = tuple(_key(key) for key in sorted(present - expected)[:UNEXPECTED_KEY_LIMIT])
    raise SourceSchemaDriftError(source, endpoint, missing, unexpected)


def is_schema_drift_error(exc: BaseException) -> bool:
    """앱 또는 provider 라이브러리의 형식 변경 예외인가.

    라이브러리끼리 공용 기반 클래스가 없어 이름 관례(``<Lib>SchemaDriftError``)나 ``code``로 본다.
    """
    return any(cls.__name__.endswith("SchemaDriftError") for cls in type(exc).__mro__) or (
        _drift_code(exc) is not None
    )


def _drift_code(exc: BaseException) -> str | None:
    code = getattr(exc, "code", None)
    return code if isinstance(code, str) and code in DRIFT_CODES else None


def drift_label(exc: BaseException) -> str:
    """기록용 예외 표지: 이름, code가 drift면 ``이름[CODE]``(문장만 보는 실패 분류가 알아보게)."""
    code = _drift_code(exc)
    return f"{type(exc).__name__}[{code}]" if code else type(exc).__name__


def mentions_schema_drift(text: str | None) -> bool:
    """저장·전달된 문장(실행 기록, 예외 사슬이 끊긴 op 오류)에 형식 변경 예외 이름이 있는가."""
    return text is not None and _DRIFT_NAME.search(text) is not None


def secret_forms(secrets: Iterable[str | None]) -> list[str]:
    """비밀값의 원문·URL 디코딩형·인코딩형·이중 인코딩형(긴 것부터)."""
    forms: set[str] = set()
    for secret in filter(None, secrets):
        for base in {secret, unquote(secret)}:
            encoded = quote(base, safe="")
            forms.update({base, encoded, quote(encoded, safe="")})
    forms.discard("")
    return sorted(forms, key=len, reverse=True)


def _default_sanitize(text: str) -> str:
    from .ops.redaction import redact_text

    return redact_text(text)


def run_error_message(
    exc: BaseException,
    *,
    secrets: Iterable[str | None] = (),
    own_message_errors: Iterable[str] = (),
    sanitize: Callable[[str], str] | None = None,
) -> str:
    """실행 실패에 남길 문장. 형식 변경과 앱 자체 예외(``own_message_errors`` 이름)는 문장까지,
    그 밖은 예외 이름만.

    다른 예외 문장에는 URL·서비스키가 섞일 수 있어 이름만 남긴다. 문장을 남길 때도 ``sanitize``
    (기본 ``ops.redaction.redact_text`` — ``serviceKey=`` 등 query 비밀)와 ``secrets``의 모든 인코딩
    형태를 가리고 ``RUN_ERROR_MESSAGE_LIMIT``자로 자른다. 공백은 가리기 전에 하나로 접는다.
    """
    if isinstance(own_message_errors, str):
        raise ValueError("own_message_errors는 예외 이름 목록이어야 합니다.")
    own_names = frozenset(own_message_errors)
    own = any(cls.__name__ in own_names for cls in type(exc).__mro__)
    if not own and not is_schema_drift_error(exc):
        return type(exc).__name__
    label = type(exc).__name__ if own else drift_label(exc)
    # 접기 → 가림 → 비밀 치환 순서다. 비밀을 먼저 ``<redacted>``로 바꾸면 ``<``가 URL 인식을 끊어
    # 뒤쪽 query 비밀이 가려지지 않는다. 접기를 나중에 하면 공백 든 비밀이 다시 붙는다.
    text = " ".join(f"{label}: {exc}".split())
    text = (sanitize or _default_sanitize)(text)
    for form in secret_forms(secrets):
        # 문장을 접었으므로 공백 든 비밀도 접은 형태로 찾는다.
        for variant in {form, " ".join(form.split())} - {""}:
            text = text.replace(variant, "<redacted>")
    return text[:RUN_ERROR_MESSAGE_LIMIT]


def classified_error_name(exc: BaseException, bases: Iterable[type[BaseException]]) -> str | None:
    """``exc``가 속한 첫 기반 예외의 이름. 저장한 이름을 다시 읽어 분류하는 곳(인증·한도 대기 등)용.

    라이브러리가 하위 클래스를 더해도 정확한 클래스 이름 비교가 분류를 놓치지 않게 저장할 때
    ``isinstance``로 기반 이름에 맞춘다. 해당 없으면 None.
    """
    return next((base.__name__ for base in bases if isinstance(exc, base)), None)


def is_source_wide_drift_record(error: str | None) -> bool:
    """대상 기록의 실패가 원천 전체의 형식 변경으로 판정된 것인가(``SOURCE_WIDE_DRIFT_PREFIX``).

    그런 실패는 대상별 실패 대기에 세지 않는다 — 세면 원천이 고쳐진 뒤에도 그 대상이 오래 불리지
    않는다.
    """
    return error is not None and error.startswith(SOURCE_WIDE_DRIFT_PREFIX)
