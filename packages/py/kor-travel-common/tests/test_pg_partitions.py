# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""일별 파티션 설정 검증(DB 없음). DB 동작은 tests/ops/test_pg_partitions_pg.py."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

pytest.importorskip("sqlalchemy")

from kortravelcommon.pg_partitions import DailyPartitions, set_ddl_timeouts  # noqa: E402

KST = ZoneInfo("Asia/Seoul")


def test_names_and_day_start():
    spec = DailyPartitions("weather_values", "known_at", KST)
    assert spec.partition_name(date(2026, 9, 11)) == "weather_values_20260911"
    assert spec.default_partition == "weather_values_default"
    assert spec.floor_constraint == "weather_values_default_known_at_floor"
    assert spec.day_start(date(2026, 9, 11)) == datetime(2026, 9, 11, tzinfo=KST)
    assert spec.day_start(date(2026, 9, 11)).isoformat() == "2026-09-11T00:00:00+09:00"
    assert spec.day_of("weather_values_20260911") == date(2026, 9, 11)
    assert spec.day_of("weather_values_default") is None
    assert spec.day_of("weather_values_20261399") is None
    assert spec.day_of("other_20260911") is None


@pytest.mark.parametrize(
    ("parent", "column"),
    [
        ("Weather", "known_at"),
        ("w; drop table x", "known_at"),
        ("w", 'known"at'),
        ("w" * 60, "c"),  # 파생 이름이 63자를 넘는다
        ("w", "c" * 60),
    ],
)
def test_rejects_bad_identifiers(parent, column):
    with pytest.raises(ValueError):
        DailyPartitions(parent, column, KST)


def test_rejects_bad_tz():
    with pytest.raises(ValueError):
        DailyPartitions("w", "c", "Asia/Seoul")  # type: ignore[arg-type]


class _Recorder:
    def __init__(self):
        self.sql = []

    def execute(self, statement, *_args):
        self.sql.append(str(statement))


def test_set_ddl_timeouts_validates():
    conn = _Recorder()
    set_ddl_timeouts(conn, lock_timeout_ms=400, statement_timeout="30s")
    assert conn.sql == ["SET LOCAL lock_timeout = '400ms'", "SET LOCAL statement_timeout = '30s'"]
    with pytest.raises(ValueError):
        set_ddl_timeouts(conn, lock_timeout_ms=0)
    with pytest.raises(ValueError):
        set_ddl_timeouts(conn, lock_timeout_ms=1, statement_timeout="1s'; drop")
