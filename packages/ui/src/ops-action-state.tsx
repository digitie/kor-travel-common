// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 동작 버튼 상태 저장소(설계 §4.9). 가상 스크롤 표의 행은 화면 밖으로 나가면 unmount된다. 버튼의 의도(고정된 멱등 키·
// 결과·재시도 대기)와 입력 초안(ack 메모·음소거 시간)을 행 컴포넌트 state에 두면 스크롤만으로 사라지고, 다시 누르면 새
// 키로 같은 동작을 한 번 더 보내게 된다. 화면이 이 저장소를 만들어 Provider로 내리고, 버튼·초안은 `대상+동작` key로 읽고 쓴다.
// Provider가 없으면 버튼은 예전처럼 자기 state를 쓴다(하위 호환).
"use client";

import * as React from "react";

export type OpsActionIntentRequest = {
  action: string;
  actionId: string;
  reason?: string;
  confirm_text?: string;
  dry_run?: boolean;
};

export type OpsActionIntentResponse = {
  result: "accepted" | "unchanged" | "blocked" | "unknown" | "rejected";
  httpStatus?: number;
  reason_code?: string | null;
  /** 동작 응답 `data.effect`(생성된 run_id, dry-run 계획 등). */
  effect?: Record<string, unknown> | null;
};

export type OpsActionAttemptOutcome = { kind: "result"; response: OpsActionIntentResponse } | { kind: "network" };

/** 버튼 하나(의도 하나)의 상태. */
export type OpsActionEntry = {
  /** 확정되지 않은 요청(같은 키·같은 본문으로만 다시 보낸다). */
  intent: OpsActionIntentRequest | null;
  pending: boolean;
  outcome: OpsActionAttemptOutcome | null;
  /**
   * `accepted`를 받은 시점의 스냅샷 토큰과 서버 동작 항목 내용. 같은 토큰·같은 내용이면 새 스냅샷 전까지 다시 실행하지
   * 않는다(객체 참조가 아니라 내용으로 비교 — react-query 구조 공유가 같은 객체를 돌려줘도 토큰이 바뀌면 풀린다).
   */
  acceptedLock: { version: OpsSnapshotVersion; allowedKey: string } | null;
  /** 마지막 결과를 받은 시점의 스냅샷 토큰. 토큰이 바뀐 뒤의 확정 결과는 보이지 않는다(낡은 "거부됨" 등). */
  outcomeVersion: OpsSnapshotVersion | undefined;
  /** 마지막 갱신 시각(ms, 저장소 정리용). */
  updatedAt: number;
};

/** 스냅샷 토큰(`meta.generated_at` 등). 화면이 내려 준다. 없으면(undefined) 반영 대기 잠금을 쓰지 않는다. */
export type OpsSnapshotVersion = string | number | null;

export const OPS_ACTION_EMPTY_ENTRY: OpsActionEntry = Object.freeze({
  intent: null, pending: false, outcome: null, acceptedLock: null, outcomeVersion: undefined, updatedAt: 0,
});

/** 저장소가 보관하는 확정(의도 없음) 항목 수 상한. 넘으면 오래된 것부터 지운다. */
export const OPS_ACTION_STORE_MAX_SETTLED = 200;

export interface OpsActionStateStore {
  getEntry(key: string): OpsActionEntry;
  updateEntry(key: string, update: (entry: OpsActionEntry) => OpsActionEntry): void;
  getDraft(key: string): unknown;
  setDraft(key: string, value: unknown): void;
  deleteDraft(key: string): void;
  subscribe(listener: () => void): () => void;
}

export function createOpsActionStateStore(): OpsActionStateStore {
  const entries = new Map<string, OpsActionEntry>();
  const drafts = new Map<string, unknown>();
  const listeners = new Set<() => void>();
  const emit = () => {
    for (const listener of listeners) listener();
  };
  return {
    getEntry: (key) => entries.get(key) ?? OPS_ACTION_EMPTY_ENTRY,
    updateEntry(key, update) {
      entries.set(key, { ...update(entries.get(key) ?? OPS_ACTION_EMPTY_ENTRY), updatedAt: Date.now() });
      // 확정된 항목만 오래된 순으로 지운다(진행 중·재시도 대기 의도는 지우지 않는다).
      const settled = [...entries].filter(([, entry]) => entry.intent === null && !entry.pending);
      if (settled.length > OPS_ACTION_STORE_MAX_SETTLED) {
        settled.sort(([, a], [, b]) => a.updatedAt - b.updatedAt);
        for (const [old] of settled.slice(0, settled.length - OPS_ACTION_STORE_MAX_SETTLED)) entries.delete(old);
      }
      emit();
    },
    getDraft: (key) => drafts.get(key),
    setDraft(key, value) {
      drafts.set(key, value);
      emit();
    },
    deleteDraft(key) {
      if (drafts.delete(key)) emit();
    },
    subscribe(listener) {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
  };
}

const OpsActionStateContext = React.createContext<OpsActionStateStore | null>(null);
const OpsSnapshotVersionContext = React.createContext<OpsSnapshotVersion | undefined>(undefined);

/**
 * 화면 하나의 동작 상태 저장소와 스냅샷 토큰. `store`를 주지 않으면 이 Provider 수명 동안 하나를 만든다.
 * `snapshotVersion`은 화면이 읽은 스냅샷의 토큰(`meta.generated_at` 등)이며 바뀌면 반영 대기 잠금이 풀린다.
 */
export function OpsActionStateProvider({ store, snapshotVersion, children }: {
  store?: OpsActionStateStore;
  snapshotVersion?: OpsSnapshotVersion;
  children: React.ReactNode;
}) {
  const [own] = React.useState(createOpsActionStateStore);
  return (
    <OpsActionStateContext.Provider value={store ?? own}>
      <OpsSnapshotVersionContext.Provider value={snapshotVersion}>{children}</OpsSnapshotVersionContext.Provider>
    </OpsActionStateContext.Provider>
  );
}

export function useOpsSnapshotVersion(): OpsSnapshotVersion | undefined {
  return React.useContext(OpsSnapshotVersionContext);
}

export function useOpsActionStateStore(): OpsActionStateStore | null {
  return React.useContext(OpsActionStateContext);
}

const noSubscribe = () => () => {};

/**
 * 동작 상태 하나. 저장소와 key가 있으면 저장소, 없으면 컴포넌트 state. 갱신 함수는 unmount 뒤에도 저장소에는 쓴다
 * (진행 중 요청의 결과가 행이 다시 그려질 때 보이게).
 */
export function useOpsActionEntry(key: string | undefined): [OpsActionEntry, (update: (entry: OpsActionEntry) => OpsActionEntry) => void] {
  const store = useOpsActionStateStore();
  const shared = store !== null && key !== undefined;
  const [local, setLocal] = React.useState<OpsActionEntry>(OPS_ACTION_EMPTY_ENTRY);
  const fromStore = React.useSyncExternalStore(
    shared ? store.subscribe : noSubscribe,
    () => (shared ? store.getEntry(key) : OPS_ACTION_EMPTY_ENTRY),
    () => OPS_ACTION_EMPTY_ENTRY,
  );
  const update = React.useCallback((fn: (entry: OpsActionEntry) => OpsActionEntry) => {
    if (shared) store.updateEntry(key, fn);
    else setLocal(fn);
  }, [shared, store, key]);
  return [shared ? fromStore : local, update];
}

/** 입력 초안(메모·시간 등). 저장소가 있으면 행이 다시 그려져도 남는다. */
export function useOpsActionDraft<T>(key: string, initial: T): [T, (value: T) => void] {
  const store = useOpsActionStateStore();
  const [local, setLocal] = React.useState<T>(initial);
  const fromStore = React.useSyncExternalStore(
    store ? store.subscribe : noSubscribe,
    () => (store ? store.getDraft(key) : undefined),
    () => undefined,
  );
  const set = React.useCallback((value: T) => {
    if (store) store.setDraft(key, value);
    else setLocal(value);
  }, [store, key]);
  if (!store) return [local, set];
  return [fromStore === undefined ? initial : (fromStore as T), set];
}
