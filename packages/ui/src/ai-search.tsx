// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { ArrowUpRightIcon, BookOpenIcon, SaveIcon, SearchIcon } from "lucide-react";
import { useId, useRef, useState } from "react";
import { AdminButton } from "./admin-feedback.js";
import { NativeSelect, NativeSelectOption } from "./native-select.js";

export interface AiSearchConfig {
  model: string;
}

export interface AiSearchModel {
  id: string;
  label: string;
  available: boolean;
}

export interface AiSearchSettingsProps {
  value: AiSearchConfig;
  models: readonly AiSearchModel[];
  canEdit: boolean;
  onSave: (config: AiSearchConfig) => Promise<void>;
}

export interface AiSearchPanelProps {
  onSearch: () => Promise<void>;
  disabled?: boolean;
  content?: string | null;
  sources?: readonly string[];
  title?: string;
}

type Phase = "idle" | "pending" | "success" | "error";

function useRequest() {
  const [phase, setPhase] = useState<Phase>("idle");
  const inFlight = useRef(false);

  async function run(request: () => Promise<void>) {
    // 렌더링 전에 다시 누르더라도 조사 비용이나 저장 요청이 중복되지 않게 한다.
    if (inFlight.current) return;
    inFlight.current = true;
    setPhase("pending");
    try {
      await request();
      setPhase("success");
    } catch {
      // 공급자 응답과 인증 정보가 섞일 수 있는 예외 원문은 표시하지 않는다.
      setPhase("error");
    } finally {
      inFlight.current = false;
    }
  }

  return { phase, run, reset: () => setPhase("idle") };
}

/** 선택지는 서비스가 보낸 목록만 사용한다. 권한이 바뀌면 이전 편집 상태를 폐기한다. */
export function AiSearchSettings(props: AiSearchSettingsProps) {
  return <ModelEditor key={String(props.canEdit)} {...props} />;
}

function ModelEditor({ value, models, canEdit, onSave }: AiSearchSettingsProps) {
  const id = useId();
  const [draft, setDraft] = useState<{ original: string; model: string } | null>(null);
  const { phase, run, reset } = useRequest();
  const pending = phase === "pending";
  const model = draft?.original === value.model ? draft.model : value.model;
  const selected = models.find(item => item.id === model);
  const available = selected?.available === true;
  const editable = canEdit && models.some(item => item.available);
  const changed = model !== value.model && phase !== "success";

  function save() {
    if (!editable || !available || !changed || pending) return;
    void run(() => onSave({ model }));
  }

  let message = "심층 조사에 사용할 모델을 선택하세요.";
  if (!canEdit) message = "관리자만 검색 모델을 변경할 수 있습니다.";
  else if (pending) message = "검색 모델을 저장하고 있습니다.";
  else if (!editable) message = "현재 사용할 수 있는 검색 모델이 없습니다.";
  else if (!available) message = "이 모델은 사용할 수 없습니다. 다른 모델을 선택하세요.";
  else if (phase === "error") message = "검색 모델을 저장하지 못했습니다. 다시 시도해 주세요.";
  else if (phase === "success" && draft?.model === model) message = "검색 모델을 저장했습니다.";

  return (
    <section data-slot="ai-search-settings" className="kt-ai-search" aria-labelledby={id + "-label"}>
      <label id={id + "-label"} htmlFor={id} className="kt-ai-title">AI 검색 모델</label>
      <div className="kt-ai-controls">
        <NativeSelect id={id} className="kt-ai-model" value={model} disabled={!editable || pending}
          aria-describedby={id + "-feedback"}
          onChange={event => {
            if (!editable || pending) return;
            const next = event.currentTarget.value;
            if (!models.some(item => item.available && item.id === next)) return;
            setDraft({ original: value.model, model: next });
            reset();
          }}>
          {!selected && <NativeSelectOption value={model} disabled>현재 모델 확인 불가</NativeSelectOption>}
          {models.map(item => (
            <NativeSelectOption key={item.id} value={item.id} disabled={!item.available}>
              {item.label}{item.available ? "" : " (사용 불가)"}
            </NativeSelectOption>
          ))}
        </NativeSelect>
        <AdminButton type="button" className="kt-ai-action" loading={pending} onClick={save}
          disabled={!editable || !available || !changed} aria-describedby={id + "-feedback"}>
          <SaveIcon aria-hidden="true" />저장
        </AdminButton>
      </div>
      <p id={id + "-feedback"} className="kt-ai-note" role={phase === "error" ? "alert" : "status"}>
        {message}
      </p>
    </section>
  );
}

function sourceLinks(sources: readonly string[]) {
  const links = new Map<string, string>();
  for (const source of sources) {
    if (typeof source !== "string" || !/^https:\/\/[^/]/i.test(source) || /[\s\\]/u.test(source)) continue;
    try {
      const url = new URL(source);
      if (url.protocol !== "https:" || url.username || url.password) continue;
      links.set(url.href, url.host + (url.pathname === "/" ? "" : url.pathname));
    } catch {
      // 잘못된 주소 하나 때문에 다른 출처나 본문까지 사라지지 않게 한다.
    }
  }
  return links;
}

/** 결과는 소비자가 갱신한다. 요청 접수만으로 이전 결과를 새 결과처럼 표시하지 않는다. */
export function AiSearchPanel({ onSearch, disabled = false, content, sources = [], title = "AI 검색" }: AiSearchPanelProps) {
  const id = useId();
  const { phase, run } = useRequest();
  const pending = phase === "pending";
  const links = sourceLinks(sources);
  const hasContent = Boolean(content?.trim());
  let message = "";
  if (pending) message = "심층 조사를 요청하고 있습니다.";
  else if (phase === "error") message = "심층 조사를 요청하지 못했습니다. 다시 시도해 주세요.";
  else if (phase === "success") message = "심층 조사를 요청했습니다.";
  else if (disabled) message = "지금은 심층 조사를 요청할 수 없습니다.";
  else if (!hasContent && !links.size) message = "조사가 끝나면 여기에 결과가 표시됩니다.";

  return (
    <section data-slot="ai-search-panel" className="kt-ai-search" aria-labelledby={id}>
      <div className="kt-ai-controls">
        <h3 className="kt-ai-title" id={id}>{title}</h3>
        <AdminButton type="button" className="kt-ai-action" disabled={disabled} loading={pending}
          onClick={() => { if (!disabled) void run(onSearch); }}>
          <SearchIcon aria-hidden="true" />심층 조사
        </AdminButton>
      </div>
      <p className="kt-ai-note" role={phase === "error" ? "alert" : "status"}>{message}</p>
      {hasContent && <p className="kt-ai-result" data-slot="ai-search-result">{content}</p>}
      {links.size > 0 && (
        <div className="kt-ai-sources" data-slot="ai-search-sources">
          <h4 className="kt-ai-title"><BookOpenIcon aria-hidden="true" />참고 출처</h4>
          <ul>
            {Array.from(links, ([href, label]) => (
              <li key={href}>
                <a href={href} target="_blank" rel="noopener noreferrer" referrerPolicy="no-referrer"
                  aria-label={label + " (새 탭)"}>
                  <span>{label}</span><ArrowUpRightIcon aria-hidden="true" />
                </a>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
