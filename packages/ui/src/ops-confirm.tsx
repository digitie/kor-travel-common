// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 동작 확인 단계(설계 §4.9 tier, UX-G6.1). 단계는 서버가 내려 준 값만 쓴다.
//   0 = 확인 없이 바로 실행 · 1 = 확인 대화 · 2 = 사유 입력(공백 제외 5자 이상)
//   3 = 사유(tier 2와 같은 조건) + 정확 문구 입력(`confirm_phrase`, 복사 버튼·자동 채움 도우미 없음, 일치 여부 aria-live)
// 매개변수 명세(`paramsSpec`, parity §3.1)가 있으면 tier와 무관하게 대화를 열고 입력 칸을 그린다(tier 0이면 사유 없음).
// UI 확인은 편의일 뿐이고 서버가 같은 조건을 다시 판정한다(UX-G6.6).
"use client";

import * as React from "react";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from "./alert-dialog.js";
import { Button } from "./button.js";
import { typedConfirmMatches } from "./confirm-phrase.js";
import { Input } from "./input.js";
import { Label } from "./label.js";
import { Textarea } from "./textarea.js";
import { cn } from "./utils.js";
import { pyStrip } from "./ops-redaction.js";
import { disabledReasonLabel } from "./ops-status.js";
import type { OpsActionParam } from "./ops-contract.gen.js";
import { buildActionParams, initialParamDraft, pruneParamDraft } from "./ops-action-params.js";
import type { OpsActionIntentResponse } from "./ops-action-state.js";
import { OpsParamsFields } from "./ops-params-form.js";

export const OPS_REASON_MIN_LENGTH = 5;

/** 서버(Python `len(reason.strip())`)와 같은 판정: Python 공백 집합으로 자른 뒤 code point 수. */
export function isReasonValid(reason: string): boolean {
  return [...pyStrip(reason)].length >= OPS_REASON_MIN_LENGTH;
}

export type OpsTier = 0 | 1 | 2 | 3;
export type ConfirmPayload = { reason: string | null; confirm_text: string | null; params?: Record<string, unknown> | null };

export type ConfirmActionProps = {
  tier: OpsTier;
  /** tier 3에서 정확히 입력해야 하는 문구(서버 `confirm_phrase`). */
  confirmPhrase?: string | null;
  /** 버튼과 대화 제목에 쓰는 동작 이름. */
  label: string;
  /** 영향 범위 안내(UX-G6.2). */
  description?: React.ReactNode;
  disabled?: boolean;
  pending?: boolean;
  onConfirm: (payload: ConfirmPayload) => void;
  triggerProps?: Omit<React.ComponentProps<typeof Button>, "children" | "onClick" | "disabled">;
  /** 동작 매개변수 명세(서버 `allowed_actions[].params`). 있으면 대화 안에 입력 칸을 그리고 `payload.params`로 넘긴다. */
  paramsSpec?: readonly OpsActionParam[] | null;
  /** 입력 칸 초깃값(예: 지금 cron). 명세 `default`보다 먼저다. */
  initialParams?: Readonly<Record<string, unknown>> | null;
  /**
   * 같은 입력으로 미리보기(dry-run). 주면 대화 안에 "미리보기" 버튼을 두고, 결과는 그 입력이 그대로일 때만 보인다
   * (입력을 바꾸면 낡은 계획을 숨긴다 — 미리본 것과 실제로 보낼 것이 어긋나지 않게).
   */
  preview?: {
    run: (params: Record<string, unknown> | null) => Promise<OpsActionIntentResponse>;
    render?: (response: OpsActionIntentResponse) => React.ReactNode;
    disabledReason?: string | null;
  } | null;
};

/** 사유 입력(tier 2). */
function ReasonField({ id, value, valid, onChange }: { id: string; value: string; valid: boolean; onChange: (value: string) => void }) {
  return (
    <div className="grid gap-1.5">
      <Label htmlFor={id}>사유(감사 기록, {OPS_REASON_MIN_LENGTH}자 이상)</Label>
      <Textarea id={id} value={value} onChange={(event) => onChange(event.target.value)}
        aria-describedby={`${id}-hint`} aria-invalid={value.length > 0 && !valid} />
      <p id={`${id}-hint`} className="text-xs text-muted-foreground">비밀번호·키·개인정보는 적지 마세요. 저장 전에 가립니다.</p>
    </div>
  );
}

/** 정확 문구 입력(tier 3). 문구는 텍스트로만 보이고 복사 버튼을 두지 않는다. */
function PhraseField({ id, phrase, value, onChange }: { id: string; phrase: string; value: string; onChange: (value: string) => void }) {
  const match = value.length === 0 ? "" : typedConfirmMatches(value, phrase) ? "문구가 일치합니다." : "문구가 일치하지 않습니다.";
  return (
    <div className="grid gap-1.5">
      {phrase ? (
        <p className="text-sm" id={`${id}-hint`}>
          확인하려면 <strong data-slot="ops-confirm-phrase" className="font-mono select-text">{phrase}</strong>을(를) 그대로 입력하세요.
        </p>
      ) : (
        <p className="text-sm text-destructive" id={`${id}-hint`}>확인 문구가 없어 실행할 수 없습니다.</p>
      )}
      <Label htmlFor={id}>확인 문구</Label>
      <Input id={id} value={value} onChange={(event) => onChange(event.target.value)} autoComplete="off" spellCheck={false}
        aria-describedby={`${id}-hint ${id}-match`} disabled={!phrase} />
      <p id={`${id}-match`} aria-live="polite" className="text-xs text-muted-foreground">{match}</p>
    </div>
  );
}

function PreviewPanel({ preview, params, ready }: {
  preview: NonNullable<ConfirmActionProps["preview"]>;
  params: Record<string, unknown> | null;
  ready: boolean;
}) {
  const fingerprint = JSON.stringify(params ?? null);
  const [state, setState] = React.useState<{ fingerprint: string; response: OpsActionIntentResponse | null; failed: boolean } | null>(null);
  const [pending, setPending] = React.useState(false);
  const current = state?.fingerprint === fingerprint ? state : null;
  const run = async () => {
    setPending(true);
    try {
      setState({ fingerprint, response: await preview.run(params), failed: false });
    } catch {
      setState({ fingerprint, response: null, failed: true });
    } finally {
      setPending(false);
    }
  };
  const reason = preview.disabledReason ?? null;
  return (
    <div data-slot="ops-confirm-preview" className="grid gap-1.5 rounded-md border border-kt-border p-2">
      <span className="flex flex-wrap items-center gap-2">
        <Button variant="outline" size="sm" disabled={!ready || reason !== null} loading={pending} onClick={() => void run()}>
          미리보기(dry-run)
        </Button>
        {reason !== null && <span className="text-xs text-muted-foreground">{disabledReasonLabel(reason)}</span>}
        {state && !current && <span className="text-xs text-muted-foreground">입력이 바뀌어 앞 미리보기를 숨겼습니다.</span>}
      </span>
      {current?.failed && <span role="status" className="text-xs text-kt-warning">미리보기 요청을 보내지 못했습니다.</span>}
      {current?.response && (
        current.response.result === "accepted" || current.response.result === "unchanged"
          ? <div data-slot="ops-confirm-preview-result">{preview.render ? preview.render(current.response) : <span className="text-xs text-muted-foreground">미리보기 완료 — 효과 없음</span>}</div>
          : <span role="status" className="text-xs text-muted-foreground">{disabledReasonLabel(current.response.reason_code) || "미리보기를 받지 못했습니다."}</span>
      )}
    </div>
  );
}

/** 확인 대화 입력 상태(사유·문구·매개변수 초안)와 판정. 열 때마다 초깃값에서 시작한다. */
function useConfirmInputs(tier: OpsTier, confirmPhrase: string | null | undefined, spec: readonly OpsActionParam[] | null,
  initialParams: ConfirmActionProps["initialParams"]) {
  const [reason, setReason] = React.useState("");
  const [typed, setTyped] = React.useState("");
  const [draft, setDraft] = React.useState(() => (spec ? initialParamDraft(spec, initialParams) : {}));
  const phrase = confirmPhrase ?? "";
  const needsReason = tier >= 2;
  const danger = tier === 3;
  const built = spec ? buildActionParams(spec, draft) : null;
  const paramsOk = built === null || built.ok;
  const ready = (!needsReason || isReasonValid(reason)) && (!danger || typedConfirmMatches(typed, phrase)) && paramsOk;
  return {
    reason, setReason, typed, setTyped, draft, phrase, needsReason, danger, built, paramsOk, ready,
    change: (name: string, value: string | boolean) => {
      if (spec) setDraft((prev) => pruneParamDraft(spec, { ...prev, [name]: value }));
    },
    reset: (open: boolean) => {
      // 열 때마다 지금 값(초깃값)에서 시작한다 — 닫았다 연 뒤 앞 입력이 다른 대상에 섞이지 않게.
      if (open) {
        if (spec) setDraft(initialParamDraft(spec, initialParams));
        return;
      }
      setReason("");
      setTyped("");
    },
    payload: (): ConfirmPayload => ({
      reason: needsReason ? pyStrip(reason) : null,
      confirm_text: danger ? typed : null,
      ...(built?.ok ? { params: built.params } : {}),
    }),
  };
}

function ConfirmDialog({ tier, confirmPhrase, label, description, disabled, pending, onConfirm, triggerProps, paramsSpec, initialParams, preview }: ConfirmActionProps) {
  const spec = paramsSpec?.length ? paramsSpec : null;
  const id = React.useId();
  const inputs = useConfirmInputs(tier, confirmPhrase, spec, initialParams);
  const { reason, setReason, typed, setTyped, draft, phrase, needsReason, danger, built, paramsOk } = inputs;
  const reasonOk = !needsReason || isReasonValid(reason);
  const handleOpenChange = inputs.reset;
  const handleConfirm = () => onConfirm(inputs.payload());

  return (
    <AlertDialog onOpenChange={handleOpenChange}>
      <AlertDialogTrigger asChild>
        <Button variant={danger ? "destructive" : "outline"} size="sm" {...triggerProps} className={cn("max-md:min-h-11", triggerProps?.className)} disabled={disabled} loading={pending}>
          {label}
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent data-slot="ops-confirm" data-tier={tier}>
        <AlertDialogHeader>
          <AlertDialogTitle>{label}</AlertDialogTitle>
          <AlertDialogDescription>{description ?? "이 동작을 실행할까요?"}</AlertDialogDescription>
        </AlertDialogHeader>
        {spec && <OpsParamsFields spec={spec} draft={draft} onChange={inputs.change} />}
        {preview && <PreviewPanel preview={preview} params={built?.ok ? built.params : null} ready={paramsOk} />}
        {needsReason && <ReasonField id={`${id}-reason`} value={reason} valid={reasonOk} onChange={setReason} />}
        {danger && <PhraseField id={`${id}-phrase`} phrase={phrase} value={typed} onChange={setTyped} />}
        <AlertDialogFooter>
          <AlertDialogCancel>닫기</AlertDialogCancel>
          <AlertDialogAction variant={danger ? "destructive" : "default"} disabled={!inputs.ready} onClick={handleConfirm}>
            {label}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

export function ConfirmAction(props: ConfirmActionProps) {
  const { tier, label, disabled, pending, onConfirm, triggerProps, paramsSpec } = props;
  if (tier !== 0 || paramsSpec?.length) return <ConfirmDialog {...props} />;
  return (
    <Button variant="outline" size="sm" {...triggerProps} className={cn("max-md:min-h-11", triggerProps?.className)} disabled={disabled} loading={pending}
      onClick={() => onConfirm({ reason: null, confirm_text: null })}>{label}</Button>
  );
}
