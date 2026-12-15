# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""장소 영업시간 저장 형식과 현지 날짜·시각 경계 회귀 시험."""

import json
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

from kortravelcommon.opening_hours import (
    FeatureOpeningHours,
    OpeningHours,
    OpeningPeriod,
    OpeningTime,
    SpecialOpeningDay,
    decode_hours,
    encode_hours,
    evaluate_hours,
    from_day_groups,
    today_summary,
    weekly_rows,
)

_FRI = date(2026, 6, 5)
_SAT = date(2026, 6, 6)
_SUN = date(2026, 6, 7)
_SEOUL = ZoneInfo("Asia/Seoul")


def at(day, hour=0, minute=0):
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=_SEOUL)


def period(day, start, end_day, end):
    return OpeningPeriod(
        open=OpeningTime(day=day, time=start),
        close=OpeningTime(day=end_day, time=end),
    )


def test_map_round_trip_preserves_snapshot_text_and_interval_order():
    raw = {
        "timezone": "Asia/Seoul",
        "open_now": False,
        "weekday_text": [" 금요일 20시~익일 2시  ", "일요일은 전화 문의\n"],
        "periods": [
            {"open": {"day": 5, "time": "2000"}, "close": {"day": 6, "time": "0200"}},
            {"open": {"day": 1, "time": "0930"}, "close": {"day": 1, "time": "1200"}},
        ],
        "special_days": [
            {"date": "2026-06-07", "periods": None, "is_closed": True, "exceptional_hours": True}
        ],
    }
    hours = decode_hours(raw)
    assert type(hours) is FeatureOpeningHours
    assert hours.periods[0].duration_minutes == 360
    assert evaluate_hours(hours, at(_FRI, 21)) == "open"
    assert json.loads(json.dumps(encode_hours(hours))) == raw
    assert set(FeatureOpeningHours.model_json_schema()["properties"]) == raw.keys()


def test_no_interpretation_of_original_or_snapshot_and_no_default_closure():
    hours = OpeningHours(source_text="   24시간 영업\n월·수 휴무? ", open_now=True)
    stored = encode_hours(hours)
    assert stored["source_text"] == hours.source_text
    assert decode_hours(stored) == hours
    assert evaluate_hours(hours, at(_FRI)) == "unknown"
    assert weekly_rows(hours)[0]["text"] == "정보 없음"
    assert evaluate_hours(FeatureOpeningHours(), at(_SAT)) == "unknown"


@pytest.mark.parametrize("day", [True, False, 1.0, "1", -1, 7])
def test_invalid_weekdays(day):
    with pytest.raises(ValidationError):
        OpeningTime(day=day, time="0900")


@pytest.mark.parametrize("time", ["900", "9:00", "2400", "0000\n", "１２３０", "1760", 900])
def test_strict_map_clock(time):
    with pytest.raises(ValidationError):
        OpeningTime(day=0, time=time)


@pytest.mark.parametrize(
    "value",
    [
        {"timezone": "../UTC"},
        {"timezone": "Invalid/Zone"},
        {"open_now": "true"},
        {"partial": 1},
        {"status": "open"},
        {"periods": [{"open": {"day": 5, "time": "0000"}}]},
        {"periods": [{"open": {"day": 0, "time": "0001"}}]},
        {"special_days": [{"date": "2026-02-30", "is_closed": True}]},
        {"special_days": [{"date": 0, "is_closed": True}]},
        {"special_days": [{"date": "2026-06-05"}]},
        {"special_days": [{"date": _FRI, "is_closed": True}] * 2},
        {"special_days": [{"date": _FRI, "periods": [period(4, "0900", 4, "1400")]}]},
        {"special_days": [{"date": _FRI, "periods": [period(5, "0900", 5, "1400")] * 2}]},
        {"special_days": [{"date": _SUN, "periods": [{"open": {"day": 0, "time": "0000"}}]}]},
        {
            "special_days": [
                {"date": _FRI, "is_closed": True, "periods": [period(5, "0900", 5, "1400")]}
            ]
        },
        {"periods": [period(6, "2100", 0, "0110"), period(0, "0100", 0, "0900")]},
        {"periods": [period(2, "0900", 2, "1400"), {"open": {"day": 0, "time": "0000"}}]},
        {"periods": [period(2, "0900", 2, "1400")], "day_groups": {}},
    ],
)
def test_invalid_and_ambiguous_storage(value):
    with pytest.raises(ValidationError):
        decode_hours(value)


def test_revalidate_at_write_and_reject_same_day_nonpositive_ranges():
    for end in ("0900", "0800"):
        with pytest.raises(ValidationError):
            period(4, "0900", 4, end)
    hours = FeatureOpeningHours(periods=[period(1, "0900", 1, "1400")])
    hours.periods[0].open.time = "2500"
    with pytest.raises(ValidationError):
        encode_hours(hours)


@pytest.mark.parametrize(
    ("end", "saturday", "carry"),
    [
        ("0200", "휴무", "02:00"),
        ("0559", "휴무", "05:59"),
        ("0600", "00:00~06:00", None),
        ("0601", "00:00~06:01", None),
    ],
)
def test_cutoff_changes_display_only(end, saturday, carry):
    hours = FeatureOpeningHours(periods=[period(5, "2000", 6, end)])
    rows = weekly_rows(hours)
    assert [r["day"] for r in rows] == [1, 2, 3, 4, 5, 6, 0]
    assert rows[4]["text"] == f"20:00~익일 {end[:2]}:{end[2:]}"
    assert rows[5] == {"day": 6, "label": "토요일", "text": saturday}
    assert today_summary(hours, at(_SAT, 1).astimezone(UTC)) == {
        "date": "2026-06-06",
        "status": "open",
        "text": saturday,
        "carry_until": carry,
    }
    closing = at(_SAT, int(end[:2]), int(end[2:]))
    assert evaluate_hours(hours, at(_FRI, 20)) == "open"
    assert evaluate_hours(hours, closing - timedelta(seconds=1)) == "open"
    assert evaluate_hours(hours, closing) == "closed"


def test_same_day_early_start_and_split_shifts_are_not_carry():
    hours = FeatureOpeningHours(
        periods=[
            period(5, "2000", 6, "0200"),
            period(6, "1300", 6, "1800"),
            period(6, "0200", 6, "1130"),
            period(6, "2100", 0, "0200"),
        ]
    )
    assert weekly_rows(hours)[5]["text"] == "02:00~11:30 · 13:00~18:00 · 21:00~익일 02:00"
    assert evaluate_hours(hours, at(_SAT, 12)) == "closed"
    assert weekly_rows(hours)[6]["text"] == "휴무"
    assert evaluate_hours(hours, at(_SUN, 1)) == "open"


def test_partial_schedule_only_confirms_known_intervals_and_explicit_exceptions():
    hours = OpeningHours(
        periods=[period(5, "1300", 5, "1400")],
        partial=True,
        special_days=[SpecialOpeningDay(date=_SAT, is_closed=True)],
    )
    assert evaluate_hours(hours, at(_FRI, 13)) == "open"
    assert evaluate_hours(hours, at(_FRI, 15)) == "unknown"
    assert weekly_rows(hours)[5]["text"] == "정보 없음"
    assert evaluate_hours(hours, at(_SAT)) == "closed"
    assert today_summary(hours, at(_SAT))["text"] == "휴무"


def test_closed_exception_overrides_incoming_and_outgoing_overnight():
    hours = FeatureOpeningHours(
        periods=[period(5, "2000", 6, "0200"), period(6, "2000", 0, "0600")],
        special_days=[SpecialOpeningDay(date=_SAT, is_closed=True)],
    )
    assert today_summary(hours, at(_FRI))["text"] == "20:00~24:00"
    assert evaluate_hours(hours, at(_SAT, 1)) == "closed"
    assert evaluate_hours(hours, at(_SUN, 1)) == "closed"


def test_replacement_special_overnight_and_explicit_next_day_override():
    special = SpecialOpeningDay(date=_FRI, periods=[period(5, "2200", 6, "0200")])
    hours = FeatureOpeningHours(periods=[period(5, "0900", 5, "1700")], special_days=[special])
    assert evaluate_hours(hours, at(_FRI, 10)) == "closed"
    assert evaluate_hours(hours, at(_SAT, 1)) == "open"
    hours.special_days.append(SpecialOpeningDay(date=_SAT, periods=[period(6, "1000", 6, "1300")]))
    assert evaluate_hours(hours, at(_SAT, 1)) == "closed"
    assert evaluate_hours(hours, at(_SAT, 10)) == "open"


def test_always_open_and_local_exception_do_not_rewrite_weekly_rows():
    hours = FeatureOpeningHours(
        periods=[OpeningPeriod(open=OpeningTime(day=0, time="0000"))],
        special_days=[SpecialOpeningDay(date=_SAT, is_closed=True)],
    )
    assert all(row["text"] == "24시간" for row in weekly_rows(hours))
    assert evaluate_hours(hours, at(_SAT)) == "closed"
    assert evaluate_hours(hours, at(_SUN)) == "open"


def test_aware_instant_required_and_dst_fold_uses_wall_clock():
    hours = FeatureOpeningHours(timezone="America/New_York", periods=[period(0, "0100", 0, "0200")])
    with pytest.raises(ValueError, match="시간대"):
        evaluate_hours(hours, datetime(2026, 11, 1, 1, 30))
    for hour in (5, 6):
        assert evaluate_hours(hours, datetime(2026, 11, 1, hour, 30, tzinfo=UTC)) == "open"


def test_measured_groups_use_explicit_local_dates_and_preserve_raw_text():
    hours = from_day_groups(
        weekday_open=" 9:00 ",
        weekday_close="1730",
        saturday_open="08:00",
        saturday_close="12:00",
        holiday_open="1100",
        holiday_close="24:00",
        source_text="일요일 문의",
    )
    stored = encode_hours(hours)
    assert stored["day_groups"]["weekday_open"] == " 9:00 "
    assert decode_hours(stored) == hours
    assert weekly_rows(hours)[6]["text"] == "정보 없음"
    assert evaluate_hours(hours, at(_FRI, 11)) == "unknown"
    assert evaluate_hours(hours, at(_FRI, 11), date_classes={_FRI: "weekday"}) == "open"
    assert evaluate_hours(hours, at(_SUN, 12), date_classes={_SUN: "sunday"}) == "unknown"
    assert evaluate_hours(hours, at(_SAT, 17), date_classes={_SAT: "saturday"}) == "closed"
    assert evaluate_hours(hours, at(_SAT, 17), date_classes={_SAT: "holiday"}) == "open"
    assert today_summary(hours, at(_SAT), date_classes={_SAT: "holiday"})["text"] == "11:00~24:00"


def test_day_groups_carry_needs_previous_date_class_and_never_sets_sunday():
    hours = from_day_groups(saturday_open="2000", saturday_close="0200")
    assert evaluate_hours(hours, at(_SUN, 1)) == "unknown"
    classes = {_SAT: "saturday"}
    assert evaluate_hours(hours, at(_SUN, 1), date_classes=classes) == "open"
    assert evaluate_hours(hours, at(_SUN, 2), date_classes=classes) == "unknown"


@pytest.mark.parametrize(
    ("start", "end"),
    [("00:00", "00:00"), ("24:00", "09:00"), ("24:10", "10:45"), ("09:00", None), (None, "1200")],
)
def test_missing_or_invalid_measured_pair_stays_unknown(start, end):
    hours = from_day_groups(weekday_open=start, weekday_close=end)
    assert evaluate_hours(hours, at(_FRI, 11), date_classes={_FRI: "weekday"}) == "unknown"
    assert encode_hours(hours)["day_groups"]["weekday_close"] == end


def test_missing_class_does_not_rule_out_a_known_overnight_period():
    hours = from_day_groups(
        weekday_open="2000", weekday_close="0200", saturday_open="0900", saturday_close="1800"
    )
    today = {_SAT: "saturday"}
    assert evaluate_hours(hours, at(_SAT, 1), date_classes=today) == "unknown"
    assert evaluate_hours(hours, at(_SAT, 2), date_classes=today) == "closed"
    assert evaluate_hours(hours, at(_SAT, 1), date_classes={**today, _FRI: "weekday"}) == "open"


def test_multiple_day_run_and_week_wrap_do_not_create_a_new_start_at_midnight():
    hours = FeatureOpeningHours(periods=[period(5, "2000", 0, "0200")])
    rows = weekly_rows(hours)
    assert rows[4]["text"] == "20:00~24:00"
    assert rows[5]["text"] == "00:00~익일 02:00"
    assert rows[6]["text"] == "휴무"
    assert evaluate_hours(hours, at(_SUN, 1)) == "open"
    assert evaluate_hours(hours, at(_SUN, 2)) == "closed"


@pytest.mark.parametrize("closing", [None, "25:00", ""])
@pytest.mark.parametrize("classified", [False, True])
def test_unknown_previous_close_does_not_imply_closed_before_today_opens(closing, classified):
    hours = from_day_groups(
        weekday_open="2000", weekday_close=closing, saturday_open="0900", saturday_close="1800"
    )
    classes = {_SAT: "saturday"}
    if classified:
        classes[_FRI] = "weekday"
    assert evaluate_hours(hours, at(_SAT, 1), date_classes=classes) == "unknown"
    assert evaluate_hours(hours, at(_SAT, 9), date_classes=classes) == "open"
