// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)

/** 장소 현지 시각을 사용한다. 일요일은 0이며 편집 순서는 월요일부터다. */
export type WeeklySchedule = {
  day: number;
  /** 부분 일정의 off는 해당 요일에 알려진 시작 구간이 없다는 뜻이다. */
  mode: "off" | "all" | "hours";
  slots: { start: string; end: string }[];
}[];

type OpeningTime = { day: number; time: string };
type OpeningPeriod = { open: OpeningTime; close?: OpeningTime | null };
type SpecialDay = {
  date: string;
  is_closed?: boolean;
  periods?: OpeningPeriod[] | null;
  exceptional_hours?: boolean;
};
type DayGroups = Partial<
  Record<
    `${"weekday" | "saturday" | "holiday"}_${"open" | "close"}`,
    string | null
  >
>;

/** Map OpenAPI의 OpeningHours. 편집 대상은 periods와 partial뿐이다. */
export type HoursValue = {
  timezone?: string;
  open_now?: boolean | null;
  periods?: OpeningPeriod[];
  special_days?: SpecialDay[];
  weekday_text?: string[];
  source_text?: string | null;
  partial?: boolean;
  day_groups?: DayGroups | null;
};

type Result =
  { value: HoursValue | null; error: null } | { value: null; error: string };
const days = [1, 2, 3, 4, 5, 6, 0];
const dayMinutes = 1440;
const weekMinutes = 7 * dayMinutes;
const storedClock = /^([01][0-9]|2[0-3])[0-5][0-9]$/;
const inputClock = /^([01][0-9]|2[0-3]):[0-5][0-9]$/;

function onlyKeys(value: object, keys: string[]): boolean {
  const allowed = new Set(keys);
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value) &&
    Object.keys(value).every((key) => allowed.has(key))
  );
}

function validTime(point: OpeningTime): boolean {
  return (
    onlyKeys(point, ["day", "time"]) &&
    days.includes(point.day) &&
    typeof point.time === "string" &&
    storedClock.test(point.time)
  );
}

function minute({ day, time }: OpeningTime): number {
  return (
    day * dayMinutes + Number(time.slice(0, 2)) * 60 + Number(time.slice(2))
  );
}

// 같은 요일의 역전은 잘못된 저장값이다. 주 경계를 넘을 때만 한 주를 더한다.
function duration({ open, close }: OpeningPeriod): number {
  if (!close) return weekMinutes;
  return (
    minute(close) - minute(open) + (close.day < open.day ? weekMinutes : 0)
  );
}

/** 시작은 포함하고 종료는 제외한다. 토요일의 마지막 종료와 일요일의 첫 시작도 비교한다. */
function validPeriods(
  periods: OpeningPeriod[],
  exceptionDay?: number,
): boolean {
  if (!Array.isArray(periods)) return false;
  const spans: { start: number; end: number }[] = [];
  for (const period of periods) {
    if (!onlyKeys(period, ["open", "close"]) || !validTime(period.open))
      return false;
    const { open, close } = period;
    if (
      exceptionDay !== undefined &&
      (open.day !== exceptionDay || close == null)
    )
      return false;
    if (close == null) {
      if (open.day !== 0 || open.time !== "0000") return false;
    } else if (!validTime(close) || duration(period) <= 0) {
      return false;
    }
    const start = minute(open);
    spans.push({ start, end: start + duration(period) });
  }
  spans.sort((a, b) => a.start - b.start);
  return spans.every(
    ({ end }, index) =>
      end <= (spans[index + 1]?.start ?? spans[0]!.start + weekMinutes),
  );
}

function validExceptions(exceptions: SpecialDay[]): boolean {
  if (!Array.isArray(exceptions)) return false;
  const seen = new Set<string>();
  for (const special of exceptions) {
    if (
      !onlyKeys(special, ["date", "is_closed", "periods", "exceptional_hours"])
    )
      return false;
    const {
      date,
      is_closed = false,
      exceptional_hours = true,
      periods,
    } = special;
    if (
      typeof is_closed !== "boolean" ||
      typeof exceptional_hours !== "boolean" ||
      typeof date !== "string" ||
      !/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(date) ||
      date.startsWith("0000") ||
      seen.has(date)
    )
      return false;
    const on = new Date(date + "T00:00:00Z");
    if (
      !Number.isFinite(on.getTime()) ||
      on.toISOString().slice(0, 10) !== date
    )
      return false;
    if (
      is_closed === Boolean(periods?.length) ||
      !validPeriods(periods ?? [], on.getUTCDay())
    )
      return false;
    seen.add(date);
  }
  return true;
}

function validZone(zone: string): boolean {
  if (
    typeof zone !== "string" ||
    zone.length > 128 ||
    !/^[A-Za-z][A-Za-z0-9_+-]*(?:\/[A-Za-z0-9_+-]+){0,4}$/.test(zone)
  )
    return false;
  try {
    // Intl이 별칭의 대소문자까지 보정하므로 정확히 확인한 이름만 편집한다.
    const canonical = new Intl.DateTimeFormat("en", {
      timeZone: zone,
    }).resolvedOptions().timeZone;
    // 일부 ICU는 표준 IANA 표기를 과거 명칭으로 반환한다. 원본 표기는 보존한다.
    return (
      canonical === zone ||
      zone === "Etc/UTC" ||
      (zone === "Asia/Kolkata" && canonical === "Asia/Calcutta") ||
      (zone === "Asia/Kathmandu" && canonical === "Asia/Katmandu") ||
      (zone === "Europe/Kyiv" && canonical === "Europe/Kiev")
    );
  } catch {
    return false;
  }
}

function editable(value: HoursValue): boolean {
  if (
    !onlyKeys(value, [
      "timezone",
      "open_now",
      "periods",
      "special_days",
      "weekday_text",
      "source_text",
      "partial",
      "day_groups",
    ])
  )
    return false;
  const {
    timezone = "Asia/Seoul",
    periods = [],
    special_days = [],
    weekday_text = [],
  } = value;
  return (
    value.day_groups == null &&
    validZone(timezone) &&
    (value.partial === undefined || typeof value.partial === "boolean") &&
    (value.open_now == null || typeof value.open_now === "boolean") &&
    (value.source_text == null || typeof value.source_text === "string") &&
    Array.isArray(weekday_text) &&
    weekday_text.every((text) => typeof text === "string") &&
    validExceptions(special_days) &&
    validPeriods(periods) &&
    periods.every(
      (period) => period.close == null || duration(period) <= dayMinutes,
    )
  );
}

function clock(time: string): string {
  return time.slice(0, 2) + ":" + time.slice(2);
}

/** 빈 값은 새 편집표, 손실 없이 편집할 수 없는 값은 null로 구분한다. */
export function readWeek(value: HoursValue | null): WeeklySchedule | null {
  if (value !== null && !editable(value)) return null;
  const periods = value?.periods ?? [];
  const always = periods.some((period) => period.close == null);
  return days.map((day) => {
    const shifts = periods.filter(({ open }) => open.day === day);
    if (
      always ||
      shifts.some(
        ({ open, close }) => open.time === "0000" && close?.time === "0000",
      )
    ) {
      return { day, mode: "all", slots: [] };
    }
    const slots = shifts
      .sort((a, b) => minute(a.open) - minute(b.open))
      .map(({ open, close }) => ({
        start: clock(open.time),
        end: clock(close!.time),
      }));
    return { day, mode: slots.length ? "hours" : "off", slots };
  });
}

function fail(error: string): Result {
  return { value: null, error };
}

/** 익일 종료는 시작 요일에 둔다. 날짜별 예외가 전날의 연장 영업까지 대체하기 때문이다. */
export function writeWeek(
  week: WeeklySchedule,
  base: HoursValue | null,
  partial: boolean,
): Result {
  if (base !== null && !editable(base)) {
    return fail(
      "기존 영업시간을 주간 표로 바꿀 수 없습니다. 원본을 유지해 주세요.",
    );
  }
  if (
    !Array.isArray(week) ||
    week.length !== days.length ||
    typeof partial !== "boolean"
  ) {
    return fail("월요일부터 일요일까지 일정을 확인해 주세요.");
  }
  const periods: OpeningPeriod[] = [];
  for (const [index, row] of week.entries()) {
    if (!row || row.day !== days[index] || !Array.isArray(row.slots)) {
      return fail("월요일부터 일요일까지 각 요일을 한 번씩 입력해 주세요.");
    }
    const { day, mode, slots } = row;
    const next = (day + 1) % 7;
    if (mode === "off") continue;
    if (mode === "all") {
      periods.push({
        open: { day, time: "0000" },
        close: { day: next, time: "0000" },
      });
      continue;
    }
    const label = "일월화수목금토"[day] + "요일";
    if (mode !== "hours" || !slots.length)
      return fail(label + " 영업시간을 입력해 주세요.");
    for (const slot of slots) {
      if (
        !slot ||
        typeof slot.start !== "string" ||
        typeof slot.end !== "string" ||
        !inputClock.test(slot.start) ||
        !inputClock.test(slot.end)
      ) {
        return fail(
          label + " 시작과 종료 시각을 00:00부터 23:59 사이로 입력해 주세요.",
        );
      }
      const start = slot.start.replace(":", "");
      const end = slot.end.replace(":", "");
      // 원본이 익일 같은 시각을 명시한 경우만 그 경계를 보존한다.
      if (
        start === end &&
        !base?.periods?.some(
          ({ open, close }) =>
            open.day === day &&
            open.time === start &&
            close?.day === next &&
            close.time === end,
        )
      ) {
        return fail(
          label +
            " 시작과 종료 시각이 같습니다. 하루 종일 영업하면 24시간을 선택해 주세요.",
        );
      }
      periods.push({
        open: { day, time: start },
        close: { day: end <= start ? next : day, time: end },
      });
    }
  }
  if (!validPeriods(periods))
    return fail("영업시간이 겹칩니다. 전날부터 이어지는 시간도 확인해 주세요.");
  const hasText =
    base?.source_text?.trim() ||
    base?.weekday_text?.some((line) => line.trim());
  if (!periods.length && !base?.special_days?.length && !hasText) {
    return { value: null, error: null };
  }
  const always = week.every(({ mode }) => mode === "all");
  return {
    value: {
      ...base,
      timezone: base?.timezone ?? "Asia/Seoul",
      partial,
      periods: always
        ? [{ open: { day: 0, time: "0000" }, close: null }]
        : periods,
    },
    error: null,
  };
}
