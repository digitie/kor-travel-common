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
  /** 확인 대화에서 입력한 매개변수(명세 `params`가 있는 동작). 같은 의도의 재시도는 이 값 그대로 보낸다. */
  params?: Record<string, unknown>;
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

/** 저장소 지속 매체(`sessionStorage` 등). 쓰기 실패(용량·비공개 모드)는 조용히 무시한다. */
export type OpsActionStateStorage = Pick<Storage, "getItem" | "setItem" | "removeItem">;

export type OpsActionStateStoreOptions = {
  /**
   * 주면 **확정되지 않은 의도**(멱등 키와 그 요청 본문 — 사유·확인 문구·params 포함)를 이 매체에 남긴다. 새로고침·탭
   * 복원 뒤에도 같은 키·같은 본문으로만 다시 보내거나 결과를 확인한다(parity G3 — 결과 미상 요청 고정). 본문이 그대로
   * 남으므로 탭 범위 매체(`sessionStorage`)만 쓰고, 확정 결과·입력 초안(확정 전 메모)은 남기지 않는다.
   */
  storage?: OpsActionStateStorage | null;
  /** 화면 이름. 같은 화면 저장소끼리만 공유한다. */
  namespace?: string;
  /**
   * 의도의 주인(로그인한 actor). `storage`를 주면 필수다 — 다른 운영자가 같은 탭에 로그인하면 앞 사람의 의도를
   * 이어받아 새 actor로 다시 보내지 않게 slot을 나눈다. 로그아웃 때 앱이 `clearOpsActionStorage`를 부른다.
   */
  owner?: string;
};

const SLOT_PREFIX = "kt-ops-actions:";

/** 저장된 의도를 모두 지운다(로그아웃·actor 변경 때). */
export function clearOpsActionStorage(storage: OpsActionStateStorage & { length?: number; key?: (index: number) => string | null }): void {
  try {
    if (typeof storage.length !== "number" || typeof storage.key !== "function") return;
    const keys: string[] = [];
    for (let index = 0; index < storage.length; index += 1) {
      const key = storage.key(index);
      if (key?.startsWith(SLOT_PREFIX)) keys.push(key);
    }
    for (const key of keys) storage.removeItem(key);
  } catch {
    // 지우기 실패는 무시한다(메모리 저장소에는 영향 없음).
  }
}

function validOutcome(value: unknown): OpsActionAttemptOutcome | null {
  if (!value || typeof value !== "object") return null;
  const outcome = value as { kind?: unknown; response?: { result?: unknown } };
  if (outcome.kind === "network") return { kind: "network" };
  const results = ["accepted", "unchanged", "blocked", "unknown", "rejected"];
  if (outcome.kind === "result" && outcome.response && typeof outcome.response === "object" && results.includes(outcome.response.result as string)) {
    return value as OpsActionAttemptOutcome;
  }
  return null;
}

type Persisted = { v: 1; entries: [string, Pick<OpsActionEntry, "intent" | "outcome">][]; params: [string, unknown][] };

function loadPersisted(storage: OpsActionStateStorage, slot: string): Persisted | null {
  try {
    const raw = storage.getItem(slot);
    if (!raw) return null;
    const value = JSON.parse(raw) as Persisted;
    return value && value.v === 1 && Array.isArray(value.entries) && Array.isArray(value.params) ? value : null;
  } catch {
    return null;
  }
}

export function createOpsActionStateStore(options: OpsActionStateStoreOptions = {}): OpsActionStateStore {
  const entries = new Map<string, OpsActionEntry>();
  const drafts = new Map<string, unknown>();
  const listeners = new Set<() => void>();
  const storage = options.storage ?? null;
  if (storage && !options.owner) throw new Error("저장소 지속에는 owner(actor)가 필요합니다.");
  const slot = `${SLOT_PREFIX}${options.namespace ?? "default"}:${options.owner ?? ""}`;
  if (storage) {
    const saved = loadPersisted(storage, slot);
    for (const [key, entry] of saved?.entries ?? []) {
      if (entry?.intent && typeof entry.intent.actionId === "string" && typeof entry.intent.action === "string") {
        entries.set(key, { ...OPS_ACTION_EMPTY_ENTRY, intent: entry.intent, outcome: validOutcome(entry.outcome), updatedAt: Date.now() });
      }
    }
    for (const [key, value] of saved?.params ?? []) {
      if (typeof key === "string" && key.startsWith("params:")) drafts.set(key, value);
    }
  }
  const persist = () => {
    if (!storage) return;
    const open = [...entries].filter(([, entry]) => entry.intent !== null)
      .map(([key, entry]): [string, Pick<OpsActionEntry, "intent" | "outcome">] => [key, { intent: entry.intent, outcome: entry.outcome }]);
    const pinned = new Set(open.map(([, entry]) => `params:${entry.intent?.actionId}`));
    const params = [...drafts].filter(([key]) => pinned.has(key));
    try {
      if (open.length) storage.setItem(slot, JSON.stringify({ v: 1, entries: open, params } satisfies Persisted));
      else storage.removeItem(slot);
    } catch {
      // 지속은 편의다. 실패해도 메모리 저장소는 그대로 동작한다.
    }
  };
  const emit = () => {
    persist();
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
