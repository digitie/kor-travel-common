// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 파이프라인 운영 화면들이 함께 쓰는 부품(설계 docs/architecture/ops-console.md §2.2·§4.2·§4.9).
// - 동작 실행은 앱이 주입한다(`OpsActionHandlers`). 화면은 서버가 내려 준 `allowed_actions`만 그린다.
// - 원천 상태(`meta.sources`)는 카드·화면 단위로 "확인 불가"·"오래됨"을 보이고 값을 지어내지 않는다.
// - 코드 값(트리거 종류·정체 추정·이유 코드)은 표의 문구로 바꾸고, 모르는 값은 일반 문구 + 코드로 보인다.
"use client";

import * as React from "react";
import type { OpsActionTarget, OpsAllowedAction, OpsMeta, OpsSourceStatus } from "./ops-contract.gen.js";
import { ActionButton, newActionId, type OpsActionRunRequest, type OpsActionRunResponse } from "./ops-action-button.js";
import type { OpsActionResolve } from "./ops-action-resolve.js";
import { OpsToneBadge, useOpsStatusRegistry } from "./ops-badges.js";
import { useOpsActionStateStore } from "./ops-action-state.js";
import { KstTime } from "./ops-time.js";
import { redactText } from "./ops-redaction.js";
import type { OpsTone } from "./ops-status.js";
import { RequestIdNote } from "./request-id-note.js";
import { splitRequestId } from "./request-id.js";
import { Button } from "./button.js";
import { cn } from "./utils.js";

// ── 동작 ────────────────────────────────────────────────────────────────

/** 앱이 받는 동작 요청: `ActionButton` 요청 + 대상 + 매개변수(`params`). 헤더 `Idempotency-Key` = `actionId`. */
export type OpsScreenActionRequest = OpsActionRunRequest & { target: OpsActionTarget; params?: Record<string, unknown> };

/** 화면에 주입하는 동작 처리기. 네트워크 오류는 throw로 알린다(같은 키로 다시 보낼 수 있게). */
export type OpsActionHandlers = {
  run: (request: OpsScreenActionRequest) => Promise<OpsActionRunResponse>;
  /** `GET {ops}/actions/{action_id}`. */
  checkStatus: (actionId: string) => Promise<OpsActionRunResponse>;
  /** 결과를 받은 뒤(예: accepted면 스냅샷 다시 읽기). */
  onResult?: (response: OpsActionRunResponse, request: { actionId: string; action: string; target: OpsActionTarget; dryRun: boolean }) => void;
  /** 동작 이름. 기본은 `opsActionLabel`(서버 `label_key`가 있으면 그 키를 먼저 넘긴다). */
  label?: (allowed: OpsAllowedAction) => string | undefined;
  /** 결과 미상 운영자 확정(`POST {ops}/actions/{id}/resolve`). 주면 결과 미확정 상태에서 확정 대화가 보인다. */
  resolve?: OpsActionResolve;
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
  "schedule.set_cron": "cron 변경",
  "schedule.clear_cron": "cron 기본값으로 되돌리기",
  "location.reload": "코드 위치 다시 읽기",
  "failure.ack": "확인 처리",
  "failure.mute": "음소거",
  "failure.unmute": "음소거 해제",
  "dataset.refresh": "지금 갱신",
  "dataset.policy_update": "정책 저장",
  "request.create": "갱신 요청 만들기",
  "request.cancel": "작업 취소",
  "request.dispatch": "지금 실행",
};

/** 동작 이름. 표에 없으면 일반 문구 + 동작 코드(원문만 단독으로 보이지 않는다). */
export function opsActionLabel(action: string): string {
  return Object.hasOwn(OPS_ACTION_LABELS, action) ? (OPS_ACTION_LABELS[action] as string) : `동작 실행(${action})`;
}

/**
 * 서버가 내려 준 동작 하나의 버튼. 매개변수(`params`)는 사용자 의도(멱등 키) 하나당 처음 보낼 때 고정한다 —
 * 같은 키로 다시 보낼 때 본문이 바뀌면 서버가 `IDEMPOTENCY_KEY_MISMATCH`로 거절하기 때문이다(§4.9).
 */
/** 화면 저장소의 동작 상태 key(대상·동작·dry-run 여부마다 하나). */
export function opsActionStateKey(target: OpsActionTarget, action: string, dryRun?: boolean, scope?: string): string {
  return JSON.stringify([scope ?? "", target.kind, target.id, action, Boolean(dryRun)]);
}

export function OpsScreenAction({ allowed, target: rowTarget, handlers, params, label, description, dryRun, disabledReasonDisplay, onResult, stateScope, renderOutcome, initialParams, previewAllowed, className }: {
  allowed: OpsAllowedAction;
  /** 행 대상. 서버 항목에 `target`이 있으면 그쪽이 우선이다(parity §3.1 대상 재정의). */
  target: OpsActionTarget;
  handlers: OpsActionHandlers;
  params?: Record<string, unknown>;
  label?: string;
  description?: React.ReactNode;
  dryRun?: boolean;
  disabledReasonDisplay?: "visible" | "sr-only";
  /** 화면 내부용 결과 콜백(앱 `handlers.onResult`보다 먼저 부른다). */
  onResult?: (response: OpsActionRunResponse) => void;
  /** 상태 key를 더 좁히는 범위(예: 코드 위치 — 같은 이름의 대상이 여러 위치에 있을 때). */
  stateScope?: string;
  /** 확정 결과 뒤에 붙일 내용(dry-run 계획·생성된 작업 링크 등). */
  renderOutcome?: (response: OpsActionRunResponse) => React.ReactNode;
  /** 명세 입력 칸 초깃값. */
  initialParams?: Readonly<Record<string, unknown>> | null;
  /** 같은 동작의 미리보기 항목(`dry_run: true`). 주면 확인 대화 안에서 같은 입력으로 미리 본다. */
  previewAllowed?: OpsAllowedAction | null;
  className?: string;
}) {
  const target = allowed.target ?? rowTarget;
  const store = useOpsActionStateStore();
  const local = React.useRef(new Map<string, Record<string, unknown> | undefined>());
  const paramsRef = React.useRef(params);
  React.useEffect(() => {
    paramsRef.current = params;
  });
  const name = label ?? handlers.label?.(allowed) ?? opsActionLabel(allowed.action);
  const stateKey = opsActionStateKey(target, allowed.action, dryRun, stateScope);
  // 멱등 키 하나의 params는 처음 보낸 값으로 고정한다. 저장소가 있으면 행이 다시 그려져도 남는다.
  const pin = (actionId: string): Record<string, unknown> | undefined => {
    const draftKey = `params:${actionId}`;
    if (store) {
      const pinned = store.getDraft(draftKey) as { value: Record<string, unknown> | undefined } | undefined;
      if (pinned) return pinned.value;
      store.setDraft(draftKey, { value: paramsRef.current });
      return paramsRef.current;
    }
    if (!local.current.has(actionId)) local.current.set(actionId, paramsRef.current);
    return local.current.get(actionId);
  };
  const run = (request: OpsActionRunRequest) => {
    // 화면 params(행 문맥)는 의도 하나당 처음 값으로 고정하고, 대화에서 입력한 params(의도에 이미 고정)를 그 위에 얹는다.
    const fixed = pin(request.actionId);
    const merged = fixed || request.params ? { ...(fixed ?? {}), ...(request.params ?? {}) } : undefined;
    const full: OpsScreenActionRequest = { ...request, target };
    if (merged !== undefined) full.params = merged;
    return handlers.run(full);
  };
  const previewTarget = previewAllowed?.target ?? rowTarget;
  const preview = previewAllowed ? {
    disabledReason: previewAllowed.disabled_reason ?? null,
    render: renderOutcome,
    run: (dialogParams: Record<string, unknown> | null) => {
      const merged = { ...(paramsRef.current ?? {}), ...(dialogParams ?? {}) };
      const request: OpsScreenActionRequest = { action: previewAllowed.action, actionId: newActionId(), dry_run: true, target: previewTarget };
      if (Object.keys(merged).length) request.params = merged;
      return handlers.run(request);
    },
  } : null;
  return (
    <ActionButton allowed={allowed} label={name} run={run} checkStatus={handlers.checkStatus} description={description}
      dryRun={dryRun} stateKey={stateKey} disabledReasonDisplay={disabledReasonDisplay} className={className}
      renderOutcome={renderOutcome} initialParams={initialParams} preview={preview} resolve={handlers.resolve}
      onResult={(response, actionId) => {
        // 확정된 의도의 고정 params는 더 쓰지 않는다(저장소가 끝없이 자라지 않게).
        if (response.result !== "unknown") store?.deleteDraft(`params:${actionId}`);
        onResult?.(response);
        handlers.onResult?.(response, { actionId, action: allowed.action, target, dryRun: Boolean(dryRun) });
      }} />
  );
}

/** 동작 목록. `only`를 주면 그 동작만, 순서는 서버 목록 순서. 목록에 없는 동작은 그리지 않는다. */
export function OpsActionBar({ actions, target, handlers, only, exclude, params, describe, stateScope, renderOutcome, initialParams, className }: {
  actions: readonly OpsAllowedAction[] | null | undefined;
  target: OpsActionTarget;
  handlers: OpsActionHandlers | undefined;
  only?: readonly string[];
  exclude?: readonly string[];
  params?: (action: string) => Record<string, unknown> | undefined;
  describe?: (action: string) => React.ReactNode;
  stateScope?: string;
  /** 동작별 확정 결과 뒤 내용(dry-run 계획·생성된 작업 링크 등). */
  renderOutcome?: (allowed: OpsAllowedAction, response: OpsActionRunResponse) => React.ReactNode;
  /** 동작별 명세 입력 칸 초깃값. */
  initialParams?: (action: string) => Readonly<Record<string, unknown>> | null | undefined;
  className?: string;
}) {
  if (!handlers || !actions?.length) return null;
  const onlySet = only ? new Set(only) : null;
  const excludeSet = new Set(exclude ?? []);
  const shown = actions.filter((a) => (!onlySet || onlySet.has(a.action)) && !excludeSet.has(a.action));
  // 입력 명세가 있는 동작의 미리보기 항목은 실제 실행 대화 안으로 합친다(같은 입력으로 미리 보고 실행).
  const previewFor = new Map<string, OpsAllowedAction>();
  for (const a of shown) {
    if (a.dry_run && shown.some((b) => !b.dry_run && b.action === a.action && b.params?.length)) previewFor.set(a.action, a);
  }
  const visible = shown.filter((a) => !(a.dry_run && previewFor.has(a.action)));
  if (!visible.length) return null;
  return (
    <div role="group" aria-label="동작" data-slot="ops-action-bar" className={cn("flex flex-wrap items-start gap-2", className)}>
      {visible.map((allowed) => (
        <OpsScreenAction key={`${allowed.action}|${allowed.dry_run ? "dry" : "run"}`} allowed={allowed} target={target} handlers={handlers}
          dryRun={allowed.dry_run || undefined} label={allowed.dry_run ? `${opsActionLabel(allowed.action)} 미리보기(dry-run)` : undefined}
          stateScope={stateScope} params={params?.(allowed.action)} description={describe?.(allowed.action)}
          renderOutcome={renderOutcome ? (response) => renderOutcome(allowed, response) : undefined}
          initialParams={initialParams?.(allowed.action)}
          previewAllowed={allowed.dry_run ? null : previewFor.get(allowed.action) ?? null} />
      ))}
    </div>
  );
}

// ── 원천 상태(meta.sources) ─────────────────────────────────────────────

export type OpsSourceRollup = { status: "ok" | "stale" | "unavailable"; source: OpsSourceStatus | null };

const SOURCE_RANK = { ok: 0, stale: 1, unavailable: 2 } as const;

/**
 * 이름 목록에 해당하는 원천 중 가장 나쁜 상태. `sources`에 없는 원천은 그 응답에 섞이지 않은 것이라 정상으로 본다
 * (없음 ≠ 확인 불가, §4.7). 처음 보는 status 값은 확인 불가로 다룬다.
 */
export function rollupSources(sources: readonly OpsSourceStatus[] | null | undefined, names: readonly string[]): OpsSourceRollup {
  let worst: OpsSourceRollup = { status: "ok", source: null };
  const wanted = new Set(names);
  for (const source of sources ?? []) {
    if (!wanted.has(source.name)) continue;
    const status = Object.hasOwn(SOURCE_RANK, source.status) ? source.status : "unavailable";
    if (SOURCE_RANK[status] > SOURCE_RANK[worst.status]) worst = { status, source };
  }
  return worst;
}

/**
 * 목록이 비었을 때의 문구. 목록 원천이 확인 불가면 "없음"을 지어내지 않고 확인 불가 문구를 돌려준다(§2.1-3).
 * 오래됨이면 빈 목록이 낡았을 수 있어 그 사실을 붙인다.
 */
export function opsEmptyMessage(meta: OpsMeta | null | undefined, names: readonly string[], empty: string): string {
  const rolled = rollupSources(meta?.sources, names);
  if (rolled.status === "unavailable") return "원천을 확인하지 못해 목록을 표시하지 않습니다.";
  if (rolled.status === "stale") return `${empty} (원천 정보가 오래됐습니다.)`;
  return empty;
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
        <span key={source.name} data-slot="ops-source-item" data-source={source.name} className="inline-flex min-w-0 max-w-full flex-wrap items-center gap-1 [overflow-wrap:anywhere]">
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

/** 오류 자리의 추가 표현(선택). 둘 다 React text로만 그린다. */
export type OpsScreenFallbackDetailProps = {
  /** 오류 제목(예: "작업 목록을 불러오지 못했습니다"). 있으면 `error`는 그 아래 본문이 된다. */
  title?: string | null;
  /**
   * 긴 상세(서버 사유·요청 번호 등 여러 줄). 접힌 "자세히" 안에 줄바꿈을 보존해 그린다. 앱이 이미 가린 값만 넘긴다 —
   * 그래도 비밀처럼 보이는 조각은 `redactText`로 한 번 더 가린다.
   */
  detail?: string | null;
};

/** 스냅샷이 없을 때의 자리. 로딩 중에는 가짜 값을 보이지 않는다(UX-G5.6). */
export function OpsScreenFallback({ loading, error, onRetry, slot, title, detail }: OpsScreenStateProps & OpsScreenFallbackDetailProps & { slot: string }) {
  if (error) {
    const extra = detail ? redactText(detail) : "";
    const { message, requestId } = splitRequestId(error);
    return (
      <div role="alert" data-slot={`${slot}-error`} className="grid gap-2 rounded-lg border border-kt-border p-4 text-sm">
        {title && <p data-slot={`${slot}-error-title`} className="font-medium text-destructive [overflow-wrap:anywhere]">{title}</p>}
        <div className="flex flex-wrap items-center gap-2">
          <span className={cn("min-w-0 [overflow-wrap:anywhere]", title ? "text-foreground" : "text-destructive")}>{redactText(message)}</span>
          {onRetry && <Button variant="outline" size="sm" onClick={onRetry}>다시 시도</Button>}
        </div>
        {requestId && <RequestIdNote id={requestId} />}
        {extra && (
          <details data-slot={`${slot}-error-detail`} className="min-w-0">
            <summary className="w-fit cursor-pointer content-center text-xs max-md:min-h-11 pointer-coarse:min-h-11 text-muted-foreground">자세히</summary>
            <pre className="mt-1 max-h-48 overflow-auto rounded-md bg-muted p-2 text-xs whitespace-pre-wrap [overflow-wrap:anywhere]">{extra}</pre>
          </details>
        )}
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
export type OpsHeadingLevel = 1 | 2 | 3 | 4 | 5 | 6;

/** 화면 제목의 heading 수준. 구역 제목은 이보다 한 단계 아래다(앱 페이지의 h1과 겹치지 않게). */
export const OpsHeadingBaseContext = React.createContext<OpsHeadingLevel>(1);

export function opsHeadingTag(level: number): "h1" | "h2" | "h3" | "h4" | "h5" | "h6" {
  return `h${Math.min(6, Math.max(1, Math.trunc(level)))}` as "h1" | "h2" | "h3" | "h4" | "h5" | "h6";
}

export function OpsSection({ title, slot, actions, children, className, headingLevel }: {
  title: string;
  slot: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
  /** 기본은 둘러싼 화면 제목(`OpsHeadingBaseContext`)보다 한 단계 아래. */
  headingLevel?: OpsHeadingLevel;
}) {
  const id = React.useId();
  const base = React.useContext(OpsHeadingBaseContext);
  const Heading = opsHeadingTag(headingLevel ?? base + 1);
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
/** 막대 폭. `sm`(기본 64px)·`md`(96px)·`lg`(160px)·`fill`(남은 폭 전부 — 표 칸·카드 폭에 맞출 때). */
export type OpsMeterWidth = "sm" | "md" | "lg" | "fill";

const OPS_METER_BAR_WIDTH: Readonly<Record<OpsMeterWidth, string>> = {
  sm: "w-16 shrink-0",
  md: "w-24 shrink-0",
  lg: "w-40 shrink-0",
  fill: "min-w-12 flex-1",
};

export function OpsMeter({ ratio, label, text, tone = "info", slot = "ops-meter", width = "sm", className }: {
  ratio: number | null | undefined;
  label: string;
  text: React.ReactNode;
  tone?: OpsTone;
  slot?: string;
  /** 막대 폭. 기본 `sm`(기존 64px). */
  width?: OpsMeterWidth;
  /** 바깥 칸 class(예: `w-full`). */
  className?: string;
}) {
  if (ratio === null || ratio === undefined || !Number.isFinite(ratio)) return <span data-slot={slot} data-empty="" className={className}>—</span>;
  const clamped = Math.min(1, Math.max(0, ratio));
  return (
    <span data-slot={slot} data-width={width} className={cn("inline-flex min-w-28 items-center gap-2", width === "fill" && "w-full", className)}>
      <meter aria-label={label} min={0} max={1} value={clamped} className="sr-only" />
      <span aria-hidden="true" className={cn("h-1.5 overflow-hidden rounded-full bg-muted", OPS_METER_BAR_WIDTH[width] ?? OPS_METER_BAR_WIDTH.sm)}>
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

/** `formatBytes` 선택. `base: 1024`는 2진(KiB·MiB — Docker 메모리 한도·디스크 용량처럼 2진으로 잡힌 값). */
export type FormatBytesOptions = { base?: 1000 | 1024; digits?: number };

const SI_BYTE_UNITS = ["B", "KB", "MB", "GB", "TB"] as const;
const IEC_BYTE_UNITS = ["B", "KiB", "MiB", "GiB", "TiB"] as const;

/**
 * 바이트 → `2.1 GB`(기본 10진) 또는 `{ base: 1024 }`면 `2.0 GiB`. 숫자가 1000 이상이면 천 단위 쉼표를 넣는다
 * (`8,000.0 TB`, 2진의 `1,023.5 KiB`). 반올림해 다음 단위에 닿으면 올린다. 없으면 `—`.
 */
export function formatBytes(bytes: number | null | undefined, options: FormatBytesOptions = {}): string {
  if (bytes === null || bytes === undefined || !Number.isFinite(bytes) || bytes < 0) return "—";
  const base = options.base === 1024 ? 1024 : 1000;
  const units = base === 1024 ? IEC_BYTE_UNITS : SI_BYTE_UNITS;
  const digits = Math.min(3, Math.max(0, Math.trunc(options.digits ?? 1)));
  let value = bytes;
  let unit = 0;
  while (value >= base && unit < units.length - 1) {
    value /= base;
    unit += 1;
  }
  // 반올림 뒤 기준값에 닿으면(999,999 B → 1,000.0 KB) 한 단위 올린다.
  if (unit > 0 && unit < units.length - 1 && Number(value.toFixed(digits)) >= base) {
    value /= base;
    unit += 1;
  }
  const text = unit === 0
    ? Math.trunc(value).toLocaleString("en-US")
    : value.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
  return `${text} ${units[unit]}`;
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

/** 트리거 종류 문구(§3.2 트리거 분포: schedule·sensor·수동·재실행·운영 콘솔 동작). */
export const OPS_TRIGGER_LABELS: Readonly<Record<string, string>> = {
  schedule: "스케줄",
  sensor: "센서",
  manual: "수동",
  action: "운영 콘솔 동작",
  reexecution: "재실행",
};

/**
 * 띠·막대 목록의 roving tabindex(탭 정지 하나, 방향키로 이동). 목록의 링크(`a[data-roving]`)는 `tabIndex`를 마지막만 0으로
 * 그리고, 이 핸들러가 ←→·Home·End로 초점과 tabIndex를 옮긴다.
 */
export function opsRovingKeyDown(event: React.KeyboardEvent<HTMLElement>): void {
  const keys = ["ArrowLeft", "ArrowRight", "Home", "End"];
  if (!keys.includes(event.key)) return;
  const items = Array.from(event.currentTarget.querySelectorAll<HTMLElement>("[data-roving]"));
  if (!items.length) return;
  const current = items.indexOf(document.activeElement as HTMLElement);
  const last = items.length - 1;
  const next = event.key === "Home" ? 0 : event.key === "End" ? last
    : event.key === "ArrowLeft" ? Math.max(0, current - 1) : Math.min(last, current < 0 ? last : current + 1);
  event.preventDefault();
  items.forEach((item, index) => { item.tabIndex = index === next ? 0 : -1; });
  items[next]?.focus();
}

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
// 브라우저는 URL의 tab·줄바꿈을 지우고 `\`를 `/`로 읽으므로(`/\evil`, `/<tab>/evil` → protocol-relative) 제어 문자·`\`가
// 하나라도 있으면 거절한다.
function hasUnsafeHrefChar(href: string): boolean {
  for (const ch of href) {
    const code = ch.charCodeAt(0);
    if (code < 0x20 || code === 0x7f || ch === "\\") return true;
  }
  return false;
}
const SAFE_HREF = /^(?:\/(?!\/)|\.{1,2}\/|\?|#|https?:\/\/)/i;

/** 링크로 써도 되는 주소면 그대로, 아니면 null. */
export function opsSafeHref(href: string | null | undefined): string | null {
  return typeof href === "string" && !hasUnsafeHrefChar(href) && SAFE_HREF.test(href) ? href : null;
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
  return <a href={safe} aria-label={label} className={cn("underline-offset-2 hover:underline max-md:inline-block max-md:min-h-11 max-md:min-w-11 max-md:content-center pointer-coarse:inline-block pointer-coarse:min-h-11 pointer-coarse:min-w-11 pointer-coarse:content-center", className)}>{children}</a>;
}

/** 영구 거부와 자동 재접속을 구분한다. 서버 원문이나 임의 메시지는 표시하지 않는다. */
export function OpsLiveRejection({ reason, className, retry }: { retry?: () => void; reason?: string | null; className?: string }) {
  if (!reason?.startsWith("error:")) return null;
  if (retry && (reason === "error:SNAPSHOT_FAILED" || reason === "error:SNAPSHOT_INVALID")) {
    return <div role="status" data-slot="ops-live-rejected" className={cn("flex items-center gap-2 text-sm", className)}>
      최신 상태를 불러오지 못했습니다.
      <Button size="xs" variant="outline" onClick={retry}>다시 불러오기</Button>
    </div>;
  }
  const code = reason.slice(6);
  const label = /^[A-Z][A-Z0-9_]{0,47}$/.test(code) ? ` (${code})` : "";
  return (
    <p role="status" data-slot="ops-live-rejected" className={cn("text-xs text-muted-foreground", className)}>
      서버가 실시간 구독을 거절했습니다{label}. 최신 상태를 보려면 새로고침하세요.
    </p>
  );
}
