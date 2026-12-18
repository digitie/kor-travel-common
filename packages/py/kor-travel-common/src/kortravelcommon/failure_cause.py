# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-weather@3f02ae459016251f844e708d341c2438999d8ae7 src/kortravelweather/sync_failure.py
# Derived-From: failure_signature, error_with_signature, signature_of, UNCLASSIFIED
# Modified: 2026-12-18 — 예외 클래스 이름·lib 속성 값을 그대로 싣던 서명을 닫힌 어휘의 원인 라벨로
#   바꿨다(Prometheus label 기수 상한). 판정은 provider_errors·pg_errors 정본을 쓰고, 앱은 검증된
#   확장(`CauseLabeler.extend`)으로만 어휘를 늘린다.
"""실패 원인 라벨 — Prometheus label·짧은 저장 태그로 쓰는 **닫힌 어휘**의 원인 이름.

`ops.signature`의 서명(`v1:<sha256 12자>`)은 같은 원인을 하나로 묶는 dedup 키다. 사람이 읽지
못하고, 구성 요소(job·step·앱 frame)가 바뀌면 새 값이 생기므로 metric label로 쓰면 기수가
열린다. 이 모듈은 그 옆에 놓는 **사람이 읽는, 기수가 닫힌** 라벨을 만든다. 서명은 그대로다.

라벨은 늘 `vocabulary`(기본 원인 + 상태 라벨 + 앱이 등록한 확장) 안의 값이다. 예외 메시지·클래스
이름·lib 속성 값·URL은 라벨에 들어가지 않는다. 판정 중 무엇이 터져도 `unknown`을 돌려준다.

기본 원인(``BUILTIN_CAUSE_LABELS``)
    ``timeout``·``network``·``rate_limited``·``quota``·``auth``·``invalid_request``·``http_4xx``·
    ``http_5xx``·``upstream_error``·``upstream_empty``·``schema_drift``·``parse``·``config``·
    ``db_transient``·``db_error``·``canceled``·``unknown``.
상태 라벨(``STATE_LABELS``) — 예외에서 나오지 않고 상태 gauge가 쓴다
    ``none``(실패 아님)·``partial``(부분 성공)·``unclassified``(저장된 라벨 없음).

판정 순서(위에서 처음 맞은 것):

1. 앱이 선언한 예외 형식(`type_labels`) — 명시적 원인 사슬(`__cause__`)을 바깥부터.
2. 일일 한도 소진(`provider_errors` 정책의 QUOTA) → ``quota``, 원천 형식 변경 → ``schema_drift``.
   두 판정은 `provider_errors.classify`와 같이 사슬 전체(`__context__`·ExceptionGroup 포함)를 본다.
3. 바깥 예외부터 명시적 원인(`__cause__`)만 따라가며 예외 하나씩 본 첫 신호:
   취소 → DB(SQLSTATE·DB driver 예외) → HTTP 오류 상태 → lib `failure_kind`(+ 앱 `kind_labels`) →
   httpx·표준 예외(timeout·연결·해석) → lib 결과 코드(`result_code`·`code`) → 하위 예외 묶음.
4. 신호가 없으면 ``unknown``.

자세한 표와 앱 채택 절차는 `docs/architecture/failure-cause-labels.md`가 정본이다.
"""

from __future__ import annotations

import asyncio
import errno
import json
import re
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Final

from .pg_errors import driver_sqlstate, is_transient_sqlstate
from .provider_errors import (
    DEFAULT_POLICY,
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
    "MAX_EXTRA_LABELS",
    "MAX_VOCABULARY",
    "STATE_LABELS",
    "CauseLabeler",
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
#: 예외가 아니라 상태 gauge가 쓰는 예약 라벨. 확장·형식 선언의 값이 될 수 없다.
STATE_LABELS: Final[frozenset[str]] = frozenset({CAUSE_NONE, CAUSE_PARTIAL, CAUSE_UNCLASSIFIED})

#: 앱 확장 라벨 형식.
LABEL_PATTERN: Final = re.compile(r"[a-z0-9_]{1,32}")
#: 앱 하나가 더할 수 있는 확장 라벨 수.
MAX_EXTRA_LABELS: Final = 16
#: 라벨 어휘의 최대 크기 — 원인 label 하나의 기수 상한.
MAX_VOCABULARY: Final = len(BUILTIN_CAUSE_LABELS) + len(STATE_LABELS) + MAX_EXTRA_LABELS
#: 확장 선언(`type_labels`·`kind_labels`) 항목 수 상한(오설정으로 거대한 표를 만들지 않게).
MAX_DECLARATIONS: Final = 256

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

_PREFIX: Final = re.compile(r"\[(?P<label>[a-z0-9_]{1,32})\] ")
_RESULT_CODE_ATTRIBUTES: Final = ("result_code", "code")
_HTTP_STATUS_ATTRIBUTES: Final = ("status_code", "http_status")
_DB_MODULES: Final = frozenset({"sqlalchemy", "asyncpg", "psycopg", "psycopg2"})
_TIMEOUT_ERRNOS: Final = frozenset({errno.ETIMEDOUT})
_NETWORK_ERRNOS: Final = frozenset(
    {
        errno.ECONNREFUSED,
        errno.ECONNRESET,
        errno.ECONNABORTED,
        errno.ENETUNREACH,
        errno.ENETDOWN,
        errno.EHOSTUNREACH,
        errno.EPIPE,
    }
)
_DAGSTER_INTERRUPTED: Final = frozenset({"DagsterExecutionInterruptedError"})
_MAX_CAUSE_DEPTH: Final = 8
_MAX_GROUP_MEMBERS: Final = 32
_SQLSTATE: Final = re.compile(r"[0-9A-Z]{5}")


def _valid_label(value: object) -> bool:
    return isinstance(value, str) and LABEL_PATTERN.fullmatch(value) is not None


def _valid_type_key(value: object) -> bool:
    return (
        isinstance(value, tuple)
        and len(value) == 2
        and all(isinstance(part, str) and part and part == part.strip() for part in value)
    )


@dataclass(frozen=True)
class CauseLabeler:
    """앱 하나의 원인 라벨 판정기. 확장은 `extend`로 만든 새 판정기에 담는다.

    - `policy`: 한도 소진 판정에 쓰는 `provider_errors` 정책(앱이 주입한 provider 선언).
    - `extra_labels`: 앱이 더한 라벨(형식 `[a-z0-9_]{1,32}`, 최대 `MAX_EXTRA_LABELS`개, 기본·상태
      라벨과 겹치면 안 된다).
    - `type_labels`: `(top-level 모듈, 클래스 이름)` → 라벨. MRO 전체를 본다. 값은 기본 원인이나
      확장 라벨이어야 한다.
    - `kind_labels`: lib `failure_kind` 값 → 라벨. `DEFAULT_KIND_LABELS`보다 우선한다.
    """

    policy: ProviderErrorPolicy = DEFAULT_POLICY
    extra_labels: frozenset[str] = frozenset()
    type_labels: Mapping[TypeKey, str] = field(default_factory=dict)
    kind_labels: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        extras = frozenset(self.extra_labels)
        for label in extras:
            if not _valid_label(label):
                raise ValueError(f"원인 라벨 {label!r}은 [a-z0-9_]{{1,32}} 형식이어야 합니다.")
            if label in BUILTIN_CAUSE_LABELS or label in STATE_LABELS:
                raise ValueError(f"원인 라벨 {label!r}은 이미 기본·상태 라벨입니다.")
        if len(extras) > MAX_EXTRA_LABELS:
            raise ValueError(f"확장 원인 라벨은 최대 {MAX_EXTRA_LABELS}개입니다.")
        allowed = BUILTIN_CAUSE_LABELS | extras
        types = dict(self.type_labels)
        kinds = dict(self.kind_labels)
        if len(types) + len(kinds) > MAX_DECLARATIONS:
            raise ValueError(f"원인 라벨 선언은 최대 {MAX_DECLARATIONS}개입니다.")
        for key, label in types.items():
            if not _valid_type_key(key):
                raise ValueError(f"예외 형식 {key!r}은 (모듈, 클래스 이름) 쌍이어야 합니다.")
            if label not in allowed:
                raise ValueError(f"{key!r}의 라벨 {label!r}은 어휘에 없습니다.")
        for kind, label in kinds.items():
            if not isinstance(kind, str) or not kind:
                raise ValueError(f"failure_kind {kind!r}은 비어 있지 않은 문자열이어야 합니다.")
            if label not in allowed:
                raise ValueError(f"failure_kind {kind!r}의 라벨 {label!r}은 어휘에 없습니다.")
        object.__setattr__(self, "extra_labels", extras)
        object.__setattr__(self, "type_labels", MappingProxyType(types))
        object.__setattr__(self, "kind_labels", MappingProxyType(kinds))

    # ── 어휘 ──────────────────────────────────────────────────────────────

    @property
    def vocabulary(self) -> frozenset[str]:
        """이 판정기가 내놓을 수 있는 모든 라벨(기본 원인 + 상태 라벨 + 확장)."""
        return BUILTIN_CAUSE_LABELS | STATE_LABELS | self.extra_labels

    def extend(
        self,
        *,
        labels: Iterable[str] = (),
        type_labels: Mapping[TypeKey, str] | None = None,
        kind_labels: Mapping[str, str] | None = None,
        policy: ProviderErrorPolicy | None = None,
    ) -> CauseLabeler:
        """선언을 더한 새 판정기. 같은 형식·`failure_kind`를 다른 라벨로 다시 선언하면 거부한다."""
        types = dict(self.type_labels)
        for key, label in (type_labels or {}).items():
            if types.get(key, label) != label:
                raise ValueError(f"{key!r}은 이미 {types[key]!r}로 선언됐습니다.")
            types[key] = label
        kinds = dict(self.kind_labels)
        for kind, label in (kind_labels or {}).items():
            if kinds.get(kind, label) != label:
                raise ValueError(f"failure_kind {kind!r}은 이미 {kinds[kind]!r}로 선언됐습니다.")
            kinds[kind] = label
        return CauseLabeler(
            policy=policy if policy is not None else self.policy,
            extra_labels=self.extra_labels | frozenset(labels),
            type_labels=types,
            kind_labels=kinds,
        )

    # ── 판정 ──────────────────────────────────────────────────────────────

    def label(self, exc: BaseException) -> str:
        """예외 하나(와 그 사슬)의 원인 라벨. 늘 `vocabulary` 안의 값이고 예외를 내지 않는다."""
        try:
            found = self._label(exc)
        except Exception:  # noqa: BLE001 - 판정 실패가 원래 실패 처리를 가리지 않는다
            return CAUSE_UNKNOWN
        return found if found in BUILTIN_CAUSE_LABELS or found in self.extra_labels else (
            CAUSE_UNKNOWN
        )

    def _label(self, exc: BaseException) -> str:
        if self.type_labels:
            for current in _explicit_chain(exc):
                declared = self._declared(current)
                if declared is not None:
                    return declared
        try:
            if self.policy.find_quota_exhaustion(exc) is not None:
                return CAUSE_QUOTA
        except Exception:  # noqa: BLE001 - 정책 판정 실패는 "한도 아님"
            pass
        if find_schema_drift(exc) is not None:
            return CAUSE_SCHEMA_DRIFT
        for current in _explicit_chain(exc):
            try:
                found = self._label_one(current, depth=0)
            except Exception:  # noqa: BLE001 - 속성 접근이 터지는 예외는 "신호 없음"
                found = None
            if found is not None:
                return found
        return CAUSE_UNKNOWN

    def _declared(self, exc: BaseException) -> str | None:
        for klass in type(exc).__mro__:
            module = (getattr(klass, "__module__", "") or "").split(".", 1)[0]
            label = self.type_labels.get((module, klass.__name__))
            if label is not None:
                return label
        return None

    def _label_one(self, exc: BaseException, *, depth: int) -> str | None:
        """예외 하나만 보고 내린 라벨. 신호가 없으면 None(원인을 본다)."""
        if isinstance(exc, (asyncio.CancelledError, KeyboardInterrupt)) or (
            type(exc).__name__ in _DAGSTER_INTERRUPTED
        ):
            return CAUSE_CANCELED
        db = _db_label(exc)
        if db is not None:
            return db
        status = _error_status(exc)
        if status is not None:
            return _status_label(status)
        kind = _safe_getattr(exc, "failure_kind")
        if isinstance(kind, str):
            key = kind.strip()
            mapped = self.kind_labels.get(key) or DEFAULT_KIND_LABELS.get(key)
            if mapped is not None:
                return mapped
        builtin = _builtin_label(exc)
        if builtin is not None:
            return builtin
        for name in _RESULT_CODE_ATTRIBUTES:
            code = _safe_getattr(exc, name)
            if isinstance(code, (str, int)) and not isinstance(code, bool) and str(code).strip():
                return CAUSE_UPSTREAM_ERROR
        if isinstance(exc, BaseExceptionGroup) and depth < _MAX_CAUSE_DEPTH:
            return self._group_label(exc, depth=depth)
        return None

    def _group_label(self, group: BaseExceptionGroup, *, depth: int) -> str | None:
        """하위 예외가 모두 같은 신호면 그 라벨, 서로 다르면 None(→ 결국 `unknown`)."""
        labels: set[str] = set()
        for member in group.exceptions[:_MAX_GROUP_MEMBERS]:
            found: str | None = None
            for current in _explicit_chain(member):
                found = self._declared(current) if self.type_labels else None
                if found is None:
                    found = self._label_one(current, depth=depth + 1)
                if found is not None:
                    break
            if found is not None:
                labels.add(found)
        return labels.pop() if len(labels) == 1 else None

    # ── 저장 태그 ─────────────────────────────────────────────────────────

    def with_prefix(self, cause: BaseException | str, message: str) -> str:
        """`[라벨] 메시지`. 메시지는 호출부가 이미 가렸다(redact)고 본다.

        `cause`가 예외면 `label(cause)`, 문자열이면 어휘 안의 라벨이어야 한다(아니면 ValueError).
        """
        label = self.label(cause) if isinstance(cause, BaseException) else cause
        if label not in self.vocabulary:
            raise ValueError(f"원인 라벨 {label!r}은 어휘에 없습니다.")
        return f"[{label}] {message}"

    def prefix_of(self, error: str | None) -> str | None:
        """`with_prefix`로 붙인 라벨. 없거나 어휘 밖 값(옛 서명 형식 포함)이면 None."""
        if not isinstance(error, str) or not error:
            return None
        match = _PREFIX.match(error)
        if match is None:
            return None
        label = match.group("label")
        return label if label in self.vocabulary else None

    def failing_cause(self, error: str | None, *, partial: bool = False) -> str:
        """실패 상태 gauge의 원인: 부분 성공이면 `partial`, 아니면 저장 라벨, 없으면 `unclassified`."""
        if partial:
            return CAUSE_PARTIAL
        return self.prefix_of(error) or CAUSE_UNCLASSIFIED


DEFAULT_LABELER: Final[CauseLabeler] = CauseLabeler()


def failure_cause_label(exc: BaseException, labeler: CauseLabeler = DEFAULT_LABELER) -> str:
    """`labeler.label(exc)` — 닫힌 어휘의 원인 라벨."""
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
    """`labeler.failing_cause(error, partial=partial)`."""
    return labeler.failing_cause(error, partial=partial)


# ── 내부 ────────────────────────────────────────────────────────────────


def _explicit_chain(exc: BaseException) -> Iterator[BaseException]:
    """바깥 예외부터 명시적 원인(`__cause__`)만, 최대 `_MAX_CAUSE_DEPTH`개, 순환 시 중단."""
    current: BaseException | None = exc
    seen: set[int] = set()
    while current is not None and id(current) not in seen and len(seen) < _MAX_CAUSE_DEPTH:
        seen.add(id(current))
        yield current
        cause = current.__cause__
        current = cause if isinstance(cause, BaseException) else None


def _safe_getattr(obj: object, name: str) -> object:
    try:
        return getattr(obj, name, None)
    except Exception:  # noqa: BLE001
        return None


def _sqlstate(exc: BaseException) -> str | None:
    code = driver_sqlstate(exc, pgcode=True)
    return code if code is not None and _SQLSTATE.fullmatch(code) else None


def _top_modules(exc: BaseException) -> set[str]:
    return {
        (getattr(klass, "__module__", "") or "").split(".", 1)[0] for klass in type(exc).__mro__
    }


def _db_label(exc: BaseException) -> str | None:
    """DB 오류(SQLSTATE가 있거나 DB driver·SQLAlchemy 예외)면 `db_transient`·`db_error`."""
    # 이 예외와 그 driver 원본(`orig`)만 본다. 일반 `__cause__`는 바깥 사슬 순회가 따로 본다.
    orig = _safe_getattr(exc, "orig")
    candidates = [exc] + ([orig] if isinstance(orig, BaseException) else [])
    code = next((found for found in map(_sqlstate, candidates) if found is not None), None)
    if code is None and not any(_top_modules(item) & _DB_MODULES for item in candidates):
        return None
    if code is not None and is_transient_sqlstate(code, statement_timeout=True):
        return CAUSE_DB_TRANSIENT
    return CAUSE_DB_TRANSIENT if pg_verdict(exc) is Verdict.TRANSIENT else CAUSE_DB_ERROR


def _error_status(exc: BaseException) -> int | None:
    """오류 HTTP 상태(400~599)만. 200 본문의 결과 코드 오류에 실린 `status_code=200`은 무시한다."""
    status: object = None
    if _httpx is not None and isinstance(exc, _httpx.HTTPStatusError):
        status = _safe_getattr(_safe_getattr(exc, "response"), "status_code")
    else:
        for name in _HTTP_STATUS_ATTRIBUTES:
            status = _safe_getattr(exc, name)
            if isinstance(status, int) and not isinstance(status, bool):
                break
    if isinstance(status, int) and not isinstance(status, bool) and 400 <= status <= 599:
        return status
    return None


def _status_label(status: int) -> str:
    if status == 429:
        return CAUSE_RATE_LIMITED
    if status in (401, 403, 407):
        return CAUSE_AUTH
    if status in (408, 504):
        return CAUSE_TIMEOUT
    return CAUSE_HTTP_4XX if status < 500 else CAUSE_HTTP_5XX


def _builtin_label(exc: BaseException) -> str | None:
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
    if isinstance(exc, ConnectionError):
        return CAUSE_NETWORK
    if isinstance(exc, OSError):
        if exc.errno in _TIMEOUT_ERRNOS:
            return CAUSE_TIMEOUT
        if exc.errno in _NETWORK_ERRNOS:
            return CAUSE_NETWORK
        return None
    if isinstance(exc, (json.JSONDecodeError, UnicodeDecodeError)):
        return CAUSE_PARSE
    if type(exc).__name__ in ("ParseError", "ExpatError") and type(exc).__module__.startswith(
        ("xml.", "pyexpat")
    ):
        return CAUSE_PARSE
    return None
