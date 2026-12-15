// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-weather@e88ec2b3a8c6af4dd3398814941268229d19d0ef packages/kor-travel-weather-admin/frontend/components/evilcharts/charts/echarts-line-chart.test.ts (GPL-3.0-or-later)
// Derived-From: Weather의 차트 상태 격리·서버 렌더링 시험
// Modified: 2026-12-15 — 실제 공용 옵션과 브러시, 렌더러 전환과 연속 선택을 함께 검증한다.
import { act, fireEvent, render, screen } from "@testing-library/react";
import { StrictMode, useState } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { createLineState, useLineDrawing } from "../src/chart-runtime.js";
import { EChartsLineChart as Chart, escapeTooltipHtml } from "../src/echarts-line-chart.js";
import { sampleGradient } from "../src/echarts-dot.js";

function engine() {
  const zr = { on: vi.fn(), off: vi.fn(), add: vi.fn(), remove: vi.fn() };
  const listeners = new Map<string, (event: object) => void>();
  return {
    zr, listeners,
    setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn(), dispatchAction: vi.fn(),
    on: (event: string, handler: (event: object) => void) => listeners.set(event, handler),
    getWidth: () => 640, getHeight: () => 320, getZr: () => zr,
    getOption: () => ({ dataZoom: [{ start: 25, end: 75 }] }),
  };
}

const init = vi.hoisted(() => vi.fn<() => ReturnType<typeof engine>>());
vi.mock("echarts/core", async (original) => ({ ...await original<typeof import("echarts/core")>(), init }));
vi.mock("../src/chart-runtime.js", { spy: true });

beforeEach(() => {
  init.mockClear().mockImplementation(engine);
  vi.stubGlobal("ResizeObserver", class { observe() {} disconnect() {} });
  vi.stubGlobal("matchMedia", () => ({ matches: false, addListener() {}, addEventListener() {}, removeEventListener() {} }));
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
});
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

const data = [0, -0.0001, null, 2, 3].map((value, i) => ({ day: String(i), value }));
const config = { value: { label: "관측값", colors: { light: ["var(--brand)"] } } };
const latest = () => init.mock.results.at(-1)!.value;
const option = () => latest().setOption.mock.calls.at(-1)![0];
const chart = (change = vi.fn(), renderer: "canvas" | "svg" = "canvas") => (
  <Chart data={data} config={config} renderer={renderer} animation={false} onSelectionChange={change}>
    <Chart.Line dataKey="value" isClickable><Chart.Dot /></Chart.Line>
    <Chart.Legend isClickable />
  </Chart>
);

it("서버 출력에 범례와 색상만 만들고 그리기 엔진을 시작하지 않는다", () => {
  const html = renderToStaticMarkup(chart());
  expect(html).toContain("--color-value-0: var(--brand)");
  expect(html).toContain("관측값");
  expect(html).toContain('aria-pressed="true"');
  expect(init).not.toHaveBeenCalled();
});

it("다시 렌더링해도 상태는 차트마다 한 번 생성한다", () => {
  const create = vi.mocked(createLineState).mockClear();
  const draw = vi.mocked(useLineDrawing).mockClear().mockImplementation(function useRedraw() {
    const [redrawn, setRedrawn] = useState(false);
    if (!redrawn) setRedrawn(true);
  });
  try {
    renderToStaticMarkup(chart());
    renderToStaticMarkup(chart());
    expect(create).toHaveBeenCalledTimes(2);
    expect(draw).toHaveBeenCalledTimes(4);
    expect(draw.mock.calls[0]![0].live).toBe(draw.mock.calls[1]![0].live);
    expect(draw.mock.calls[0]![0].live).not.toBe(draw.mock.calls[2]![0].live);
  } finally {
    draw.mockRestore();
  }
});

it("StrictMode에서 같은 배치의 연속 선택을 보존하고 최신 콜백만 호출한다", () => {
  const first = vi.fn(), next = vi.fn();
  const { rerender } = render(<StrictMode>{chart(first)}</StrictMode>);
  const button = screen.getByRole("button");
  const create = vi.mocked(createLineState).mockClear();
  act(() => { button.click(); button.click(); });
  fireEvent.click(button);
  expect(first.mock.calls).toEqual([["value"], [null], ["value"]]);
  rerender(<StrictMode>{chart(next)}</StrictMode>);
  fireEvent.click(button);
  expect(first).toHaveBeenCalledTimes(3);
  expect(next.mock.calls).toEqual([[null]]);
  expect(create).not.toHaveBeenCalled();
});

it("렌더러 교체 전 리스너를 정리하고 차트에서 선택한 계열을 범례에 유지한다", () => {
  const change = vi.fn();
  const { rerender, unmount } = render(chart(change));
  const first = latest();
  act(() => first.listeners.get("click")!({ seriesIndex: 0 }));
  expect(change.mock.calls).toEqual([["value"]]);
  expect(init).toHaveBeenCalledTimes(1);
  rerender(chart(change, "svg"));
  expect(init).toHaveBeenCalledTimes(2);
  expect(init).toHaveBeenLastCalledWith(expect.any(HTMLElement), null, { renderer: "svg" });
  expect(first.zr.off.mock.calls).toEqual(first.zr.on.mock.calls);
  expect(first.zr.off).toHaveBeenCalledBefore(first.dispose);
  expect(first.dispose).toHaveBeenCalledOnce();
  fireEvent.click(screen.getByRole("button"));
  expect(change.mock.calls).toEqual([["value"], [null]]);
  unmount();
  expect(latest().dispose).toHaveBeenCalledOnce();
});

it("빈 배열과 결측 구간을 구분하고 축·미리보기·확대 범위를 유지한다", () => {
  const zoom = vi.fn(), label = vi.fn((value: string) => value);
  const view = (rows: typeof data, renderer: "canvas" | "svg") => (
    <Chart data={rows} config={config} renderer={renderer} animation={false}>
      <Chart.XAxis dataKey="day" tickFormatter={value => value + "일"} />
      <Chart.YAxis tickFormatter={value => value + "°"} />
      <Chart.Grid />
      <Chart.Line dataKey="value" strokeWidth={2} />
      <Chart.Brush height={42} formatLabel={label} onChange={zoom} />
    </Chart>
  );
  const { rerender } = render(view([], "canvas"));
  expect(option().series[0].data).toEqual([]);
  expect(label).not.toHaveBeenCalled();
  act(() => latest().listeners.get("datazoom")!({}));
  expect(zoom).not.toHaveBeenCalled();
  rerender(view(data, "canvas"));
  expect(option().series[0]).toMatchObject({ connectNulls: false, data: [0, -0.0001, null, 2, 3], lineStyle: { width: 2 } });
  expect(option().series[1]).toMatchObject({ id: "__mini-value", xAxisIndex: 1, silent: true });
  expect(option().xAxis[0].axisLabel.formatter("5", 0)).toBe("5일");
  expect(option().yAxis[0].axisLabel.formatter(0, 0)).toBe("0°");
  expect(option().yAxis[0].splitLine.show).toBe(true);
  act(() => latest().listeners.get("datazoom")!({}));
  expect(zoom.mock.calls).toEqual([[{ startIndex: 1, endIndex: 3 }]]);
  rerender(view(data, "svg"));
  expect(option().dataZoom[0]).toMatchObject({ start: 25, end: 75, height: 42, xAxisIndex: [0] });
  expect(label).toHaveBeenCalledWith("3", 3);
});

it("툴팁에서 축·레이블·값을 이스케이프하고 보조 계열은 중복 표시하지 않는다", () => {
  render(<Chart data={data} config={{ value: { label: "<관측>" } }}>
    <Chart.Line dataKey="value" enableBufferLine />
    <Chart.Tooltip position="fixed" variant="frosted-glass" />
  </Chart>);
  const { formatter, position } = option().tooltip;
  const html = formatter([
    { axisValue: "<일>", seriesId: "__buffer-value", value: -0.0001 },
    { seriesId: "value", value: -0.0001 },
    { seriesId: "__glow-0-value", value: 99 },
    { seriesId: "other", value: "<img>" },
  ]);
  expect(html).toContain("&lt;일&gt;");
  expect(html).toContain("&lt;관측&gt;");
  expect(html).toContain("&lt;img&gt;");
  expect(html).toContain("backdrop-blur-md");
  expect(html.match(/-0\.0001/g)).toHaveLength(1);
  expect(html).not.toContain("99");
  expect(escapeTooltipHtml(`<>&"'`)).toBe("&lt;&gt;&amp;&quot;&#39;");
  expect(position([100, 40], null, null, null, { contentSize: [50, 30] })).toEqual([75, 8]);
});

it("앱이 지정한 시간축과 사용자 계열을 그대로 전달한다", () => {
  const series = [{ type: "custom", renderItem: vi.fn() }];
  render(<Chart data={[]} config={{}} chartOptions={{ xAxis: { type: "time" }, series }} />);
  expect(option().xAxis.type).toBe("time");
  expect(option().series).toBe(series);
});

it("점의 위치에서 계열 색상과 투명도를 함께 보간한다", () => {
  expect(sampleGradient(["rgb(0,0,0)", "rgba(100,200,50,0.5)"], 0.5)).toBe("rgba(50, 100, 25, 0.750)");
});

it("본 차트와 미리보기에서 잘못된 관측값은 0과 구분해 비워 둔다", () => {
  const rows = [0, "0", " -3.5 ", null, "", " ", "bad", NaN, Infinity, "-Infinity", false]
    .map((value, index) => ({ day: String(index), value }));
  render(
    <Chart data={rows} config={config} animation={false}>
      <Chart.XAxis dataKey="day" />
      <Chart.Line dataKey="value" />
      <Chart.Brush height={42} />
    </Chart>,
  );
  const expected = [0, 0, -3.5, null, null, null, null, null, null, null, null];
  expect(option().series[0].data).toEqual(expected);
  expect(option().series[1].data).toEqual(expected);
});
