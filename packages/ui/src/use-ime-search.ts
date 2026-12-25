// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useCallback, useLayoutEffect, useMemo, useRef, useState, type ChangeEvent, type CompositionEvent } from "react";

export interface ImeSearchOptions {
  /** 최초 및 명시적 초기화에만 읽는다. 일반 검색 응답은 현재 편집에 영향을 주지 않는다. */
  value: string;
  /** 계정·후보·외부 필터로 입력을 교체할 때마다 고유한 새 키를 지정한다. */
  resetKey: string | number;
  delayMs?: number;
  normalize?: (draft: string) => string;
  /** 부모가 입력값을 즉시 표시해야 할 때 사용한다. */
  onDraftChange?: (draft: string) => void;
  onCommit: (value: string) => void;
}

/** 조합을 마친 검색어만 제출한다. 입력에 key={inputKey}를 적용해 초기화 전의 조합 이벤트를 격리한다. */
export function useImeSearch(options: ImeSearchOptions) {
  const { value, resetKey, delayMs = 300 } = options;
  if (typeof resetKey === "number" && !Number.isFinite(resetKey)) throw new RangeError("초기화 키는 유한한 수 또는 문자열이어야 합니다.");
  const inputKey = JSON.stringify([typeof resetKey, resetKey]);
  const [editState, setEditState] = useState({ inputKey, draft: value });
  if (editState.inputKey !== inputKey) setEditState({ inputKey, draft: value });
  const latest = useRef(options);
  const input = useRef(value);
  const composing = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const submitted = useRef(value);
  const generation = useMemo(() => ({ inputKey }), [inputKey]);
  // 아직 붙지 않았으면 undefined다. 안쪽 칸은 먼저 붙으므로 그때 넘어온 글자(useTypedBeforeReady)도 받는다.
  const active = useRef<typeof generation | null | undefined>(undefined);
  const stale = () => active.current !== undefined && active.current !== generation;
  const revision = useRef(inputKey);
  // 떼면서 멈춘 검색. 개발 모드(StrictMode)는 붙이자마자 떼었다 곧바로 다시 붙이므로 그때만 이어 간다.
  const paused = useRef<typeof generation | null>(null);

  const clearPending = useCallback(() => {
    clearTimeout(timer.current);
    timer.current = undefined;
    composing.current = false;
  }, []);

  useLayoutEffect(() => {
    latest.current = options;
  });
  const cancel = useCallback(() => {
    if (active.current === generation) clearPending();
  }, [generation, clearPending]);
  useLayoutEffect(() => {
    active.current = generation;
    if (paused.current === generation) schedule();
    paused.current = null;
    return () => {
      active.current = null;
      if (timer.current !== undefined) {
        paused.current = generation;
        queueMicrotask(() => { paused.current = null; });
      }
      clearPending();
    };
    // react-doctor-disable-next-line react-doctor/exhaustive-deps -- `schedule`을 넣으면 그릴 때마다 떼었다 붙어 기다리던 검색이 지워진다. ref와 `delayMs`만 쓴다.
  }, [generation, clearPending]);
  useLayoutEffect(() => {
    // 제출 문자열은 응답 ID가 아니다. 같은 키로 돌아온 응답은 순서·횟수와 무관하게 무시한다.
    if (revision.current === inputKey) return;
    revision.current = inputKey;
    submitted.current = input.current = value;
  }, [value, inputKey]);

  function edit(next: string) {
    if (next === input.current) return;
    input.current = next;
    setEditState({ inputKey, draft: next });
    latest.current.onDraftChange?.(next);
  }

  function schedule() {
    if (stale()) return;
    clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      if (stale()) return;
      timer.current = undefined;
      const { normalize, onCommit } = latest.current;
      const next = normalize ? normalize(input.current) : input.current;
      if (next === submitted.current) return;
      submitted.current = next;
      onCommit(next);
    }, delayMs);
  }

  return {
    cancel,
    inputKey,
    inputProps: {
      value: editState.draft,
      onChange(event: ChangeEvent<HTMLInputElement>) {
        if (stale()) return;
        const next = event.currentTarget.value;
        if (next === input.current) return;
        edit(next);
        if (!composing.current) schedule();
      },
      onCompositionStart() {
        if (stale()) return;
        clearTimeout(timer.current);
        timer.current = undefined;
        composing.current = true;
      },
      onCompositionEnd(event: CompositionEvent<HTMLInputElement>) {
        if (stale()) return;
        if (!composing.current) return;
        composing.current = false;
        edit(event.currentTarget.value);
        schedule();
      },
    },
  };
}
