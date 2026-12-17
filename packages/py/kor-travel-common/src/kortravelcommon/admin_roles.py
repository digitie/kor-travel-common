# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""관리 화면의 공통 기준 역할과 위계. 세션·프록시 인증과 라우트 연결은 앱이 담당한다.

기준 역할은 `viewer` ⊂ `operator` ⊂ `admin` 위계다.
앱 고유 역할은 `implies`로 기준 역할에 대응시킨다.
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

#: 신뢰 프록시가 백엔드로 역할·행위자를 전달할 때 권장하는 헤더 이름. 기존 앱 헤더는 유지할 수 있다.
ROLES_HEADER = "X-Admin-Roles"
ACTOR_HEADER = "X-Admin-Actor"

#: 역할 환경 변수 접미사. 예: `KOR_TRAVEL_WEATHER_` + `ADMIN_SESSION_ROLES`.
ROLES_ENV_SUFFIX = "ADMIN_SESSION_ROLES"

_ROLE = re.compile(r"[a-z][a-z0-9_]{0,63}")
_RANK = {role: index for index, role in enumerate(BASELINE_ROLES)}


def roles_env_name(prefix: str) -> str:
    """앱 환경 변수 접두(`KOR_TRAVEL_WEATHER_` 등)에 역할 변수 이름을 붙인다."""
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*_", prefix):
        raise ValueError("환경 변수 접두는 대문자와 밑줄로 끝나야 합니다")
    return prefix + ROLES_ENV_SUFFIX


def parse_roles(
    value: str | None,
    *,
    default: Iterable[str] | None = (ADMIN,),
    allowed: Iterable[str] | None = None,
) -> frozenset[str]:
    """쉼표로 구분한 역할 목록을 읽는다.

    값이 없으면(`None`) `default`를 쓴다. 기존 단일 관리자 앱과 호환하도록 기본값은 `admin`이다.
    빈 문자열은 역할 없음이며 권한 검사에서 거부된다. 형식이 틀리거나 `allowed` 밖이면 ValueError.
    """
    if value is None:
        return frozenset() if default is None else _validate(default, allowed)
    return _validate((part for part in value.split(",") if part.strip()), allowed)


def parse_roles_header(
    value: str | None, *, allowed: Iterable[str] | None = None
) -> frozenset[str]:
    """신뢰 프록시 헤더를 읽는다. 헤더가 없으면 기본값 없이 빈 집합(fail-closed)이다."""
    return parse_roles(value, default=None, allowed=allowed)


def _validate(roles: Iterable[str], allowed: Iterable[str] | None) -> frozenset[str]:
    result = frozenset(role.strip().lower() for role in roles)
    for role in result:
        if not _ROLE.fullmatch(role):
            raise ValueError(f"역할 이름 형식이 아닙니다: {role!r}")
    if allowed is not None:
        unknown = result - frozenset(allowed)
        if unknown:
            raise ValueError("허용하지 않은 역할: " + ", ".join(sorted(unknown)))
    return result


def expand_roles(
    granted: Iterable[str], *, implies: Mapping[str, str] | None = None
) -> frozenset[str]:
    """위계에 따라 포함되는 기준 역할을 더한다. `implies`는 앱 역할 → 기준 역할 대응이다."""
    roles = set(granted)
    for role in list(roles):
        baseline = (implies or {}).get(role, role)
        rank = _RANK.get(baseline)
        if rank is not None:
            roles.update(BASELINE_ROLES[: rank + 1])
    return frozenset(roles)


def has_role(
    granted: Iterable[str], required: str, *, implies: Mapping[str, str] | None = None
) -> bool:
    """`granted`가 `required`를 충족하는지.

    기준 역할은 위계를, 앱 고유 역할은 정확히 일치를 본다.
    """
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
