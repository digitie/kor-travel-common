// SPDX-License-Identifier: GPL-3.0-or-later AND MIT
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// SPDX-FileCopyrightText: 2026 Gurbinder
// Origin: kor-travel-weather@49547bc36a2c96dc034d8664dc54f65c3c661e25 packages/kor-travel-weather-admin/frontend/components/evilcharts (GPL-3.0-or-later AND MIT)
// Derived-From: https://github.com/legions-developer/evilcharts (MIT) — charts/echarts-line-chart.tsx, ui/echarts-chart.tsx, ui/echarts-legend.tsx
// Modified: 2026-12-14 — 렌더러 주입, 관찰자와 이벤트 정리, 선택과 다시 그리기 수명 통합.
/*!
MIT License

Copyright (c) 2026 Gurbinder

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
*/
"use client";

import * as React from "react";
import type { ComponentType, CSSProperties, ReactNode } from "react";

export const ECHARTS_RENDERERS = {
  canvas: "canvas",
  svg: "svg",
} as const;

export type EChartsRenderer = (typeof ECHARTS_RENDERERS)[keyof typeof ECHARTS_RENDERERS];

export const DEFAULT_ECHARTS_RENDERER = ECHARTS_RENDERERS.canvas;
export const THEMES = { light: "", dark: ".dark" } as const;
export type ThemeKey = keyof typeof THEMES;
export const THEME_KEYS = Object.keys(THEMES) as ThemeKey[];

export type AtLeastOneThemeColor =
  | { light: string[]; dark?: string[] }
  | { light?: string[]; dark: string[] };

export type ChartConfig = Record<
  string,
  {
    label?: ReactNode;
    icon?: ComponentType;
    colors?: AtLeastOneThemeColor;
  }
>;

export function getColorsCount(item: ChartConfig[string]): number {
  if (!item.colors) return 1;
  const counts = THEME_KEYS.map((theme) => item.colors?.[theme]?.length ?? 0);
  return Math.max(...counts, 1);
}

export function distributeColors(colors: string[], maxCount: number): string[] {
  const available = colors.length;
  if (!available) return [];
  if (available >= maxCount) return colors.slice(0, maxCount);

  const result: string[] = [];
  const baseSlots = Math.floor(maxCount / available);
  const extraSlots = maxCount % available;

  for (let i = 0; i < available; i++) {
    const isExtra = i >= available - extraSlots;
    const slots = baseSlots + (isExtra ? 1 : 0);
    for (let j = 0; j < slots; j++) result.push(colors[i]!);
  }

  return result;
}

export function buildChartCss(id: string, config: ChartConfig): string {
  const colorConfig = Object.entries(config).filter(([, item]) => item.colors);
  if (!colorConfig.length) return "";

  const varsFor = (theme: ThemeKey) =>
    colorConfig
      .flatMap(([key, item]) => {
        const authored = item.colors?.[theme];
        if (!authored || authored.length === 0) return [];
        return distributeColors(authored, getColorsCount(item)).map(
          (color, index) => `  --color-${key}-${index}: ${color};`,
        );
      })
      .join("\n");

  return Object.entries(THEMES)
    .map(([theme, prefix]) => `${prefix} [data-chart=${id}] {\n${varsFor(theme as ThemeKey)}\n}`)
    .join("\n");
}

let normalizerCtx: CanvasRenderingContext2D | null = null;
export function normalizeColor(value: string): string {
  const raw = value.trim();
  if (!raw || typeof document === "undefined") return raw;

  if (!normalizerCtx) {
    const canvas = document.createElement("canvas");
    canvas.width = 1;
    canvas.height = 1;
    normalizerCtx = canvas.getContext("2d", { willReadFrequently: true });
  }
  if (!normalizerCtx) return raw;

  normalizerCtx.clearRect(0, 0, 1, 1);
  normalizerCtx.fillStyle = "#000";
  normalizerCtx.fillStyle = raw; // invalid values leave the sentinel in place
  normalizerCtx.fillRect(0, 0, 1, 1);
  const [r, g, b, a = 255] = normalizerCtx.getImageData(0, 0, 1, 1).data;
  return `rgba(${r}, ${g}, ${b}, ${(a / 255).toFixed(3)})`;
}

export function withAlpha(color: string, alpha: number): string {
  const match = color.match(/rgba?\(([^)]+)\)/);
  if (!match) return color;
  const [r, g, b, a] = match[1]!.split(",").map((p) => p.trim());
  const base = a === undefined ? 1 : Number.parseFloat(a) || 0;
  return `rgba(${r}, ${g}, ${b}, ${(base * alpha).toFixed(3)})`;
}

export type ResolvedColors = {
  series: Record<string, string[]>;
  tokens: {
    mutedForeground: string;
    border: string;
    foreground: string;
    background: string;
  };
};

export function resolveColors(
  container: HTMLElement,
  config: ChartConfig,
  seriesKeys: string[],
): ResolvedColors {
  const computed = getComputedStyle(container);
  const series: Record<string, string[]> = {};

  for (const key of seriesKeys) {
    const count = getColorsCount(config[key] ?? {});
    const slots: string[] = [];
    for (let n = 0; n < count; n++) {
      const raw = computed.getPropertyValue(`--color-${key}-${n}`).trim();
      slots.push(raw ? normalizeColor(raw) : "rgba(120, 120, 120, 1)");
    }
    series[key] = slots;
  }

  const probe = document.createElement("span");
  probe.style.cssText = "position:absolute;width:0;height:0;visibility:hidden;pointer-events:none;";
  container.appendChild(probe);
  const readToken = (className: string) => {
    probe.className = className;
    return normalizeColor(getComputedStyle(probe).color);
  };
  try {
    const tokens = {
      mutedForeground: readToken("text-muted-foreground"),
      border: readToken("text-border"),
      foreground: readToken("text-foreground"),
      background: readToken("text-background"),
    };
    return { series, tokens };
  } finally {
    probe.remove();
  }
}
export function indicatorBackground(key: string, colorsCount: number): string {
  if (colorsCount <= 1) return `var(--color-${key}-0)`;
  const stops = Array.from({ length: colorsCount }, (_, i) => {
    const offset = (i / (colorsCount - 1)) * 100;
    return `var(--color-${key}-${i}) ${offset}%`;
  }).join(", ");
  return `linear-gradient(to right, ${stops})`;
}

export function flattenColor(color: string, base: string): string {
  const parse = (value: string) =>
    value
      .match(/rgba?\(([^)]+)\)/)?.[1]
      ?.split(",")
      .map((part) => Number.parseFloat(part)) ?? [0, 0, 0, 1];
  const [r = 0, g = 0, b = 0, a = 1] = parse(color);
  const [baseR = 0, baseG = 0, baseB = 0] = parse(base);
  const mix = (channel: number, baseChannel: number) =>
    Math.round(channel * a + baseChannel * (1 - a));
  return `rgb(${mix(r, baseR)}, ${mix(g, baseG)}, ${mix(b, baseB)})`;
}

export type LegendVariant =
  | "square"
  | "circle"
  | "circle-outline"
  | "rounded-square"
  | "rounded-square-outline"
  | "vertical-bar"
  | "horizontal-bar";

export function legendFillStyle(key: string, colorsCount: number): CSSProperties {
  if (colorsCount <= 1) return { backgroundColor: `var(--color-${key}-0)` };
  return { background: indicatorBackground(key, colorsCount) };
}

export function legendOutlineStyle(key: string, colorsCount: number): CSSProperties {
  const mask: CSSProperties = {
    WebkitMask: "linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0)",
    WebkitMaskComposite: "xor",
    mask: "linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0)",
    maskComposite: "exclude",
  };
  return { ...legendFillStyle(key, colorsCount), ...mask };
}

export function LegendIndicator({
  variant,
  dataKey,
  colorsCount,
}: {
  variant: LegendVariant;
  dataKey: string;
  colorsCount: number;
}) {
  const fill = legendFillStyle(dataKey, colorsCount);
  const outline = legendOutlineStyle(dataKey, colorsCount);

  switch (variant) {
    case "square":
      return <div className="h-2 w-2 shrink-0" style={fill} />;
    case "circle":
      return <div className="h-2 w-2 shrink-0 rounded-full" style={fill} />;
    case "circle-outline":
      return <div className="h-2.5 w-2.5 shrink-0 rounded-full p-[1.5px]" style={outline} />;
    case "vertical-bar":
      return <div className="h-3 w-1 shrink-0 rounded-[2px]" style={fill} />;
    case "horizontal-bar":
      return <div className="h-1 w-3 shrink-0 rounded-[2px]" style={fill} />;
    case "rounded-square-outline":
      return <div className="h-2.5 w-2.5 shrink-0 rounded-[3px] p-[1.5px]" style={outline} />;
    case "rounded-square":
    default:
      return <div className="h-2 w-2 shrink-0 rounded-[2px]" style={fill} />;
  }
}

type LegendOverlayProps = {
  seriesKeys: readonly string[];
  config: ChartConfig;
  variant: LegendVariant;
  align: "left" | "center" | "right";
  verticalAlign: "top" | "middle" | "bottom";
  selectedKey: string | null;
  hoveredKey: string | null;
  isClickable: boolean;
  onToggle: (key: string) => void;
  style: CSSProperties;
};

export function LegendOverlay({
  seriesKeys,
  config,
  variant,
  align,
  selectedKey,
  hoveredKey,
  isClickable,
  onToggle,
  style,
}: LegendOverlayProps) {
  const legendJustify =
    align === "left" ? "justify-start" : align === "center" ? "justify-center" : "justify-end";

  return (
    <div style={style} className={`flex items-center gap-4 select-none ${legendJustify}`}>
      {seriesKeys.map((key) => {
        const item = config[key];
        const colorsCount = item ? getColorsCount(item) : 1;
        const isSelected =
          (selectedKey === null || selectedKey === key) &&
          (hoveredKey === null || hoveredKey === key);
        const content = <><LegendIndicator variant={variant} dataKey={key} colorsCount={colorsCount} />{item?.label}</>;
        const className = `flex items-center gap-1.5 transition-opacity ${!isSelected ? "opacity-30" : ""}`;
        return isClickable ? (
          <button key={key} type="button" className={`${className} cursor-pointer`}
            style={{ border: 0, padding: 0, background: "none", font: "inherit", color: "inherit" }}
            aria-pressed={selectedKey === null || selectedKey === key} onClick={() => onToggle(key)}>{content}</button>
        ) : <div key={key} className={className}>{content}</div>;
      })}
    </div>
  );
}

export function legendPosition(vertical: LegendOverlayProps["verticalAlign"], bottom = 12): CSSProperties {
  return {
    position: "absolute", left: 16, right: 16, pointerEvents: "auto",
    ...(vertical === "top" ? { top: 12 } : vertical === "bottom" ? { bottom }
      : { top: "50%", transform: "translateY(-50%)" }),
  };
}

// ECharts는 소비자가 등록한다. 공용 패키지를 가져올 때는 엔진이나 DOM이 필요 없다.
interface ChartSurface {
  getWidth(): number;
  getHeight(): number;
  resize(): void;
  dispose(): void;
}

interface ChartMount<T extends ChartSurface> {
  mount: HTMLElement;
  create: (mount: HTMLElement) => T;
  chartRef: React.RefObject<T | null>;
  onResize?: () => void;
  onTheme?: () => void;
  bind?: (chart: T) => void | (() => void);
}

/** 렌더러 한 개의 소유권을 갖는다. 첫 관찰 알림으로 진입 애니메이션을 끊지 않는다. */
export function mountChart<T extends ChartSurface>({
  mount, create, chartRef, onResize, onTheme, bind,
}: ChartMount<T>): () => void {
  const chart = create(mount);
  chartRef.current = chart;
  let active = true;
  let resize: ResizeObserver | undefined;
  let theme: MutationObserver | undefined;
  let unbind: void | (() => void);
  function dispose() {
    if (!active) return;
    active = false;
    resize?.disconnect();
    theme?.disconnect();
    if (chartRef.current === chart) chartRef.current = null;
    try {
      unbind?.();
    } finally {
      chart.dispose();
    }
  }
  try {
    resize = new ResizeObserver(() => {
      if (!active || (mount.clientWidth === chart.getWidth() && mount.clientHeight === chart.getHeight())) return;
      chart.resize();
      onResize?.();
    });
    resize.observe(mount);
    if (onTheme) {
      theme = new MutationObserver(() => { if (active) onTheme(); });
      theme.observe(mount.ownerDocument.documentElement, { attributes: true, attributeFilter: ["class"] });
    }
    unbind = bind?.(chart);
    return dispose;
  } catch (error) {
    dispose();
    throw error;
  }
}

type PointerHandler = (event: { offsetX?: number; offsetY?: number }) => void;
interface LineSurface extends ChartSurface {
  on(event: string, handle: (params: unknown) => void): void;
  getZr(): {
    on(event: "mousemove" | "globalout", handle: PointerHandler): void;
    off(event: "mousemove" | "globalout", handle: PointerHandler): void;
  };
  getOption(): unknown;
  setOption(option: object, flags: { silent?: boolean; lazyUpdate?: boolean; notMerge?: boolean }): void;
  dispatchAction(action: { type: string; seriesId: string; dataIndex?: number }): void;
  containPixel(finder: { gridIndex: number }, point: number[]): boolean;
  convertFromPixel(finder: { gridIndex: number }, point: number[]): number[];
}

type BrushRange = { start: number; end: number };
type BrushGeometry = { bottom: number; height: number };
type Selection = (key: string | null) => void;
const REVEAL_PREFIX = "__reveal-";
const REVEAL_DURATION = 1000;
const LOADING_ANIMATION_DURATION = 2000;
const LOADING_SHIMMER_BAND = 0.2;
const LOADING_SHIMMER_FEATHER = 0.2;
const LOADING_STROKE_OPACITY = 0.5;

export function getLoadingData(points: number): number[] {
  const rows: number[] = [];
  let value = 30 + Math.random() * 20;
  for (let i = 0; i < points; i++) {
    value = Math.min(58, Math.max(16, value + (Math.random() - 0.5) * 16));
    rows.push(Math.round(value));
  }
  return rows;
}

function shimmerWindowStops(center: number, color: string, peak: number) {
  const half = LOADING_SHIMMER_BAND;
  const feather = LOADING_SHIMMER_FEATHER;

  const alphaAt = (x: number) => {
    const dist = Math.abs(x - center);
    if (dist <= half - feather) return peak;
    if (dist >= half) return 0;
    return peak * Math.sin(((1 - (dist - (half - feather)) / feather) * Math.PI) / 2);
  };

  const offsets = [
    0,
    center - half,
    center - half + feather,
    center,
    center + half - feather,
    center + half,
    1,
  ]
    .filter((x) => x >= 0 && x <= 1)
    .sort((a, b) => a - b);

  const stops: { offset: number; color: string }[] = [];
  for (const offset of offsets) {
    if (stops.length === 0 || offset - stops[stops.length - 1]!.offset > 1e-4) {
      stops.push({ offset, color: withAlpha(color, alphaAt(offset)) });
    }
  }
  return stops;
}

export function sliceToNull<T>(vals: readonly T[], idx: number): (T | null)[] {
  return vals.map((v, i) => (i > idx ? null : v));
}

export function sliceFrom<T>(vals: readonly T[], idx: number): (T | null)[] {
  return vals.map((v, i) => (i < idx ? null : v));
}

type LineState<Overlay> = {
  resolved: ResolvedColors | null;
  hoveredKey: string | null;
  hasRevealed: boolean;
  revealEndsAt: number;
  loadingRows: number[] | null;
  categories: string[];
  dataLength: number;
  brushRange: BrushRange;
  brushGeom: BrushGeometry | null;
  brushOverlay: Overlay | null;
  brushHover: { inside: boolean; left: boolean; right: boolean };
  seriesKeyByIndex: (string | undefined)[];
  companionIdsByKey: Map<string, string[]>;
  revealIndex: number | null;
  revealValues: Record<string, unknown[]>;
  handlers: {
    onBrushChange?: (range: { startIndex: number; endIndex: number }) => void;
    onSelectionChange?: (key: string | null) => void;
    clickableKeys: Set<string>;
    selectedDataKey: string | null;
    brushFormatLabel?: (value: string, index: number) => string;
    seriesKeys: string[];
    enableHoverHighlight: boolean;
    enableHoverReveal: boolean;
  };
  repush: () => void;
};

export function createLineState<Overlay>(): LineState<Overlay> {
  return {
    resolved: null, hoveredKey: null, hasRevealed: false, revealEndsAt: 0, loadingRows: null,
    categories: [], dataLength: 0, brushRange: { start: 0, end: 100 }, brushGeom: null,
    brushOverlay: null, brushHover: { inside: false, left: false, right: false },
    seriesKeyByIndex: [], companionIdsByKey: new Map(), revealIndex: null, revealValues: {},
    handlers: {
      clickableKeys: new Set(), selectedDataKey: null, seriesKeys: [],
      enableHoverHighlight: false, enableHoverReveal: false,
    },
    repush: () => {},
  };
}

/** React가 updater를 재실행해도 외부 알림은 한 번만 보낸다. 다음 클릭은 즉시 새 선택을 읽는다. */
export function toggleLineSelection(
  live: LineState<unknown>, key: string, chart: Pick<LineSurface, "dispatchAction"> | null,
  setSelected: Selection, setHovered: Selection,
) {
  if (live.hoveredKey !== null) {
    for (const seriesId of live.companionIdsByKey.get(live.hoveredKey) ?? []) {
      chart?.dispatchAction({ type: "downplay", seriesId });
    }
    live.hoveredKey = null;
    setHovered(null);
  }
  const next = live.handlers.selectedDataKey === key ? null : key;
  live.handlers.selectedDataKey = next;
  setSelected(next);
  live.handlers.onSelectionChange?.(next);
}

/** 드래그 도중 setOption으로 손잡이를 재생성하지 않고 별도 오버레이만 갱신한다. */
export function lineBrushOverlay(chart: Pick<ChartSurface, "getWidth" | "getHeight">, live: LineState<unknown>) {
  const { brushGeom: geom, brushRange: range, brushHover: hover, categories } = live;
  const tokens = live.resolved?.tokens;
  if (!geom || !tokens) return null;
  const format = live.handlers.brushFormatLabel;
  const label = (percent: number) => {
    const index = Math.round((percent / 100) * (categories.length - 1));
    return format?.(categories[index] ?? "", index) ?? "";
  };
  return {
    range, geom, tokens, hover, showLabels: hover.inside,
    size: { width: chart.getWidth(), height: chart.getHeight() },
    labels: format && categories.length ? { start: label(range.start), end: label(range.end) } : null,
  };
}

function bindLineEvents(
  chart: LineSurface, live: LineState<unknown>, toggleSelection: (key: string) => void,
  setHoveredDataKey: Selection, syncBrushOverlayNow: () => void,
) {
  chart.on("click", (params) => {
    const { clickableKeys: clickable } = live.handlers;
    const p = params as { seriesId?: string; seriesIndex?: number };
    const id =
      p.seriesId ??
      (typeof p.seriesIndex === "number" ? live.seriesKeyByIndex[p.seriesIndex] : undefined);
    if (typeof id === "string" && clickable.has(id)) toggleSelection(id);
  });

  chart.on("mouseover", (params) => {
    const { enableHoverHighlight: hoverOn, enableHoverReveal: revealOn } = live.handlers;
    if (!hoverOn || revealOn) return;
    if (live.handlers.selectedDataKey !== null) return;
    const p = params as { seriesId?: string; seriesIndex?: number; componentType?: string };
    if (p.componentType !== "series") return;
    const id =
      p.seriesId ??
      (typeof p.seriesIndex === "number" ? live.seriesKeyByIndex[p.seriesIndex] : undefined);
    if (typeof id !== "string" || id.startsWith("__")) return;
    live.hoveredKey = id;
    setHoveredDataKey(id);
    const companions = live.companionIdsByKey.get(id);
    if (companions) {
      for (const seriesId of companions) chart.dispatchAction({ type: "highlight", seriesId });
    }
  });
  chart.on("mouseout", () => {
    const prev = live.hoveredKey;
    if (prev === null) return;
    live.hoveredKey = null;
    setHoveredDataKey(null);
    const companions = live.companionIdsByKey.get(prev);
    if (companions) {
      for (const seriesId of companions) chart.dispatchAction({ type: "downplay", seriesId });
    }
  });

  const zr = chart.getZr();
  // 호버 위치에서 원래 선과 흐린 뒷부분이 만나도록 같은 점을 양쪽에 남긴다.
  const pushReveal = (idx: number | null) => {
    const keys = live.handlers.seriesKeys;
    const on = idx !== null;
    chart.setOption(
      {
        series: keys.flatMap((key) => [
          {
            id: key,
            data: on
              ? sliceToNull(live.revealValues[key] ?? [], idx)
              : (live.revealValues[key] ?? []),
          },
          {
            id: `${REVEAL_PREFIX}${key}`,
            data: on
              ? sliceFrom(live.revealValues[key] ?? [], idx)
              : (live.revealValues[key] ?? []),
            lineStyle: { opacity: on ? 0.3 : 0 },
          },
        ]),
      },
      { silent: true },
    );
    for (const key of keys) {
      chart.dispatchAction(
        on
          ? { type: "highlight", seriesId: key, dataIndex: idx }
          : { type: "downplay", seriesId: key },
      );
    }
  };
  const clearReveal = () => {
    if (live.revealIndex === null) return;
    live.revealIndex = null;
    pushReveal(null);
  };
  const applyReveal = (event: { offsetX?: number; offsetY?: number }) => {
    const len = live.dataLength;
    if (len < 1) return;
    const x = event.offsetX ?? -1;
    const y = event.offsetY ?? -1;
    if (!chart.containPixel({ gridIndex: 0 }, [x, y])) {
      clearReveal();
      return;
    }
    const raw = chart.convertFromPixel({ gridIndex: 0 }, [x, y])[0];
    if (raw === undefined || !Number.isFinite(raw)) return;
    const idx = Math.max(0, Math.min(len - 1, Math.round(raw)));
    if (idx === live.revealIndex) return;
    live.revealIndex = idx;
    pushReveal(idx);
  };
  const onZrRevealMove = (event: { offsetX?: number; offsetY?: number }) => {
    if (!live.handlers.enableHoverReveal) return;
    applyReveal(event);
  };
  const onZrRevealOut = () => {
    if (live.handlers.enableHoverReveal) clearReveal();
  };

  chart.on("datazoom", () => {
    const option = chart.getOption() as { dataZoom?: { start?: number; end?: number }[] };
    const zoom = option.dataZoom?.[0];
    if (!zoom) return;

    live.brushRange = { start: zoom.start ?? 0, end: zoom.end ?? 100 };
    syncBrushOverlayNow();

    const { onBrushChange: onChange } = live.handlers;
    if (!onChange) return;
    const len = live.dataLength;
    const startIndex = Math.round(((zoom.start ?? 0) / 100) * (len - 1));
    const endIndex = Math.round(((zoom.end ?? 100) / 100) * (len - 1));
    onChange({ startIndex, endIndex });
  });

  const applyHover = (next: { inside: boolean; left: boolean; right: boolean }) => {
    const prev = live.brushHover;
    if (prev.inside === next.inside && prev.left === next.left && prev.right === next.right) {
      return;
    }
    live.brushHover = next;
    syncBrushOverlayNow();
  };
  const onZrMove = (event: { offsetX?: number; offsetY?: number }) => {
    const geom = live.brushGeom;
    if (!geom) return;
    const x = event.offsetX ?? -1;
    const y = event.offsetY ?? -1;
    const top = chart.getHeight() - geom.bottom - geom.height;
    const inside = y >= top - 4 && y <= top + geom.height + 4;
    const trackLeft = 8;
    const trackWidth = Math.max(chart.getWidth() - 16, 1);
    const { start, end } = live.brushRange;
    const selectionLeft = trackLeft + (trackWidth * start) / 100;
    const selectionRight = trackLeft + (trackWidth * end) / 100;
    applyHover({
      inside,
      left: inside && Math.abs(x - selectionLeft) <= 8,
      right: inside && Math.abs(x - selectionRight) <= 8,
    });
  };
  const onZrOut = () => applyHover({ inside: false, left: false, right: false });
  zr.on("mousemove", onZrRevealMove);
  zr.on("globalout", onZrRevealOut);
  zr.on("mousemove", onZrMove);
  zr.on("globalout", onZrOut);

  return () => {
    zr.off("mousemove", onZrRevealMove);
    zr.off("globalout", onZrRevealOut);
    zr.off("mousemove", onZrMove);
    zr.off("globalout", onZrOut);
  };
}

interface LineDrawing<T extends LineSurface> {
  mountRef: React.RefObject<HTMLElement | null>;
  containerRef: React.RefObject<HTMLElement | null>;
  echartsRef: React.RefObject<T | null>;
  renderer: EChartsRenderer;
  create: (mount: HTMLElement, renderer: EChartsRenderer) => T;
  gradient: (width: number, stops: { offset: number; color: string }[]) => unknown;
  live: LineState<unknown>;
  toggleSelection: (key: string) => void;
  setHoveredDataKey: Selection;
  syncBrushOverlayNow: () => void;
  config: ChartConfig;
  seriesKeys: string[];
  buildOption: () => object;
  chartOptions?: Record<string, unknown>;
  isLoading: boolean;
  animation: boolean;
  lines: readonly { dataKey: string; strokeVariant?: string; enableBufferLine?: boolean }[];
  hasSelection: boolean;
  loadingData: () => number[];
  loadingPoints: number;
}

export function useLineDrawing<T extends LineSurface>({
  mountRef, containerRef, echartsRef, renderer, create, gradient, live, toggleSelection,
  setHoveredDataKey, syncBrushOverlayNow, config, seriesKeys, buildOption, chartOptions,
  isLoading, animation, lines, hasSelection, loadingData, loadingPoints,
}: LineDrawing<T>) {
  React.useEffect(() => {
    const mount = mountRef.current;
    if (!mount || !containerRef.current) return;
    // 렌더러 교체 시 포인터 상태만 버리고 선택한 확대 구간은 유지한다.
    live.hoveredKey = null;
    live.revealIndex = null;
    live.brushHover = { inside: false, left: false, right: false };
    setHoveredDataKey(null);
    const redraw = () => live.repush();
    const dispose = mountChart({
      mount, chartRef: echartsRef, create: node => create(node, renderer),
      onResize: redraw, onTheme: redraw,
      bind: chart => bindLineEvents(chart, live, toggleSelection, setHoveredDataKey, syncBrushOverlayNow),
    });
    return () => {
      dispose();
      live.brushOverlay = null;
      live.hasRevealed = false;
      live.revealEndsAt = 0;
      live.repush = () => {};
    };
  }, [mountRef, containerRef, echartsRef, renderer, create, live, setHoveredDataKey, toggleSelection, syncBrushOverlayNow]);

  React.useEffect(() => {
    const chart = echartsRef.current;
    const container = containerRef.current;
    if (!chart || !container) return;

    live.resolved = resolveColors(container, config, seriesKeys);

    const push = (withEntrance: boolean) => {
      chart.setOption({
        ...buildOption(),
        ...chartOptions,
        animation: withEntrance,
        animationDuration: REVEAL_DURATION,
        animationDurationUpdate: 0,
      }, { notMerge: true });
      syncBrushOverlayNow();
    };

    if (isLoading) live.hasRevealed = false;
    const shouldReveal = !live.hasRevealed && !isLoading;
    if (shouldReveal) live.hasRevealed = true;
    const revealEnabled = animation && shouldReveal;
    if (revealEnabled) live.revealEndsAt = performance.now() + REVEAL_DURATION;
    push(revealEnabled);

    live.repush = () => {
      live.resolved = resolveColors(container, config, seriesKeys);
      push(false);
    };
  }, [
    renderer,
    create,
    live,
    buildOption,
    chartOptions,
    isLoading,
    animation,
    echartsRef,
    containerRef,
    config,
    seriesKeys,
    syncBrushOverlayNow,
  ]);

  React.useEffect(() => {
    const chart = echartsRef.current;
    if (!chart || isLoading) return;
    const animatedKeys = lines
      .filter((line) => line.strokeVariant === "animated-dashed" && !line.enableBufferLine)
      .map((line) => line.dataKey);
    if (animatedKeys.length === 0 || hasSelection) return;

    let raf = 0;
    let delayTimer: ReturnType<typeof setTimeout> | undefined;
    const begin = () => {
      const loopStart = performance.now();
      const tick = (now: number) => {
        const offset = -(((now - loopStart) / 1000) % 1) * 6; // 0 → -6 per second
        chart.setOption(
          { series: animatedKeys.map((id) => ({ id, lineStyle: { dashOffset: offset } })) },
          { silent: true, lazyUpdate: true },
        );
        raf = requestAnimationFrame(tick);
      };
      raf = requestAnimationFrame(tick);
    };

    // 첫 그리기가 끝나기 전의 점선 갱신은 진입 애니메이션을 중단한다.
    const delay = Math.max(0, live.revealEndsAt - performance.now());
    if (delay > 0) delayTimer = setTimeout(begin, delay + 50);
    else begin();

    return () => {
      if (delayTimer !== undefined) clearTimeout(delayTimer);
      cancelAnimationFrame(raf);
    };
  }, [renderer, create, echartsRef, live, lines, hasSelection, isLoading]);

  const loadingFrameData = React.useEffectEvent(loadingData);
  React.useEffect(() => {
    const chart = echartsRef.current;
    if (!chart || !isLoading) return;

    let raf = 0;
    let lastPhase = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const phase = ((((now - start) / LOADING_ANIMATION_DURATION) % 1) + 1) % 1;
      if (phase < lastPhase) live.loadingRows = getLoadingData(loadingPoints);
      lastPhase = phase;

      const foreground = live.resolved?.tokens.foreground ?? "rgba(120, 120, 120, 1)";
      const w = chart.getWidth();
      const h = chart.getHeight();
      if (!w || !h) {
        raf = requestAnimationFrame(tick);
        return;
      }
      const maxT = (w + h) / (2 * w);
      const center = phase * (maxT + 2 * LOADING_SHIMMER_BAND) - LOADING_SHIMMER_BAND;
      const clip = (peak: number) =>
        gradient(w, shimmerWindowStops(center, foreground, peak));
      chart.setOption(
        {
          series: [
            {
              id: "__loading",
              data: loadingFrameData(),
              lineStyle: { color: clip(LOADING_STROKE_OPACITY), width: 1 },
            },
          ],
        },
        { silent: true, lazyUpdate: true },
      );
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [renderer, create, echartsRef, live, isLoading, loadingPoints, gradient]);
}
