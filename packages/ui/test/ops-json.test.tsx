// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { JsonModal, JsonViewer } from "../src/ops-json";

afterEach(() => vi.restoreAllMocks());

describe("JSON 보기", () => {
  it("일반 JSON은 값 규칙으로 가리고 UUID 요청 ID는 전화번호로 읽지 않는다", () => {
    const request_id = "00000a02-1234-4123-8123-abcdefabcdef";
    const phone = `${request_id} 010-1234-5678`;
    render(<JsonModal value={{ request_id, detail: { request_id: phone }, pwd: request_id }} open onOpenChange={() => {}} />);
    const text = screen.getByRole("dialog").querySelector("pre")!.textContent!;
    const masked = `${request_id} [REDACTED:pii]`;
    expect(JSON.parse(text)).toEqual({ request_id, detail: { request_id: masked }, pwd: "[REDACTED]" });
  });

  it("JsonViewer는 HTML을 해석하지 않고 텍스트로 보인다", () => {
    const { container } = render(<JsonViewer value={{ message: "<img src=x onerror=alert(1)>" }} />);
    expect(container.querySelector("img")).toBeNull();
    expect(container.textContent).toContain("<img src=x onerror=alert(1)>");
  });

  it("값이 없으면 `—`, 직렬화할 수 없으면 오류 문구", () => {
    const circular: Record<string, unknown> = {};
    circular.self = circular;
    const { container } = render(<><JsonViewer value={undefined} /><JsonViewer value={circular} /><JsonViewer value={{ n: 1n }} /></>);
    expect([...container.querySelectorAll("pre")].map((node) => node.textContent))
      .toEqual(["—", "JSON으로 표시할 수 없는 값입니다.", "JSON으로 표시할 수 없는 값입니다."]);
  });

  it("JsonViewer도 스스로 가리고, 클래스 인스턴스·toJSON 값은 출력 모양 그대로 가린다", () => {
    class Credential { password = "hunter2"; user = "ops"; }
    const withToJson = { toJSON: () => ({ api_key: "k-123", url: "https://h.test/?token=t" }) };
    const { container } = render(<JsonViewer value={{ cred: new Credential(), other: withToJson, at: new Date(Date.UTC(2026, 0, 1)) }} />);
    const text = container.textContent ?? "";
    expect(text).not.toContain("hunter2");
    expect(text).not.toContain("k-123");
    expect(text).not.toContain("token=t");
    expect(JSON.parse(text)).toEqual({
      cred: { password: "[REDACTED]", user: "ops" },
      other: { api_key: "[REDACTED]", url: "https://h.test/?token=[REDACTED]" },
      at: "2026-01-01T00:00:00.000Z",
    });
  });

  it("모달은 한 번 더 가려서 보이고 가린 JSON만 복사한다", async () => {
    const writeText = vi.fn(async () => {});
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    const value = { run_id: "r1", api_key: "plain-secret", error: "GET https://h.test/x?serviceKey=abc failed", password: null };
    render(<JsonModal value={value} open onOpenChange={() => {}} title="실행 JSON" />);
    const dialog = screen.getByRole("dialog");
    expect(dialog.textContent).not.toContain("plain-secret");
    expect(dialog.textContent).toContain('"api_key": "[REDACTED]"');
    expect(dialog.textContent).toContain("serviceKey=[REDACTED]");
    expect(dialog.textContent).toContain('"password": null');
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "JSON 복사" })); });
    expect(writeText).toHaveBeenCalledTimes(1);
    const copied = writeText.mock.calls[0]![0] as string;
    expect(copied).not.toContain("plain-secret");
    expect(copied).not.toContain("serviceKey=abc");
    expect(JSON.parse(copied)).toEqual({ run_id: "r1", api_key: "[REDACTED]", error: "GET https://h.test/x?serviceKey=[REDACTED] failed", password: null });
    expect(screen.getByRole("status").textContent).toBe("복사됨");
  });

  it("값이 바뀌면 이전 복사 성공 표시와 늦게 도착한 결과를 버린다", async () => {
    const pending = Promise.withResolvers<void>();
    const writeText = vi.fn().mockResolvedValueOnce(undefined).mockReturnValueOnce(pending.promise);
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    const modal = (value: string) => <JsonModal value={value} open onOpenChange={() => {}} />;
    const { rerender } = render(modal("첫 기록"));
    const copy = () => fireEvent.click(screen.getByRole("button", { name: "JSON 복사" }));
    await act(async () => { copy(); });
    expect(screen.getByRole("status")).toHaveTextContent("복사됨");
    rerender(modal("두 번째 기록"));
    expect(screen.getByRole("status")).toBeEmptyDOMElement();
    copy();
    rerender(modal("세 번째 기록"));
    await act(async () => { pending.resolve(); });
    expect(screen.getByRole("status")).toBeEmptyDOMElement();
    await act(async () => { copy(); });
    expect(writeText).toHaveBeenLastCalledWith(JSON.stringify("세 번째 기록"));
    expect(screen.getByRole("status")).toHaveTextContent("복사됨");
  });

  it("복사에 실패하면 인라인으로 알린다", async () => {
    Object.defineProperty(navigator, "clipboard", { value: { writeText: vi.fn(async () => { throw new Error("denied"); }) }, configurable: true });
    render(<JsonModal value={{ a: 1 }} open onOpenChange={() => {}} />);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "JSON 복사" })); });
    expect(screen.getByRole("status").textContent).toContain("복사하지 못했습니다");
  });
});
