// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { startTransition, Suspense, useState } from "react";
import { OpsSessionBoundary } from "../src/ops-session.js";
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
  expect(screen.getByRole("textbox")).toBe(input);
  expect(screen.getByRole("textbox")).toHaveValue("임시 입력");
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
    <AuthEventSection sessionKey={sessionKey} rowsSessionKey={sessionKey} title="감사" error onRetry={retry}>이전 기록</AuthEventSection>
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

it("공개 안내 외에는 제목·설명·작업을 마운트하지 않고 무효 세션의 재시도도 막는다", () => {
  const panel = (state: SettingsState) => <SettingsBoundary state={state} sessionKey={null} onRetry={vi.fn()}
    section={{ title: "이전 계정", description: <button>설명 동작</button>, actions: <button>작업</button> }}>
    본문
  </SettingsBoundary>;
  const view = render(panel("denied"));
  for (const state of ["denied", "loading", "error", "ready"] as const) {
    view.rerender(panel(state));
    expect(screen.queryByText("이전 계정")).toBeNull();
    expect(screen.queryByText("본문")).toBeNull();
    expect(screen.queryByRole("button")).toBeNull();
  }
});

it("숫자가 유한하지 않으면 null 필터의 결과를 재사용하거나 새로 요청하지 않는다", async () => {
  const read = vi.fn(async () => "기존 결과");
  function Filter({ value }: { value: number | null }) {
    const query = useSettingsQuery({ queryKey: [value], sessionKey: 1, read });
    return <p>{query.state}/{query.data}</p>;
  }
  const view = render(<Filter value={null} />);
  await screen.findByText("ready/기존 결과");
  for (const value of [NaN, Infinity, -Infinity]) {
    view.rerender(<Filter value={value} />);
    expect(view.container.textContent).toBe("error/");
  }
  expect(read).toHaveBeenCalledOnce();
});

it("감사 기록은 같은 세대 갱신에만 남고 이전 세대의 행·오류·페이지 동작은 함께 가린다", () => {
  function audit(sessionKey: string, rowsSessionKey: string, loading = false, failed = false) {
    return <AuthEventSection sessionKey={sessionKey} rowsSessionKey={rowsSessionKey}
      rows={[{ id: "1", type: "login", outcome: "success", at: "2026-12-17T00:00:00Z", username: rowsSessionKey + " 사용자" }]}
      loading={loading} error={failed && "이전 오류"} onRetry={vi.fn()}
      title="감사" actions={<button>새로고침</button>}>
      <button>이전 페이지</button>
    </AuthEventSection>;
  }
  const view = render(audit("가", "가"));
  expect(screen.getByText("가 사용자")).toBeVisible();
  view.rerender(audit("가", "가", true));
  expect(screen.getByText("가 사용자")).toBeVisible();
  expect(screen.getByText("이전 페이지")).toBeVisible();
  view.rerender(audit("나", "가", true));
  expect(screen.getByRole("status")).toBeVisible();
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
  view.rerender(audit("나", "가", false, true));
  expect(screen.getByRole("alert")).not.toHaveTextContent("이전 오류");
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
  view.rerender(audit("나", "나"));
  expect(screen.getByText("나 사용자")).toBeVisible();
  view.rerender(audit("나", "가"));
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
});

it("화면 전환이 보류돼도 세션 종료는 즉시 비밀번호 요청을 취소하고 뒤늦은 충돌을 무시한다", async () => {
  let logout!: () => void;
  let finish!: (value: Response) => void;
  const verify = async () => "세대";
  const subscribe = (invalidate: () => void) => { logout = invalidate; return () => {}; };
  const pending = new Promise<Response>(resolve => { finish = resolve; });
  const request = vi.fn().mockResolvedValueOnce(Response.json({ version: 1 })).mockReturnValueOnce(pending);
  vi.stubGlobal("fetch", request);
  const blocked = new Promise<never>(() => {});
  function Navigation() {
    const [moving, move] = useState(false);
    if (moving) throw blocked;
    return <button onClick={() => startTransition(() => move(true))}>이동</button>;
  }
  render(<Suspense fallback="대기">
    <Navigation />
    <OpsSessionBoundary scopeKey="관리" verify={verify} subscribe={subscribe}>
      <AdminPasswordSection sessionKey="세대" />
    </OpsSessionBoundary>
  </Suspense>);
  const current = await screen.findByLabelText("현재 비밀번호");
  fireEvent.change(current, { target: { value: "first" } });
  for (const label of ["새 비밀번호", "새 비밀번호 확인"]) {
    fireEvent.change(screen.getByLabelText(label), { target: { value: "second-example" } });
  }
  fireEvent.click(screen.getByRole("button", { name: "비밀번호 변경" }));
  expect(request).toHaveBeenCalledTimes(2);
  const signal = request.mock.calls[1]![1].signal;
  fireEvent.click(screen.getByText("이동"));
  expect(current).toBeInTheDocument();
  act(() => logout());
  expect(current).not.toBeInTheDocument();
  expect(signal.aborted).toBe(true);
  await act(async () => finish(new Response(null, { status: 409 })));
  expect(screen.queryByLabelText("현재 비밀번호")).toBeNull();
  expect(request).toHaveBeenCalledTimes(2);
});

for (const transition of ["다른 계정", "같은 계정 재로그인", "조회 재허용", "검색 조건 복귀"]) {
  it.each(["retry", "refresh"] as const)(`${transition} 뒤 이전 %s는 새 조회와 입력 초기화를 일으키지 않는다`, async control => {
    const read = vi.fn(async () => "결과");
    let retained!: () => void;
    function Editor({ sessionKey, enabled = true, page = 1 }: {
      sessionKey: string | null; enabled?: boolean; page?: number;
    }) {
      const query = useSettingsQuery({ sessionKey, enabled, queryKey: ["기록", page], read });
      return <SettingsBoundary sessionKey={sessionKey} state={query.state}>
        <input aria-label="초안" />
        <button onClick={() => { retained = query[control]; }}>보관</button>
        <button onClick={query[control]}>현재 조회</button>
      </SettingsBoundary>;
    }
    const view = render(<Editor sessionKey="가" />);
    fireEvent.click(await screen.findByText("보관"));
    if (transition === "조회 재허용") view.rerender(<Editor sessionKey="가" enabled={false} />);
    else if (transition === "검색 조건 복귀") view.rerender(<Editor sessionKey="가" page={2} />);
    else view.rerender(<Editor sessionKey={null} />);
    view.rerender(<Editor sessionKey={transition === "다른 계정" ? "나" : "가"} />);
    const draft = await screen.findByRole("textbox");
    fireEvent.change(draft, { target: { value: "작성 중" } });
    const count = read.mock.calls.length;
    await act(async () => retained());
    expect(screen.queryByRole("status")).toBeNull();
    expect(screen.getByRole("textbox")).toBe(draft);
    expect(draft).toHaveValue("작성 중");
    expect(read).toHaveBeenCalledTimes(count);

    fireEvent.click(screen.getByText("현재 조회"));
    if (control === "retry") expect(screen.getByRole("status")).toHaveTextContent("불러오는 중");
    else expect(screen.getByRole("textbox")).toHaveValue("작성 중");
    await waitFor(() => expect(read).toHaveBeenCalledTimes(count + 1));
    await screen.findByRole("textbox");
  });
}
