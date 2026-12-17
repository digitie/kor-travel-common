# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-weather@6235b526 src/kortravelweather/repository.py
# Derived-From: _credential_fernet, read_secret_override(InvalidToken 처리),
#   settings.py require_credential_encryption_key
# Modified: 2026-12-18 — 여러 key 회전(MultiFernet)·오류 분류·환경 변수 이름 규칙을 더하고
#   앱 저장소·설정 모델을 걷어냈다.
"""관리 화면에서 쓴 provider 비밀값(API key 등)의 저장 시 암호화(extra ``secrets``).

- key 환경 변수: ``<앱 접두>CREDENTIAL_ENCRYPTION_KEY``(:func:`credential_key_env_name`).
  값은 쉼표로 구분한 Fernet key 목록이다. **첫 key로 암호화**하고 **모든 key로 복호화**한다
  (``MultiFernet``). key 교체는 새 key를 맨 앞에 더해 배포하고, 저장한 값을
  :meth:`SecretCipher.rotate`로 다시 암호화한 뒤 옛 key를 뺀다.
- key가 없을 때(변수 없음·빈 값): ``required=False``면 :meth:`SecretCipher.from_env`가
  ``None``을 돌려준다. 앱은 이때 비밀값 **쓰기**를 503 ``SECRET_KEY_MISSING``으로 거절하고,
  설정 여부·힌트 같은 **읽기·상태**는 그대로 응답한다(상태는 복호화하지 않고 저장 시 남긴
  메타데이터로 만든다). ``required=True``면 :class:`SecretKeyMissing`이다.
- key가 틀렸을 때(빈 항목·공백뿐인 항목·Fernet 형식 아님): ``required``와 관계없이
  :class:`SecretKeyInvalid`다. 잘못된 설정을 "key 없음"으로 조용히 넘기지 않는다.
- 오류 메시지·``repr``·``args``에는 환경 변수 이름과 항목 순번만 싣는다. 평문·암호문·key는
  싣지 않고, 원인 예외도 연결하지 않는다(traceback에 원문이 실리지 않게).

이 모듈을 import해도 ``cryptography``를 읽지 않는다. key를 만들 때 처음 읽고, 없으면
``kor-travel-common[secrets]`` 설치를 안내하는 ImportError다.
"""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Final, Literal, overload

from .admin_roles import env_prefix

if TYPE_CHECKING:
    from cryptography.fernet import MultiFernet

    from .web.problems import ProblemException

__all__ = [
    "CREDENTIAL_KEY_ENV_SUFFIX",
    "SECRET_KEY_MISSING",
    "SECRET_KEY_MISSING_STATUS",
    "SecretCipher",
    "SecretCipherError",
    "SecretDecryptError",
    "SecretKeyInvalid",
    "SecretKeyMissing",
    "credential_key_env_name",
    "secret_key_missing_problem",
]

#: key 환경 변수 접미사. 예: `KOR_TRAVEL_WEATHER_` + `CREDENTIAL_ENCRYPTION_KEY`.
CREDENTIAL_KEY_ENV_SUFFIX: Final = "CREDENTIAL_ENCRYPTION_KEY"

#: 설정 API 계약: key가 없어 비밀값을 쓸 수 없을 때의 problem ``code``와 HTTP 상태.
SECRET_KEY_MISSING: Final = "SECRET_KEY_MISSING"
SECRET_KEY_MISSING_STATUS: Final = 503

_INSTALL_HINT = (
    "kortravelcommon.secrets에는 cryptography가 필요합니다: "
    "pip install 'kor-travel-common[secrets]'"
)
_DEFAULT_KEY_LABEL = "암호화 key"


def credential_key_env_name(prefix: str) -> str:
    """앱 환경 변수 접두에 key 변수 이름을 붙인다(접두 규칙은 `roles_env_name`과 같다).

    예: ``credential_key_env_name("KOR_TRAVEL_WEATHER_")`` →
    ``KOR_TRAVEL_WEATHER_CREDENTIAL_ENCRYPTION_KEY``.
    """
    return env_prefix(prefix) + CREDENTIAL_KEY_ENV_SUFFIX


class SecretCipherError(RuntimeError):
    """이 모듈 오류의 기반. 메시지에는 평문·암호문·key가 없다."""


class SecretKeyMissing(SecretCipherError):
    """key가 설정되지 않았다. 설정 API는 쓰기를 503 ``SECRET_KEY_MISSING``으로 거절한다."""

    code: Final = SECRET_KEY_MISSING
    status: Final = SECRET_KEY_MISSING_STATUS

    def __init__(self, env_name: str | None = None) -> None:
        self.env_name = env_name
        label = env_name or _DEFAULT_KEY_LABEL
        super().__init__(f"{label}가 설정되지 않아 비밀값을 암호화·복호화할 수 없습니다")


class SecretKeyInvalid(SecretCipherError):
    """key 목록이 틀렸다(빈 항목·공백뿐인 항목·Fernet 형식이 아닌 항목)."""

    def __init__(self, env_name: str | None = None, *, position: int | None = None) -> None:
        self.env_name = env_name
        self.position = position
        label = env_name or _DEFAULT_KEY_LABEL
        where = f"의 {position}번째 항목" if position is not None else ""
        super().__init__(
            f"{label}{where}: 올바른 Fernet key가 아닙니다"
            "(쉼표로 구분한 32바이트 URL-safe base64 key 목록이어야 합니다)"
        )


class SecretDecryptError(SecretCipherError):
    """암호문을 어느 key로도 복호화하지 못했다(key 불일치·손상·형식 오류)."""

    def __init__(self) -> None:
        super().__init__("저장된 비밀값을 복호화할 수 없습니다. 암호화 key 목록을 확인하세요")


def _fernet_module() -> Any:
    try:
        from cryptography import fernet
    except ImportError:
        raise ImportError(_INSTALL_HINT) from None
    return fernet


class SecretCipher:
    """Fernet key 목록으로 비밀값을 암호화·복호화한다. 첫 key가 암호화 key다.

    값을 바꾸지 않는다(스레드 간 공유 가능). ``repr``에는 key 개수만 나온다.
    """

    __slots__ = ("_fernet", "_key_count")

    _fernet: MultiFernet
    _key_count: int

    def __init__(self, keys: Sequence[str], *, env_name: str | None = None) -> None:
        """``keys``: Fernet key 문자열 목록(첫 항목이 암호화 key).

        비면 :class:`SecretKeyMissing`, 틀린 항목이 있으면 :class:`SecretKeyInvalid`다.
        """
        if isinstance(keys, str) or not isinstance(keys, Sequence):
            raise TypeError("keys는 key 문자열의 목록이어야 합니다(쉼표 문자열은 from_env)")
        if not keys:
            raise SecretKeyMissing(env_name)
        fernet = _fernet_module()
        built = []
        for position, key in enumerate(keys, start=1):
            instance = _build_fernet(fernet, key)
            if instance is None:
                # except 블록 밖에서 던져 원인 예외(key 일부를 담을 수 있다)를 남기지 않는다.
                raise SecretKeyInvalid(env_name, position=position)
            built.append(instance)
        self._fernet = fernet.MultiFernet(built)
        self._key_count = len(built)

    @overload
    @classmethod
    def from_env(
        cls,
        prefix: str,
        *,
        required: Literal[True],
        environ: Mapping[str, str] | None = None,
    ) -> SecretCipher: ...

    @overload
    @classmethod
    def from_env(
        cls,
        prefix: str,
        *,
        required: bool,
        environ: Mapping[str, str] | None = None,
    ) -> SecretCipher | None: ...

    @classmethod
    def from_env(
        cls,
        prefix: str,
        *,
        required: bool,
        environ: Mapping[str, str] | None = None,
    ) -> SecretCipher | None:
        """``<접두>CREDENTIAL_ENCRYPTION_KEY``를 읽는다(``environ`` 생략 시 ``os.environ``).

        - 변수가 없거나 값 전체가 비었거나 공백뿐이면 key 없음: ``required=False``면 ``None``,
          ``required=True``면 :class:`SecretKeyMissing`.
        - 값은 쉼표로 나누고 항목마다 앞뒤 공백을 뗀다. 빈 항목(``a,,b``·``a,``)이나 Fernet
          형식이 아닌 항목이 있으면 ``required``와 관계없이 :class:`SecretKeyInvalid`.
        """
        env_name = credential_key_env_name(prefix)
        source = os.environ if environ is None else environ
        raw = source.get(env_name)
        if raw is None or not raw.strip():
            if required:
                raise SecretKeyMissing(env_name)
            return None
        keys = [part.strip() for part in raw.split(",")]
        for position, key in enumerate(keys, start=1):
            if not key:
                raise SecretKeyInvalid(env_name, position=position)
        return cls(keys, env_name=env_name)

    @staticmethod
    def generate_key() -> str:
        """새 Fernet key(URL-safe base64 문자열). 운영 key 발급·시험용."""
        key: bytes = _fernet_module().Fernet.generate_key()
        return key.decode("ascii")

    @property
    def key_count(self) -> int:
        """복호화에 쓰는 key 개수(첫 key가 암호화 key)."""
        return self._key_count

    def encrypt(self, plaintext: str) -> str:
        """평문(UTF-8)을 첫 key로 암호화한 Fernet token(ASCII 문자열)."""
        if not isinstance(plaintext, str):
            raise TypeError("평문은 str이어야 합니다")
        data = _utf8(plaintext)
        if data is None:
            raise ValueError("평문을 UTF-8로 인코딩할 수 없습니다(짝 없는 surrogate)")
        token: bytes = self._fernet.encrypt(data)
        return token.decode("ascii")

    def decrypt(self, token: str) -> str:
        """어느 key로든 복호화한다. 실패하면 :class:`SecretDecryptError`."""
        data = self._attempt(self._fernet.decrypt, token)
        text = _from_utf8(data) if data is not None else None
        if text is None:
            raise SecretDecryptError()
        return text

    def rotate(self, token: str) -> str:
        """어느 key로든 복호화한 뒤 첫 key로 다시 암호화한다(원래 생성 시각은 유지).

        이미 첫 key로 암호화된 값도 새 token이 된다. 실패하면 :class:`SecretDecryptError`.
        """
        data = self._attempt(self._fernet.rotate, token)
        if data is None:
            raise SecretDecryptError()
        return data.decode("ascii")

    def _attempt(self, operation: Any, token: str) -> bytes | None:
        if not isinstance(token, str):
            raise TypeError("암호문은 str이어야 합니다")
        invalid_error = _fernet_module().InvalidToken
        try:
            raw = token.encode("ascii")
        except UnicodeError:
            return None
        try:
            result: bytes = operation(raw)
        except (invalid_error, ValueError, TypeError):
            return None
        return result

    def __repr__(self) -> str:
        return f"SecretCipher(keys={self._key_count})"

    def __reduce__(self) -> Any:
        # pickle·copy로 key가 프로세스 밖(캐시·작업 큐)에 실리지 않게 막는다.
        raise TypeError("SecretCipher는 직렬화할 수 없습니다(key 보호)")


def _build_fernet(fernet: Any, key: object) -> Any | None:
    if not isinstance(key, str) or not key or key != key.strip():
        return None
    try:
        return fernet.Fernet(key.encode("ascii"))
    except (UnicodeError, TypeError, ValueError):
        return None


def _utf8(text: str) -> bytes | None:
    try:
        return text.encode("utf-8")
    except UnicodeError:
        return None


def _from_utf8(data: bytes) -> str | None:
    try:
        return data.decode("utf-8")
    except UnicodeError:
        return None


def secret_key_missing_problem(
    detail: str = "암호화 key가 설정되지 않아 비밀값을 저장할 수 없습니다",
) -> ProblemException:
    """503 ``SECRET_KEY_MISSING`` problem 예외(``web.problems.ProblemException``).

    extra ``web``(FastAPI)이 필요하며 호출할 때만 import한다. ``raise
    secret_key_missing_problem()``으로 쓴다. 자기 오류 봉투를 쓰는 앱은
    :data:`SECRET_KEY_MISSING`·:data:`SECRET_KEY_MISSING_STATUS`로 직접 만든다.
    """
    from .web.problems import ProblemException

    return ProblemException(SECRET_KEY_MISSING_STATUS, detail, code=SECRET_KEY_MISSING)
