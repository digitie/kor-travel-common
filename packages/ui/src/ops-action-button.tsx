// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 서버가 판정한 동작(`OpsAllowedAction`) 하나의 버튼(설계 §4.3·§4.9).
// - `disabled_reason`이 있으면 보이되 비활성이고 이유 문구를 `aria-describedby`로 잇는다.
// - 멱등 키(`actionId`, 헤더 `Idempotency-Key`)는 사용자 의도 하나당 한 번 만든다. 네트워크 오류·`unknown`
//   뒤의 재시도는 같은 키·같은 본문을 다시 보내고, 확정 결과(accepted·unchanged·blocked·rejected) 뒤에만
//   다음 의도에 새 키를 쓴다(openapi S6).
// - 스냅샷 토큰(`snapshotVersion`, 화면이 `meta.generated_at` 등으로 내려 줌)이 있으면 `accepted` 뒤 같은 토큰·같은
//   `allowed` 내용인 동안 "반영 대기"로 막는다. 새 스냅샷(토큰 변화)이나 동작 항목 내용 변화로 풀린다(낡은 목록으로 같은
//   동작을 새 키로 두 번 보내지 않게). 객체 참조로 비교하지 않는다. 토큰이 없으면 잠그지 않는다(예전 동작). dry-run은 제외.
//   토큰이 바뀐 뒤에는 앞 스냅샷의 성공 결과(accepted·unchanged) 문구를 지운다. 막힘·거부·결과 확인 필요는 다음 시도까지 남긴다.
// - `stateKey`와 `OpsActionStateProvider`가 있으면 의도·결과를 화면 저장소에 둔다(가상 스크롤로 행이 다시 그려져도 남는다).
"use client";

import * as React from "react";
import type { OpsActionOutcome, OpsActionParam, OpsAllowedAction } from "./ops-contract.gen.js";
import { useOpsStatusRegistry, OpsToneBadge } from "./ops-badges.js";
import { ConfirmAction, type ConfirmActionProps, type ConfirmPayload } from "./ops-confirm.js";
import { ResolveActionDialog, type OpsActionResolve } from "./ops-action-resolve.js";
import { disabledReasonLabel } from "./ops-status.js";
import {
  useOpsActionEntry, useOpsSnapshotVersion, type OpsActionEntry, type OpsSnapshotVersion, type OpsActionIntentRequest, type OpsActionIntentResponse, type OpsActionAttemptOutcome,
} from "./ops-action-state.js";
import { Button } from "./button.js";
import { cn } from "./utils.js";

export type ActionResult = OpsActionOutcome["result"];

export type OpsActionRunRequest = OpsActionIntentRequest;

export type OpsActionRunResponse = OpsActionIntentResponse;

export type ActionButtonProps = {
  allowed: OpsAllowedAction;
  label: string;
  /** 동작 요청. 네트워크 오류는 throw로 알린다(같은 키로 다시 보낼 수 있게). */
  run: (request: OpsActionRunRequest) => Promise<OpsActionRunResponse>;
  /** `unknown` 결과 확인(`GET {ops}/actions/{action_id}`). 확정되기 전에는 새 요청을 만들지 않으므로 필수다. */
  checkStatus:(actionId: string) => Promise<OpsActionRunResponse>;
  description?: React.ReactNode;
  dryRun?: boolean;
  onResult?: (response: OpsActionRunResponse, actionId: string) => void;
  /** 화면 저장소 key(`OpsActionStateProvider` 안에서만 쓴다). 대상·동작마다 유일해야 한다. */
  stateKey?: string;
  /** 스냅샷 토큰. 주지 않으면 `OpsActionStateProvider`의 값, 둘 다 없으면 반영 대기 잠금을 쓰지 않는다. */
  snapshotVersion?: OpsSnapshotVersion;
  /** 비활성 이유를 보일지. `sr-only`는 같은 이유가 옆 버튼에 이미 보일 때 쓴다(접근성 설명은 유지). */
  disabledReasonDisplay?: "visible" | "sr-only";
  /** 결과 뒤에 붙일 내용(예: dry-run 계획, 생성된 작업 링크). 확정 결과(`result`)일 때만 부른다. */
  renderOutcome?: (response: OpsActionRunResponse) => React.ReactNode;
  /** 확인 대화 안 미리보기(같은 입력, parity §3.1). */
  preview?: ConfirmActionProps["preview"];
  /** 결과 미상일 때 운영자 확정(대상 상태를 직접 확인한 결과 기록). 주면 "운영자 확인 처리"가 보인다. */
  resolve?: OpsActionResolve;
  className?: string;
};

const TERMINAL: ReadonlySet<ActionResult> = new Set(["accepted", "unchanged", "blocked", "rejected"]);

/** 의도 하나의 수명: 확정 전에는 같은 요청(같은 키·본문)만 다시 보낸다. */
/** 동작 항목 내용 비교 키(참조가 아니라 내용). */
function allowedKey(allowed: OpsAllowedAction): string {
  return JSON.stringify([allowed.action, allowed.tier, allowed.disabled_reason ?? null, allowed.confirm_phrase ?? null, allowed.label_key ?? null,
    allowed.target ?? null, allowed.params ?? null]);
}

/** 의도 하나의 수명: 확정 전에는 같은 요청(같은 키·본문)만 다시 보낸다. */
function useActionIntent(allowed: OpsAllowedAction, dryRun: boolean, stateKey: string | undefined, version: OpsSnapshotVersion | undefined,
  run: ActionButtonProps["run"], checkStatus: ActionButtonProps["checkStatus"], onResult: ActionButtonProps["onResult"]) {
  const [entry, update] = useOpsActionEntry(stateKey);
  const versionRef = React.useRef(version);
  React.useEffect(() => {
    versionRef.current = version;
  });

  const attempt = async (request: OpsActionRunRequest, call: () => Promise<OpsActionRunResponse>) => {
    update((prev) => ({ ...prev, intent: request, pending: true }));
    try {
      const response = await call();
      const at = versionRef.current;
      update((prev): OpsActionEntry => ({
        ...prev,
        intent: TERMINAL.has(response.result) ? null : request,
        pending: false,
        outcome: { kind: "result", response },
        outcomeVersion: at,
        acceptedLock: response.result === "accepted" && !dryRun && at !== undefined
          ? { version: at, allowedKey: allowedKey(allowed) } : prev.acceptedLock,
      }));
      onResult?.(response, request.actionId);
    } catch {
      update((prev) => ({ ...prev, pending: false, outcome: { kind: "network" } }));
    }
  };

  const lock = entry.acceptedLock;
  const awaitingRefresh = !dryRun && version !== undefined && lock !== null && lock.version === version && lock.allowedKey === allowedKey(allowed);
  // 토큰이 바뀐 뒤의 성공 결과(accepted·unchanged)는 새 스냅샷이 반영했으므로 지운다. 막힘·거부(이유 문구)·결과 확인
  // 필요·네트워크 오류는 사람이 읽고 고쳐야 하므로 그 항목의 다음 시도까지 남긴다(재조회로 바로 사라지지 않게).
  const settledOk = entry.outcome?.kind === "result" && (entry.outcome.response.result === "accepted" || entry.outcome.response.result === "unchanged");
  const staleOutcome = version !== undefined && entry.intent === null && !entry.pending && settledOk && entry.outcomeVersion !== version;
  return {
    ...entry,
    outcome: staleOutcome ? null : entry.outcome,
    awaitingRefresh,
    send: (request: OpsActionRunRequest) => attempt(request, () => run(request)),
    check: (request: OpsActionRunRequest) => attempt(request, () => checkStatus(request.actionId)),
  };
}

function ActionStatus({ id, outcome, dryRun, awaitingRefresh }: { id: string; outcome: OpsActionAttemptOutcome; dryRun: boolean; awaitingRefresh: boolean }) {
  const registry = useOpsStatusRegistry();
  if (outcome.kind === "network") {
    return (
      <span id={id} role="status" data-slot="ops-action-status" className="text-xs text-kt-warning">
        요청을 보내지 못했습니다. 다시 시도하면 같은 요청으로 보냅니다.
      </span>
    );
  }
  const { result, reason_code: reasonCode } = outcome.response;
  const showReason = Boolean(reasonCode) && (result === "blocked" || result === "rejected");
  if (dryRun && (result === "accepted" || result === "unchanged")) {
    return (
      <span id={id} role="status" data-slot="ops-action-status" data-dry-run="" className="text-xs text-muted-foreground">
        미리보기 완료 — 효과 없음
      </span>
    );
  }
  return (
    <span id={id} role="status" data-slot="ops-action-status" className="inline-flex items-center gap-2 text-xs">
      <OpsToneBadge entry={registry.get("action_result", result)} slot="ops-action-result" data-value={result} />
      {showReason && <span className="text-muted-foreground">{disabledReasonLabel(reasonCode)}</span>}
      {awaitingRefresh && <span data-slot="ops-action-awaiting-refresh" className="text-muted-foreground">반영 대기 — 새 상태를 불러오면 다시 쓸 수 있습니다.</span>}
    </span>
  );
}

/** UUID v4. `crypto.randomUUID`가 없는 비보안 컨텍스트(http 내부망)에서는 `getRandomValues`로 만든다. */
export function newActionId(): string {
  const c = globalThis.crypto;
  if (typeof c?.randomUUID === "function") return c.randomUUID();
  const bytes = c.getRandomValues(new Uint8Array(16));
  bytes[6] = ((bytes[6] ?? 0) & 0x0f) | 0x40;
  bytes[8] = ((bytes[8] ?? 0) & 0x3f) | 0x80;
  const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

function DisabledReason({ id, code, display }: { id: string; code: string; display: "visible" | "sr-only" }) {
  return (
    <span id={id} data-slot="ops-action-disabled-reason" className={display === "sr-only" ? "sr-only" : "text-xs text-muted-foreground"}>
      {disabledReasonLabel(code)}
    </span>
  );
}

/** 확정되지 않은 의도의 후속 버튼(같은 요청 다시 보내기·결과 확인). */
function UnresolvedControls({ unresolved, canCheck, send, check }: {
  unresolved: OpsActionRunRequest | null;
  canCheck: boolean;
  send: (request: OpsActionRunRequest) => Promise<void>;
  check: (request: OpsActionRunRequest) => Promise<void>;
}) {
  if (!unresolved) return null;
  return (
    <>
      <Button variant="outline" size="sm" className="max-md:min-h-11" onClick={() => void send(unresolved)}>다시 시도</Button>
      {canCheck && <Button variant="outline" size="sm" className="max-md:min-h-11" onClick={() => void check(unresolved)}>결과 확인</Button>}
    </>
  );
}

function buildRequest(action: string, { reason, confirm_text, params }: ConfirmPayload, dryRun: boolean | undefined): OpsActionRunRequest {
  // 사용자 의도 하나 = 멱등 키 하나.
  const request: OpsActionRunRequest = { action, actionId: newActionId() };
  if (reason !== null) request.reason = reason;
  if (confirm_text !== null) request.confirm_text = confirm_text;
  if (params) request.params = params;
  if (dryRun !== undefined) request.dry_run = dryRun;
  return request;
}

export function ActionButton({ allowed, label, run, checkStatus, description, dryRun, onResult, stateKey, snapshotVersion, disabledReasonDisplay = "visible", renderOutcome, initialParams, preview, resolve, className }: ActionButtonProps & {
  /** 명세 입력 칸 초깃값(예: 지금 cron). */
  initialParams?: Readonly<Record<string, unknown>> | null;
}) {
  const ids = React.useId();
  const contextVersion = useOpsSnapshotVersion();
  const version = snapshotVersion !== undefined ? snapshotVersion : contextVersion;
  const { intent, pending, outcome, awaitingRefresh, send, check } = useActionIntent(allowed, Boolean(dryRun), stateKey, version, run, checkStatus, onResult);
  const disabledReason = allowed.disabled_reason ?? null;
  const reasonId = `${ids}-reason`;
  const statusId = `${ids}-status`;
  const unresolved = pending ? null : intent;
  const describedBy = disabledReason !== null ? reasonId : outcome ? statusId : undefined;
  const blocked = disabledReason !== null || pending || unresolved !== null || awaitingRefresh;

  return (
    <span data-slot="ops-action" data-action={allowed.action} data-dry-run={dryRun || undefined} className={cn("inline-flex flex-wrap items-center gap-2", className)}>
      <ConfirmAction tier={allowed.tier} confirmPhrase={allowed.confirm_phrase} label={label} description={description}
        paramsSpec={allowed.params as readonly OpsActionParam[] | null | undefined} initialParams={initialParams} preview={preview}
        disabled={blocked} pending={pending} onConfirm={(payload) => void send(buildRequest(allowed.action, payload, dryRun))}
        triggerProps={{ "aria-describedby": describedBy }} />
      {disabledReason !== null && <DisabledReason id={reasonId} code={disabledReason} display={disabledReasonDisplay} />}
      <ActionAftermath statusId={statusId} outcome={outcome} dryRun={Boolean(dryRun)} awaitingRefresh={awaitingRefresh}
        renderOutcome={renderOutcome} unresolved={unresolved} send={send} check={check} resolve={resolve} label={label} />
    </span>
  );
}

/** 결과 표시·후속 조작(다시 시도·결과 확인·운영자 확인 처리). */
function ActionAftermath({ statusId, outcome, dryRun, awaitingRefresh, renderOutcome, unresolved, send, check, resolve, label }: {
  statusId: string;
  outcome: OpsActionAttemptOutcome | null;
  dryRun: boolean;
  awaitingRefresh: boolean;
  renderOutcome: ActionButtonProps["renderOutcome"];
  unresolved: OpsActionRunRequest | null;
  send: (request: OpsActionRunRequest) => Promise<void>;
  check: (request: OpsActionRunRequest) => Promise<void>;
  resolve: OpsActionResolve | undefined;
  label: string;
}) {
  const response = outcome?.kind === "result" ? outcome.response : null;
  const canCheck = response?.result === "unknown";
  return (
    <>
      {outcome && <ActionStatus id={statusId} outcome={outcome} dryRun={dryRun} awaitingRefresh={awaitingRefresh} />}
      {response && renderOutcome ? <span data-slot="ops-action-outcome-extra">{renderOutcome(response)}</span> : null}
      <UnresolvedControls unresolved={unresolved} canCheck={canCheck} send={send} check={check} />
      {unresolved && canCheck && resolve && (
        <ResolveActionDialog actionId={unresolved.actionId} label={label} resolve={resolve}
          onResolved={(_, result) => { if (result.result !== "rejected") void check(unresolved); }} />
      )}
    </>
  );
}
