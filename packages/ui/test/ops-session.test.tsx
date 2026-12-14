// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { OpsSessionBoundary } from "../src/ops-session";

function deferred() {
  let resolve!: (key: string | null) => void;
  const promise = new Promise<string | null>((done) => { resolve = done; });
  return { promise, resolve };
}

const field = <input aria-label="로그 검색" />;
const input = () => screen.queryByRole("textbox");
const restored = () => new PageTransitionEvent("pageshow", { persisted: true });

afterEach(() => vi.restoreAllMocks());

describe("운영 화면의 세션 경계", () => {
  it("첫 확인 전과 계정·역할이 달라진 렌더에서 이전 자식을 노출하지 않는다", async () => {
    const first = deferred();
    const verify = vi.fn().mockReturnValueOnce(first.promise).mockResolvedValue("확인");
    const view = (scopeKey: string | null) =>
      <OpsSessionBoundary scopeKey={scopeKey} verify={verify}>{field}</OpsSessionBoundary>;
    const { rerender } = render(view("가/관리"));
    expect(input()).toBeNull();
    expect(screen.getByRole("status")).toHaveTextContent("세션과 권한");
    await act(async () => first.resolve("확인"));
    for (const scope of ["나/관리", "나/조회"]) {
      fireEvent.change(screen.getByRole("textbox"), { target: { value: "이전 검색" } });
      rerender(view(scope));
      expect(input()).toBeNull();
      expect(await screen.findByRole("textbox")).toHaveValue("");
    }
    rerender(view(null));
    expect(input()).toBeNull();
    expect(verify).toHaveBeenCalledTimes(3);
  });

  it("로그아웃은 즉시 비우고 취소를 무시하는 이전 검증의 성공도 폐기한다", async () => {
    const late = deferred();
    const verify = vi.fn().mockResolvedValueOnce("가").mockReturnValue(late.promise);
    let logout!: () => void;
    const off = vi.fn();
    const subscribe = (invalidate: () => void) => { logout = invalidate; return off; };
    const { unmount } = render(
      <OpsSessionBoundary scopeKey="관리" verify={verify} subscribe={subscribe}>{field}</OpsSessionBoundary>,
    );
    await screen.findByRole("textbox");
    fireEvent(window, new Event("focus"));
    act(() => { logout(); });
    expect(input()).toBeNull();
    expect(verify.mock.calls[1]?.[0].aborted).toBe(true);
    await act(async () => late.resolve("가"));
    expect(input()).toBeNull();
    unmount();
    expect(off).toHaveBeenCalledOnce();
    fireEvent(window, new Event("focus"));
    expect(verify).toHaveBeenCalledTimes(2);
  });

  it("숨겨진 탭은 처음부터 닫고 보일 때마다 새로 확인한다", async () => {
    const visible = vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
    const verify = vi.fn().mockResolvedValueOnce("가").mockResolvedValue(null);
    render(<OpsSessionBoundary scopeKey="관리" verify={verify}>{field}</OpsSessionBoundary>);
    expect(verify).not.toHaveBeenCalled();
    visible.mockReturnValue("visible");
    fireEvent(document, new Event("visibilitychange"));
    await screen.findByRole("textbox");
    visible.mockReturnValue("hidden");
    act(() => { document.dispatchEvent(new Event("visibilitychange")); });
    expect(input()).toBeNull();
    visible.mockReturnValue("visible");
    fireEvent(document, new Event("visibilitychange"));
    expect(await screen.findByRole("alert")).toBeVisible();
    expect(input()).toBeNull();
  });

  it("페이지 이탈 후 포커스만으로 열지 않고 캐시 복원에서도 재검증 전에는 비운다", async () => {
    const verify = vi.fn().mockResolvedValue("가");
    render(<OpsSessionBoundary scopeKey="관리" verify={verify}>{field}</OpsSessionBoundary>);
    await screen.findByRole("textbox");
    act(() => { window.dispatchEvent(new Event("pagehide")); });
    expect(input()).toBeNull();
    fireEvent(window, new Event("focus"));
    expect(verify).toHaveBeenCalledOnce();
    fireEvent(window, restored());
    await screen.findByRole("textbox");
    act(() => { window.dispatchEvent(restored()); });
    expect(input()).toBeNull();
    await screen.findByRole("textbox");
    expect(verify).toHaveBeenCalledTimes(3);
  });

  it("같은 권한이면 포커스와 입력을 유지하고 서버의 계정·역할 변경은 새로 마운트한다", async () => {
    const verify = vi.fn().mockResolvedValueOnce("가").mockResolvedValueOnce("가").mockResolvedValue("나");
    render(<OpsSessionBoundary scopeKey="관리" verify={verify}>{field}</OpsSessionBoundary>);
    const before = await screen.findByRole("textbox");
    before.focus();
    fireEvent.change(before, { target: { value: "조회" } });
    await act(async () => { window.dispatchEvent(new Event("focus")); });
    expect(before).toHaveFocus();
    expect(input()).toHaveValue("조회");
    await act(async () => { window.dispatchEvent(new Event("focus")); });
    expect(before).not.toBeInTheDocument();
    expect(input()).toHaveValue("");
  });

  it("늦은 실패가 최신 성공을 덮지 않으며 새 오류의 원문도 노출하지 않는다", async () => {
    const late = deferred();
    const verify = vi.fn().mockReturnValueOnce(late.promise).mockResolvedValueOnce("가")
      .mockRejectedValue(new Error("내부 정보"));
    render(<OpsSessionBoundary scopeKey="관리" verify={verify}>{field}</OpsSessionBoundary>);
    fireEvent(window, new Event("focus"));
    await screen.findByRole("textbox");
    await act(async () => late.resolve(null));
    expect(input()).toBeVisible();
    fireEvent(window, new Event("focus"));
    expect(await screen.findByRole("alert")).not.toHaveTextContent("내부 정보");
    expect(input()).toBeNull();
  });
});

it("한 번의 처리 중 이탈과 복원이 이어져도 이전 검색을 재사용하지 않는다", async () => {
  const verify = vi.fn().mockResolvedValue("가");
  render(<OpsSessionBoundary scopeKey="관리" verify={verify}>{field}</OpsSessionBoundary>);
  const before = await screen.findByRole("textbox");
  fireEvent.change(before, { target: { value: "이전 검색" } });
  await act(async () => {
    window.dispatchEvent(new Event("pagehide"));
    window.dispatchEvent(restored());
  });
  expect(before).not.toBeInTheDocument();
  expect(input()).toHaveValue("");
});

it("동기 검증 오류와 구독 연결 오류도 닫힌 상태로 처리한다", async () => {
  const fail = () => { throw new Error("내부 정보"); };
  const verify = vi.fn().mockResolvedValue("가");
  const { rerender } = render(<OpsSessionBoundary scopeKey="관리" verify={fail}>{field}</OpsSessionBoundary>);
  expect(await screen.findByRole("alert")).not.toHaveTextContent("내부 정보");
  rerender(<OpsSessionBoundary scopeKey="관리" verify={verify} subscribe={fail}>{field}</OpsSessionBoundary>);
  expect(await screen.findByRole("alert")).not.toHaveTextContent("내부 정보");
  expect(input()).toBeNull();
  expect(verify).not.toHaveBeenCalled();
});

it("거절 후 수동 재확인은 새 검증만 열고 그 사이 로그아웃하면 늦은 성공을 버린다", async () => {
  const late = deferred();
  const verify = vi.fn().mockResolvedValueOnce(null).mockReturnValueOnce(late.promise).mockResolvedValue("조회자");
  let invalidate!: () => void;
  const subscribe = (clear: () => void) => { invalidate = clear; return () => {}; };
  render(<OpsSessionBoundary scopeKey="관리" verify={verify} subscribe={subscribe}>{field}</OpsSessionBoundary>);
  const retry = () => screen.getByRole("button", { name: "세션 다시 확인" });
  await screen.findByRole("alert");
  fireEvent.click(retry());
  expect(input()).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
  act(() => invalidate());
  await act(async () => late.resolve("관리자"));
  expect(input()).toBeNull();
  fireEvent.click(retry());
  expect(await screen.findByRole("textbox")).toBeVisible();
  expect(verify).toHaveBeenCalledTimes(3);
});
