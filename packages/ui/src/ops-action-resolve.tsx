// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 결과 미상(`unknown`) 동작의 운영자 확정 대화(`POST {ops}/actions/{action_id}/resolve`, parity §3.1). 감사 이력 표와
// 동작 버튼(결과 미확정 상태)이 함께 쓴다. 같은 요청을 다시 보내지 않고 대상의 실제 상태를 확인한 결과를 남긴다.
"use client";

import * as React from "react";
import type { OpsActionIntentResponse } from "./ops-action-state.js";
import { isReasonValid, OPS_REASON_MIN_LENGTH } from "./ops-confirm.js";
import { useResolveProgress } from "./ops-action-progress.js";
import { pyStrip } from "./ops-redaction.js";
import { disabledReasonLabel } from "./ops-status.js";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from "./alert-dialog.js";
import { Button } from "./button.js";
import { useDialogFocusReturn } from "./dialog-focus-return.js";
import { Label } from "./label.js";
import { NativeSelect, NativeSelectOption } from "./native-select.js";
import { Textarea } from "./textarea.js";

/** 확정 본문. `actor`는 원래 요청자(감사 행은 actor·동작 ID로 유일) — 없으면 호출자 자신의 요청이다. */
export type OpsActionResolutionBody = { resolution: "applied" | "not_applied"; reason: string; actor?: string };

export type OpsActionResolve = (actionId: string, body: OpsActionResolutionBody) => Promise<OpsActionIntentResponse>;

// 같은 동작이 여러 이력에 보일 수 있다. 좁은 칸과 넓은 칸의 단추는 같은 행에 있다.
function visiblePeer(button: HTMLButtonElement | null) {
  if (!button?.closest('[data-slot="ops-action-history-table"]')) return null;
  const row = button.closest("tr");
  if (!row) return null;
  return [...row.querySelectorAll<HTMLButtonElement>("button[data-resolve-action]")]
    .find((peer) => peer !== button && peer.dataset.resolveAction === button.dataset.resolveAction && peer.getClientRects().length > 0) ?? null;
}

// 창을 닫거나 처리 중에 열이 바뀌어도 문서 위치는 유지하고 이력 표 안에서만 초점 테두리까지 보인다.
function revealInHistory(event: React.FocusEvent<HTMLButtonElement>) {
  const button = event.currentTarget;
  const container = button.closest('[data-slot="ops-action-history-table"]')?.closest<HTMLElement>('[data-slot="table-container"]');
  if (!container || container.scrollWidth <= container.clientWidth) return;
  const left = container.getBoundingClientRect().left + container.clientLeft;
  const right = left + container.clientWidth;
  const box = button.getBoundingClientRect();
  const ring = 4; // outline 2px + offset 2px
  if (box.right + ring > right) container.scrollLeft += box.right + ring - right;
  else if (box.left - ring < left) container.scrollLeft -= left - box.left + ring;
}

/** 결과 미상 동작의 운영자 확정 대화. 사유는 5자 이상(서버도 검사, 가린 뒤 저장). */
export function ResolveActionDialog({ actionId, actor, resolve, onResolved, label, buttonClassName = "max-md:min-h-11" }: {
  actionId: string;
  /** 원래 요청자. 자기 요청이면 생략한다. */
  actor?: string;
  resolve: OpsActionResolve;
  onResolved?: (actionId: string, response: OpsActionIntentResponse) => void;
  label: string;
  /** 단추의 모양. 좁은 칸처럼 화면이 넓어도 크게 눌러야 하는 자리에서 바꾼다. */
  buttonClassName?: string;
}) {
  const id = React.useId();
  const [resolution, setResolution] = React.useState<"applied" | "not_applied" | "">("");
  const [reason, setReason] = React.useState("");
  const [{ pending, status }, report] = useResolveProgress(actor, actionId);
  const trigger = React.useRef<HTMLButtonElement>(null);
  // 창이 열린 동안 폭이 바뀌어 연 단추가 숨으면, 같은 동작의 보이는 단추로 돌아간다.
  const focusReturn = useDialogFocusReturn({
    trigger: () => trigger.current,
    fallbackFocus: () => visiblePeer(trigger.current),
  });
  // 제출 뒤 처리 중인 단추가 숨을 때만 옮긴다. 사용자가 옮긴 초점은 따라가지 않는다.
  const onTriggerBlur = (event: React.FocusEvent<HTMLButtonElement>) => {
    const button = event.currentTarget;
    if (!pending || event.relatedTarget || button.getClientRects().length) return;
    visiblePeer(button)?.focus({ preventScroll: true });
  };
  const valid = resolution !== "" && isReasonValid(reason);
  const submit = async () => {
    if (resolution === "") return;
    report({ pending: true, status: null });
    let result: string;
    try {
      const body: OpsActionResolutionBody = { resolution, reason: pyStrip(reason) };
      if (actor) body.actor = actor;
      const response = await resolve(actionId, body);
      result = response.result === "rejected" || (response.result === "blocked" && response.reason_code && response.reason_code !== "OPERATOR_CONFIRMED_NOT_APPLIED")
        ? disabledReasonLabel(response.reason_code) || "확정하지 못했습니다."
        : "확정했습니다.";
      onResolved?.(actionId, response);
    } catch {
      result = "요청을 보내지 못했습니다. 다시 시도하세요.";
    }
    report({ pending: false, status: result });
  };
  return (
    <span className="inline-flex flex-wrap items-center gap-2" data-slot="ops-action-resolve">
      <AlertDialog onOpenChange={(open) => { if (!open) { setResolution(""); setReason(""); } }}>
        <AlertDialogTrigger asChild>
          <Button ref={trigger} onFocus={revealInHistory} onBlur={onTriggerBlur} data-resolve-action={actionId} variant="outline" size="sm" className={buttonClassName} loading={pending}>결과 확인 처리</Button>
        </AlertDialogTrigger>
        <AlertDialogContent data-slot="ops-action-resolve-dialog" {...focusReturn}>
          <AlertDialogHeader>
            <AlertDialogTitle>결과 확인 처리 — {label}</AlertDialogTitle>
            <AlertDialogDescription>
              이 요청은 결과를 확인하지 못했습니다. 대상의 실제 상태를 확인한 뒤 결과를 기록합니다. 같은 요청을 다시 보내지 않습니다.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <p className="text-xs text-muted-foreground">동작 ID <code className="font-mono select-text">{actionId}</code></p>
          <div className="grid gap-1.5">
            <Label htmlFor={`${id}-resolution`}>확인 결과</Label>
            <NativeSelect id={`${id}-resolution`} value={resolution} onChange={(event) => setResolution(event.target.value as "applied" | "not_applied" | "")}>
              <NativeSelectOption value="">선택하세요</NativeSelectOption>
              <NativeSelectOption value="not_applied">반영되지 않았음</NativeSelectOption>
              <NativeSelectOption value="applied">반영되었음</NativeSelectOption>
            </NativeSelect>
          </div>
          <div className="grid gap-1.5">
            <Label htmlFor={`${id}-reason`}>확인 근거(감사 기록, {OPS_REASON_MIN_LENGTH}자 이상)</Label>
            <Textarea id={`${id}-reason`} value={reason} onChange={(event) => setReason(event.target.value)} aria-describedby={`${id}-hint`} />
            <p id={`${id}-hint`} className="text-xs text-muted-foreground">비밀번호·키·개인정보는 적지 마세요. 저장 전에 가립니다.</p>
          </div>
          <AlertDialogFooter>
            <AlertDialogCancel>닫기</AlertDialogCancel>
            <AlertDialogAction disabled={!valid} onClick={() => void submit()}>기록하고 확정</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
      {status && <span role="status" className="text-xs text-muted-foreground">{status}</span>}
    </span>
  );
}
