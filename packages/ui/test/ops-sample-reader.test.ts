// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-map@d9ab353f228cb193eb636380b06662a03349454d packages/kor-travel-map-admin/frontend/src/app/ops/logs/console.test.ts (GPL-3.0-or-later)
// Derived-From: Map 로그 콘솔의 표본 병합, 검색, 접근 거절 및 페이지 이동 시험
// Modified: 2026-12-14 — 원천별 조회와 커서 검증을 분리하고 접근 거절, 만료, 동시 조회 회귀 시험을 추가했다.
import { afterEach, expect, it, vi } from "vitest";
import type { OpsLogRecord } from "../src/ops-contract";
import { createOpsSampleLogReader } from "../src/ops-sample-reader";

const query = { source: "all", minutes: 60, page_size: 1 } as const;
const signal = new AbortController().signal;
const at = "2026-12-14T10:00:00+09:00";
type Read = Parameters<typeof createOpsSampleLogReader>[0];

function row(source: OpsLogRecord["source"], values: Partial<OpsLogRecord> = {}): OpsLogRecord {
  return { log_id: source, at, level: "WARNING", message: "오류", source, ...values };
}

function page(...items: OpsLogRecord[]) {
  return {
    data: { items },
    meta: {
      request_id: "query", duration_ms: 1, generated_at: at,
      page: { page_size: 100, total: 500, next_cursor: "signed-server-key" },
    },
  };
}

afterEach(() => vi.restoreAllMocks());

it("원천에 수준만 전달하고 같은 표본에서 다음 쪽과 첫 쪽을 찾는다", async () => {
  const read = vi.fn<Read>(async ({ source }) => page(row(source, {
    at: source === "request" ? at : "2026-12-14T00:00:00Z",
  })));
  const load = createOpsSampleLogReader(read);
  const filter = { ...query, q: "오류", min_level: "WARNING" as const };
  const first = await load(filter, signal);
  expect(first.data.items[0]?.source).toBe("request");
  expect(first.data.first_cursor).toBe("0");
  expect(first.meta.page).toEqual({ page_size: 1, next_cursor: "1" });
  expect(first.data.counts).toBeUndefined();
  const next = await load({ ...filter, cursor: first.meta.page!.next_cursor! }, signal);
  expect(next.data.items[0]?.source).toBe("system");
  expect(await load({ ...filter, cursor: first.data.first_cursor! }, signal)).toEqual(first);
  expect(read.mock.calls.map(([params]) => params)).toEqual(
    ["system", "audit", "request"].map((source) => ({ source, min_level: "WARNING", page_size: 100 })),
  );
});

it("요청 ID는 정확히 검색하고 전화번호가 든 실행 ID와 메시지는 가린다", async () => {
  const request_id = "00000a02-1234-4123-8123-abcdefabcdef";
  const load = createOpsSampleLogReader(async () => page(
    row("system", { request_id, run_id: "010-1234-5678", message: `${request_id} 02-123-4567` }),
    row("system", { log_id: "other", request_id: "pwd=hidden", message: `pwd=${request_id}` }),
  ));
  const filter = { ...query, source: "system" as const, page_size: 10 };
  const result = await load({ ...filter, q: request_id }, signal);
  expect(result.data.items).toMatchObject([
    { request_id, run_id: null, message: `${request_id} [REDACTED:pii]` },
  ]);
  expect((await load({ ...filter, q: "hidden" }, signal)).data.items).toEqual([]);
});

it("공개 열을 가린 뒤 검색하고 실행 탭에서 시스템의 실행 기록만 보여 준다", async () => {
  const sensitive = new URLSearchParams([["token", "private418"]]).toString();
  const read = vi.fn<Read>(async ({ source }) => source === "system" ? page(
    row("system", {
      message: "https://example.test/?" + sensitive, logger: sensitive,
      event: sensitive, actor: "private418", detail: { key: "private418" },
      run_id: "run-ABC", request_id: sensitive,
    }),
    row("system", { log_id: "low", level: "DEBUG", run_id: "low" }),
    row("system", { log_id: "no-run" }),
    row("request", { log_id: "wrong", run_id: "unexpected" }),
  ) : page(row(source, { run_id: "other" })));
  const load = createOpsSampleLogReader(read, { reuseMs: 30_000 });
  const filters = { ...query, page_size: 9, min_level: "WARNING" as const };
  expect((await load({ ...filters, q: "private418" }, signal)).data.items).toEqual([]);
  const run = await load({ ...filters, source: "run" }, signal);
  expect(run.data.items.map((item) => item.run_id)).toEqual(["run-ABC"]);
  expect(JSON.stringify(run)).not.toContain("private418");
  expect(run.data.items[0]).not.toHaveProperty("actor");
  expect(run.data.items[0]).not.toHaveProperty("detail");
  expect(read).toHaveBeenCalledTimes(3);
});

it.each([401, 403])("접근 거절 %i은 전체 조회를 실패시키고 이전 표본도 폐기한다", async (status) => {
  const read = vi.fn<Read>(async ({ source }) => page(row(source)));
  const load = createOpsSampleLogReader(read, { reuseMs: 30_000 });
  await load(query, signal);
  read.mockRejectedValueOnce({ status });
  await expect(load(query, signal)).rejects.toMatchObject({ status });
  await expect(load({ ...query, cursor: "0" }, signal)).rejects.toThrow();
});

it("부분 응답, 수준 변경, 만료된 표본을 새 검색에 재사용하지 않는다", async () => {
  const now = vi.spyOn(Date, "now").mockReturnValue(0);
  const read = vi.fn<Read>(async ({ source }) => page(row(source)));
  const load = createOpsSampleLogReader(read, { reuseMs: 30_000 });
  read.mockRejectedValueOnce(new Error("offline"));
  const partial = await load(query, signal);
  expect(partial.meta.sources?.[0]).toMatchObject({ name: "system", status: "unavailable" });
  await load({ ...query, q: "검색" }, signal);
  await load({ ...query, min_level: "WARNING" }, signal);
  now.mockReturnValue(30_000);
  await load({ ...query, min_level: "WARNING", q: "검색" }, signal);
  expect(read).toHaveBeenCalledTimes(12);
});

it("다른 필터나 원천의 커서와 페이지 경계 밖의 위치를 거부한다", async () => {
  const load = createOpsSampleLogReader(async ({ source }) => page(row(source)));
  const filters = { ...query, page_size: 2 };
  await load(filters, signal);
  for (const cursor of ["", "1", "02", "4", "-2", "2.0", "signed-server-key"]) {
    await expect(load({ ...filters, cursor }, signal)).rejects.toThrow();
  }
  await expect(load({ ...filters, cursor: "0", source: "run" }, signal)).rejects.toThrow();
  await expect(load({ ...query, cursor: "0" }, signal)).rejects.toThrow();
});

it("늦게 끝난 요청이 새 표본을 덮어쓰지 않는다", async () => {
  let release!: () => void;
  const wait = new Promise<void>((resolve) => { release = resolve; });
  const load = createOpsSampleLogReader(async ({ source }) => {
    if (source === "system") await wait;
    return page(row(source));
  });
  const pending = load({ ...query, source: "system" }, signal);
  const request = { ...query, source: "request" as const };
  await load(request, signal);
  release();
  await expect(pending).rejects.toMatchObject({ name: "AbortError" });
  expect((await load({ ...request, cursor: "0" }, signal)).data.items[0]?.source).toBe("request");
});

it("취소된 원천을 부분 성공으로 표시하지 않는다", async () => {
  const controller = new AbortController();
  const load = createOpsSampleLogReader(async ({ source }) => {
    if (source === "audit") controller.abort();
    return page(row(source));
  });
  await expect(load(query, controller.signal)).rejects.toMatchObject({ name: "AbortError" });
  await expect(load({ ...query, cursor: "0" }, signal)).rejects.toThrow();
});
