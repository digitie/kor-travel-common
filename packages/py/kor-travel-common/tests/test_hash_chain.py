# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""감사 원장 hash 사슬."""

import hashlib
import uuid
from dataclasses import dataclass, replace
from datetime import UTC, datetime

from kortravelcommon.hash_chain import (
    GENESIS_HASH,
    canonical_json,
    compute_content_hash,
    sha256_hex,
    verify_chain,
    verify_window,
)


@dataclass(frozen=True)
class Row:
    id: int
    prev_hash: str
    content_hash: str
    action: str
    at: datetime


def payload(row):
    return {"action": row.action, "at": row.at.isoformat(), "n": None}


def build(actions, anchor=GENESIS_HASH, start=1):
    rows, prev = [], anchor
    for offset, action in enumerate(actions):
        draft = Row(start + offset, prev, "", action, datetime(2026, 12, 17, tzinfo=UTC))
        row = replace(draft, content_hash=compute_content_hash(prev, payload(draft)))
        rows.append(row)
        prev = row.content_hash
    return rows


ACCESSORS = {
    "key": lambda r: r.id,
    "prev_hash": lambda r: r.prev_hash,
    "content_hash": lambda r: r.content_hash,
    "payload": payload,
}


def test_serialization_is_frozen():
    """저장된 사슬과 바이트가 같아야 한다 — 직렬화 규칙 회귀 방지."""
    value = {"b": "한글", "a": [1, None], "u": uuid.UUID(int=1)}
    assert canonical_json(value) == (
        '{"a":[1,null],"b":"한글","u":"00000000-0000-0000-0000-000000000001"}'
    )
    expected = hashlib.sha256(
        (GENESIS_HASH + canonical_json(value)).encode("utf-8")
    ).hexdigest()
    assert compute_content_hash(GENESIS_HASH, value) == expected
    assert GENESIS_HASH == "0" * 64
    assert sha256_hex("x") == hashlib.sha256(b"x").hexdigest()


def test_valid_chain():
    result = verify_chain(build(["a", "b", "c"]), **ACCESSORS)
    assert (result.valid, result.broken_at, result.rows_checked) == (True, None, 3)
    assert verify_chain([], **ACCESSORS).valid


def test_tampered_field_detected():
    rows = build(["a", "b", "c"])
    rows[1] = replace(rows[1], action="B")
    result = verify_chain(rows, **ACCESSORS)
    assert (result.valid, result.broken_at, result.rows_checked) == (False, 2, 2)


def test_deleted_row_detected():
    rows = build(["a", "b", "c"])
    del rows[1]
    assert verify_chain(rows, **ACCESSORS).broken_at == 3


def test_anchor_after_retention():
    full = build(["a", "b", "c", "d"])
    tail = full[2:]
    assert not verify_chain(tail, **ACCESSORS).valid
    assert verify_chain(tail, anchor=full[1].content_hash, **ACCESSORS).valid


def test_window_checks_anchor_and_self_consistency():
    full = build(["a", "b", "c", "d", "e"])
    window = [full[1], full[3]]  # 비연속
    assert verify_window(window, anchor_prev=full[0].content_hash, **ACCESSORS).valid
    assert verify_window(window, anchor_prev=GENESIS_HASH, **ACCESSORS).broken_at == 2
    window[1] = replace(window[1], action="x")
    assert verify_window(window, anchor_prev=full[0].content_hash, **ACCESSORS).broken_at == 4
