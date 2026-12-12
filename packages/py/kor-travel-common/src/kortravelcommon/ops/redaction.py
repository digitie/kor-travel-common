# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""운영 콘솔 가림(redaction) — 규칙 정본은 같은 디렉터리의 `redaction.json` 하나다.

설계 `docs/architecture/ops-console.md` §10. 저장 전(원장 `emit_event` 직전, 로그·호출 로그·
동작 사유 저장 직전)과 응답 직렬화 직전, 외부로 나가는 경보 본문에 적용한다. UI는 같은 JSON에서
생성한 `ops-redaction.gen.ts`로 한 번 더 가린다(이중 방어). 두 구현은 공용 벡터
(`tests/ops/redaction_vectors.json`)로 동등성을 시험한다.

앱은 `Redactor(extra_...)`로 규칙을 **더할** 수 있으나 뺄 수 없다.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import cache
from importlib import resources
from typing import Any
from urllib.parse import unquote_plus

__all__ = [
    "Redactor",
    "default_redactor",
    "load_rules",
    "redact_text",
    "redact_url",
    "redact_value",
]

_TEMPLATE_GROUP = re.compile(r"\{([0-9])\}")


@cache
def load_rules() -> dict[str, Any]:
    """패키지에 들어 있는 규칙 JSON을 읽는다(읽기 전용으로 다룬다)."""
    text = resources.files(__package__).joinpath("redaction.json").read_text("utf-8")
    return json.loads(text)


def _normalize_key(key: str) -> str:
    return key.lower().replace("-", "").replace("_", "")


def _compile(pattern: str, flags: str) -> re.Pattern[str]:
    value = 0
    for flag in flags:
        if flag != "i":
            raise ValueError(f"지원하지 않는 정규식 flag: {flag!r}")
        value |= re.IGNORECASE
    return re.compile(pattern, value)


def _expand(template: str, match: re.Match[str]) -> str:
    return _TEMPLATE_GROUP.sub(lambda m: match.group(int(m.group(1))) or "", template)


@dataclass(frozen=True)
class _Pattern:
    regex: re.Pattern[str]
    replace: str
    requires: tuple[str, ...] = ()
    fold: bool = False

    def applies(self, text: str, lowered: str) -> bool:
        """싼 사전 검사: `requires` 문자열이 하나도 없으면 정규식을 돌리지 않는다."""
        if not self.requires:
            return True
        hay = lowered if self.fold else text
        return any(r in hay for r in self.requires)


class Redactor:
    """규칙 JSON + 앱이 더한 규칙으로 값을 가린다. 인스턴스는 불변이고 스레드 안전하다."""

    def __init__(
        self,
        *,
        extra_key_substrings: Iterable[str] = (),
        extra_key_exact: Iterable[str] = (),
        extra_query_params: Iterable[str] = (),
        extra_value_patterns: Iterable[tuple[str, str]] = (),
    ) -> None:
        rules = load_rules()
        self.replacement: str = rules["replacement"]
        self.pii_replacement: str = rules["pii_replacement"]
        self._substrings = tuple(rules["key_substrings"]) + tuple(
            _normalize_key(s) for s in extra_key_substrings
        )
        self._exact = frozenset(rules["key_exact"]) | {_normalize_key(s) for s in extra_key_exact}
        self._allow = frozenset(rules["contract_allow_keys"])
        self._query_exact = frozenset(rules["query_param_exact"]) | {
            _normalize_key(s) for s in extra_query_params
        }
        self._opaque_min = int(rules["query_value_min_opaque_length"])
        self._opaque = re.compile(r"[A-Za-z0-9+/=_%.-]+")
        self._url = re.compile(rules["url_pattern"])
        self._values = tuple(
            _Pattern(_compile(p["pattern"], p["flags"]), p["replace"],
                     tuple(p.get("requires", ())), "i" in p["flags"])
            for p in rules["value_patterns"]
        ) + tuple(_Pattern(re.compile(p), r) for p, r in extra_value_patterns)
        self._pii = tuple(
            _Pattern(_compile(p["pattern"], p["flags"]), self.pii_replacement,
                     tuple(p.get("requires", ())), "i" in p["flags"])
            for p in rules["pii_patterns"]
        )

    # 키 판정 -----------------------------------------------------------------
    def is_sensitive_key(self, key: str) -> bool:
        """키 이름이 비밀을 담는 이름인가(소문자·`-`·`_` 제거 뒤 부분 문자열/정확 일치)."""
        norm = _normalize_key(key)
        if norm in self._allow:
            return False
        return norm in self._exact or any(s in norm for s in self._substrings)

    def _is_sensitive_param(self, name: str, value: str) -> bool:
        norm = _normalize_key(unquote_plus(name))
        # 계약 허용 키는 JSON 키에만 적용한다(`Signature=` 같은 query 서명은 가린다).
        if norm in self._query_exact or norm in self._exact or any(
            s in norm for s in self._substrings
        ):
            return True
        return len(value) >= self._opaque_min and self._opaque.fullmatch(value) is not None

    def _redact_pairs(self, part: str) -> str:
        out = []
        for pair in part.split("&"):
            name, sep, value = pair.partition("=")
            if sep and self._is_sensitive_param(name, value):
                out.append(f"{name}={self.replacement}")
            else:
                out.append(pair)
        return "&".join(out)

    # 값 가림 -----------------------------------------------------------------
    def redact_url(self, url: str) -> str:
        """URL query·fragment의 비밀 매개변수 값을 가린다(userinfo는 `redact_text`가 처리)."""
        base, qsep, rest = url.partition("?")
        if qsep:
            query, fsep, fragment = rest.partition("#")
            result = base + "?" + self._redact_pairs(query)
            if fsep:
                result += "#" + (self._redact_pairs(fragment) if "=" in fragment else fragment)
            return result
        base, fsep, fragment = url.partition("#")
        if fsep and "=" in fragment:
            return base + "#" + self._redact_pairs(fragment)
        return url

    def redact_text(self, text: str) -> str:
        """자유 텍스트: URL query → 값 패턴 → 개인정보 순서로 가린다."""
        if "://" in text:
            text = self._url.sub(lambda m: self.redact_url(m.group(0)), text)
        for pattern in self._values:
            if pattern.applies(text, text.lower()):
                text = pattern.regex.sub(lambda m, p=pattern: _expand(p.replace, m), text)
        for pattern in self._pii:
            if pattern.applies(text, text.lower()):
                text = pattern.regex.sub(pattern.replace, text)
        return text

    def redact_value(self, value: Any) -> Any:
        """JSON 호환 값을 재귀로 가린다. 비밀 키의 값(null 제외)은 통째로 치환한다."""
        if isinstance(value, str):
            return self.redact_text(value)
        if isinstance(value, Mapping):
            out: dict[str, Any] = {}
            for key, item in value.items():
                key_text = str(key)
                if item is not None and self.is_sensitive_key(key_text):
                    out[key_text] = self.replacement
                else:
                    out[key_text] = self.redact_value(item)
            return out
        if isinstance(value, (list, tuple)):
            return [self.redact_value(item) for item in value]
        return value


@cache
def default_redactor() -> Redactor:
    return Redactor()


def redact_text(text: str) -> str:
    return default_redactor().redact_text(text)


def redact_url(url: str) -> str:
    return default_redactor().redact_url(url)


def redact_value(value: Any) -> Any:
    return default_redactor().redact_value(value)
