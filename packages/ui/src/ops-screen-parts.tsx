// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 파이프라인 운영 화면들이 함께 쓰는 부품(설계 docs/architecture/ops-console.md §2.2·§4.2·§4.9).
// - 동작 실행은 앱이 주입한다(`OpsActionHandlers`). 화면은 서버가 내려 준 `allowed_actions`만 그린다.
// - 원천 상태(`meta.sources`)는 카드·화면 단위로 "확인 불가"·"오래됨"을 보이고 값을 지어내지 않는다.
// - 코드 값(트리거 종류·정체 추정·이유 코드)은 표의 문구로 바꾸고, 모르는 값은 일반 문구 + 코드로 보인다.
"use client";

import * as React from "react";
import type { ActionTarget, AllowedAction, OpsMeta, SourceStatus } from "./ops-contract.gen.js";
import { ActionButton, type OpsActionRunRequest, type OpsActionRunResponse } from "./ops-action-button.js";
import { OpsToneBadge, useOpsStatusRegistry } from "./ops-badges.js";
import { KstTime } from "./ops-time.js";
import type { OpsTone } from "./ops-status.js";
import { Button } from "./button.js";
import { cn } from "./utils.js";

// ── 동작 ────────────────────────────────────────────────────────────────

/** 앱이 받는 동작 요청: `ActionButton` 요청 + 대상 + 매개변수(`params`). 헤더 `Idempotency-Key` = `actionId`. */
export type OpsScreenActionRequest = OpsActionRunRequest & { target: ActionTarget; params?: Record<string, unknown> };

/** 화면에 주입하는 동작 처리기. 네트워크 오류는 throw로 알린다(같은 키로 다시 보낼 수 있게). */
export type OpsActionHandlers = {
  run: (request: OpsScreenActionRequest) => Promise<OpsActionRunResponse>;
  /** `GET {ops}/actions/{action_id}`. */
  checkStatus: (actionId: string) => Promise<OpsActionRunResponse>;
  /** 결과를 받은 뒤(예: accepted면 스냅샷 다시 읽기). */
  onResult?: (response: OpsActionRunResponse, request: { actionId: string; action: string; target: ActionTarget }) => void;
  /** 동작 이름. 기본은 `opsActionLabel`(서버 `label_key`가 있으면 그 키를 먼저 넘긴다). */
  label?: (allowed: AllowedAction) => string | undefined;
};

/** 공용 동작 목록(§4.9)의 기본 이름. */
export const OPS_ACTION_LABELS: Readonly<Record<string, string>> = {
  "run.cancel": "실행 취소",
  "run.force_terminate": "강제 종료",
  "run.reexecute": "재실행",
  "run.reexecute_from_failure": "실패 지점부터 재실행",
  "job.launch": "실행 시작",
  "schedule.start": "스케줄 켜기",
  "schedule.stop": "스케줄 끄기",
  "schedule.reset": "코드 기본값으로 되돌리기",
  "sensor.start": "센서 켜기",
  "sensor.stop": "센서 끄기",
  "sensor.reset": "코드 기본값으로 되돌리기",
  "location.reload": "코드 위치 다시 읽기",
  "failure.ack": "확인 처리",
  "failure.mute": "음소거",
  "failure.unmute": "음소거 해제",
  "dataset.refresh": "지금 갱신",
};

/** 동작 이름. 표에 없으면 일반 문구 + 동작 코드(원문만 단독으로 보이지 않는다). */
export function opsActionLabel(action: string): string {
  return Object.hasOwn(OPS_ACTION_LABELS, action) ? (OPS_ACTION_LABELS[action] as string) : `동작 실행(${action})`;
}

/**
 * 서버가 내려 준 동작 하나의 버튼. 매개변수(`params`)는 사용자 의도(멱등 키) 하나당 처음 보낼 때 고정한다 —
 * 같은 키로 다시 보낼 때 본문이 바뀌면 서버가 `IDEMPOTENCY_KEY_MISMATCH`로 거절하기 때문이다(§4.9).
 */
export function OpsScreenAction({ allowed, target, handlers, params, label, description, dryRun, className }: {
  allowed: AllowedAction;
  target: ActionTarget;
  handlers: OpsActionHandlers;
  params?: Record<string, unknown>;
  label?: string;
  description?: React.ReactNode;
  dryRun?: boolean;
  className?: string;
}) {
  const sent = React.useRef(new Map<string, Record<string, unknown> | undefined>());
  const paramsRef = React.useRef(params);
  React.useEffect(() => {
    paramsRef.current = params;
  });
  const name = label ?? handlers.label?.(allowed) ?? opsActionLabel(allowed.action);
  const run = (request: OpsActionRunRequest) => {
    if (!sent.current.has(request.actionId)) sent.current.set(request.actionId, paramsRef.current);
    const fixed = sent.current.get(request.actionId);
    const full: OpsScreenActionRequest = { ...request, target };
    if (fixed !== undefined) full.params = fixed;
    return handlers.run(full);
  };
  return (
    <ActionButton allowed={allowed} label={name} run={run} checkStatus={handlers.checkStatus} description={description}
      dryRun={dryRun} className={className}
      onResult={(response, actionId) => handlers.onResult?.(response, { actionId, action: allowed.action, target })} />
  );
}

/** 동작 목록. `only`를 주면 그 동작만, 순서는 서버 목록 순서. 목록에 없는 동작은 그리지 않는다. */
export function OpsActionBar({ actions, target, handlers, only, exclude, params, describe, className }: {
  actions: readonly AllowedAction[] | null | undefined;
  target: ActionTarget;
  handlers: OpsActionHandlers | undefined;
  only?: readonly string[];
  exclude?: readonly string[];
  params?: (action: string) => Record<string, unknown> | undefined;
  describe?: (action: string) => React.ReactNode;
  className?: string;
}) {
  if (!handlers || !actions?.length) return null;
  const onlySet = only ? new Set(only) : null;
  const excludeSet = new Set(exclude ?? []);
  const visible = actions.filter((a) => (!onlySet || onlySet.has(a.action)) && !excludeSet.has(a.action));
  if (!visible.length) return null;
  return (
    <div role="group" aria-label="동작" data-slot="ops-action-bar" className={cn("flex flex-wrap items-start gap-2", className)}>
      {visible.map((allowed) => (
        <OpsScreenAction key={allowed.action} allowed={allowed} target={target} handlers={handlers}
          params={params?.(allowed.action)} description={describe?.(allowed.action)} />
      ))}
    </div>
  );
}

// ── 원천 상태(meta.sources) ─────────────────────────────────────────────

export type OpsSourceRollup = { status: "ok" | "stale" | "unavailable"; source: SourceStatus | null };

const SOURCE_RANK = { ok: 0, stale: 1, unavailable: 2 } as const;

/**
 * 이름 목록에 해당하는 원천 중 가장 나쁜 상태. `sources`에 없는 원천은 그 응답에 섞이지 않은 것이라 정상으로 본다
 * (없음 ≠ 확인 불가, §4.7). 처음 보는 status 값은 확인 불가로 다룬다.
 */
export function rollupSources(sources: readonly SourceStatus[] | null | undefined, names: readonly string[]): OpsSourceRollup {
  let worst: OpsSourceRollup = { status: "ok", source: null };
  const wanted = new Set(names);
  for (const source of sources ?? []) {
    if (!wanted.has(source.name)) continue;
    const status = Object.hasOwn(SOURCE_RANK, source.status) ? source.status : "unavailable";
    if (SOURCE_RANK[status] > SOURCE_RANK[worst.status]) worst = { status, source };
  }
  return worst;
}

/** 정상이 아닌 원천 목록(화면 상단 안내). 없으면 그리지 않는다. */
export function OpsSourceNotice({ meta, className }: { meta: OpsMeta | null | undefined; className?: string }) {
  const registry = useOpsStatusRegistry();
  const bad = (meta?.sources ?? []).filter((source) => source.status !== "ok");
  if (!bad.length) return null;
  return (
    <div role="status" data-slot="ops-source-notice" className={cn("flex flex-wrap items-center gap-2 rounded-lg border border-kt-border px-3 py-2 text-xs", className)}>
      <span className="text-muted-foreground">일부 원천을 확인하지 못했습니다. 해당 값은 비워 두었습니다.</span>
      {bad.map((source) => (
        <span key={source.name} data-slot="ops-source-item" data-source={source.name} className="inline-flex items-center gap-1">
          <span className="font-mono">{source.name}</span>
          <OpsToneBadge entry={registry.get("source", source.status)} data-value={source.status} />
          <span className="text-muted-foreground">확인 <KstTime value={source.checked_at} relative /></span>
        </span>
      ))}
    </div>
  );
}

/** 마지막 갱신 시각(`meta.generated_at`). */
export function OpsGeneratedAt({ meta }: { meta: OpsMeta | null | undefined }) {
  if (!meta?.generated_at) return null;
  return (
    <span data-slot="ops-generated-at" className="text-xs text-muted-foreground">
      기준 시각 <KstTime value={meta.generated_at} relative />
    </span>
  );
}

// ── 화면 상태(로딩·오류·빈 값) ──────────────────────────────────────────

export type OpsScreenStateProps = {
  loading?: boolean;
  /** 앱이 사람이 읽을 문구로 바꾼 오류. React text로만 그린다. */
  error?: string | null;
  onRetry?: () => void;
};

/** 스냅샷이 없을 때의 자리. 로딩 중에는 가짜 값을 보이지 않는다(UX-G5.6). */
export function OpsScreenFallback({ loading, error, onRetry, slot }: OpsScreenStateProps & { slot: string }) {
  if (error) {
    return (
      <div role="alert" data-slot={`${slot}-error`} className="flex flex-wrap items-center gap-2 rounded-lg border border-kt-border p-4 text-sm">
        <span className="text-destructive">{error}</span>
        {onRetry && <Button variant="outline" size="sm" onClick={onRetry}>다시 시도</Button>}
      </div>
    );
  }
  return (
    <div role="status" aria-busy={loading || undefined} data-slot={`${slot}-loading`} className="p-4 text-sm text-muted-foreground">
      {loading ? "불러오는 중…" : "—"}
    </div>
  );
}

/** 이름 있는 구역(제목 + 내용). 제목 수준은 화면이 정한다. */
export function OpsSection({ title, slot, actions, children, className, headingLevel = 2 }: {
  title: string;
  slot: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
  headingLevel?: 2 | 3;
}) {
  const id = React.useId();
  const Heading = headingLevel === 2 ? "h2" : "h3";
  return (
    <section aria-labelledby={id} data-slot={slot} className={cn("grid gap-3 rounded-lg border border-kt-border p-4", className)}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Heading id={id} className="text-base font-medium">{title}</Heading>
        {actions}
      </div>
      {children}
    </section>
  );
}

/** 이름-값 목록(dl). 값이 null·undefined·빈 문자열이면 `—`. */
export function OpsFacts({ items, className, slot = "ops-facts" }: {
  items: ReadonlyArray<readonly [string, React.ReactNode]>;
  className?: string;
  slot?: string;
}) {
  return (
    <dl data-slot={slot} className={cn("grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1.5 text-sm", className)}>
      {items.map(([term, value]) => (
        <React.Fragment key={term}>
          <dt className="text-muted-foreground">{term}</dt>
          <dd className="min-w-0 break-words">{value === null || value === undefined || value === "" ? "—" : value}</dd>
        </React.Fragment>
      ))}
    </dl>
  );
}

// ── 막대·tone ───────────────────────────────────────────────────────────

/** 레지스트리 tone → 막대·칸 채움 색(작은 표면 한정, UX-G5.5). */
export const OPS_TONE_FILL: Readonly<Record<OpsTone, string>> = {
  neutral: "bg-muted-foreground/40",
  info: "bg-kt-info",
  success: "bg-kt-success",
  warning: "bg-kt-warning",
  destructive: "bg-destructive",
};

/** 비율 막대(0~1). 값이 없으면 `—`. 텍스트 값을 함께 보인다(색 단독 의미 금지). */
export function OpsMeter({ ratio, label, text, tone = "info", slot = "ops-meter" }: {
  ratio: number | null | undefined;
  label: string;
  text: React.ReactNode;
  tone?: OpsTone;
  slot?: string;
}) {
  if (ratio === null || ratio === undefined || !Number.isFinite(ratio)) return <span data-slot={slot} data-empty="">—</span>;
  const clamped = Math.min(1, Math.max(0, ratio));
  return (
    <span data-slot={slot} className="inline-flex min-w-28 items-center gap-2">
      <meter aria-label={label} min={0} max={1} value={clamped} className="sr-only" />
      <span aria-hidden="true" className="h-1.5 w-16 shrink-0 overflow-hidden rounded-full bg-muted">
        <span className={cn("block h-full rounded-full", OPS_TONE_FILL[tone])} style={{ width: `${clamped * 100}%` }} />
      </span>
      <span className="text-xs tabular-nums">{text}</span>
    </span>
  );
}

/** 0~1 비율 → `95.2%`. 없으면 `—`. */
export function formatRatio(ratio: number | null | undefined, digits = 1): string {
  if (ratio === null || ratio === undefined || !Number.isFinite(ratio)) return "—";
  return `${(ratio * 100).toFixed(digits)}%`;
}

/** 바이트 → `2.1 GB`(10진). 없으면 `—`. */
export function formatBytes(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined || !Number.isFinite(bytes) || bytes < 0) return "—";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let value = bytes;
  let unit = 0;
  while (value >= 1000 && unit < units.length - 1) {
    value /= 1000;
    unit += 1;
  }
  return `${unit === 0 ? value : value.toFixed(1)} ${units[unit]}`;
}

/** 정수 표기(천 단위 쉼표). 없으면 `—`. */
export function formatCount(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return value.toLocaleString("ko-KR");
}

/** 코드 → 문구 표 조회. 없으면 일반 문구 + 코드. */
export function codeLabel(table: Readonly<Record<string, string>>, code: string | null | undefined, fallback = "기타"): string {
  if (!code) return "—";
  return Object.hasOwn(table, code) ? (table[code] as string) : `${fallback}(${code})`;
}

/** 트리거 종류 문구(§3.2 트리거 분포: schedule·sensor·수동·재실행). */
export const OPS_TRIGGER_LABELS: Readonly<Record<string, string>> = {
  schedule: "스케줄",
  sensor: "센서",
  manual: "수동",
  reexecution: "재실행",
};

/** job_key 등 식별자를 그대로 보이는 기본 이름 함수(안정 참조). */
export function identityLabel(key: string): string {
  return key;
}

/** 1초 시계(ms). 꺼져 있으면 null — 서버 렌더·hydration과 같은 값을 그린다. */
export function useSecondTicker(enabled: boolean): number | null {
  const [now, setNow] = React.useState<number | null>(null);
  React.useEffect(() => {
    if (!enabled) {
      setNow(null);
      return;
    }
    setNow(Date.now());
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [enabled]);
  return now;
}

// 앱 href 빌더가 준 주소 중 상대 경로·query·fragment·http(s)만 링크로 쓴다(`javascript:` 등 차단).
const SAFE_HREF = /^(?:\/(?!\/)|\.{1,2}\/|\?|#|https?:\/\/)/i;

/** 링크로 써도 되는 주소면 그대로, 아니면 null. */
export function opsSafeHref(href: string | null | undefined): string | null {
  return typeof href === "string" && SAFE_HREF.test(href) ? href : null;
}

/** 링크 또는 텍스트. href 빌더가 없거나 안전하지 않은 주소면 텍스트만. */
export function OpsLink({ href, children, className, label }: {
  href: string | null | undefined;
  children: React.ReactNode;
  className?: string;
  label?: string;
}) {
  const safe = opsSafeHref(href);
  if (!safe) return <span className={className}>{children}</span>;
  return <a href={safe} aria-label={label} className={cn("underline-offset-2 hover:underline", className)}>{children}</a>;
}
