// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 서버가 판정한 동작(`AllowedAction`) 하나의 버튼(설계 §4.3·§4.9).
// - `disabled_reason`이 있으면 보이되 비활성이고 이유 문구를 `aria-describedby`로 잇는다.
// - 멱등 키(`actionId`, 헤더 `Idempotency-Key`)는 사용자 의도 하나당 한 번 만든다. 네트워크 오류·`unknown`
//   뒤의 재시도는 같은 키·같은 본문을 다시 보내고, 확정 결과(accepted·unchanged·blocked·rejected) 뒤에만
//   다음 의도에 새 키를 쓴다(openapi S6).
"use client";

import * as React from "react";
import type { ActionOutcome, AllowedAction } from "./ops-contract.gen.js";
import { useOpsStatusRegistry, OpsToneBadge } from "./ops-badges.js";
import { ConfirmAction, type ConfirmPayload } from "./ops-confirm.js";
import { disabledReasonLabel } from "./ops-status.js";
import { Button } from "./button.js";
import { cn } from "./utils.js";

export type ActionResult = ActionOutcome["result"];

export type OpsActionRunRequest = {
  action: string;
  actionId: string;
  reason?: string;
  confirm_text?: string;
  dry_run?: boolean;
};

export type OpsActionRunResponse = { result: ActionResult; httpStatus?: number; reason_code?: string | null };

export type ActionButtonProps = {
  allowed: AllowedAction;
  label: string;
  /** 동작 요청. 네트워크 오류는 throw로 알린다(같은 키로 다시 보낼 수 있게). */
  run: (request: OpsActionRunRequest) => Promise<OpsActionRunResponse>;
  /** `unknown` 결과 확인(`GET {ops}/actions/{action_id}`). 없으면 "결과 확인"을 보이지 않는다. */
  checkStatus?: (actionId: string) => Promise<OpsActionRunResponse>;
  description?: React.ReactNode;
  dryRun?: boolean;
  onResult?: (response: OpsActionRunResponse, actionId: string) => void;
  className?: string;
};

const TERMINAL: ReadonlySet<ActionResult> = new Set(["accepted", "unchanged", "blocked", "rejected"]);

type Outcome = { kind: "result"; response: OpsActionRunResponse } | { kind: "network" };

/** 의도 하나의 수명: 확정 전에는 같은 요청(같은 키·본문)만 다시 보낸다. */
function useActionIntent(run: ActionButtonProps["run"], checkStatus: ActionButtonProps["checkStatus"], onResult: ActionButtonProps["onResult"]) {
  const [intent, setIntent] = React.useState<OpsActionRunRequest | null>(null);
  const [pending, setPending] = React.useState(false);
  const [outcome, setOutcome] = React.useState<Outcome | null>(null);

  const attempt = async (request: OpsActionRunRequest, call: () => Promise<OpsActionRunResponse>) => {
    setIntent(request);
    setPending(true);
    try {
      const response = await call();
      setOutcome({ kind: "result", response });
      setIntent(TERMINAL.has(response.result) ? null : request);
      onResult?.(response, request.actionId);
    } catch {
      setOutcome({ kind: "network" });
    } finally {
      setPending(false);
    }
  };

  return {
    intent,
    pending,
    outcome,
    send: (request: OpsActionRunRequest) => attempt(request, () => run(request)),
    check: (request: OpsActionRunRequest) => (checkStatus ? attempt(request, () => checkStatus(request.actionId)) : Promise.resolve()),
  };
}

function ActionStatus({ id, outcome }: { id: string; outcome: Outcome }) {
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
  return (
    <span id={id} role="status" data-slot="ops-action-status" className="inline-flex items-center gap-2 text-xs">
      <OpsToneBadge entry={registry.get("action_result", result)} slot="ops-action-result" data-value={result} />
      {showReason && <span className="text-muted-foreground">{disabledReasonLabel(reasonCode)}</span>}
    </span>
  );
}

function newActionId(): string {
  return crypto.randomUUID();
}

export function ActionButton({ allowed, label, run, checkStatus, description, dryRun, onResult, className }: ActionButtonProps) {
  const ids = React.useId();
  const { intent, pending, outcome, send, check } = useActionIntent(run, checkStatus, onResult);

  const handleConfirm = ({ reason, confirm_text }: ConfirmPayload) => {
    // 사용자 의도 하나 = 멱등 키 하나.
    const request: OpsActionRunRequest = { action: allowed.action, actionId: newActionId() };
    if (reason !== null) request.reason = reason;
    if (confirm_text !== null) request.confirm_text = confirm_text;
    if (dryRun !== undefined) request.dry_run = dryRun;
    void send(request);
  };

  const disabledReason = allowed.disabled_reason ?? null;
  const reasonId = `${ids}-reason`;
  const statusId = `${ids}-status`;
  const unresolved = !pending ? intent : null;
  const describedBy = disabledReason !== null ? reasonId : outcome ? statusId : undefined;
  const canCheck = outcome?.kind === "result" && outcome.response.result === "unknown" && checkStatus !== undefined;

  return (
    <span data-slot="ops-action" data-action={allowed.action} className={cn("inline-flex flex-wrap items-center gap-2", className)}>
      <ConfirmAction tier={allowed.tier} confirmPhrase={allowed.confirm_phrase} label={label} description={description}
        disabled={disabledReason !== null || pending || unresolved !== null} pending={pending}
        onConfirm={handleConfirm} triggerProps={{ "aria-describedby": describedBy }} />
      {disabledReason !== null && (
        <span id={reasonId} data-slot="ops-action-disabled-reason" className="text-xs text-muted-foreground">
          {disabledReasonLabel(disabledReason)}
        </span>
      )}
      {outcome && <ActionStatus id={statusId} outcome={outcome} />}
      {unresolved && <Button variant="outline" size="sm" onClick={() => void send(unresolved)}>다시 시도</Button>}
      {unresolved && canCheck && <Button variant="outline" size="sm" onClick={() => void check(unresolved)}>결과 확인</Button>}
    </span>
  );
}
