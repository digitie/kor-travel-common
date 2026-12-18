# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""역할 형식 오류 어휘: Python 튜플과 UI 말단 모듈이 같은 목록임을 서로의 원문으로 고정한다."""

import re
from pathlib import Path

import pytest

from kortravelcommon.admin_roles import ADMIN_ROLES_ISSUES

UI_SOURCE = (
    Path(__file__).resolve().parents[3] / "ui" / "src" / "admin-roles-issues.ts"
)


def test_python_tuple_is_the_closed_vocabulary() -> None:
    assert ADMIN_ROLES_ISSUES == (
        "missing",
        "not-array",
        "invalid-entry",
        "unknown-role",
        "too-many",
    )
    assert len(set(ADMIN_ROLES_ISSUES)) == len(ADMIN_ROLES_ISSUES)


def test_matches_ui_leaf_module() -> None:
    if not UI_SOURCE.is_file():
        pytest.skip("저장소 밖(sdist)에서는 UI 원문이 없다")
    text = UI_SOURCE.read_text(encoding="utf-8")
    match = re.search(r"ADMIN_ROLES_ISSUES\s*=\s*\[([^\]]*)\]\s*as const", text)
    assert match, "UI ADMIN_ROLES_ISSUES 배열을 찾지 못했다"
    assert tuple(re.findall(r'"([^"]+)"', match.group(1))) == ADMIN_ROLES_ISSUES
