# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
# Origin: kor-travel-map@b4489a1d7 packages/kor-travel-map-dagster/src/kortravelmap/dagster/upstream_transient.py
# 함께 합친 원천(PROVENANCE PV-231 수정 열): kor-travel-map@b4489a1d7 dagster/quota_exhaustion.py·upstream_retry.py,
#   pinvi@d64c3fe apps/etl/pinvi/etl/provider_errors.py, kor-travel-concierge@6944497
#   backend/ktc/dagster/runtime.py·scheduler/db_retry.py·backend/ktc/etl/geocoding.py·admin_region_refresh.py
# Derived-From: is_transient_upstream_failure, upstream_retry_after_seconds, quota_exhaustion_cause,
#   find_provider_drift_error, is_transient_error, is_deterministic_error
# Modified: 2026-12-17 — 세 앱의 판정을 한 레지스트리(`ProviderErrorPolicy`)로 합쳤다. provider 목록
#   (모듈·클래스·결과 코드)은 앱이 주입한다. Dagster `Failure` 변환은 `dagster_retry`에 둔다.
#   2026-12-18 — DB SQLSTATE 표를 pg_errors 정본으로 옮겼다(53300 일시, 08P01 판정 없음).
"""provider·외부 HTTP 호출 실패의 재시도 판정(표준 라이브러리만, httpx·SQLAlchemy는 있으면 쓴다).

판정은 네 가지다(`Verdict`).

- `TRANSIENT`: 잠시 뒤 같은 요청을 다시 보내면 지나갈 수 있다(연결·timeout·408/425/429/5xx 일부,
  lib이 `retryable=True`·`failure_kind in {network, server, timeout}`로 알린 것).
- `QUOTA`: 일일 한도 소진. 같은 창(보통 그날) 안에서는 몇 번을 다시 보내도 같다. HTTP 429는
  초·분 단위 throttle이라 QUOTA가 아니라 TRANSIENT다.
- `SCHEMA_DRIFT`: 원천 형식이 바뀌었다(`*SchemaDriftError`·`result_code="SCHEMA_DRIFT"`이고
  `retryable=False`). 사람이 고쳐야 한다.
- `DETERMINISTIC`: 그 밖에 분류된 실패(4xx·`retryable=False`·인증·파싱), 그리고 **분류할 신호가
  없는 실패**(fail-closed). 모르는 실패를 재시도하면 할당량과 시간만 쓴다.

판정 순서: 예외 사슬 어디든 QUOTA·SCHEMA_DRIFT가 있으면 그것이 이긴다(`__cause__`·`__context__`·
ExceptionGroup). 그 밖에는 바깥 예외부터 **명시적 원인(`__cause__`)만** 따라가며 처음 나온 판정을
쓴다 — `__context__`는 처리 중에 난 다른 실패일 수 있다. lib이 감싼 예외에 분류를 달았으면 그것이
원인보다 우선이다.

provider 목록은 앱마다 다르다. `ProviderErrorPolicy`에 `(top-level 모듈, 클래스 이름)`과 결과 코드를
주입한다. `DEFAULT_POLICY`는 `python-*-api` 공통 규약(속성)과 전송 계층 예외만 안다.

DB 오류(SQLAlchemy·asyncpg·psycopg)는 `pg_verdict`가 SQLSTATE로 따로 판정한다(드라이버를
import하지 않는다).
"""

from __future__ import annotations

import enum
import errno
import re
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any, Final

from .backoff import retry_after_number, retry_after_seconds
from .pg_errors import (
    CONNECTION_LOSS_SQLSTATES,
    NON_TRANSIENT_CONNECTION_SQLSTATES,
    RETRYABLE_CONTENTION_SQLSTATES,
    driver_sqlstate,
    explicit_pg_chain,
)

try:  # httpx는 선택 의존성이다. 없으면 httpx 예외 판정을 건너뛴다.
    import httpx as _httpx
except ImportError:  # pragma: no cover - extra 없이 설치한 경우
    _httpx = None  # type: ignore[assignment]

__all__ = [
    "DEFAULT_POLICY",
    "DETERMINISTIC_SQLSTATE_CLASSES",
    "TRANSIENT_FAILURE_KINDS",
    "TRANSIENT_HTTP_STATUSES",
    "TRANSIENT_SQLSTATE_CLASSES",
    "TRANSIENT_SQLSTATES",
    "ProviderErrorPolicy",
    "Verdict",
    "classify",
    "find_quota_exhaustion",
    "find_schema_drift",
    "is_transient",
    "parse_retry_after",
    "pg_verdict",
    "retry_after",
]

TRANSIENT_HTTP_STATUSES: Final[frozenset[int]] = frozenset({408, 425, 429, 500, 502, 503, 504})
TRANSIENT_FAILURE_KINDS: Final[frozenset[str]] = frozenset({"network", "server", "timeout"})
QUOTA_FAILURE_KINDS: Final[frozenset[str]] = frozenset({"quota", "rate_limit"})
SCHEMA_DRIFT_RESULT_CODE: Final[str] = "SCHEMA_DRIFT"
#: data.go.kr 게이트웨이의 일일 한도 초과 결과 코드와 메시지 토큰.
DATA_GO_KR_QUOTA_RESULT_CODES: Final[frozenset[str]] = frozenset({"22"})
DATA_GO_KR_QUOTA_MESSAGE_TOKEN: Final[str] = "LIMITED_NUMBER_OF_SERVICE_REQUESTS_EXCEEDS"

_HTTP_STATUS_ATTRIBUTES: Final[tuple[str, ...]] = ("status_code", "http_status")
_RETRY_AFTER_ATTRIBUTES: Final[tuple[str, ...]] = ("retry_after", "retry_after_seconds")
_MAX_CHAIN: Final[int] = 64
_MAX_CAUSE_DEPTH: Final[int] = 8


class Verdict(enum.Enum):
    TRANSIENT = "transient"
    QUOTA = "quota"
    SCHEMA_DRIFT = "schema_drift"
    DETERMINISTIC = "deterministic"

    @property
    def retryable(self) -> bool:
        return self is Verdict.TRANSIENT


TypeKey = tuple[str, str]


@dataclass(frozen=True)
class ProviderErrorPolicy:
    """앱이 부르는 provider lib의 분류 선언. 필드는 모두 합집합으로 더할 수 있다(`extend`).

    - `transient_types`: 분류 속성 없이 던지는 lib의 **일시** 오류 `(top-level 모듈, 클래스 이름)`.
      MRO 전체를 본다.
    - `quota_types`: 일일 한도 소진 예외 `(모듈, 클래스)`.
    - `transient_result_codes`: `모듈 → (속성, 코드들)` — 그 코드면 일시 오류.
    - `quota_result_codes`: `모듈 → 속성` — 그 속성 값이 `DATA_GO_KR_QUOTA_RESULT_CODES`이거나
      메시지에 data.go.kr 한도 토큰이 있으면 한도 소진. 모듈을 한정하는 이유는 `code`가 흔한 속성
      이름이라서다.
    - `transient_statuses`: 일시 오류인 HTTP 상태.
    """

    transient_types: frozenset[TypeKey] = frozenset()
    quota_types: frozenset[TypeKey] = frozenset()
    transient_result_codes: Mapping[str, tuple[str, frozenset[str]]] = field(default_factory=dict)
    quota_result_codes: Mapping[str, str] = field(default_factory=dict)
    transient_statuses: frozenset[int] = TRANSIENT_HTTP_STATUSES

    def extend(
        self,
        *,
        transient_types: Iterable[TypeKey] = (),
        quota_types: Iterable[TypeKey] = (),
        transient_result_codes: Mapping[str, tuple[str, Iterable[str]]] | None = None,
        quota_result_codes: Mapping[str, str] | None = None,
    ) -> ProviderErrorPolicy:
        """선언을 더한 새 정책. 같은 모듈의 결과 코드 속성이 다르면 거부한다."""
        merged_codes = dict(self.transient_result_codes)
        for module, (attribute, codes) in (transient_result_codes or {}).items():
            previous = merged_codes.get(module)
            if previous is not None and previous[0] != attribute:
                raise ValueError(f"{module}의 결과 코드 속성이 이미 {previous[0]!r}입니다.")
            merged_codes[module] = (
                attribute,
                frozenset(codes) | (previous[1] if previous else frozenset()),
            )
        merged_quota = dict(self.quota_result_codes)
        for module, attribute in (quota_result_codes or {}).items():
            if merged_quota.get(module, attribute) != attribute:
                raise ValueError(f"{module}의 한도 코드 속성이 이미 {merged_quota[module]!r}입니다.")
            merged_quota[module] = attribute
        return replace(
            self,
            transient_types=self.transient_types | frozenset(transient_types),
            quota_types=self.quota_types | frozenset(quota_types),
            transient_result_codes=merged_codes,
            quota_result_codes=merged_quota,
        )

    # ── 판정 ──────────────────────────────────────────────────────────────

    def classify(self, exc: BaseException) -> Verdict:
        """예외 하나(와 그 사슬)의 판정."""
        if self.find_quota_exhaustion(exc) is not None:
            return Verdict.QUOTA
        if find_schema_drift(exc) is not None:
            return Verdict.SCHEMA_DRIFT
        current: BaseException | None = exc
        seen: set[int] = set()
        for _ in range(_MAX_CAUSE_DEPTH):
            if current is None or id(current) in seen:
                break
            seen.add(id(current))
            try:
                verdict = self._classify_one(current)
            except Exception:  # noqa: BLE001 - 속성 접근이 터지는 예외는 "신호 없음"
                verdict = None
            if verdict is not None:
                return verdict
            current = current.__cause__
        return Verdict.DETERMINISTIC

    def is_transient(self, exc: BaseException) -> bool:
        """`classify(exc) is Verdict.TRANSIENT` — `dagster_retry.retry_in_op(should_retry=...)`용."""
        return self.classify(exc) is Verdict.TRANSIENT

    def find_quota_exhaustion(self, exc: BaseException) -> BaseException | None:
        """예외 사슬에서 일일 한도 소진을 뜻하는 예외. 없으면 None."""
        for current in _walk(exc):
            try:
                if self._is_quota(current):
                    return current
            except Exception:  # noqa: BLE001 - 판정 중 오류는 "한도 아님"
                continue
        return None

    def _is_quota(self, exc: BaseException) -> bool:
        if _http_status_any(exc) == 429:
            return False
        if _safe_getattr(exc, "failure_kind") in QUOTA_FAILURE_KINDS:
            return True
        if _declared(exc, self.quota_types):
            return True
        attribute = self.quota_result_codes.get(_top_module(exc))
        if attribute is None:
            return False
        code = _safe_str(_safe_getattr(exc, attribute))
        if code is not None and code.strip() in DATA_GO_KR_QUOTA_RESULT_CODES:
            return True
        return DATA_GO_KR_QUOTA_MESSAGE_TOKEN in (_safe_str(exc) or "").upper()

    def _classify_one(self, exc: BaseException) -> Verdict | None:
        """이 예외 하나만 보고 내린 판정. 판단할 신호가 없으면 None(원인을 본다)."""
        status = _error_status(exc)
        if status is not None:
            return Verdict.TRANSIENT if status in self.transient_statuses else Verdict.DETERMINISTIC
        retryable = _safe_getattr(exc, "retryable")
        if retryable is False:
            return Verdict.DETERMINISTIC
        failure_kind = _safe_getattr(exc, "failure_kind")
        if retryable is True or failure_kind in TRANSIENT_FAILURE_KINDS:
            return Verdict.TRANSIENT
        if _httpx is not None:
            if isinstance(exc, (_httpx.UnsupportedProtocol, _httpx.LocalProtocolError)):
                return Verdict.DETERMINISTIC
            if isinstance(exc, _httpx.TransportError):
                return Verdict.TRANSIENT
        if isinstance(exc, (TimeoutError, ConnectionError)):
            return Verdict.TRANSIENT
        declared = self.transient_result_codes.get(_top_module(exc))
        if declared is not None:
            code = _safe_str(_safe_getattr(exc, declared[0]))
            if code is not None and code.strip() in declared[1]:
                return Verdict.TRANSIENT
        if _declared(exc, self.transient_types):
            return Verdict.TRANSIENT
        if failure_kind is not None:
            # lib이 분류했고(parse·auth·request·no_data…) 일시 오류가 아니라고 했다.
            return Verdict.DETERMINISTIC
        return None


DEFAULT_POLICY: Final[ProviderErrorPolicy] = ProviderErrorPolicy()


def classify(exc: BaseException, policy: ProviderErrorPolicy = DEFAULT_POLICY) -> Verdict:
    return policy.classify(exc)


def is_transient(exc: BaseException, policy: ProviderErrorPolicy = DEFAULT_POLICY) -> bool:
    return policy.is_transient(exc)


def find_quota_exhaustion(
    exc: BaseException, policy: ProviderErrorPolicy = DEFAULT_POLICY
) -> BaseException | None:
    return policy.find_quota_exhaustion(exc)


def find_schema_drift(exc: BaseException) -> BaseException | None:
    """예외 사슬(ExceptionGroup 포함)에서 원천 형식 변경 오류를 찾는다.

    `result_code == "SCHEMA_DRIFT"`이거나, 클래스 이름이 `…SchemaDriftError`이고 `retryable`이
    True가 아니면(속성이 없어도) 형식 변경이다.
    """
    for current in _walk(exc):
        if _safe_getattr(current, "result_code") == SCHEMA_DRIFT_RESULT_CODE:
            return current
        # krheritage·datagokr처럼 `retryable` 속성이 아예 없는 lib이 있어 "True가 아님"으로 본다.
        if type(current).__name__.endswith("SchemaDriftError") and (
            _safe_getattr(current, "retryable") is not True
        ):
            return current
    return None


def retry_after(exc: BaseException, *, now: datetime | None = None) -> float | None:
    """상류가 알려 준 대기 초. 명시적 원인 사슬을 따라간다. 없으면 None. 상한은 호출자가 정한다."""
    current: BaseException | None = exc
    seen: set[int] = set()
    for _ in range(_MAX_CAUSE_DEPTH):
        if current is None or id(current) in seen:
            return None
        seen.add(id(current))
        for name in _RETRY_AFTER_ATTRIBUTES:
            value = parse_retry_after(_safe_getattr(current, name), now=now)
            if value is not None:
                return value
        headers = _safe_getattr(_safe_getattr(current, "response"), "headers")
        if headers is not None and hasattr(headers, "get"):
            try:
                header = headers.get("retry-after")
            except Exception:  # noqa: BLE001 - 지연 응답 객체의 header 조회 실패는 "모름"
                header = None
            value = parse_retry_after(header, now=now)
            if value is not None:
                return value
        current = current.__cause__
    return None


# ── DB 오류 ─────────────────────────────────────────────────────────────

#: 같은 입력이면 다시 해도 같은 결과인 SQLSTATE class: 데이터(22)·제약(23)·문법/schema(42)·미지원(0A).
DETERMINISTIC_SQLSTATE_CLASSES: Final[frozenset[str]] = frozenset({"22", "23", "42", "0A"})
#: 연결 장애 class(단 `08P01` protocol_violation은 결정적 — pg_errors 정본).
TRANSIENT_SQLSTATE_CLASSES: Final[frozenset[str]] = frozenset({"08"})
#: 직렬화 실패·deadlock·lock 대기 초과·서버 종료·복구 중·접속 수 초과(pg_errors 정본 표).
TRANSIENT_SQLSTATES: Final[frozenset[str]] = (
    RETRYABLE_CONTENTION_SQLSTATES | CONNECTION_LOSS_SQLSTATES
)
#: SQLSTATE 없이 오는 연결 단절 예외(SQLAlchemy). 모듈을 import하지 않고 이름으로 본다.
_SQLALCHEMY_CONNECTION_ERRORS: Final[frozenset[str]] = frozenset(
    {"OperationalError", "InterfaceError", "DisconnectionError", "TimeoutError"}
)
#: SQLSTATE 없는 망 단절 errno(경로 없음·호스트 없음·연결 timeout).
_TRANSIENT_ERRNOS: Final[frozenset[int]] = frozenset(
    {errno.ENETUNREACH, errno.EHOSTUNREACH, errno.ETIMEDOUT}
)
_SQLSTATE_FORMAT = re.compile(r"[0-9A-Z]{5}")


def pg_verdict(exc: BaseException, *, also_transient: Iterable[str] = ()) -> Verdict | None:
    """DB 오류의 재시도 판정. 판정할 수 없으면 None(호출자의 예산·정책에 맡긴다).

    - SQLSTATE가 일시 목록(연결 08 — `08P01` 제외·40001·40P01·55P03·57P01~03·53300)이면
      TRANSIENT(`08P01`은 None), 결정적 class
      (22·23·42·0A)면 DETERMINISTIC, 그 밖의 SQLSTATE는 None.
    - `also_transient`에 5자 SQLSTATE나 2자 class를 더한다. 다시 실행해도 부작용이 없는 경로
      (claim 전·유지보수)에서만 `{"57014", "53", "58"}`(statement timeout·자원 부족·시스템 I/O)를
      더한다.
    - SQLSTATE가 없으면 연결 단절(SQLAlchemy `OperationalError`·`InterfaceError`·
      `DisconnectionError`·pool `TimeoutError`, `connection_invalidated`, `ConnectionError`,
      errno `ENETUNREACH`·`EHOSTUNREACH`·`ETIMEDOUT`인 `OSError`)을 TRANSIENT로 본다.
    - `PendingRollbackError`는 그것이 가린 앞선 실패(`__context__`)로 판정한다.
    """
    extra = frozenset(also_transient)
    if type(exc).__name__ == "PendingRollbackError" and exc.__context__ is not None:
        exc = exc.__context__
    for current in explicit_pg_chain(exc):
        code = driver_sqlstate(current, pgcode=True)
        if not code or not _SQLSTATE_FORMAT.fullmatch(code):
            continue
        if code in extra or code[:2] in extra:
            return Verdict.TRANSIENT
        if code in NON_TRANSIENT_CONNECTION_SQLSTATES:
            return None
        if code in TRANSIENT_SQLSTATES or code[:2] in TRANSIENT_SQLSTATE_CLASSES:
            return Verdict.TRANSIENT
        if code[:2] in DETERMINISTIC_SQLSTATE_CLASSES:
            return Verdict.DETERMINISTIC
        return None
    if isinstance(exc, ConnectionError) or _safe_getattr(exc, "connection_invalidated") is True:
        return Verdict.TRANSIENT
    if isinstance(exc, OSError) and exc.errno in _TRANSIENT_ERRNOS:
        return Verdict.TRANSIENT
    for klass in type(exc).__mro__:
        if (
            getattr(klass, "__module__", "").split(".", 1)[0] == "sqlalchemy"
            and klass.__name__ in _SQLALCHEMY_CONNECTION_ERRORS
        ):
            return Verdict.TRANSIENT
    return None


# ── 내부 ────────────────────────────────────────────────────────────────


def _walk(exc: BaseException) -> Iterator[BaseException]:
    """`__cause__`·`__context__`·ExceptionGroup 하위를 한 번씩, 최대 `_MAX_CHAIN`개."""
    seen: set[int] = set()
    stack: list[BaseException] = [exc]
    while stack and len(seen) < _MAX_CHAIN:
        current = stack.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        yield current
        if isinstance(current, BaseExceptionGroup):
            stack.extend(reversed(current.exceptions))
        for linked in (current.__context__, current.__cause__):
            if linked is not None:
                stack.append(linked)


def _safe_getattr(obj: object, name: str) -> Any:
    """판정 중 property가 예외를 내도 원래 실패를 가리지 않는다."""
    try:
        return getattr(obj, name, None)
    except Exception:  # noqa: BLE001
        return None


def _safe_str(value: object) -> str | None:
    if value is None:
        return None
    try:
        return str(value)
    except Exception:  # noqa: BLE001
        return None


def _top_module(exc: BaseException) -> str:
    return type(exc).__module__.split(".", 1)[0]


def _declared(exc: BaseException, declared: frozenset[TypeKey]) -> bool:
    if not declared:
        return False
    for klass in type(exc).__mro__:
        module = getattr(klass, "__module__", "").split(".", 1)[0]
        if (module, klass.__name__) in declared:
            return True
    return False


def _http_status_any(exc: BaseException) -> int | None:
    if _httpx is not None and isinstance(exc, _httpx.HTTPStatusError):
        status = _safe_getattr(_safe_getattr(exc, "response"), "status_code")
        return status if isinstance(status, int) else None
    for name in _HTTP_STATUS_ATTRIBUTES:
        value = _safe_getattr(exc, name)
        if isinstance(value, int) and not isinstance(value, bool):
            return value
    return None


def _error_status(exc: BaseException) -> int | None:
    """오류 HTTP 상태(>= 400)만. 200 본문의 결과 코드 오류에 실린 `status_code=200`은 무시한다."""
    status = _http_status_any(exc)
    return status if status is not None and status >= 400 else None


def parse_retry_after(value: Any, *, now: datetime | None = None) -> float | None:
    """`Retry-After` 값(초 수·HTTP-date·숫자)을 대기 초로. 읽을 수 없으면 None."""
    if value is None:
        return None
    if not isinstance(value, str):
        return retry_after_number(value)
    text = value.strip()
    try:
        seconds = float(text)
    except ValueError:
        return retry_after_seconds(text, now=now or datetime.now(UTC), assume_utc=True)
    return retry_after_number(seconds)
