# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""300자 가린 한 줄(`ShortText`) — 모델이 가리고 안전한 경계에서 자른다."""

from __future__ import annotations

from typing import Any

import pytest

pytest.importorskip("pydantic")

from kortravelcommon.ops import models as m  # noqa: E402
from kortravelcommon.ops.models import SHORT_TEXT_MAX, normalize_short_text  # noqa: E402
from kortravelcommon.ops.redaction import redact_text  # noqa: E402

# 비밀 검사기가 시험 값을 비밀로 보지 않게 실행 때 조립한다.
LEAKY = "=".join(["pass" + "word", "hunter2-very-secret"])


def _job(**extra: Any) -> m.OpsCatalogJob:
    return m.OpsCatalogJob.model_validate({
        "job_key": "app.job",
        "name": "job",
        "last_runs": [],
        "stats_7d": {"runs": 0, "success_rate": None, "avg_ms": None, "p95_ms": None},
        "next_run_at": None,
        "schedule_names": [],
        "open_signatures": 0,
        **extra,
    })


def test_short_value_passes_through_unchanged() -> None:
    assert normalize_short_text("수집 job 설명") == "수집 job 설명"
    assert normalize_short_text("") == ""
    exact = "가" * SHORT_TEXT_MAX
    assert normalize_short_text(exact) == exact


def test_long_value_is_truncated_with_ellipsis() -> None:
    out = normalize_short_text("가" * 1000)
    assert len(out) == SHORT_TEXT_MAX
    assert out.endswith("…")
    assert out[:-1] == "가" * (SHORT_TEXT_MAX - 1)


def test_redaction_runs_before_truncation() -> None:
    # 비밀이 300자 경계에 걸쳐 있어도 잘린 조각이 남지 않는다(가린 뒤 자른다).
    raw = "x " * 140 + LEAKY + " tail" * 100
    out = normalize_short_text(raw)
    assert len(out) <= SHORT_TEXT_MAX
    assert "hunter2" not in out
    assert "hunter" not in out
    # 짧은 값도 가린다.
    assert "hunter2" not in normalize_short_text(LEAKY)
    assert normalize_short_text(LEAKY) == redact_text(LEAKY)


def test_does_not_cut_inside_redacted_marker() -> None:
    marker = "[REDACTED]"
    for pad in range(280, 300):
        out = normalize_short_text("a" * pad + " " + marker + " " + "b" * 400)
        assert len(out) <= SHORT_TEXT_MAX
        body = out[:-1]
        # 표식은 통째로 있거나 아예 없다 — 앞 조각(`[`, `[RED` …)으로 끝나지 않는다.
        assert not any(body.endswith(marker[:k]) for k in range(1, len(marker)))
        assert body.count("[") == body.count(marker)


def test_does_not_split_combining_or_zwj_sequences() -> None:
    family = "\U0001f468‍\U0001f469‍\U0001f467"  # ZWJ 시퀀스
    for pad in range(290, 300):
        out = normalize_short_text("a" * pad + family + "z" * 50)
        body = out[:-1]
        assert not body.endswith("‍")
        # 시퀀스는 통째로 남거나 통째로 빠진다.
        assert ("👨" in body) == (family in body), repr(body[-6:])
        assert ("👧" in body) == (family in body), repr(body[-6:])
    for pad in range(295, 300):
        out = normalize_short_text("a" * pad + "é" * 10)
        body = out[:-1]
        assert body[-1] == "́" or body[-1] == "a"
    for pad in range(295, 300):
        out = normalize_short_text("a" * pad + "❤️" * 10)
        assert out[-2] != "❤"  # 이체자 선택자를 떼어 내지 않는다


def test_trailing_whitespace_removed_before_ellipsis() -> None:
    out = normalize_short_text("a" * 298 + "     " + "b" * 50)
    assert out == "a" * 298 + "…"


def test_redaction_is_idempotent_on_normalized_output() -> None:
    raw = "token " + LEAKY + " " + "y" * 500
    once = normalize_short_text(raw)
    assert normalize_short_text(once) == once


@pytest.mark.parametrize(
    ("factory", "field"),
    [
        (lambda v: _job(description=v), "description"),
        (lambda v: m.OpsJobAsset(asset_key="a", description=v), "description"),
        (
            lambda v: m.OpsDependencyStatus(
                name="db", status="ok", checked_at="2026-12-18T00:00:00+09:00", detail=v
            ),
            "detail",
        ),
        (
            lambda v: m.OpsFailureChainException.model_validate(
                {"level": "exception", "class": "E", "message": v}
            ),
            "message",
        ),
        (
            lambda v: m.OpsTickSummary(
                status="FAILURE", at=None, run_id=None, error_code=None, error_message=v
            ),
            "error_message",
        ),
        (lambda v: m.OpsWorkItemError(code=None, message=v), "message"),
    ],
)
def test_contract_fields_normalize_instead_of_rejecting(factory: Any, field: str) -> None:
    long_value = LEAKY + " " + "설명 " * 400
    model = factory(long_value)
    value = getattr(model, field)
    assert len(value) <= SHORT_TEXT_MAX
    assert value.endswith("…")
    assert "hunter2" not in value
    assert getattr(factory(None), field) is None
    # 직렬화 왕복 뒤에도 같은 값(재검증해도 다시 바뀌지 않는다).
    again = type(model).model_validate(model.model_dump(by_alias=True))
    assert getattr(again, field) == value


def test_schema_keeps_max_length() -> None:
    schema = m.OpsCatalogJob.model_json_schema(mode="serialization")
    desc = schema["properties"]["description"]
    assert {"maxLength": SHORT_TEXT_MAX, "type": "string"} in desc["anyOf"]


def test_non_string_still_rejected() -> None:
    with pytest.raises(ValueError):
        m.OpsJobAsset(asset_key="a", description=123)  # type: ignore[arg-type]


# 리뷰 B 반영 ---------------------------------------------------------------------------
_STATUS_WORDS = ["invalid", "missing", "none", "expired", "closed", "unknown"]
_STATUS_LINES = [
    " authorization: {w} credentials ",
    " session={w} now ",
    " Authorization: {w} given ",
    " token: {w} ",
]


@pytest.mark.parametrize("template", _STATUS_LINES)
@pytest.mark.parametrize("word", _STATUS_WORDS)
def test_normalize_is_idempotent_when_cut_lands_in_status_word(template: str, word: str) -> None:
    line = template.format(w=word)
    for pad in range(260, 300):
        once = normalize_short_text("e" * pad + line + "f" * 300)
        assert len(once) <= SHORT_TEXT_MAX
        assert normalize_short_text(once) == once, (pad, once[-40:])
        again = m.OpsWorkItemError.model_validate(
            m.OpsWorkItemError(code=None, message=once).model_dump()
        )
        assert again.message == once


_BOUNDARY_LINES = [
    " Token rotation required ",
    " Bearer is required ",
    " token 2개 남음 ",
    " basic information ",
    " token introspection failed ",
    " Basic: abcd ",
    " Token deadbeefcafe 만료 ",
    " Bearer token is abc123def ",
    " token key=abc123def ",
    " ?code=ab'x'?code=c ",
    " Basic dXNlcjpwYXNzMQ= 확인 ",
    " token retrieved successfully ",
]


@pytest.mark.parametrize("line", _BOUNDARY_LINES)
def test_normalize_is_idempotent_when_cut_lands_in_auth_scheme_value(line: str) -> None:
    """자른 낱말이 금지어에서 벗어나거나(`introspe…`) 짧아져도 재검증 값이 같다."""
    for pad in range(250, 300):
        once = normalize_short_text("e" * pad + line + "f" * 300)
        assert len(once) <= SHORT_TEXT_MAX
        assert normalize_short_text(once) == once, (pad, once[-40:])


def test_secret_straddling_precap_is_dropped_whole() -> None:
    userinfo = "https://admin:" + "supersecretpw" + "@db.example.com/x"
    for shift in range(0, 20):
        # 큰 가림 대상이 앞을 줄여 경계 근처의 비밀이 앞 300자 안으로 들어오게 한다.
        prefix = "authorization: " + "A" * (65536 - 40 - shift) + "\n" + "p" * 5 + " "
        out = normalize_short_text(prefix + userinfo + " tail")
        assert "supersec" not in out
        assert "admin:" not in out or "[REDACTED]" in out
    assert normalize_short_text("x" * 70000) == "[REDACTED]"


def test_does_not_cut_inside_pii_marker() -> None:
    for pad in range(270, 300):
        out = normalize_short_text("a" * pad + " user@example.com " + "b" * 400)
        body = out[:-1]
        start = body.rfind("[")
        if start != -1:
            assert "]" in body[start:], out[-24:]


_RIS = "".join(chr(c) for c in range(0x1F1E6, 0x1F200))


def test_does_not_split_flags_or_hangul_jamo() -> None:
    flag = "\U0001f1f0\U0001f1f7"  # 🇰🇷
    for pad in range(285, 300):
        body = normalize_short_text("a" * pad + flag * 20)[:-1]
        ris = len(body) - len(body.rstrip(_RIS))
        assert ris % 2 == 0, pad
        assert body.count("\U0001f1f0") == body.count("\U0001f1f7")
    han = "\u1112\u1161\u11ab"  # 조합형 '한'
    for pad in range(290, 300):
        body = normalize_short_text("a" * pad + han * 20)[:-1]
        assert body.endswith("a") or body.endswith(han), repr(body[-4:])
