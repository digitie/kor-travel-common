// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-map@900b70131894a23ef8d425243ab6aba0aeb2bc10 packages/kor-travel-map-admin/frontend/src/lib/format.ts (GPL-3.0-or-later)
// Derived-From: kor-travel-weather@b54d0535de4e216c6a418b52be3f19bfeff9f8a5 packages/kor-travel-weather-admin/frontend/lib/format.ts, kor-travel-transport@2a85eb67fc261f49c49db245dca800849a474381 packages/kor-travel-transport-admin/frontend/lib/format.ts (Map 사본, 바이트 동일)
// Modified: 2026-12-17 — 기본 시간대를 Asia/Seoul로 고정하고 밀리초로 보이는 숫자·잘못된 시간대·무한대를 `—`로 처리한다.

/**
 * 관리자 화면 표시용 포맷.
 * - 빈 값 글리프는 `NULL_GLYPH`(U+2014) 하나만 쓴다. hyphen `-`은 쓰지 않는다.
 * - 값을 모르거나 읽는 중이면 `—`다. 가짜 0을 만들지 않는다(UX-G5.6).
 * `YYYY-MM-DD HH:mm:ss` 고정 표기, epoch 밀리초와 상대 시각은 `@kor-travel/ui/ops`의
 * `formatKst`·`formatRelativeKo`를 쓴다.
 */
export const NULL_GLYPH = "—";

/** 기본 시간대. 서버 렌더와 브라우저 렌더가 같은 문자열을 만들도록 실행 환경에 기대지 않는다. */
export const DEFAULT_TIME_ZONE = "Asia/Seoul";
/** 이보다 큰 epoch 값은 밀리초로 보고 거절한다(서기 5138년 이후의 초). */
const MAX_EPOCH_SECONDS = 1e11;

const compactNumberFormatter = new Intl.NumberFormat("ko-KR");
const dateTimeFormatters = new Map<string, Intl.DateTimeFormat | null>();

function dateTimeFormatter(timeZone: string): Intl.DateTimeFormat | null {
  if (!dateTimeFormatters.has(timeZone)) {
    let formatter: Intl.DateTimeFormat | null;
    try {
      formatter = new Intl.DateTimeFormat("ko-KR", { dateStyle: "short", timeStyle: "medium", timeZone });
    } catch {
      formatter = null;
    }
    dateTimeFormatters.set(timeZone, formatter);
  }
  return dateTimeFormatters.get(timeZone) ?? null;
}

export interface FormatDateTimeOptions {
  /** IANA 시간대. 기본 {@link DEFAULT_TIME_ZONE}. 알 수 없는 시간대면 `—`. */
  timeZone?: string;
}

/**
 * ISO 문자열 또는 **epoch 초**를 ko-KR 짧은 날짜·시각으로. 해석할 수 없거나 밀리초로 보이는 큰 숫자,
 * 알 수 없는 시간대면 `—`. (원본은 실행 환경 시간대를 썼다 — 서버 렌더와 어긋나 기본을 고정했다.)
 */
export function formatDateTime(
  value: string | number | null | undefined,
  options: FormatDateTimeOptions = {},
): string {
  if (value === null || value === undefined) return NULL_GLYPH;
  if (typeof value === "number" && (!Number.isFinite(value) || Math.abs(value) >= MAX_EPOCH_SECONDS)) return NULL_GLYPH;
  const date = typeof value === "number" ? new Date(value * 1000) : new Date(value);
  if (Number.isNaN(date.getTime())) return NULL_GLYPH;
  const formatter = dateTimeFormatter(options.timeZone ?? DEFAULT_TIME_ZONE);
  return formatter ? formatter.format(date) : NULL_GLYPH;
}

export interface FormatCountOptions {
  /** 조회가 끝나지 않았으면 참. 값이 있어도 `—`다. */
  loading?: boolean;
}

/** ko-KR 천 단위 구분. 없음·NaN·무한대·읽는 중이면 `—`(`@kor-travel/ui/ops`의 `formatCount`와 같은 규칙). */
export function formatCount(value: number | null | undefined, options: FormatCountOptions = {}): string {
  if (options.loading) return NULL_GLYPH;
  if (value === null || value === undefined || !Number.isFinite(value)) return NULL_GLYPH;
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
