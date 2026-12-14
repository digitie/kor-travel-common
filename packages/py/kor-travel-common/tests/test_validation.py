# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""검증 오류가 응답으로 나갈 때 입력이나 예외를 반사하지 않는다."""

import json

from fastapi import FastAPI, Request
from pydantic import BaseModel, Field

from kortravelcommon.validation import safe_validation_errors


def test_only_public_fields_and_numeric_limits_survive() -> None:
    error = {
        "type": "string_too_long",
        "loc": ("body", "items", 2, "name"),
        "input": b"private",
        "ctx": {"max_length": 2, "error": ValueError("private")},
        "msg": "private",
        "url": "private",
    }
    assert safe_validation_errors([error]) == [
        {
            "loc": ["body", "items", 2, "name"],
            "type": "string_too_long",
            "msg": "String should have at most 2 characters",
        }
    ]
    assert safe_validation_errors([error], stringify_indices=True)[0]["loc"][2] == "2"
    assert error["input"] == b"private"


def test_custom_errors_and_untrusted_keys_are_not_reflected() -> None:
    errors = [
        {"loc": ["body", "nested", "private"], "type": "extra_forbidden"},
        {"loc": ["query", "data", "private", "[key]"], "type": "int_parsing"},
        {"loc": ["body", "data"], "type": "value_error", "ctx": {"error": ValueError("private")}},
        {"loc": ["body"], "type": "union_tag_invalid", "ctx": {"tag": "private"}},
        {"loc": ["body", b"private"], "type": "bad private", "input": float("nan")},
        {"loc": None, "msg": "private", "type": object()},
    ]
    result = safe_validation_errors(errors)
    assert len(result) == len(errors)
    assert result[0]["loc"] == ["body", "nested"]
    assert result[1]["loc"] == ["query", "data"]
    assert "private" not in json.dumps(result, allow_nan=False)
    assert safe_validation_errors([None, 1]) == []
    assert safe_validation_errors("private") == []


def test_forbidden_field_must_be_explicitly_public() -> None:
    errors = [{"type": "extra_forbidden", "loc": ("body", "feature_id")}]
    assert safe_validation_errors(errors)[0]["loc"] == ["body"]
    public = safe_validation_errors(errors, public_extra_fields=frozenset({"feature_id"}))
    assert public[0]["loc"] == ["body", "feature_id"]


def test_nested_mapping_location_stops_before_the_callers_key() -> None:
    class Record(BaseModel):
        ids: dict[str, int] | None = Field(alias="identifiers")

    app = FastAPI()

    @app.post("/")
    async def submit(records: list[Record]) -> None:
        pass

    request = Request({"type": "http", "route": app.routes[-1]})
    errors = [{"type": "int_parsing", "loc": ("body", 1, "identifiers", "private")}]
    result = safe_validation_errors(errors, request=request)
    assert result[0]["loc"] == ["body", 1, "identifiers"]


def test_public_value_errors_use_only_registered_text_and_keep_field_redaction() -> None:
    error = {
        "type": "app.region",
        "loc": ["body", "options", "private", "[key]"],
        "msg": "private",
        "ctx": {"error": ValueError("private")},
        "input": "private",
    }
    messages = {"app.region": "코드를 확인하세요", "value_error": "다른 안내"}
    result = safe_validation_errors([error], public_value_errors=messages)
    assert result == [
        {"type": "value_error", "loc": ["body", "options"], "msg": "Value error, 코드를 확인하세요"}
    ]
    assert "private" not in json.dumps(result)
    assert safe_validation_errors([error])[0]["type"] == "app.region"
    for bad in ["invalid type", [], None]:
        row = safe_validation_errors([{**error, "type": bad}], public_value_errors=messages)[0]
        assert "다른 안내" not in row["msg"]
        assert "private" not in json.dumps(row)
