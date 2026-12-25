// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import * as React from "react";

/**
 * 조회 기준이 바뀌면 기존 결과를 즉시 숨긴다. 같은 기준의 재시도도 이전 요청을 취소한다.
 * `keep`이면 `refresh`로 다시 읽다가 실패해도 앞의 결과를 남기고 `stale`로 알린다.
 * `settled`는 요청이 답이든 실패든 끝날 때마다 바뀐다. 끝난 뒤에 이어서 물을 때 쓴다.
 */
export function useOpsQuery<T>(key: string | readonly (string | number | boolean | null)[], read: (signal: AbortSignal) => Promise<T>,
  { enabled = true, delayMs = 0, keep = false }: { enabled?: boolean; delayMs?: number; keep?: boolean } = {}) {
  const [attempt, retry] = React.useReducer(n => n + 1, 0);
  const identity = JSON.stringify(key);
  const request = React.useMemo(() => ({ identity, attempt, enabled }), [identity, attempt, enabled]);
  const [state, set] = React.useState<{ request: typeof request; data?: T; error?: unknown; failed: boolean; stale?: boolean }>();
  const enqueue = React.useRef<() => void>(() => undefined);
  const refresh = React.useCallback(() => enqueue.current(), []);
  const load = React.useEffectEvent(read);
  React.useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    let running = true;
    let again = false;
    enqueue.current = () => {
      if (running) again = true;
      else void run();
    };
    async function run() {
      running = true;
      try {
        const data = await load(controller.signal);
        if (!controller.signal.aborted) set({ request, data, failed: false });
      } catch (error) {
        again = false;
        if (!controller.signal.aborted) set((last) => keep && last?.request === request && !last.failed ? { ...last, stale: true } : { request, error, failed: true });
      } finally {
        running = false;
        if (again && !controller.signal.aborted) {
          again = false;
          void run();
        }
      }
    }
    const timer = setTimeout(() => void run(), delayMs);
    return () => { enqueue.current = () => undefined; clearTimeout(timer); controller.abort(); };
  }, [request, enabled, delayMs, keep]);
  const current = state?.request === request ? state : undefined;
  return { data: current?.data, error: current?.error, failed: current?.failed ?? false, stale: current?.stale ?? false, loading: enabled && !current, settled: current as unknown, retry, refresh };
}
