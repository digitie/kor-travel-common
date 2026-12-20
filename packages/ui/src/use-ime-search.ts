// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useCallback, useLayoutEffect, useRef, useReducer, type ChangeEvent, type CompositionEvent } from "react";

export interface ImeSearchOptions {
  /** 외부 필터 값. 같은 값이나 미응답 검색어로 초기화할 때는 resetKey도 변경한다. */
  value: string;
  resetKey?: string | number;
  delayMs?: number;
  normalize?: (draft: string) => string;
  /** 부모가 입력값을 즉시 표시해야 할 때 사용한다. */
  onDraftChange?: (draft: string) => void;
  onCommit: (value: string) => void;
}

/** 조합을 마친 검색어만 제출한다. 후보 선택 시 cancel()로 예약을 먼저 취소한다. */
export function useImeSearch(options: ImeSearchOptions) {
  const { value, resetKey, delayMs = 300 } = options;
  // 외부 필터 변경과 입력 이벤트를 구분한다. 조합 중에는 부모의 지연 응답을 쓰지 않는다.
  const [draft, dispatch] = useReducer(
    (state: string, action: { type: "edit" | "reset"; text: string }) =>
      action.type === "edit" && state === action.text ? state : action.text,
    value,
  );
  const latest = useRef(options);
  const input = useRef(value);
  const composing = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const submitted = useRef(value);
  const pending = useRef(new Set<string>());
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
    // 초기화 이후에 도착한 이전 제출 응답도 현재 초안을 덮어쓰지 않는다.
    const echoed = pending.current.delete(value);
    if (revision.current === resetKey && (echoed || input.current === value)) return;
    revision.current = resetKey;
    cancel();
    submitted.current = input.current = value;
    dispatch({ type: "reset", text: value });
  }, [value, resetKey, cancel]);

  function edit(next: string) {
    if (next === input.current) return;
    input.current = next;
    dispatch({ type: "edit", text: next });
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
      if (latest.current.value !== next) pending.current.add(next);
      onCommit(next);
    }, delayMs);
  }

  return {
    cancel,
    inputProps: {
      value: draft,
      onChange(event: ChangeEvent<HTMLInputElement>) {
        const next = event.currentTarget.value;
        if (next === input.current) return;
        edit(next);
        if (!composing.current) schedule();
      },
      onCompositionStart() {
        clearTimeout(timer.current);
        composing.current = true;
      },
      onCompositionEnd(event: CompositionEvent<HTMLInputElement>) {
        if (!composing.current) return;
        composing.current = false;
        edit(event.currentTarget.value);
        schedule();
      },
    },
  };
}
