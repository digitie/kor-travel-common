// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 운영 화면 시각·지속 시간 표기(설계 §2.2). 시각은 실행 환경 시간대와 무관하게 항상 KST로 보인다.
// 값이 없거나 해석할 수 없으면 `—`(UX-G5.6) — 가짜 값을 만들지 않는다. hook이 없어 서버 컴포넌트에서도 쓴다.

const kstFormatter = new Intl.DateTimeFormat("en-CA", {
  timeZone: "Asia/Seoul",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hourCycle: "h23",
});

export type KstTimeValue = string | number | Date | null | undefined;

function toDate(value: KstTimeValue): Date | null {
  if (value === null || value === undefined || value === "") return null;
  const date = value instanceof Date ? value : new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

/** `YYYY-MM-DD HH:mm:ss`(KST). 해석할 수 없으면 null. */
export function formatKst(value: KstTimeValue): string | null {
  const date = toDate(value);
  if (!date) return null;
  const part: Record<string, string> = {};
  for (const { type, value: text } of kstFormatter.formatToParts(date)) part[type] = text;
  return `${part.year}-${part.month}-${part.day} ${part.hour}:${part.minute}:${part.second}`;
}

/** "방금"·"3분 전"·"2시간 후" 같은 상대 표기. 해석할 수 없으면 null. */
export function formatRelativeKo(value: KstTimeValue, now: number | Date = Date.now()): string | null {
  const date = toDate(value);
  const base = toDate(now);
  if (!date || !base) return null;
  const diff = base.getTime() - date.getTime();
  const abs = Math.abs(diff);
  const suffix = diff >= 0 ? "전" : "후";
  if (abs < 60_000) return "방금";
  if (abs < 3_600_000) return `${Math.floor(abs / 60_000)}분 ${suffix}`;
  if (abs < 86_400_000) return `${Math.floor(abs / 3_600_000)}시간 ${suffix}`;
  return `${Math.floor(abs / 86_400_000)}일 ${suffix}`;
}

/** 시각 표시. `relative`면 상대 표기를 보이고 절대 시각(KST)을 `title`에 둔다. */
export function KstTime({ value, relative = false, now, className }: {
  value: KstTimeValue;
  relative?: boolean;
  now?: number | Date;
  className?: string;
}) {
  const absolute = formatKst(value);
  const date = toDate(value);
  if (!absolute || !date) return <span data-slot="kst-time" data-empty="" className={className}>—</span>;
  const text = relative ? (formatRelativeKo(date, now) ?? absolute) : absolute;
  return (
    <time data-slot="kst-time" dateTime={date.toISOString()} title={`${absolute} KST`} className={className}
      suppressHydrationWarning={relative}>
      {text}
    </time>
  );
}

/** 밀리초 지속 시간을 짧은 한국어로. 음수·NaN·없음은 `—`. */
export function formatDurationMs(ms: number | null | undefined): string {
  if (ms === null || ms === undefined || !Number.isFinite(ms) || ms < 0) return "—";
  if (ms < 1000) return `${Math.round(ms)}ms`;
  const totalSeconds = Math.floor(ms / 1000);
  if (totalSeconds < 60) return ms < 10_000 ? `${Math.floor(ms / 100) / 10}초` : `${totalSeconds}초`;
  const days = Math.floor(totalSeconds / 86_400);
  const hours = Math.floor((totalSeconds % 86_400) / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  if (days) return hours ? `${days}일 ${hours}시간` : `${days}일`;
  if (hours) return minutes ? `${hours}시간 ${minutes}분` : `${hours}시간`;
  return seconds ? `${minutes}분 ${seconds}초` : `${minutes}분`;
}
