// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-concierge@69444971f764e96e5f7c7ac2f2c2323694f97f40 frontend/src/lib/vworld-browser-key.ts (GPL-3.0-or-later)
// Derived-From: kor-travel-map@b4489a1d7f75d4784286048c20edd6677270133b packages/kor-travel-map-admin/frontend/src/lib/vworld-style.ts
// Derived-From: kor-travel-weather@b54d0535de4e216c6a418b52be3f19bfeff9f8a5 packages/kor-travel-weather-admin/frontend/components/vworld-map-view.tsx
// Modified: 2026-12-17 — 환경 변수 이름과 앱 표기를 호출자가 정하고, 키 없는 배경 스타일·타일 대체를 함께 제공한다.

// 서버와 브라우저 양쪽에서 쓰는 순수 함수만 둔다. React·지도 엔진·`process`에 의존하지 않는다.
// 브라우저 지도 키는 빌드가 아니라 UI 서버 실행 시 env에서 읽어 인증된 화면에만 내려 준다.
// `NEXT_PUBLIC_*`는 `next build`가 값을 번들에 박으므로 쓰지 않는다(검사: assert-no-baked-map-key.mjs).

/** 키 판정 결과. `ok`가 아니면 `key`는 항상 빈 문자열이다. */
export type VWorldBrowserKeyStatus = "ok" | "missing" | "placeholder" | "malformed";
export type VWorldBrowserKey = { readonly status: VWorldBrowserKeyStatus; readonly key: string };

// `.env.example`·문서의 자리표시자. 그대로 두면 키 없음으로 본다.
const PLACEHOLDER_PATTERN = /^(?:your_[a-z0-9_]*_here|change[-_]?me|replace[-_]?me|placeholder|<[^>]*>)$/i;
// 타일 URL 경로에 들어가는 값이라 URL 안전 문자만 받는다. VWorld 키는 영숫자와 '-'뿐이다.
const KEY_PATTERN = /^[A-Za-z0-9_-]{1,256}$/;

/** 앞뒤 공백·CR을 걷어 낸 뒤 형식을 판정한다. 값 자체는 오류 문구에 싣지 않는다. */
export function parseVWorldBrowserKey(raw: unknown): VWorldBrowserKey {
  const value = typeof raw === "string" ? raw.trim() : "";
  if (!value) return { status: "missing", key: "" };
  if (PLACEHOLDER_PATTERN.test(value)) return { status: "placeholder", key: "" };
  if (!KEY_PATTERN.test(value)) return { status: "malformed", key: "" };
  return { status: "ok", key: value };
}

/** 지도에 넘길 수 있는 키인지 판정한다. 참이면 호출자는 `apiKey.trim()`을 사용한다. */
export function isVWorldApiKeyConfigured(apiKey: unknown): apiKey is string {
  return parseVWorldBrowserKey(apiKey).status === "ok";
}

/** 서버 실행 env에서 키를 읽는다. 브라우저 번들에서 호출하지 않는다. */
export function readVWorldBrowserKey(
  env: Readonly<Record<string, string | undefined>>,
  name: string,
): VWorldBrowserKey {
  return parseVWorldBrowserKey(env[name]);
}

/** 서버 기동 경고 문구. 키 값은 싣지 않고 이름과 상태만 적는다. `ok`면 null이다. */
export function vworldBrowserKeyWarning(
  result: VWorldBrowserKey,
  { envName, label = "ui" }: { envName: string; label?: string },
): string | null {
  const reason = {
    ok: null,
    missing: "비어 있습니다",
    placeholder: "예시 자리표시자 그대로입니다",
    malformed: "형식이 올바르지 않습니다(영숫자·'-'·'_'만 허용, 따옴표 금지)",
  }[result.status];
  if (reason === null) return null;
  return `[${label}] 경고: ${envName}가 ${reason}. 지도는 키 없는 배경으로 표시됩니다. UI 실행 env에 브라우저용 VWorld 키를 넣고 컨테이너를 다시 만드세요(재빌드 불필요).`;
}

/** 키 없는 배경을 칠할 때 쓰는 1×1 회색 PNG. 외부 요청을 만들지 않는다. */
export const NEUTRAL_TILE_DATA_URI =
  "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGN4+e4LAAWPAsxuc85WAAAAAElFTkSuQmCC";

/** 키가 없을 때 엔진의 모든 원격 요청을 로컬 데이터 URI로 바꾼다(엔진의 `transformRequest`에 연결). */
export function keylessTransformRequest(): { url: string } {
  return { url: NEUTRAL_TILE_DATA_URI };
}

/** MapLibre style 명세 중 키 없는 배경에 필요한 부분만 정의한다. 엔진 타입에 의존하지 않는다. */
export type KeylessMapStyle = {
  version: 8;
  sources: Record<string, never>;
  layers: Array<{ id: string; type: "background"; paint: { "background-color": string } }>;
};

/**
 * 원격 source가 없는 배경 스타일. 마커·팝업은 그대로 마운트되고 VWorld 타일 요청은 생기지 않는다.
 * 재렌더마다 새 객체를 넘기면 엔진이 setStyle을 다시 호출하므로 모듈 범위에서 한 번 만들어 재사용한다.
 * WebGL 칠은 CSS 변수를 읽지 못하므로 배경색은 hex 등 실제 색 값이어야 한다.
 */
export function keylessMapStyle(background: string | null = "#edf1f5"): KeylessMapStyle {
  return {
    version: 8,
    sources: {},
    layers: background === null ? [] : [{ id: "kt-keyless-background", type: "background", paint: { "background-color": background } }],
  };
}
