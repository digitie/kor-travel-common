// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, it } from "vitest";
import { readWeek, writeWeek, type HoursValue, type WeeklySchedule } from "../src/weekly-schedule.js";

function period(day: number, start: string, last: number, end: string) {
  return { open: { day, time: start }, close: { day: last, time: end } };
}

function setHours(week: WeeklySchedule, day: number, ...times: [string, string][]) {
  const row = week.find((entry) => entry.day === day)!;
  row.mode = "hours";
  row.slots = times.map(([start, end]) => ({ start, end }));
}

it("새 표는 월요일부터 시작하며 빈 표는 부분 여부와 무관하게 값이 없다", () => {
  const week = readWeek(null)!;
  expect(week.map((row) => row.day)).toEqual([1, 2, 3, 4, 5, 6, 0]);
  expect(week.every(({ mode, slots }) => mode === "off" && !slots.length)).toBe(true);
  expect(writeWeek(week, null, false)).toEqual({ value: null, error: null });
  expect(writeWeek(week, { timezone: "UTC", open_now: true }, true)).toEqual({ value: null, error: null });
  expect(writeWeek(week, { source_text: "  ", weekday_text: [""] }, false).value).toBeNull();
  setHours(week, 1, ["08:30", "12:00"]);
  expect(writeWeek(week, null, true)).toEqual({
    value: { timezone: "Asia/Seoul", partial: true, periods: [period(1, "0830", 1, "1200")] },
    error: null,
  });
});

it("여러 구간과 자정을 넘긴 영업을 시작 요일에 두고 원본을 변경하지 않는다", () => {
  const base: HoursValue = {
    partial: true, open_now: false, timezone: "America/New_York", day_groups: null,
    weekday_text: ["월~수 영업"], source_text: "  원문 그대로\n",
    periods: [period(1, "1400", 1, "1800"), period(1, "0900", 1, "1300"), period(6, "2300", 0, "0215")],
    special_days: [
      { date: "2026-06-07", is_closed: true, exceptional_hours: false, periods: null },
      { date: "2026-06-05", periods: [period(5, "1800", 6, "0130")] },
    ],
  };
  const original = structuredClone(base);
  const week = readWeek(base)!;
  expect(week[0]?.slots).toEqual([{ start: "09:00", end: "13:00" }, { start: "14:00", end: "18:00" }]);
  expect(week[5]).toEqual({ day: 6, mode: "hours", slots: [{ start: "23:00", end: "02:15" }] });
  expect(week[6]?.mode).toBe("off");
  setHours(week, 1, ["10:00", "13:00"], ["14:00", "00:00"]);
  const result = writeWeek(week, base, false);
  expect(result).toEqual({
    error: null,
    value: { ...base, partial: false, periods: [
      period(1, "1000", 1, "1300"), period(1, "1400", 2, "0000"), period(6, "2300", 0, "0215"),
    ] },
  });
  expect(readWeek(result.value)).toEqual(week);
  expect(base).toEqual(original);
});

it("주간 시간을 모두 지워도 원문과 예외일은 각각 남는다", () => {
  for (const base of [
    { source_text: "전화 문의" }, { weekday_text: ["미정"] },
    { special_days: [{ date: "2024-02-29", periods: [period(4, "1200", 6, "0200")] }] },
  ]) {
    const result = writeWeek(readWeek(null)!, { ...base, periods: [period(1, "0900", 1, "1500")] }, true);
    expect(result).toEqual({ error: null, value: { ...base, periods: [], timezone: "Asia/Seoul", partial: true } });
  }
});

it("일요일 00시 종료 생략은 연중무휴이며 하루만 빼면 나머지는 각각 익일 자정에 닫는다", () => {
  const week = readWeek({ periods: [{ open: { day: 0, time: "0000" } }] })!;
  expect(week.every(({ mode }) => mode === "all")).toBe(true);
  expect(writeWeek(week, null, false).value?.periods).toEqual([{ open: { day: 0, time: "0000" }, close: null }]);
  week[0]!.mode = "off";
  const { value } = writeWeek(week, null, false);
  expect(value?.periods).toHaveLength(6);
  expect(value?.periods).toContainEqual(period(6, "0000", 0, "0000"));
  expect(readWeek(value)).toEqual(week);
});

it("정오부터 정확히 24시간인 기존 영업을 임의로 둘로 나누지 않는다", () => {
  const base = { periods: [period(0, "1200", 1, "1200")] };
  const week = readWeek(base)!;
  expect(week[6]?.slots).toEqual([{ start: "12:00", end: "12:00" }]);
  expect(writeWeek(week, base, true).value?.periods).toEqual(base.periods);
  expect(writeWeek(week, null, true).error).toBeTruthy();
});

it("어느 요일이든 다음 날 첫 구간에 닿을 수 있으나 1분이라도 겹치면 거절한다", () => {
  for (let day = 0; day < 7; day++) {
    const week = readWeek(null)!;
    const next = (day + 1) % 7;
    setHours(week, day, ["21:00", "02:00"]);
    setHours(week, next, ["02:00", "11:00"]);
    expect(writeWeek(week, null, false).error).toBeNull();
    setHours(week, next, ["01:59", "11:00"]);
    expect(writeWeek(week, null, true)).toEqual({ value: null, error: expect.stringContaining("겹") });
    week.find((row) => row.day === next)!.mode = "all";
    expect(writeWeek(week, null, false).error).toContain("겹");
  }
});

it("같은 날의 순서가 바뀐 분할 영업도 겹침을 검사하고 인접한 구간은 허용한다", () => {
  const week = readWeek(null)!;
  setHours(week, 3, ["13:00", "16:00"], ["09:00", "13:01"]);
  expect(writeWeek(week, null, false).error).toContain("겹");
  setHours(week, 3, ["13:00", "16:00"], ["09:00", "13:00"]);
  expect(writeWeek(week, null, false).error).toBeNull();
});

it("요일 누락과 중복, 잘못된 시각, 비어 있는 시간 모드를 거절한다", () => {
  const week = readWeek(null)!;
  expect(writeWeek(week.slice(1), null, false).error).toBeTruthy();
  expect(writeWeek([...week.slice(0, 6), week[0]!], null, false).error).toBeTruthy();
  setHours(week, 2);
  expect(writeWeek(week, null, false).error).toBeTruthy();
  for (const invalid of ["", "9:00", "0900", "０９:００", "12:60", "24:00", "12:00\n", "09:00"]) {
    setHours(week, 2, ["09:00", invalid]);
    expect(writeWeek(week, null, false)).toEqual({ value: null, error: expect.any(String) });
  }
});

it("날짜 분류와 24시간 초과 구간은 빈 표로도 덮어쓸 수 없다", () => {
  for (const base of [
    { day_groups: {} }, { day_groups: { holiday_open: "9:00", holiday_close: "24:00" } },
    { periods: [period(6, "1100", 0, "1101")] }, { periods: [period(0, "2300", 2, "0000")] },
  ]) {
    const before = structuredClone(base);
    expect(readWeek(base)).toBeNull();
    expect(writeWeek(readWeek(null)!, base, false)).toEqual({ value: null, error: expect.any(String) });
    expect(base).toEqual(before);
  }
});

it("Python 저장 계약에 어긋나는 기존 값과 예외일을 거절한다", () => {
  const closed = { date: "2026-06-05", is_closed: true };
  const friday = period(5, "0900", 5, "1400");
  const always = { open: { day: 0, time: "0000" } };
  for (const invalid of [
    { timezone: "../UTC" }, { timezone: "Invalid/Zone" }, { timezone: "asia/seoul" }, { timezone:"us/eastern" },{ timezone:"Etc/utc" }, { open_now: "true" },
    { partial: 1 }, { status: "open" }, { periods: null }, { weekday_text: [5] },
    { periods: [period(-1, "0900", 0, "0100")] }, { periods: [period(0, "0900", 7, "0000")] },
    { periods: [period(1, "0900", 1, "0800")] }, { periods: [period(1, "0900", 1, "0900")] },
    { periods: [period(1, "0900", 1, "2400")] }, { periods: [period(1, "9:00", 1, "1000")] },
    { periods: [period(6, "2100", 0, "0110"), period(0, "0100", 0, "0900")] },
    { periods: [always, friday] }, { periods: [{ open: { day: 5, time: "0000" } }] },
    { special_days: [closed, closed] }, { special_days: [{ ...closed, date: "2026-02-29" }] },
    { special_days: [{ ...closed, periods: [friday] }] }, { special_days: [{ date: closed.date }] },
    { special_days: [{ date: "2026-06-07", periods: [always] }] },
    { special_days: [{ date: "2026-06-06", periods: [friday] }] },
    { special_days: [{ date: closed.date, periods: [friday, friday] }] },
  ]) {
    expect(readWeek(invalid as HoursValue)).toBeNull();
    expect(writeWeek(readWeek(null)!, invalid as HoursValue, false).error).toBeTruthy();
  }
});

it("ICU가 예전 도시 이름을 반환해도 IANA 표기를 보존한다", () => {
  for (const timezone of ["Asia/Kolkata", "Asia/Kathmandu", "Europe/Kyiv"]) {
    const base = { timezone, periods: [period(1, "0830", 1, "1200")] };
    const week = readWeek(base)!;
    expect(week).not.toBeNull();
    expect(writeWeek(week, base, false).value?.timezone).toBe(timezone);
    expect(readWeek({ ...base, timezone: timezone.toLowerCase() })).toBeNull();
  }
});
