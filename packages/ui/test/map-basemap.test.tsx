// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { useMapBasemap, type BasemapStatus } from "../src/map-engine.js";

it("관리 지도만 종류를 선택하고 장애 안내는 지도 조작을 막지 않는다", async () => {
  let notify!: (event: BasemapStatus) => void;
  const issue = vi.fn(() => { throw Error("observer"); });
  const retry = vi.fn();
  const fail: BasemapStatus = { status: "degraded", failures: 8, since: 50, retry };
  function Map({ admin = true }) {
    const m = useMapBasemap({ onIssue: issue, initialLayer: "Hybrid", copy: { title: "지도 점검" } });
    notify = m.mapProps.onBasemapStatus;
    return <><button>{m.mapProps.layerType}</button>{admin ? m.controls : m.notice}</>;
  }
  const user = userEvent.setup();
  const view = render(<Map />);
  const picker = screen.getByRole("combobox", { name: "바탕지도" });
  expect(picker).toHaveValue("Hybrid");
  expect(screen.getAllByRole("option")).toHaveLength(5);
  await user.selectOptions(picker, "midnight");
  const map = screen.getByRole("button", { name: "midnight" });
  map.focus();
  act(() => notify(fail));
  expect(map).toHaveFocus();
  expect(screen.getByRole("status")).toHaveTextContent("지도 점검");
  await user.click(screen.getByText("바탕지도 다시 불러오기"));
  expect(retry).toHaveBeenCalledOnce();
  await user.click(screen.getByRole("button", { name: "바탕지도 안내 닫기" }));
  act(() => notify(fail));
  expect(screen.queryByRole("status")).toBeNull();
  act(() => notify({ ...fail, status: "ok", since: 500 }));
  expect(issue).toHaveBeenCalledTimes(2);
  expect(issue).toHaveBeenLastCalledWith({ kind: "basemap-recovered", durationMs: 450 });
  view.rerender(<Map admin={false} />);
  expect(screen.queryByRole("combobox")).toBeNull();
  act(() => notify(fail));
  expect(screen.getByRole("status")).toBeVisible();
  act(() => notify({ ...fail, status: "ok", since: 1500 }));
  expect(screen.queryByRole("status")).toBeNull();
});

it("외부에서 제어하는 지도 종류는 선택을 상위로 알리고 상태를 복제하지 않는다", async () => {
  const change = vi.fn();
  function Map() {
    return useMapBasemap({ layerType: "Base", onLayerChange: change }).controls;
  }
  render(<Map />);
  const picker = screen.getByRole("combobox");
  await userEvent.setup().selectOptions(picker, "Satellite");
  expect(change).toHaveBeenCalledWith("Satellite");
  expect(picker).toHaveValue("Base");
});

it("지도 교체는 복구로 기록하지 않고 이전 재시도와 숨김을 모두 폐기한다", async () => {
  let notify!: (event: BasemapStatus) => void;
  const issue = vi.fn();
  const first = vi.fn();
  const next = vi.fn();
  const event: BasemapStatus = { status: "degraded", since: 1, failures: 8, retry: first };
  function Map() {
    const hook = useMapBasemap({ onIssue: issue });
    notify = hook.onBasemapStatus;
    return hook.notice;
  }
  render(<Map />);
  const user = userEvent.setup();
  for (const dismiss of [false, true]) {
    const current = { ...event, retry: dismiss ? vi.fn() : first };
    act(() => notify(current));
    if (dismiss) await user.click(screen.getByRole("button", { name: "바탕지도 안내 닫기" }));
    act(() => notify({ ...current, status: "disposed" }));
    expect(screen.queryByRole("status")).toBeNull();
  }
  act(() => notify({ ...event, retry: next }));
  act(() => notify(event));
  act(() => notify({ ...event, status: "ok" }));
  act(() => notify({ ...event, status: "disposed" }));
  await user.click(screen.getByText("바탕지도 다시 불러오기"));
  expect(first).not.toHaveBeenCalled();
  expect(next).toHaveBeenCalledOnce();
  expect(issue.mock.calls.flat().map(event => event.kind)).toEqual(Array(3).fill("basemap-degraded"));
});

it("새 지도가 먼저 장애를 알리면 늦은 이전 지도 이벤트는 재시도와 복구 시간에 영향을 주지 않는다", async () => {
  let notify!: (event: BasemapStatus) => void;
  const issue = vi.fn();
  const old: BasemapStatus = { status: "degraded", since: 10, failures: 8, retry: vi.fn() };
  const current = { ...old, since: 100, retry: vi.fn() };
  function Map() {
    const hook = useMapBasemap({ onIssue: issue });
    notify = hook.onBasemapStatus;
    return hook.notice;
  }
  render(<Map />);
  const user = userEvent.setup();
  act(() => notify(old));
  await user.click(screen.getByRole("button", { name: "바탕지도 안내 닫기" }));
  act(() => notify(current));
  for (const status of ["ok", "degraded", "disposed"] as const) {
    act(() => notify({ ...old, status, since: 150 }));
    expect(screen.getByRole("status")).toBeVisible();
  }
  screen.getByRole("button", { name: "바탕지도 다시 불러오기" }).focus();
  await user.keyboard("{Enter}");
  expect(old.retry).not.toHaveBeenCalled();
  expect(current.retry).toHaveBeenCalledOnce();
  act(() => notify({ ...current, status: "ok", since: 600 }));
  act(() => notify({ ...current, status: "ok", since: 700 }));
  expect(screen.queryByRole("status")).toBeNull();
  expect(issue.mock.calls.map(([event]) => event)).toEqual([
    { kind: "basemap-degraded" }, { kind: "basemap-degraded" },
    { kind: "basemap-recovered", durationMs: 500 },
  ]);
});
