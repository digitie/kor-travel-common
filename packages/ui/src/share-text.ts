// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: pinvi@efc0db1837f16fee70336d430ae3fabe274cf87a apps/web/components/map/FuelStationActions.tsx (GPL-3.0-or-later)
// Derived-From: FuelStationActions.send
// Modified: 2026-12-25 — 주소 공유에 매인 문구를 빼고 결과만 돌려준다.

/** `unsupported`는 공유창이 없고 복사할 글도 주지 않은 경우다. `cancelled`는 사용자가 닫은 것이라 안내하지 않아도 된다. */
export type ShareResult = "shared" | "copied" | "cancelled" | "unsupported" | "failed";

/** 막히면 false다. 그때는 직접 고를 수 있는 글이나 입력칸을 보인다. */
export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

/** 공유창을 연다. 열지 못하고 `copy`가 있으면 대신 복사한다. 누른 자리에서 바로 부른다. 안내 문구는 앱이 정한다. */
export async function shareText(data: ShareData, copy?: string): Promise<ShareResult> {
  const supported = Boolean(navigator.share) && navigator.canShare?.(data) !== false;
  if (supported) {
    try {
      await navigator.share(data);
      return "shared";
    } catch (error) {
      if ((error as { name?: string } | null)?.name === "AbortError") return "cancelled";
    }
  }
  if (copy === undefined) return supported ? "failed" : "unsupported";
  return await copyText(copy) ? "copied" : "failed";
}
