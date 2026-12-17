# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""설정 구역 응답 계약과 관리자 기준 역할."""

from datetime import UTC, datetime, timedelta, timezone

import pytest

from kortravelcommon.admin_roles import (
    ADMIN,
    OPERATOR,
    VIEWER,
    expand_roles,
    has_role,
    parse_roles,
    parse_roles_header,
    role_labels,
    roles_env_name,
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


def test_redact_secrets_masks_nested_keys_without_mutating():
    payload = {
        "OpenAI_API_Key": "sk-1",
        "label": "x",
        "providers": [{"token": "t", "name": "a"}, ("keep", {"token": ""})],
        "secret": None,
    }
    result = redact_secrets(payload, ["openai_api_key", "TOKEN", "secret"])
    assert result == {
        "OpenAI_API_Key": REDACTED,
        "label": "x",
        "providers": [{"token": REDACTED, "name": "a"}, ("keep", {"token": ""})],
        "secret": None,
    }
    assert payload["OpenAI_API_Key"] == "sk-1"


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
])
def test_auth_event_record_rejects_invalid_values(kwargs):
    values = {
        "id": "e", "at": datetime(2026, 1, 1, tzinfo=UTC), "type": "login", "outcome": "success",
    }
    values.update(kwargs)
    with pytest.raises(ValueError):
        AuthEventRecord(**values)


def test_parse_roles_defaults_to_admin_and_fails_closed_for_empty_or_header():
    assert parse_roles(None) == {ADMIN}
    assert parse_roles("") == frozenset()
    assert parse_roles(" Viewer, operator ,,") == {VIEWER, OPERATOR}
    assert parse_roles_header(None) == frozenset()
    with pytest.raises(ValueError):
        parse_roles("admin;drop")
    with pytest.raises(ValueError):
        parse_roles("cpo", allowed=[VIEWER, OPERATOR, ADMIN])
    assert roles_env_name("KOR_TRAVEL_WEATHER_") == "KOR_TRAVEL_WEATHER_ADMIN_SESSION_ROLES"
    with pytest.raises(ValueError):
        roles_env_name("weather")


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


def test_role_labels_order_and_extra_labels():
    assert role_labels({"cpo", ADMIN, VIEWER}, {"cpo": "개인정보 보호책임자"}) == [
        {"key": VIEWER, "label": "조회자"},
        {"key": ADMIN, "label": "관리자"},
        {"key": "cpo", "label": "개인정보 보호책임자"},
    ]
