// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import {
  buildChartCss, createLineState, legendPosition, lineBrushOverlay, LegendOverlay, mountChart, toggleLineSelection,
} from "../src/chart-runtime.js";

afterEach(() => vi.unstubAllGlobals());

function fixture() {
  const mount = document.createElement("div");
  const chart = {
    getWidth: () => 320, getHeight: () => 180, resize: vi.fn(), dispose: vi.fn(),
  };
  const chartRef = { current: null as typeof chart | null };
  const resize = { observe: vi.fn(), disconnect: vi.fn(), fire: () => {} };
  const theme = { observe: vi.fn(), disconnect: vi.fn(), fire: () => {} };
  vi.stubGlobal("ResizeObserver", class {
    constructor(callback: () => void) { resize.fire = callback; return resize; }
  });
  vi.stubGlobal("MutationObserver", class {
    constructor(callback: () => void) { theme.fire = callback; return theme; }
  });
  const options = { mount, create: () => chart, chartRef, onResize: vi.fn(), onTheme: vi.fn() };
  return { mount, chart, chartRef, resize, theme, options };
}

it("첫 크기 알림은 건너뛰고 크기와 테마가 바뀔 때만 다시 그린다", () => {
  const { mount, chart, chartRef, resize, theme, options } = fixture();
  Object.defineProperties(mount, { clientWidth: { value: 320 }, clientHeight: { value: 180, configurable: true } });
  const unbind = vi.fn();
  const dispose = mountChart({ ...options, bind: () => unbind });
  expect(chartRef.current).toBe(chart);
  expect(resize.observe).toHaveBeenCalledWith(mount);
  expect(theme.observe).toHaveBeenCalledWith(document.documentElement, { attributes: true, attributeFilter: ["class"] });
  resize.fire();
  expect(chart.resize).not.toHaveBeenCalled();
  expect(options.onResize).not.toHaveBeenCalled();
  Object.defineProperty(mount, "clientHeight", { value: 200 });
  resize.fire();
  theme.fire();
  expect(chart.resize).toHaveBeenCalledBefore(options.onResize);
  dispose();
  dispose();
  resize.fire();
  theme.fire();
  for (const callback of [chart.resize, options.onResize, options.onTheme, resize.disconnect,
    theme.disconnect, unbind, chart.dispose]) expect(callback).toHaveBeenCalledTimes(1);
  expect(unbind).toHaveBeenCalledBefore(chart.dispose);
  expect(chartRef.current).toBeNull();
});

it("부분 초기화가 실패해도 두 관찰자와 렌더러를 해제한다", () => {
  const { chart, chartRef, resize, theme, options } = fixture();
  expect(() => mountChart({ ...options, bind: () => { throw new Error("bind"); } })).toThrow("bind");
  expect(resize.disconnect).toHaveBeenCalledOnce();
  expect(theme.disconnect).toHaveBeenCalledOnce();
  expect(chart.dispose).toHaveBeenCalledOnce();
  expect(chartRef.current).toBeNull();
});

it("원형 차트는 크기만 맞추고 테마 변경 시에만 옵션을 다시 만든다", () => {
  const { chart, resize, theme, options } = fixture();
  const dispose = mountChart({ ...options, onResize: undefined });
  resize.fire();
  expect(chart.resize).toHaveBeenCalledOnce();
  expect(options.onTheme).not.toHaveBeenCalled();
  theme.fire();
  expect(options.onTheme).toHaveBeenCalledOnce();
  dispose();
});

it("범례는 테마별 색상 수를 맞추고 포인터 강조와 선택 상태를 구분한다", () => {
  const config = {
    temp: { label: "기온", colors: { light: ["red"], dark: ["blue", "orange"] } },
    rain: { label: "강수량" },
  };
  const css = buildChartCss("weather", config);
  expect(css).toContain("--color-temp-1: red");
  expect(css).toContain("--color-temp-1: orange");
  const props = {
    seriesKeys: ["temp", "rain"], config, variant: "circle-outline", align: "right",
    verticalAlign: "bottom", style: legendPosition("bottom", 72), selectedKey: null,
    hoveredKey: "rain", onToggle: vi.fn(),
  } as const;
  const view = render(<LegendOverlay {...props} isClickable />);
  const button = screen.getByRole("button", { name: "기온" });
  expect(button).toHaveAttribute("aria-pressed", "true");
  expect(button).toHaveClass("opacity-30");
  expect(button.parentElement).toHaveStyle({ bottom: "72px" });
  fireEvent.click(button);
  expect(props.onToggle).toHaveBeenCalledWith("temp");
  view.rerender(<LegendOverlay {...props} isClickable={false} />);
  expect(screen.queryByRole("button")).toBeNull();
});

it("선택은 강조 효과를 해제하고 한 배치 안에서도 가장 최근 콜백을 한 번씩 호출한다", () => {
  const live = createLineState();
  const chart = { dispatchAction: vi.fn() };
  const selected = vi.fn(), hovered = vi.fn(), first = vi.fn(), next = vi.fn();
  live.hoveredKey = "price";
  live.companionIdsByKey.set("price", ["__buffer-price"]);
  live.handlers.onSelectionChange = first;
  toggleLineSelection(live, "price", chart, selected, hovered);
  live.handlers.onSelectionChange = next;
  toggleLineSelection(live, "price", chart, selected, hovered);
  expect(chart.dispatchAction).toHaveBeenCalledWith({ type: "downplay", seriesId: "__buffer-price" });
  expect(hovered.mock.calls).toEqual([[null]]);
  expect(selected.mock.calls).toEqual([["price"], [null]]);
  expect(first.mock.calls).toEqual([["price"]]);
  expect(next.mock.calls).toEqual([[null]]);
});

it("확대 구간을 앱의 축 레이블과 실제 차트 크기에 맞춘다", () => {
  const live = createLineState();
  const size = { getWidth: () => 480, getHeight: () => 240 };
  expect(lineBrushOverlay(size, live)).toBeNull();
  live.resolved = { series: {}, tokens: { mutedForeground: "", border: "", foreground: "", background: "" } };
  live.brushGeom = { bottom: 8, height: 40 };
  live.brushRange = { start: 50, end: 100 };
  live.categories = ["월", "화", "수"];
  live.handlers.brushFormatLabel = (day, index) => day + index;
  expect(lineBrushOverlay(size, live)).toMatchObject({
    labels: { start: "화1", end: "수2" }, size: { width: 480, height: 240 }, showLabels: false,
  });
});
