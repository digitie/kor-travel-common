# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""서버끼리의 키. 시험의 값은 모두 가짜다."""

from __future__ import annotations

import hashlib
import traceback

import pytest

from kortravelcommon.callers import (
    Caller,
    external_scopes,
    server_scopes,
)
from kortravelcommon.service_tokens import (
    ServiceKey,
    ServiceTokenRejected,
    ServiceTokenUsage,
    main,
    match_service_token,
    require_usable_service_keys,
    service_key_problems,
)

OLD = "old-0123456789abcdef0123456789abcdef"
NEW = "new-fedcba9876543210fedcba9876543210"


class Secret:
    def __init__(self, value: str) -> None:
        self.value = value

    def get_secret_value(self) -> str:
        return self.value


def reason(keys, presented, scope=None) -> str:
    with pytest.raises(ServiceTokenRejected) as caught:
        match_service_token(keys, presented, scope=scope)
    return caught.value.reason


@pytest.mark.parametrize("make", [
    lambda: ServiceKey("exports", OLD, NEW),
    lambda: ServiceKey("exports", Secret(OLD), Secret(NEW)),
    lambda: ServiceKey("exports", current_sha256=hashlib.sha256(OLD.encode()).hexdigest(),
                       next_sha256=hashlib.sha256(NEW.encode()).hexdigest()),
])
def test_both_keys_open_the_same_door_while_rotating(make):
    key = make()
    old, new = match_service_token([key], [OLD]), match_service_token([key], [NEW])
    assert (old.slot, new.slot) == ("current", "next")
    assert (old.kind, old.name, old.actor, old.scopes) == ("server", "exports", "exports", frozenset())
    assert (new.name, new.actor, new.scopes) == (old.name, old.actor, old.scopes)


def test_rotation_never_has_a_moment_when_the_caller_is_locked_out():
    """받는 쪽 넷, 부르는 쪽 둘의 순서대로 가면 어느 단계에서도 부르는 쪽의 키가 통과한다."""
    steps = [(OLD, None, OLD), (OLD, NEW, OLD), (OLD, NEW, NEW), (NEW, NEW, NEW), (NEW, None, NEW)]
    for current, following, sent in steps:
        assert match_service_token([ServiceKey("exports", current, following)], [sent])
    assert reason([ServiceKey("exports", NEW)], [OLD]) == "invalid"


def test_finished_rotation_counts_as_the_current_key():
    assert match_service_token([ServiceKey("exports", NEW, NEW)], [NEW]).slot == "current"


@pytest.mark.parametrize(("presented", "expected"), [
    ([], "missing"), ([""], "missing"), (["", ""], "missing"), ([OLD, OLD], "duplicate"),
    (["", OLD], "duplicate"), ([OLD, "other"], "duplicate"), ([OLD[:-1]], "invalid"),
    ([OLD + "x"], "invalid"), ([OLD.upper()], "invalid"), ([f"{OLD}, {OLD}"], "invalid"),
    (["\xff" * 40], "invalid"), ([hashlib.sha256(OLD.encode()).hexdigest()], "invalid"),
])
def test_rejections(presented, expected):
    assert reason([ServiceKey("exports", OLD)], presented) == expected


def test_no_key_means_closed():
    for keys in ([], [ServiceKey("exports")], [ServiceKey("exports", "", "")],
                 [ServiceKey("exports", "short")]):
        assert reason(keys, [OLD]) == reason(keys, []) == reason(keys, ["short"]) == "unconfigured"


@pytest.mark.parametrize(("value", "problem"), [
    ("a" * 31, "too_short"), ("x" * 40, "example_value"),
    ("change-me-change-me-change-me-change-me", "example_value"),
    ("your_service_token_here_your_service_token", "example_value"),
    (" " + OLD, "bad_characters"), (OLD + "\n", "bad_characters"), ("가" * 40, "bad_characters"),
])
def test_unusable_values_never_open(value, problem):
    key = ServiceKey("exports", value, NEW)
    assert key.problems == (("current", problem),) and key.configured
    assert reason([key], [value]) in ("invalid", "duplicate")
    assert match_service_token([key], [NEW]).slot == "next"
    with pytest.raises(ValueError) as caught:
        require_usable_service_keys([key])
    assert problem in str(caught.value) and value.strip() not in str(caught.value)


def test_random_values_are_not_mistaken_for_examples():
    import secrets

    for _ in range(300):
        for value in (secrets.token_hex(16), secrets.token_urlsafe(32), secrets.token_hex(32)):
            assert ServiceKey("exports", value).problems == ()


def test_development_accepts_short_values_but_not_ones_a_header_cannot_carry():
    assert match_service_token([ServiceKey("exports", "dev", strict=False)], ["dev"])
    assert ServiceKey("exports", "dev\n", strict=False).problems == (("current", "bad_characters"),)


def test_a_scope_key_opens_only_its_own_scope():
    keys = [ServiceKey("reader", OLD, scopes=["ops:read"]), ServiceKey("canceller", NEW, scopes=["ops:cancel"])]
    assert match_service_token(keys, [OLD], scope="ops:read").name == "reader"
    assert reason(keys, [OLD], scope="ops:cancel") == "scope"
    assert reason(keys, ["wrong"], scope="ops:cancel") == "invalid"
    # 권한 이름의 앞부분이 같아도 다른 권한이다.
    assert reason(keys, [OLD], scope="ops:rea") == reason(keys, [OLD], scope="ops") == "scope"


def test_same_value_under_two_names_is_reported_without_the_value():
    problems = service_key_problems([ServiceKey("a", OLD), ServiceKey("b", NEW, OLD)])
    assert problems == ["b.next: same_as a.current"]
    assert service_key_problems([ServiceKey("a", OLD, OLD), ServiceKey("b")]) == []


def test_values_do_not_appear_in_repr_errors_or_tracebacks():
    key = ServiceKey("exports", OLD, NEW)
    sent = "".join(["wrong-value", "-that-was-sent"])
    hidden = [OLD, NEW, sent, *(hashlib.sha256(value.encode()).hexdigest() for value in (OLD, NEW))]
    shown = [repr(key), str(key), repr(match_service_token([key], [OLD]))]
    try:
        match_service_token([key], [sent])
    except ServiceTokenRejected as exc:
        shown += [repr(exc), str(exc), "".join(traceback.format_exception(exc))]
    assert len(shown) == 6
    for text in shown:
        assert not any(value in text for value in hidden)
    assert not hasattr(key, "__dict__")


def test_usage_counts_by_name_and_slot_only():
    now = [100.0]
    usage = ServiceTokenUsage("app", ["exports"], clock=lambda: now[0])
    key = ServiceKey("exports", OLD, NEW)
    usage.accepted(match_service_token([key], [OLD]))
    now[0] = 200.5
    usage.accepted(match_service_token([key], [NEW]))
    usage.rejected("invalid")
    text = usage.exposition().decode()
    assert 'app_service_token_requests_total{key="exports",slot="current"} 1' in text
    assert 'app_service_token_last_used_timestamp_seconds{key="exports",slot="next"} 200.500' in text
    assert 'app_service_token_rejections_total{reason="invalid"} 1' in text
    assert OLD not in text and NEW not in text
    zero = ServiceTokenUsage("app", ["exports"]).exposition().decode()
    assert 'slot="next"} 0' in zero


def test_command_reports_problems_without_values(capsys):
    env = {"GOOD": OLD, "GOOD_NEXT": NEW, "SAME": OLD, "SHORT": "abc",
           "DIGEST_SHA256": hashlib.sha256(b"other").hexdigest()}
    assert main(["GOOD", "DIGEST_SHA256"], env) == 0
    assert main(["GOOD", "SAME", "SHORT", "EMPTY"], env) == 1
    out = capsys.readouterr().out
    assert "SAME: GOOD와 같은 값" in out and "SHORT: 쓸 수 없음" in out and "EMPTY: 없음" in out
    assert not any(value in out for value in (OLD, NEW, "abc"))


def test_command_checks_every_item_of_a_list(capsys):
    """목록을 값 하나로 보면 짧은 키가 섞여도 "쓸 수 있음"이 된다."""
    env = {"GOOD": f"{OLD}, {NEW},", "MIXED": f"{OLD}x,short-key,{NEW}x", "TWICE": f"{OLD}y,{OLD}y", "BLANK": " , "}
    assert main(["GOOD"], env) == 0
    assert capsys.readouterr().out.splitlines()[:2] == ["GOOD[1]: 쓸 수 있음", "GOOD[2]: 쓸 수 있음"]
    assert main(["MIXED"], env) == 1
    out = capsys.readouterr().out
    assert "MIXED[1]: 쓸 수 있음" in out and "MIXED[2]: 쓸 수 없음" in out and "MIXED[3]: 쓸 수 있음" in out
    assert "short-key" not in out and OLD not in out
    assert main(["TWICE"], env) == 1
    assert "TWICE[2]: TWICE[1]와 같은 값" in capsys.readouterr().out
    assert main(["BLANK"], env) == 0 and "BLANK: 없음" in capsys.readouterr().out


def test_names_can_be_as_long_as_the_principals_apps_already_use():
    assert match_service_token([ServiceKey("p" * 128, OLD)], [OLD]).actor == "p" * 128
    with pytest.raises(ValueError):
        ServiceKey("p" * 129, OLD)


def test_the_two_kinds_of_scope_never_mix():
    """외부 키가 내부 권한을 갖는 호출자는 만들 수조차 없다."""
    for scopes in (["ops:read"], ["public:read", "ops:read"], ["publicx:read"], ["PUBLIC:read"], [], "public:read"):
        with pytest.raises(ValueError):
            external_scopes(scopes)
        with pytest.raises(ValueError):
            Caller("external", "1", frozenset(scopes), "external:1")
    with pytest.raises(ValueError):
        server_scopes(["public:read"])
    with pytest.raises(ValueError):
        ServiceKey("exports", OLD, scopes=["public:read"])
    with pytest.raises(ValueError):
        ServiceKey("exports", OLD, actor="external:1")
    with pytest.raises(ValueError):
        Caller("external", "1", frozenset({"public:read"}), "service:pinvi")
    with pytest.raises(ValueError):
        Caller("server", "a", frozenset(), "external:a")
