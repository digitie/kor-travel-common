// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 수집 화면의 순수 함수: 고른 간격과 시각 ↔ cron, 시각·크기 표기, 시간표 칸 계산.
// cron의 뜻과 허용 여부는 서버가 판정한다. 여기서는 화면에서 고른 값을 식으로 옮기기만 한다.
import type { OpsCollection, OpsCollectionTargets, OpsCollectionTimeline, OpsTimelineRow } from "./ops-contract.js";
import { formatKst, toKstDate } from "./ops-time-format.js";

export type ScheduleChoice = {
  /** `m15`(분), `h4`(시간), `day`, `week`, `month`, `raw`(직접 입력). */
  every: string;
  hour: number;
  minute: number;
  weekday: number;
  day: number;
  raw: string;
};

export const SCHEDULE_INTERVALS: readonly (readonly [value: string, label: string])[] = [
  ["m5", "5분마다"], ["m10", "10분마다"], ["m15", "15분마다"], ["m20", "20분마다"], ["m30", "30분마다"],
  ["h1", "1시간마다"], ["h2", "2시간마다"], ["h3", "3시간마다"], ["h4", "4시간마다"], ["h6", "6시간마다"],
  ["h8", "8시간마다"], ["h12", "12시간마다"], ["day", "매일"], ["week", "매주"], ["month", "매월"], ["raw", "직접 입력(cron)"],
];
export const WEEKDAY_NAMES = ["일", "월", "화", "수", "목", "금", "토"] as const;

const number = (text: string) => (/^\d{1,2}$/.test(text) ? Number(text) : null);

/** 분·시 칸이 같은 간격으로 하루(한 시간)를 채우면 [첫 값, 간격]. */
function steps(field: string, size: number): [first: number, step: number] | null {
  if (field === "*") return [0, 1];
  const match = /^(\*|\d{1,2})(?:-(\d{1,2}))?\/(\d{1,2})$/.exec(field);
  if (match) {
    const first = match[1] === "*" ? 0 : Number(match[1]);
    const step = Number(match[3]);
    const last = match[2] === undefined ? size - 1 : Number(match[2]);
    return step > 0 && size % step === 0 && first < step && last + step >= size + first ? [first, step] : null;
  }
  const values = field.split(",").map(number);
  const first = values[0];
  if (values.length < 2 || first === null || first === undefined || size % values.length !== 0) return null;
  const step = size / values.length;
  return first < step && values.every((value, index) => value === first + index * step) ? [first, step] : null;
}

/** cron → 화면에서 고르는 값. 고를 수 없는 모양이면 직접 입력으로 연다. */
export function choiceFromCron(cron: string): ScheduleChoice {
  const base: ScheduleChoice = { every: "raw", hour: 0, minute: 0, weekday: 1, day: 1, raw: cron };
  const parts = cron.trim().split(/\s+/);
  if (parts.length !== 5 || cron.startsWith("[")) return base;
  const [minuteText, hourText, dayText, month, weekText] = parts as [string, string, string, string, string];
  if (month !== "*") return base;
  const minute = number(minuteText);
  const hour = number(hourText);
  const daily = dayText === "*" && weekText === "*";
  if (minute === null) {
    const found = daily && hourText === "*" ? steps(minuteText, 60) : null;
    return found && SCHEDULE_INTERVALS.some(([value]) => value === `m${found[1]}`) ? { ...base, every: `m${found[1]}`, minute: found[0] } : base;
  }
  if (hour === null) {
    const found = daily ? steps(hourText, 24) : null;
    return found && SCHEDULE_INTERVALS.some(([value]) => value === `h${found[1]}`) ? { ...base, every: `h${found[1]}`, minute, hour: found[0] } : base;
  }
  if (daily) return { ...base, every: "day", minute, hour };
  const weekday = number(weekText);
  if (dayText === "*" && weekday !== null) return { ...base, every: "week", minute, hour, weekday: weekday % 7 };
  const day = number(dayText);
  // 29~31일은 없는 달이 있어 고를 수 없다.
  return weekText === "*" && day !== null && day <= 28 ? { ...base, every: "month", minute, hour, day } : base;
}

export function choiceStep(every: string): number {
  return /^[mh]\d+$/.test(every) ? Number(every.slice(1)) : 0;
}

/** 고른 값 → cron. 시작 분이 비었거나 범위를 벗어나면 null. */
export function cronFromChoice(choice: ScheduleChoice): string | null {
  const { every, hour, minute, weekday, day } = choice;
  if (every === "raw") return choice.raw.trim().split(/\s+/).join(" ") || null;
  if (!Number.isInteger(minute) || minute < 0 || minute > 59) return null;
  const step = choiceStep(every);
  if (every.startsWith("m") && step) {
    const first = minute % step;
    return `${first ? `${first}-59` : "*"}/${step} * * * *`;
  }
  if (every.startsWith("h") && step) {
    const first = hour % step;
    return `${minute} ${step === 1 ? "*" : first ? `${first}-23/${step}` : `*/${step}`} * * *`;
  }
  if (every === "week") return `${minute} ${hour} * * ${weekday}`;
  if (every === "month") return `${minute} ${hour} ${day} * *`;
  return `${minute} ${hour} * * *`;
}

const DAY_MS = 86_400_000;
const kstDay = (date: Date) => Math.floor((date.getTime() + 9 * 3_600_000) / DAY_MS);

/** "오늘 16:00"·"내일 03:30"·"1월 2일 04:20"(KST). 값이 없으면 `—`. */
export function formatWhen(value: string | null | undefined, now: number): string {
  const date = toKstDate(value);
  const text = formatKst(date);
  if (!date || !text) return "—";
  const time = text.slice(11, 16);
  const days = kstDay(date) - kstDay(new Date(now));
  if (days === 0) return `오늘 ${time}`;
  if (days === 1) return `내일 ${time}`;
  if (days === -1) return `어제 ${time}`;
  const year = Math.abs(days) > 300 ? `${text.slice(0, 4)}년 ` : "";
  return `${year}${Number(text.slice(5, 7))}월 ${Number(text.slice(8, 10))}일 ${time}`;
}

export function formatDay(value: string): string {
  const text = formatKst(value);
  return text ? `${Number(text.slice(5, 7))}월 ${Number(text.slice(8, 10))}일` : "—";
}

/** 걸린 시간. 1분이 넘으면 분까지만 적는다. */
export function formatSpan(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds) || seconds < 0) return "—";
  if (seconds < 60) return `${Math.round(seconds)}초`;
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes}분`;
  if (minutes < 1440) return minutes % 60 ? `${Math.floor(minutes / 60)}시간 ${minutes % 60}분` : `${minutes / 60}시간`;
  const hours = Math.round((minutes % 1440) / 60);
  return `${Math.floor(minutes / 1440)}일${hours ? ` ${hours}시간` : ""}`;
}

/** 10진 단위(MB·GB). 0보다 작거나 없으면 `—`. */
export function formatSize(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined || !Number.isFinite(bytes) || bytes < 0) return "—";
  if (bytes >= 1e9) return `${(bytes / 1e9).toFixed(1)}GB`;
  if (bytes >= 1e6) return `${Math.round(bytes / 1e6)}MB`;
  return bytes < 1000 ? "0MB" : `${(bytes / 1e6).toFixed(1)}MB`;
}

/** 정해 둔 간격이라 반올림하지 않는다. 서버의 `span_text`와 같은 말을 쓴다. */
export function formatEvery(seconds: number): string {
  const rest = seconds % 60;
  return rest && seconds >= 60 && seconds < 3600 ? `${Math.floor(seconds / 60)}분 ${rest}초` : formatSpan(seconds);
}

/** 감지기로 도는 수집의 간격. 간격이 모두 같아도 확인하는 때는 대상마다 다르다. */
export function targetsText({ count, min_interval_seconds: min, max_interval_seconds: max, interval_seconds: fixed, none_reason: reason }: OpsCollectionTargets): readonly [main: string, note: string | null] {
  if (reason) return [reason, fixed ? `켜면 ${formatEvery(fixed)}마다` : null];
  if (fixed) return [`${formatEvery(fixed)}마다`, count === 0 ? "대상 없음" : null];
  if (count === null) return ["대상을 읽지 못했습니다", null];
  if (count === 0) return ["대상 없음", null];
  if (min === null || max === null) return ["대상마다 다름", null];
  return min === max ? [`${formatSpan(min)}마다`, "확인하는 때는 대상마다 다름"] : ["대상마다 다름", `${formatSpan(min)}~${formatSpan(max)}마다`];
}

/** 겹침이나 최근 실제로 함께 돈 수를 서버가 아직 세고 있다. */
export function isCounting(item: Pick<OpsCollection, "overlap_pending" | "recent_together_pending">): boolean {
  return !!item.overlap_pending || !!item.recent_together_pending;
}

/** 겹칠 회차는 있지만 실행 기록이 모자라 얼마나 자주인지 모른다. `crowded`는 많이 겹치는 회차 수다. */
export function isOverlapUnknown(crowded: number | null, often: OpsCollection["often"]): boolean {
  return !!crowded && !!often && often.text === null;
}

export type OverlapState = "done" | "pending" | "failed";

/** 미리 보기가 겹침까지 다 계산했는지. 값이 없는 옛 서버는 다 계산한 뒤에만 답한다. */
export const overlapState = (preview: { overlap?: OverlapState | null } | undefined): OverlapState => preview?.overlap ?? "done";

/** 겹침을 모르는 채 저장한 변경에 붙이는 글. 겹침이 없었던 것으로 읽히지 않게 한다. */
export function overlapNote(value: unknown): string | null {
  return value === "pending" ? "겹침 계산 전" : value === "failed" ? "겹침 계산 실패" : null;
}

export const TIMELINE_BINS = 96;

/** 15분 칸마다 함께 도는 수집의 최대 수. */
export function timelineBins({ start, counts }: Pick<OpsCollectionTimeline, "start" | "counts">): number[] {
  const origin = Date.parse(start);
  const bins = new Array<number>(TIMELINE_BINS).fill(0);
  for (const { start: from, end, count } of counts) {
    const first = Math.max(0, Math.floor((Date.parse(from) - origin) / 900_000));
    const last = Math.min(TIMELINE_BINS, Math.ceil((Date.parse(end) - origin) / 900_000));
    for (let index = first; index < last; index++) bins[index] = Math.max(bins[index] ?? 0, count);
  }
  return bins;
}

/** 기준 이상 겹친 칸을 이어 붙인 구간([첫 칸, 칸 수]). */
export function crowdedBands(bins: readonly number[], limit: number | null): (readonly [start: number, length: number])[] {
  const bands: [number, number][] = [];
  if (limit === null) return bands;
  bins.forEach((count, index) => {
    if (count < limit) return;
    const last = bands.at(-1);
    if (last && last[0] + last[1] === index) last[1] += 1;
    else bands.push([index, 1]);
  });
  return bands;
}

/** 첫 줄(바꾸는 수집)과 같은 때 도는 줄만 남긴다. 많이 겹치는 회차가 있으면 그 회차와 겹치는 줄만 본다. */
export function overlappingRows({ rows, counts, crowd_limit }: OpsCollectionTimeline): OpsTimelineRow[] {
  const [first, ...others] = rows;
  if (!first) return [];
  const spans = (row: OpsTimelineRow) => row.runs.map((run) => {
    const start = Date.parse(run.start);
    return [start, start + row.long_seconds * 1000] as const;
  });
  const hot = counts.filter((part) => crowd_limit !== null && part.count >= crowd_limit).map((part) => [Date.parse(part.start), Date.parse(part.end)] as const);
  const meets = (a: readonly [number, number], b: readonly [number, number]) => a[0] < b[1] && a[1] > b[0];
  const own = spans(first);
  const crowded = own.filter((span) => hot.some((part) => meets(span, part)));
  const targets = crowded.length ? crowded : own;
  return [first, ...others.filter((row) => spans(row).some((span) => targets.some((target) => meets(span, target))))];
}
