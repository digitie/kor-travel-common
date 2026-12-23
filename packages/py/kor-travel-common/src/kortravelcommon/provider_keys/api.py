# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""관리 API의 요청·응답 모델과 오류 변환. 경로, 인증, 역할, 응답 봉투는 앱이 붙인다.

    @router.get("/admin/settings", response_model=ProviderKeySettings)
    async def read():
        try:
            return provider_key_settings(keys, await keys.statuses())
        except PROVIDER_KEY_ERRORS as exc:
            raise provider_key_problem(exc) from None

    @router.patch("/admin/settings", response_model=ProviderKeySettings)
    async def write(body: ProviderKeyUpdate):
        try:
            return provider_key_settings(keys, await keys.save(body.provider_keys, actor=actor))
        except PROVIDER_KEY_ERRORS as exc:
            raise provider_key_problem(exc) from None

자기 오류 봉투를 쓰는 앱은 예외의 ``code``, ``status``, ``str(exc)``를 옮긴다.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import TYPE_CHECKING, Any, Final, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ModelWrapValidatorHandler,
    SecretStr,
    ValidationError,
    model_validator,
)
from pydantic_core import InitErrorDetails, PydanticCustomError

from ..secrets import SecretKeyMissing
from ._rules import ProviderKeyError, ProviderKeyStatus
from ._runtime import AsyncProviderKeys, ProviderKeys

if TYPE_CHECKING:
    from ..web.problems import ProblemException

__all__ = [
    "PROVIDER_KEY_ERRORS",
    "ProviderKeyItem",
    "ProviderKeySecretStatus",
    "ProviderKeySettings",
    "ProviderKeyUpdate",
    "provider_key_problem",
    "provider_key_settings",
]

#: 관리 API가 응답으로 바꿀 오류.
PROVIDER_KEY_ERRORS: Final = (ProviderKeyError, SecretKeyMissing)


class ProviderKeySecretStatus(BaseModel):
    """저장한 값의 상태. 값은 담지 않는다."""

    model_config = ConfigDict(extra="forbid")

    configured: bool
    hint: str | None = Field(default=None, max_length=4, description="끝 네 글자")
    error: Literal["SECRET_KEY_MISSING", "SECRET_DECRYPT_FAILED"] | None = Field(
        default=None,
        description="저장한 값을 풀 수 없는 까닭. 이때 환경 설정의 값으로 대신하지 않는다.",
    )


class ProviderKeyItem(BaseModel):
    """외부 API 키 하나의 상태."""

    model_config = ConfigDict(extra="forbid")

    key: str
    label: str
    env_var: str
    env_visible: bool = Field(
        description="API가 이 환경 변수를 볼 수 있는가. 거짓이면 `none`은 저장하지 않았다는 뜻이다."
    )
    source: Literal["db", "env", "none"] = Field(
        description="쓰는 값의 출처. `db`는 관리 화면에서 저장한 값, `env`는 환경 설정이다."
    )
    status: ProviderKeySecretStatus
    updated_at: datetime | None = None
    updated_by: str | None = None


class ProviderKeySettings(BaseModel):
    """관리 화면의 응답. 순서는 앱이 정한 허용 목록의 순서다."""

    model_config = ConfigDict(extra="forbid")

    writable: bool = Field(
        description="암호화 키가 있어 새 값을 저장할 수 있는가. 지우기는 거짓이어도 된다."
    )
    provider_keys: list[ProviderKeyItem]


class ProviderKeyUpdate(BaseModel):
    """이름별 값. 빠진 이름과 빈 값은 그대로 두고 ``null``은 저장한 값을 지운다.

    형식이 틀리면 받은 값을 뺀 오류를 낸다. FastAPI의 기본 422 응답은 오류의 ``input``을 그대로
    싣기 때문에, 이름을 잘못 적은 요청의 키가 응답과 로그에 남을 수 있다.
    """

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    provider_keys: dict[str, SecretStr | None] = Field(
        max_length=64,
        description="이름 → 값. 빈 값은 그대로 두고 `null`은 저장한 값을 지운다.",
    )

    @model_validator(mode="wrap")
    @classmethod
    def _hide_input(
        cls, data: Any, handler: ModelWrapValidatorHandler[ProviderKeyUpdate]
    ) -> ProviderKeyUpdate:
        try:
            return handler(data)
        except ValidationError:
            pass
        raise ValidationError.from_exception_data(cls.__name__, [InitErrorDetails(
            type=PydanticCustomError(
                "provider_keys", "provider_keys는 이름별 문자열 또는 null이어야 합니다"
            ),
            loc=("provider_keys",),
            input=None,
        )])


def provider_key_settings(
    keys: ProviderKeys | AsyncProviderKeys, statuses: Iterable[ProviderKeyStatus]
) -> ProviderKeySettings:
    """``statuses()``나 ``save()``의 결과를 응답으로 바꾼다."""
    return ProviderKeySettings(
        writable=keys.writable,
        provider_keys=[
            ProviderKeyItem(
                key=item.key.name, label=item.key.label, env_var=item.key.env_var,
                env_visible=item.key.env_visible, source=item.source,
                status=ProviderKeySecretStatus(**item.status.to_dict()),
                updated_at=item.updated_at, updated_by=item.updated_by,
            )
            for item in statuses
        ],
    )


def provider_key_problem(exc: ProviderKeyError | SecretKeyMissing) -> ProblemException:
    """problem 예외로 바꾼다(extra ``web``). ``raise … from None``으로 던진다."""
    from ..secrets import secret_key_missing_problem
    from ..web.problems import ProblemException

    if isinstance(exc, SecretKeyMissing):
        where = f"({exc.env_name})" if exc.env_name else ""
        return secret_key_missing_problem(f"암호화 키{where}가 없어 키를 저장할 수 없습니다")
    return ProblemException(exc.status, str(exc), code=exc.code, retry_after=exc.retry_after)
