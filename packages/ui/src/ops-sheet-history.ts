// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 문서 밖으로 나가기 전에는 세션이 무효화돼도 방문 기록을 조작하지 않는다.
let detached: string | undefined;

export function openSheet(key: string) {
  const state = { ...history.state, opsLogSheet: key };
  if (detached && history.state?.opsLogSheet === detached) history.replaceState(state, "");
  else history.pushState(state, "");
  detached = undefined;
}

export function closeSheet(key: string, dismissed: boolean) {
  if (history.state?.opsLogSheet !== key) return;
  if (dismissed) history.back();
  else detached = key;
}

// 현재 문서가 직접 추가한 상세 기록만 목록 복귀 또는 권한 거부 시 회수한다.
export function restoreSheetHistory() {
  if (!detached || document.visibilityState !== "visible") return;
  const key = detached;
  detached = undefined;
  if (history.state?.opsLogSheet === key) history.back();
}
