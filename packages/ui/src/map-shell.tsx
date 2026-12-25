// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-forest@cb22fc80b2e19bedef9bd0eac7057d8d9374b6be packages/kor-travel-forest-web/components/forest-app.tsx (GPL-3.0-or-later)
// Derived-From: ForestApp, TopBar, HomeList, Results, PlaceRow, bunchPixels
// Modified: 2026-12-25 — 숲·산에 매인 자료와 문구를 빼고 배치와 동작만 남긴다. 색과 표시 모양은 앱이 토큰으로 정한다.
"use client";

import { SearchIcon, XIcon } from "lucide-react";
import { Children, useCallback, useEffect, useEffectEvent, useRef, useState, useSyncExternalStore, type ComponentProps, type CSSProperties, type ReactNode } from "react";
import { useTypedBeforeReady } from "./typed-before-ready.js";
import { useImeSearch } from "./use-ime-search.js";
import { cn } from "./utils.js";

/** 목록과 상세를 왼쪽 패널에 두는 조건. 눕힌 휴대폰은 아래 시트를 두면 지도가 남지 않는다. map-shell.css와 같다. */
export const MAP_SHELL_WIDE = "(min-width: 64rem), (min-width: 37.5rem) and (max-height: 30rem)";

const onResize = (notify: () => void) => {
  window.addEventListener("resize", notify);
  return () => window.removeEventListener("resize", notify);
};

/**
 * 목록 시트가 지도를 가리는 높이. `sheet`를 `MapShell`에 주고, 지도를 옮기거나 범위를 물을 때 `cover`만큼 아래를 비운다.
 * 줄을 낼 수 없으면(`listed`가 false) 머리글과 아래 줄만 남긴다. 0곳일 때는 `listed`를 그대로 둔다. 줄이면 가려졌던 곳이 보여
 * 목록이 생기고 다시 사라지기를 되풀이할 수 있다.
 */
export function useMapSheet({ wide, listed, detailOpen, height = 264, rows = 108 }: {
  wide: boolean;
  listed: boolean;
  detailOpen: boolean;
  /** 목록이 있을 때의 높이와, 그때 줄이 보이는 최소 높이(px). */
  height?: number;
  rows?: number;
}) {
  const viewport = useSyncExternalStore(onResize, () => window.innerHeight, () => 0);
  const [frame, setFrame] = useState({ width: 0, height: 0 });
  // 같은 폭에서는 늘기만 한다. 요약의 줄 수가 바뀔 때마다 지도에 묻는 범위가 흔들리지 않게 한다.
  const onFrameChange = useCallback((next: number) => {
    const width = window.innerWidth;
    setFrame(last => last.width === width && last.height >= next ? last : { width, height: next });
  }, []);
  if (wide) return { sheet: 0, cover: 0, onFrameChange };
  const sheet = Math.min(listed ? Math.max(height, frame.height + rows) : frame.height, Math.round((viewport || 900) * .6));
  // 상세의 요약 높이는 map-shell.css의 --kt-detail-peek와 같다.
  return { sheet, cover: detailOpen ? Math.min(500, Math.round(viewport * .58)) : sheet, onFrameChange };
}

/** 화면 전체의 지도와 그 위의 검색, 칩, 목록, 상세. `panel`에는 `MapShellTop`과 `MapShellBody`를, 자식에는 지도를 넣는다. */
export function MapShell({ panel, sheet, detailOpen, className, style, children, ...props }: ComponentProps<"div"> & {
  panel: ReactNode;
  sheet: number;
  detailOpen: boolean;
}) {
  return <div data-slot="map-shell" data-detail={detailOpen ? "" : undefined} className={cn("kt-map-shell", className)}
    style={{ "--kt-map-sheet": `${sheet}px`, ...style } as CSSProperties} {...props}>
    <div className="kt-map-shell-panel">{panel}</div>
    {children}
  </div>;
}

/** 휴대폰에서는 지도 위에 뜨고 넓은 화면에서는 패널의 머리가 된다. 이름은 넓은 화면에서만 보인다. */
export function MapShellTop({ title, children, className, ...props }: Omit<ComponentProps<"header">, "title"> & { title: ReactNode }) {
  return <header data-slot="map-shell-top" className={cn("kt-map-shell-top", className)} {...props}>
    <h1 className="kt-map-shell-brand">{title}</h1>
    {children}
  </header>;
}

/** 목록, 검색 결과, `DetailSheet`가 같은 자리에 겹친다. */
export function MapShellBody({ className, ...props }: ComponentProps<"div">) {
  return <div data-slot="map-shell-body" className={cn("kt-map-shell-body", className)} {...props} />;
}

export interface MapShellSearchProps {
  label: string;
  placeholder: string;
  value: string;
  /** 밖에서 비우거나 바꿀 때 새 값을 준다. */
  resetKey: string | number;
  onCommit: (query: string) => void;
  /** 지우기 단추. `value`를 비우고 `resetKey`를 바꾼다. */
  onClear: () => void;
  clearLabel?: string;
  maxLength?: number;
}

/** 적는 동안 찾는다. 한글을 조합하는 중에는 기다린다. */
export function MapShellSearch({ label, placeholder, value, resetKey, onCommit, onClear, clearLabel = "검색 지우기", maxLength = 40 }: MapShellSearchProps) {
  const input = useRef<HTMLInputElement>(null);
  const refocus = useRef(false);
  const search = useImeSearch({ value, resetKey, normalize: text => text.trim(), onCommit });
  useTypedBeforeReady(input, search.inputProps.value, search.inputProps.onChange);
  // 지우면 입력칸이 새로 생긴다. 지우기 단추로 지웠을 때는 새 입력칸에서 이어 쓰게 한다.
  useEffect(() => {
    if (!refocus.current) return;
    refocus.current = false;
    input.current?.focus();
  }, [resetKey]);
  return <search data-slot="map-shell-search" className="kt-map-shell-search">
    <SearchIcon aria-hidden="true" />
    <input key={search.inputKey} ref={input} type="search" aria-label={label} placeholder={placeholder} autoComplete="off" enterKeyHint="search" maxLength={maxLength} {...search.inputProps} />
    {search.inputProps.value ? <button type="button" aria-label={clearLabel} onClick={() => { refocus.current = true; onClear(); }}><XIcon aria-hidden="true" /></button> : null}
  </search>;
}

export function MapShellChips({ label, className, ...props }: ComponentProps<"div"> & { label: string }) {
  return <div role="group" data-slot="map-shell-chips" aria-label={label} className={cn("kt-map-shell-chips", className)} {...props} />;
}

/** `mark`에는 지도 표식과 같은 색과 모양을 넣어 범례를 겸한다. */
export function MapShellChip({ pressed, mark, className, children, ...props }: ComponentProps<"button"> & { pressed: boolean; mark?: ReactNode }) {
  return <button type="button" data-slot="map-shell-chip" aria-pressed={pressed} className={cn("kt-map-shell-chip", className)} {...props}>{mark}{children}</button>;
}

/** 종류의 색 점. 색만으로 뜻을 전하지 않도록 옆에 이름을 적는다. */
export function MapDot({ color }: { color: string }) {
  return <i data-slot="map-dot" className="kt-map-dot" style={{ "--kt-map-mark": color } as CSSProperties} aria-hidden="true" />;
}

/** 휴대폰의 목록 손잡이. 누르거나 위아래로 밀면 한 단계 바뀐다. */
function ListHandle({ expanded, onExpandedChange }: { expanded: boolean; onExpandedChange: (expanded: boolean) => void }) {
  const from = useRef<number | null>(null);
  const swiped = useRef(false);
  return <button type="button" className="kt-map-shell-handle" aria-label={expanded ? "목록 줄이기" : "목록 크게 보기"} aria-expanded={expanded}
    onPointerDown={event => {
      from.current = event.clientY;
      swiped.current = false;
      event.currentTarget.setPointerCapture(event.pointerId);
    }}
    onPointerCancel={() => { from.current = null; }}
    onPointerUp={event => {
      const moved = event.clientY - (from.current ?? event.clientY);
      from.current = null;
      if (Math.abs(moved) < 24) return;
      swiped.current = true;
      onExpandedChange(moved < 0);
    }}
    onClick={event => {
      // 터치로 밀면 click이 오지 않아 표시가 남는다. 키보드로 누른 것(detail 0)은 언제나 받는다.
      if (!swiped.current || event.detail === 0) onExpandedChange(!expanded);
      swiped.current = false;
    }} />;
}

export interface MapListSheetProps {
  label: string;
  expanded: boolean;
  onExpandedChange: (expanded: boolean) => void;
  /** 상세나 검색 결과가 위에 있으면 켠다. 자리와 스크롤은 그대로 남는다. */
  hidden?: boolean;
  /** 새 자료를 기다리는 동안 앞의 목록을 흐리게 보인다. */
  stale?: boolean;
  head: ReactNode;
  foot?: ReactNode;
  /** `useMapSheet`의 `onFrameChange`. 글자 크기와 폭에 따라 달라지는 틀의 높이를 알린다. */
  onFrameChange: (height: number) => void;
  children?: ReactNode;
}

/** "이 화면"의 목록. 휴대폰에서는 아래 시트, 넓은 화면에서는 왼쪽 패널이다. */
export function MapListSheet({ label, expanded, onExpandedChange, hidden = false, stale = false, head, foot, onFrameChange, children }: MapListSheetProps) {
  const box = useRef<HTMLElement>(null);
  const measure = useEffectEvent((parts: HTMLElement[]) => onFrameChange(parts.reduce((sum, part) => sum + part.offsetHeight, 0)));
  useEffect(() => {
    const parts = [...box.current?.querySelectorAll<HTMLElement>(":scope > :not(.kt-map-shell-scroll)") ?? []];
    const observer = new ResizeObserver(() => measure(parts));
    for (const part of parts) observer.observe(part);
    return () => observer.disconnect();
  }, []);
  return <section ref={box} data-slot="map-list-sheet" className="kt-map-shell-list" aria-label={label} data-expanded={expanded} data-stale={stale || undefined} inert={hidden}>
    <ListHandle expanded={expanded} onExpandedChange={onExpandedChange} />
    <div className="kt-map-shell-head">{head}</div>
    <div className="kt-map-shell-scroll">{children}</div>
    <div className="kt-map-shell-foot">{foot}</div>
  </section>;
}

/**
 * 검색 결과. 휴대폰에서는 화면을 채우고 넓은 화면에서는 패널을 채운다.
 * 늘 그려 두고 `open`만 바꾸면 첫 안내도 화면 읽기 프로그램이 읽는다. 닫혀 있을 때는 빈 안내 자리만 남는다.
 */
export function MapSearchResults({ label, status, open = true, hidden = false, children }: {
  label: string;
  status: ReactNode;
  open?: boolean;
  /** 상세가 위에 있으면 켠다. */
  hidden?: boolean;
  children?: ReactNode;
}) {
  return <section data-slot="map-search-results" className="kt-map-shell-results" data-closed={open ? undefined : ""} aria-label={open ? label : undefined} inert={hidden}>
    <p className="kt-map-quiet" role="status">{open ? status : null}</p>
    {open && <div className="kt-map-shell-scroll">{children}</div>}
  </section>;
}

export function MapRows({ className, ...props }: ComponentProps<"ul">) {
  return <ul data-slot="map-rows" className={cn("kt-map-rows", className)} {...props} />;
}

/** 목록 한 줄. `lines`는 이름 아래에 한 줄씩 놓인다. 누를 일이 없으면 `onSelect`를 뺀다. */
export function MapRow({ mark, title, aside, lines = [], onSelect }: { mark: ReactNode; title: ReactNode; aside?: ReactNode; lines?: readonly ReactNode[]; onSelect?: () => void }) {
  const content = <>
    <span className="kt-map-row-mark">{mark}</span>
    <strong>{title}</strong>
    <span className="kt-map-quiet">{aside}</span>
    {Children.map(lines, line => line ? <span className="kt-map-quiet kt-map-row-line">{line}</span> : null)}
  </>;
  return <li data-slot="map-row">{onSelect
    ? <button type="button" className="kt-map-row" onClick={onSelect}>{content}</button>
    : <div className="kt-map-row">{content}</div>}</li>;
}

/** 상세의 정보 표. 값이 없는 줄은 앱이 뺀다. */
export function MapFacts({ items, className }: { items: readonly (readonly [label: string, value: ReactNode])[]; className?: string }) {
  return <dl data-slot="map-facts" className={cn("kt-map-facts", className)}>{items.map(([label, value]) =>
    <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>;
}

/** 묶음 표식의 지름(px). 안에 든 수가 많을수록 크다. */
export const mapClusterSize = (count: number) => count > 99 ? 46 : count > 19 ? 40 : count > 5 ? 34 : 30;

/**
 * 지도 표식의 모양. 지도 라이브러리의 표식 안에 넣는다. 누르는 자리는 44px이고 이름은 바깥 표식이 갖는다.
 * 색은 `color`, 모양은 `children`이다. 뜻이 다른 표식은 색 말고 모양도 다르게 한다. 내용이 길면 알약 모양으로 늘어난다.
 */
export function MapMark({ color, size, label, className, children }: {
  color?: string;
  size?: "small" | "chosen";
  /** 표식 아래의 짧은 글자. */
  label?: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  return <span data-slot="map-mark" data-size={size} className={cn("kt-map-mark", className)} style={color ? { "--kt-map-mark": color } as CSSProperties : undefined}>
    <span className="kt-map-mark-shape">{children}</span>
    {label != null ? <span className="kt-map-mark-label" aria-hidden="true">{label}</span> : null}
  </span>;
}

export function MapClusterMark({ count }: { count: number }) {
  return <span data-slot="map-cluster-mark" className="kt-map-mark" data-cluster="" style={{ "--kt-map-size": `${mapClusterSize(count)}px` } as CSSProperties}>
    <span className="kt-map-mark-shape">{count.toLocaleString("ko-KR")}</span>
  </span>;
}
