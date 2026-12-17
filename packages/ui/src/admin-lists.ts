// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-map@900b70131894a23ef8d425243ab6aba0aeb2bc10 packages/kor-travel-map-admin/frontend/src/lib/occurrence-key.ts (GPL-3.0-or-later)
// Derived-From: kor-travel-map@900b70131894a23ef8d425243ab6aba0aeb2bc10 packages/kor-travel-map-admin/frontend/src/lib/string-list.ts, kor-travel-weather@b54d0535de4e216c6a418b52be3f19bfeff9f8a5 packages/kor-travel-weather-admin/frontend/lib/{occurrence-key,string-list}.ts, kor-travel-transport@2a85eb67fc261f49c49db245dca800849a474381 packages/kor-travel-transport-admin/frontend/lib/{occurrence-key,string-list}.ts (Map 사본, 바이트 동일)
// Modified: 2026-12-17 — 두 파일을 한 진입점으로 합치고 정렬 로캘을 ko-KR로 고정했다.

export interface KeyedOccurrence<T> {
  key: string;
  value: T;
}

/**
 * API 계약에 행 ID가 없는 표시 전용 목록에 React key를 붙인다. 같은 값은 뜻이 같지만 형제 key는
 * 유일해야 하므로 입력 순서에서 같은 identity가 나온 횟수를 덧붙인다.
 */
export function withOccurrenceKeys<T>(
  values: readonly T[],
  identity: (value: T) => string,
): KeyedOccurrence<T>[] {
  const occurrenceByIdentity = new Map<string, number>();
  return values.map((value) => {
    const itemIdentity = identity(value);
    const occurrence = (occurrenceByIdentity.get(itemIdentity) ?? 0) + 1;
    occurrenceByIdentity.set(itemIdentity, occurrence);
    return { key: JSON.stringify([itemIdentity, occurrence]), value };
  });
}

/** 앞뒤 공백을 지우고 빈 값과 중복을 뺀 뒤 ko-KR 사전순으로 정렬한다. */
export function uniqueSorted(values: readonly string[]): string[] {
  const normalized = values.flatMap((value) => {
    const trimmed = value.trim();
    return trimmed ? [trimmed] : [];
  });
  return Array.from(new Set(normalized)).sort((left, right) => left.localeCompare(right, "ko-KR"));
}
