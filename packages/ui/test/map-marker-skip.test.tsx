// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { StrictMode } from "react";
import { expect, it } from "vitest";
import { useClusterZoomAnnouncement } from "../src/map-marker-skip.js";
import { focusClusterCanvas } from "../src/map-presentation.js";

type Zoom = ReturnType<ReturnType<typeof useClusterZoomAnnouncement>["begin"]>;
const counts = { points: 3, clusters: 1 };

function setup() {
  const user = userEvent.setup();
  let zoom: Zoom;
  function MapView({ scope }: { scope: string }) {
    const { begin, status } = useClusterZoomAnnouncement(scope);
    return <>
      <button onClick={() => { zoom = begin(); }}>10곳 확대</button>
      <canvas tabIndex={0} />
      <input aria-label="검색" />
      {status}
    </>;
  }
  const view = (scope: string) => <StrictMode><MapView scope={scope} /></StrictMode>;
  const { rerender, unmount } = render(view("A"));
  const button = screen.getByRole("button");
  const canvas = document.querySelector("canvas")!;
  return {
    status: screen.getByRole("status"), button, canvas, user, unmount,
    scope: (key: string) => rerender(view(key)),
    async select() {
      button.focus();
      await user.keyboard("{Enter}");
      return zoom;
    },
  };
}

it("캐시가 먼저 반영돼도 최신 이동과 일치해야 한 번 읽고 같은 수량의 다음 확대도 읽는다", async () => {
  const { select, status } = setup();
  const first = await select();
  const second = await select();
  act(() => {
    second.displayed("B", counts);
    first.moved("A");
    first.displayed("A", counts);
    first.cancel();
  });
  expect(status).toBeEmptyDOMElement();
  act(() => second.moved("B"));
  expect(status).toHaveTextContent("확대했습니다. 지점 3개와 묶음 1개가 보입니다.");
  const child = status.firstChild;
  act(() => {
    second.moved("B");
    second.displayed("B", { points: 10, clusters: 0 });
  });
  expect(status.firstChild).toBe(child);
  expect(status).toHaveTextContent("지점 3개");
  const third = await select();
  act(() => {
    third.moved("C");
    third.displayed("B", counts);
  });
  expect(status).toBeEmptyDOMElement();
  act(() => third.displayed("C", counts));
  expect(status.firstChild).not.toBe(child);
  expect(status).toHaveTextContent("지점 3개와 묶음 1개");
});

it("선택·필터 변경, 취소, 화면 이탈 뒤의 콜백은 무효이며 이전 문구도 복원하지 않는다", async () => {
  const { select, status, scope, unmount } = setup();
  const a = await select();
  act(() => { a.moved("x"); a.displayed("x", counts); });
  scope("B");
  scope("A");
  expect(status).toBeEmptyDOMElement();
  const b = await select();
  act(() => b.displayed("x", counts));
  scope("B");
  act(() => { b.moved("x"); b.moved("x"); });
  const c = await select();
  act(() => { c.moved("x"); c.cancel(); c.displayed("x", counts); });
  expect(status).toBeEmptyDOMElement();
  const d = await select();
  unmount();
  act(() => { d.moved("x"); d.displayed("x", counts); });
  expect(status).toBeEmptyDOMElement();
});

it("오류와 불확실한 수량은 성공으로 읽지 않고 성공한 빈 화면만 따로 알린다", async () => {
  const { select, status } = setup();
  for (const value of [null, -1, 0.5, NaN, Infinity, Number.MAX_SAFE_INTEGER + 1]) {
    const zoom = await select();
    act(() => {
      zoom.displayed("x", value === null ? null : { points: 2, clusters: value });
      zoom.moved("x");
      zoom.displayed("x", counts);
    });
    expect(status).toBeEmptyDOMElement();
  }
  const zoom = await select();
  act(() => {
    zoom.moved("x");
    zoom.displayed("previous", null);
    zoom.displayed("x", { points: 0, clusters: 0 });
  });
  expect(status).toHaveTextContent("보이는 지점과 묶음이 없습니다.");
});

it("키보드 확대 시 기존 캔버스 초점 계약을 유지하고 검색창 초점을 빼앗지 않는다", async () => {
  const { select, button, canvas, user, status } = setup();
  const zoom = await select();
  expect(focusClusterCanvas(button, canvas)).toBe(true);
  act(() => { zoom.moved("a"); zoom.displayed("a", { points: 1, clusters: 0 }); });
  expect(canvas).toHaveFocus();
  expect(status).toHaveTextContent("지점 1개가 보입니다.");
  const next = await select();
  await user.tab();
  await user.tab();
  expect(focusClusterCanvas(button, canvas)).toBe(false);
  act(() => { next.moved("b"); next.displayed("b", { points: 0, clusters: 2 }); });
  expect(screen.getByRole("textbox")).toHaveFocus();
  expect(status).toHaveTextContent("묶음 2개가 보입니다.");
});

it("이동 전 같은 범위의 캐시를 교체하면 최종 표시 결과만 읽는다", async () => {
  const { select, status } = setup();
  const failed = await select();
  act(() => {
    failed.displayed("same", counts);
    failed.displayed("same", null);
    failed.moved("same");
  });
  expect(status).toBeEmptyDOMElement();
  const updated = await select();
  act(() => {
    updated.displayed("same", counts);
    updated.displayed("same", { points: 1, clusters: 0 });
    updated.moved("same");
  });
  expect(status).toHaveTextContent("지점 1개가 보입니다.");
});
