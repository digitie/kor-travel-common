// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-geo@fa8f1e7b3bed32cb0712266b2ccbb2f51b10a2f4 kor-travel-geo-ui/components/metrics/WebVitalsReporter.tsx
// Modified: 2026-12-17 — `next/web-vitals`에 넘길 콜백만 만든다. 수신 경로와 제외 경로를 주입받는다.
"use client";

/** `next/web-vitals`의 `useReportWebVitals`가 넘기는 값 중 쓰는 부분. */
export type WebVitalMetricLike = { name: string; value: number; rating?: string };

export type WebVitalsBeaconOptions = {
  /** 수신 route. 기본 `/api/metrics/web-vitals`(`@kor-travel/ui/admin-metrics`의 처리기). */
  endpoint?: string;
  /** 보내지 않을 경로. 기본 `/login` — 세션이 없는 화면에서 401만 쌓이는 것을 막는다. */
  skipPaths?: readonly string[];
};

/**
 * `useReportWebVitals(createWebVitalsBeacon())`처럼 쓴다. 콜백은 **모듈 최상위에서 한 번** 만든다 —
 * `useReportWebVitals`는 콜백이 바뀌면 다시 구독하고 이전 구독을 풀지 않는다.
 * 경로는 렌더 시점 값이 아니라 보고 시점의 `location.pathname`을 읽는다.
 */
export function createWebVitalsBeacon({
  endpoint = "/api/metrics/web-vitals",
  skipPaths = ["/login"],
}: WebVitalsBeaconOptions = {}) {
  const skipped = new Set(skipPaths);
  return function reportWebVital(metric: WebVitalMetricLike): void {
    if (typeof window === "undefined") return;
    const route = window.location.pathname;
    if (skipped.has(route)) return;
    const payload = JSON.stringify({ name: metric.name, rating: metric.rating, value: metric.value, route });
    try {
      if (typeof navigator.sendBeacon === "function"
        && navigator.sendBeacon(endpoint, new Blob([payload], { type: "application/json" }))) return;
      void fetch(endpoint, {
        method: "POST",
        body: payload,
        headers: { "content-type": "application/json" },
        keepalive: true,
        credentials: "same-origin",
      }).catch(() => undefined);
    } catch {
      // 관측 실패가 화면 동작을 바꾸지 않게 한다.
    }
  };
}
