// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useId, useLayoutEffect, useRef, useState, type ChangeEvent, type RefObject } from "react";

type TextField = HTMLInputElement | HTMLTextAreaElement;
type Field = TextField | HTMLSelectElement;

/** 브라우저가 이 종류의 칸에 넣을 때 바꾼 값(줄바꿈, 앞뒤 빈칸, 숫자 아님). 고쳐 적은 것과 구별한다. */
function shownAs(field: TextField, value: string) {
  const probe = field.cloneNode() as TextField;
  probe.value = value;
  return probe.value;
}

/** 서버가 고른 채로 보낸 줄. 없으면 브라우저는 고를 수 있는 첫 줄을 보인다. */
function drawnIndex({ options }: HTMLSelectElement) {
  const list = [...options];
  const marked = list.findIndex(option => option.defaultSelected);
  return marked >= 0 ? marked : list.findIndex(option => !option.disabled);
}

/** 화면의 칸이 앱의 값과 다른가. 목록에 없는 값이라 첫 줄이 보이는 `select`는 바꾼 것이 아니다. */
function changed(field: Field, value: unknown) {
  if ("options" in field) {
    if (Array.isArray(value)) { const chosen = new Set(value.map(String)); return [...field.options].some(option => option.selected !== chosen.has(option.value)); }
    return field.value !== String(value) && field.selectedIndex !== drawnIndex(field);
  }
  // 라디오는 새로 고른 칸만 알린다. 풀린 칸은 브라우저도 알리지 않는다.
  if (field.type === "checkbox" || field.type === "radio") return (field as HTMLInputElement).checked !== Boolean(value) && (field.type === "checkbox" || !value);
  const drawn = String(value);
  return field.value !== drawn && field.value !== shownAs(field, drawn);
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
 * React가 붙기 전에 적은 글자와 고른 값을 살린다. 서버가 그린 칸은 바로 바꿀 수 있지만, 붙은 뒤 처음 다시 그릴 때 React가 상태의 값으로 되돌린다.
 * 붙는 순간 칸이 `value`와 다르면 `onChange`를 한 번 부른다. 공용 `Input`, `Textarea`, `NativeSelect`에는 이미 들어 있다.
 * - 체크박스와 라디오는 `value` 자리에 `checked`를 준다.
 * - 여러 칸을 먼저 바꿨으면 `onChange`가 칸마다 이어서 불린다. 값을 한 상태에 모아 두면 `setForm(form => ({ ...form, … }))`처럼 앞 상태에서 만든다.
 * - 비밀번호 칸은 값을 상태로 옮기지 않도록 뺀다. `value` 없이 쓰는 칸은 React가 글자를 그대로 두므로 필요 없다.
 * - 처음부터 글이 든 textarea에는 `useDraftBeforeReady`도 먼저 부른다.
 */
export function useTypedBeforeReady<T extends Field>(ref: RefObject<T | null>, value: unknown, onChange: ((event: ChangeEvent<T>) => void) | undefined) {
  const latest = useRef({ value, onChange });
  // 아래 효과는 숨었던 화면(Suspense, Activity)이 다시 보일 때도 돈다. 첫 값과 견주면 그사이 적은 글자를 옛 처리기로 알리게 된다.
  useLayoutEffect(() => { latest.current = { value, onChange }; });
  // 붙은 뒤 처음 다시 그리기 전이라 칸의 글자가 아직 남아 있다. 여기서 바꾼 상태는 그 그리기에 함께 들어간다.
  useLayoutEffect(() => {
    const field = ref.current;
    const { value, onChange } = latest.current;
    if (!field || !onChange || value === undefined || value === null || field.type === "password" || field.disabled || ("readOnly" in field && field.readOnly)) return;
    if (changed(field, value)) onChange(changeOf(field));
  }, [ref]);
}

const DRAFT = "data-draft-id";

/** 서버가 보낸 칸에 적은 글. 처음부터 화면에서 만든 칸은 아직 없으므로 `null`이다. */
function readDraft(id: string) {
  if (typeof document === "undefined") return null;
  const field = document.querySelector<HTMLTextAreaElement>(`textarea[${DRAFT}=${JSON.stringify(id)}]`);
  if (!field || field.value === field.defaultValue) return null;
  return { field, value: field.value, start: field.selectionStart, end: field.selectionEnd };
}

/**
 * 처음부터 글이 든 textarea는 React가 붙는 도중에 처음 글로 되돌아간다. 그 전에, 처음 그릴 때 적은 글을 읽어 두었다가 붙자마자 되돌린다.
 * 돌려주는 속성을 textarea에 펼치고, `useTypedBeforeReady`보다 먼저 부른다. 공용 `Textarea`에는 이미 들어 있다.
 */
export function useDraftBeforeReady(ref: RefObject<HTMLTextAreaElement | null>) {
  const id = useId();
  const [draft] = useState(() => readDraft(id));
  const done = useRef(false);
  useLayoutEffect(() => {
    const field = ref.current;
    // 숨었다가 다시 보일 때는 그사이 적은 글이 맞다.
    if (done.current) return;
    done.current = true;
    if (!draft || draft.field !== field || field.value === draft.value) return;
    field.value = draft.value;
    if (document.activeElement === field) field.setSelectionRange(draft.start, draft.end);
  }, [ref, draft]);
  return { [DRAFT]: id };
}
