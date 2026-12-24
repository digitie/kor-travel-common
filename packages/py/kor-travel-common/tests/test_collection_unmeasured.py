# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""마지막 실행에 부하 기록이 없는 까닭."""

from __future__ import annotations

import time
from datetime import datetime, timedelta

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("pydantic")

from kortravelcommon.ops.collection_console import _unmeasured
from kortravelcommon.ops.models import KST

AT = datetime(2026, 12, 24, 12, 0, tzinfo=KST)
NOW = AT.replace(tzinfo=None)
"""화면이 쓰는 지금. 시간대를 뗀 한국 시각이다."""
SINCE = AT - timedelta(days=2)


@pytest.fixture(autouse=True, params=["UTC", "Asia/Seoul"])
def _process_zone(request, monkeypatch):
    """컨테이너는 보통 UTC로 돈다. 프로세스의 시간대가 답을 바꾸면 안 된다."""
    if not hasattr(time, "tzset"):
        pytest.skip("이 운영체제에서는 프로세스의 시간대를 바꿀 수 없다")
    monkeypatch.setenv("TZ", request.param)
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def _run(seconds: float | None, *, ended: timedelta = timedelta(hours=1)) -> dict[str, object]:
    end = (AT - ended).timestamp()
    return {
        "runId": "r", "status": "SUCCESS", "startTime": end - (seconds or 0),
        "endTime": None if seconds is None else end,
    }


@pytest.mark.parametrize(("run", "rows", "since", "why"), [
    (_run(4), [], SINCE, "too_short"),
    (_run(29), [], SINCE, "too_short"),
    (_run(30), [], SINCE, "missed"),
    (_run(600), [{"run_id": "older"}], SINCE, "missed"),
    (_run(600), [{"run_id": "r"}], SINCE, None),
    (_run(600) | {"status": "CANCELED"}, [], SINCE, None),  # 단계가 뜨기 전에 끝났을 수 있다
    (_run(4) | {"status": "FAILURE"}, [], SINCE, "too_short"),
    (_run(None), [], SINCE, None),  # 아직 도는 실행
    (None, [], SINCE, None),
    (_run(600, ended=timedelta(seconds=20)), [], SINCE, None),  # 아직 저장하기 전일 수 있다
    (_run(600, ended=timedelta(days=3)), [], SINCE, None),  # 재기 시작하기 전의 실행
    (_run(600), [], None, None),  # 아직 아무것도 재지 않은 앱
])
def test_why_the_last_run_has_no_load(run, rows, since, why) -> None:
    assert _unmeasured(run, rows, since, NOW) == why
