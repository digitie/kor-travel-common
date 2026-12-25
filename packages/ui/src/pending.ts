// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useCallback, useRef, useState, type KeyboardEvent, type SyntheticEvent } from "react";

/** 누르기와 제출을 막는다. 안쪽 요소의 처리도 실행되지 않게 capture 단계에서 멈춘다. */
export function blockEvent(event: SyntheticEvent) {
  event.preventDefault();
  event.stopPropagation();
}

/** 목록을 여는 키는 Alt나 Ctrl과 함께 눌러도 막는다. Windows와 Linux에서는 F4도 목록을 열지만 Alt+F4는 창을 닫는 키라 남긴다. */
const OPENERS = ["Enter", " ", "ArrowUp", "ArrowDown"];

/** 초점을 옮기거나 창을 닫는 키, 새로 고침 같은 브라우저의 단축키는 남긴다. */
export function blockKeys(event: KeyboardEvent) {
  const { key } = event;
  const shortcut = event.ctrlKey || event.metaKey || event.altKey || /^F(?!4$)\d+$/.test(key);
  if (key === "Tab" || key === "Escape" || (shortcut && !OPENERS.includes(key))) return;
  blockEvent(event);
}

/**
 * 공용 `Button`을 쓸 수 없는 단추에 펼쳐 넣는다: `<button {...pendingProps(busy)}>`.
 * 처리 중에는 누르기와 그 단추로 하는 제출을 막고 초점은 단추에 남긴다. native `disabled`와 함께 쓰지 않는다.
 * 앱의 `onClickCapture`가 있으면 그 뒤에 펼친다.
 */
export function pendingProps(pending: boolean) {
  return pending ? { "aria-busy": true, "aria-disabled": true, onClickCapture: blockEvent } as const : {};
}

/**
 * 폼에 펼쳐 넣는다: `<form onSubmit={save} {...pendingFormProps(busy)}>`.
 * 단추를 거치지 않는 제출(`requestSubmit()`, 제출 단추가 없는 폼의 Enter)까지 막는다.
 */
export function pendingFormProps(pending: boolean) {
  return pending ? { "aria-busy": true, onSubmitCapture: blockEvent } as const : {};
}

/**
 * 앞의 실행이 끝날 때까지 다시 실행하지 않는다. 화면이 진행 중으로 바뀌기 전에 들어온 두 번째 누르기도 막는다.
 * 막힌 호출은 `undefined`로 끝나고, 실패는 부른 쪽으로 그대로 전한다.
 *
 * ```tsx
 * const [remove, removing] = useSingleRun(() => api.remove(id));
 * <Button loading={removing} onClick={() => void remove()}>삭제</Button>
 * ```
 */
export function useSingleRun<Args extends unknown[], Result>(run: (...args: Args) => Result | Promise<Result>) {
  const running = useRef(false);
  const [pending, setPending] = useState(false);
  const start = useCallback(async (...args: Args): Promise<Result | undefined> => {
    if (running.current) return undefined;
    running.current = true;
    setPending(true);
    try {
      return await run(...args);
    } finally {
      running.current = false;
      setPending(false);
    }
  }, [run]);
  return [start, pending] as const;
}
