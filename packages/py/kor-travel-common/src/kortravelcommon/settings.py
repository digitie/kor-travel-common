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
from typing import Any, Literal, cast

from .ops.redaction import Redactor, _normalize_key, load_rules
from .secrets import (
    SECRET_DECRYPT_FAILED,
    SECRET_KEY_MISSING,
    SecretDecryptError,
    SecretKeyMissing,
)

#: 비밀 키 값의 대체 문자열(운영 콘솔 가림 규칙과 같다).
REDACTED: str = load_rules()["replacement"]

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


#: 저장한 비밀값이 있지만 읽을 수 없는 이유(`SecretStatus.error`). 값은 `secrets`의 상수와 같다.
SecretStatusError = Literal["SECRET_KEY_MISSING", "SECRET_DECRYPT_FAILED"]
_STATUS_ERRORS: frozenset[str] = frozenset({SECRET_KEY_MISSING, SECRET_DECRYPT_FAILED})


@dataclass(frozen=True, slots=True)
class SecretStatus:
    """비밀값 설정 여부와 짧은 힌트. 값 자체는 담지 않는다.

    `error`는 "저장한 값은 있는데 지금 읽을 수 없다"는 상태다(`unreadable`로 만든다).
    `SECRET_KEY_MISSING`은 암호화 key가 없음, `SECRET_DECRYPT_FAILED`는 지금 key 목록으로
    복호화하지 못함이다. 이때 `configured`는 늘 참이다(값이 저장돼 있다).
    """

    configured: bool
    hint: str | None = None
    error: SecretStatusError | None = None

    def __post_init__(self) -> None:
        if self.error is not None:
            if self.error not in _STATUS_ERRORS:
                # 값이 잘못 들어왔을 수 있어 repr을 싣지 않는다.
                raise ValueError(
                    "error는 SECRET_KEY_MISSING·SECRET_DECRYPT_FAILED 중 하나여야 합니다"
                )
            if not self.configured:
                raise ValueError("error가 있는 상태는 configured=True여야 합니다(저장한 값이 있다)")

    @classmethod
    def from_value(cls, value: str | None, *, length: int = 4) -> SecretStatus:
        configured = bool((value or "").strip())
        return cls(configured, secret_hint(value, length=length) if configured else None)

    @classmethod
    def unreadable(
        cls,
        error: SecretStatusError | SecretKeyMissing | SecretDecryptError,
        *,
        hint: str | None = None,
        length: int = 4,
    ) -> SecretStatus:
        """저장한 값을 읽을 수 없을 때의 상태(설정 API는 500 대신 이 상태로 응답한다).

        `error`는 상태 코드 문자열이나 `secrets`의 `SecretKeyMissing`·`SecretDecryptError`
        예외다. `hint`는 저장할 때 **따로** 남긴 힌트(`SecretStatus.from_value(...).hint`)만
        넘긴다 — 평문·암호문을 넘기지 않는다. 앞뒤 공백을 뗀 힌트가 `length`자보다 길면
        원문을 잘못 넘긴 것으로 보고 `ValueError`다(메시지에 값을 싣지 않는다).
        """
        if not 1 <= length <= 8:
            raise ValueError("length는 1~8이어야 합니다")
        code: str
        if isinstance(error, SecretKeyMissing):
            code = SECRET_KEY_MISSING
        elif isinstance(error, SecretDecryptError):
            code = SECRET_DECRYPT_FAILED
        elif isinstance(error, str) and error in _STATUS_ERRORS:
            code = error
        else:
            # 값이 섞인 예외·문자열일 수 있어 repr을 싣지 않는다.
            raise ValueError(
                "error는 SECRET_KEY_MISSING·SECRET_DECRYPT_FAILED 또는 "
                "SecretKeyMissing·SecretDecryptError여야 합니다"
            )
        kept = (hint or "").strip()
        if len(kept) > length:
            del hint, kept  # 지역 변수를 수집하는 오류 보고기에 값이 실리지 않게
            raise ValueError("hint는 저장할 때 따로 남긴 짧은 힌트여야 합니다(원문 금지)")
        return cls(True, kept or None, cast(SecretStatusError, code))

    def to_dict(self) -> dict[str, Any]:
        """`error`가 없으면 열쇠를 넣지 않는다(이전 응답 모양 그대로)."""
        out: dict[str, Any] = {
            "configured": self.configured,
            "hint": self.hint if self.configured else None,
        }
        if self.error is not None:
            out["error"] = self.error
        return out


def redact_secrets(payload: Any, secret_keys: Iterable[str] = ()) -> Any:
    """감사 기록용 가린 사본. 운영 콘솔 가림 규칙(`ops/redaction.json`)이 정본이다.

    정본 규칙의 비밀 키(토큰·키·비밀번호 등 부분 일치)에 `secret_keys`를 더할 수만 있다.
    키는 대소문자와 `-`·`_`를 무시해 비교한다(`apiKey`·`api-key`·`X-Api-Key`).
    문자열 값 안의 토큰·URL 자격 정보·개인정보 패턴도 가린다.
    JSON 호환 값(dict·list·tuple·문자열·수)만 순회하며 dataclass·모델은 먼저 dict로 바꾼다.
    """
    if isinstance(secret_keys, (str, bytes)):
        raise TypeError("secret_keys는 문자열 하나가 아니라 키 이름 목록이어야 합니다")
    keys = tuple(secret_keys)
    redactor = Redactor(extra_key_exact=keys)
    # 정본 규칙의 계약 허용 키(signature 등)보다 호출자가 명시한 키를 우선해 반드시 가린다.
    explicit = frozenset(_normalize_key(key) for key in keys)

    def walk(value: Any) -> Any:
        if isinstance(value, Mapping):
            out: dict[str, Any] = {}
            for key, item in value.items():
                name = str(key)
                sensitive = _normalize_key(name) in explicit or redactor.is_sensitive_key(name)
                if item is not None and sensitive:
                    out[name] = REDACTED
                elif isinstance(item, (Mapping, list, tuple)):
                    out[name] = walk(item)
                else:
                    out[name] = redactor.redact_value({name: item})[name]
            return out
        if isinstance(value, (list, tuple)):
            return [walk(item) for item in value]
        return redactor.redact_value(value)

    return walk(payload)


@dataclass(frozen=True, slots=True)
class AuthEventRecord:
    """로그인·로그아웃 감사 기록을 UI `AuthEventRow` 형태로 정규화한 값.

    `reason`·`client`는 화면에 그대로 보이므로 비밀값을 넣지 않는다.
    공인 IP 등 개인정보는 앱 정책대로 줄이거나 `redact_secrets`를 거친 문자열을 넘긴다.
    """

    id: str
    at: datetime
    type: AuthEventType
    outcome: AuthEventOutcome
    username: str | None = None
    reason: str | None = None
    client: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("id는 비어 있지 않은 문자열이어야 합니다")
        if not isinstance(self.at, datetime):
            raise ValueError("at은 datetime이어야 합니다")
        if self.at.tzinfo is None or self.at.utcoffset() is None:
            raise ValueError("at은 시간대가 있는 datetime이어야 합니다")
        if self.type not in ("login", "logout"):
            raise ValueError(f"알 수 없는 인증 이벤트: {self.type!r}")
        if self.outcome not in ("success", "failure"):
            raise ValueError(f"알 수 없는 결과: {self.outcome!r}")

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
