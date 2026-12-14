// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)

// Origin: kor-travel-common@02591aa packages/ui/src/navigation.ts
// Derived-From: kor-travel-weather@7e6d4bd0, kor-travel-transport@0e4fc56e admin frontend/lib/navigation.ts
// Derived-From: kor-travel-map@d9ab353f, kor-travel-concierge@f3aacde1 frontend/src/lib/auth.ts
// Modified: 2026-12-14 — 로그인 복귀 경로에서 앱별 전처리와 실패 시 목적지를 분리한다.

const encodedBoundary = /%(?:2f|5c|0[0-9a-f]|1[0-9a-f]|20|7f|25)/i;

/** 쿼리와 해시를 앱에서 따로 정제할 때 사용한다. 경로의 중첩 인코딩은 허용하지 않는다. */
export function parseLocalUrl(value: unknown): URL | undefined {
  if (typeof value !== "string" || !value.startsWith("/") || value.startsWith("//")) return undefined;
  // eslint-disable-next-line no-control-regex -- 리다이렉트 입력의 제어문자를 의도적으로 차단한다.
  if (/[\\\u0000-\u0020\u007f]/.test(value) || encodedBoundary.test(value.split(/[?#]/, 1)[0]!)) return undefined;
  try {
    const parsed = new URL(value, "https://local.invalid");
    if (parsed.origin !== "https://local.invalid" || parsed.pathname.startsWith("//")) return undefined;
    return parsed;
  } catch {
    return undefined;
  }
}

/** 쿼리의 인코딩된 구분자는 데이터다. 제어문자와 해시 경계는 계속 거부한다. */
function localPath(value: unknown): string | undefined {
  const url = parseLocalUrl(value);
  if (!url || encodedBoundary.test(url.hash) || /%(?:0[0-9a-f]|1[0-9a-f]|7f)/i.test(url.search)) return undefined;
  return url.pathname + url.search + url.hash;
}

export function sanitizeLocalPath(value: string | null | undefined): string {
  return localPath(value) ?? "/";
}

/** 복귀 경로를 한 번만 전처리한 뒤 공통 검사를 적용한다. 빈 대체값은 이동 생략을 뜻한다. */
export function createLoginPathSanitizer({
  fallback = "/", decode = false, trim = false, maxLength,
}: { fallback?: string; decode?: boolean; trim?: boolean; maxLength?: number } = {}) {
  return (value: unknown, alternate = fallback): string => {
    const invalid = alternate === "" ? "" : sanitizeLocalPath(alternate);
    if (typeof value !== "string") return invalid;
    let path = trim ? value.trim() : value;
    if (maxLength !== undefined && path.length > maxLength) return invalid;
    if (decode) {
      try {
        // 이미 분리된 쿼리와 해시는 그대로 두어 값 안의 %26·%23이 구분자로 바뀌지 않게 한다.
        const boundary = path.search(/[?#]/);
        path = boundary < 0
          ? decodeURIComponent(path)
          : decodeURIComponent(path.slice(0, boundary)) + path.slice(boundary);
      } catch {
        return invalid;
      }
    }
    return localPath(path) ?? invalid;
  };
}

export interface MenuRoute {
  id: string;
  href: string;
  exact?: boolean;
}

/** 라우트 경계가 일치하는 최장 경로를 선택한다. 같은 경로는 첫 항목을 쓴다. */
export function getActiveMenuItemId(items: readonly MenuRoute[], pathname: string): string | undefined {
  const current = sanitizeLocalPath(pathname).split(/[?#]/, 1)[0]!.replace(/\/+$/, "") || "/";
  let active: MenuRoute | undefined;
  let longest = -1;
  for (const item of items) {
    // query/hash 메뉴는 activeItemId를 통해 앱에서 판정한다.
    if (!item.href.startsWith("/") || /[?#]/.test(item.href) || sanitizeLocalPath(item.href) !== item.href) continue;
    const path = item.href.replace(/\/+$/, "") || "/";
    const matches = current === path || (!item.exact && path !== "/" && current.startsWith(path + "/"));
    if (matches && path.length > longest) {
      active = item;
      longest = path.length;
    }
  }
  return active?.id;
}
