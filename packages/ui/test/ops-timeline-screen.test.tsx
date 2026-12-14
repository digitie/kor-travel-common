// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { OpsLogConsole } from "../src/ops-log-console";
import type { OpsLogConsoleProps } from "../src/ops-log-console-model";
import { OpsRequestTimelineScreen } from "../src/ops-request-timeline";

const id = "8f3a91c2-36bc-40ad-818f-2cd003be5a69";
const other = "01ARZ3NDEKTSV4RRFFQ69G5FAV";
const at = "2026-12-13T15:00:00.006Z";
const meta = { request_id: "read-1", duration_ms: 1, sources: [
  { name: "map", status: "ok" as const, checked_at: at },
  { name: "weather", status: "unavailable" as const, checked_at: at },
] };
const call = { app: "map", at, kind: "call" as const, ref: "call/1", summary: "주소 요청" };
const data = { request_id: id, items: [call] };
const links = {
  requestHref: (value: string) => "/requests/" + value,
  callHref: (value: string) => "/calls/" + encodeURIComponent(value),
  runHref: (value: string) => "/runs/" + value,
};
type Load = OpsLogConsoleProps["loadTimeline"];

it("유효하지 않은 경로 ID는 조회하거나 그대로 표시하지 않는다", () => {
  const load = vi.fn<Load>();
  render(<OpsRequestTimelineScreen requestId="../private" loadTimeline={load} />);
  expect(screen.getByRole("alert")).toHaveTextContent("요청 ID");
  expect(document.body).not.toHaveTextContent("private");
  expect(screen.queryByRole("button")).toBeNull();
  expect(load).not.toHaveBeenCalled();
});

it.each([
  { data: { ...data, request_id: other }, meta },
  { data: { ...data, items: [{ ...call, kind: "request" as const, ref: other }] }, meta },
  { data: { ...data, items: [{ ...call, at: "2026-12-13T15:00:00" }] }, meta },
  { data, meta: { ...meta, duration_ms: -1 } },
])("잘못된 응답을 숨기고 재시도하면 원천 상태와 링크가 복구된다 %#", async bad => {
  const load = vi.fn<Load>().mockResolvedValueOnce(bad).mockResolvedValue({ data, meta });
  render(<OpsRequestTimelineScreen requestId={id} loadTimeline={load} links={links} />);
  expect(await screen.findByRole("alert")).toHaveTextContent("불러오지 못했습니다");
  expect(screen.queryByText(call.summary)).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "다시 시도" }));
  expect(await screen.findByRole("link", { name: call.ref })).toHaveAttribute("href", "/calls/call%2F1");
  expect(screen.getByRole("note")).toHaveTextContent("불완전");
  expect(screen.getByLabelText("앱별 조회 결과")).toHaveTextContent("weather");
  expect(load).toHaveBeenCalledTimes(2);
});

it("요청 전환과 화면 종료는 조회를 취소하고 늦은 결과를 폐기한다", async () => {
  const pending = Promise.withResolvers<Awaited<ReturnType<Load>>>();
  const load = vi.fn<Load>().mockReturnValueOnce(pending.promise).mockResolvedValue({
    data: { request_id: other, items: [] }, meta,
  });
  const { rerender, unmount } = render(<OpsRequestTimelineScreen requestId={id} loadTimeline={load} />);
  await waitFor(() => expect(load).toHaveBeenCalledTimes(1));
  rerender(<OpsRequestTimelineScreen requestId={other} loadTimeline={load} />);
  expect(load.mock.calls[0]![1].aborted).toBe(true);
  await screen.findByText(other);
  await act(async () => pending.resolve({ data, meta }));
  expect(screen.queryByText(call.summary)).toBeNull();
  expect(screen.getByText(other)).toBeInTheDocument();
  unmount();
  expect(load.mock.calls[1]![1].aborted).toBe(true);
});

it("앱별 링크 판정이 거절하면 공통 경로로 대체하지 않는다", async () => {
  const load = async () => ({ data, meta });
  const { rerender } = render(<OpsRequestTimelineScreen requestId={id} loadTimeline={load}
    links={{ ...links, refHref: item => item.app === "weather" ? "/weather" : null }} />);
  await screen.findByText(call.ref);
  expect(screen.queryByRole("link")).toBeNull();
  for (const unsafe of ["javascript:alert(1)", "//other", "/\\other", "/\n/other"]) {
    rerender(<OpsRequestTimelineScreen requestId={id} loadTimeline={load} links={{ callHref: () => unsafe }} />);
    expect(screen.queryByRole("link")).toBeNull();
  }
});

it("검사기의 요청·호출·실행 ID에 같은 링크 정책을 쓰고 복사 버튼을 유지한다", async () => {
  const row = { log_id: "r1", source: "run" as const, level: "INFO" as const, at, message: "실행", request_id: id, run_id: "run-1" };
  const loadLogs = async () => ({ data: { items: [row] }, meta });
  const loadTimeline = async () => ({ data, meta });
  const { rerender } = render(<OpsLogConsole loadLogs={loadLogs} loadTimeline={loadTimeline} links={links} />);
  const panel = within(screen.getByLabelText("선택 로그"));
  fireEvent.click(await panel.findByText(call.summary));
  expect(panel.getByRole("link", { name: call.ref })).toHaveAttribute("href", "/calls/call%2F1");
  expect(panel.getByRole("link", { name: id })).toHaveAttribute("href", "/requests/" + id);
  fireEvent.click(panel.getByText("로그 상세"));
  expect(panel.getByRole("link", { name: row.run_id })).toHaveAttribute("href", "/runs/run-1");
  expect(panel.getByRole("button", { name: "실행 ID 복사" })).toBeInTheDocument();
  rerender(<OpsLogConsole loadLogs={loadLogs} loadTimeline={loadTimeline}
    links={{ requestHref: () => "javascript:bad", runHref: () => "//other" }} />);
  expect(panel.queryByRole("link")).toBeNull();
  expect(panel.getByText(row.run_id)).toBeInTheDocument();
});
