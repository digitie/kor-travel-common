// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-transport@e366a4b736af2773410500407e137e283806fee9 packages/kor-travel-transport-admin/frontend/components/ops-failure-resource.ts (GPL-3.0-or-later)
// Derived-From: useFailureResource
// Modified: 2026-12-30 — 조회·접근 정책을 주입하고 필터 전환과 재개 요청을 구분한다.
"use client";

import { useEffect, useEffectEvent, useMemo, useRef, useState } from "react";
import type { OpsEnvelope } from "./ops-contract.js";
import type { OpsLiveResume } from "./ops-live-client.js";
import { createOpsRefreshQueue, opsLiveTransport, useOpsLive, type OpsLiveConnection } from "./ops-live.js";

const TOPIC = "failure.signature";
const POLL_MS = 15_000;
const BURST_MS = 150;

export interface OpsFailureResourceOptions<T> extends OpsLiveConnection {
  /** 필터·쪽이 포함된 목록 경로나 서명이 포함된 상세 경로. 접근 거절 처리는 앱의 조회 함수가 맡는다. */
  path: string;
  read: (path: string, signal: AbortSignal) => Promise<OpsEnvelope<T>>;
  /** 상세에서만 지정한다. 목록은 모든 서명의 이벤트를 받는다. */
  signature?: string;
  liveEnabled: boolean;
  /** 현재 권한이 그대로일 때만 세션 키를 반환한다. */
  verify?: (signal: AbortSignal) => Promise<string | null>;
  onDenied: () => void;
}

type Snapshot<T> = { generation: symbol; value?: OpsEnvelope<T>; error?: string };

/** 실패의 집계 시점과 원장 순서가 다를 수 있어 이벤트 본문 대신 현재 목록·상세를 다시 읽는다. */
export function useOpsFailureResource<T>(options: OpsFailureResourceOptions<T>) {
  const { path, signature, liveEnabled, url, verify, onDenied } = options;
  const [session, setSession] = useState(0);
  // 같은 필터로 돌아와도 중간에 떠난 화면의 응답으로 구독을 시작하지 않는다.
  const generation = useMemo(() => Symbol(path), [path, signature, liveEnabled, url, session]);
  const [result, setResult] = useState<Snapshot<T>>();
  const current = result?.generation === generation ? result : undefined;
  const meta = current?.value?.meta;
  const read = useEffectEvent(options.read);
  const refresh = useRef<(resume?: OpsLiveResume | null, poll?: boolean) => void>(() => {});
  const [rejected, setRejected] = useState<string | null>(null);
  const [checking, setChecking] = useState<symbol>();
  const pending = useRef<AbortController | null>(null);

  async function reconnect() {
    if (!verify || pending.current) return;
    const request = new AbortController();
    pending.current = request;
    setChecking(generation);
    try {
      const approved = await verify(request.signal);
      if (request.signal.aborted || !approved) return;
      // 거절된 구독은 새 권한 확인과 새 REST 응답을 모두 받은 뒤에만 대체한다.
      setSession(value => value + 1);
      setRejected(null);
    } catch {
      if (!request.signal.aborted) onDenied();
    } finally {
      if (pending.current === request) {
        pending.current = null;
        setChecking(undefined);
      }
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    let reset: { resume: OpsLiveResume } | undefined;
    const queue = createOpsRefreshQueue(async () => {
      const started = reset;
      let value: OpsEnvelope<T>;
      try {
        value = await read(path, signal);
      } catch (error) {
        if (started !== reset) return;
        throw error;
      }
      // 조회 중 다시 초기화되면 성공과 오류 모두 버린다. 마지막 초기화 뒤에 시작한 조회만 재개할 수 있다.
      if (signal.aborted || started !== reset) return;
      setResult({ generation, value });
      const { live_cursor: cursor, ledger_id: ledger } = value.meta;
      if (started && cursor && ledger) {
        reset = undefined;
        started.resume(cursor, ledger);
      }
    }, BURST_MS, error => {
      if (!signal.aborted) setResult({ generation, error: error instanceof Error ? error.message : String(error) });
    });
    refresh.current = (resume, poll) => {
      // 거절 뒤에는 이미 대기 중이던 재개도 취소한다. 주기 조회는 계속한다.
      if (resume === null) {
        reset = undefined;
        return;
      }
      if (resume) reset = { resume };
      queue.schedule(false, poll);
    };
    queue.schedule(true);
    return () => {
      controller.abort();
      pending.current?.abort();
      pending.current = null;
      queue.dispose();
      refresh.current = () => {};
    };
  }, [path, generation]);

  const subs = liveEnabled && !rejected && meta?.live_cursor && meta.ledger_id
    ? [{ name: "failures", topic: TOPIC, since: meta.live_cursor, ledgerId: meta.ledger_id }]
    : [];
  const live = useOpsLive({
    ...opsLiveTransport(options), subs, enabled: subs.length > 0, sessionKey: session, onDenied,
    onEvent: (_, event) => {
      if (event.topic === TOPIC && (signature === undefined || event.key === signature)) refresh.current();
    },
    onReset: (_, reason, resume) => {
      if (reason.startsWith("error:")) {
        refresh.current(null);
        setRejected(reason);
      } else refresh.current(resume);
    },
  });

  const fallback = !subs.length || live.state !== "live";
  useEffect(() => {
    if (!fallback) return;
    const timer = window.setInterval(() => refresh.current(undefined, true), POLL_MS);
    return () => window.clearInterval(timer);
  }, [fallback, generation]);

  return {
    connection: liveEnabled ? {
      state: !subs.length ? "polling" as const : live.state,
      rejected, checking: checking === generation, reconnect: verify ? reconnect : undefined, updated: meta?.generated_at,
    } : null,
    data: current?.value?.data ?? null, meta, loading: !current, error: current?.error,
    onRetry: () => refresh.current(),
  };
}
