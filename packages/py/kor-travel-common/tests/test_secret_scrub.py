# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""알려진 비밀 값 스크러버 — 환경 이름 판정·변형·구조·repr."""

from __future__ import annotations

import ast
import json
import time
from pathlib import Path
from urllib.parse import quote

import pytest

from kortravelcommon import secret_scrub
from kortravelcommon.secret_scrub import (
    REDACTED,
    SecretScrubber,
    is_sensitive_env_name,
    redact_url_password,
    scrub_structure,
    scrub_text,
)

VALUE = "pw-" + "q'x\"y/z w9"
ENV = [
    ("APP_DB_PASSWORD", VALUE),
    ("APP_DB_PASSWORD", "other-" + "value7"),  # 같은 key의 두 번째 원천(.env)
    ("APP_PUBLIC_URL", "https://h.test"),
    ("APP_API_KEY", "abc"),  # 너무 짧다
    ("APP_TOKEN", None),
]


def test_sensitive_names():
    assert is_sensitive_env_name("kt_ops_telegram_bot_token")
    assert is_sensitive_env_name("X_SERVICE_KEY")
    assert not is_sensitive_env_name("APP_REQUIRE_KEY")
    assert is_sensitive_env_name("APP_PLANNER_KEY", ["PLANNER_KEY"])


def test_values_and_variants_are_scrubbed():
    text = " | ".join([
        VALUE,
        VALUE.replace("'", "''"),
        json.dumps(VALUE)[1:-1],
        quote(VALUE, safe=""),
        "other-" + "value7",
        "abc",
    ])
    out = scrub_text(text, ENV)
    assert VALUE not in out and "other-value7" not in out
    assert out.count(REDACTED) == 5
    assert out.endswith("| abc")


def test_mapping_extra_values_replacement_and_url_password():
    first = "s3cr3t" + "-a"
    env = {"A_" + "SECRET": first}
    scrubber = SecretScrubber(env, extra_values=["run-only-v1", "xy"], replacement="(x)")
    url = "postgresql://user" + ":" + "hunter22" + "@db.test/app"
    assert scrubber.text(first + " run-only-v1 xy " + url) == (
        "(x) (x) xy postgresql://user" + ":(x)" + "@db.test/app"
    )
    assert redact_url_password("https://h.test/x") == "https://h.test/x"
    assert "s3cr3t" not in repr(scrubber)


def test_structure_keeps_shape():
    value = {"a": [VALUE, 1, ("x", VALUE)], "b": None}
    assert scrub_structure(value, ENV) == {"a": [REDACTED, 1, ["x", REDACTED]], "b": None}


def test_set_of_tuples_stays_hashable():
    assert scrub_structure({(VALUE, "y")}, ENV) == {(REDACTED, "y")}


def test_longest_secret_wins_and_validation():
    scrubber = SecretScrubber([("A_TOKEN", "abcd"), ("B_TOKEN", "abcdefgh")])
    assert scrubber.text("abcdefgh abcd") == f"{REDACTED} {REDACTED}"
    assert SecretScrubber().text("nothing") == "nothing"
    with pytest.raises(ValueError):
        SecretScrubber(min_length=0)


def test_stdlib_only_for_vendored_copies():
    tree = ast.parse(Path(secret_scrub.__file__).read_text(encoding="utf-8"))
    modules = {
        alias.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    } | {
        (node.module or "").split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
    }
    assert modules <= {"__future__", "json", "re", "collections", "typing", "urllib"}


# URL userinfo 비밀번호 — scheme 앞에 글자가 붙은 꼴(Manager #726 회귀 입력·예전 규칙의 가림 범위).
PW = "planted-url-" + "pw"
C = ":"  # 저장소 secret-scan이 시험 리터럴을 자격 증명 URL로 읽지 않게 나눠 쓴다
URL_PASSWORD_CASES = [
    # (입력, 기대) — 비밀번호 구간만 가리고 scheme·사용자·host·경로·따옴표는 그대로 둔다.
    (f"${{DB_URL:-postgres://u{C}{PW}@h}}", f"${{DB_URL:-postgres://u{C}{REDACTED}@h}}"),
    (f"psql -dpostgresql://u{C}{PW}@h/db", f"psql -dpostgresql://u{C}{REDACTED}@h/db"),
    (f"1postgres://u{C}{PW}@h", f"1postgres://u{C}{REDACTED}@h"),
    (
        f"connection-string-for-primary-db-postgres://u{C}{PW}@h",
        f"connection-string-for-primary-db-postgres://u{C}{REDACTED}@h",
    ),
    (f"redis://{C}{PW}@h:6379/0", f"redis://{C}{REDACTED}@h:6379/0"),
    (f"x-custom+proto.v2://admin{C}{PW}@h/q", f"x-custom+proto.v2://admin{C}{REDACTED}@h/q"),
    (
        f'DSN="postgresql+asyncpg://kt_app{C}{PW}@db:5432/map"',
        f'DSN="postgresql+asyncpg://kt_app{C}{REDACTED}@db:5432/map"',
    ),
    (f"'1postgres://u{C}{PW}@h'", f"'1postgres://u{C}{REDACTED}@h'"),
    (
        f"next=https://x.test/?to=http://u{C}{PW}@h",
        f"next=https://x.test/?to=http://u{C}{REDACTED}@h",
    ),
]
URL_UNCHANGED = [
    "postgres://db.example.test:5432/map",  # 비밀번호 없음
    "postgres://u@h/db",  # 사용자만
    "ssh://git@h/repo",
    "https://h.test/x",
    "ftp://h/path",  # userinfo 없는 scheme://host
    "http://h" + C + "8080/p?u=a@b",  # 포트 뒤 경로·query의 `@`
    "http://h" + C + "8080?x=a@b",
    "file:///etc/x:y@z",
    "mail user@host now",  # 전자우편 꼴
    "a@b:c@d",
]


@pytest.mark.parametrize(("text", "expected"), URL_PASSWORD_CASES)
def test_url_password_glued_scheme(text, expected):
    assert redact_url_password(text) == expected
    assert redact_url_password(expected) == expected  # 다시 가려도 같다
    assert SecretScrubber().text(text) == expected
    assert PW not in str(scrub_structure({"k": [text, (text,)]}, []))


@pytest.mark.parametrize("text", URL_UNCHANGED)
def test_url_without_password_is_unchanged(text):
    assert redact_url_password(text) == text


@pytest.mark.parametrize(
    "text",
    [
        "a" * 65536,
        "a" * 65533 + "://",
        "a://" * 16384,
        "a://u:" * 10922,
        "a://" + ":" * 65532,
        "a://u:" + "@" * 65530,
        "a://u:" + "x" * 65530,
        "a://:" * 13107,
        "+://" * 16384,
        ("a://u" + C + "p@") * 8192,
    ],
)
def test_url_password_rule_is_linear_on_64kib_inputs(text):
    started = time.perf_counter()
    redact_url_password(text)
    assert time.perf_counter() - started < 0.5  # 실측은 ms 단위, CI 편차 여유
