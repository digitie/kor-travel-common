// SPDX-License-Identifier: GPL-3.0-or-later AND GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-map@db8d4661 packages/kor-travel-map-admin/frontend/src/components/vworld-map-view.tsx (GPL-3.0-or-later)
// Derived-From: kor-travel-transport@886735e packages/kor-travel-transport-admin/frontend/components/{transport-map,map-overlays}.tsx
// Derived-From: kor-travel-weather@5021589 packages/kor-travel-weather-admin/frontend/components/vworld-map-view.tsx
// Derived-From: pinvi@9b1a58b apps/web/components/map/ServerClusterBubble.tsx, apps/web/lib/exploreMapPoints.ts
// Derived-From: kor-travel-geo@b2d3adb kor-travel-geo-ui/components/vworld/CoordinateMap.tsx
// Modified: 2026-12-16 — 지도 엔진과 분리한 묶음·겹친 지점·배경 타일 표시 계약
"use client";

import { TriangleAlertIcon } from "lucide-react";
import { useEffect, useEffectEvent, useId, useRef, type CSSProperties, type Key, type ReactNode, type Ref } from "react";
import { MAP_MARKERS, clusterBubbleFontSize, clusterBubbleText, clusterCountLabel } from "./map-markers.js";

/** 서버 묶음은 원래 건수로 더한다. 일부 건수가 불명확하면 합계도 미확정이다. */
export function sumClusterCounts<T>(items: readonly T[], countOf: (item: T) => unknown): number | null {
  let total = 0;
  for (const item of items) {
    const count = countOf(item);
    if (typeof count !== "number" || !Number.isSafeInteger(count) || count <= 0) return null;
    total += count;
    if (!Number.isSafeInteger(total)) return null;
  }
  return total;
}

type Bubble = {
  count: number;
  unit?: string;
  /** 축약하지 않은 수량에 지점 종류와 동작을 덧붙인다. */
  label?: (quantity: string) => string;
};

function bubble({ count, unit, label }: Bubble) {
  const text = clusterBubbleText(count, unit);
  const quantity = clusterCountLabel(count, unit);
  const size = String(MAP_MARKERS.clusterSize) + "px";
  const style = {
    width: size, height: size, boxSizing: "border-box", borderRadius: "50%",
    display: "inline-flex", alignItems: "center", justifyContent: "center",
    fontWeight: "700", lineHeight: "1", whiteSpace: "nowrap", letterSpacing: "-0.02em",
    fontSize: String(clusterBubbleFontSize(text)) + "px", userSelect: "none",
    backgroundColor: "var(--kt-map-bubble-bg, var(--kt-brand))",
    color: "var(--kt-map-bubble-fg, var(--kt-brand-foreground))",
    boxShadow: "0 0 0 2px var(--kt-surface-card), var(--kt-shadow-elevated)",
  } satisfies CSSProperties;
  return { text, style, name: label?.(quantity) ?? quantity };
}

/** 지도 라이브러리가 소유한 표시 전용 노드를 제자리에서 갱신한다. 이벤트와 초점은 보존한다. */
export function updateClusterBubble(element: HTMLElement, props: Bubble) {
  const { text, style, name } = bubble(props);
  element.dataset.ktMapBubble = "";
  element.dataset.slot ??= "map-cluster-bubble";
  element.dataset.featureCount = String(props.count);
  if (element.textContent !== text) element.textContent = text;
  Object.assign(element.style, style);
  if (element.getAttribute("aria-label") !== name) element.setAttribute("aria-label", name);
}

/** 클릭과 키보드 입력은 바깥 마커가 처리한다. 버튼에 별도 이름이 있으면 decorative를 사용한다. */
export function MapClusterBubble({ decorative, className, style, ...props }: Bubble & {
  decorative?: boolean;
  className?: string;
  style?: CSSProperties;
}) {
  const content = bubble(props);
  return <span data-kt-map-bubble="" data-slot="map-cluster-bubble" data-feature-count={props.count}
    className={className} style={{ ...content.style, ...style }}
    role={decorative ? undefined : "img"} aria-hidden={decorative || undefined}
    aria-label={decorative ? undefined : content.name}>{content.text}</span>;
}

/** 확대가 확정된 직전 호출한다. 비동기 조회 중 초점이 다른 곳으로 이동했다면 유지한다. */
export function focusClusterCanvas(trigger: HTMLElement | null, canvas: HTMLElement | null): boolean {
  if (!trigger || !canvas?.isConnected || trigger.ownerDocument !== canvas.ownerDocument ||
      !trigger.contains(trigger.ownerDocument.activeElement)) return false;
  canvas.focus({ preventScroll: true });
  return canvas.ownerDocument.activeElement === canvas;
}

/** 좌표 묶기와 팝업 열기·닫기는 앱 소유다. DOM 팝업에는 포털로 같은 목록을 넣는다. */
export function MapOverlapPicker<T>({ items, itemKey, renderItem, isDisabled, onSelect, onDismiss, popupRoot, opener, listRef,
  title = "겹친 지점", className }: {
  items: readonly T[];
  itemKey: (item: T) => Key;
  /** 버튼 안의 이름·종류·가격 등 표시 내용만 전달한다. */
  renderItem: (item: T) => ReactNode;
  isDisabled?: (item: T) => boolean;
  onSelect: (item: T) => void;
  /** 선택 시에는 상세 화면이 초점을 소유하므로 호출하지 않는다. */
  onDismiss: () => void;
  opener?: HTMLElement | null;
  listRef?: Ref<HTMLDivElement>;
  /** 라이브러리가 만든 닫기 버튼까지 Escape를 처리할 때만 지정한다. */
  popupRoot?: (panel: HTMLElement) => HTMLElement | null;
  title?: string;
  className?: string;
}) {
  const id = useId();
  const panel = useRef<HTMLDivElement>(null);
  const empty = items.length === 0;
  const dismiss = useEffectEvent((root: HTMLElement) => {
    if (opener?.isConnected && root.contains(root.ownerDocument.activeElement)) {
      opener.focus({ preventScroll: true });
    }
    onDismiss();
  });
  useEffect(() => {
    const current = panel.current;
    if (!current) return;
    const root = popupRoot?.(current) ?? current;
    function escape(event: KeyboardEvent) {
      if (event.key !== "Escape" || event.isComposing || event.defaultPrevented) return;
      event.preventDefault();
      event.stopPropagation();
      dismiss(root);
    }
    root.addEventListener("keydown", escape);
    return () => root.removeEventListener("keydown", escape);
  }, [empty, popupRoot]);
  if (empty) return null;

  return <div ref={panel} role="group" aria-labelledby={id} className={className}
    data-slot="map-overlap-picker">
    <div id={id} data-slot="map-overlap-heading">
      <strong>{title}</strong>{" "}
      <span data-slot="map-overlap-count">{items.length}건</span>
    </div>
    <div ref={listRef} data-slot="map-overlap-list">
      {items.map(item => <button key={itemKey(item)} type="button" data-slot="map-overlap-item"
        disabled={isDisabled?.(item)}
        onClick={event => { event.stopPropagation(); onSelect(item); }}>{renderItem(item)}</button>)}
    </div>
  </div>;
}

export type MapTileState = { readonly failures: number; readonly visible: boolean };

/** 원본 오류·주소·인증 키는 받지 않는다. 앱에서 취소를 제외하고 현재 타일 키만 전달한다. */
export function mapTileState(previous: MapTileState | null, event:
  | { type: "reset" }
  | { type: "failure"; threshold: number }
  | { type: "idle"; tiles: Iterable<string>; failed: { has(key: string): boolean }; policy: "any" | "all" }
): MapTileState {
  const clear = { failures: 0, visible: false };
  if (event.type === "reset") return clear;
  if (event.type === "failure") {
    const failures = (previous?.failures ?? 0) + 1;
    return { failures, visible: failures >= event.threshold };
  }
  const tiles = new Set(event.tiles);
  // 요청이 없던 프레임은 복구의 증거가 아니다.
  if (!tiles.size) return previous ?? clear;
  let failures = 0;
  for (const key of tiles) if (event.failed.has(key)) failures++;
  return { failures, visible: event.policy === "all" ? failures === tiles.size : failures > 0 };
}

/** 앱에서 정한 안내 문구와 재시도 동작만 노출한다. */
export function MapTileNotice({ state, message = "지도 배경을 불러오지 못했습니다.", onRetry, retryDisabled, className }: {
  state: MapTileState | null;
  message?: string;
  onRetry?: () => void;
  retryDisabled?: boolean;
  className?: string;
}) {
  if (!state?.visible) return null;
  return <div className={className} data-slot="map-tile-notice">
    <span role="status"><TriangleAlertIcon aria-hidden="true" size={16} />{message}</span>
    {onRetry && <button type="button" data-slot="map-tile-retry" disabled={retryDisabled}
      onClick={event => { event.stopPropagation(); onRetry(); }}>다시 시도</button>}
  </div>;
}
