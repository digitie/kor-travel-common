// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { errorFactsFromBody } from "../src/human-error.js";
import { publicRequestId, readRequestId, splitRequestId, withRequestId } from "../src/request-id.js";
import { ErrorText, RequestIdNote } from "../src/request-id-note.js";
import { OpsScreenFallback } from "../src/ops-screen-parts.js";

const ID = "0199c7a2-4b1e-7d53-9c0a-6f2e8b5d1a44";
afterEach(() => vi.unstubAllGlobals());

it("본문의 번호가 먼저고 없으면 헤더에서 읽는다", () => {
  const headers = new Headers({ "X-Request-ID": "from-header" });
  expect(readRequestId({ request_id: ID }, headers)).toBe(ID);
  expect(readRequestId(JSON.stringify({ detail: { request_id: ID } }), headers)).toBe(ID);
  expect(readRequestId({ error: { request_id: ID } })).toBe(ID);
  for (const body of [{ detail: "없음" }, "<html>", "", null, [], { request_id: 7 }]) expect(readRequestId(body, headers)).toBe("from-header");
  expect(readRequestId({})).toBeNull();
  expect(errorFactsFromBody(500, JSON.stringify({ request_id: ID }), "from-header").requestId).toBe(ID);
  expect(errorFactsFromBody(500, "<html>", "from-header").requestId).toBe("from-header");
});

it("모양이 이상하거나 너무 긴 번호는 버린다", () => {
  for (const id of ["a".repeat(65), "a b", "<b>1</b>", "1\n2", "", "번호"]) {
    expect(readRequestId({ request_id: id })).toBeNull();
    expect(withRequestId("실패했습니다.", id)).toBe("실패했습니다.");
    expect(publicRequestId(500, id)).toBeNull();
  }
});

it("공개 화면은 서버 오류일 때만 번호를 보인다", () => {
  expect([400, 404, 422, 429, 0].map((status) => publicRequestId(status, ID))).toEqual([null, null, null, null, null]);
  expect([500, 503].map((status) => publicRequestId(status, ID))).toEqual([ID, ID]);
});

it("문구에 붙인 번호를 화면에서 작은 글로 나눠 그린다", () => {
  const text = withRequestId("저장하지 못했습니다.", ID);
  expect(text).toBe(`저장하지 못했습니다. (요청 번호 ${ID})`);
  expect(withRequestId(text, "other")).toBe(text);
  expect(splitRequestId(text)).toEqual({ message: "저장하지 못했습니다.", requestId: ID });
  expect(splitRequestId("그냥 문구")).toEqual({ message: "그냥 문구", requestId: null });
  const { container } = render(<><ErrorText>{text}</ErrorText><OpsScreenFallback slot="x" error={text} /><ErrorText>번호 없음</ErrorText></>);
  expect(screen.getAllByText(ID)).toHaveLength(2);
  expect(screen.getAllByRole("button", { name: "요청 번호 복사" })).toHaveLength(2);
  expect(container).not.toHaveTextContent("(요청 번호");
});

it("누르면 번호를 복사하고, 복사할 수 없으면 직접 고르라고 알린다", async () => {
  const user = userEvent.setup();
  vi.stubGlobal("isSecureContext", true);
  render(<RequestIdNote id={ID} />);
  await user.click(screen.getByRole("button", { name: "요청 번호 복사" }));
  expect(await navigator.clipboard.readText()).toBe(ID);
  expect(screen.getByRole("status")).toHaveTextContent("복사했습니다");
  vi.stubGlobal("isSecureContext", false);
  await user.click(screen.getByRole("button", { name: "요청 번호 복사" }));
  expect(screen.getByRole("status")).toHaveTextContent("복사하지 못했습니다");
});

it("복사 결과를 읽어 주는 자리는 오류 안내 밖, 같은 창 안에 있다", async () => {
  const user = userEvent.setup();
  vi.stubGlobal("isSecureContext", false);
  for (const [place, view] of [["body", <p role="alert"><RequestIdNote id={ID} /></p>], ["dialog", <dialog open><p role="alert"><RequestIdNote id={ID} /></p></dialog>]] as const) {
    const { unmount } = render(view);
    const alert = screen.getByRole("alert"), status = screen.getByRole("status");
    // 누르기 전부터 빈 자리가 있어야 바뀐 글을 읽는다.
    expect(status).toBeEmptyDOMElement();
    expect(alert).not.toContainElement(status);
    expect(status.parentElement!.localName).toBe(place);
    await user.click(screen.getByRole("button", { name: "요청 번호 복사" }));
    expect(status).toHaveTextContent("복사하지 못했습니다. 번호를 골라 복사하세요.");
    // 보이는 글은 오류 안내에 있지만 한 번만 읽는다.
    expect(alert.querySelector("[aria-hidden=true]:not(svg)")).toHaveTextContent("복사하지 못했습니다");
    unmount();
    expect(screen.queryByRole("status")).toBeNull();
  }
});
