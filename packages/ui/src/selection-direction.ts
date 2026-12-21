// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)

/**
 * 가로 목록에서 절반 넘게 가려진 선택 항목의 물리 방향을 구한다.
 * offset과 centers는 모두 콘텐츠 왼쪽 끝 기준이다. 웹의 RTL 좌표 변환과
 * 숨기거나 제거한 항목의 제외, 네이티브의 위치 측정은 호출자가 맡는다.
 * edgeTolerance는 스크롤 끝의 반올림 오차만 무시한다.
 */
export function hiddenSelectionDirection({
  viewportWidth, contentWidth, offset, centers, edgeTolerance = 0,
}: {
  viewportWidth: number;
  contentWidth: number;
  offset: number;
  centers: readonly number[];
  edgeTolerance?: number;
}): "left" | "right" | "both" | null {
  if (![viewportWidth, contentWidth, offset, edgeTolerance].every(Number.isFinite)
    || viewportWidth <= 0 || edgeTolerance < 0) return null;
  const overflow = contentWidth - viewportWidth;
  if (overflow <= edgeTolerance) return null;

  const start = Math.min(overflow, Math.max(0, offset));
  const end = start + viewportWidth;
  let left = false;
  let right = false;
  for (const center of centers) {
    if (!Number.isFinite(center) || center < 0 || center > contentWidth) continue;
    if (start > edgeTolerance && center < start) left = true;
    if (overflow - start > edgeTolerance && center > end) right = true;
    if (left && right) return "both";
  }
  return left ? "left" : right ? "right" : null;
}
