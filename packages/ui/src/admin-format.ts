// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-weather@b54d0535de4e216c6a418b52be3f19bfeff9f8a5 packages/kor-travel-weather-admin/frontend/lib/format.ts (GPL-3.0-or-later)
// Derived-From: NULL_GLYPH, formatDateTime, formatCount, shortId (Transport 2a85eb67의 같은 경로와 바이트 동일)
// Modified: 2026-12-17 — 시간대를 선택 인자로 받는다. 기본 동작은 원본과 같다.

/**
 * 관리자 화면 표시용 포맷.
 * - 빈 값 글리프는 `NULL_GLYPH`(U+2014) 하나만 쓴다. hyphen `-`은 쓰지 않는다.
 * - 값을 모르거나 읽는 중이면 `—`다. 가짜 0을 만들지 않는다(UX-G5.6).
 * KST 고정 시각과 상대 시각은 `@kor-travel/ui/ops`의 `formatKst`·`formatRelativeKo`를 쓴다.
 */
export const NULL_GLYPH = "—";

const compactNumberFormatter = new Intl.NumberFormat("ko-KR");
const dateTimeFormatters = new Map<string, Intl.DateTimeFormat>();

function dateTimeFormatter(timeZone: string | undefined): Intl.DateTimeFormat {
  const key = timeZone ?? "";
  let formatter = dateTimeFormatters.get(key);
  if (!formatter) {
    formatter = new Intl.DateTimeFormat("ko-KR", { dateStyle: "short", timeStyle: "medium", timeZone });
    dateTimeFormatters.set(key, formatter);
  }
  return formatter;
}

export interface FormatDateTimeOptions {
  /** IANA 시간대. 생략하면 실행 환경 시간대다(원본 동작). */
  timeZone?: string;
}

/** ISO 문자열 또는 **epoch 초**를 ko-KR 짧은 날짜·시각으로. 해석할 수 없으면 `—`. */
export function formatDateTime(
  value: string | number | null | undefined,
  options: FormatDateTimeOptions = {},
): string {
  if (value === null || value === undefined) return NULL_GLYPH;
  const date = typeof value === "number" ? new Date(value * 1000) : new Date(value);
  if (Number.isNaN(date.getTime())) return NULL_GLYPH;
  return dateTimeFormatter(options.timeZone).format(date);
}

export interface FormatCountOptions {
  /** 조회가 끝나지 않았으면 참. 값이 있어도 `—`다. */
  loading?: boolean;
}

/** ko-KR 천 단위 구분. 없음·NaN·읽는 중이면 `—`. */
export function formatCount(value: number | null | undefined, options: FormatCountOptions = {}): string {
  if (options.loading) return NULL_GLYPH;
  if (value === null || value === undefined || Number.isNaN(value)) return NULL_GLYPH;
  return compactNumberFormatter.format(value);
}

/**
 * 긴 식별자를 앞 `size`자로 자른다. 빈 값은 `—`. 말줄임은 ASCII `...`이다 — 소비 앱 e2e가
 * `slice(0, 12) + "..."`를 단언하므로 바꾸지 않는다.
 */
export function shortId(value: string | null | undefined, size = 12): string {
  if (!value) return NULL_GLYPH;
  return value.length > size ? `${value.slice(0, size)}...` : value;
}
