// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { useRef, useState } from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { useChartColors } from "../src/chart-colors";
import { useChartTimeKeys } from "../src/chart-time-selector";
import { isMapMarkerVisible, useClusterZoom, type ClusterZoomMap } from "../src/cluster-zoom";
import { useMediaQuery } from "../src/use-media-query";

afterEach(() => {
  vi.restoreAllMocks();
  document.documentElement.removeAttribute("style");
  document.body.removeAttribute("style");
});

it("화면 조건이 바뀌면 다시 읽고, 조건을 읽을 수 없으면 false다", () => {
  const media = Object.assign(new EventTarget(), { matches: true });
  vi.stubGlobal("matchMedia", () => media);
  const { result, unmount } = renderHook(() => useMediaQuery("(min-width: 1px)"));
  expect(result.current).toBe(true);
  act(() => { media.matches = false; media.dispatchEvent(new Event("change")); });
  expect(result.current).toBe(false);
  unmount();
  vi.stubGlobal("matchMedia", undefined);
  expect(renderHook(() => useMediaQuery("(min-width: 1px)")).result.current).toBe(false);
});

it("이름 순서대로 색을 읽고, 화면의 색이 바뀔 때만 새 배열을 준다", async () => {
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  document.documentElement.style.setProperty("--a", "red");
  document.documentElement.style.setProperty("--b", "blue");
  const seen: (readonly string[])[] = [];
  function Chart() {
    const host = useRef<HTMLDivElement>(null);
    const colors = useChartColors(host, ["--b", "--a"]);
    seen.push(colors);
    return <div ref={host} data-testid="host">{colors.join(",")}</div>;
  }
  render(<Chart />);
  expect(screen.getByTestId("host")).toHaveTextContent("blue,red");
  const before = seen.at(-1);
  await act(async () => { document.body.style.color = "green"; });
  expect(seen.at(-1)).toBe(before);
  await act(async () => { document.documentElement.style.setProperty("--a", "black"); });
  expect(screen.getByTestId("host")).toHaveTextContent("blue,black");
});

it("앱이 그린 단추에서 키로 시점을 고르고, 사라진 시점은 해제한다", () => {
  function Chart({ times }: { times: number[] }) {
    const [selected, setSelected] = useState<number | null>(null);
    const { active, onKeyDown } = useChartTimeKeys({ times, selected, onChange: setSelected, clearOnEscape: true });
    return <button onKeyDown={onKeyDown}>{active ?? "없음"}</button>;
  }
  const { rerender } = render(<Chart times={[1, 2, 3]} />);
  const button = screen.getByRole("button");
  const key = (name: string, init = {}) => fireEvent.keyDown(button, { key: name, ...init });
  key("End");
  expect(button).toHaveTextContent("3");
  key("ArrowLeft");
  key("ArrowLeft", { altKey: true });
  expect(button).toHaveTextContent("2");
  key("Escape");
  expect(button).toHaveTextContent("없음");
  key("Home");
  rerender(<Chart times={[2, 3]} />);
  expect(button).toHaveTextContent("없음");
  key("ArrowLeft");
  expect(button).toHaveTextContent("2");
});

/** 지도 대역. `fly`로 도착시키고 표식은 진짜 요소로 둔다. */
class FakeMap implements ClusterZoomMap {
  root = document.createElement("div");
  listeners = new Map<string, Set<() => void>>();
  center = { lng: 0, lat: 0 };
  zoom = 5;
  moving = false;
  getCenter = () => this.center;
  getZoom = () => this.zoom;
  getBounds = () => ({ getWest: () => this.center.lng, getSouth: () => this.center.lat, getEast: () => this.center.lng + 1, getNorth: () => this.center.lat + 1 });
  getContainer = () => this.root;
  isMoving = () => this.moving;
  stop = () => { if (this.moving) { this.moving = false; this.emit("moveend"); } };
  on = (type: string, listener: () => void) => { this.listeners.set(type, (this.listeners.get(type) ?? new Set()).add(listener)); };
  off = (type: string, listener: () => void) => { this.listeners.get(type)?.delete(listener); };
  emit(type: string) { for (const listener of [...this.listeners.get(type) ?? []]) listener(); }
  fly(lng: number, lat: number, zoom: number) { this.emit("movestart"); this.center = { lng, lat }; this.zoom = zoom; this.emit("moveend"); }
  get count() { return [...this.listeners.values()].reduce((sum, set) => sum + set.size, 0); }
}
const target = { center: [127, 37] as const, zoom: 10 };
let map: FakeMap;
beforeEach(() => {
  map = new FakeMap();
  const box = (width: number, left = 0) => ({ width, height: width, left, right: left + width, top: 0, bottom: width }) as DOMRect;
  map.root.getBoundingClientRect = () => box(300);
  // 지점 둘, 묶음 하나, 화면 밖의 지점 하나.
  for (const [left, cluster] of [[10, false], [50, false], [90, true], [900, false]] as const) {
    const marker = document.createElement("div");
    marker.className = "maplibregl-marker";
    marker.setAttribute("role", "button");
    if (cluster) marker.dataset.isCluster = "true";
    marker.getBoundingClientRect = () => box(20, left);
    map.root.append(marker);
  }
});
const frames = () => act(() => new Promise<void>(resolve => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(() => resolve())))));
function mount(scope = "가") {
  let zoom!: ReturnType<typeof useClusterZoom>;
  function Probe({ scope }: { scope: string }) { zoom = useClusterZoom(scope); return <>{zoom.status}</>; }
  const view = render(<Probe scope={scope} />);
  return { get zoom() { return zoom; }, rescope: (next: string) => view.rerender(<Probe scope={next} />) };
}
const DONE = "확대했습니다. 지점 2개와 묶음 1개가 보입니다.";

it("경계에 닿기만 하거나 크기가 없는 표식은 빼고 일부만 보이는 표식은 센다", () => {
  const view = new DOMRect(10, 20, 100, 100);
  const marker = document.createElement("button");
  Object.defineProperty(marker, "checkVisibility", { value: undefined });
  const visible = (x: number, y: number, width = 10, height = 10) => {
    marker.getBoundingClientRect = () => new DOMRect(x, y, width, height);
    return isMapMarkerVisible(marker, view);
  };
  expect(visible(0, 30)).toBe(false);
  expect(visible(110, 30)).toBe(false);
  expect(visible(30, 10)).toBe(false);
  expect(visible(30, 120)).toBe(false);
  expect(visible(30, 30, 0)).toBe(false);
  expect(visible(30, 30, 10, 0)).toBe(false);
  expect(visible(1, 11)).toBe(true);
  expect(visible(109, 119)).toBe(true);
  expect(isMapMarkerVisible(marker, new DOMRect(109, 119, 0, 10))).toBe(false);
});

it("보이는지 검사할 때 투명도와 숨김도 확인한다", () => {
  const marker = document.createElement("button");
  marker.getBoundingClientRect = () => new DOMRect(10, 10, 20, 20);
  const check = vi.fn(() => false);
  marker.checkVisibility = check;
  expect(isMapMarkerVisible(marker, new DOMRect(0, 0, 100, 100))).toBe(false);
  expect(check).toHaveBeenCalledWith({ opacityProperty: true, visibilityProperty: true });
});

it("확대한 곳에 닿고 그 범위의 결과가 그려지면 보이는 수를 한 번 알린다", async () => {
  const probe = mount();
  act(() => probe.zoom.begin(map, target));
  act(() => map.fly(127, 37, 10));
  await frames();
  expect(screen.getByRole("status")).toBeEmptyDOMElement();
  act(() => probe.zoom.settle(probe.zoom.token(map)));
  await frames();
  expect(screen.getByRole("status")).toHaveTextContent(DONE);
  expect(map.count).toBe(0);
});

it("새로 조회하지 않는 지도는 닿으면 바로 알린다", async () => {
  const probe = mount();
  act(() => probe.zoom.begin(map, target, { local: true }));
  act(() => map.fly(127, 37, 10));
  await frames();
  expect(screen.getByRole("status")).toHaveTextContent(DONE);
});

it("다른 곳에 닿거나, 기다리는 중에 움직이거나, 조회가 실패하면 알리지 않는다", async () => {
  const probe = mount();
  act(() => probe.zoom.begin(map, target, { local: true }));
  act(() => map.fly(127.1, 37, 10));
  await frames();
  expect(screen.getByRole("status")).toBeEmptyDOMElement();

  act(() => probe.zoom.begin(map, target));
  act(() => map.fly(127, 37, 10));
  const moved = probe.zoom.token(map);
  act(() => map.fly(128, 37, 10));
  act(() => probe.zoom.settle(moved));
  await frames();
  expect(screen.getByRole("status")).toBeEmptyDOMElement();

  act(() => probe.zoom.begin(map, target));
  act(() => map.fly(127, 37, 10));
  const failed = probe.zoom.token(map);
  act(() => probe.zoom.cancel(failed));
  act(() => probe.zoom.settle(failed));
  await frames();
  expect(screen.getByRole("status")).toBeEmptyDOMElement();
  expect(map.count).toBe(0);
});

it("앞의 이동이 멈추며 낸 moveend는 새 확대로 보지 않고, 거르기가 바뀌면 그만둔다", async () => {
  const probe = mount();
  map.center = { lng: 127, lat: 37 };
  map.zoom = 10;
  map.moving = true;
  act(() => probe.zoom.begin(map, target, { local: true }));
  await frames();
  expect(screen.getByRole("status")).toBeEmptyDOMElement();
  probe.rescope("나");
  expect(map.count).toBe(0);
});
