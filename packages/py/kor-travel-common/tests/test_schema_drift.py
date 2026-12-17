# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-transport@2a85eb67 backend/tests/test_schema_drift.py
# Modified: 2026-12-17 — 순수 검사·문장 시험만 옮기고 앱 자체 예외·가림 주입 시험을 더했다.
"""원천 형식 변경을 조용한 None·빈 결과로 넘기지 않는다(2026-12-02 휴게소 필드 개명 사고)."""

from urllib.parse import quote

import pytest

from kortravelcommon.schema_drift import (
    SOURCE_WIDE_DRIFT_PREFIX,
    SourceSchemaDriftError,
    check_schema_drift,
    classified_error_name,
    drift_label,
    is_schema_drift_error,
    is_source_wide_drift_record,
    mentions_schema_drift,
    run_error_message,
    secret_forms,
)

FIELDS = {"route_name": ("routeNm", "roadRouteNm"), "direction": ("directionContent",)}
SECRET = "k/ey+1=="


class KrexSchemaDriftError(Exception):
    pass


def test_missing_key_in_every_row_is_drift_but_empty_value_and_sparse_key_are_not() -> None:
    check_schema_drift("src", "ep", [], FIELDS)
    check_schema_drift("src", "ep", ["not a mapping"], FIELDS)
    check_schema_drift("src", "ep", [{"routeNm": "", "directionContent": None}], FIELDS)
    check_schema_drift(
        "src", "ep", [{"routeNm": "경부선"}, {"roadRouteNm": "x", "directionContent": "상행"}],
        FIELDS,
    )
    with pytest.raises(SourceSchemaDriftError) as caught:
        check_schema_drift(
            "krex",
            "restarea",
            [{"roadRouteNm": "경부선", "roadRouteDrc": "서울-비밀값", "svarCd": 1}],
            FIELDS,
            known=("svarCd",),
        )
    error = caught.value
    assert error.missing == {"direction": ("directionContent",)}
    assert error.unexpected == ("roadRouteDrc",)
    message = str(error)
    assert "direction(directionContent)" in message and "roadRouteDrc" in message
    assert "비밀값" not in message and "경부선" not in message


def test_unexpected_key_list_is_bounded_and_keys_are_trimmed() -> None:
    row = {f"k{index:02d}": 1 for index in range(30)} | {"x" * 500 + "\n": 1}
    with pytest.raises(SourceSchemaDriftError) as caught:
        check_schema_drift("src", "ep", [row], {"name": ("name",)})
    assert len(caught.value.unexpected) == 10
    assert all(len(key) <= 80 and "\n" not in key for key in caught.value.unexpected)


@pytest.mark.parametrize("aliases", ["routeNm", (), (1,)])
def test_rejects_bad_field_declaration(aliases) -> None:
    with pytest.raises(ValueError):
        check_schema_drift("src", "ep", [{"a": 1}], {"route": aliases})


def test_run_error_message_keeps_drift_detail_only_and_masks_every_key_form() -> None:
    encoded = quote(SECRET, safe="")
    error = KrexSchemaDriftError(
        f"restarea missing routeNm raw={SECRET} enc={encoded} "
        "url=https://x/api?serviceKey=other-key&a=1\nnext line"
    )
    assert is_schema_drift_error(error)
    text = run_error_message(error, secrets=(SECRET, None))
    assert text.startswith("KrexSchemaDriftError: restarea missing routeNm")
    assert SECRET not in text and encoded not in text and "other-key" not in text
    assert "\n" not in text
    assert run_error_message(ValueError(f"https://x?serviceKey={SECRET}")) == "ValueError"
    long = SourceSchemaDriftError("s", "e" * 1000, {"a": ("a",)}, ())
    assert len(run_error_message(long)) == 500
    assert len(run_error_message(long, limit=50)) == 50
    coded = ValueError("rows lost conzoneId")
    coded.code = "SCHEMA_DRIFT"  # type: ignore[attr-defined]
    assert is_schema_drift_error(coded) and drift_label(coded) == "ValueError[SCHEMA_DRIFT]"
    assert run_error_message(coded).startswith("ValueError[SCHEMA_DRIFT]: ")
    assert mentions_schema_drift(run_error_message(coded))
    assert not mentions_schema_drift("ValueError: x") and not mentions_schema_drift(None)


def test_own_message_errors_and_custom_sanitizer() -> None:
    class FieldCompletenessDegradedError(RuntimeError):
        pass

    class Sub(FieldCompletenessDegradedError):
        pass

    error = Sub(f"route all_null token={SECRET}")
    assert run_error_message(error) == "Sub"
    text = run_error_message(
        error, own_message_errors=("FieldCompletenessDegradedError",), secrets=(SECRET,),
        sanitize=lambda value: value.replace("route", "ROUTE"),
    )
    assert text == "Sub: ROUTE all_null token=<redacted>"
    with pytest.raises(ValueError):
        run_error_message(error, own_message_errors="FieldCompletenessDegradedError")
    with pytest.raises(ValueError):
        run_error_message(error, limit=0)


def test_secret_forms_cover_encodings_longest_first() -> None:
    forms = secret_forms([SECRET, None, ""])
    assert SECRET in forms and quote(SECRET, safe="") in forms
    assert quote(quote(SECRET, safe=""), safe="") in forms
    assert forms == sorted(forms, key=len, reverse=True)


def test_classification_helpers() -> None:
    class AuthError(Exception):
        pass

    class LibAuthError(AuthError):
        pass

    assert classified_error_name(LibAuthError(), [KeyError, AuthError]) == "AuthError"
    assert classified_error_name(ValueError(), [AuthError]) is None
    assert is_source_wide_drift_record(SOURCE_WIDE_DRIFT_PREFIX + "x")
    assert not is_source_wide_drift_record("KrexSchemaDriftError: x")
    assert not is_source_wide_drift_record(None)
