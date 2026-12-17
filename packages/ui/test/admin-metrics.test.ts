// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 원천 시험(kor-travel-geo@fa8f1e7b3bed32cb0712266b2ccbb2f51b10a2f4 kor-travel-geo-ui/tests/unit/metrics*.test.ts)의 검사 항목을 주입형 설정 기준으로 새로 썼다.
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  CounterMetric, PROMETHEUS_CONTENT_TYPE, createAdminUiMetrics, escapeLabelValue, normalizeMetricRoute, parseWebVitalBeacon,
} from "../src/admin-metrics.js";
import { createWebVitalsBeacon } from "../src/web-vitals-beacon.js";

const known = new Set(["/admin", "/admin/ops"]);
const make = () => createAdminUiMetrics({ prefix: "ktx_ui", webVitalRoute: (path) => (known.has(path) ? path : null) });

describe("admin-metrics", () => {
  it("경로의 ID·쿼리를 줄인다", () => {
    expect(normalizeMetricRoute("/v1/jobs/123/runs/0b6a8c1e-1234-4abc-9def-0123456789ab?x=1")).toBe("/v1/jobs/:id/runs/:id");
    expect(normalizeMetricRoute("/v1/ops/timeline/01ARZ3NDEKTSV4RRFFQ69G5FAV")).toBe("/v1/ops/timeline/:id");
    expect(normalizeMetricRoute("")).toBe("/root");
  });

  it("요청과 upstream을 Prometheus 텍스트로 내보낸다", async () => {
    const metrics = make();
    metrics.recordProxyUpstream({ method: "get", backendRoute: "/v1/items/42", statusCode: 200, elapsedSeconds: 0.02 });
    const response = metrics.metricsResponse();
    expect(response.headers.get("content-type")).toBe(PROMETHEUS_CONTENT_TYPE);
    expect(response.headers.get("cache-control")).toBe("no-store");
    const text = await response.text();
    expect(text).toContain('ktx_ui_proxy_upstream_request_duration_seconds_bucket{method="GET",backend_route="/v1/items/:id",status_code="200",le="0.025"} 1');
    expect(metrics.render()).toContain('ktx_ui_http_requests_total{method="GET",route="/api/metrics",status_code="200"} 1');
  });

  it("Web Vitals beacon은 알려진 화면만 경로 라벨로 남기고 나머지는 /other로 묶는다", async () => {
    const metrics = make();
    const post = (body: unknown) => metrics.handleWebVitalBeacon(new Request("http://x/api/metrics/web-vitals", {
      method: "POST", body: JSON.stringify(body), headers: { "content-type": "application/json" },
    }));
    expect((await post({ name: "LCP", route: "/admin/ops", rating: "good", value: 1.2 })).status).toBe(204);
    expect((await post({ name: "EVIL", route: "/x/<script>", rating: "bad", value: 3 })).status).toBe(204);
    expect((await post({ name: "LCP", route: "/admin", value: -1 })).status).toBe(400);
    expect((await post({ name: "LCP", route: "/admin", value: 1, pad: "x".repeat(5000) })).status).toBe(400);
    expect((await post({ name: "CLS", route: "/admin", value: 1e9 })).status).toBe(400);
    const text = metrics.render();
    expect(text).toContain('ktx_ui_web_vitals_total{name="LCP",route="/admin/ops",rating="good"} 1');
    expect(text).toContain('ktx_ui_web_vitals_total{name="other",route="/other",rating="unknown"} 1');
    expect(text).not.toContain("script");
    expect(text).toContain('route="/api/metrics/web-vitals",status_code="400"');
    expect(text).toContain('ktx_ui_metrics_series_dropped_total{metric="ktx_ui_web_vital_value"} 0');
  });

  it("beacon 모양과 이름을 검사한다", () => {
    expect(parseWebVitalBeacon(null)).toBeNull();
    expect(parseWebVitalBeacon({ name: "CLS", route: "/", value: Number.POSITIVE_INFINITY })).toBeNull();
    expect(parseWebVitalBeacon({ name: "CLS", route: "/", value: 0.1 })).toMatchObject({ rating: "unknown" });
  });

  it("선언된 길이가 크면 본문을 읽지 않고 거절하고, 경로 판정이 던지면 /other로 묶는다", async () => {
    const metrics = createAdminUiMetrics({ prefix: "ktz_ui", webVitalRoute: () => { throw new Error("x"); } });
    const big = await metrics.handleWebVitalBeacon(new Request("http://x/b", {
      method: "POST", body: "{}", headers: { "content-length": "9999" },
    }));
    expect(big.status).toBe(400);
    expect(metrics.recordWebVital({ name: "INP", route: "/a", rating: "poor", value: 10 })).toBe(true);
    expect(metrics.render()).toContain('ktz_ui_web_vitals_total{name="INP",route="/other",rating="poor"} 1');
  });

  it("라벨 값의 따옴표·역슬래시·줄바꿈을 렌더에서 이스케이프한다", () => {
    const metrics = createAdminUiMetrics({ prefix: "kte_ui", webVitalRoute: () => null, backendRoute: () => 'a"b\\c\nd' });
    metrics.recordProxyUpstream({ method: "GET", backendRoute: "/x", statusCode: 200, elapsedSeconds: 0 });
    expect(metrics.render()).toContain('backend_route="a\\"b\\\\c\\nd"');
  });

  it("upstream 경로 정규화를 주입하고 상한 초과를 집계한다", () => {
    const metrics = createAdminUiMetrics({
      prefix: "kty_ui", webVitalRoute: () => null, maxSeries: 1, backendRoute: () => "/v1/fixed",
    });
    metrics.recordProxyUpstream({ method: "GET", backendRoute: "/v1/a/b", statusCode: 200, elapsedSeconds: 0.1 });
    metrics.recordProxyUpstream({ method: "POST", backendRoute: "/v1/a/b", statusCode: 200, elapsedSeconds: 0.1 });
    const text = metrics.render();
    expect(text).toContain('backend_route="/v1/fixed"');
    expect(text).toContain('kty_ui_metrics_series_dropped_total{metric="kty_ui_proxy_upstream_request_duration_seconds"} 1');
  });

  it("시계열 상한을 넘으면 새 시계열을 버리고 센다", () => {
    const counter = new CounterMetric({ name: "x_total", help: "h", labelNames: ["k"], maxSeries: 2 });
    expect(counter.inc({ k: "a" })).toBe(true);
    expect(counter.inc({ k: "b" })).toBe(true);
    expect(counter.inc({ k: "c" })).toBe(false);
    expect(counter.inc({ k: "a" })).toBe(true);
    expect(counter.dropped).toBe(1);
    expect(() => new CounterMetric({ name: "bad-name", help: "", labelNames: [] })).toThrow();
    expect(escapeLabelValue('a"b\\c\nd')).toBe('a\\"b\\\\c\\nd');
  });
});

describe("createWebVitalsBeacon", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("제외 경로에서는 보내지 않고 sendBeacon이 거절하면 fetch로 보낸다", () => {
    const sendBeacon = vi.fn(() => false);
    const fetchMock = vi.fn(() => Promise.resolve(new Response(null, { status: 204 })));
    vi.stubGlobal("fetch", fetchMock);
    Object.defineProperty(navigator, "sendBeacon", { value: sendBeacon, configurable: true });
    const report = createWebVitalsBeacon({ skipPaths: [window.location.pathname] });
    report({ name: "LCP", value: 1, rating: "good" });
    expect(sendBeacon).not.toHaveBeenCalled();
    const other = createWebVitalsBeacon({ endpoint: "/m", skipPaths: [] });
    other({ name: "LCP", value: 1, rating: "good" });
    expect(sendBeacon).toHaveBeenCalledWith("/m", expect.any(Blob));
    expect(fetchMock).toHaveBeenCalledWith("/m", expect.objectContaining({ method: "POST", keepalive: true }));
  });
});
