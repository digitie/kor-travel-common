# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
# Origin: kor-travel-weather@3f02ae459016251f844e708d341c2438999d8ae7 src/kortravelweather/sync_failure.py
# Derived-From: failure_signature, error_with_signature, signature_of, UNCLASSIFIED
# Modified: 2026-12-18 — 예외 클래스 이름·lib 속성 값을 그대로 싣던 서명을 닫힌 어휘의 원인 라벨로
#   바꿨다(Prometheus label 기수 상한). 판정은 provider_errors·pg_errors 정본을 쓰고, 앱은 검증된
#   확장(`CauseLabeler.extend`)으로만 어휘를 늘린다. 옛 서명 형식은 앱 함수로 옮겨 읽는다.
"""실패 원인 라벨 — Prometheus label·짧은 저장 태그로 쓰는 **닫힌 어휘**의 원인 이름.

`ops.signature`의 서명(`v1:<sha256 12자>`)은 같은 원인을 하나로 묶는 dedup 키다. 사람이 읽지
못하고, 구성 요소(job·step·앱 frame)가 바뀌면 새 값이 생기므로 metric label로 쓰면 기수가
열린다. 이 모듈은 그 옆에 놓는 **사람이 읽는, 기수가 닫힌** 라벨을 만든다. 서명은 그대로다.

`label(exc)`는 늘 원인 라벨(기본 원인 + 앱이 등록한 확장) 중 하나를 돌려준다. 예외 메시지·클래스
이름·lib 속성 값·URL은 라벨에 들어가지 않는다. 판정 중 `Exception`(과 규칙 함수의
`asyncio.CancelledError`)이 나면 그 신호만 버리고, 판정 전체가 실패하면 `unknown`이다. 한 번의
판정은 예외를 최대 `MAX_VISITS`개까지만 본다(거대한 ExceptionGroup·순환에서도 끝난다).

기본 원인(``BUILTIN_CAUSE_LABELS``)
    ``timeout``·``network``·``rate_limited``·``quota``·``auth``·``invalid_request``·``http_4xx``·
    ``http_5xx``·``upstream_error``·``upstream_empty``·``schema_drift``·``parse``·``config``·
    ``db_transient``·``db_error``·``canceled``·``unknown``.
상태 라벨(``STATE_LABELS``) — 예외에서 나오지 않고 상태 gauge가 쓴다(저장 태그로는 쓰지 못한다)
    ``none``(실패 아님)·``partial``(부분 성공)·``unclassified``(저장된 라벨 없음).

판정 순서(위에서 처음 맞은 것):

1. 바깥 예외가 취소(`CancelledError`·`KeyboardInterrupt`·`SystemExit`·Dagster 중단) → ``canceled``.
2. 일일 한도 소진(`provider_errors` 정책의 QUOTA) → ``quota``, 원천 형식 변경 → ``schema_drift``.
   `provider_errors.classify`와 같이 사슬 전체(`__context__`·ExceptionGroup 포함)를 보고, 앱
   선언보다 먼저다 — 앱이 부모 클래스(예: `KrexParseError`)를 선언해도 그 하위의 형식 변경
   (`KrexSchemaDriftError`)이 가려지지 않는다.
3. 바깥 예외부터 명시적 원인(`__cause__`)만 따라가며 예외 하나씩: 먼저 앱 선언(예외 형식
   `type_labels` → 규칙 함수 `rules`), 없으면 그 예외의 신호 — 취소 → DB(SQLSTATE·DB driver
   예외, 앱 `sqlstate_labels` 먼저) → HTTP 오류 상태 → lib `failure_kind`(앱 `kind_labels` 먼저) →
   httpx·표준 예외(timeout·연결·해석) → lib 결과 코드(`result_code`·`code`, 표준 라이브러리 예외
   제외) → 하위 예외 묶음(같은 규칙을 하위마다).
4. 신호가 없으면 ``unknown``.

자세한 표와 앱 채택 절차는 `docs/architecture/failure-cause-labels.md`가 정본이다.
"""

from __future__ import annotations

import asyncio
import errno
import json
import math
import re
import socket
import sys
import urllib.error
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Final

from .pg_errors import driver_sqlstate, is_transient_sqlstate
from .provider_errors import (
    DEFAULT_POLICY,
    QUOTA_FAILURE_KINDS,
    ProviderErrorPolicy,
    TypeKey,
    Verdict,
    find_schema_drift,
    pg_verdict,
)

try:  # httpx는 선택 의존성이다. 없으면 httpx 예외 판정을 건너뛴다.
    import httpx as _httpx
except ImportError:  # pragma: no cover - extra 없이 설치한 경우
    _httpx = None  # type: ignore[assignment]

__all__ = [
    "BUILTIN_CAUSE_LABELS",
    "CAUSE_AUTH",
    "CAUSE_CANCELED",
    "CAUSE_CONFIG",
    "CAUSE_DB_ERROR",
    "CAUSE_DB_TRANSIENT",
    "CAUSE_HTTP_4XX",
    "CAUSE_HTTP_5XX",
    "CAUSE_INVALID_REQUEST",
    "CAUSE_NETWORK",
    "CAUSE_NONE",
    "CAUSE_PARSE",
    "CAUSE_PARTIAL",
    "CAUSE_QUOTA",
    "CAUSE_RATE_LIMITED",
    "CAUSE_SCHEMA_DRIFT",
    "CAUSE_TIMEOUT",
    "CAUSE_UNCLASSIFIED",
    "CAUSE_UNKNOWN",
    "CAUSE_UPSTREAM_EMPTY",
    "CAUSE_UPSTREAM_ERROR",
    "DEFAULT_KIND_LABELS",
    "DEFAULT_LABELER",
    "LABEL_PATTERN",
    "LEGACY_PREFIX_PATTERN",
    "MAX_DECLARATIONS",
    "MAX_EXTRA_LABELS",
    "MAX_RULES",
    "MAX_VISITS",
    "MAX_VOCABULARY",
    "STATE_LABELS",
    "CauseLabeler",
    "CauseRule",
    "LegacyPrefixRule",
    "cause_prefix_of",
    "failing_cause",
    "failure_cause_label",
    "with_cause_prefix",
]

CAUSE_TIMEOUT: Final = "timeout"
CAUSE_NETWORK: Final = "network"
CAUSE_RATE_LIMITED: Final = "rate_limited"
CAUSE_QUOTA: Final = "quota"
CAUSE_AUTH: Final = "auth"
CAUSE_INVALID_REQUEST: Final = "invalid_request"
CAUSE_HTTP_4XX: Final = "http_4xx"
CAUSE_HTTP_5XX: Final = "http_5xx"
CAUSE_UPSTREAM_ERROR: Final = "upstream_error"
CAUSE_UPSTREAM_EMPTY: Final = "upstream_empty"
CAUSE_SCHEMA_DRIFT: Final = "schema_drift"
CAUSE_PARSE: Final = "parse"
CAUSE_CONFIG: Final = "config"
CAUSE_DB_TRANSIENT: Final = "db_transient"
CAUSE_DB_ERROR: Final = "db_error"
CAUSE_CANCELED: Final = "canceled"
CAUSE_UNKNOWN: Final = "unknown"

CAUSE_NONE: Final = "none"
CAUSE_PARTIAL: Final = "partial"
CAUSE_UNCLASSIFIED: Final = "unclassified"

#: 예외에서 나올 수 있는 기본 원인 라벨.
BUILTIN_CAUSE_LABELS: Final[frozenset[str]] = frozenset(
    {
        CAUSE_TIMEOUT,
        CAUSE_NETWORK,
        CAUSE_RATE_LIMITED,
        CAUSE_QUOTA,
        CAUSE_AUTH,
        CAUSE_INVALID_REQUEST,
        CAUSE_HTTP_4XX,
        CAUSE_HTTP_5XX,
        CAUSE_UPSTREAM_ERROR,
        CAUSE_UPSTREAM_EMPTY,
        CAUSE_SCHEMA_DRIFT,
        CAUSE_PARSE,
        CAUSE_CONFIG,
        CAUSE_DB_TRANSIENT,
        CAUSE_DB_ERROR,
        CAUSE_CANCELED,
        CAUSE_UNKNOWN,
    }
)
#: 예외가 아니라 상태 gauge가 쓰는 예약 라벨. 확장·선언·저장 태그의 값이 될 수 없다.
STATE_LABELS: Final[frozenset[str]] = frozenset({CAUSE_NONE, CAUSE_PARTIAL, CAUSE_UNCLASSIFIED})

#: 앱 확장 라벨 형식.
LABEL_PATTERN: Final = re.compile(r"[a-z0-9_]{1,32}")
#: 앱 하나가 더할 수 있는 확장 라벨 수.
MAX_EXTRA_LABELS: Final = 16
#: 라벨 어휘의 최대 크기 — 원인 label 하나의 기수 상한.
MAX_VOCABULARY: Final = len(BUILTIN_CAUSE_LABELS) + len(STATE_LABELS) + MAX_EXTRA_LABELS
#: 확장 선언(`type_labels`·`kind_labels`·`sqlstate_labels`) 항목 수 상한(오설정으로 거대한 표를
#: 만들지 않게).
MAX_DECLARATIONS: Final = 256
#: 앱 규칙 함수 수 상한.
MAX_RULES: Final = 16
#: 한 번의 판정이 보는 예외 수 상한(사슬·ExceptionGroup 합계, 같은 객체는 한 번).
MAX_VISITS: Final = 256
#: 옛 저장 태그(예: Weather `[ForestParseError:envelope] …`)의 형식. `legacy_prefix`만 읽는다.
LEGACY_PREFIX_PATTERN: Final = re.compile(r"\[(?P<signature>[A-Za-z0-9_.:-]{1,80})\] ")

#: python-*-api `failure_kind` 관례 → 원인 라벨. 표에 없는 값은 다음 신호로 넘어간다.
DEFAULT_KIND_LABELS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "timeout": CAUSE_TIMEOUT,
        "network": CAUSE_NETWORK,
        "transport": CAUSE_NETWORK,
        "quota": CAUSE_QUOTA,
        "rate_limit": CAUSE_QUOTA,
        "auth": CAUSE_AUTH,
        "agreement": CAUSE_AUTH,
        "request": CAUSE_INVALID_REQUEST,
        "redirect": CAUSE_INVALID_REQUEST,
        "untrusted_host": CAUSE_INVALID_REQUEST,
        "unknown_operation": CAUSE_INVALID_REQUEST,
        "unknown_dataset": CAUSE_INVALID_REQUEST,
        "unsupported_kind": CAUSE_INVALID_REQUEST,
        "server": CAUSE_UPSTREAM_ERROR,
        "no_data": CAUSE_UPSTREAM_EMPTY,
        "not_found": CAUSE_UPSTREAM_EMPTY,
        "schema_drift": CAUSE_SCHEMA_DRIFT,
        "parse": CAUSE_PARSE,
        "envelope": CAUSE_PARSE,
        "csv": CAUSE_PARSE,
        "geometry": CAUSE_PARSE,
        "zip_bomb": CAUSE_PARSE,
        "config": CAUSE_CONFIG,
        "client_init": CAUSE_CONFIG,
        "dependency": CAUSE_CONFIG,
    }
)

#: 앱 규칙 함수: 예외 하나를 보고 라벨(원인 라벨) 또는 None(신호 없음)을 돌려준다.
CauseRule = Callable[[BaseException], "str | None"]
#: 옛 저장 태그 서명(대괄호 안 문자열) → 원인 라벨 또는 None.
LegacyPrefixRule = Callable[[str], "str | None"]

_PREFIX: Final = re.compile(r"\[(?P<label>[a-z0-9_]{1,32})\] ")
_RESULT_CODE_ATTRIBUTES: Final = ("result_code", "code")
_HTTP_STATUS_ATTRIBUTES: Final = ("status_code", "http_status")
_DB_MODULES: Final = frozenset({"sqlalchemy", "asyncpg", "psycopg", "psycopg2"})
_STDLIB_MODULES: Final = frozenset(sys.stdlib_module_names) | {"builtins"}
_TIMEOUT_ERRNOS: Final = frozenset({errno.ETIMEDOUT})
_NETWORK_ERRNOS: Final = frozenset(
    {
        errno.ECONNREFUSED,
        errno.ECONNRESET,
        errno.ECONNABORTED,
        errno.ENETUNREACH,
        errno.ENETDOWN,
        errno.EHOSTUNREACH,
        errno.EHOSTDOWN,
        errno.EPIPE,
    }
)
_CANCEL_TYPES: Final = (asyncio.CancelledError, KeyboardInterrupt, SystemExit)
_DAGSTER_INTERRUPTED: Final = frozenset({"DagsterExecutionInterruptedError"})
#: 판정 중 무시하는 예외: 일반 오류와, 규칙·속성 코드가 낸 취소(판정은 동기라 바깥 취소가 아니다).
_SWALLOWED: Final = (Exception, asyncio.CancelledError)
_MAX_CAUSE_DEPTH: Final = 8
_MAX_GROUP_DEPTH: Final = 8
_MAX_GROUP_MEMBERS: Final = 32
_SQLSTATE: Final = re.compile(r"[0-9A-Z]{5}")
_SQLSTATE_KEY: Final = re.compile(r"[0-9A-Z]{2}(?:[0-9A-Z]{3})?")
_MODULE_NAME: Final = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_CLASS_NAME: Final = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _exact_label(value: object) -> bool:
    """정확히 `str`이고 라벨 형식인가(str 하위 클래스는 비교·hash를 속일 수 있어 받지 않는다)."""
    return type(value) is str and LABEL_PATTERN.fullmatch(value) is not None


def _require_label(label: object, allowed: frozenset[str], subject: str) -> None:
    if type(label) is not str or label not in allowed:
        raise ValueError(f"{subject}의 라벨 {label!r}은 기본 원인·확장 라벨이 아닙니다.")


def _merge(
    current: Mapping[Any, str], added: Mapping[Any, str] | None, subject: str
) -> dict[Any, str]:
    if added is not None and not isinstance(added, Mapping):
        raise ValueError(f"{subject} 선언은 Mapping이어야 합니다.")
    merged = dict(current)
    for key, label in (added or {}).items():
        if key in merged and merged[key] != label:
            raise ValueError(f"{subject} {key!r}은 이미 {merged[key]!r}로 선언됐습니다.")
        merged[key] = label
    return merged


def _valid_type_key(value: object) -> bool:
    return (
        type(value) is tuple
        and len(value) == 2
        and type(value[0]) is str
        and type(value[1]) is str
        and _MODULE_NAME.fullmatch(value[0]) is not None
        and _CLASS_NAME.fullmatch(value[1]) is not None
    )


def _rules(value: object, subject: str) -> tuple[CauseRule, ...]:
    if callable(value) or isinstance(value, (str, bytes)):
        raise ValueError(f"{subject}는 함수의 모음이어야 합니다(함수 하나가 아님).")
    try:
        rules = tuple(value)  # type: ignore[arg-type]
    except TypeError as exc:
        raise ValueError(f"{subject}는 함수의 모음이어야 합니다.") from exc
    for rule in rules:
        if not callable(rule):
            raise ValueError(f"{subject}의 항목은 호출할 수 있는 함수여야 합니다.")
    return rules


class _Visit:
    """한 번의 판정이 공유하는 방문 기록과 예산."""

    __slots__ = ("remaining", "seen")

    def __init__(self) -> None:
        self.seen: set[int] = set()
        self.remaining = MAX_VISITS

    def chain(self, exc: BaseException) -> Iterator[BaseException]:
        """바깥 예외부터 명시적 원인(`__cause__`)만, 최대 8단계, 이미 본 예외·예산 초과에서 멈춘다."""
        current: object = exc
        for _ in range(_MAX_CAUSE_DEPTH):
            if not isinstance(current, BaseException) or id(current) in self.seen:
                return
            if self.remaining <= 0:
                return
            self.seen.add(id(current))
            self.remaining -= 1
            yield current
            current = _safe_getattr(current, "__cause__")


@dataclass(frozen=True, eq=False)
class CauseLabeler:
    """앱 하나의 원인 라벨 판정기. 확장은 `extend`로 만든 새 판정기에 담는다.

    - `policy`: 한도 소진 판정에 쓰는 `provider_errors` 정책(앱이 주입한 provider 선언).
    - `extra_labels`: 앱이 더한 라벨(정확히 `str`, 형식 `[a-z0-9_]{1,32}`, 최대 `MAX_EXTRA_LABELS`개,
      기본·상태 라벨과 겹치면 안 된다).
    - `type_labels`: `(top-level 모듈, 클래스 이름)` → 라벨. MRO 전체를 본다. 모듈은 점 없는
      최상위 이름이다(`"krex"`, `"krex.exceptions"`가 아님).
    - `rules`: 앱 규칙 함수(최대 `MAX_RULES`개). 형식 선언 다음에 차례로 부른다. 원인 라벨이 아닌
      값(상태 라벨·str 하위 클래스 포함)을 돌려주면 그 판정은 `unknown`이 되고(설정 실수가 보이게),
      예외를 내면 신호 없음으로 본다.
    - `kind_labels`: lib `failure_kind` 값 → 라벨. `DEFAULT_KIND_LABELS`보다 우선하지만 HTTP 오류
      상태보다는 늦다 — 상태가 있는 예외의 라벨을 바꾸려면 `type_labels`를 쓴다.
    - `sqlstate_labels`: SQLSTATE(5자) 또는 class(2자) → 라벨. 기본 DB 판정(`db_transient`·
      `db_error`)보다 우선한다. 5자가 2자보다 먼저다.
    - `legacy_prefix`: 옛 저장 태그 서명(`LEGACY_PREFIX_PATTERN`의 대괄호 안) → 원인 라벨 또는 None.
      `prefix_of`가 새 형식이 아닌 태그에만 부른다(이관 기간에 옛 행을 읽기 위해).

    선언 값(라벨)은 늘 기본 원인 또는 `extra_labels`여야 한다 — 상태 라벨은 원인이 아니다.
    판정기는 불변이고 동일성으로 비교·hash한다(같은 선언인지 보려면 `declarations()`).
    """

    policy: ProviderErrorPolicy = DEFAULT_POLICY
    extra_labels: frozenset[str] = frozenset()
    type_labels: Mapping[TypeKey, str] = field(default_factory=dict)
    kind_labels: Mapping[str, str] = field(default_factory=dict)
    sqlstate_labels: Mapping[str, str] = field(default_factory=dict)
    rules: tuple[CauseRule, ...] = ()
    legacy_prefix: LegacyPrefixRule | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.policy, ProviderErrorPolicy):
            raise ValueError("policy는 ProviderErrorPolicy여야 합니다.")
        if isinstance(self.extra_labels, (str, bytes)):
            raise ValueError("extra_labels는 라벨 문자열의 모음이어야 합니다(문자열 하나가 아님).")
        extras = frozenset(self.extra_labels)
        for label in extras:
            if not _exact_label(label):
                raise ValueError(f"원인 라벨 {label!r}은 str이고 [a-z0-9_]{{1,32}} 형식이어야 합니다.")
            if label in BUILTIN_CAUSE_LABELS or label in STATE_LABELS:
                raise ValueError(f"원인 라벨 {label!r}은 이미 기본·상태 라벨입니다.")
        if len(extras) > MAX_EXTRA_LABELS:
            raise ValueError(f"확장 원인 라벨은 최대 {MAX_EXTRA_LABELS}개입니다.")
        allowed = BUILTIN_CAUSE_LABELS | extras
        for name in ("type_labels", "kind_labels", "sqlstate_labels"):
            if not isinstance(getattr(self, name), Mapping):
                raise ValueError(f"{name}는 Mapping이어야 합니다.")
        types = dict(self.type_labels)
        kinds = dict(self.kind_labels)
        sqlstates = dict(self.sqlstate_labels)
        rules = _rules(self.rules, "rules")
        if len(types) + len(kinds) + len(sqlstates) > MAX_DECLARATIONS:
            raise ValueError(f"원인 라벨 선언은 최대 {MAX_DECLARATIONS}개입니다.")
        if len(rules) > MAX_RULES:
            raise ValueError(f"원인 규칙 함수는 최대 {MAX_RULES}개입니다.")
        for key, label in types.items():
            if not _valid_type_key(key):
                raise ValueError(
                    f"예외 형식 {key!r}은 (점 없는 최상위 모듈, 클래스 이름) 쌍이어야 합니다."
                )
            if key[1].endswith("SchemaDriftError"):
                raise ValueError(
                    f"예외 형식 {key!r}은 형식 변경이라 늘 schema_drift다(앱 선언보다 먼저 판정)."
                )
            _require_label(label, allowed, f"예외 형식 {key!r}")
        for kind, label in kinds.items():
            if type(kind) is not str or not kind or kind != kind.strip():
                raise ValueError(f"failure_kind {kind!r}은 앞뒤 공백 없는 str이어야 합니다.")
            if kind in QUOTA_FAILURE_KINDS:
                raise ValueError(
                    f"failure_kind {kind!r}은 한도 소진이라 늘 quota다(앱 선언보다 먼저 판정)."
                )
            _require_label(label, allowed, f"failure_kind {kind!r}")
        for code, label in sqlstates.items():
            if type(code) is not str or not _SQLSTATE_KEY.fullmatch(code):
                raise ValueError(f"SQLSTATE {code!r}은 5자 코드 또는 2자 class여야 합니다.")
            _require_label(label, allowed, f"SQLSTATE {code!r}")
        if self.legacy_prefix is not None and not callable(self.legacy_prefix):
            raise ValueError("legacy_prefix는 함수 또는 None이어야 합니다.")
        object.__setattr__(self, "extra_labels", extras)
        object.__setattr__(self, "type_labels", MappingProxyType(types))
        object.__setattr__(self, "kind_labels", MappingProxyType(kinds))
        object.__setattr__(self, "sqlstate_labels", MappingProxyType(sqlstates))
        object.__setattr__(self, "rules", rules)
        object.__setattr__(self, "_causes", BUILTIN_CAUSE_LABELS | extras)

    def __reduce__(self) -> tuple[Any, ...]:
        # MappingProxyType은 pickle되지 않는다 — 일반 dict로 다시 만든다(규칙 함수는 pickle 가능해야 한다).
        return (
            _rebuild,
            (
                self.policy,
                self.extra_labels,
                dict(self.type_labels),
                dict(self.kind_labels),
                dict(self.sqlstate_labels),
                self.rules,
                self.legacy_prefix,
            ),
        )

    # ── 어휘 ──────────────────────────────────────────────────────────────

    @property
    def causes(self) -> frozenset[str]:
        """예외 판정·저장 태그가 내놓을 수 있는 원인 라벨(기본 원인 + 확장)."""
        return self._causes  # type: ignore[attr-defined,no-any-return]

    @property
    def vocabulary(self) -> frozenset[str]:
        """이 판정기와 상태 gauge가 내놓을 수 있는 모든 라벨(원인 라벨 + 상태 라벨)."""
        return self.causes | STATE_LABELS

    def declarations(self) -> tuple[Any, ...]:
        """선언 내용(비교용). 같은 선언으로 만든 두 판정기는 이 값이 같다."""
        return (
            self.policy,
            self.extra_labels,
            dict(self.type_labels),
            dict(self.kind_labels),
            dict(self.sqlstate_labels),
            self.rules,
            self.legacy_prefix,
        )

    def extend(
        self,
        *,
        labels: Iterable[str] = (),
        type_labels: Mapping[TypeKey, str] | None = None,
        kind_labels: Mapping[str, str] | None = None,
        sqlstate_labels: Mapping[str, str] | None = None,
        rules: Iterable[CauseRule] = (),
        legacy_prefix: LegacyPrefixRule | None = None,
        policy: ProviderErrorPolicy | None = None,
    ) -> CauseLabeler:
        """선언을 더한 새 판정기(원래 판정기는 그대로).

        같은 키를 같은 라벨로 다시 선언하는 것과 이미 있는 규칙 함수를 다시 주는 것은 멱등이고, 같은
        키를 다른 라벨로 다시 선언하면 ValueError다. 새 규칙 함수는 뒤에 붙는다. `policy`·
        `legacy_prefix`를 주면 바꾼다.
        """
        if isinstance(labels, (str, bytes)):
            raise ValueError("labels는 라벨 문자열의 모음이어야 합니다(문자열 하나가 아님).")
        merged_rules = list(self.rules)
        for rule in _rules(rules, "rules"):
            if not any(rule is existing for existing in merged_rules):
                merged_rules.append(rule)
        return CauseLabeler(
            policy=policy if policy is not None else self.policy,
            extra_labels=self.extra_labels | frozenset(labels),
            type_labels=_merge(self.type_labels, type_labels, "예외 형식"),
            kind_labels=_merge(self.kind_labels, kind_labels, "failure_kind"),
            sqlstate_labels=_merge(self.sqlstate_labels, sqlstate_labels, "SQLSTATE"),
            rules=tuple(merged_rules),
            legacy_prefix=legacy_prefix if legacy_prefix is not None else self.legacy_prefix,
        )

    # ── 판정 ──────────────────────────────────────────────────────────────

    def label(self, exc: BaseException) -> str:
        """예외 하나(와 그 사슬)의 원인 라벨. 늘 `causes` 안의 정확한 `str`이다."""
        try:
            found = self._label(exc, _Visit())
        except _SWALLOWED:
            return CAUSE_UNKNOWN
        return found if type(found) is str and found in self.causes else CAUSE_UNKNOWN

    def _label(self, exc: BaseException, visit: _Visit) -> str:
        if _is_cancel(exc):
            return CAUSE_CANCELED
        if _guarded(lambda: self.policy.find_quota_exhaustion(exc)) is not None:
            return CAUSE_QUOTA
        if _guarded(lambda: find_schema_drift(exc)) is not None:
            return CAUSE_SCHEMA_DRIFT
        found = self._chain_label(exc, visit, group_depth=0)
        return found if found is not None else CAUSE_UNKNOWN

    def _chain_label(self, exc: BaseException, visit: _Visit, *, group_depth: int) -> str | None:
        for current in visit.chain(exc):
            found = self._declared(current)
            if found is None:
                found = self._signal(current, visit, group_depth=group_depth)
            if found is not None:
                return found
        return None

    def _declared(self, exc: BaseException) -> str | None:
        """앱 선언(형식·규칙)만 본 라벨. 규칙이 원인 라벨이 아닌 값을 내면 `unknown`."""
        if self.type_labels:
            found = _guarded(lambda: self._declared_type(exc))
            if found is not None:
                return found
        for rule in self.rules:
            found = _guarded(lambda rule=rule: rule(exc))  # type: ignore[misc]
            if found is None:
                continue
            return found if type(found) is str and found in self.causes else CAUSE_UNKNOWN
        return None

    def _declared_type(self, exc: BaseException) -> str | None:
        for klass in type(exc).__mro__:
            module = getattr(klass, "__module__", None)
            if type(module) is not str:
                continue
            label = self.type_labels.get((module.split(".", 1)[0], klass.__name__))
            if label is not None:
                return label
        return None

    def _signal(self, exc: BaseException, visit: _Visit, *, group_depth: int) -> str | None:
        """예외 하나만 보고 내린 라벨. 신호가 없으면 None(원인을 본다). 판정 오류도 None."""
        steps: tuple[Callable[[], str | None], ...] = (
            lambda: CAUSE_CANCELED if _is_cancel(exc) else None,
            lambda: _db_label(exc, self.sqlstate_labels),
            lambda: _status_signal(exc),
            lambda: self._kind_signal(exc),
            lambda: _builtin_label(exc),
            lambda: _result_code_signal(exc),
        )
        for step in steps:
            found = _guarded(step)
            if found is not None:
                return found
        if isinstance(exc, BaseExceptionGroup) and group_depth < _MAX_GROUP_DEPTH:
            return _guarded(lambda: self._group_label(exc, visit, group_depth=group_depth))
        return None

    def _kind_signal(self, exc: BaseException) -> str | None:
        kind = _safe_getattr(exc, "failure_kind")
        if type(kind) is not str:
            return None
        key = kind.strip()
        return self.kind_labels.get(key) or DEFAULT_KIND_LABELS.get(key)

    def _group_label(
        self, group: BaseExceptionGroup[BaseException], visit: _Visit, *, group_depth: int
    ) -> str | None:
        """하위 예외가 모두 같은 라벨이면 그 라벨, 서로 다르면 None(→ 결국 `unknown`).

        하위마다 바깥과 같은 규칙(앱 선언 → 신호, `__cause__` 사슬)을 쓴다. 신호가 없는 하위는 세지
        않는다. 앞 `_MAX_GROUP_MEMBERS`개만, 방문 예산 안에서만 본다.
        """
        members = group.exceptions
        if not isinstance(members, tuple):
            return None
        labels: set[str] = set()
        for member in members[:_MAX_GROUP_MEMBERS]:
            if not isinstance(member, BaseException):
                continue
            found = self._chain_label(member, visit, group_depth=group_depth + 1)
            if found is not None:
                labels.add(found)
            if len(labels) > 1:
                return None
        return labels.pop() if len(labels) == 1 else None

    # ── 저장 태그 ─────────────────────────────────────────────────────────

    def with_prefix(self, cause: BaseException | str, message: str) -> str:
        """`[라벨] 메시지`. 메시지는 호출부가 이미 가렸다(redact)고 본다.

        `cause`가 예외면 `label(cause)`, 문자열이면 원인 라벨이어야 한다(상태 라벨·어휘 밖 값·str
        하위 클래스는 ValueError).
        """
        label = self.label(cause) if isinstance(cause, BaseException) else cause
        if type(label) is not str or label not in self.causes:
            raise ValueError(f"원인 라벨 {label!r}은 원인 어휘에 없습니다.")
        return f"[{label}] {message}"

    def prefix_of(self, error: str | None) -> str | None:
        """저장 태그의 원인 라벨. 없거나 원인 어휘 밖이면 None.

        새 형식(`[라벨] `)이 아니면 `legacy_prefix`(있으면)에 옛 서명을 넘겨 원인 라벨을 받는다.
        """
        if type(error) is not str or not error:
            return None
        match = _PREFIX.match(error)
        if match is not None:
            label = match.group("label")
            if label in self.causes:
                return label
            if label in STATE_LABELS:
                # 상태 라벨 태그는 원인이 아니고, 옛 해석으로도 넘기지 않는다.
                return None
            # 그 밖의 소문자 태그(옛 서명 `[gaierror]` 등)는 옛 해석으로 넘긴다.
        if self.legacy_prefix is None:
            return None
        legacy = LEGACY_PREFIX_PATTERN.match(error)
        if legacy is None:
            return None
        rule = self.legacy_prefix
        found = _guarded(lambda: rule(legacy.group("signature")))
        return found if type(found) is str and found in self.causes else None

    def failing_cause(self, error: str | None, *, partial: bool = False) -> str:
        """실패 상태 gauge의 원인.

        부분 성공이면 `partial`, 아니면 저장 라벨(`prefix_of`), 라벨이 없으면 `unclassified`.
        """
        if partial:
            return CAUSE_PARTIAL
        return self.prefix_of(error) or CAUSE_UNCLASSIFIED


def _rebuild(*args: Any) -> CauseLabeler:
    policy, extras, types, kinds, sqlstates, rules, legacy = args
    return CauseLabeler(
        policy=policy,
        extra_labels=extras,
        type_labels=types,
        kind_labels=kinds,
        sqlstate_labels=sqlstates,
        rules=rules,
        legacy_prefix=legacy,
    )


DEFAULT_LABELER: Final[CauseLabeler] = CauseLabeler()


def failure_cause_label(exc: BaseException, labeler: CauseLabeler = DEFAULT_LABELER) -> str:
    """`labeler.label(exc)` — 닫힌 어휘의 원인 라벨. 확장이 있으면 `labeler`를 꼭 넘긴다."""
    return labeler.label(exc)


def with_cause_prefix(
    cause: BaseException | str, message: str, labeler: CauseLabeler = DEFAULT_LABELER
) -> str:
    """`labeler.with_prefix(cause, message)` — `[라벨] 메시지`."""
    return labeler.with_prefix(cause, message)


def cause_prefix_of(error: str | None, labeler: CauseLabeler = DEFAULT_LABELER) -> str | None:
    """`labeler.prefix_of(error)` — 저장 문자열 앞의 라벨, 없으면 None."""
    return labeler.prefix_of(error)


def failing_cause(
    error: str | None, *, partial: bool = False, labeler: CauseLabeler = DEFAULT_LABELER
) -> str:
    """`labeler.failing_cause(error, partial=partial)`.

    확장 라벨을 저장하는 앱은 `labeler=`를 넘겨야 한다 — 기본 판정기는 확장 라벨을 모르므로
    `unclassified`가 된다.
    """
    return labeler.failing_cause(error, partial=partial)


# ── 내부 ────────────────────────────────────────────────────────────────


def _guarded(step: Callable[[], Any]) -> Any:
    """판정 한 단계. 그 단계가 낸 오류는 "신호 없음"(None)이다."""
    try:
        return step()
    except _SWALLOWED:
        return None


def _safe_getattr(obj: object, name: str) -> object:
    try:
        return getattr(obj, name, None)
    except _SWALLOWED:
        return None


def _is_cancel(exc: BaseException) -> bool:
    return isinstance(exc, _CANCEL_TYPES) or type(exc).__name__ in _DAGSTER_INTERRUPTED


def _top_modules(exc: BaseException) -> set[str]:
    modules: set[str] = set()
    for klass in type(exc).__mro__:
        module = getattr(klass, "__module__", None)
        if type(module) is str:
            modules.add(module.split(".", 1)[0])
    return modules


def _sqlstate(exc: BaseException) -> str | None:
    code = driver_sqlstate(exc, pgcode=True)
    return code if type(code) is str and _SQLSTATE.fullmatch(code) else None


def _db_label(exc: BaseException, declared: Mapping[str, str]) -> str | None:
    """DB 오류(SQLSTATE가 있거나 DB driver·SQLAlchemy 예외)면 `db_transient`·`db_error`."""
    # 이 예외와 그 driver 원본(`orig`)만 본다. 일반 `__cause__`는 바깥 사슬 순회가 따로 본다.
    orig = _safe_getattr(exc, "orig")
    candidates = [exc] + ([orig] if isinstance(orig, BaseException) else [])
    code = next((found for found in map(_sqlstate, candidates) if found is not None), None)
    if code is None and not any(_top_modules(item) & _DB_MODULES for item in candidates):
        return None
    if code is not None:
        mapped = declared.get(code) or declared.get(code[:2])
        if mapped is not None:
            return mapped
        if is_transient_sqlstate(code, statement_timeout=True):
            return CAUSE_DB_TRANSIENT
    return CAUSE_DB_TRANSIENT if pg_verdict(exc) is Verdict.TRANSIENT else CAUSE_DB_ERROR


def _status_signal(exc: BaseException) -> str | None:
    """오류 HTTP 상태(400~599)의 라벨. 200 본문의 결과 코드 오류에 실린 `status_code=200`은 무시한다."""
    status: object = None
    if _httpx is not None and isinstance(exc, _httpx.HTTPStatusError):
        status = _safe_getattr(_safe_getattr(exc, "response"), "status_code")
    elif isinstance(exc, urllib.error.HTTPError):
        status = _safe_getattr(exc, "code")
    else:
        for name in _HTTP_STATUS_ATTRIBUTES:
            candidate = _safe_getattr(exc, name)
            if isinstance(candidate, int) and not isinstance(candidate, bool):
                status = candidate
                break
    if not isinstance(status, int) or isinstance(status, bool):
        return None
    value = int(status)
    if not 400 <= value <= 599:
        return None
    if value == 429:
        return CAUSE_RATE_LIMITED
    if value in (401, 403, 407):
        return CAUSE_AUTH
    if value in (408, 504):
        return CAUSE_TIMEOUT
    return CAUSE_HTTP_4XX if value < 500 else CAUSE_HTTP_5XX


def _builtin_label(exc: BaseException, depth: int = 0) -> str | None:
    if _httpx is not None:
        if isinstance(exc, _httpx.TimeoutException):
            return CAUSE_TIMEOUT
        if isinstance(exc, (_httpx.UnsupportedProtocol, _httpx.InvalidURL)):
            return CAUSE_CONFIG
        if isinstance(exc, (_httpx.DecodingError, _httpx.RemoteProtocolError)):
            return CAUSE_PARSE
        if isinstance(exc, _httpx.TransportError):
            return CAUSE_NETWORK
    if isinstance(exc, TimeoutError):
        return CAUSE_TIMEOUT
    if isinstance(exc, (ConnectionError, socket.gaierror, socket.herror)):
        return CAUSE_NETWORK
    if isinstance(exc, OSError):
        code = exc.errno
        if code in _TIMEOUT_ERRNOS:
            return CAUSE_TIMEOUT
        if code in _NETWORK_ERRNOS:
            return CAUSE_NETWORK
        # urllib `URLError`는 원인을 `reason`에 담는다(`__cause__`가 아니다).
        reason = _safe_getattr(exc, "reason")
        if isinstance(exc, urllib.error.URLError) and isinstance(reason, BaseException):
            if depth >= 2:
                return None
            return _status_signal(reason) or _builtin_label(reason, depth + 1)
        return None
    if isinstance(exc, (json.JSONDecodeError, UnicodeDecodeError)):
        return CAUSE_PARSE
    if type(exc).__name__ in ("ParseError", "ExpatError") and type(exc).__module__.startswith(
        ("xml.", "pyexpat")
    ):
        return CAUSE_PARSE
    return None


def _result_code_signal(exc: BaseException) -> str | None:
    """lib 결과 코드(`result_code`·`code`)가 있으면 `upstream_error`. 표준 라이브러리 예외는 제외."""
    if not (_top_modules(exc) - _STDLIB_MODULES):
        return None
    for name in _RESULT_CODE_ATTRIBUTES:
        code = _safe_getattr(exc, name)
        if type(code) is str and code.strip():
            return CAUSE_UPSTREAM_ERROR
        if type(code) is int or (type(code) is float and math.isfinite(code)):
            return CAUSE_UPSTREAM_ERROR
    return None
