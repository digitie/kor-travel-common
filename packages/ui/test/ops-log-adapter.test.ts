// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, it, vi } from "vitest";
import { createOpsLogAdapter } from "../src/ops-log-adapter";
const id = "8f3a91c2-36bc-40ad-818f-2cd003be5a69";
const at = "2026-12-13T15:00:00.006Z";
const signal = new AbortController().signal;
const query = { source: "all", page_size: 9, minutes: 60 } as const;
const meta = { request_id: id, duration_ms: 3 };
const row = {
  log_id: "r",
  at,
  source: "system",
  level: "INFO",
  message: "조회",
  actor: "operator",
  detail: { sql: "private" },
  raw: "hidden",
} as const;
const list = async () => ({ data: { items: [row] }, meta });
const event = { at, app: "demo", kind: "request", ref: id, summary: "요청" } as const;
const trace = async () => ({ data: { request_id: id, items: [event] }, meta });
it("기본 열만 허용하고 취소 신호를 전달한다", async () => {
  const loadLogs = vi.fn(list);
  const api = createOpsLogAdapter({ loadLogs, loadTimeline: trace });
  const response = await api.loadLogs(query, signal);
  expect(loadLogs).toHaveBeenCalledWith(query, signal);
  expect(JSON.stringify(response)).not.toMatch(/private|operator|hidden/);
  expect((await api.loadTimeline(id, signal)).data.items).toEqual([event]);
});
it("최초 커서 요구는 선택이며 같은 커서 순환은 거부한다", async () => {
  const strict = createOpsLogAdapter({ loadLogs: list, loadTimeline: trace }, { requireFirstCursor: true });
  await expect(strict.loadLogs(query, signal)).rejects.toThrow();
  const api = createOpsLogAdapter({
    loadLogs: async () => ({ data: { items: [] }, meta: { ...meta, page: { page_size: 9, next_cursor: "same" } } }),
    loadTimeline: trace,
  });
  await expect(api.loadLogs({ ...query, cursor: "same" }, signal)).rejects.toThrow();
});
it("잘못된 요청 ID와 조회 대상이 다른 이벤트를 거부한다", async () => {
  const loadTimeline = vi.fn(async () => ({ data: { request_id: id, items: [{ ...event, ref: "other" }] }, meta }));
  const api = createOpsLogAdapter({ loadLogs: list, loadTimeline });
  await expect(api.loadTimeline("..", signal)).rejects.toThrow();
  expect(loadTimeline).not.toHaveBeenCalled();
  await expect(api.loadTimeline(id, signal)).rejects.toThrow();
});
it("취소를 무시하고 도착한 응답을 폐기한다", async () => {
  const controller = new AbortController();
  const api = createOpsLogAdapter({ loadLogs: list, loadTimeline: trace });
  const response = api.loadLogs(query, controller.signal);
  controller.abort();
  await expect(response).rejects.toMatchObject({ name: "AbortError" });
});
it("시차를 누락해 KST로 표시할 수 없는 시각을 거부한다", async () => {
  const loadLogs = async () => ({ data: { items: [{ ...row, at: "2026-12-14T00:00:00" }] }, meta });
  const api = createOpsLogAdapter({ loadLogs, loadTimeline: trace });
  await expect(api.loadLogs(query, signal)).rejects.toThrow();
});
