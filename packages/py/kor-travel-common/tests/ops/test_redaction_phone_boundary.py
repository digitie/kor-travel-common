# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""전화번호 가림이 UUID·hex 식별자 속 숫자 묶음을 건드리지 않는지 시험한다.

예전 `phone_kr_landline`은 `…d068-5354-4051…`의 `068-5354-4051`을 지역번호 전화로 읽어
Dagster run_id 일부를 `[REDACTED:pii]`로 바꿨다. 패턴 앞뒤에 16진 글자 경계를 둔다
(UUID는 16진 글자와 `-`만 쓰므로 묶음 머리에서만 시작할 수 있고, 어느 묶음 길이로도 맞지 않는다).
"""

from __future__ import annotations

import json
import random
import re
import uuid

import pytest

from kortravelcommon.ops.redaction import load_rules, redact_text, redact_value

PII = load_rules()["pii_replacement"]


def _uuids(count: int, *, seed: int) -> list[str]:
    rng = random.Random(seed)
    return [str(uuid.UUID(int=rng.getrandbits(128), version=4)) for _ in range(count)]


def test_ten_thousand_seeded_uuid4_survive_redaction() -> None:
    for run_id in _uuids(10_000, seed=20261218):
        upper = run_id.upper()
        text = f"run_id={run_id} launched; retry of {upper} ({run_id.replace('-', '')})"
        assert redact_text(text) == text
        payload = json.dumps({"run_id": run_id, "effect": f"launched run {run_id}"})
        assert redact_text(payload) == payload
        value = {"action": "dagster.launch", "effect": {"run_id": run_id, "note": f"run {upper}"}}
        assert redact_value(value) == value


def test_seed_covers_inputs_the_old_patterns_mangled() -> None:
    """같은 seed가 예전 패턴으로는 실제로 깨지던 UUID를 포함한다(시험이 의미 있음을 고정)."""
    landline = re.compile(r"(?<![0-9])0[2-6][0-9]?[ -][0-9]{3,4}[ -][0-9]{4}(?![0-9])")
    mobile = re.compile(r"(?<![0-9])(?:\+82[ -]?|0)1[016789][ -]?[0-9]{3,4}[ -]?[0-9]{4}(?![0-9])")
    hits = [u for u in _uuids(10_000, seed=20261218) if landline.search(u) or mobile.search(u)]
    assert hits
    for run_id in hits:
        assert redact_text(f"run_id={run_id}") == f"run_id={run_id}"


@pytest.mark.parametrize(
    "text",
    [
        "010-1234-5678",
        "01012345678",
        "+82 10 1234 5678",
        "+82-10-1234-5678",
        "02-123-4567",
        "031-1234-5678",
        "064 123 4567",
    ],
)
def test_phone_positives_still_redacted(text: str) -> None:
    for wrapped in (text, f"문의 {text}", f"전화{text}입니다", f"tel:{text}", f"({text})",
                    f"id_{text}", f'{{"phone": "{text}"}}', f"-{text}-", f"Tel{text}", f"HP{text}",
                    f"x{text}", f"{text}x", f"line1\\n{text}", f"a\t{text}"):
        out = redact_text(wrapped)
        assert text not in out and PII in out, wrapped


@pytest.mark.parametrize(
    "text",
    [
        "ab02-123-4567",
        "02-123-4567ef",
        "d068-5354-4051",
        "c010-1234-5678",
        "010-1234-5678a",
        "f01012345678",
        "01012345678e",
        "tel%3A01012345678",
        "010-1234-5678ext12",
        "1+82 10 1234 5678",
        "Phone01012345678",
        "Mobile010-1234-5678",
        "010-1234-5678abc",
    ],
)
def test_digits_glued_to_hex_letters_are_identifiers(text: str) -> None:
    """앞뒤가 16진 글자에 붙은 숫자 묶음은 식별자(hex·UUID 일부)로 보고 남긴다(알려진 비용)."""
    assert redact_text(text) == text
