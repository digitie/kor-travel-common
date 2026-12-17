// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-geo@fa8f1e7b3bed32cb0712266b2ccbb2f51b10a2f4 kor-travel-geo-ui/lib/metrics.ts
// Derived-From: kor-travel-geo-ui/app/api/metrics/route.ts, kor-travel-geo-ui/app/api/metrics/web-vitals/route.ts (같은 커밋)
// Modified: 2026-12-17 — 지표 접두어와 Web Vitals 경로 허용 목록을 주입받고, 시계열 수 상한과 표준 Request/Response 처리기를 더했다.

/**
 * 서버 전용. Next 관리자 UI의 route handler 요청·BFF upstream 시간·브라우저 Web Vitals를
 * 프로세스 메모리에 모아 Prometheus 텍스트(0.0.4)로 내보낸다. 외부 의존 없이 표준
 * `Request`/`Response`만 쓰므로 `next`를 import하지 않는다.
 *
 * 브라우저가 보내는 값은 신뢰하지 않는다. 이름·평가는 닫힌 목록으로, 경로는 앱이 준
 * 허용 목록과 정규화로 줄이고, 지표마다 시계열 수 상한을 둔다.
 */

type Labels = Record<string, string>;

const METRIC_NAME_RE = /^[a-zA-Z_:][a-zA-Z0-9_:]*$/;
const LABEL_NAME_RE = /^[a-zA-Z_][a-zA-Z0-9_]*$/;

export const PROMETHEUS_CONTENT_TYPE = "text/plain; version=0.0.4; charset=utf-8";
export const REQUEST_DURATION_BUCKETS: readonly number[] = [0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10];
export const WEB_VITAL_BUCKETS: readonly number[] = [
  0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 100, 1_000, 10_000,
];
export const WEB_VITAL_NAMES: ReadonlySet<string> = new Set(["CLS", "FCP", "FID", "INP", "LCP", "TTFB"]);
export const WEB_VITAL_RATINGS: ReadonlySet<string> = new Set(["good", "needs-improvement", "poor"]);
/** 지표별 받아들이는 상한. CLS는 단위 없는 점수, 나머지는 밀리초다. 넘으면 조작·고장 값으로 보고 버린다. */
export const WEB_VITAL_MAX_VALUE: Readonly<Record<string, number>> = Object.freeze({
  CLS: 100, FCP: 600_000, FID: 600_000, INP: 600_000, LCP: 600_000, TTFB: 600_000, other: 600_000,
});
const METRIC_HTTP_METHODS = new Set(["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]);
const DEFAULT_MAX_SERIES = 2000;
const MAX_BEACON_BYTES = 4096;

function assertName(name: string, pattern: RegExp, kind: string) {
  if (!pattern.test(name)) throw new Error(`올바르지 않은 Prometheus ${kind} 이름: ${name}`);
}

export function escapeLabelValue(value: string): string {
  return value.replace(/\\/g, "\\\\").replace(/\n/g, "\\n").replace(/"/g, '\\"');
}

function renderLabels(labels: Labels): string {
  const entries = Object.entries(labels);
  if (entries.length === 0) return "";
  return `{${entries.map(([key, value]) => `${key}="${escapeLabelValue(value)}"`).join(",")}}`;
}

function formatValue(value: number): string {
  if (Number.isNaN(value)) return "NaN";
  if (value === Number.POSITIVE_INFINITY) return "+Inf";
  if (value === Number.NEGATIVE_INFINITY) return "-Inf";
  return String(value);
}

type MetricOptions = { name: string; help: string; labelNames: readonly string[]; maxSeries?: number };

abstract class SeriesMetric<S extends { labels: Labels }> {
  protected readonly samples = new Map<string, S>();
  readonly name: string;
  readonly help: string;
  readonly labelNames: readonly string[];
  private readonly maxSeries: number;
  /** 상한을 넘어 버린 관측 수. 경로 정규화가 새는지 알아차리는 신호다. */
  dropped = 0;

  constructor({ name, help, labelNames, maxSeries = DEFAULT_MAX_SERIES }: MetricOptions) {
    assertName(name, METRIC_NAME_RE, "지표");
    for (const label of labelNames) assertName(label, LABEL_NAME_RE, "라벨");
    this.name = name;
    this.help = help.replace(/\\/g, "\\\\").replace(/\n/g, "\\n");
    this.labelNames = [...labelNames];
    this.maxSeries = maxSeries;
  }

  protected abstract create(labels: Labels): S;

  protected sample(labels: Labels): S | null {
    const normalized = Object.fromEntries(this.labelNames.map((name) => [name, labels[name] ?? "unknown"]));
    const key = JSON.stringify(normalized);
    const existing = this.samples.get(key);
    if (existing) return existing;
    if (this.samples.size >= this.maxSeries) {
      this.dropped += 1;
      return null;
    }
    const created = this.create(normalized);
    this.samples.set(key, created);
    return created;
  }

  abstract render(): string[];
}

export class CounterMetric extends SeriesMetric<{ labels: Labels; value: number }> {
  protected create(labels: Labels) {
    return { labels, value: 0 };
  }

  inc(labels: Labels, amount = 1): boolean {
    if (!Number.isFinite(amount) || amount < 0) return false;
    const sample = this.sample(labels);
    if (!sample) return false;
    sample.value += amount;
    return true;
  }

  render(): string[] {
    return [
      `# HELP ${this.name} ${this.help}`,
      `# TYPE ${this.name} counter`,
      ...Array.from(this.samples.values(), (s) => `${this.name}${renderLabels(s.labels)} ${formatValue(s.value)}`),
    ];
  }
}

type HistogramSample = { labels: Labels; buckets: number[]; count: number; sum: number };

export class HistogramMetric extends SeriesMetric<HistogramSample> {
  readonly buckets: readonly number[];

  constructor(options: MetricOptions & { buckets: readonly number[] }) {
    super(options);
    if (options.labelNames.includes("le")) throw new Error("히스토그램 라벨에 le를 쓸 수 없습니다");
    const sorted = [...options.buckets].filter(Number.isFinite).sort((a, b) => a - b);
    this.buckets = sorted.filter((value, index) => index === 0 || value !== sorted[index - 1]);
  }

  protected create(labels: Labels): HistogramSample {
    return { labels, buckets: this.buckets.map(() => 0), count: 0, sum: 0 };
  }

  observe(labels: Labels, value: number): boolean {
    if (!Number.isFinite(value)) return false;
    const sample = this.sample(labels);
    if (!sample) return false;
    sample.count += 1;
    sample.sum += value;
    this.buckets.forEach((bucket, index) => {
      if (value <= bucket) sample.buckets[index] = (sample.buckets[index] ?? 0) + 1;
    });
    return true;
  }

  render(): string[] {
    const lines = [`# HELP ${this.name} ${this.help}`, `# TYPE ${this.name} histogram`];
    for (const sample of this.samples.values()) {
      this.buckets.forEach((bucket, index) => {
        lines.push(`${this.name}_bucket${renderLabels({ ...sample.labels, le: String(bucket) })} ${sample.buckets[index] ?? 0}`);
      });
      lines.push(`${this.name}_bucket${renderLabels({ ...sample.labels, le: "+Inf" })} ${sample.count}`);
      lines.push(`${this.name}_sum${renderLabels(sample.labels)} ${formatValue(sample.sum)}`);
      lines.push(`${this.name}_count${renderLabels(sample.labels)} ${sample.count}`);
    }
    return lines;
  }
}

export function renderPrometheusText(metrics: readonly { render(): string[] }[]): string {
  return [...metrics.flatMap((metric) => metric.render()), ""].join("\n");
}

function normalizeSegment(segment: string): string {
  if (/^[0-9a-f]{8}-[0-9a-f-]{27,}$/i.test(segment)) return ":id";
  // ULID(Crockford base32 26자)도 요청마다 달라진다.
  if (/^[0-9A-HJKMNP-TV-Z]{26}$/i.test(segment)) return ":id";
  if (/^\d+$/.test(segment)) return ":id";
  if (segment.length > 32 && /^[A-Za-z0-9_-]+$/.test(segment)) return ":id";
  return segment;
}

/** 경로의 UUID·ULID·숫자·긴 토큰 조각을 `:id`로 바꾼다. 쿼리와 조각은 버린다. 빈 경로는 `/root`. */
export function normalizeMetricRoute(path: string): string {
  const pathname = path.split(/[?#]/, 1)[0] ?? "";
  const parts = pathname.split("/").filter(Boolean);
  return `/${parts.map(normalizeSegment).join("/") || "root"}`;
}

export function normalizeMetricMethod(method: string): string {
  const normalized = method.toUpperCase();
  return METRIC_HTTP_METHODS.has(normalized) ? normalized : "other";
}

export type WebVitalSample = { name: string; route: string; rating: string; value: number };

/** 브라우저 beacon 본문을 검사한다. 모양이 틀리면 null. 이름·평가는 닫힌 목록 밖이면 묶는다. */
export function parseWebVitalBeacon(payload: unknown): WebVitalSample | null {
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) return null;
  const body = payload as Record<string, unknown>;
  if (typeof body.name !== "string" || typeof body.route !== "string" || typeof body.value !== "number") return null;
  if (!Number.isFinite(body.value) || body.value < 0) return null;
  return {
    name: WEB_VITAL_NAMES.has(body.name) ? body.name : "other",
    route: body.route.slice(0, 512),
    rating: typeof body.rating === "string" && WEB_VITAL_RATINGS.has(body.rating) ? body.rating : "unknown",
    value: body.value,
  };
}

export type AdminUiMetricsOptions = {
  /** 지표 이름 접두어. 예: `ktg_ui` → `ktg_ui_http_requests_total`. */
  prefix: string;
  /**
   * 정규화된 브라우저 경로를 라벨 값으로 바꾼다. 알려진 화면이면 그 경로(또는 `:id` 꼴)를,
   * 아니면 null을 돌려준다 — null은 `/other`로 묶여 임의 URL마다 시계열이 생기지 않는다.
   */
  webVitalRoute: (normalizedPath: string) => string | null;
  /** 지표마다 시계열 상한. 기본 2000. */
  maxSeries?: number;
  /** 서비스 이름 등 앱 이름표. Web Vitals 도움말에만 쓴다. */
  appLabel?: string;
  /**
   * BFF upstream 경로 라벨. 기본은 {@link normalizeMetricRoute}. 정규화가 못 줄이는 앱 고유 ID
   * 꼴(예: `/v1/ops/timeline/<키>`)은 여기서 접어야 시계열이 늘지 않는다.
   */
  backendRoute?: (path: string) => string;
};

async function readBoundedJson(request: Request, maxBytes: number): Promise<unknown> {
  const declared = Number(request.headers.get("content-length") ?? 0);
  if (declared > maxBytes) throw new Error("too large");
  const reader = request.body?.getReader();
  if (!reader) return JSON.parse(await request.text());
  const decoder = new TextDecoder();
  let total = 0;
  let text = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    total += value.byteLength;
    if (total > maxBytes) {
      await reader.cancel();
      throw new Error("too large");
    }
    text += decoder.decode(value, { stream: true });
  }
  return JSON.parse(text + decoder.decode());
}

/**
 * 앱 하나의 UI 지표 묶음을 만든다. 모듈 최상위에서 한 번 만들고 route handler들이 공유한다.
 *
 * ```ts
 * // lib/metrics.ts
 * export const uiMetrics = createAdminUiMetrics({ prefix: "ktg_ui", webVitalRoute: (p) => ROUTES.has(p) ? p : null });
 * // app/api/metrics/route.ts
 * export const GET = () => uiMetrics.metricsResponse();
 * // app/api/metrics/web-vitals/route.ts
 * export const POST = (request: Request) => uiMetrics.handleWebVitalBeacon(request);
 * ```
 */
export function createAdminUiMetrics({
  prefix, webVitalRoute, maxSeries, appLabel = "admin UI", backendRoute = normalizeMetricRoute,
}: AdminUiMetricsOptions) {
  const requestLabels = ["method", "route", "status_code"];
  const uiRequests = new CounterMetric({
    name: `${prefix}_http_requests_total`,
    help: "Next.js admin UI route handler requests by route, method, and status code.",
    labelNames: requestLabels, maxSeries,
  });
  const uiRequestDuration = new HistogramMetric({
    name: `${prefix}_http_request_duration_seconds`,
    help: "Next.js admin UI route handler duration in seconds.",
    labelNames: requestLabels, buckets: REQUEST_DURATION_BUCKETS, maxSeries,
  });
  const proxyUpstreamDuration = new HistogramMetric({
    name: `${prefix}_proxy_upstream_request_duration_seconds`,
    help: "Next.js admin UI backend proxy upstream fetch duration in seconds.",
    labelNames: ["method", "backend_route", "status_code"], buckets: REQUEST_DURATION_BUCKETS, maxSeries,
  });
  const webVitalsTotal = new CounterMetric({
    name: `${prefix}_web_vitals_total`,
    help: `Browser Web Vitals samples reported by the ${appLabel} by metric name, route, and rating.`,
    labelNames: ["name", "route", "rating"], maxSeries,
  });
  const webVitals = new HistogramMetric({
    name: `${prefix}_web_vital_value`,
    help: `Browser Web Vitals values reported by the ${appLabel}. Units follow each Web Vital metric.`,
    labelNames: ["name", "route", "rating"], buckets: WEB_VITAL_BUCKETS, maxSeries,
  });
  const all = [uiRequests, uiRequestDuration, proxyUpstreamDuration, webVitalsTotal, webVitals];
  const droppedName = `${prefix}_metrics_series_dropped_total`;
  assertName(droppedName, METRIC_NAME_RE, "지표");
  // 상한 때문에 버린 관측 수. 경로 정규화가 새는지 경보로 잡는다. 지표가 아니라 집계만 내보낸다.
  const seriesDropped = {
    render: () => [
      `# HELP ${droppedName} Observations dropped because a metric reached its series limit.`,
      `# TYPE ${droppedName} counter`,
      ...all.map((metric) => `${droppedName}${renderLabels({ metric: metric.name })} ${metric.dropped}`),
    ],
  };

  function recordRequest(input: { method: string; route: string; statusCode: number; elapsedSeconds: number }) {
    const labels = {
      method: normalizeMetricMethod(input.method),
      route: normalizeMetricRoute(input.route),
      status_code: String(input.statusCode),
    };
    uiRequests.inc(labels);
    uiRequestDuration.observe(labels, input.elapsedSeconds);
  }

  function recordProxyUpstream(input: { method: string; backendRoute: string; statusCode: number; elapsedSeconds: number }) {
    let route: string;
    try {
      route = backendRoute(input.backendRoute);
    } catch {
      route = "/other";
    }
    proxyUpstreamDuration.observe({
      method: normalizeMetricMethod(input.method),
      backend_route: route,
      status_code: String(input.statusCode),
    }, input.elapsedSeconds);
  }

  function recordWebVital(sample: WebVitalSample): boolean {
    const name = WEB_VITAL_NAMES.has(sample.name) ? sample.name : "other";
    const max = WEB_VITAL_MAX_VALUE[name] ?? WEB_VITAL_MAX_VALUE.other ?? 600_000;
    if (!Number.isFinite(sample.value) || sample.value < 0 || sample.value > max) return false;
    let route: string | null;
    try {
      route = webVitalRoute(normalizeMetricRoute(sample.route));
    } catch {
      route = null;
    }
    const labels = {
      name,
      route: route ?? "/other",
      rating: WEB_VITAL_RATINGS.has(sample.rating) ? sample.rating : "unknown",
    };
    // 히스토그램이 받아들인 표본만 센다. 상한에 걸려도 두 지표의 시계열이 어긋나지 않는다.
    if (!webVitals.observe(labels, sample.value)) return false;
    webVitalsTotal.inc(labels);
    return true;
  }

  function render(): string {
    return renderPrometheusText([...all, seriesDropped]);
  }

  /** 자기 요청도 계측하는 GET 처리기. 접근 제한(세션·내부망)은 앱 middleware가 맡는다. */
  function metricsResponse(route = "/api/metrics"): Response {
    const startedAt = performance.now();
    let statusCode = 500;
    try {
      const response = new Response(render(), {
        headers: { "content-type": PROMETHEUS_CONTENT_TYPE, "cache-control": "no-store" },
      });
      statusCode = response.status;
      return response;
    } finally {
      recordRequest({ method: "GET", route, statusCode, elapsedSeconds: (performance.now() - startedAt) / 1000 });
    }
  }

  /** `POST` beacon 처리기. 성공 204, 형식 오류·크기 초과 400. 본문은 4KiB까지만 읽는다. */
  async function handleWebVitalBeacon(request: Request, route = "/api/metrics/web-vitals"): Promise<Response> {
    const startedAt = performance.now();
    let statusCode = 204;
    try {
      const sample = parseWebVitalBeacon(await readBoundedJson(request, MAX_BEACON_BYTES));
      if (!sample || !recordWebVital(sample)) statusCode = 400;
    } catch {
      statusCode = 400;
    } finally {
      recordRequest({ method: "POST", route, statusCode, elapsedSeconds: (performance.now() - startedAt) / 1000 });
    }
    return new Response(null, { status: statusCode, headers: { "cache-control": "no-store" } });
  }

  return {
    recordRequest, recordProxyUpstream, recordWebVital, render, metricsResponse, handleWebVitalBeacon,
    metrics: { uiRequests, uiRequestDuration, proxyUpstreamDuration, webVitalsTotal, webVitals },
  };
}
