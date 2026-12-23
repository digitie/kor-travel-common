# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""외부에 발급하는 공개 API 키.

이 파일은 발급과 지문 계산만 하고 표준 라이브러리만 쓴다. 채택 순서와 앱별 할 일은
``docs/runbooks/api-callers.md``에 있다.

| 모듈 | 내용 |
|---|---|
| ``public_api_keys`` | 키 값 만들기, 저장용 지문 |
| ``public_api_keys.store`` | 표 선언, migration SQL, 발급·폐기·목록·사용량(SQLAlchemy) |
| ``public_api_keys.runtime`` | 요청을 확인하는 프로세스 안의 저장소, 호출 한도, 모아 쓰는 사용량 |
| ``public_api_keys.api`` | 관리 API의 요청·응답 모델(pydantic) |
| ``web.public_api_keys`` | FastAPI 의존성(extra ``web``) |
"""

import secrets
import string
from hashlib import sha256

__all__ = ["generate_public_api_key", "hash_public_api_key"]

_ALPHABET = string.ascii_letters + string.digits


def generate_public_api_key() -> str:
    """기존 네 서비스와 같은 영문 대소문자·숫자 32자 키를 발급한다."""
    return "".join(secrets.choice(_ALPHABET) for _ in range(32))


def hash_public_api_key(api_key: str) -> str:
    """난수 API 키의 기존 조회 지문을 계산한다. 사용자 비밀번호에는 사용하지 않는다."""
    normalized = api_key.strip().encode("utf-8")
    return sha256(normalized).hexdigest()
