// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 정책 편집기(parity G8·§3.3). 서버가 낸 `OpsPolicyDocument`(필드 명세 + 값 + revision)를 초안으로 편집하고
// `dataset.policy_update`(params `expected_revision`·`values`)로 저장한다. 낙관적 동시성:
// - 초안이 깨끗하면 서버 갱신을 조용히 따른다.
// - 초안이 바뀐 동안 서버 revision이 바뀌면 초안을 지우지 않고 "내 변경만 유지(rebase)"·"서버 값 다시 불러오기"를 고르게
//   하고, 고르기 전에는 저장을 막는다(옛 revision으로 보내 충돌을 만들지 않게).
// 저장 요청은 공용 동작 흐름(멱등 키·tier 확인·결과 5종)을 그대로 탄다. 서버가 같은 조건을 다시 판정한다.
"use client";

import * as React from "react";
import type { OpsActionTarget, OpsAllowedAction, OpsPolicyDocument } from "./ops-contract.gen.js";
import { buildActionParams, initialParamDraft, visibleParams, type OpsParamDraft } from "./ops-action-params.js";
import { OpsParamsFields } from "./ops-params-form.js";
import { OpsScreenAction, type OpsActionHandlers } from "./ops-screen-parts.js";
import { disabledReasonLabel } from "./ops-status.js";
import { Button } from "./button.js";
import { cn } from "./utils.js";

export type PolicyEditorProps = {
  /** 문서 정체(보통 `dataset_key`). 바뀌면 초안·기준을 버린다 — 다른 대상으로 초안을 옮기지 않는다. */
  documentKey: string;
  document: OpsPolicyDocument;
  /** 저장 대상(보통 `{kind: "dataset", id: dataset_key}`). */
  target: OpsActionTarget;
  handlers?: OpsActionHandlers;
  /** 서버가 내려 준 `dataset.policy_update` 항목(tier·비활성 이유). 없으면 저장할 수 없다. */
  allowed?: OpsAllowedAction | null;
  /** 읽기 전용 칸(예: 이미 정해진 원천 종류). */
  readOnly?: ReadonlySet<string>;
  /** 저장이 접수되면(accepted·unchanged). 앱은 보통 상세를 다시 읽는다. */
  onSaved?: () => void;
  className?: string;
};

type Draft = Record<string, string | boolean>;

/**
 * 편집 기록. 사용자가 편집했을 때만 둔다(없으면 서버 값을 그대로 보인다). `key`가 지금 문서와 다르면 무시한다 —
 * 다른 대상으로 초안이 옮겨 가지 않는다. 저장이 접수되면 보낸 초안을 기준으로 삼아, 같은 revision인 동안은 보낸 값을
 * 보이고 새 revision이 오면 서버 값을 조용히 따른다.
 */
type Edits = { key: string; baseRevision: string | null; baseDraft: Draft; draft: Draft; notice: string | null };

type PolicyDraftState = {
  baseRevision: string | null;
  baseDraft: Draft;
  draft: Draft;
  dirty: boolean;
  conflict: boolean;
  notice: string | null;
};

/** 렌더 중 파생(효과·prop 변화 setState 없음): 편집 기록과 서버 문서로 지금 보일 기준·초안을 정한다. */
function derivePolicyDraft(edits: Edits | null, documentKey: string, serverRevision: string | null, serverDraft: Draft): PolicyDraftState {
  const server: PolicyDraftState = { baseRevision: serverRevision, baseDraft: serverDraft, draft: serverDraft, dirty: false, conflict: false, notice: null };
  if (!edits || edits.key !== documentKey) return server;
  const dirty = changedFields(edits.baseDraft, edits.draft).length > 0;
  if (!dirty) {
    // 깨끗한 초안: 같은 revision이면 보낸 값(저장 반영 대기), 새 revision이면 서버를 따른다.
    return edits.baseRevision === serverRevision ? { ...server, baseDraft: edits.baseDraft, draft: edits.draft, notice: edits.notice } : server;
  }
  return { baseRevision: edits.baseRevision, baseDraft: edits.baseDraft, draft: edits.draft, dirty, conflict: serverRevision !== edits.baseRevision, notice: edits.notice };
}

function usePolicyDraft(documentKey: string, document: OpsPolicyDocument) {
  const serverDraft = React.useMemo(() => initialParamDraft(document.fields, document.values), [document.fields, document.values]);
  const serverRevision = document.revision ?? null;
  const [edits, setEdits] = React.useState<Edits | null>(null);
  const state = derivePolicyDraft(edits, documentKey, serverRevision, serverDraft);
  const keep = (draft: Draft, notice: string | null = state.notice): Edits =>
    ({ key: documentKey, baseRevision: state.baseRevision, baseDraft: state.baseDraft, draft, notice });
  return {
    ...state,
    setField: (name: string, value: string | boolean) => setEdits(keep({ ...state.draft, [name]: value })),
    rebase: () => {
      const result = rebasePolicyDraft(state.baseDraft, state.draft, serverDraft);
      setEdits({ key: documentKey, baseRevision: serverRevision, baseDraft: serverDraft, draft: result.draft,
        notice: `내 변경 ${result.kept}개를 유지했습니다.${result.overlap ? ` 그중 ${result.overlap}개는 서버에서도 바뀐 필드입니다 — 값을 다시 확인하세요.` : ""}` });
    },
    reload: () => setEdits(null),
    /** 보낸 초안을 새 기준으로(다음 서버 revision은 충돌이 아니라 조용한 갱신). */
    markSaved: (sent: Draft) => setEdits({ key: documentKey, baseRevision: state.baseRevision, baseDraft: sent, draft: sent, notice: null }),
  };
}

type Blocked = { code: string | null; reason: string | null };

/** 저장을 막는 이유(우선순위 순). 코드는 동작 항목의 `disabled_reason`으로, 문구는 화면 설명으로 쓴다. */
function saveBlock(document: OpsPolicyDocument, state: PolicyDraftState, canSave: boolean, valid: boolean): Blocked {
  if (!document.editable) {
    const code = document.disabled_reason ?? "NOT_EDITABLE";
    return { code, reason: disabledReasonLabel(code) };
  }
  if (state.conflict) return { code: "REVISION_CONFLICT", reason: "서버 정책이 바뀌었습니다. 아래에서 기준을 고른 뒤 저장하세요." };
  if (!canSave) return { code: null, reason: "정책을 저장할 권한이 없습니다." };
  if (!valid) return { code: "BAD_PARAMS", reason: "입력 오류를 고친 뒤 저장하세요." };
  if (!state.dirty) return { code: "NO_CHANGES", reason: "바뀐 값이 없습니다." };
  return { code: null, reason: null };
}

/**
 * 저장할 `values`: 정책 문서 전체다. 보이는 필드는 모두 보내고, 비운 선택 필드는 `null`(지우기), 조건(`when`)이 맞지 않아
 * 숨은 필드는 뺀다. 입력 오류가 있으면 null.
 */
export function policyValues(spec: OpsPolicyDocument["fields"], draft: OpsParamDraft): Record<string, unknown> | null {
  const built = buildActionParams(spec, draft);
  if (!built.ok) return null;
  const values: Record<string, unknown> = {};
  for (const param of visibleParams(spec, draft)) values[param.name] = Object.hasOwn(built.params, param.name) ? built.params[param.name] : null;
  return values;
}

function changedFields(base: OpsParamDraft, draft: OpsParamDraft): string[] {
  return Object.keys(draft).filter((name) => draft[name] !== base[name]);
}

/** 3-way rebase: 내가 바꾼 필드는 내 값, 나머지는 새 서버 값. `overlap`은 서버도 바꾼 내 변경 필드 수. */
export function rebasePolicyDraft(base: OpsParamDraft, draft: OpsParamDraft, server: OpsParamDraft): { draft: Record<string, string | boolean>; kept: number; overlap: number } {
  const next: Record<string, string | boolean> = { ...server };
  const mine = changedFields(base, draft);
  for (const name of mine) next[name] = draft[name] as string | boolean;
  const overlap = mine.filter((name) => server[name] !== base[name]).length;
  return { draft: next, kept: mine.length, overlap };
}

function ConflictAlert({ onRebase, onReload }: { onRebase: () => void; onReload: () => void }) {
  return (
    <div role="alert" data-slot="policy-editor-conflict" className="grid gap-2 rounded-lg border border-kt-border p-3 text-sm">
      <strong>서버 정책이 바뀌었습니다</strong>
      <span className="text-muted-foreground">편집 중인 초안은 그대로 두었습니다. 어떤 값을 기준으로 저장할지 고르세요.</span>
      <span className="flex flex-wrap gap-2">
        <Button size="sm" variant="outline" onClick={onRebase}>내 변경만 유지하고 새 값 기준으로</Button>
        <Button size="sm" variant="outline" onClick={onReload}>서버 값 다시 불러오기</Button>
      </span>
    </div>
  );
}

function RevisionLine({ baseRevision, serverRevision }: { baseRevision: string | null; serverRevision: string | null }) {
  return (
    <p data-slot="policy-editor-revision" className="text-xs text-muted-foreground">
      {baseRevision === null ? "새 정책" : `기준 revision r${baseRevision}`}
      {serverRevision !== baseRevision && serverRevision !== null ? ` · 최신 서버 revision r${serverRevision}` : null}
    </p>
  );
}

function SaveBar({ allowed, blocked, target, handlers, params, onAccepted }: {
  allowed: OpsAllowedAction | null | undefined;
  blocked: Blocked;
  target: OpsActionTarget;
  handlers: OpsActionHandlers | undefined;
  params: Record<string, unknown> | undefined;
  onAccepted: () => void;
}) {
  const blockedId = React.useId();
  return (
    <div data-slot="policy-editor-save" className="flex flex-wrap items-center gap-2">
      {handlers && allowed ? (
        // 늘 mount해 둔다 — 결과 확인 필요(unknown)·재시도 대기 의도와 그 조작이 막힘 상태에서도 남는다.
        <OpsScreenAction allowed={blocked.code && !allowed.disabled_reason ? { ...allowed, disabled_reason: blocked.code } : allowed}
          target={target} handlers={handlers} disabledReasonDisplay={blocked.code && !allowed.disabled_reason ? "sr-only" : "visible"}
          params={params} description="정책을 저장합니다. 저장하면 다음 수집부터 적용됩니다."
          onResult={(response) => {
            if (response.result === "accepted" || response.result === "unchanged") onAccepted();
          }} />
      ) : (
        <Button size="sm" disabled aria-describedby={blockedId}>정책 저장</Button>
      )}
      {blocked.reason && <span id={blockedId} data-slot="policy-editor-blocked" className="text-xs text-muted-foreground">{blocked.reason}</span>}
    </div>
  );
}

export function PolicyEditor({ documentKey, document, target, handlers, allowed, readOnly, onSaved, className }: PolicyEditorProps) {
  const editor = usePolicyDraft(documentKey, document);
  const values = policyValues(document.fields, editor.draft);
  const blocked = saveBlock(document, editor, Boolean(handlers && allowed), values !== null);
  const sent = editor.draft;
  return (
    <div data-slot="policy-editor" data-dirty={editor.dirty || undefined} data-conflict={editor.conflict || undefined} className={cn("grid gap-4", className)}>
      <RevisionLine baseRevision={editor.baseRevision} serverRevision={document.revision ?? null} />
      {editor.conflict && <ConflictAlert onRebase={editor.rebase} onReload={editor.reload} />}
      {editor.notice && !editor.conflict && <p role="status" data-slot="policy-editor-notice" className="text-xs text-muted-foreground">{editor.notice}</p>}
      <OpsParamsFields spec={document.fields} draft={editor.draft} readOnly={readOnly} disabled={!document.editable}
        onChange={editor.setField}
        renderAside={(param) => editor.draft[param.name] !== editor.baseDraft[param.name]
          ? <span data-slot="policy-editor-changed" className="text-xs text-kt-info">변경됨</span> : null} />
      <SaveBar allowed={allowed} blocked={blocked} target={target} handlers={handlers}
        params={values === null ? undefined : { expected_revision: editor.baseRevision, values }}
        onAccepted={() => {
          editor.markSaved(sent);
          onSaved?.();
        }} />
    </div>
  );
}
