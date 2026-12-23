# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-weather@6235b526 src/kortravelweather/repository.py
# Derived-From: _credential_fernet, read_secret_override(InvalidToken 처리),
#   settings.py require_credential_encryption_key
# Modified: 2026-12-18 — 여러 key 회전(MultiFernet)·오류 분류·환경 변수 이름 규칙을 더하고
#   앱 저장소·설정 모델을 걷어냈다.
"""관리 화면에서 쓴 provider 비밀값(API key 등)의 저장 시 암호화(extra ``secrets``).

표준 라이브러리 ``secrets``(난수)와 다른 모듈이다. ``from kortravelcommon import secrets``
뒤 ``secrets.token_urlsafe``는 없다 — 난수는 표준 ``secrets``를 쓴다.

- key 환경 변수: ``<앱 접두>CREDENTIAL_ENCRYPTION_KEY``(:func:`credential_key_env_name`).
  값은 쉼표로 구분한 Fernet key 목록이다. **첫 key로 암호화**하고 **모든 key로 복호화**한다
  (``MultiFernet``). key 교체는 네 단계다(여러 프로세스가 같은 저장소를 읽으므로):
  ① 새 key를 **맨 뒤**에 더해 모든 프로세스에 배포(복호화만) → ② 새 key를 **맨 앞**으로
  옮겨 배포 → ③ 저장한 값을 :meth:`SecretCipher.rotate`로 다시 암호화 → ④ 옛 key 제거.
- 값 출처: 환경 변수를 직접 읽는 앱은 :meth:`SecretCipher.from_env`, 설정 모델(.env를 읽는
  pydantic-settings 등)로 값을 받는 앱은 :meth:`SecretCipher.from_value`를 쓴다. 해석 규칙은 같다.
- key가 없을 때(변수 없음·빈 값·공백뿐): ``required=False``면 ``None``이다. 앱은 이때 비밀값
  **쓰기**를 503 ``SECRET_KEY_MISSING``으로 거절하고, 설정 여부·힌트 같은 **상태**는 저장 시
  남긴 메타데이터로 그대로 응답한다. 암호화된 값이 이미 있는데 key가 없으면 그 값을 건너뛰지
  말고 :class:`SecretKeyMissing`으로 실패한다(env 자격 증명으로 조용히 넘어가지 않는다).
  ``required=True``면 바로 :class:`SecretKeyMissing`이다.
- 저장한 값을 읽지 못할 때(key 없음·복호화 실패)의 **상태** 응답은
  ``settings.SecretStatus.unreadable(error)``다: ``configured=True``에 ``error``
  (:data:`SECRET_KEY_MISSING`·:data:`SECRET_DECRYPT_FAILED`)를 싣고, 값·암호문은 싣지 않는다.
  상태 응답은 500이 아니고, env 자격 증명으로 조용히 넘어가지도 않는다.
- key가 틀렸을 때(빈 항목·공백뿐인 항목·중복·Fernet 형식 아님): ``required``와 관계없이
  :class:`SecretKeyInvalid`다. 잘못된 설정을 "key 없음"으로 조용히 넘기지 않는다.
- 오류 메시지·``repr``·``args``에는 환경 변수 이름과 항목 순번만 싣는다. 평문·암호문·key는
  싣지 않고, 원인 예외도 연결하지 않으며, 오류를 던지기 전에 key 값을 담은 지역 변수를 지운다
  (지역 변수를 수집하는 오류 보고기 대비).
- Fernet에는 연관 데이터가 없다. 저장소 쓰기 권한이 있으면 다른 provider 행의 암호문을 옮겨
  붙일 수 있다 — 이 모듈 범위 밖이며 필요한 앱은 행 키를 평문에 묶어 확인한다.

이 모듈을 import해도 ``cryptography``를 읽지 않는다. key를 만들 때 처음 읽고, 없으면
``kor-travel-common[secrets]`` 설치를 안내하는 ImportError다.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Final, Literal, overload

from .admin_roles import env_prefix

if TYPE_CHECKING:
    from cryptography.fernet import Fernet, MultiFernet

    from .web.problems import ProblemException

__all__ = [
    "CREDENTIAL_KEY_ENV_SUFFIX",
    "SECRET_DECRYPT_FAILED",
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

#: 설정 상태 계약: 저장한 암호문을 지금 key 목록으로 복호화하지 못했을 때의 상태 ``error``
#: (``settings.SecretStatus.unreadable``). key가 아예 없으면 :data:`SECRET_KEY_MISSING`이다.
SECRET_DECRYPT_FAILED: Final = "SECRET_DECRYPT_FAILED"

_INSTALL_HINT = (
    "kortravelcommon.secrets에는 cryptography가 필요합니다: "
    "pip install 'kor-travel-common[secrets]'"
)
_DEFAULT_KEY_LABEL = "암호화 키"
#: Fernet key 문자열 꼴(32바이트 base64, 패딩 포함 44자). Fernet 자체 해석은 알파벳 밖 글자를
#: 버리므로(따옴표·잡음이 붙은 key도 받는다) 먼저 꼴을 엄격히 본다. 표준 base64(`+`·`/`,
#: 예: `openssl rand -base64 32`)로 만든 기존 key도 Fernet이 같은 32바이트로 읽으므로 받는다.
_FERNET_KEY = re.compile(r"[A-Za-z0-9_+/-]{43}=")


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

    def __reduce__(self) -> Any:
        return (type(self), (self.env_name,))


class SecretKeyInvalid(SecretCipherError):
    """key 목록이 틀렸다(빈 항목·공백뿐인 항목·중복·Fernet 형식이 아닌 항목)."""

    def __init__(self, env_name: str | None = None, position: int | None = None) -> None:
        self.env_name = env_name
        self.position = position
        label = env_name or _DEFAULT_KEY_LABEL
        where = f"의 {position}번째 항목" if position is not None else ""
        super().__init__(
            f"{label}{where}: 올바른 Fernet 키가 아니거나 앞 항목과 중복입니다"
            "(쉼표로 구분한 32바이트 URL-safe base64 키 목록이어야 합니다)"
        )

    def __reduce__(self) -> Any:
        return (type(self), (self.env_name, self.position))


class SecretDecryptError(SecretCipherError):
    """암호문을 어느 key로도 복호화하지 못했다(key 불일치·손상·형식 오류)."""

    def __init__(self) -> None:
        super().__init__("저장된 비밀값을 복호화할 수 없습니다. 암호화 키 목록을 확인하세요")

    def __reduce__(self) -> Any:
        return (type(self), ())


def _fernet_available() -> bool:
    try:
        import cryptography.fernet  # noqa: F401
    except ImportError:
        return False
    return True


def _fernet_module() -> Any:
    try:
        from cryptography import fernet
    except ImportError:
        raise ImportError(_INSTALL_HINT) from None
    return fernet


def _invalid_position(keys: Sequence[object]) -> int | None:
    """첫 번째로 틀린 항목의 순번(1부터). 모두 맞으면 None. key 값은 돌려주지 않는다."""
    seen: set[str] = set()
    for position, key in enumerate(keys, start=1):
        if not isinstance(key, str) or _FERNET_KEY.fullmatch(key) is None or key in seen:
            return position
        seen.add(key)
    return None


class SecretCipher:
    """Fernet key 목록으로 비밀값을 암호화·복호화한다. 첫 key가 암호화 key다.

    값을 바꾸지 않는다(스레드 간 공유 가능). ``repr``에는 key 개수만 나오고 직렬화(pickle·copy)는
    거부한다.
    """

    __slots__ = ("_fernet", "_first", "_key_count")

    _fernet: MultiFernet
    _first: Fernet
    _key_count: int

    def __init__(self, keys: Sequence[str], *, env_name: str | None = None) -> None:
        """``keys``: Fernet key 문자열 목록(첫 항목이 암호화 key).

        비면 :class:`SecretKeyMissing`, 틀린 항목이 있으면 :class:`SecretKeyInvalid`다.
        """
        if isinstance(keys, str) or not isinstance(keys, Sequence):
            raise TypeError("keys는 key 문자열의 목록이어야 합니다(쉼표 문자열은 from_value)")
        if not keys:
            raise SecretKeyMissing(env_name)
        if not _fernet_available():
            del keys  # 설치 오류 traceback의 지역 변수에 key가 실리지 않게
            raise ImportError(_INSTALL_HINT)
        fernet = _fernet_module()
        position = _invalid_position(keys)
        if position is not None:
            del keys  # 지역 변수를 수집하는 오류 보고기에 key가 실리지 않게
            raise SecretKeyInvalid(env_name, position)
        # cryptography 51의 Fernet은 표준 base64의 `+`와 `/`를 거절하므로 URL용 글자로 바꾼다.
        built = [fernet.Fernet(key.replace("+", "-").replace("/", "_").encode()) for key in keys]
        self._fernet = fernet.MultiFernet(built)
        self._first = built[0]
        self._key_count = len(built)

    @overload
    @classmethod
    def from_value(
        cls, raw: str | None, *, required: Literal[True], env_name: str | None = None
    ) -> SecretCipher: ...

    @overload
    @classmethod
    def from_value(
        cls, raw: str | None, *, required: bool, env_name: str | None = None
    ) -> SecretCipher | None: ...

    @classmethod
    def from_value(
        cls, raw: str | None, *, required: bool, env_name: str | None = None
    ) -> SecretCipher | None:
        """쉼표로 구분한 key 목록 문자열을 해석한다(설정 모델에서 받은 값).

        - ``None``·빈 값·공백뿐이면 key 없음: ``required=False``면 ``None``,
          ``required=True``면 :class:`SecretKeyMissing`.
        - 항목마다 앞뒤 공백을 뗀다. 빈 항목(``a,,b``·``a,``)·중복·Fernet 형식이 아닌 항목이
          있으면 ``required``와 관계없이 :class:`SecretKeyInvalid`.
        - ``env_name``은 오류 메시지에 쓸 변수 이름이다(예: ``credential_key_env_name(...)``).
        """
        if raw is not None and not isinstance(raw, str):
            raise TypeError("key 목록은 str이어야 합니다(SecretStr은 get_secret_value())")
        if not _fernet_available():
            del raw  # 설치 오류 traceback의 지역 변수에 key가 실리지 않게
            raise ImportError(_INSTALL_HINT)
        if raw is None or not raw.strip():
            if required:
                raise SecretKeyMissing(env_name)
            return None
        keys = [part.strip() for part in raw.split(",")]
        del raw
        position = _invalid_position(keys)
        if position is not None:
            del keys
            raise SecretKeyInvalid(env_name, position)
        return cls(keys, env_name=env_name)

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

        변수 이름은 대소문자를 구분하고 ``.env`` 파일은 읽지 않는다 — 설정 모델로 값을 받는 앱은
        :meth:`from_value`를 쓴다. 해석 규칙은 :meth:`from_value`와 같다.
        """
        env_name = credential_key_env_name(prefix)
        # 값을 이 frame의 지역 변수에 두지 않는다(from_value가 오류 전에 지운다).
        return cls.from_value(_env_value(environ, env_name), required=required, env_name=env_name)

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
            del plaintext
            raise ValueError("평문을 UTF-8로 인코딩할 수 없습니다(짝 없는 surrogate)")
        token: bytes = self._fernet.encrypt(data)
        return token.decode("ascii")

    def decrypt(self, token: str) -> str:
        """어느 key로든 복호화한다. 실패하면 :class:`SecretDecryptError`."""
        data = self._attempt(self._fernet.decrypt, token)
        text = _from_utf8(data) if data is not None else None
        if text is None:
            del data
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

    def uses_first_key(self, token: str) -> bool:
        """첫 key만으로 풀리는가. 거짓이면 옛 key를 지우기 전에 :meth:`rotate`해야 한다.

        어느 key로도 풀리지 않는 값도 거짓이다. 값은 돌려주지 않는다.
        """
        return self._attempt(self._first.decrypt, token) is not None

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
        # 생성 중(slot이 비었을 때) 오류 보고기가 repr을 불러도 실패하지 않게 한다.
        return f"SecretCipher(keys={getattr(self, '_key_count', 0)})"

    def __reduce__(self) -> Any:
        # pickle·copy로 key가 프로세스 밖(캐시·작업 큐)에 실리지 않게 막는다.
        raise TypeError("SecretCipher는 직렬화할 수 없습니다(key 보호)")


def _env_value(environ: Mapping[str, str] | None, name: str) -> str | None:
    return (os.environ if environ is None else environ).get(name)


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
    detail: str = "암호화 키가 설정되지 않아 비밀값을 저장할 수 없습니다",
) -> ProblemException:
    """503 ``SECRET_KEY_MISSING`` problem 예외(``web.problems.ProblemException``).

    extra ``web``(FastAPI)이 필요하며 호출할 때만 import한다. ``raise
    secret_key_missing_problem()``으로 쓴다. 자기 오류 봉투를 쓰는 앱은
    :data:`SECRET_KEY_MISSING`·:data:`SECRET_KEY_MISSING_STATUS`로 직접 만든다.
    """
    from .web.problems import ProblemException

    return ProblemException(SECRET_KEY_MISSING_STATUS, detail, code=SECRET_KEY_MISSING)
