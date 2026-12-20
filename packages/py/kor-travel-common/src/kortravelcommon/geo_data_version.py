# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Geo 데이터 토큰의 발행 형식과 비교 계약. 지문 생성과 변경 대응은 앱이 맡는다."""

import re
from typing import Literal

DATA_TOKEN_PATTERN = r"^dd1-[0-9a-f]{32}$"


def compare_data_tokens(
    expected: object, observed: object
) -> Literal["missing", "invalid", "match", "mismatch"]:
    """None만 누락으로 본다. 형식 오류와 누락이 겹치면 형식 오류를 먼저 알린다."""
    for token in (expected, observed):
        if token is not None and (
            not isinstance(token, str) or not re.fullmatch(DATA_TOKEN_PATTERN, token)
        ):
            return "invalid"
    if expected is None or observed is None:
        return "missing"
    return "match" if expected == observed else "mismatch"
