// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// `useOpsLive` — OpsLiveClient(프로토콜 상태 기계)를 React 수명에 묶는 얇은 hook(설계 §5.9).
// 사용 흐름: REST 스냅샷을 읽고 그 `meta.live_cursor`를 구독 `since`로 넘긴다. `onReset`을 받으면
// 스냅샷을 다시 읽고 세 번째 인자 `resume(새 live_cursor)`를 부른다. 구독은 이름·topic·filter로 비교하며
// `since`만 바뀐 경우는 다시 구독하지 않는다(재개 위치는 클라이언트가 이어서 관리한다).
"use client";

import * as React from "react";
import type { LiveEvent, LivePollData } from "./ops-contract.gen.js";
import { OpsLiveClient, type OpsLiveResume, type OpsLiveSubscription } from "./ops-live-client.js";
import type { OpsLiveState } from "./ops-status.js";

export type UseOpsLiveOptions = {
  /** `wss://<API origin>{ops}/live` — 앱 API origin에 직접 붙는다(§5.1). */
  url: string;
  /** BFF·API에서 1회용 ticket을 받는다(`issueOpsTicket` 서버 쪽). 연결마다 부른다. */
  getTicket: () => Promise<string>;
  subs: readonly OpsLiveSubscription[];
  onEvent: (name: string, event: LiveEvent) => void;
  onReset: (name: string, reason: string, resume: OpsLiveResume) => void;
  /** polling 대체(`GET {ops}/live/events?subs=<인자>`). */
  poll?: (subsParam: string) => Promise<LivePollData>;
  enabled?: boolean;
};

export type UseOpsLiveResult = {
  state: OpsLiveState;
  /** 마지막 갱신 시각(ms, 최대 1초 단위로 갱신). */
  lastEventAt: number | null;
  resubscribe: (name: string, since: string) => void;
};

const ACTIVITY_THROTTLE_MS = 1000;

export function useOpsLive(options: UseOpsLiveOptions): UseOpsLiveResult {
  const { url, subs, enabled = true } = options;
  const hasPoll = options.poll !== undefined;
  const [state, setState] = React.useState<OpsLiveState>("idle");
  const [lastEventAt, setLastEventAt] = React.useState<number | null>(null);
  const clientRef = React.useRef<OpsLiveClient | null>(null);

  const getTicket = React.useEffectEvent(() => options.getTicket());
  const onEvent = React.useEffectEvent((name: string, event: LiveEvent) => options.onEvent(name, event));
  const onReset = React.useEffectEvent((name: string, reason: string, resume: OpsLiveResume) => options.onReset(name, reason, resume));
  const poll = React.useEffectEvent((param: string) => {
    if (!options.poll) return Promise.reject(new Error("poll 없음"));
    return options.poll(param);
  });
  const readSubs = React.useEffectEvent(() => subs);

  React.useEffect(() => {
    if (!enabled) return;
    let emittedAt = Number.NEGATIVE_INFINITY;
    const client = new OpsLiveClient({
      url,
      subs: readSubs(),
      getTicket: () => getTicket(),
      onEvent: (name, event) => onEvent(name, event),
      onReset: (name, reason, resume) => onReset(name, reason, resume),
      onStateChange: setState,
      onActivity: (at) => {
        if (at - emittedAt < ACTIVITY_THROTTLE_MS) return;
        emittedAt = at;
        setLastEventAt(at);
      },
      poll: hasPoll ? (param) => poll(param) : undefined,
    });
    clientRef.current = client;
    client.start();
    return () => {
      client.stop();
      if (clientRef.current === client) clientRef.current = null;
    };
  }, [url, enabled, hasPoll]);

  const subsKey = JSON.stringify(subs.map((sub) => [sub.name, sub.topic, sub.filter ?? null]));
  React.useEffect(() => {
    clientRef.current?.setSubs(readSubs());
  }, [subsKey]);

  const resubscribe = React.useCallback((name: string, since: string) => {
    clientRef.current?.resubscribe(name, since);
  }, []);

  return { state, lastEventAt, resubscribe };
}
