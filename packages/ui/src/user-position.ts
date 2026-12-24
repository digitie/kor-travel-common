// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-transport@29ef9582aebb54658e2968caa8b39a36d203f43f packages/kor-travel-transport-admin/frontend/lib/locate-user.ts (GPL-3.0-or-later)
// Derived-From: requestUserPosition, locatePosition
// Modified: 2026-12-25 — 지원 여부, 보안 연결, 시간 상한, 취소를 한 함수에서 다루고 결과를 값으로 돌려준다. 문구는 앱에 둔다.

/** `denied`는 다시 눌러도 풀리지 않는다. `cancelled`는 앱이 `signal`로 그만둔 것이라 안내하지 않는다. */
export type UserPositionFailure = "unsupported" | "insecure" | "denied" | "unavailable" | "timeout" | "cancelled";
export type UserPositionResult =
  | { ok: true; position: GeolocationPosition }
  | { ok: false; reason: UserPositionFailure };

export interface UserPositionOptions {
  signal?: AbortSignal;
  /** 권한 창에 답하지 않아도 이 시간이 지나면 `timeout`으로 끝낸다. 기본 30초. 늦은 답도 기다리려면 `Infinity`. */
  limitMs?: number;
}

/** 저장해 둔 대략의 위치로 빨리 답하고, 안 되면 정확한 위치로 한 번 더 찾는다. */
const ATTEMPTS: readonly PositionOptions[] = [
  { enableHighAccuracy: false, maximumAge: 60_000, timeout: 10_000 },
  { enableHighAccuracy: true, maximumAge: 300_000, timeout: 15_000 },
];
const PERMISSION_DENIED = 1;
const TIMEOUT = 3;

/** 내 위치를 한 번 묻는다. 예외를 던지지 않는다. 실패 문구와 "국내만" 같은 조건은 앱이 정한다. */
export function requestUserPosition({ signal, limitMs = 30_000 }: UserPositionOptions = {}): Promise<UserPositionResult> {
  return new Promise(resolve => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    const cancel = () => finish({ ok: false, reason: "cancelled" });
    function finish(result: UserPositionResult) {
      clearTimeout(timer);
      signal?.removeEventListener("abort", cancel);
      resolve(result);
    }
    if (signal?.aborted) return cancel();
    if (window.isSecureContext === false) return finish({ ok: false, reason: "insecure" });
    const geolocation = navigator.geolocation;
    if (!geolocation) return finish({ ok: false, reason: "unsupported" });
    signal?.addEventListener("abort", cancel, { once: true });
    let ended = false;
    if (Number.isFinite(limitMs)) timer = setTimeout(() => { ended = true; finish({ ok: false, reason: "timeout" }); }, limitMs);
    const attempt = (index: number) => {
      if (ended || signal?.aborted) return;
      const fail = (code?: number) => {
        if (code === PERMISSION_DENIED) return finish({ ok: false, reason: "denied" });
        if (index + 1 < ATTEMPTS.length) return attempt(index + 1);
        finish({ ok: false, reason: code === TIMEOUT ? "timeout" : "unavailable" });
      };
      try {
        geolocation.getCurrentPosition(position => finish({ ok: true, position }), error => fail(error?.code), ATTEMPTS[index]);
      } catch {
        fail();
      }
    };
    attempt(0);
  });
}
