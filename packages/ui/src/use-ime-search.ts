// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useCallback, useLayoutEffect, useRef, useState, type ChangeEvent, type CompositionEvent } from "react";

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
  const inputKey = JSON.stringify([typeof resetKey, resetKey]);
  const [editState, setEditState] = useState({ inputKey, draft: value });
  if (editState.inputKey !== inputKey) setEditState({ inputKey, draft: value });
  const latest = useRef(options);
  const input = useRef(value);
  const composing = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const submitted = useRef(value);
  const revision = useRef(resetKey);

  const cancel = useCallback(() => {
    clearTimeout(timer.current);
    timer.current = undefined;
    composing.current = false;
  }, []);

  useLayoutEffect(() => {
    latest.current = options;
  });
  useLayoutEffect(() => () => clearTimeout(timer.current), []);
  useLayoutEffect(() => {
    // 제출 문자열은 응답 ID가 아니다. 같은 키로 돌아온 응답은 순서·횟수와 무관하게 무시한다.
    if (revision.current === resetKey) return;
    revision.current = resetKey;
    cancel();
    submitted.current = input.current = value;
  }, [value, resetKey, cancel]);

  function edit(next: string) {
    if (next === input.current) return;
    input.current = next;
    setEditState({ inputKey, draft: next });
    latest.current.onDraftChange?.(next);
  }

  function schedule() {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => {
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
        if (revision.current !== resetKey) return;
        const next = event.currentTarget.value;
        if (next === input.current) return;
        edit(next);
        if (!composing.current) schedule();
      },
      onCompositionStart() {
        if (revision.current !== resetKey) return;
        clearTimeout(timer.current);
        composing.current = true;
      },
      onCompositionEnd(event: CompositionEvent<HTMLInputElement>) {
        if (revision.current !== resetKey) return;
        if (!composing.current) return;
        composing.current = false;
        edit(event.currentTarget.value);
        schedule();
      },
    },
  };
}
