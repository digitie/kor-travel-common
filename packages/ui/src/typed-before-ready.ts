// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useLayoutEffect, useRef, type ChangeEvent, type RefObject } from "react";

type Field = HTMLInputElement | HTMLTextAreaElement;

/** 브라우저가 이 종류의 칸에 넣을 때 바꾼 값(줄바꿈, 앞뒤 빈칸, 숫자 아님). 고쳐 적은 것과 구별한다. */
function shownAs(field: Field, value: string) {
  const probe = field.cloneNode() as Field;
  probe.value = value;
  return probe.value;
}

/** 진짜 이벤트를 보내면 React가 상태를 바꾸기 전에 칸을 옛 값으로 되돌려, 조합 중인 한글이 끊긴다. 그래서 처리기를 직접 부른다. */
function changeOf<T extends Field>(field: T) {
  const nativeEvent = new Event("input", { bubbles: true });
  return {
    type: "change", target: field, currentTarget: field, nativeEvent, timeStamp: nativeEvent.timeStamp, eventPhase: 2, isTrusted: false,
    bubbles: true, cancelable: false, defaultPrevented: false, preventDefault() {}, stopPropagation() {}, persist() {},
    isDefaultPrevented: () => false, isPropagationStopped: () => false,
  } as unknown as ChangeEvent<T>;
}

/**
 * React가 붙기 전에 적은 글자를 살린다. 서버가 그린 칸에는 바로 적을 수 있지만, 붙은 뒤 처음 다시 그릴 때 React가 상태의 값으로 되돌린다.
 * 붙는 순간 칸의 글자가 `value`와 다르면 `onChange`를 한 번 부른다. 공용 `Input`과 `Textarea`에는 이미 들어 있다.
 * - 비밀번호 칸은 값을 상태로 옮기지 않도록 뺀다. `value` 없이 쓰는 칸은 React가 글자를 그대로 두므로 필요 없다.
 * - 처음부터 글이 든 textarea는 이 훅보다 먼저 React가 처음 글로 되돌려 살리지 못한다.
 */
export function useTypedBeforeReady<T extends Field>(ref: RefObject<T | null>, value: unknown, onChange: ((event: ChangeEvent<T>) => void) | undefined) {
  const latest = useRef({ value, onChange });
  // 아래 효과는 숨었던 화면(Suspense, Activity)이 다시 보일 때도 돈다. 첫 값과 견주면 그사이 적은 글자를 옛 처리기로 알리게 된다.
  useLayoutEffect(() => { latest.current = { value, onChange }; });
  // 붙은 뒤 처음 다시 그리기 전이라 칸의 글자가 아직 남아 있다. 여기서 바꾼 상태는 그 그리기에 함께 들어간다.
  useLayoutEffect(() => {
    const field = ref.current;
    const { value, onChange } = latest.current;
    if (!field || !onChange || value === undefined || value === null || field.type === "password" || field.disabled || field.readOnly) return;
    const drawn = String(value);
    if (field.value !== drawn && field.value !== shownAs(field, drawn)) onChange(changeOf(field));
  }, [ref]);
}
