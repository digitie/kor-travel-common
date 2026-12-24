# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""마지막 실행에 부하 기록이 없는 까닭."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("pydantic")

from kortravelcommon.ops.collection_console import _measuring_since, _unmeasured

NOW = datetime(2026, 12, 24, 3, 0, tzinfo=UTC)
SINCE = NOW - timedelta(days=2)


def _run(seconds: float | None, *, ended: timedelta = timedelta(hours=1)) -> dict[str, object]:
    end = (NOW - ended).timestamp()
    return {
        "runId": "r", "startTime": end - (seconds or 0),
        "endTime": None if seconds is None else end,
    }


@pytest.mark.parametrize(("run", "rows", "since", "why"), [
    (_run(4), [], SINCE, "too_short"),
    (_run(29), [], SINCE, "too_short"),
    (_run(30), [], SINCE, "missed"),
    (_run(600), [{"run_id": "older"}], SINCE, "missed"),
    (_run(600), [{"run_id": "r"}], SINCE, None),
    (_run(None), [], SINCE, None),  # 아직 도는 실행
    (None, [], SINCE, None),
    (_run(600, ended=timedelta(seconds=20)), [], SINCE, None),  # 아직 저장하기 전일 수 있다
    (_run(600, ended=timedelta(days=3)), [], SINCE, None),  # 재기 시작하기 전의 실행
    (_run(600), [], None, None),  # 아직 아무것도 재지 않은 앱
])
def test_why_the_last_run_has_no_load(run, rows, since, why) -> None:
    assert _unmeasured(run, rows, since, NOW) == why


def test_measuring_since_is_the_oldest_record() -> None:
    rows = {"a": [{"started_at": NOW}, {"started_at": SINCE}], "b": [{"started_at": NOW}], "c": []}
    assert _measuring_since(rows) == SINCE
    assert _measuring_since({}) is None
