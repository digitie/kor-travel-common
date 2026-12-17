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
import { buildActionParams, initialParamDraft, type OpsParamDraft } from "./ops-action-params.js";
import { OpsParamsFields } from "./ops-params-form.js";
import { OpsScreenAction, type OpsActionHandlers } from "./ops-screen-parts.js";
import { disabledReasonLabel } from "./ops-status.js";
import { Button } from "./button.js";
import { cn } from "./utils.js";

export type PolicyEditorProps = {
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

type Base = { revision: string | null; draft: Record<string, string | boolean> };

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

export function PolicyEditor({ document, target, handlers, allowed, readOnly, onSaved, className }: PolicyEditorProps) {
  const serverDraft = React.useMemo(() => initialParamDraft(document.fields, document.values), [document.fields, document.values]);
  const [base, setBase] = React.useState<Base>(() => ({ revision: document.revision ?? null, draft: serverDraft }));
  const [draft, setDraft] = React.useState<Record<string, string | boolean>>(serverDraft);
  const [notice, setNotice] = React.useState<string | null>(null);
  const blockedId = React.useId();
  const dirty = changedFields(base.draft, draft).length > 0;
  const serverRevision = document.revision ?? null;
  const conflict = serverRevision !== base.revision && dirty;

  // 깨끗한 초안은 서버 갱신을 조용히 따른다(저장 직후 새 revision 포함).
  React.useEffect(() => {
    if (serverRevision === base.revision || dirty) return;
    setBase({ revision: serverRevision, draft: serverDraft });
    setDraft(serverDraft);
  }, [serverRevision, base.revision, dirty, serverDraft]);

  const rebase = () => {
    const result = rebasePolicyDraft(base.draft, draft, serverDraft);
    setBase({ revision: serverRevision, draft: serverDraft });
    setDraft(result.draft);
    setNotice(`내 변경 ${result.kept}개를 유지했습니다.${result.overlap ? ` 그중 ${result.overlap}개는 서버에서도 바뀐 필드입니다 — 값을 다시 확인하세요.` : ""}`);
  };
  const reload = () => {
    setBase({ revision: serverRevision, draft: serverDraft });
    setDraft(serverDraft);
    setNotice(null);
  };

  const built = buildActionParams(document.fields, draft);
  let blockedReason: string | null = null;
  if (!document.editable) blockedReason = disabledReasonLabel(document.disabled_reason ?? "NOT_EDITABLE");
  else if (conflict) blockedReason = "서버 정책이 바뀌었습니다. 아래에서 기준을 고른 뒤 저장하세요.";
  else if (!handlers || !allowed) blockedReason = "정책을 저장할 권한이 없습니다.";
  else if (!built.ok) blockedReason = "입력 오류를 고친 뒤 저장하세요.";
  else if (!dirty) blockedReason = "바뀐 값이 없습니다.";

  return (
    <div data-slot="policy-editor" data-dirty={dirty || undefined} data-conflict={conflict || undefined} className={cn("grid gap-4", className)}>
      <p data-slot="policy-editor-revision" className="text-xs text-muted-foreground">
        {base.revision === null ? "새 정책" : `기준 revision r${base.revision}`}
        {serverRevision !== base.revision && serverRevision !== null ? ` · 최신 서버 revision r${serverRevision}` : null}
      </p>
      {conflict && (
        <div role="alert" data-slot="policy-editor-conflict" className="grid gap-2 rounded-lg border border-kt-border p-3 text-sm">
          <strong>서버 정책이 바뀌었습니다</strong>
          <span className="text-muted-foreground">편집 중인 초안은 그대로 두었습니다. 어떤 값을 기준으로 저장할지 고르세요.</span>
          <span className="flex flex-wrap gap-2">
            <Button size="sm" variant="outline" onClick={rebase}>내 변경만 유지하고 새 값 기준으로</Button>
            <Button size="sm" variant="outline" onClick={reload}>서버 값 다시 불러오기</Button>
          </span>
        </div>
      )}
      {notice && !conflict && <p role="status" data-slot="policy-editor-notice" className="text-xs text-muted-foreground">{notice}</p>}
      <OpsParamsFields spec={document.fields} draft={draft} readOnly={readOnly} disabled={!document.editable}
        onChange={(name, value) => setDraft((prev) => ({ ...prev, [name]: value }))}
        renderAside={(param) => draft[param.name] !== base.draft[param.name]
          ? <span data-slot="policy-editor-changed" className="text-xs text-kt-info">변경됨</span> : null} />
      <div data-slot="policy-editor-save" className="flex flex-wrap items-center gap-2">
        {blockedReason !== null || !built.ok || !handlers || !allowed ? (
          <>
            <Button size="sm" disabled aria-describedby={blockedId}>정책 저장</Button>
            <span id={blockedId} data-slot="policy-editor-blocked" className="text-xs text-muted-foreground">{blockedReason}</span>
          </>
        ) : (
          <OpsScreenAction allowed={allowed} target={target} handlers={handlers}
            params={{ expected_revision: base.revision, values: built.params }}
            description="정책을 저장합니다. 저장하면 다음 수집부터 적용됩니다."
            onResult={(response) => {
              if (response.result === "accepted" || response.result === "unchanged") {
                // 보낸 초안을 새 기준으로 삼는다 — 다음 서버 revision은 충돌이 아니라 조용한 갱신이다.
                setBase((prev) => ({ revision: prev.revision, draft }));
                setNotice(null);
                onSaved?.();
              }
            }} />
        )}
      </div>
    </div>
  );
}
