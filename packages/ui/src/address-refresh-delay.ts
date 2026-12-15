// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-weather@e88ec2b3a8c6af4dd3398814941268229d19d0ef packages/kor-travel-weather-admin/frontend/e2e/fixtures/native-delay-proxy.mjs (GPL-3.0-or-later)
// Derived-From: fixtures/native-delay-proxy.mjs
// Modified: 2026-12-15 — 지정한 예약 한 건만 지연하고 재시도와 비교할 실행 ID를 남긴다.

// 시험 서버 생성과 listen은 앱이 맡는다. UI 패키지의 타입에 Node 전역 선언을 추가하지 않는다.
type RequestStream = AsyncIterable<Uint8Array> & { method?: string; url?: string };
interface Reply {
  destroyed: boolean;
  writeHead(status: number, headers: Record<string, string>): void;
  end(body: string): void;
}

/** BFF의 10초 제한 후에도 첫 요청을 끝까지 전달한다. 운영 주소를 입력받지 않는다. */
export function createAddressRefreshDelayHandler() {
  let state = { armed: false, pending: false, completed: 0, requestId: "", runId: "" };
  return async (request: RequestStream, response: Reply) => {
    const reply = (status: number, body = "{}") => {
      if (response.destroyed) return;
      response.writeHead(status, { "content-type": "application/json" });
      response.end(body);
    };
    if (request.method === "GET" && request.url === "/state") return reply(200, JSON.stringify(state));
    if (request.method !== "POST") return reply(405);
    if (request.url !== "/arm" && request.url !== "/graphql") return reply(404);

    let delayed: typeof state | undefined;
    try {
      const decoder = new TextDecoder();
      let body = "";
      for await (const chunk of request) body += decoder.decode(chunk, { stream: true });
      body += decoder.decode();
      const payload = JSON.parse(body);
      if (request.url === "/arm") {
        const { requestId } = payload;
        if (typeof requestId !== "string" || !/^[0-9a-f-]{36}$/.test(requestId)) return reply(400);
        state = { armed: true, pending: false, completed: 0, requestId, runId: "" };
        return reply(200);
      }
      // 다음 시험에서 다시 준비해도 이전 지연 응답이 새 상태를 변경하지 않는다.
      const attempt = state;
      const pause = attempt.armed && payload.variables?.requestId === attempt.requestId &&
        payload.query?.includes("mutation LaunchAddressRefresh");
      if (pause) {
        delayed = attempt;
        attempt.pending = true;
        attempt.armed = false;
        await new Promise(resolve => setTimeout(resolve, 12_000));
      }
      const upstream = await fetch("http://127.0.0.1:24102/graphql", {
        method: "POST", headers: { "content-type": "application/json" }, body,
        redirect: "error", signal: AbortSignal.timeout(30_000),
      });
      // 오류 본문은 JSON으로 해석하지 않고 원래 상태 코드와 함께 전달한다.
      if (!upstream.ok) return reply(upstream.status, await upstream.text());
      const result = await upstream.text();
      if (pause) {
        const { data, errors } = JSON.parse(result);
        const launch = data?.launchRun;
        if (!errors && launch?.__typename === "IdempotentLaunchRunSuccess" && launch.run?.runId) {
          attempt.runId = launch.run.runId;
          attempt.completed++;
        }
      }
      reply(upstream.status, result);
    } catch {
      reply(502);
    } finally {
      if (delayed) delayed.pending = false;
    }
  };
}
