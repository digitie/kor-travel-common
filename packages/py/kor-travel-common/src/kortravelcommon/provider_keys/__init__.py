# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""관리 화면에서 바꾸는 외부 API 키의 저장과 읽기(AC-16, extra ``secrets``와 SQLAlchemy).

외부 서비스가 발급한 API 키만 다룬다. 앱이 발급하는 키, DB 비밀번호, 앱끼리의 토큰은 넣지 않는다.
사용법과 앱별 할 일은 ``docs/runbooks/provider-keys-adoption.md``에 있다::

    table = provider_key_table(Base.metadata)
    keys = AsyncProviderKeys(
        engine, table, [ProviderKey("vworld_api_key", "VWorld", "APP_VWORLD_API_KEY")],
        environment=lambda name: getattr(settings, name),
        cipher=SecretCipher.from_env("APP_", required=False),
        audit=record_change,
    )
    value = await keys.get("vworld_api_key")

규칙:

- 실효 값은 DB에 저장한 값, 없으면 환경 설정의 값이다.
- 저장한 값을 풀 수 없거나 DB를 한 번도 읽지 못했으면 환경 설정으로 대신하지 않고
  ``ProviderKeyUnavailable``이다. 다른 키는 그대로 쓴다.
- 한 번 읽은 뒤 DB가 끊기면 마지막 값을 쓴다. 저장한 프로세스는 바꾼 값을 바로 쓴다.
  다른 프로세스의 전파 목표는 30초다. 동기 ``get``은 지난 읽기 시작 25초 뒤부터 다음 호출까지의
  지연과 잠금 및 연결 풀 대기, 연결 수립, 조회, 값 적용 시간이 합쳐서 5초 이내여야 한다.
- 저장, 지우기, 교체는 감사 기록과 한 트랜잭션이고 서로 겹치지 않는다.

| 모듈 | 내용 |
|---|---|
| ``provider_keys`` | 표 선언, ``ProviderKeys``(동기)·``AsyncProviderKeys``(비동기), 오류 |
| ``provider_keys.api`` | 관리 API의 요청·응답 모델과 오류 변환(pydantic) |
| ``provider_keys.cli`` | ``status``·``rotate``·``rotate --check``·``clear`` 명령 |
| ``provider_keys.metrics`` | 풀 수 없는 키가 있는지를 사유별로 내는 지표 |
| ``testing.provider_keys`` | 앱이 자기 DB로 돌리는 계약 시험 |
"""

from ._rules import (
    INVALID_PROVIDER_KEY,
    PROVIDER_KEYS_BUSY,
    PROVIDER_KEYS_NOT_LOADED,
    PROVIDER_KEYS_UNAVAILABLE,
    InvalidProviderKeyUpdate,
    ProviderKey,
    ProviderKeyChange,
    ProviderKeyError,
    ProviderKeyRotationError,
    ProviderKeyStatus,
    ProviderKeyStoreError,
    ProviderKeyUnavailable,
    provider_key_table,
)
from ._runtime import REFRESH_SECONDS, AsyncProviderKeys, KeyState, ProviderKeys

__all__ = [
    "INVALID_PROVIDER_KEY",
    "PROVIDER_KEYS_BUSY",
    "PROVIDER_KEYS_NOT_LOADED",
    "PROVIDER_KEYS_UNAVAILABLE",
    "REFRESH_SECONDS",
    "AsyncProviderKeys",
    "InvalidProviderKeyUpdate",
    "KeyState",
    "ProviderKey",
    "ProviderKeyChange",
    "ProviderKeyError",
    "ProviderKeyRotationError",
    "ProviderKeyStatus",
    "ProviderKeyStoreError",
    "ProviderKeyUnavailable",
    "ProviderKeys",
    "provider_key_table",
]
