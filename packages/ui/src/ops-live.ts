// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// `useOpsLive` — OpsLiveClient(프로토콜 상태 기계)를 React 수명에 묶는 얇은 hook(설계 §5.9).
// 사용 흐름: REST 스냅샷을 읽고 그 `meta.live_cursor`를 구독 `since`로 넘긴다. `onReset`을 받으면
// 스냅샷을 다시 읽고 세 번째 인자 `resume(새 live_cursor, 새 ledger_id)`를 부른다. `reason`이 `error:<code>`면
// 서버가 구독을 거절한 것이다(권한·필터 등) — 그대로 다시 부르면 같은 거절이 반복되니 원인을 보이고 멈춘다.
// 구독은 이름·topic·filter·원장 여부로 비교한다. 원장 구독은 `since`가 처음 생길 때 구독하고, 그 뒤 `since`만
// 바뀐 경우는 다시 구독하지 않는다(재개 위치는 클라이언트가 이어서 관리한다).
"use client";

import * as React from "react";
import type { OpsLiveEvent, OpsLivePollData } from "./ops-contract.gen.js";
import { OpsLiveClient, type OpsLiveClientCommonOptions, type OpsLiveResume, type OpsLiveSubscription } from "./ops-live-client.js";
import type { OpsLiveState } from "./ops-status.js";

/**
 * `websocket`(기본 — `url`·`getTicket` 필수) 또는 `polling`(WS 없이 `poll`만 — 원장 구독만 받는다).
 * `url`은 `wss://<API origin>{ops}/live`(앱 API origin에 직접, §5.1), `getTicket`은 연결마다 1회용 ticket을 받는다.
 */
export type UseOpsLiveOptions = (
  | { transport?: "websocket"; url: string; getTicket: (signal?: AbortSignal) => Promise<string> }
  | { transport: "polling"; url?: undefined; getTicket?: undefined; poll: (subsParam: string, signal?: AbortSignal) => Promise<OpsLivePollData> }
) & {
  /** 재검증된 세션 세대. 바뀌면 같은 주소·구독이어도 이전 연결과 갱신 시각을 버린다. */
  sessionKey?: string | number;
  subs: readonly OpsLiveSubscription[];
  onEvent: (name: string, event: OpsLiveEvent) => void;
  onReset: (name: string, reason: string, resume: OpsLiveResume) => void;
  /** polling 대체(`GET {ops}/live/events?subs=<인자>`). */
  poll?: (subsParam: string, signal?: AbortSignal) => Promise<OpsLivePollData>;
  enabled?: boolean;
  onDenied?: () => void;
};

export type UseOpsLiveResult = {
  state: OpsLiveState;
  /** 마지막 갱신 시각(ms, 최대 1초 단위로 갱신). */
  lastEventAt: number | null;
  resubscribe: (name: string, since: string, ledgerId?: string | null) => void;
};

const ACTIVITY_THROTTLE_MS = 1000;
const isDeniedReason = (reason: string) => /^error:(?:SCOPE_DENIED|FORBIDDEN|UNAUTHORIZED)$/.test(reason);

export function useOpsLive(options: UseOpsLiveOptions): UseOpsLiveResult {
  const { url, subs, sessionKey, enabled = true, transport = "websocket" } = options;
  const hasPoll = options.poll !== undefined;
  const hasTicket = options.getTicket !== undefined;
  const [state, setState] = React.useState<OpsLiveState>("idle");
  const [lastEventAt, setLastEventAt] = React.useState<number | null>(null);
  const clientRef = React.useRef<OpsLiveClient | null>(null);

  const denied = React.useEffectEvent(() => options.onDenied?.());
  const getTicket = React.useEffectEvent((signal: AbortSignal) => {
    if (!options.getTicket) return Promise.reject(new Error("getTicket 없음"));
    return options.getTicket(signal);
  });
  const onEvent = React.useEffectEvent((name: string, event: OpsLiveEvent) => options.onEvent(name, event));
  const onReset = React.useEffectEvent((name: string, reason: string, resume: OpsLiveResume) => options.onReset(name, reason, resume));
  const poll = React.useEffectEvent((param: string, signal: AbortSignal) => {
    if (!options.poll) return Promise.reject(new Error("poll 없음"));
    return options.poll(param, signal);
  });
  const readSubs = React.useEffectEvent(() => subs);

  React.useEffect(() => {
    setLastEventAt(null);
    if (!enabled) return;
    const controller = new AbortController();
    let emittedAt = Number.NEGATIVE_INFINITY;
    let activityTimer: ReturnType<typeof setTimeout> | undefined;
    let latest = 0;
    function publishActivity() {
      clearTimeout(activityTimer);
      activityTimer = undefined;
      emittedAt = Date.now();
      setLastEventAt(latest);
    }
    const common: OpsLiveClientCommonOptions = {
      subs: readSubs(),
      onEvent: (name, event) => onEvent(name, event),
      onReset: (name, reason, resume) => {
        onReset(name, reason, resume);
        if (isDeniedReason(reason)) denied();
      },
      onStateChange: next => {
        setState(next);
        if (next === "unauthorized") denied();
      },
      onActivity: (at) => {
        latest = at;
        const elapsed = at - emittedAt;
        if (elapsed < 0 || elapsed >= ACTIVITY_THROTTLE_MS) publishActivity();
        else activityTimer ??= setTimeout(publishActivity, ACTIVITY_THROTTLE_MS - elapsed);
      },
      poll: hasPoll ? (param: string) => poll(param, controller.signal) : undefined,
    };
    const client = transport === "polling"
      ? new OpsLiveClient({ ...common, transport: "polling", poll: (param) => poll(param, controller.signal) })
      : new OpsLiveClient({ ...common, transport: "websocket", url: url ?? "", getTicket: () => getTicket(controller.signal) });
    clientRef.current = client;
    client.start();
    return () => {
      controller.abort();
      client.stop();
      clearTimeout(activityTimer);
      if (clientRef.current === client) clientRef.current = null;
    };
  }, [url, enabled, hasPoll, hasTicket, transport, sessionKey]);

  const subsKey = JSON.stringify(subs.map((sub) => [sub.name, sub.topic, sub.filter ?? null, sub.durable ?? null, Boolean(sub.since)]));
  React.useEffect(() => {
    clientRef.current?.setSubs(readSubs());
  }, [subsKey]);

  const resubscribe = React.useCallback((name: string, since: string, ledgerId?: string | null) => {
    clientRef.current?.resubscribe(name, since, ledgerId);
  }, []);

  return { state, lastEventAt, resubscribe };
}

export type OpsLiveConnection = {
  url?: string | null;
  getTicket: (signal?: AbortSignal) => Promise<string>;
  poll: (subsParam: string, signal?: AbortSignal) => Promise<OpsLivePollData>;
};

export function opsLiveTransport({ url, getTicket, poll }: OpsLiveConnection) {
  return url ? { transport: "websocket" as const, url, getTicket, poll } : { transport: "polling" as const, poll };
}

/** 한 번에 하나만 조회한다. 조회 중 들어온 이벤트는 다음 한 번으로 모은다. */
export function createOpsRefreshQueue(read: () => Promise<void>, delayMs: number, onError: (error: unknown) => void) {
  let timer: ReturnType<typeof setTimeout> | undefined;
  let busy = false;
  let queued = false;
  let disposed = false;
  async function run() {
    timer = undefined;
    if (disposed) return;
    busy = true;
    queued = false;
    try {
      await read();
    } catch (error) {
      if (!disposed) onError(error);
    } finally {
      busy = false;
      if (queued) schedule();
    }
  }
  function schedule(immediate = false, skipBusy = false) {
    if (disposed) return;
    if (busy) {
      if (!skipBusy) queued = true;
      return;
    }
    if (immediate) {
      clearTimeout(timer);
      void run();
    } else timer ??= setTimeout(() => void run(), delayMs);
  }
  return { schedule, dispose() { disposed = true; clearTimeout(timer); } };
}

type Position = { live_cursor?: string | null; ledger_id?: string | null };
export type OpsScreenLiveOptions = Pick<UseOpsLiveOptions, "sessionKey"> & {
  topics: readonly Pick<OpsLiveSubscription, "name" | "topic" | "filter">[];
  meta?: Position | null;
  refetch: () => Promise<Position | null | undefined>;
  enabled?: boolean;
  onDenied?: () => void;
};

/** 같은 화면의 이벤트를 합산한다. 재개 요청은 발생 시점보다 새 조회의 위치만 사용한다. */
export function useOpsScreenLive(connection: OpsLiveConnection, options: OpsScreenLiveOptions) {
  const { topics, meta, enabled = true, sessionKey } = options;
  const key = JSON.stringify([sessionKey, enabled, connection.url, topics.map(t => [t.name, t.topic, t.filter])]);
  // 같은 필터로 돌아와도 중간에 구독이 바뀌었다면 이전 거절을 재사용하지 않는다.
  const generation = React.useMemo(() => Symbol(key), [key]);
  const read = React.useEffectEvent(options.refetch);
  const [failure, setFailure] = React.useState<{ generation: symbol; reason: string }>();
  const queue = React.useRef<(name?: string, resume?: OpsLiveResume) => void>(() => undefined);
  React.useEffect(() => {
    if (!enabled) return;
    let disposed = false;
    let busy = false;
    let dirty = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const pending = new Map<string, OpsLiveResume>();
    function schedule() {
      if (busy || disposed || timer !== undefined) return;
      timer = setTimeout(() => void run(), pending.size ? 0 : 1000);
    }
    async function run() {
      timer = undefined;
      if (disposed) return;
      busy = true;
      dirty = false;
      const batch = [...pending];
      try {
        const next = await read();
        if (disposed) return;
        if (next?.live_cursor && next.ledger_id) {
          for (const [name, resume] of batch) {
            if (pending.get(name) !== resume) continue;
            pending.delete(name);
            resume(next.live_cursor, next.ledger_id);
          }
          setFailure(prev => prev?.generation === generation && prev.reason.startsWith("error:SNAPSHOT_") ? undefined : prev);
        } else if (batch.length) setFailure({ generation, reason: "error:SNAPSHOT_INVALID" });
      } catch {
        if (!disposed) setFailure({ generation, reason: "error:SNAPSHOT_FAILED" });
      } finally {
        busy = false;
        if (dirty) schedule();
      }
    }
    queue.current = (name, resume) => {
      dirty = true;
      if (name && resume) {
        pending.set(name, resume);
        clearTimeout(timer);
        timer = undefined;
      }
      schedule();
    };
    return () => {
      disposed = true;
      clearTimeout(timer);
      queue.current = () => undefined;
    };
  }, [generation, enabled]);
  const live = useOpsLive({
    ...opsLiveTransport(connection), enabled, sessionKey, onDenied: options.onDenied,
    subs: topics.map(t => ({ ...t, since: meta?.live_cursor, ledgerId: meta?.ledger_id })),
    onEvent: () => queue.current(),
    onReset: (name, reason, resume) => {
      if (reason.startsWith("error:")) setFailure({ generation, reason });
      else queue.current(name, resume);
    },
  });
  const retry = React.useCallback(() => queue.current(), []);
  const rejected = failure?.generation === generation ? failure.reason : null;
  // 소켓 hello 뒤에도 화면 토픽은 거절될 수 있다.
  const state: OpsLiveState = rejected && isDeniedReason(rejected) ? "unauthorized"
    : rejected ? "offline" : live.state;
  return { retry, state, lastEventAt: live.lastEventAt, rejected };
}
