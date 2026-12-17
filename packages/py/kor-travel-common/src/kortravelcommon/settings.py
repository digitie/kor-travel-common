# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""관리 화면 "설정" 구역의 응답 계약. 저장소·인증·전송은 앱이 담당한다.

`@kor-travel/ui/settings`의 `SecretStatus`·`AuthEventRow`와 같은 필드를 만든다. 앱 환경 설정 베이스
(T-306의 `BaseAppSettings`)는 이 모듈 범위가 아니다.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

REDACTED = "***"

AuthEventType = Literal["login", "logout"]
AuthEventOutcome = Literal["success", "failure"]


def secret_hint(value: str | None, *, length: int = 4) -> str | None:
    """저장한 비밀값의 끝 `length`자.

    값이 `length`의 3배보다 짧아 노출 비율이 커지면 힌트를 만들지 않는다.
    """
    if length < 1:
        raise ValueError("length는 1 이상이어야 합니다")
    text = (value or "").strip()
    if len(text) < length * 3:
        return None
    return text[-length:]


@dataclass(frozen=True, slots=True)
class SecretStatus:
    """비밀값 설정 여부와 짧은 힌트. 값 자체는 담지 않는다."""

    configured: bool
    hint: str | None = None

    @classmethod
    def from_value(cls, value: str | None, *, length: int = 4) -> SecretStatus:
        configured = bool((value or "").strip())
        return cls(configured, secret_hint(value, length=length) if configured else None)

    def to_dict(self) -> dict[str, Any]:
        return {"configured": self.configured, "hint": self.hint if self.configured else None}


def redact_secrets(payload: Any, secret_keys: Iterable[str]) -> Any:
    """감사 기록용 사본. 이름이 일치하는(대소문자 무시) 키의 값을 `***`로 바꾼다.

    중첩 dict·list·tuple을 따라가며 원본은 바꾸지 않는다. `None`과 빈 문자열은 값이 없다는 사실만
    남기므로 그대로 둔다.
    """
    keys = frozenset(key.lower() for key in secret_keys)

    def walk(value: Any) -> Any:
        if isinstance(value, Mapping):
            return {
                k: (
                    REDACTED
                    if isinstance(k, str) and k.lower() in keys and v is not None and v != ""
                    else walk(v)
                )
                for k, v in value.items()
            }
        if isinstance(value, list):
            return [walk(item) for item in value]
        if isinstance(value, tuple):
            return tuple(walk(item) for item in value)
        return value

    return walk(payload)


@dataclass(frozen=True, slots=True)
class AuthEventRecord:
    """로그인·로그아웃 감사 기록을 UI `AuthEventRow` 형태로 정규화한 값."""

    id: str
    at: datetime
    type: AuthEventType
    outcome: AuthEventOutcome
    username: str | None = None
    reason: str | None = None
    client: str | None = None

    def __post_init__(self) -> None:
        if self.at.tzinfo is None or self.at.utcoffset() is None:
            raise ValueError("at은 시간대가 있는 datetime이어야 합니다")
        if self.type not in ("login", "logout"):
            raise ValueError(f"알 수 없는 인증 이벤트: {self.type!r}")
        if self.outcome not in ("success", "failure"):
            raise ValueError(f"알 수 없는 결과: {self.outcome!r}")
        if not self.id:
            raise ValueError("id가 필요합니다")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "at": self.at.isoformat(),
            "type": self.type,
            "outcome": self.outcome,
            "username": self.username,
            "reason": self.reason,
            "client": self.client,
        }
