// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { ChevronDownIcon, LayersIcon, TriangleAlertIcon, XIcon } from "lucide-react";
import { useCallback, useRef, useState, type ChangeEvent } from "react";
import { useTypedBeforeReady } from "./typed-before-ready.js";

export const BASEMAP_LAYERS = {
  Base: "일반 지도", Satellite: "위성 영상", Hybrid: "위성 + 지명", gray: "회색 지도", midnight: "야간 지도",
} as const;
export type BasemapLayer = keyof typeof BASEMAP_LAYERS;
export interface BasemapStatus {
  status: "degraded" | "ok" | "disposed";
  since: number;
  failures: number;
  retry: () => void;
}
type BasemapIssue = { kind: "basemap-degraded" } | { kind: "basemap-recovered"; durationMs: number };
type BasemapCopy = { title?: string; detail?: string; retry?: string };
type BasemapOptions = {
  copy?: BasemapCopy;
  onIssue?: (issue: BasemapIssue) => void;
  /** 링크는 VWorld 공지에 한정한다. */
  showNoticeLink?: boolean;
} & ({ initialLayer?: BasemapLayer; layerType?: never; onLayerChange?: (layer: BasemapLayer) => void }
  | { initialLayer?: never; layerType: BasemapLayer; onLayerChange: (layer: BasemapLayer) => void });

export function BasemapPicker({ value, onChange }: {
  value: BasemapLayer; onChange: (layer: BasemapLayer) => void;
}) {
  const field = useRef<HTMLSelectElement>(null);
  const choose = (event: ChangeEvent<HTMLSelectElement>) => {
    const next = event.currentTarget.value;
    if (Object.hasOwn(BASEMAP_LAYERS, next)) onChange(next as BasemapLayer);
  };
  useTypedBeforeReady(field, value, choose);
  return <label data-slot="basemap-picker">
    <LayersIcon size={17} aria-hidden="true" />
    <select ref={field} aria-label="바탕지도" value={value} onChange={choose}>
      {Object.entries(BASEMAP_LAYERS).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
    </select>
    <ChevronDownIcon size={15} aria-hidden="true" />
  </label>;
}

export function BasemapNotice({ copy, showNoticeLink, onRetry, onDismiss }: {
  copy?: BasemapCopy; showNoticeLink?: boolean; onRetry: () => void; onDismiss: () => void;
}) {
  return <div data-slot="basemap-notice">
    <TriangleAlertIcon size={18} aria-hidden="true" />
    <div>
      <div role="status" aria-live="polite" aria-atomic="true">
        <strong>{copy?.title ?? "바탕지도 서비스가 일시 중단되었습니다"}</strong>
        <span>{copy?.detail ?? "지도 위 정보는 계속 볼 수 있습니다. 잠시 뒤 자동으로 다시 시도합니다."}</span>
      </div>
      <button type="button" onClick={onRetry}>{copy?.retry ?? "바탕지도 다시 불러오기"}</button>
      {showNoticeLink && <a href="https://www.vworld.kr/notice/serviceNotice.html" target="_blank" rel="noopener noreferrer">브이월드 공지</a>}
    </div>
    <button type="button" aria-label="바탕지도 안내 닫기" onClick={onDismiss}><XIcon size={17} aria-hidden="true" /></button>
  </div>;
}

/** 지도 인스턴스와 수명을 같이한다. 엔진의 상태 전이만 구독하여 원본 URL이나 오류는 보관하지 않는다. */
export function useMapBasemap(options: BasemapOptions = {}) {
  const [layer, setLayer] = useState<BasemapLayer>(options.initialLayer ?? "Base");
  const [visible, setVisible] = useState(false);
  const retired = useRef(new WeakSet<BasemapStatus["retry"]>());
  const outage = useRef<Pick<BasemapStatus, "since" | "retry"> | null>(null);
  const { onIssue, onLayerChange, layerType = layer } = options;
  const onBasemapStatus = useCallback(({ status, since, retry }: BasemapStatus) => {
    if (retired.current.has(retry)) return;
    const previous = outage.current;
    if (status === "disposed") {
      retired.current.add(retry);
      if (previous?.retry === retry) {
        outage.current = null;
        setVisible(false);
      }
      return;
    }
    if (status === "degraded") {
      if (previous?.retry === retry) return;
      if (previous) retired.current.add(previous.retry);
      outage.current = { since, retry };
    } else {
      if (previous?.retry !== retry) return;
      outage.current = null;
    }
    setVisible(status === "degraded");
    try {
      onIssue?.(status === "ok" && previous
        ? { kind: "basemap-recovered", durationMs: Math.max(0, since - previous.since) }
        : { kind: "basemap-degraded" });
    } catch { /* 선택형 계측의 오류가 지도와 엔진에 전파되지 않게 한다. */ }
  }, [onIssue]);
  function change(next: BasemapLayer) {
    if (options.layerType === undefined) setLayer(next);
    onLayerChange?.(next);
  }
  const notice = visible ? <BasemapNotice copy={options.copy} showNoticeLink={options.showNoticeLink}
    onRetry={() => outage.current?.retry()} onDismiss={() => setVisible(false)} /> : null;
  return {
    mapProps: { layerType, onBasemapStatus }, onBasemapStatus, notice,
    controls: <><BasemapPicker value={layerType} onChange={change} />{notice}</>,
  };
}
