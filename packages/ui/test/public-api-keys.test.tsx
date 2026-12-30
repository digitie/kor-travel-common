// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 키와 이름은 모두 지어낸 값이다.
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import {
  chartScale, expiryFromChoice, expiryText, keyState, lastUsedText, limitText, parseLimit, parseSites, placeText, usageByDay, usageByRoute,
} from "../src/public-api-key-model";
import { ExternalKeysScreen, type ExternalKey, type ExternalKeysScreenProps } from "../src/public-api-keys";

const NOW = Date.parse("2026-12-23T18:00:00+09:00");
const RAW = ["Example", "Only", "NotARealKey", "x7Qa2f"].join("");
const key = (part: Partial<ExternalKey> = {}): ExternalKey => ({
  id: "k1", label: "일정 앱", key_hint: "9kPm3L", status: "active", scopes: ["public:read"], created_at: "2026-11-01T00:00:00+09:00", created_by: "admin",
  expires_at: null, revoked_at: null, revoked_by: null, per_minute: 60, per_day: 10_000, sites: [], last_used_at: "2026-12-23T17:48:00+09:00",
  today_requests: 1200, today_limited: 0, ...part,
});
const browser = key({ id: "k2", label: "여행 지도", key_hint: "x7Qa2f", sites: ["https://map.example"], per_minute: 300, per_day: 20_000 });
const legacy = key({ id: "k3", label: null, key_hint: "bR81cd", sites: null, per_minute: null, per_day: null });
const revoked = key({ id: "k4", label: "옛 앱", key_hint: "e2Yh6s", status: "revoked" });

const calls = {
  onIssue: vi.fn<ExternalKeysScreenProps["onIssue"]>(), onChange: vi.fn<ExternalKeysScreenProps["onChange"]>(),
  onRevoke: vi.fn<ExternalKeysScreenProps["onRevoke"]>(), onRefresh: vi.fn<ExternalKeysScreenProps["onRefresh"]>(), loadUsage: vi.fn<ExternalKeysScreenProps["loadUsage"]>(),
};
beforeEach(() => {
  calls.onIssue.mockResolvedValue({ api_key: RAW, item: browser });
  calls.onChange.mockResolvedValue(undefined);
  calls.onRevoke.mockResolvedValue(undefined);
  calls.loadUsage.mockResolvedValue([
    { day: "2026-12-23", operation: "/v1/places", requests: 1000, limited: 7 },
    { day: "2026-12-22", operation: "/v1/places/{id}", requests: 3000, limited: 0 },
    { day: "2026-11-01", operation: "/v1/old", requests: 5, limited: 0 },
  ]);
});
afterEach(() => { cleanup(); vi.resetAllMocks(); });

const show = (part: Partial<ExternalKeysScreenProps> = {}) => render(<ExternalKeysScreen keys={[key(), browser, legacy, revoked]} now={NOW} {...calls} {...part} />);
const table = () => within(screen.getByRole("table", { name: "외부에 발급한 키" }));
const type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
const press = (name: string) => fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name }));

it("시각과 상태를 한국 시각으로 센다", () => {
  const at = (expires_at: string) => key({ expires_at });
  expect(keyState(at("2026-12-30T23:59:59+09:00"), NOW)).toBe("active");
  expect(keyState(at("2026-12-29T23:59:59+09:00"), NOW)).toBe("soon");
  expect(expiryText(at("2026-12-29T23:59:59+09:00"), NOW)).toBe("2026년 12월 29일 (6일 남음)");
  expect(expiryText(at("2026-12-23T23:59:59+09:00"), NOW)).toContain("(오늘)");
  expect(keyState(at("2026-12-23T17:59:59+09:00"), NOW)).toBe("expired");
  expect(keyState(revoked, NOW)).toBe("revoked");
  expect(lastUsedText(key(), NOW)).toBe("12분 전");
  expect(lastUsedText(key({ last_used_at: "2026-10-02T01:00:00+09:00" }), NOW)).toBe("10월 2일");
  expect(lastUsedText(key({ last_used_at: null }), NOW)).toBe("기록 없음");
  expect([key(), browser, legacy].map((item) => placeText(item, ["server", "browser"]))).toEqual(["헤더", "브라우저 · map.example", "헤더 (예전 키)"]);
  expect([limitText(browser), limitText(legacy)]).toEqual(["1분 300회, 하루 20,000회", "한도 없음"]);
});

it("한도, 사이트, 만료 칸을 읽는다", () => {
  expect(["20,000", " 5 ", "", "0", "-1", "1.5", "많이", "99999999999"].map(parseLimit)).toEqual([20_000, 5, null, undefined, undefined, undefined, undefined, undefined]);
  expect(parseSites("https://B.example/, http://localhost:3000\nhttps://b.example")).toEqual(["http://localhost:3000", "https://b.example"]);
  for (const wrong of ["map.example", "https://*.example", "https://a.example/map", "https://a@b.example", "ftp://a.example"]) expect(parseSites(wrong)).toBeUndefined();
  expect(expiryFromChoice("90d", "", null, NOW)).toBe("2027-03-23T23:59:59+09:00");
  expect(expiryFromChoice("1y", "", null, NOW)).toBe("2027-12-23T23:59:59+09:00");
  expect(expiryFromChoice("date", "2026-12-23", null, NOW)).toBe("2026-12-23T23:59:59+09:00");
  expect(expiryFromChoice("date", "2026-12-22", null, NOW)).toBeUndefined();
  expect(expiryFromChoice("date", "", null, NOW)).toBeUndefined();
  expect(expiryFromChoice("none", "", "x", NOW)).toBeNull();
});

it("사용량을 30일로 채우고 오래된 날은 뺀다", async () => {
  const rows = await calls.loadUsage("k1", new AbortController().signal);
  const days = usageByDay(rows, NOW);
  expect([days.length, days[0]?.day, days.at(-1)]).toEqual([30, "2026-11-24", { day: "2026-12-23", requests: 1000, limited: 7 }]);
  expect(usageByRoute(rows, "2026-11-24").map((row) => row.operation)).toEqual(["/v1/places/{id}", "/v1/places"]);
  expect(chartScale(days, 5000).limit).toBe(5000);
  expect(chartScale(days, 1_000_000).limit).toBeNull();
  for (const peak of [0, 1, 3, 9, 12, 480, 9999, 1_234_567]) {
    const { ticks, top } = chartScale([{ day: "d", requests: peak, limited: 0 }], null);
    expect(top).toBeGreaterThan(Math.max(peak, ticks[2] ?? 0));
    expect(ticks.every(Number.isInteger)).toBe(true);
  }
});

it("목록에 상태와 오늘 사용량을 보이고, 끝난 키는 바꾸거나 폐기할 수 없다", () => {
  show({ keys: [key({ today_requests: 10_000, today_limited: 214 }), legacy, revoked] });
  const rows = table().getAllByRole("row").slice(1);
  expect(rows[0]?.textContent).toContain("10,000 / 10,000회");
  expect(rows[0]?.textContent).toContain("한도를 넘어 214회 막음");
  expect(rows[1]?.textContent).toContain("이름 없음");
  expect(rows[1]?.textContent).toContain("한도 없음");
  expect(rows[2]?.textContent).toContain("폐기됨");
  expect(within(rows[2]!).getAllByRole("button").map((button) => button.textContent)).toEqual(["사용량"]);
});

it("볼 수만 있으면 발급, 바꾸기, 폐기가 없다", () => {
  show({ canEdit: false });
  expect(screen.queryByRole("button", { name: /발급|바꾸기|폐기/ })).toBeNull();
});

it.each([true, false])("권한 회수 후 발급 원문이 다시 열리지 않는다 (지연 응답 %s)", async (pending) => {
  let finish!: () => void;
  if (pending) calls.onIssue.mockImplementationOnce(() => new Promise((resolve) => {
    finish = () => resolve({ api_key: RAW, item: browser });
  }));
  const view = (canEdit: boolean) => <ExternalKeysScreen keys={[browser]} now={NOW} canEdit={canEdit} {...calls} />;
  const { rerender } = render(view(true));
  const issue = () => {
    fireEvent.click(screen.getByRole("button", { name: "키 발급" }));
    type("이름", "새 앱");
    press("발급");
  };
  issue();
  await waitFor(() => expect(calls.onIssue).toHaveBeenCalledTimes(1));
  if (!pending) expect(await screen.findByText(RAW)).toBeTruthy();
  rerender(view(false));
  expect(screen.queryByRole("dialog")).toBeNull();
  rerender(view(true));
  if (pending) await act(async () => { finish(); });
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(screen.queryByText(RAW)).toBeNull();
  issue();
  expect(await screen.findByText(RAW)).toBeTruthy();
  expect(calls.onIssue).toHaveBeenCalledTimes(2);
});

it("서버 키를 기본 한도로 발급하고 원문은 닫으면 사라진다", async () => {
  show();
  fireEvent.click(screen.getByRole("button", { name: "키 발급" }));
  expect((screen.getByRole("button", { name: "발급" }) as HTMLButtonElement).disabled).toBe(true);
  type("이름", "  새 앱 ");
  press("발급");
  expect((await screen.findByText(RAW)).tagName).toBe("CODE");
  expect(calls.onIssue).toHaveBeenCalledWith({ label: "새 앱", scopes: ["public:read"], sites: [], per_minute: 60, per_day: 10_000, expires_at: "2027-12-23T23:59:59+09:00" });
  // 스크린리더가 원문을 저절로 읽지 않는다.
  for (const live of screen.getAllByRole("status")) expect(live.textContent).not.toContain(RAW);
  fireEvent.click(within(screen.getByRole("dialog")).getAllByRole("button", { name: "닫기" })[0]!);
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(document.body.innerHTML).not.toContain(RAW);
});

it("브라우저 키는 사이트가 있어야 발급하고 한도가 바뀐다", async () => {
  show();
  fireEvent.click(screen.getByRole("button", { name: "키 발급" }));
  type("이름", "지도");
  fireEvent.click(screen.getByRole("radio", { name: /브라우저 지도/ }));
  expect((screen.getByLabelText("하루 한도(회)") as HTMLInputElement).value).toBe("20,000");
  const submit = screen.getByRole("button", { name: "발급" }) as HTMLButtonElement;
  expect(submit.disabled).toBe(true);
  type("쓸 수 있는 사이트", "https://map.example/path");
  expect(submit.disabled).toBe(true);
  expect(screen.getByText(/주소의 앞부분만/)).toBeTruthy();
  type("쓸 수 있는 사이트", "https://map.example/");
  type("하루 한도(회)", "");
  fireEvent.click(submit);
  await waitFor(() => expect(calls.onIssue).toHaveBeenCalledWith(expect.objectContaining({ sites: ["https://map.example"], per_minute: 300, per_day: null })));
});

function expectServerFields() {
  const field = screen.getByLabelText("쓸 수 있는 사이트") as HTMLInputElement;
  expect(field.disabled).toBe(true);
  expect(field.value).toBe("해당 없음");
}

it("서버 전용 화면도 사용처를 표시하고 브라우저 선택과 사이트 전송을 막는다", async () => {
  show({ places: ["server"] });
  fireEvent.click(screen.getByRole("button", { name: "키 발급" }));
  const option = screen.getByRole("radio", { name: "브라우저 지도" }) as HTMLInputElement;
  expect(option.disabled).toBe(true);
  expect(document.getElementById(option.getAttribute("aria-describedby")!)?.textContent).toMatch(/헤더 전용/);
  expect(option.title).toContain("헤더만");
  fireEvent.click(option);
  expect((screen.getByRole("radio", { name: "서버나 앱" }) as HTMLInputElement).checked).toBe(true);
  expectServerFields();
  type("이름", "서버");
  press("발급");
  await waitFor(() => expect(calls.onIssue).toHaveBeenCalledWith(expect.objectContaining({ sites: [], per_minute: 60 })));
});

it("브라우저에서 서버로 바꾸면 사이트를 제외하고 서버 한도로 발급한다", async () => {
  show();
  fireEvent.click(screen.getByRole("button", { name: "키 발급" }));
  expectServerFields();
  type("이름", "서버");
  fireEvent.click(screen.getByRole("radio", { name: "브라우저 지도" }));
  type("쓸 수 있는 사이트", "https://map.example");
  fireEvent.click(screen.getByRole("radio", { name: "서버나 앱" }));
  expectServerFields();
  press("발급");
  await waitFor(() => expect(calls.onIssue).toHaveBeenCalledWith(expect.objectContaining({ sites: [], per_day: 10_000 })));
});

it("허용 범위가 발급 도중 좁아지면 이전 사이트와 브라우저 한도를 버린다", async () => {
  const { rerender } = show();
  fireEvent.click(screen.getByRole("button", { name: "키 발급" }));
  type("이름", "지도");
  fireEvent.click(screen.getByRole("radio", { name: "브라우저 지도" }));
  type("쓸 수 있는 사이트", "https://map.example");
  rerender(<ExternalKeysScreen keys={[key()]} places={["server"]} now={NOW} {...calls} />);
  expectServerFields();
  press("발급");
  await waitFor(() => expect(calls.onIssue).toHaveBeenCalledWith(expect.objectContaining({ sites: [], per_minute: 60, per_day: 10_000 })));
});

it("서버 전용 화면은 응답에 사이트가 섞여도 사용처를 늘리거나 편집 요청에 넣지 않는다", async () => {
  show({ places: ["server"], keys: [browser] });
  expect(document.body.textContent).not.toContain("map.example");
  fireEvent.click(table().getByRole("button", { name: "여행 지도 키 바꾸기" }));
  expectServerFields();
  type("하루 한도(회)", "30,000");
  press("저장");
  await waitFor(() => expect(calls.onChange).toHaveBeenCalledWith("k2", { per_day: 30_000 }));
});

it.each([[["server"], "헤더 (예전 키)"], [undefined, "헤더 (예전 키)"]] as const)("받는 방법이 %s인 앱의 예전 키를 “%s”로 적는다", async (places, text) => {
  show({ keys: [legacy], places });
  expect(table().getByText(text, { exact: false })).toBeTruthy();
  fireEvent.click(table().getByRole("button", { name: /키 바꾸기$/ }));
  expect(within(screen.getByRole("dialog")).getByText(text)).toBeTruthy();
  press("취소");
  fireEvent.click(table().getByRole("button", { name: /키 사용량$/ }));
  expect(await screen.findByText(text, { exact: false })).toBeTruthy();
});

it("발급에 실패하면 원문이 든 예외를 보이지 않고 창을 남긴다", async () => {
  calls.onIssue.mockRejectedValue(new Error(RAW));
  show();
  fireEvent.click(screen.getByRole("button", { name: "키 발급" }));
  type("이름", "앱");
  press("발급");
  expect((await screen.findByRole("alert")).textContent).toContain("발급하지 못했습니다");
  expect(document.body.innerHTML).not.toContain(RAW);
});

it("바꾸기는 바뀐 항목만 보내고 값, 권한, 쓰는 곳은 바꾸지 않는다", async () => {
  show();
  fireEvent.click(table().getByRole("button", { name: "여행 지도 키 바꾸기" }));
  const save = screen.getByRole("button", { name: "저장" }) as HTMLButtonElement;
  expect(save.disabled).toBe(true);
  expect(screen.queryByRole("radio")).toBeNull();
  type("하루 한도(회)", "30,000");
  fireEvent.click(save);
  await waitFor(() => expect(calls.onChange).toHaveBeenCalledWith("k2", { per_day: 30_000 }));
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(screen.getByRole("status").textContent).toContain("몇 초 안에 적용됩니다");
});

it("허용한 사이트를 바꾸고, 비우면 저장하지 못한다", async () => {
  show();
  fireEvent.click(table().getByRole("button", { name: "여행 지도 키 바꾸기" }));
  type("쓸 수 있는 사이트", "");
  type("하루 한도(회)", "1");
  expect((screen.getByRole("button", { name: "저장" }) as HTMLButtonElement).disabled).toBe(true);
  type("하루 한도(회)", "20,000");
  type("쓸 수 있는 사이트", "https://map.example, https://new.example");
  press("저장");
  await waitFor(() => expect(calls.onChange).toHaveBeenCalledWith("k2", { sites: ["https://map.example", "https://new.example"] }));
});

it("예전 키에도 한도와 만료일을 넣고, 오늘 쓴 만큼보다 낮으면 알린다", async () => {
  show();
  fireEvent.click(table().getByRole("button", { name: "이름 없음 키 바꾸기" }));
  expectServerFields();
  type("하루 한도(회)", "1,000");
  expect(within(screen.getByRole("dialog")).getByRole("status").textContent).toContain("오늘 이미 1,200회");
  type("만료", "date");
  expect((screen.getByRole("button", { name: "저장" }) as HTMLButtonElement).disabled).toBe(true);
  type("만료일", "2027-01-31");
  // 만료일은 만료 바로 다음이다. 화면과 키보드의 순서가 같다.
  const order = [...screen.getByRole("dialog").querySelectorAll("select:enabled, input:enabled")].map((field) => (field as HTMLInputElement).labels?.[0]?.textContent);
  expect(order).toEqual(["만료", "만료일", "1분 한도(회)", "하루 한도(회)"]);
  press("저장");
  await waitFor(() => expect(calls.onChange).toHaveBeenCalledWith("k3", { per_day: 1000, expires_at: "2027-01-31T23:59:59+09:00" }));
});

it("폐기는 확인한 뒤에만 하고, 실패하면 다시 할 수 있다", async () => {
  calls.onRevoke.mockRejectedValueOnce(new Error("x"));
  show();
  fireEvent.click(table().getByRole("button", { name: "일정 앱 키 폐기" }));
  const dialog = within(screen.getByRole("alertdialog"));
  expect(calls.onRevoke).not.toHaveBeenCalled();
  fireEvent.click(dialog.getByRole("button", { name: "폐기" }));
  expect((await dialog.findByRole("alert")).textContent).toContain("폐기하지 못했습니다");
  fireEvent.click(dialog.getByRole("button", { name: "폐기" }));
  await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
  await waitFor(() => expect(document.activeElement?.textContent).toContain("폐기했습니다"));
});

it("만료된 키는 바꿀 수 없지만 폐기할 수 있다", async () => {
  show({ keys: [key({ status: "expired", expires_at: "2026-12-01T23:59:59+09:00" })] });
  expect(table().queryByRole("button", { name: "일정 앱 키 바꾸기" })).toBeNull();
  fireEvent.click(table().getByRole("button", { name: "일정 앱 키 폐기" }));
  const dialog = within(screen.getByRole("alertdialog"));
  expect(dialog.getByText(/이미 만료되어/).textContent).not.toContain("몇 초 안에");
  fireEvent.click(dialog.getByRole("button", { name: "폐기" }));
  await waitFor(() => expect(calls.onRevoke).toHaveBeenCalledWith("k1"));
});

it("목록을 다시 읽지 못해도 요청의 결과는 그대로 알린다", async () => {
  calls.onRefresh.mockRejectedValueOnce(new Error("x")).mockImplementationOnce(() => { throw new Error("x"); });
  show();
  fireEvent.click(table().getByRole("button", { name: "여행 지도 키 바꾸기" }));
  type("하루 한도(회)", "30,000");
  press("저장");
  await waitFor(() => expect(screen.getByRole("status").textContent).toContain("키를 바꿨습니다"));
  expect(screen.queryByRole("alert")).toBeNull();
  fireEvent.click(table().getByRole("button", { name: "일정 앱 키 폐기" }));
  fireEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "폐기" }));
  await waitFor(() => expect(screen.getByRole("status").textContent).toContain("폐기했습니다"));
  // 응답을 받지 못했어도 서버에서는 바뀌었을 수 있다.
  calls.onIssue.mockRejectedValue(new Error("x"));
  fireEvent.click(screen.getByRole("button", { name: "키 발급" }));
  expect(screen.getByText(/우리 앱끼리 쓰는 키는 한도를 비우고 만료를 ‘없음’으로/)).toBeTruthy();
  type("이름", "앱");
  press("발급");
  await screen.findByRole("alert");
  expect(calls.onRefresh).toHaveBeenCalledTimes(3);
});

it("사용량은 막은 호출을 글자와 무늬로 구분하고 같은 숫자를 표로도 준다", async () => {
  const { container } = show();
  fireEvent.click(table().getByRole("button", { name: "일정 앱 키 사용량" }));
  expect(await screen.findByText("한도를 넘어 막은 호출(빗금)")).toBeTruthy();
  expect(calls.loadUsage).toHaveBeenCalledWith("k1", expect.anything());
  const today = container.querySelector('[data-day="2026-12-23"]');
  expect((today?.firstElementChild as HTMLElement).style.backgroundImage).toContain("repeating-linear-gradient");
  expect(container.querySelector('[data-slot="external-key-chart"]')?.getAttribute("aria-hidden")).toBe("true");
  const days = within(screen.getByRole("table", { name: "날짜별 호출 수", hidden: true })).getAllByRole("row", { hidden: true });
  expect(days).toHaveLength(31);
  expect(days[1]?.textContent).toBe("오늘1,0007");
  expect(within(screen.getByRole("table", { name: "경로별 호출 수" })).getAllByRole("row")).toHaveLength(3);
  fireEvent.click(screen.getByRole("button", { name: "목록으로" }));
  expect(table()).toBeTruthy();
});

it("사용량과 목록을 읽지 못하면 다시 시도하게 한다", async () => {
  calls.loadUsage.mockRejectedValueOnce(new Error("x"));
  const onRetry = vi.fn();
  const { rerender } = show({ usageKeyId: "k1", onUsageKeyChange: vi.fn() });
  expect((await screen.findAllByRole("button", { name: "다시 시도" })).length).toBe(2);
  rerender(<ExternalKeysScreen keys={undefined} error="목록을 읽지 못했습니다." onRetry={onRetry} now={NOW} {...calls} />);
  fireEvent.click(screen.getByRole("button", { name: "다시 시도" }));
  expect(onRetry).toHaveBeenCalled();
});

it("이 화면이 여는 창마다 앱이 준 class를 더한다", async () => {
  show({ dialogClassName: "app-dialog" });
  fireEvent.click(screen.getByRole("button", { name: "키 발급" }));
  expect(screen.getByRole("dialog")).toHaveClass("app-dialog", "max-w-lg");
  type("이름", "여행 지도");
  press("발급");
  await screen.findByRole("heading", { name: "키를 발급했습니다" });
  expect(screen.getByRole("dialog")).toHaveClass("app-dialog", "max-w-lg");
  fireEvent.click(within(screen.getByRole("dialog")).getAllByRole("button", { name: "닫기" })[0]!);
  fireEvent.click(table().getByRole("button", { name: "일정 앱 키 바꾸기" }));
  expect(screen.getByRole("dialog")).toHaveClass("app-dialog", "max-w-lg");
  press("취소");
  fireEvent.click(table().getByRole("button", { name: "일정 앱 키 폐기" }));
  expect(screen.getByRole("alertdialog")).toHaveClass("app-dialog");
});
