// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, it, vi } from "vitest";
import { createOpsActionAdapter } from "../src/ops-action-adapter";

const actionId = "8f3a91c2-36bc-4ac6-8cd3-3a1c9989dd02";
const intent = { actionId, action: "failure.mute", target: { kind: "failure_signature", id: "sample" } };
const pending = "IDEMPOTENCY_IN_PROGRESS";
const problem = (status: number, body: object) =>
  Response.json(body, { status, headers: { "content-type": "application/problem+json" } });

it("같은 의도로 재시도하면 헤더의 멱등 키와 허용한 본문만 같은 순서로 보낸다", async () => {
  const request = vi.fn()
    .mockRejectedValueOnce(new TypeError("연결 끊김"))
    .mockResolvedValueOnce(Response.json({ data: { result: "unchanged" } }));
  const adapter = createOpsActionAdapter({ request });
  const input = { ...intent, params: { hours: 12 }, reason: "", confirm_text: "확인", dry_run: false, extra: "제외" };
  await expect(adapter.run(input)).rejects.toThrow("연결 끊김");
  expect(request).toHaveBeenCalledTimes(1);
  await expect(adapter.run(input)).resolves.toEqual({
    result: "unchanged", httpStatus: 200, reason_code: null, effect: null,
  });
  const body = {
    action: intent.action, target: intent.target, params: { hours: 12 }, reason: "", confirm_text: "확인", dry_run: false,
  };
  expect(adapter.requestBody(intent)).toStrictEqual({ action: intent.action, target: intent.target });
  expect(request).toHaveBeenCalledTimes(2);
  expect(request.mock.calls[0]).toEqual(request.mock.calls[1]);
  expect(request).toHaveBeenCalledWith("/actions", {
    method: "POST", cache: "no-store",
    headers: { accept: "application/json", "content-type": "application/json", "Idempotency-Key": actionId },
    body: JSON.stringify(body),
  });
});

it("결과 조회는 경로 한 구간으로 인코딩하고 복구 요청을 보내지 않는다", async () => {
  const request = vi.fn().mockResolvedValue(Response.json({
    data: { result: "accepted", reason_code: "STARTED", effect: { run_id: "sample" }, extra: "제외" },
  }, { status: 202 }));
  const result = await createOpsActionAdapter({ request }).checkStatus("id/part?#");
  expect(result).toStrictEqual({ result: "accepted", httpStatus: 202, reason_code: "STARTED", effect: { run_id: "sample" } });
  expect(request).toHaveBeenCalledTimes(1);
  expect(request).toHaveBeenCalledWith("/actions/id%2Fpart%3F%23", {
    headers: { accept: "application/json" }, cache: "no-store",
  });
});

it.each([
  { code: pending },
  { code: pending, result: "blocked" },
  { reason_code: pending, result: "blocked" },
])("409 처리 중에는 차단 결과가 있어도 같은 의도를 남긴다 (%j)", async (body) => {
  const request = vi.fn(async () => problem(409, body));
  const adapter = createOpsActionAdapter({ request });
  const expected = { result: "unknown", httpStatus: 409, reason_code: pending };
  await expect(adapter.run(intent)).resolves.toEqual(expected);
  await expect(adapter.checkStatus(actionId)).resolves.toEqual(expected);
  expect(request).toHaveBeenCalledTimes(2);
});

it("성공 응답에 담긴 처리 중 차단도 미확정으로 본다", async () => {
  const adapter = createOpsActionAdapter({ request: vi.fn() });
  await expect(adapter.readResponse(Response.json({ data: { result: "blocked", reason_code: pending } })))
    .resolves.toEqual({ result: "unknown", httpStatus: 200, reason_code: pending, effect: null });
});

it.each([
  [409, "blocked", "IDEMPOTENCY_KEY_MISMATCH"],
  [403, "rejected", "FORBIDDEN"],
  [422, "rejected", "REASON_REQUIRED"],
  [404, "rejected", "RUN_NOT_FOUND"],
] as const)("확정된 %i 응답은 결과와 이유 코드를 보존한다", async (status, result, code) => {
  const adapter = createOpsActionAdapter({ request: vi.fn() });
  await expect(adapter.readResponse(problem(status, { result, code, reason_code: "OTHER", detail: "제외" })))
    .resolves.toStrictEqual({ result, httpStatus: status, reason_code: code });
});

it("401 처리와 앱의 예외 형식을 유지하고 실패를 거부 결과로 확정하지 않는다", async () => {
  const onUnauthorized = vi.fn();
  const failure = new Error("앱 오류");
  const createError = vi.fn(() => failure);
  const adapter = createOpsActionAdapter({ request: vi.fn(), onUnauthorized, createError });
  await expect(adapter.readResponse(problem(401, { code: "SESSION", request_id: "sample" }))).rejects.toBe(failure);
  expect(createError).toHaveBeenCalledWith(401, "SESSION", "sample");
  await expect(adapter.readResponse(problem(503, { error: "BFF_ERROR" }))).rejects.toBe(failure);
  expect(createError).toHaveBeenCalledWith(503, "BFF_ERROR", null);
  expect(onUnauthorized).toHaveBeenCalledTimes(1);
});

it("깨진 JSON이나 잘못된 성공 결과는 재시도 가능한 오류로 전달한다", async () => {
  const createError = vi.fn(() => new Error("형식 오류"));
  const adapter = createOpsActionAdapter({ request: vi.fn(), createError });
  for (const response of [
    new Response("broken"), Response.json({ data: {} }), Response.json({ data: { result: "pending" } }),
    Response.json({ data: { result: "accepted", effect: [] } }),
  ]) {
    await expect(adapter.readResponse(response)).rejects.toThrow("형식 오류");
    expect(createError).toHaveBeenLastCalledWith(200, "BAD_RESPONSE", null);
  }
});

it.each(["failure_signature", "failure", "signature"] as const)(
  "실패 이력은 대상 이름 %s만 번역하고 의도와 멱등 키는 유지한다",
  async kind => {
    const request = vi.fn().mockImplementation(async () => Response.json({ data: { result: "accepted" } }));
    const adapter = createOpsActionAdapter({ request, failureTargetKind: kind });
    for (const action of ["failure.ack", "failure.mute", "failure.unmute"]) {
      await adapter.run({ ...intent, action });
      const init = request.mock.lastCall?.[1];
      expect(init.headers["Idempotency-Key"]).toBe(actionId);
      expect(JSON.parse(init.body)).toEqual({ action, target: { kind, id: "sample" } });
    }
    expect(intent.target.kind).toBe("failure_signature");
    expect(adapter.requestBody({ ...intent, action: "run.cancel" }).target).toEqual(intent.target);
  },
);
