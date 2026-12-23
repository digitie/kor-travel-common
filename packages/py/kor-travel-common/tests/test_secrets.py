# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""provider 비밀값 저장 시 암호화(`kortravelcommon.secrets`) 시험."""

from __future__ import annotations

import logging
import pickle
import traceback

import pytest

pytest.importorskip("cryptography")

from cryptography.fernet import Fernet, MultiFernet  # noqa: E402

from kortravelcommon.secrets import (  # noqa: E402
    CREDENTIAL_KEY_ENV_SUFFIX,
    SECRET_DECRYPT_FAILED,
    SECRET_KEY_MISSING,
    SECRET_KEY_MISSING_STATUS,
    SecretCipher,
    SecretCipherError,
    SecretDecryptError,
    SecretKeyInvalid,
    SecretKeyMissing,
    credential_key_env_name,
    secret_key_missing_problem,
)

PREFIX = "KOR_TRAVEL_TEST_"
ENV = "KOR_TRAVEL_TEST_CREDENTIAL_ENCRYPTION_KEY"
PLAIN = "provider-api-canary-7f3a9c2b1e8d4f60"


def _new() -> str:
    return Fernet.generate_key().decode("ascii")


def _cipher(*keys: str) -> SecretCipher:
    return SecretCipher.from_env(PREFIX, required=True, environ={ENV: ",".join(keys)})


def _leak_texts(exc: BaseException) -> list[str]:
    formatted = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    return [str(exc), repr(exc), repr(exc.args), formatted]


# 환경 변수 이름 ------------------------------------------------------------------
def test_env_name_uses_the_admin_roles_prefix_rule() -> None:
    assert credential_key_env_name("KOR_TRAVEL_WEATHER_") == (
        "KOR_TRAVEL_WEATHER_CREDENTIAL_ENCRYPTION_KEY"
    )
    assert credential_key_env_name(PREFIX) == PREFIX + CREDENTIAL_KEY_ENV_SUFFIX
    for bad in ("kor_travel_", "KOR_TRAVEL", "", "_KOR_", "1KOR_"):
        with pytest.raises(ValueError):
            credential_key_env_name(bad)


# 왕복·회전 -----------------------------------------------------------------------
def test_round_trip_and_fresh_tokens() -> None:
    cipher = _cipher(_new())
    first, second = cipher.encrypt(PLAIN), cipher.encrypt(PLAIN)
    assert first != second and PLAIN not in first
    assert cipher.decrypt(first) == PLAIN == cipher.decrypt(second)
    assert cipher.decrypt(cipher.encrypt("")) == ""
    assert cipher.decrypt(cipher.encrypt("한글 키 🔑")) == "한글 키 🔑"
    assert cipher.key_count == 1


def test_rotation_old_key_decrypts_new_key_encrypts() -> None:
    old, new = _new(), _new()
    stored = _cipher(old).encrypt(PLAIN)
    rotating = _cipher(new, old)
    assert rotating.decrypt(stored) == PLAIN
    fresh = rotating.encrypt(PLAIN)
    assert Fernet(new.encode()).decrypt(fresh.encode()) == PLAIN.encode()
    rotated = rotating.rotate(stored)
    assert Fernet(new.encode()).decrypt(rotated.encode()) == PLAIN.encode()
    assert _cipher(new).decrypt(rotated) == PLAIN  # 옛 key를 빼도 읽힌다
    with pytest.raises(SecretDecryptError):
        _cipher(new).decrypt(stored)  # 회전 전 값은 옛 key가 있어야 한다


def test_order_matches_multifernet_first_key_encrypts() -> None:
    a, b, c = _new(), _new(), _new()
    cipher = _cipher(a, b, c)
    assert cipher.key_count == 3
    sealed = cipher.encrypt(PLAIN)
    Fernet(a.encode()).decrypt(sealed.encode())
    for other in (b, c):
        with pytest.raises(Exception):  # noqa: B017 - cryptography InvalidToken
            Fernet(other.encode()).decrypt(sealed.encode())
    reference = MultiFernet([Fernet(k.encode()) for k in (a, b, c)])
    for key in (a, b, c):
        assert cipher.decrypt(Fernet(key.encode()).encrypt(b"x").decode()) == "x"
        assert reference.decrypt(sealed.encode()) == PLAIN.encode()


def test_uses_first_key_tells_what_still_needs_rotation() -> None:
    old, new = SecretCipher.generate_key(), SecretCipher.generate_key()
    sealed = SecretCipher([old]).encrypt("fake-provider-key-0001")
    both = SecretCipher([new, old])
    assert not both.uses_first_key(sealed) and SecretCipher([old]).uses_first_key(sealed)
    assert both.uses_first_key(both.rotate(sealed))
    # 풀리지 않는 값도 거짓이라 "교체가 끝났다"로 잘못 읽히지 않는다.
    assert not SecretCipher([new]).uses_first_key(sealed) and not both.uses_first_key("broken")


def test_rotate_on_current_key_and_wrong_key() -> None:
    cipher = _cipher(_new())
    sealed = cipher.encrypt(PLAIN)
    assert cipher.decrypt(cipher.rotate(sealed)) == PLAIN
    with pytest.raises(SecretDecryptError):
        _cipher(_new()).rotate(sealed)


@pytest.mark.parametrize(
    "bad", ["", "not-a-token", "gAAAAA", "한글", "gAAAAAB" + "A" * 120, None, b"bytes"]
)
def test_wrong_or_malformed_token_raises_decrypt_error(bad: object) -> None:
    cipher = _cipher(_new())
    if not isinstance(bad, str):
        with pytest.raises(TypeError):
            cipher.decrypt(bad)  # type: ignore[arg-type]
        return
    with pytest.raises(SecretDecryptError) as info:
        cipher.decrypt(bad)
    assert isinstance(info.value, SecretCipherError)


def test_wrong_key_raises_decrypt_error() -> None:
    sealed = _cipher(_new()).encrypt(PLAIN)
    with pytest.raises(SecretDecryptError) as info:
        _cipher(_new()).decrypt(sealed)
    for text in _leak_texts(info.value):
        assert PLAIN not in text and sealed not in text
    assert info.value.__cause__ is None and info.value.__context__ is None


def test_tampered_token_raises_decrypt_error() -> None:
    cipher = _cipher(_new())
    sealed = cipher.encrypt(PLAIN)
    tampered = sealed[:-2] + ("A" if sealed[-2] != "A" else "B") + sealed[-1]
    with pytest.raises(SecretDecryptError):
        cipher.decrypt(tampered)


def test_encrypt_rejects_non_str_and_unencodable_without_leaking() -> None:
    cipher = _cipher(_new())
    with pytest.raises(TypeError):
        cipher.encrypt(b"x")  # type: ignore[arg-type]
    with pytest.raises(ValueError) as info:
        cipher.encrypt(PLAIN + "\ud800")
    for text in _leak_texts(info.value):
        assert PLAIN not in text


# 환경 값 파싱 --------------------------------------------------------------------
@pytest.mark.parametrize("environ", [{}, {ENV: ""}, {ENV: "   "}, {ENV: "\t\n"}])
def test_missing_key(environ: dict[str, str]) -> None:
    assert SecretCipher.from_env(PREFIX, required=False, environ=environ) is None
    with pytest.raises(SecretKeyMissing) as info:
        SecretCipher.from_env(PREFIX, required=True, environ=environ)
    exc = info.value
    assert exc.env_name == ENV and ENV in str(exc)
    assert exc.code == SECRET_KEY_MISSING == "SECRET_KEY_MISSING"
    assert exc.status == SECRET_KEY_MISSING_STATUS == 503
    assert isinstance(exc, SecretCipherError) and isinstance(exc, RuntimeError)


def test_reads_os_environ_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(ENV, raising=False)
    assert SecretCipher.from_env(PREFIX, required=False) is None
    monkeypatch.setenv(ENV, _new())
    cipher = SecretCipher.from_env(PREFIX, required=False)
    assert cipher is not None and cipher.decrypt(cipher.encrypt(PLAIN)) == PLAIN


def test_surrounding_whitespace_per_item_is_ignored() -> None:
    a, b = _new(), _new()
    cipher = SecretCipher.from_env(PREFIX, required=True, environ={ENV: f"  {a} ,\t{b}\n"})
    assert cipher.key_count == 2
    assert Fernet(a.encode()).decrypt(cipher.encrypt(PLAIN).encode()) == PLAIN.encode()


@pytest.mark.parametrize(
    ("template", "position"),
    [
        ("{a},,{b}", 2),
        ("{a},", 2),
        (",{a}", 1),
        ("{a}, ,{b}", 2),
        ("{a},not-a-fernet-key", 2),
        ("{short}", 1),
        ("{a},{a_bad_pad}", 2),
        ("{a},키{a}", 2),
    ],
)
@pytest.mark.parametrize("required", [True, False])
def test_invalid_items_raise_without_echoing_keys(
    template: str, position: int, required: bool
) -> None:
    a, b = _new(), _new()
    value = template.format(a=a, b=b, short=a[:20], a_bad_pad=a.rstrip("=") + "!")
    with pytest.raises(SecretKeyInvalid) as info:
        SecretCipher.from_env(PREFIX, required=required, environ={ENV: value})
    exc = info.value
    assert exc.env_name == ENV and exc.position == position
    assert ENV in str(exc) and f"{position}번째" in str(exc)
    assert exc.__cause__ is None and exc.__context__ is None
    for text in _leak_texts(exc):
        assert a not in text and b not in text and a[:20] not in text


def test_constructor_validates_items() -> None:
    a = _new()
    assert SecretCipher([a]).key_count == 1
    with pytest.raises(SecretKeyMissing):
        SecretCipher([])
    with pytest.raises(SecretKeyInvalid):
        SecretCipher([f" {a}"])
    with pytest.raises(TypeError):
        SecretCipher(a)


def test_generate_key_is_a_fernet_key() -> None:
    generated = SecretCipher.generate_key()
    assert isinstance(generated, str)
    Fernet(generated.encode("ascii"))
    assert SecretCipher([generated]).decrypt(SecretCipher([generated]).encrypt("x")) == "x"


# 누출 ---------------------------------------------------------------------------
def test_repr_and_logging_never_include_material(caplog: pytest.LogCaptureFixture) -> None:
    a, b = _new(), _new()
    cipher = _cipher(a, b)
    sealed = cipher.encrypt(PLAIN)
    assert repr(cipher) == "SecretCipher(keys=2)" == str(cipher)
    logger = logging.getLogger("kortravelcommon.tests.secrets")
    errors: list[BaseException] = []
    for action in (
        lambda: _cipher(_new()).decrypt(sealed),
        lambda: SecretCipher.from_env(PREFIX, required=True, environ={ENV: a + ",x" + b}),
        lambda: SecretCipher.from_env(PREFIX, required=True, environ={}),
    ):
        try:
            action()
        except SecretCipherError as exc:
            errors.append(exc)
            with caplog.at_level(logging.DEBUG, logger=logger.name):
                logger.exception("실패 %r", exc)
                logger.error("cipher=%r err=%s", cipher, exc)
    assert len(errors) == 3
    for material in (PLAIN, sealed, a, b):
        assert material not in caplog.text
    for error in errors:
        for text in _leak_texts(error):
            for material in (PLAIN, sealed, a, b):
                assert material not in text


def test_cipher_is_not_picklable() -> None:
    """slots만 있고 상태 복원 경로가 없어 key가 실수로 직렬화되지 않는다."""
    with pytest.raises((TypeError, pickle.PicklingError, AttributeError)):
        pickle.dumps(_cipher(_new()))


# problem 응답 ---------------------------------------------------------------------
def test_secret_key_missing_problem() -> None:
    pytest.importorskip("fastapi")
    exc = secret_key_missing_problem()
    assert exc.status_code == 503 and exc.code == "SECRET_KEY_MISSING"
    assert exc.retry_after is None
    custom = secret_key_missing_problem("Weather provider key를 저장하려면 암호화 키가 필요합니다")
    assert "Weather" in str(custom.detail)


# 리뷰 후속 ------------------------------------------------------------------------
def test_from_value_matches_from_env_rules() -> None:
    a, b = _new(), _new()
    assert SecretCipher.from_value(None, required=False) is None
    assert SecretCipher.from_value("  ", required=False, env_name=ENV) is None
    with pytest.raises(SecretKeyMissing) as missing:
        SecretCipher.from_value("", required=True, env_name=ENV)
    assert missing.value.env_name == ENV
    cipher = SecretCipher.from_value(f"{a},{b}", required=True, env_name=ENV)
    assert cipher.key_count == 2
    assert _cipher(a).decrypt(cipher.encrypt(PLAIN)) == PLAIN
    with pytest.raises(TypeError):
        SecretCipher.from_value(a.encode(), required=True)  # type: ignore[call-overload]


def test_standard_base64_keys_are_accepted() -> None:
    """`+`·`/` 알파벳(openssl rand -base64 32)으로 만든 기존 key도 같은 key로 읽는다."""
    import base64
    import os as _os

    raw = _os.urandom(32)
    standard = base64.b64encode(raw).decode()
    urlsafe = base64.urlsafe_b64encode(raw).decode()
    sealed = SecretCipher([urlsafe]).encrypt(PLAIN)
    assert SecretCipher.from_value(standard, required=True).decrypt(sealed) == PLAIN


@pytest.mark.parametrize(
    "key",
    [
        "+//+AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxw=",  # openssl rand -base64 32 모양
        "-__-AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxw=",  # 같은 32바이트의 url-safe 모양
    ],
)
@pytest.mark.parametrize(
    ("sealed", "plain"),
    [
        (
            "gAAAAABlU_EAAAAAAAAAAAAAAAAAAAAAAJ-gndoNssKi0oV0NUH9ayzMxWcU3a8zARZzIOEQ6vcQ"
            "gKcaQJyReJWne6m4ErZUPGmvpfAe-lbVY68siTRk74o=",
            "시험용-provider-키",
        ),
        (
            "gAAAAABlU_EAAAAAAAAAAAAAAAAAAAAAAFBegPnI8womqYGWWCN08UKQ-vy7GAYhoIDpAZYmBGN0"
            "7DYEWv0U3KWBA3jvH-g_QQW-xDDn3yZvlVWIYuWUAZU=",
            "test-provider-key-0001",
        ),
    ],
)
def test_value_sealed_by_cryptography_50_is_still_readable(
    key: str, sealed: str, plain: str
) -> None:
    """cryptography 50.0.2의 ``Fernet``이 만든 고정 값. 51의 ``Fernet``은 첫 key를 거절한다.

    실행할 때 만든 값은 같은 버전으로 쓰고 읽으므로 버전 사이의 호환을 보지 못한다.
    key는 시험용이다.
    """
    assert SecretCipher.from_value(key, required=True).decrypt(sealed) == plain


def test_missing_extra_import_error_carries_no_key_locals(monkeypatch: pytest.MonkeyPatch) -> None:
    import traceback as tb

    from kortravelcommon import secrets as module

    a = _new()

    monkeypatch.setattr(module, "_fernet_available", lambda: False)
    def via_value() -> object:
        return SecretCipher.from_value(a, required=True)

    def via_keys() -> object:
        return SecretCipher([a])

    for call in (via_value, via_keys):
        with pytest.raises(ImportError) as info:
            call()
        frames = tb.TracebackException.from_exception(info.value, capture_locals=True)
        for frame in frames.stack:
            if "kortravelcommon" in frame.filename:
                for value in (frame.locals or {}).values():
                    assert a not in value, frame.name


@pytest.mark.parametrize("template", ['"{a}"', "'{a}'", "{a}x", "x{a}", "{a},{a}"])
def test_quoted_noisy_or_duplicate_keys_are_invalid(template: str) -> None:
    a = _new()
    with pytest.raises(SecretKeyInvalid):
        SecretCipher.from_value(template.format(a=a), required=False, env_name=ENV)


def test_tracebacks_with_locals_never_include_key_material() -> None:
    import traceback as tb

    a, b = _new(), _new()
    for environ in ({ENV: f"{a},{b},bad"}, {ENV: f"{a},{a}"}):
        with pytest.raises(SecretKeyInvalid) as info:
            SecretCipher.from_env(PREFIX, required=False, environ=environ)
        frames = tb.TracebackException.from_exception(info.value, capture_locals=True)
        # 라이브러리 frame만 본다. from_env의 environ 인자는 호출자가 넘긴 값이라 제외한다.
        for frame in frames.stack:
            if "kortravelcommon" not in frame.filename or frame.name == "from_env":
                continue
            for value in (frame.locals or {}).values():
                assert a not in value and b not in value, frame.name


@pytest.mark.parametrize(
    "error", [SecretKeyMissing(ENV), SecretKeyMissing(), SecretKeyInvalid(ENV, 2),
              SecretDecryptError()]
)
def test_errors_survive_pickle(error: SecretCipherError) -> None:
    restored = pickle.loads(pickle.dumps(error))
    assert type(restored) is type(error) and str(restored) == str(error)
    assert getattr(restored, "env_name", None) == getattr(error, "env_name", None)
    assert getattr(restored, "position", None) == getattr(error, "position", None)


def test_unreadable_status_after_wrong_key_has_no_material() -> None:
    from kortravelcommon.settings import SecretStatus

    sealed = SecretCipher([SecretCipher.generate_key()]).encrypt("plain-value-0123456789")
    other = SecretCipher([SecretCipher.generate_key()])
    with pytest.raises(SecretDecryptError) as exc:
        other.decrypt(sealed)
    payload = SecretStatus.unreadable(exc.value, hint="6789").to_dict()
    assert payload == {"configured": True, "hint": "6789", "error": SECRET_DECRYPT_FAILED}
    assert sealed not in repr(payload) and "plain-value" not in repr(payload)
