// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 외부에 발급한 키 화면의 형식과 계산. 응답 모양은 Python `kortravelcommon.external_keys.api`와 같다.

import { formatKst, formatRelativeKo, toKstDate } from "./ops-time-format.js";

export type ExternalKey = {
  id: string;
  label: string | null;
  key_hint: string;
  status: "active" | "expired" | "revoked";
  scopes: string[];
  created_at: string;
  created_by: string | null;
  expires_at: string | null;
  revoked_at: string | null;
  revoked_by: string | null;
  per_minute: number | null;
  per_day: number | null;
  /** 허용한 사이트. 빈 목록은 헤더로만 받고, `null`은 받는 방법에 제한이 없는 예전 키다. */
  sites: string[] | null;
  last_used_at: string | null;
  today_requests: number;
  today_limited: number;
};

/** 발급 요청. 한도의 `null`은 제한 없음, 만료의 `null`은 만료 없음이다. */
export type ExternalKeyIssue = Pick<ExternalKey, "scopes" | "expires_at" | "per_minute" | "per_day"> & { label: string; sites: string[] };
/** 바꿀 항목만 담는다. */
export type ExternalKeyChanges = Partial<Pick<ExternalKeyIssue, "expires_at" | "per_minute" | "per_day" | "sites">>;
export type ExternalKeyIssued = { api_key: string; item: ExternalKey };
/** 한국 날짜 하루, 경로 하나의 호출 수. `requests`에 막은 호출(`limited`)은 들어 있지 않다. */
export type ExternalKeyUsage = { day: string; operation: string; requests: number; limited: number };

export type ExternalKeyPlace = "server" | "browser";
export type ExternalKeyLimits = { perMinute: number | null; perDay: number | null };

/** 새로 발급할 때의 한도(2026-12-23 결정). */
export const DEFAULT_EXTERNAL_KEY_LIMITS: Readonly<Record<ExternalKeyPlace, ExternalKeyLimits>> = {
  server: { perMinute: 60, perDay: 10_000 },
  browser: { perMinute: 300, perDay: 20_000 },
};
export const PUBLIC_READ_SCOPE = "public:read";
export const USAGE_DAYS = 30;
const DAY_MS = 86_400_000;
const SOON_DAYS = 7;

export const formatCount = (value: number) => value.toLocaleString("ko-KR");
export const keyName = (item: ExternalKey) => item.label?.trim() || "이름 없음";
export const kstDay = (value: string | number) => formatKst(value)?.slice(0, 10) ?? "";

/** `2026-12-30` → `2026년 12월 30일`. 올해면 해를 뺀다. */
export function dayText(day: string, now?: number): string {
  const [year, month, date] = day.split("-").map(Number);
  const short = `${month}월 ${date}일`;
  return now !== undefined && kstDay(now).startsWith(`${year}-`) ? short : `${year}년 ${short}`;
}

export type ExternalKeyState = "active" | "soon" | "expired" | "revoked";

/** 목록을 읽은 뒤 만료된 키도 만료로 보인다. */
export function keyState(item: ExternalKey, now: number): ExternalKeyState {
  if (item.status !== "active") return item.status;
  const left = item.expires_at === null ? Infinity : Date.parse(item.expires_at) - now;
  if (left <= 0) return "expired";
  return left <= SOON_DAYS * DAY_MS ? "soon" : "active";
}

export const isLive = (item: ExternalKey, now: number) => ["active", "soon"].includes(keyState(item, now));

export function expiryText(item: ExternalKey, now: number): string {
  if (item.expires_at === null) return "없음";
  const text = dayText(kstDay(item.expires_at));
  if (keyState(item, now) !== "soon") return text;
  const left = (Date.parse(kstDay(item.expires_at)) - Date.parse(kstDay(now))) / DAY_MS;
  return `${text} (${left > 0 ? `${left}일 남음` : "오늘"})`;
}

export function lastUsedText(item: ExternalKey, now: number): string {
  const used = toKstDate(item.last_used_at);
  if (!used) return "기록 없음";
  return now - used.getTime() < SOON_DAYS * DAY_MS ? formatRelativeKo(used, now) ?? "기록 없음" : dayText(kstDay(used.getTime()), now);
}

/** 받는 방법. 사이트는 앞의 `https://`를 뺀다. 헤더로만 받는 앱에서는 예전 키도 헤더로만 통한다. */
export function placeText(item: Pick<ExternalKey, "sites">, places: readonly ExternalKeyPlace[]): string {
  if (item.sites === null) return places.includes("browser") ? "제한 없음 (예전 키)" : "헤더 (예전 키)";
  if (!places.includes("browser")) return "헤더";
  return item.sites.length ? `브라우저 · ${item.sites.map((site) => site.replace(/^https:\/\//, "")).join(", ")}` : "헤더";
}

export function limitText({ per_minute: minute, per_day: day }: Pick<ExternalKey, "per_minute" | "per_day">): string {
  const parts = [minute !== null && `1분 ${formatCount(minute)}회`, day !== null && `하루 ${formatCount(day)}회`].filter(Boolean);
  return parts.join(", ") || "한도 없음";
}

/** 한도 칸의 글자 → 숫자. 빈칸은 `null`(제한 없음), 잘못 쓴 값은 `undefined`. */
export function parseLimit(text: string): number | null | undefined {
  const value = text.replaceAll(",", "").trim();
  if (!value) return null;
  return /^\d{1,10}$/.test(value) && Number(value) >= 1 && Number(value) < 2 ** 31 ? Number(value) : undefined;
}

/** 쉼표나 줄로 나눈 사이트 목록. 경로나 와일드카드가 있으면 `undefined`. 마지막 판정은 서버가 한다. */
export function parseSites(text: string): string[] | undefined {
  const sites = new Set<string>();
  for (const part of text.split(/[\s,]+/).filter(Boolean)) {
    if (/[*@]/.test(part) || !/^https?:\/\/[^/?#]+\/?$/i.test(part)) return undefined;
    try { sites.add(new URL(part).origin); } catch { return undefined; }
  }
  return [...sites].sort();
}

export type ExpiryChoice = "keep" | "90d" | "1y" | "none" | "date";

/** 고른 만료 → 그날이 끝나는 한국 시각. 잘못 고르면 `undefined`. */
export function expiryFromChoice(choice: ExpiryChoice, date: string, current: string | null, now: number): string | null | undefined {
  if (choice === "keep") return current;
  if (choice === "none") return null;
  const day = choice === "date" ? date : kstDay(now + (choice === "90d" ? 90 : 365) * DAY_MS);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return undefined;
  const at = `${day}T23:59:59+09:00`;
  return Date.parse(at) > now ? at : undefined;
}

export type UsageDay = { day: string; requests: number; limited: number };
export type UsageRoute = { operation: string; requests: number; limited: number };

/** 마지막 `USAGE_DAYS`일. 호출이 없던 날은 0으로 채운다. */
export function usageByDay(rows: readonly ExternalKeyUsage[], now: number): UsageDay[] {
  const days = new Map<string, UsageDay>();
  for (let back = USAGE_DAYS - 1; back >= 0; back -= 1) {
    const day = kstDay(now - back * DAY_MS);
    days.set(day, { day, requests: 0, limited: 0 });
  }
  for (const row of rows) {
    const day = days.get(row.day);
    if (!day) continue;
    day.requests += row.requests;
    day.limited += row.limited;
  }
  return [...days.values()];
}

export function usageByRoute(rows: readonly ExternalKeyUsage[], since: string): UsageRoute[] {
  const routes = new Map<string, UsageRoute>();
  for (const row of rows) {
    if (row.day < since) continue;
    const route = routes.get(row.operation) ?? { operation: row.operation, requests: 0, limited: 0 };
    route.requests += row.requests;
    route.limited += row.limited;
    routes.set(row.operation, route);
  }
  return [...routes.values()].sort((a, b) => b.requests + b.limited - a.requests - a.limited);
}

/** 눈금 두 칸. 하루 한도가 막대보다 훨씬 크면 막대가 납작해지므로 선을 그리지 않는다. */
export function chartScale(days: readonly UsageDay[], perDay: number | null) {
  const peak = Math.max(1, ...days.map((day) => day.requests + day.limited));
  const limit = perDay !== null && perDay <= peak * 2.5 ? perDay : null;
  const need = Math.max(peak, limit ?? 0);
  const unit = 10 ** Math.floor(Math.log10(need / 2 || 1));
  const step = Math.max(1, [1, 2, 2.5, 5, 10].map((n) => n * unit).find((n) => Number.isInteger(n) && n * 2 >= need * 0.8) ?? 1);
  return { limit, ticks: [0, step, step * 2], top: Math.max(need, step * 2) * 1.1 };
}
