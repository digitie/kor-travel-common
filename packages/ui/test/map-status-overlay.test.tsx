// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { useState, type ReactNode } from "react";
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, expectTypeOf, it, vi } from "vitest";
import {
  MAP_STATUS_ERROR_CODES, MapStatusOverlay, createMapStatusFallback, isMapStatusErrorCode, isRetryableMapStatusCode,
  mapStatusFallback, type MapStatusErrorCode,
} from "../src/map-engine.js";

// vworld-map-web 1.1.0(maplibre-vworld-react PR #35)의 공개 타입을 그대로 옮겼다. common은 엔진에 의존하지 않으므로
// 이 사본과의 대입 가능성으로 `errorFallback={mapStatusFallback}`이 타입 검사를 통과함을 고정한다.
type VWorldMapErrorCode = "missing-api-key" | "webgl-unsupported" | "map-init-error" | "style-load-failed" | "load-timeout";
interface VWorldMapErrorState {
  code: VWorldMapErrorCode;
  error?: unknown;
  retryable: boolean;
  retry: () => void;
}
type ErrorFallbackProp = ReactNode | ((state: VWorldMapErrorState) => ReactNode);
type LoadingSkeletonProp = ReactNode;
const LIBRARY_CODES: readonly VWorldMapErrorCode[] = [
  "missing-api-key", "webgl-unsupported", "map-init-error", "style-load-failed", "load-timeout",
];
const libraryRetryable = (code: VWorldMapErrorCode) =>
  code === "map-init-error" || code === "style-load-failed" || code === "load-timeout";

const SECRET_KEY = "AAAA1111-BBBB-2222-CCCC-3333DDDD4444";
const SECRET_URL = `https://api.vworld.kr/req/wmts/1.0.0/${SECRET_KEY}/Base/7/109/49.png`;

function libraryState(code: VWorldMapErrorCode, retry = vi.fn()): VWorldMapErrorState {
  return { code, error: new Error(`fetch failed ${SECRET_URL} <img src=x onerror=alert(1)>`), retryable: libraryRetryable(code), retry };
}

describe("엔진 errorFallback 계약", () => {
  it("엔진 render prop·loadingSkeleton 자리에 그대로 넘어간다", () => {
    const errorFallback: ErrorFallbackProp = mapStatusFallback;
    const custom: ErrorFallbackProp = createMapStatusFallback({ copy: { default: { title: "x" } } });
    const skeleton: LoadingSkeletonProp = <MapStatusOverlay state="loading" />;
    expect([errorFallback, custom, skeleton]).toHaveLength(3);
    expectTypeOf(mapStatusFallback).toBeCallableWith(libraryState("load-timeout"));
    expectTypeOf<VWorldMapErrorCode>().toEqualTypeOf<MapStatusErrorCode>();
  });

  it("코드 목록과 재시도 판정이 엔진과 같다", () => {
    expect(MAP_STATUS_ERROR_CODES).toEqual(LIBRARY_CODES);
    for (const code of LIBRARY_CODES) expect(isRetryableMapStatusCode(code)).toBe(libraryRetryable(code));
    expect(isRetryableMapStatusCode("future-code")).toBe(false);
    expect(isMapStatusErrorCode("load-timeout")).toBe(true);
    expect(isMapStatusErrorCode("toString")).toBe(false);
    expect(isMapStatusErrorCode(1)).toBe(false);
  });
});

describe("지도 표시 불가 오버레이", () => {
  it("로딩은 status로 알리고 회전 표시는 보조기술에서 숨긴다", () => {
    const { container } = render(<MapStatusOverlay state="loading" />);
    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("지도를 불러오는 중…");
    expect(status).toHaveAttribute("aria-live", "polite");
    const root = container.querySelector("[data-slot='map-status-overlay']");
    expect(root).toHaveAttribute("data-state", "loading");
    expect(root).toHaveAttribute("aria-busy", "true");
    expect(container.querySelector("[data-slot='map-status-spinner']")).toHaveAttribute("aria-hidden", "true");
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it.each(["map-init-error", "style-load-failed", "load-timeout"] as const)(
    "다시 시도할 수 있는 실패(%s)는 alert와 다시 시도 버튼을 보이고 누르면 retry를 부른다", async code => {
      const retry = vi.fn();
      const { container } = render(<>{mapStatusFallback(libraryState(code, retry))}</>);
      expect(screen.getByRole("alert")).toHaveTextContent(/지도/);
      expect(container.querySelector("[data-slot='map-status-overlay']")).toHaveAttribute("data-code", code);
      await userEvent.click(screen.getByRole("button", { name: "다시 시도" }));
      expect(retry).toHaveBeenCalledOnce();
    },
  );

  it("WebGL 미지원은 하드웨어 가속을 안내하고 다시 시도를 내지 않는다", () => {
    render(<>{mapStatusFallback(libraryState("webgl-unsupported"))}</>);
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("이 브라우저에서는 지도를 표시할 수 없습니다");
    expect(alert).toHaveTextContent("하드웨어 가속");
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("키 없음은 관리자 문의를 안내하고 키 값을 보이지 않는다", () => {
    const { container } = render(<>{mapStatusFallback(libraryState("missing-api-key"))}</>);
    expect(screen.getByRole("alert")).toHaveTextContent("지도 키가 설정되지 않았습니다");
    expect(screen.getByRole("alert")).toHaveTextContent("관리자에게 문의");
    expect(screen.queryByRole("button")).toBeNull();
    expect(container.innerHTML).not.toContain(SECRET_KEY);
  });

  it("모르는 코드는 일반 안내로 보이고 코드 문자열을 그리지 않는다", () => {
    const retry = vi.fn();
    const code = "<script>alert(1)</script>";
    const { container, rerender } = render(<>{mapStatusFallback({ code, retryable: true, retry })}</>);
    expect(screen.getByRole("alert")).toHaveTextContent("지도를 표시할 수 없습니다");
    expect(container.querySelector("[data-slot='map-status-overlay']")).toHaveAttribute("data-code", "unknown");
    expect(container.innerHTML).not.toContain("script");
    expect(screen.getByRole("button", { name: "다시 시도" })).toBeInTheDocument();
    // 엔진 retryable이 없으면 모르는 코드에 버튼을 내지 않는다.
    rerender(<MapStatusOverlay state="error" code="future-code" retry={retry} />);
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByRole("alert")).toHaveTextContent("새로고침");
  });

  it.each(["missing-api-key", "webgl-unsupported"] as const)("%s에는 retryable이 참이어도 버튼을 내지 않는다", code => {
    render(<>{mapStatusFallback({ code, retryable: true, retry: vi.fn() })}</>);
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("retry가 없거나 retryable이 거짓이면 버튼 없이 새로고침을 안내한다", () => {
    const { rerender } = render(<MapStatusOverlay state="error" code="load-timeout" />);
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByRole("alert")).toHaveTextContent("새로고침");
    rerender(<MapStatusOverlay state="error" code="load-timeout" retry={() => undefined} retryable={false} />);
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("원본 오류 메시지·URL·키는 DOM 어디에도 남지 않는다", () => {
    for (const code of [...LIBRARY_CODES, "future-code"]) {
      const { container, unmount } = render(<>{mapStatusFallback({ ...libraryState("map-init-error"), code })}</>);
      const html = container.innerHTML;
      for (const leak of [SECRET_KEY, "vworld.kr", "fetch failed", "onerror", "https:"]) expect(html).not.toContain(leak);
      expect(screen.getByRole("alert").textContent).not.toMatch(/https?:|<|>/);
      unmount();
    }
  });

  it("문구를 코드별로 바꾸고 기록 콜백은 표시 뒤 한 번만 원본 오류를 받는다", () => {
    const onFailure = vi.fn();
    const fallback = createMapStatusFallback({
      copy: { "load-timeout": { title: "지도 지연", hint: "잠시 후", retryLabel: "지도 다시 불러오기" }, default: { title: "알 수 없음" } },
      className: "app-map-status",
      onFailure,
    });
    const state = libraryState("load-timeout");
    const { container, rerender } = render(<>{fallback(state)}</>);
    expect(screen.getByRole("alert")).toHaveTextContent("지도 지연잠시 후");
    expect(screen.getByRole("button", { name: "지도 다시 불러오기" })).toBeInTheDocument();
    expect(container.querySelector(".app-map-status")).toHaveAttribute("data-slot", "map-status-overlay");
    rerender(<>{fallback(state)}</>);
    expect(onFailure).toHaveBeenCalledOnce();
    expect(onFailure).toHaveBeenCalledWith({ code: "load-timeout", error: state.error });
    rerender(<>{fallback({ code: "future-code", retryable: false })}</>);
    expect(screen.getByRole("alert")).toHaveTextContent("알 수 없음");
    expect(onFailure).toHaveBeenCalledTimes(2);
  });
});

describe("다시 시도 초점", () => {
  // 엔진처럼 다시 시도하면 실패 판을 지우고 로딩 판을 보인 뒤 결과에 따라 지도 또는 다시 실패를 보인다.
  function FakeMap({ outcome }: { outcome: "fail" | "load" }) {
    const [phase, setPhase] = useState<"failed" | "loading" | "loaded">("failed");
    const retry = () => setPhase("loading");
    return <div role="region" aria-label="지도" tabIndex={-1} style={{ position: "relative" }}>
      {phase === "failed" ? mapStatusFallback({ code: "style-load-failed", retryable: true, retry }) : null}
      {phase === "loading" ? <>
        <MapStatusOverlay state="loading" />
        <button type="button" onClick={() => setPhase(outcome === "fail" ? "failed" : "loaded")}>끝내기</button>
      </> : null}
      {phase === "loaded" ? <canvas /> : null}
    </div>;
  }

  it("버튼이 사라지면 로딩 판이 초점을 받고, 다시 실패하면 새 다시 시도 버튼이 받는다", async () => {
    render(<FakeMap outcome="fail" />);
    await userEvent.click(screen.getByRole("button", { name: "다시 시도" }));
    expect(screen.getByRole("status")).toHaveFocus();
    act(() => { screen.getByRole("button", { name: "끝내기" }).click(); });
    expect(screen.getByRole("button", { name: "다시 시도" })).toHaveFocus();
  });

  it("로딩 중에 다른 곳으로 옮긴 초점은 빼앗지 않는다", async () => {
    render(<><input aria-label="검색" /><FakeMap outcome="fail" /></>);
    await userEvent.click(screen.getByRole("button", { name: "다시 시도" }));
    const search = screen.getByRole("textbox", { name: "검색" });
    act(() => { search.focus(); });
    act(() => { screen.getByRole("button", { name: "끝내기" }).click(); });
    expect(search).toHaveFocus();
  });

  it("로딩 판이 초점을 가진 채 사라지면 초점 가능한 지도 영역으로 넘긴다", async () => {
    render(<FakeMap outcome="load" />);
    await userEvent.click(screen.getByRole("button", { name: "다시 시도" }));
    const status = screen.getByRole("status");
    expect(status).toHaveFocus();
    const finish = screen.getByRole("button", { name: "끝내기" });
    act(() => { finish.dispatchEvent(new MouseEvent("click", { bubbles: true })); });
    expect(screen.getByRole("region", { name: "지도" })).toHaveFocus();
  });

  it("버튼을 누르지 않은 표시는 초점을 가져가지 않는다", () => {
    render(<><input aria-label="검색" autoFocus /><MapStatusOverlay state="loading" /></>);
    expect(screen.getByRole("textbox", { name: "검색" })).toHaveFocus();
  });
});
