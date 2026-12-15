// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-map@16d3683997945496bb3f54c9eefddb2447006afb packages/kor-travel-map-admin/frontend/src/lib/admin-auth-events.ts (GPL-3.0-or-later)
// Derived-From: beginAdminLogout, cancelPendingAdminLogout, isAdminLogoutPending
// Modified: 2026-12-15 — 15초 대기 상태를 인스턴스별로 분리하고 탭 간 알림은 기존 세션 모듈에 남긴다.

const LOGOUT_PENDING_MS = 15_000;

function monotonicTime(): number | null {
  try {
    const now = performance.now();
    return Number.isFinite(now) ? now : null;
  } catch {
    return null;
  }
}

/** 앱마다 한 번 생성해 로그아웃 버튼과 401 처리기가 같은 탭의 이동 대기 상태를 공유한다. */
export function createAdminLogoutController() {
  let startedAt: number | null = null;

  function cancel(): void {
    startedAt = null;
  }

  function isPending(): boolean {
    if (typeof window === "undefined" || startedAt === null) return false;
    const now = monotonicTime();
    if (now === null || now < startedAt || now - startedAt >= LOGOUT_PENDING_MS) {
      cancel();
      return false;
    }
    return true;
  }

  function begin(): boolean {
    if (typeof window === "undefined" || isPending()) return false;
    // 시각을 읽지 못해도 로그아웃을 허용하고 영구 대기는 피한다.
    startedAt = monotonicTime();
    return true;
  }

  return { begin, cancel, isPending };
}
