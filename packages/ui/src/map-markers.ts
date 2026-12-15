// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { tokens } from "@kor-travel/tokens";

const dimensions = tokens.map;
const diameter = dimensions["cluster-size"].$value.value;

/** 크기와 합침 반경은 화면 픽셀, 확대 단계는 지도 줌 단위다. */
export const MAP_MARKERS = Object.freeze({
  placeSize: dimensions["place-size"].$value.value,
  placeIconSize: dimensions["place-icon-size"].$value.value,
  transportSize: dimensions["transport-size"].$value.value,
  transportIconSize: dimensions["transport-icon-size"].$value.value,
  clusterSize: diameter,
  clusterRadius: diameter,
  clusterMaxZoom: 13,
  zoomStep: 2,
  maxFlyZoom: 17,
});

/** 묶음이 풀리는 단계가 더 멀면 그 단계까지 이동하되 확대 상한을 지킨다. */
export function clusterFlyZoom(currentZoom: number, expansionZoom?: number | null): number {
  const next = currentZoom + MAP_MARKERS.zoomStep;
  const destination = expansionZoom != null && expansionZoom > next ? expansionZoom : next;
  return Math.min(MAP_MARKERS.maxFlyZoom, destination);
}

/** 화면 읽기 이름과 범례에는 원래 집계 수를 그대로 쓴다. */
export function clusterCountLabel(count: number, unit = "곳"): string {
  return String(count) + unit;
}

/** 원 안에서만 만 단위로 줄인다. 십만 미만에서는 천 단위까지 남긴다. */
export function clusterBubbleText(count: number, unit = "곳"): string {
  if (count < 10_000) return clusterCountLabel(count, unit);
  const precision = count < 100_000 ? 1_000 : 10_000;
  const compact = (count - count % precision) / 10_000;
  return clusterCountLabel(compact, "만" + unit);
}

/** 숫자와 점은 0.6em, 그 밖의 문자는 1em으로 보고 원 안의 가용 폭에 맞춘다. */
export function clusterBubbleFontSize(text: string): number {
  const available = diameter - 2 * dimensions["cluster-text-inset"].$value.value;
  const maximum = dimensions["cluster-font-max"].$value.value;
  let tenths = 0;
  for (const symbol of text) tenths += "0123456789.".includes(symbol) ? 6 : 10;
  return tenths === 0 ? maximum : Math.min(maximum, Math.floor(available * 10 / tenths));
}
