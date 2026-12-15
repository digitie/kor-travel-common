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
  status?: "pending" | "done" | "error" | "stale";
  content?: string | null;
  sources?: readonly string[];
  title?: string;
}

type Phase = "idle" | "pending" | "success" | "error";

function useRequest() {
  const [state, setState] = useState<{ phase: Phase }>({ phase: "idle" });
  const started = useRef<typeof state | null>(null);

  async function run(request: () => Promise<void>) {
    // 렌더링 전의 중복 클릭을 막고 초기화된 요청의 늦은 응답은 무시한다.
    if (state.phase === "pending" || started.current === state) return;
    started.current = state;
    const pending = { phase: "pending" } as const;
    setState(pending);
    try {
      await request();
      setState(current => current === pending ? { phase: "success" } : current);
    } catch {
      // 공급자 응답과 인증 정보가 섞일 수 있는 예외 원문은 표시하지 않는다.
      setState(current => current === pending ? { phase: "error" } : current);
    }
  }

  return { phase: state.phase, run, reset: () => setState({ phase: "idle" }) };
}

function useModelEdit(original: string) {
  const [edit, setEdit] = useState({ original, model: original });
  const { phase, run, reset } = useRequest();

  // 저장한 선택이 상위 설정에 반영될 때는 진행 상태와 완료 안내를 유지한다.
  if (edit.original !== original) {
    setEdit({ original, model: original });
    if (edit.model !== original || phase === "error") reset();
  }

  function select(model: string) {
    setEdit({ original, model });
    reset();
  }

  return { model: edit.model, select, phase, run };
}

/** 권한이 바뀌면 이전 초안과 늦게 도착한 응답을 함께 폐기한다. */
export function AiSearchSettings(props: AiSearchSettingsProps) {
  return <ModelEditor key={String(props.canEdit)} {...props} />;
}

function ModelEditor({ value, models, canEdit, onSave }: AiSearchSettingsProps) {
  const id = useId();
  const { model, select, phase, run } = useModelEdit(value.model);
  const pending = phase === "pending";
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
  else if (phase === "success") message = "검색 모델을 저장했습니다.";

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
            select(next);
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

// URL이 정규화한 호스트를 검사해 축약·16진수 IPv4와 IPv6를 포함한 IP 리터럴을 제외한다.
function isSourceHost(host: string) {
  if (host.length > 253 || !host.includes(".") || /^\d+\.\d+\.\d+\.\d+$/.test(host)) return false;
  if (/(?:^|\.)(?:localhost|localdomain|local|internal|lan|home|home\.arpa|corp)$/i.test(host)) return false;
  return host.split(".").every(label => /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/i.test(label));
}

function sourceLinks(sources: readonly string[]) {
  const links = new Map<string, string>();
  for (const source of sources) {
    if (typeof source !== "string" || !/^https:\/\/[^/?#@]+(?:[/?#]|$)/i.test(source) || /[\s\\\p{Cc}\p{Cf}]/u.test(source)) continue;
    try {
      const url = new URL(source);
      if (url.protocol !== "https:" || url.username || url.password || !isSourceHost(url.hostname)) continue;
      links.set(url.href, url.host + (url.pathname === "/" ? "" : url.pathname));
    } catch {
      // 잘못된 주소 하나 때문에 다른 출처나 본문까지 사라지지 않게 한다.
    }
  }
  return links;
}

function jobMessage(status: NonNullable<AiSearchPanelProps["status"]>, hasContent: boolean) {
  switch (status) {
    case "pending": return "심층 조사가 진행 중입니다. 잠시 기다려 주세요.";
    case "done": return hasContent ? "" : "심층 조사를 완료했습니다.";
    case "error": return "심층 조사에 실패했습니다. 다시 시도해 주세요.";
    case "stale": return "조사 결과가 오래되었습니다. 최신 정보를 보려면 다시 요청하세요.";
  }
}

/** 결과는 소비자가 갱신한다. 요청 접수만으로 이전 결과를 새 결과처럼 표시하지 않는다. */
export function AiSearchPanel({
  onSearch, disabled = false, status, content, sources = [], title = "AI 검색",
}: AiSearchPanelProps) {
  const id = useId();
  const { phase, run } = useRequest();
  const [requestedContent, setRequestedContent] = useState<string | null>();
  const pending = phase === "pending";
  const blocked = disabled || status === "pending";
  const links = sourceLinks(sources);
  const hasContent = Boolean(content?.trim());

  function search() {
    if (blocked || pending) return;
    setRequestedContent(content);
    void run(onSearch);
  }

  // 서버 작업 상태를 우선한다. 상태가 없으면 요청 전과 본문이 같을 때만 접수를 안내한다.
  let message = "";
  if (status) message = jobMessage(status, hasContent);
  else if (pending) message = "심층 조사를 요청하고 있습니다.";
  else if (phase === "error") message = "심층 조사를 요청하지 못했습니다. 다시 시도해 주세요.";
  else if (phase === "success" && content === requestedContent) message = "심층 조사를 요청했습니다.";
  else if (disabled) message = "지금은 심층 조사를 요청할 수 없습니다.";
  else if (!hasContent && !links.size) message = "조사가 끝나면 여기에 결과가 표시됩니다.";

  return (
    <section data-slot="ai-search-panel" className="kt-ai-search" aria-labelledby={id}>
      <div className="kt-ai-controls">
        <h3 className="kt-ai-title" id={id}>{title}</h3>
        <AdminButton type="button" className="kt-ai-action" disabled={blocked} loading={pending && !blocked}
          onClick={search}>
          <SearchIcon aria-hidden="true" />심층 조사
        </AdminButton>
      </div>
      <p className="kt-ai-note" role={(status ?? phase) === "error" ? "alert" : "status"}>{message}</p>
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
