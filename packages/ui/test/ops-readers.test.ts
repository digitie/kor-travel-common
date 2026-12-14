// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, it, vi } from "vitest";
import { createOpsReaders, opsCapabilitiesKey } from "../src/ops-readers";

it("개별 호출·로컬 타임라인은 실제로 지원하는 앱에만 연결한다", async () => {
  const signal = new AbortController().signal;
  const get = vi.fn().mockResolvedValue({ data: { items: [] }, meta: { request_id: "r", duration_ms: 0 } });
  const standard = createOpsReaders(get, vi.fn());
  expect(standard.calls.fetchCalls).toBeUndefined();
  const { logs, calls } = createOpsReaders(get, vi.fn(), { localTimeline: true, outboundRecords: true });
  await logs.loadTimeline("one/two", signal);
  expect(get).toHaveBeenCalledWith("/timeline/one%2Ftwo", { local_only: true }, signal);
  await calls.fetchCalls!({ cursor: "more", pageSize: 20, filters: { target: "transport" } }, signal);
  expect(get).toHaveBeenCalledWith("/calls/outbound/records", {
    cursor: "more", page_size: 20, target: "transport",
  }, signal);
});

it("권한의 순서와 중복은 무시하고 실제 회수만 구분한다", () => {
  const source = { capabilities: ["overview", "logs"], actions: ["failure.ack"], topics: ["action"] };
  const key = opsCapabilitiesKey(source);
  expect(opsCapabilitiesKey({ ...source, capabilities: ["logs", "overview", "logs"] })).toBe(key);
  for (const field of ["capabilities", "actions", "topics"]) {
    expect(opsCapabilitiesKey({ ...source, [field]: [] })).not.toBe(key);
  }
  expect(opsCapabilitiesKey(null)).not.toBe(key);
});
