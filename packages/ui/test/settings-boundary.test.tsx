// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import {
  AdminPasswordSection, ApiCheckSection, AuthEventSection, SettingsBoundary,
  useSettingsQuery, type SettingsState,
} from "../src/settings.js";

afterEach(() => { vi.unstubAllGlobals(); });

it("조회 실패 때 원문과 본문·동작을 숨기고 명시적인 재시도만 허용한다", async () => {
  const read = vi.fn().mockRejectedValueOnce(new Error("비공개 진단")).mockResolvedValueOnce("조회 결과");
  function Page() {
    const query = useSettingsQuery<string>({ sessionKey: 0, queryKey: ["기록", 1], read });
    return <SettingsBoundary sessionKey={0} state={query.state} onRetry={query.retry}
      section={{ title: "감사", actions: <button>편집</button> }}>
      {query.data}
    </SettingsBoundary>;
  }
  render(<Page />);
  expect(screen.getByRole("status")).toHaveTextContent("불러오는 중");
  expect(await screen.findByRole("alert")).toHaveTextContent("설정을 불러오지 못했습니다.");
  expect(document.body).not.toHaveTextContent("비공개 진단");
  expect(screen.queryByText("편집")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "다시 시도" }));
  expect(await screen.findByText("조회 결과")).toBeInTheDocument();
  expect(screen.getByText("편집")).toBeInTheDocument();
  expect(read).toHaveBeenCalledTimes(2);
});

it("권한 상실과 세션 변경 때 입력을 폐기하고 같은 세션의 일반 렌더에서는 보존한다", () => {
  function page(sessionKey: string | number | null, state: SettingsState = "ready") {
    return <SettingsBoundary sessionKey={sessionKey} state={state} deniedFallback={null}>
      <input aria-label="설정" />
    </SettingsBoundary>;
  }
  const view = render(page(1));
  const input = screen.getByRole("textbox");
  expect(view.container.firstChild).toBe(input);
  fireEvent.change(input, { target: { value: "임시 입력" } });
  view.rerender(page(1));
  expect(input).toHaveValue("임시 입력");
  view.rerender(page("1"));
  expect(screen.getByRole("textbox")).toHaveValue("");
  view.rerender(page("1", "denied"));
  expect(view.container).toBeEmptyDOMElement();
  for (const key of [null, "  ", NaN]) {
    view.rerender(page(key));
    expect(view.container).toBeEmptyDOMElement();
  }
});

it("권한 확인 중과 조회 실패에 앱 고유 안내를 쓰고 거부 시 재시도를 숨긴다", () => {
  const show = (state: SettingsState) => <SettingsBoundary state={state} sessionKey={null} onRetry={vi.fn()}
    loadingFallback="대기" errorFallback="오류" deniedMessage="거부">본문</SettingsBoundary>;
  const view = render(show("loading"));
  expect(view.container.textContent).toBe("대기");
  view.rerender(show("error"));
  expect(view.container.textContent).toBe("오류");
  view.rerender(show("denied"));
  expect(screen.getByRole("status")).toHaveTextContent("거부");
  expect(screen.queryByRole("button")).toBeNull();
});

it("조회 자격이 없으면 요청하지 않고 세션 교체와 무효화 뒤 늦은 응답을 버린다", async () => {
  let finish!: (result: string) => void;
  const read = vi.fn((_signal: AbortSignal) => new Promise<string>(resolve => { finish = resolve; }));
  function Result({ sessionKey, enabled = true }: { sessionKey: string | null; enabled?: boolean }) {
    const query = useSettingsQuery({ sessionKey, enabled, queryKey: "목록", read });
    return <p>{query.state}/{query.data}</p>;
  }
  const view = render(<Result sessionKey={null} />);
  expect(view.container.textContent).toBe("denied/");
  view.rerender(<Result sessionKey="가" enabled={false} />);
  expect(read).not.toHaveBeenCalled();
  view.rerender(<Result sessionKey="가" />);
  await waitFor(() => expect(read).toHaveBeenCalledTimes(1));
  const previous = finish;
  view.rerender(<Result sessionKey="나" />);
  expect(read.mock.calls[0]?.[0].aborted).toBe(true);
  await waitFor(() => expect(read).toHaveBeenCalledTimes(2));
  await act(async () => finish("현재"));
  await act(async () => previous("과거"));
  expect(view.container.textContent).toBe("ready/현재");
  view.rerender(<Result sessionKey={null} />);
  expect(view.container.textContent).toBe("denied/");
  view.rerender(<Result sessionKey="나" />);
  expect(view.container.textContent).toBe("loading/");
});

it("카드 조합은 기존 안내·조회 동작을 유지하고 세션이 없으면 마운트하지 않는다", async () => {
  const fetch = vi.fn(async () => Response.json({ version: 1 }));
  vi.stubGlobal("fetch", fetch);
  const run = vi.fn(async () => ({ id: "db", status: "ok", elapsed_ms: 2 }));
  const retry = vi.fn();
  const cards = (sessionKey: string | null) => <>
    <AdminPasswordSection sessionKey={sessionKey} description="앱 안내" />
    <ApiCheckSection sessionKey={sessionKey} checks={[{ id: "db", label: "저장소" }]} run={run} />
    <AuthEventSection sessionKey={sessionKey} title="감사" error onRetry={retry}>이전 기록</AuthEventSection>
  </>;
  const view = render(cards(null));
  expect(view.container).toBeEmptyDOMElement();
  expect(fetch).not.toHaveBeenCalled();
  view.rerender(cards("가"));
  expect(screen.getByText("앱 안내")).toBeInTheDocument();
  expect(await screen.findByLabelText("현재 비밀번호")).toBeInTheDocument();
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(screen.getByText("이전 기록")).toBeInTheDocument();
  fireEvent.click(screen.getByText("다시 시도"));
  expect(retry).toHaveBeenCalledOnce();
  fireEvent.click(screen.getByRole("button", { name: "저장소 점검" }));
  expect(await screen.findByText("정상 · 2 ms")).toBeInTheDocument();
  view.rerender(cards(null));
  expect(view.container).toBeEmptyDOMElement();
});
