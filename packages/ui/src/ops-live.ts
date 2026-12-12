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
  | { transport?: "websocket"; url: string; getTicket: () => Promise<string> }
  | { transport: "polling"; url?: undefined; getTicket?: undefined; poll: (subsParam: string) => Promise<OpsLivePollData> }
) & {
  subs: readonly OpsLiveSubscription[];
  onEvent: (name: string, event: OpsLiveEvent) => void;
  onReset: (name: string, reason: string, resume: OpsLiveResume) => void;
  /** polling 대체(`GET {ops}/live/events?subs=<인자>`). */
  poll?: (subsParam: string) => Promise<OpsLivePollData>;
  enabled?: boolean;
};

export type UseOpsLiveResult = {
  state: OpsLiveState;
  /** 마지막 갱신 시각(ms, 최대 1초 단위로 갱신). */
  lastEventAt: number | null;
  resubscribe: (name: string, since: string, ledgerId?: string | null) => void;
};

const ACTIVITY_THROTTLE_MS = 1000;

export function useOpsLive(options: UseOpsLiveOptions): UseOpsLiveResult {
  const { url, subs, enabled = true, transport = "websocket" } = options;
  const hasPoll = options.poll !== undefined;
  const hasTicket = options.getTicket !== undefined;
  const [state, setState] = React.useState<OpsLiveState>("idle");
  const [lastEventAt, setLastEventAt] = React.useState<number | null>(null);
  const clientRef = React.useRef<OpsLiveClient | null>(null);

  const getTicket = React.useEffectEvent(() => {
    if (!options.getTicket) return Promise.reject(new Error("getTicket 없음"));
    return options.getTicket();
  });
  const onEvent = React.useEffectEvent((name: string, event: OpsLiveEvent) => options.onEvent(name, event));
  const onReset = React.useEffectEvent((name: string, reason: string, resume: OpsLiveResume) => options.onReset(name, reason, resume));
  const poll = React.useEffectEvent((param: string) => {
    if (!options.poll) return Promise.reject(new Error("poll 없음"));
    return options.poll(param);
  });
  const readSubs = React.useEffectEvent(() => subs);

  React.useEffect(() => {
    if (!enabled) return;
    let emittedAt = Number.NEGATIVE_INFINITY;
    const common: OpsLiveClientCommonOptions = {
      subs: readSubs(),
      onEvent: (name, event) => onEvent(name, event),
      onReset: (name, reason, resume) => onReset(name, reason, resume),
      onStateChange: setState,
      onActivity: (at) => {
        if (at - emittedAt < ACTIVITY_THROTTLE_MS) return;
        emittedAt = at;
        setLastEventAt(at);
      },
      poll: hasPoll ? (param: string) => poll(param) : undefined,
    };
    const client = transport === "polling"
      ? new OpsLiveClient({ ...common, transport: "polling", poll: (param) => poll(param) })
      : new OpsLiveClient({ ...common, transport: "websocket", url: url ?? "", getTicket: () => getTicket() });
    clientRef.current = client;
    client.start();
    return () => {
      client.stop();
      if (clientRef.current === client) clientRef.current = null;
    };
  }, [url, enabled, hasPoll, hasTicket, transport]);

  const subsKey = JSON.stringify(subs.map((sub) => [sub.name, sub.topic, sub.filter ?? null, sub.durable ?? null, Boolean(sub.since)]));
  React.useEffect(() => {
    clientRef.current?.setSubs(readSubs());
  }, [subsKey]);

  const resubscribe = React.useCallback((name: string, since: string, ledgerId?: string | null) => {
    clientRef.current?.resubscribe(name, since, ledgerId);
  }, []);

  return { state, lastEventAt, resubscribe };
}
