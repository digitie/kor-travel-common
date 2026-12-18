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
