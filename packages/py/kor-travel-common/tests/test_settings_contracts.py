# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""설정 구역 응답 계약과 관리자 기준 역할."""

from datetime import UTC, datetime, timedelta, timezone

import pytest

from kortravelcommon.admin_roles import (
    ADMIN,
    OPERATOR,
    VIEWER,
    actor_header_name,
    expand_roles,
    has_role,
    parse_roles,
    parse_roles_header,
    parse_session_roles,
    role_labels,
    roles_env_name,
    roles_header_name,
)
from kortravelcommon.ops.redaction import redact_value
from kortravelcommon.secrets import (
    SECRET_DECRYPT_FAILED,
    SECRET_KEY_MISSING,
    SecretDecryptError,
    SecretKeyInvalid,
    SecretKeyMissing,
)
from kortravelcommon.settings import (
    REDACTED,
    AuthEventRecord,
    SecretStatus,
    redact_secrets,
    secret_hint,
)

KST = timezone(timedelta(hours=9))


def test_secret_hint_hides_short_or_empty_values():
    assert secret_hint(None) is None
    assert secret_hint("   ") is None
    assert secret_hint("abcdefghijk") is None  # 11자: 4자 노출은 1/3 이상
    assert secret_hint(" abcdefghijkl\n") == "ijkl"
    assert secret_hint("abcdefgh", length=2) == "gh"
    with pytest.raises(ValueError):
        secret_hint("abc", length=0)


def test_secret_status_never_carries_the_value():
    status = SecretStatus.from_value("sk-live-0123456789")
    assert status.to_dict() == {"configured": True, "hint": "6789"}
    assert "sk-live" not in repr(status)
    assert SecretStatus.from_value("").to_dict() == {"configured": False, "hint": None}
    assert SecretStatus(False, "leak").to_dict() == {"configured": False, "hint": None}


def test_unreadable_secret_status_carries_only_the_error_and_stored_hint():
    assert SECRET_DECRYPT_FAILED == "SECRET_DECRYPT_FAILED"
    missing = SecretStatus.unreadable(SECRET_KEY_MISSING)
    assert missing.to_dict() == {"configured": True, "hint": None, "error": "SECRET_KEY_MISSING"}
    failed = SecretStatus.unreadable(SecretDecryptError(), hint="wxyz")
    assert failed.to_dict() == {
        "configured": True, "hint": "wxyz", "error": "SECRET_DECRYPT_FAILED"}
    assert SecretStatus.unreadable(SecretKeyMissing("APP_CREDENTIAL_ENCRYPTION_KEY")).error == (
        SECRET_KEY_MISSING)
    # 힌트 자리에 원문이 잘못 들어오면 값을 싣지 않고 거절한다.
    with pytest.raises(ValueError) as leaked:
        SecretStatus.unreadable(SECRET_DECRYPT_FAILED, hint=" plain-value-0123456789 ")
    assert "plain" not in str(leaked.value)
    with pytest.raises(ValueError):
        SecretStatus.unreadable(SECRET_DECRYPT_FAILED, hint="abcde")
    assert SecretStatus.unreadable(SECRET_DECRYPT_FAILED, hint=" wxyz ").hint == "wxyz"
    assert SecretStatus.unreadable(SECRET_DECRYPT_FAILED, hint="   ").hint is None
    assert SecretStatus.unreadable(SECRET_DECRYPT_FAILED, hint="ef", length=2).hint == "ef"


def test_secret_status_without_error_keeps_the_previous_shape():
    assert "error" not in SecretStatus.from_value("value-0123456789").to_dict()
    assert SecretStatus(True, "6789").error is None


@pytest.mark.parametrize("bad", ["token-material-x", "", SecretKeyInvalid(), RuntimeError()])
def test_unreadable_rejects_unknown_errors_without_echoing_them(bad):
    with pytest.raises(ValueError) as exc:
        SecretStatus.unreadable(bad)
    assert "token-material" not in str(exc.value)
    for length in (0, 9):
        with pytest.raises(ValueError):
            SecretStatus.unreadable(SECRET_KEY_MISSING, length=length)


def test_secret_status_error_requires_a_stored_value():
    with pytest.raises(ValueError):
        SecretStatus(False, None, SECRET_KEY_MISSING)
    with pytest.raises(ValueError) as exc:
        SecretStatus(True, None, "raw-material")  # type: ignore[arg-type]
    assert "raw-material" not in str(exc.value)


def test_redact_secrets_uses_canonical_rules_and_normalized_extra_keys():
    payload = {
        "OpenAI_API_Key": "sk-1",
        "apiKey": "a", "api-key": "b", "X-Api-Key": "c",
        "provider_slot": "slot-value",
        "label": "x",
        "providers": [{"token": "t", "name": "a"}, ("keep", {"token": None})],
        "secret": None,
    }
    result = redact_secrets(payload, ["Provider-Slot"])
    assert REDACTED == "[REDACTED]"
    for key in ("OpenAI_API_Key", "apiKey", "api-key", "X-Api-Key", "provider_slot"):
        assert result[key] == REDACTED, key
    assert result["label"] == "x"
    assert result["providers"] == [{"token": REDACTED, "name": "a"}, ["keep", {"token": None}]]
    assert result["secret"] is None
    assert payload["OpenAI_API_Key"] == "sk-1"
    assert redact_secrets({b"token": "abc"})["b'token'"] == REDACTED
    # 정본 비밀 키 아래의 dict·list·tuple 값은 운영 콘솔 가림과 같이 통째로 가린다.
    containers = {
        "credentials": {"user": "u", "pass": "hunter2"},
        "api_tokens": ["abc123", "def456"],
        "secret": {"k": "v"},
        "session": ("s1",),
    }
    assert redact_secrets(containers) == redact_value(containers) == {
        key: REDACTED for key in containers
    }
    # 명시한 키는 정본 규칙의 계약 허용 키(signature)보다 우선한다.
    assert redact_secrets({"signature": "whsec_abcdef0123456789"}, ["signature"]) == {
        "signature": REDACTED
    }
    assert redact_secrets({"nested": [{"Signature": "s"}]}, ["SIGNATURE"]) == {
        "nested": [{"Signature": REDACTED}]
    }


def test_redact_secrets_rejects_a_single_string_key_set():
    with pytest.raises(TypeError):
        redact_secrets({"token": "abc"}, "token")
    with pytest.raises(TypeError):
        redact_secrets({"token": "abc"}, b"token")


def test_auth_event_record_matches_ui_row():
    record = AuthEventRecord("e1", datetime(2026, 12, 17, 9, 0, tzinfo=KST), "login", "failure",
                             username="ops", reason="잘못된 비밀번호", client="client-a · curl")
    assert record.to_dict() == {
        "id": "e1", "at": "2026-12-17T09:00:00+09:00", "type": "login", "outcome": "failure",
        "username": "ops", "reason": "잘못된 비밀번호", "client": "client-a · curl",
    }
    logout = AuthEventRecord("e2", datetime(2026, 1, 1, tzinfo=UTC), "logout", "success")
    assert logout.to_dict()["at"].endswith("+00:00")


@pytest.mark.parametrize("kwargs", [
    {"at": datetime(2026, 1, 1)},
    {"type": "password_change"},
    {"outcome": "ok"},
    {"id": ""},
    {"id": "  "},
    {"id": 1},
    {"at": "2026-01-01T00:00:00+00:00"},
])
def test_auth_event_record_rejects_invalid_values(kwargs):
    values = {
        "id": "e", "at": datetime(2026, 1, 1, tzinfo=UTC), "type": "login", "outcome": "success",
    }
    values.update(kwargs)
    with pytest.raises(ValueError):
        AuthEventRecord(**values)


def test_session_roles_default_to_admin_and_header_fails_closed():
    assert parse_session_roles(None) == {ADMIN}
    assert parse_session_roles("") == frozenset()
    assert parse_session_roles(" Viewer, operator ,,") == {VIEWER, OPERATOR}
    assert parse_roles_header(None) == frozenset()
    assert parse_roles_header(" , ") == frozenset()
    assert parse_roles(None, default=None) == frozenset()
    with pytest.raises(TypeError):
        parse_roles(None)  # 기본값은 호출자가 반드시 정한다
    for bad in ("admin;drop", "Key_admin", "관리자"):
        with pytest.raises(ValueError):
            parse_roles_header(bad)
    with pytest.raises(ValueError):
        parse_session_roles("cpo", allowed=[VIEWER, OPERATOR, ADMIN])
    assert roles_env_name("KOR_TRAVEL_WEATHER_") == "KOR_TRAVEL_WEATHER_ADMIN_SESSION_ROLES"
    with pytest.raises(ValueError):
        roles_env_name("weather")


def test_header_names_follow_openapi_m8_1():
    assert roles_header_name("KTG") == "X-KTG-Roles"
    assert actor_header_name("Kor-Travel-Map") == "X-Kor-Travel-Map-Actor"
    for bad in ("", "Admin Roles", "-KTG", "KT_G", "X-KTG", "x-ktg", "X"):
        with pytest.raises(ValueError):
            roles_header_name(bad)


def test_role_hierarchy_and_app_specific_roles():
    assert has_role({ADMIN}, VIEWER) and has_role({ADMIN}, OPERATOR)
    assert has_role({OPERATOR}, VIEWER) and not has_role({OPERATOR}, ADMIN)
    assert not has_role({VIEWER}, OPERATOR)
    assert not has_role(set(), VIEWER)
    implies = {"destructive_admin": ADMIN, "source_file_viewer": VIEWER}
    assert has_role({"destructive_admin"}, OPERATOR, implies=implies)
    assert has_role({"destructive_admin"}, "destructive_admin", implies=implies)
    assert not has_role({ADMIN}, "destructive_admin", implies=implies)
    assert expand_roles({"source_file_viewer"}, implies=implies) == {"source_file_viewer", VIEWER}
    with pytest.raises(ValueError):
        has_role({VIEWER}, ADMIN, implies={VIEWER: ADMIN})  # 기준 역할 재매핑 금지
    with pytest.raises(ValueError):
        has_role({"x"}, VIEWER, implies={"x": "Admin"})
    with pytest.raises(ValueError):
        has_role({ADMIN}, "Admin")


def test_role_labels_order_and_extra_labels():
    assert role_labels({"cpo", ADMIN, VIEWER}, {"cpo": "개인정보 보호책임자"}) == [
        {"key": VIEWER, "label": "조회자"},
        {"key": ADMIN, "label": "관리자"},
        {"key": "cpo", "label": "개인정보 보호책임자"},
    ]
