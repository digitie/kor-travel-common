// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, renderHook, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AddressRefreshPanel, useAddressRefresh } from "../src/address-refresh.js";

const fixture = {
  total: 1200, due: 2, failed: 1, configured: true, auto_enabled: true,
  in_progress: true, manual_cycle: false, refresh_months: 6, last_resolved_at: "2026-01-31T18:30:00Z",
  items: [{
    target_key: "sample", name: "서울시청", stale: true, status: "error", provider: "kakao",
    error_code: "kakao_failed", address: { full: "마지막 정상 주소" },
    resolved_at: "2026-01-31T18:30:00Z", next_refresh_at: "2026-07-31T18:30:00Z",
  }],
};
const runId = "914ea02d-0e4a-4c6a-bc26-275a62bf636e";
const receipt = { runId, status: "QUEUED", replayed: false };
const runHref = (id: string) => "/runs/" + id;
const queued = () => Response.json(receipt, { status: 202 });
const launch = () => screen.getByRole("button", { name: "전체 주소 수동 갱신" });
const reload = () => screen.getByRole("button", { name: "상태 새로고침" });

function mockEndpoint() {
  const fetcher = vi.fn<typeof fetch>().mockImplementation(async () => Response.json(fixture));
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

it("설정이 없거나 조회를 검증하지 못하면 차단하고 정상 응답 후 복구한다", async () => {
  const fetcher = mockEndpoint()
    .mockResolvedValueOnce(Response.json({ ...fixture, configured: "false" }))
    .mockResolvedValueOnce(Response.json({ ...fixture, configured: false, items: [] }));
  render(<AddressRefreshPanel runHref={runHref} />);
  expect(launch()).toBeDisabled();
  expect(await screen.findByRole("alert")).toHaveTextContent("주소 갱신 상태를 읽지 못했습니다.");
  fireEvent.click(reload());
  await screen.findByText("VWorld 또는 Kakao 서버 키를 설정해야 실행할 수 있습니다.");
  expect(launch()).toBeDisabled();
  expect(screen.getByText("아직 확인한 위치가 없습니다.")).toBeVisible();
  fireEvent.click(reload());
  await waitFor(() => expect(launch()).toBeEnabled());
  expect(fetcher).toHaveBeenCalledTimes(3);
  expect(screen.queryByRole("alert")).toBeNull();
});

it("네 열의 가로 스크롤 영역에서 실패한 주소와 한국 시각을 보존한다", async () => {
  mockEndpoint();
  render(<AddressRefreshPanel runHref={runHref} />);
  const panel = screen.getByRole("region", { name: "주소 갱신" });
  const region = await within(panel).findByRole("region", { name: "최근 주소 확인 결과" });
  region.focus();
  expect(region).toHaveFocus();
  expect(within(region).getAllByRole("columnheader")).toHaveLength(4);
  const cells = within(region).getAllByRole("cell");
  expect(cells[1]).toHaveTextContent("마지막 정상 주소");
  expect(cells[2]).toHaveTextContent("재확인 필요");
  expect(cells[2]).toHaveTextContent("kakao_failed");
  expect(cells[3]).toHaveTextContent("2026. 2. 1. 오전 3:30:00");
  expect(cells[3]).toHaveTextContent("2026. 8. 1. 오전 3:30:00");
  expect(screen.getByText(/^최근 정상 확인:/)).toHaveTextContent("배치 진행 또는 재개 대기");
});

it("시간 초과·충돌·모호한 성공 뒤 같은 UUID로 확인하고 확정 후에만 새 요청을 만든다", async () => {
  const fetcher = mockEndpoint();
  vi.stubGlobal("AbortSignal", {});
  const { result } = renderHook(useAddressRefresh);
  await waitFor(() => expect(result.current.summary).not.toBeNull());
  fetcher.mockRejectedValueOnce(new DOMException("private", "TimeoutError"))
    .mockResolvedValueOnce(Response.json({ detail: "private" }, { status: 409 }))
    .mockResolvedValueOnce(Response.json({ detail: "private" }, { status: 502 }))
    .mockResolvedValueOnce(Response.json(receipt))
    .mockResolvedValueOnce(Response.json({ ...receipt, status: "UNKNOWN" }, { status: 202 }))
    .mockResolvedValueOnce(Response.json({ ...receipt, status: "NOT_STARTED" }, { status: 202 }))
    .mockResolvedValueOnce(Response.json({ ...receipt, runId: "../private" }, { status: 202 }))
    .mockResolvedValueOnce(Response.json({ ...receipt, replayed: "false" }, { status: 202 }))
    .mockResolvedValueOnce(queued());
  for (let attempt = 0; attempt < 8; attempt++) {
    await act(result.current.launch);
    expect(result.current.launchError).toBeTruthy();
    expect(result.current.launchError).not.toContain("private");
    expect(result.current.runId).toBeUndefined();
    expect(result.current.busy).toBe(false);
  }
  await act(result.current.launch);
  expect(result.current.notice).toContain("Daemon이 중지되어 있으면 대기합니다");
  expect(result.current.runId).toBe(runId);

  fetcher.mockResolvedValueOnce(queued());
  await act(result.current.launch);
  const requests = fetcher.mock.calls.filter(([, init]) => init?.method === "POST");
  expect(requests).toHaveLength(10);
  const keys = requests.map(([url, init]) => {
    expect(url).toBe("/api/address-refresh");
    const body = JSON.parse(String(init?.body));
    expect(body).toEqual({ requestId: expect.stringMatching(/^[\da-f-]{36}$/) });
    return body.requestId;
  });
  expect(new Set(keys.slice(0, -1)).size).toBe(1);
  expect(keys.at(-1)).not.toBe(keys[0]);
});

it("늦은 조회가 실패 안내를 지우지 않고 재조회한 취소와 완료를 구분한다", async () => {
  const fetcher = mockEndpoint();
  render(<AddressRefreshPanel runHref={runHref} />);
  await waitFor(() => expect(launch()).toBeEnabled());
  let finish!: (value: Response) => void;
  fetcher.mockReturnValueOnce(new Promise(resolve => { finish = resolve; }));
  fireEvent.click(reload());
  for (const [status, text] of [
    ["FAILURE", "기존 요청의 실행이 실패했습니다."],
    ["CANCELED", "기존 요청의 실행이 취소됐습니다."],
    ["SUCCESS", "이 요청의 실행이 정상 완료되었습니다."],
    ["STARTED", "기존 요청의 실행을 확인했습니다."],
  ] as const) {
    fetcher.mockResolvedValueOnce(Response.json({ runId, status, replayed: true }, { status: 202 }));
    fireEvent.click(launch());
    await screen.findByText(text, { exact: false });
    if (status === "FAILURE") {
      finish(Response.json({ ...fixture, total: 2 }));
      await waitFor(() => expect(screen.getByText("전체", { selector: "li" })).toHaveTextContent(/^전체 2개$/));
      expect(screen.getByRole("alert")).toHaveTextContent("실패했습니다.");
    }
    expect(screen.queryByText(/^실행을 예약했습니다/)).toBeNull();
    expect(screen.getByRole("link", { name: "실행 기록 보기 ↗" })).toHaveAttribute("href", runHref(runId));
    expect(launch()).toBeEnabled();
  }
  expect(screen.queryByRole("alert")).toBeNull();
});

it("조회 교체와 화면 이탈은 낡은 응답을 무시하며 연속 제출은 한 번만 전송한다", async () => {
  const fetcher = mockEndpoint();
  let old!: (value: Response) => void;
  fetcher.mockReturnValueOnce(new Promise(resolve => { old = resolve; }));
  const { result, unmount } = renderHook(useAddressRefresh);
  await act(result.current.reload);
  expect(fetcher.mock.calls[0]?.[1]?.signal?.aborted).toBe(true);
  await act(async () => old(Response.json({ ...fixture, configured: false })));
  expect(result.current.summary?.configured).toBe(true);
  let finish!: (value: Response) => void;
  fetcher.mockReturnValueOnce(new Promise(resolve => { finish = resolve; }));
  let pending!: Promise<void>;
  act(() => {
    pending = result.current.launch();
    void result.current.launch();
  });
  expect(result.current.busy).toBe(true);
  expect(fetcher).toHaveBeenCalledTimes(3);
  const signal = fetcher.mock.calls[2]?.[1]?.signal;
  unmount();
  expect(signal?.aborted).toBe(true);
  finish(queued());
  await pending;
  expect(fetcher).toHaveBeenCalledTimes(3);
});

it.each([401, 403])("조작이 %s로 거부되면 이전 조회와 늦은 응답을 폐기한다", async status => {
  const fetcher = mockEndpoint();
  render(<AddressRefreshPanel runHref={runHref} />);
  await waitFor(() => expect(launch()).toBeEnabled());
  let finish!: (value: Response) => void;
  fetcher.mockReturnValueOnce(new Promise(resolve => { finish = resolve; }));
  fireEvent.click(reload());
  fetcher.mockResolvedValueOnce(Response.json({}, { status }));
  fireEvent.click(launch());
  await screen.findByRole("alert");
  await act(async () => finish(Response.json(fixture)));
  expect(screen.queryByText("서울시청")).toBeNull();
  expect(launch()).toBeDisabled();
});


it.each([401, 403])("상태 조회가 %s로 거부되면 진행 중인 예약 응답을 무시한다", async status => {
  const fetcher = mockEndpoint();
  const { result } = renderHook(useAddressRefresh);
  await waitFor(() => expect(result.current.summary?.configured).toBe(true));
  let finish!: (value: Response) => void;
  fetcher.mockReturnValueOnce(new Promise(resolve => { finish = resolve; }));
  let pending!: Promise<void>;
  act(() => { pending = result.current.launch(); });
  expect(result.current.busy).toBe(true);
  const signal = fetcher.mock.calls.at(-1)?.[1]?.signal;
  fetcher.mockResolvedValueOnce(Response.json({}, { status }));
  await act(result.current.reload);
  expect(signal?.aborted).toBe(true);
  await act(async () => {
    finish(queued());
    await pending;
  });
  expect(result.current.busy).toBe(false);
  expect(result.current.summary).toBeNull();
  expect(result.current.runId).toBeUndefined();
  expect(result.current.notice).toBe("");
  expect(result.current.loadError).toBeTruthy();
  expect(fetcher).toHaveBeenCalledTimes(3);
  await act(result.current.reload);
  expect(result.current.summary?.configured).toBe(true);
  expect(result.current.loadError).toBe("");
  expect(result.current.launchError).toBe("");
});
