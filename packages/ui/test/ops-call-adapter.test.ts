// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, it, vi } from "vitest";
import { createOpsCallAdapter, publicOpsCall } from "../src/ops-call-adapter";
const at = "2026-12-12T10:00:00Z";
const row = { request_log_id:"a", request_id:"same", at, method:"GET", route:"/route?key=PRIVATE",
  status:200, duration_ms:3, actor:"PRIVATE", client:"PRIVATE", url:"PRIVATE", detail:"PRIVATE" };
const query = { cursor:"ab+/=", pageSize:2, filters:{} };
const signal = new AbortController().signal;
const read = (items = [row], nextCursor = "two") => createOpsCallAdapter({
  fetchOutbound: vi.fn(), fetchInbound: async () => ({ items, nextCursor }),
}).fetchInbound!;
it("같은 요청의 서로 다른 기록은 남기고 원문과 추가 열을 버린다", async () => {
  const page = await read([row, {...row, request_log_id:"b",route:"//PRIVATE"}])(query,signal);
  expect(page.items.map(i => i.route)).toEqual(["/route","—"]);
  expect(JSON.stringify(page)).not.toContain("PRIVATE");
  expect(JSON.stringify(publicOpsCall({ ...row, call_id:"c", target:"x", started_at:at, ended_at:at }))).not.toContain("PRIVATE");
});
it("순환 커서·중복 행·잘못된 상태·취소를 거부한다", async () => {
  for (const run of [read([row,row]),read([row],query.cursor),read([{...row,status:600}])])
    await expect(run(query,signal)).rejects.toThrow();
  await expect(read()(query,AbortSignal.abort())).rejects.toThrow();
});
it("선택하지 않은 탭을 만들지 않고 잘못된 집계를 거부한다", async () => {
  const api = createOpsCallAdapter({fetchOutbound: async()=>({data:{window_from:at,window_to:at,
    targets:[{target:"a",calls:1,errors:2}]}})});
  expect(api.fetchCalls).toBeUndefined();
  await expect(api.fetchOutbound(signal)).rejects.toThrow();
});
