# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""알려진 비밀 값 스크러버 — 환경 이름 판정·변형·구조·repr."""

from __future__ import annotations

import ast
import json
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
