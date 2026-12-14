// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import type { OpsActionRunResponse } from "./ops-action-button.js";
import type { OpsActionRequest } from "./ops-contract.js";
import type { OpsActionHandlers, OpsScreenActionRequest } from "./ops-screen-parts.js";

type Options = {
  /** 기존 실패 이력 API가 요구하는 대상 이름. 화면과 멱등 키의 기준은 바뀌지 않는다. */
  failureTargetKind?: "failure_signature" | "failure" | "signature";
  /** 앱이 운영 API 접두어와 인증을 붙이고 오류 상태도 Response로 돌려준다. */
  request: (path: string, init: RequestInit) => Promise<Response>;
  onUnauthorized?: () => void;
  createError?: (status: number, code: string | null, requestId: string | null) => Error;
};

function encodeBody(request: OpsScreenActionRequest, failureKind: Options["failureTargetKind"]): OpsActionRequest {
  // 멱등 키와 화면 상태를 본문에 섞지 않는다. 빈 문자열과 명시적인 false도 의도에 포함된다.
  const body: OpsActionRequest = { action: request.action, target: request.target };
  if (failureKind && request.target.kind === "failure_signature" &&
    ["failure.ack", "failure.mute", "failure.unmute"].includes(request.action)) {
    body.target = { ...request.target, kind: failureKind };
  }
  if (request.params !== undefined) body.params = request.params;
  if (request.reason !== undefined) body.reason = request.reason;
  if (request.confirm_text !== undefined) body.confirm_text = request.confirm_text;
  if (request.dry_run !== undefined) body.dry_run = request.dry_run;
  return body;
}

function isResult(value: unknown): value is OpsActionRunResponse["result"] {
  return value === "accepted" || value === "unchanged" || value === "blocked" ||
    value === "unknown" || value === "rejected";
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === "object" && !Array.isArray(value);
}

const inProgress = "IDEMPOTENCY_IN_PROGRESS";

/** 운영 동작 제출과 저장된 결과 조회(§4.9). 복구와 새로 고침은 앱이 결정한다. */
export function createOpsActionAdapter({ request, onUnauthorized, createError, failureTargetKind }: Options) {
  const requestBody = (intent: OpsScreenActionRequest) => encodeBody(intent, failureTargetKind);
  const error = createError ?? (() => new Error("동작 결과를 확인하지 못했습니다."));

  async function readResponse(response: Response): Promise<OpsActionRunResponse> {
    const httpStatus = response.status;
    if (httpStatus === 401) onUnauthorized?.();
    const json: unknown = await response.json().catch(() => null);
    const body = isRecord(json) ? json : {};
    if (response.ok) {
      const data = body.data;
      if (!isRecord(data) || !isResult(data.result) ||
          (data.reason_code != null && typeof data.reason_code !== "string") ||
          (data.effect != null && !isRecord(data.effect))) {
        throw error(httpStatus, "BAD_RESPONSE", null);
      }
      return {
        result: data.result === "blocked" && data.reason_code === inProgress ? "unknown" : data.result,
        httpStatus,
        reason_code: data.reason_code ?? null,
        effect: data.effect ?? null,
      };
    }

    // 같은 키를 처리 중인 409는 result가 없거나 blocked여도 확정된 차단이 아니다.
    const code = typeof body.code === "string" ? body.code : null;
    const reason = typeof body.reason_code === "string" ? body.reason_code : null;
    if (code === inProgress || reason === inProgress) {
      return { result: "unknown", httpStatus, reason_code: inProgress };
    }
    if (isResult(body.result)) return { result: body.result, httpStatus, reason_code: code ?? reason };
    const fallback = typeof body.error === "string" ? body.error : null;
    throw error(httpStatus, code ?? fallback, typeof body.request_id === "string" ? body.request_id : null);
  }

  const run: OpsActionHandlers["run"] = async (intent) => {
    const response = await request("/actions", {
      method: "POST",
      headers: {
        accept: "application/json",
        "content-type": "application/json",
        "Idempotency-Key": intent.actionId,
      },
      body: JSON.stringify(requestBody(intent)),
      cache: "no-store",
    });
    return readResponse(response);
  };

  const checkStatus: OpsActionHandlers["checkStatus"] = async (actionId) => {
    const response = await request("/actions/" + encodeURIComponent(actionId), {
      headers: { accept: "application/json" },
      cache: "no-store",
    });
    return readResponse(response);
  };

  return { run, checkStatus, requestBody, readResponse };
}
