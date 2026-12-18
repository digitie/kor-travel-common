# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""관리 화면의 공통 기준 역할과 위계(ADR-024). 세션·프록시 인증과 라우트 연결은 앱이 담당한다.

기준 역할은 `viewer` ⊂ `operator` ⊂ `admin` 위계다.
앱 고유 역할은 `implies`로 기준 역할에 대응시킨다. 신뢰 프록시 검증은 T-308 C8 범위다.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping

VIEWER = "viewer"
OPERATOR = "operator"
ADMIN = "admin"

#: 낮은 권한부터 높은 권한 순서.
BASELINE_ROLES: tuple[str, ...] = (VIEWER, OPERATOR, ADMIN)

#: UI 기본 표시 라벨(`@kor-travel/ui/admin-identity`의 `ADMIN_ROLE_LABELS`와 같다).
ROLE_LABELS: Mapping[str, str] = {VIEWER: "조회자", OPERATOR: "운영자", ADMIN: "관리자"}

#: 역할 환경 변수 접미사. 예: `KOR_TRAVEL_WEATHER_` + `ADMIN_SESSION_ROLES`.
ROLES_ENV_SUFFIX = "ADMIN_SESSION_ROLES"

#: 역할 응답 형식 오류 종류의 닫힌 어휘(`@kor-travel/ui/admin-roles-issues`의
#: `ADMIN_ROLES_ISSUES`와 같다).
#: 양쪽 시험이 서로의 원문을 읽어 일치를 고정한다. 목록을 늘릴 때는 수신(서버) 쪽을 먼저 배포한다.
ADMIN_ROLES_ISSUES: tuple[str, ...] = (
    "missing",
    "not-array",
    "invalid-entry",
    "unknown-role",
    "too-many",
)

_ROLE = re.compile(r"[a-z][a-z0-9_]{0,63}")
_APP_ID = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*")
_RANK = {role: index for index, role in enumerate(BASELINE_ROLES)}


def env_prefix(prefix: str) -> str:
    """앱 환경 변수 접두(`KOR_TRAVEL_WEATHER_` 등)를 검사해 그대로 돌려준다.

    대문자로 시작하고 대문자·숫자·밑줄로 이루어지며 밑줄로 끝나야 한다. 소문자를 대문자로
    바꾸거나 밑줄을 덧붙이지 않는다(틀린 접두는 ValueError).
    """
    if not isinstance(prefix, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]*_", prefix):
        raise ValueError("환경 변수 접두는 대문자와 밑줄로 끝나야 합니다")
    return prefix


def roles_env_name(prefix: str) -> str:
    """앱 환경 변수 접두(`KOR_TRAVEL_WEATHER_` 등)에 역할 변수 이름을 붙인다."""
    return env_prefix(prefix) + ROLES_ENV_SUFFIX


def roles_header_name(app_id: str) -> str:
    """OpenAPI M8.1 형식의 역할 전달 헤더 이름. 예: `KTG` → `X-KTG-Roles`."""
    return f"X-{_app_id(app_id)}-Roles"


def actor_header_name(app_id: str) -> str:
    """OpenAPI M8.1 형식의 행위자 전달 헤더 이름.

    예: `Kor-Travel-Map` → `X-Kor-Travel-Map-Actor`.
    """
    return f"X-{_app_id(app_id)}-Actor"


def _app_id(app_id: str) -> str:
    valid = isinstance(app_id, str) and _APP_ID.fullmatch(app_id) is not None
    if not valid or app_id.lower() == "x" or app_id.lower().startswith("x-"):
        raise ValueError("AppId는 영문·숫자와 하이픈으로 된 앱 식별자여야 합니다")
    return app_id


def parse_roles(
    value: str | None,
    *,
    default: Iterable[str] | None,
    allowed: Iterable[str] | None = None,
) -> frozenset[str]:
    """쉼표로 구분한 역할 목록을 읽는다. 값이 없을 때(`None`) 쓸 `default`는 호출자가 정한다.

    빈 문자열은 역할 없음이며 권한 검사에서 거부된다. 형식이 틀리거나 `allowed` 밖이면 ValueError다.
    요청에서 이 오류는 401/403으로 처리하고 500으로 내보내지 않는다.
    """
    if value is None:
        return frozenset() if default is None else _validate(default, allowed)
    return _validate((part for part in value.split(",") if part.strip()), allowed)


def parse_session_roles(
    value: str | None, *, allowed: Iterable[str] | None = None
) -> frozenset[str]:
    """`<접두>ADMIN_SESSION_ROLES` 환경 값을 읽는다.

    변수가 없으면 기존 단일 관리자와 같이 `admin`이다.
    """
    return parse_roles(value, default=(ADMIN,), allowed=allowed)


def parse_roles_header(
    value: str | None, *, allowed: Iterable[str] | None = None
) -> frozenset[str]:
    """신뢰 프록시가 넘긴 역할 헤더 값을 읽는다. 헤더가 없으면 빈 집합(fail-closed)이다."""
    return parse_roles(value, default=None, allowed=allowed)


def _validate(roles: Iterable[str], allowed: Iterable[str] | None) -> frozenset[str]:
    if isinstance(roles, (str, bytes)):
        raise TypeError("역할 목록은 문자열 하나가 아니라 반복 가능한 이름 목록이어야 합니다")
    result = frozenset(_role_name(role.strip()) for role in roles)
    if allowed is not None:
        unknown = result - frozenset(allowed)
        if unknown:
            raise ValueError("허용하지 않은 역할: " + ", ".join(sorted(unknown)))
    return result


def _role_name(role: str) -> str:
    # 유니코드 대소문자 접기(예: 켈빈 기호 → k)로 다른 역할이 되지 않게 ASCII만 받는다.
    if not role.isascii() or not _ROLE.fullmatch(role.lower()):
        raise ValueError(f"역할 이름 형식이 아닙니다: {role!r}")
    return role.lower()


def _check_implies(implies: Mapping[str, str] | None) -> Mapping[str, str]:
    for role, baseline in (implies or {}).items():
        if role in _RANK or not _ROLE.fullmatch(role):
            raise ValueError(f"implies 키는 기준 역할이 아닌 앱 역할이어야 합니다: {role!r}")
        if baseline not in _RANK:
            raise ValueError(f"implies 값은 기준 역할이어야 합니다: {baseline!r}")
    return implies or {}


def expand_roles(
    granted: Iterable[str], *, implies: Mapping[str, str] | None = None
) -> frozenset[str]:
    """위계에 따라 포함되는 기준 역할을 더한다. `implies`는 앱 역할 → 기준 역할 대응이다."""
    mapping = _check_implies(implies)
    roles = set(granted)
    for role in list(roles):
        rank = _RANK.get(mapping.get(role, role))
        if rank is not None:
            roles.update(BASELINE_ROLES[: rank + 1])
    return frozenset(roles)


def has_role(
    granted: Iterable[str], required: str, *, implies: Mapping[str, str] | None = None
) -> bool:
    """`granted`가 `required`를 충족하는지.

    기준 역할은 위계를, 앱 고유 역할은 정확히 일치를 본다. `required` 형식이 틀리면 ValueError다.
    """
    if not _ROLE.fullmatch(required):
        raise ValueError(f"역할 이름 형식이 아닙니다: {required!r}")
    return required in expand_roles(granted, implies=implies)


def role_labels(
    granted: Iterable[str], extra_labels: Mapping[str, str] | None = None
) -> list[dict[str, str]]:
    """UI `AdminIdentity`의 `roles` 형식 `{key, label}` 목록.

    기준 역할 순서 뒤에 앱 역할을 이름순으로 둔다.
    """
    labels = {**ROLE_LABELS, **(extra_labels or {})}
    roles = set(granted)
    ordered = [role for role in BASELINE_ROLES if role in roles]
    ordered += sorted(roles - set(BASELINE_ROLES))
    return [{"key": role, "label": labels.get(role, role)} for role in ordered]
