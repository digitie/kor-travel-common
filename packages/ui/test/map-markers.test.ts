// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { describe, expect, it } from "vitest";
import {
  MAP_MARKERS, clusterBubbleFontSize, clusterBubbleText, clusterCountLabel, clusterFlyZoom,
} from "../src/map-markers.js";

describe("지도 마커와 묶음", () => {
  it("화면 픽셀 치수와 확대 정책을 유지한다", () => {
    expect(MAP_MARKERS).toEqual({
      placeSize: 33, placeIconSize: 19.5, transportSize: 36, transportIconSize: 21,
      clusterSize: 44, clusterRadius: 44, clusterMaxZoom: 11, zoomStep: 3, maxFlyZoom: 17,
    });
  });

  it("묶음 해제 단계와 기본 확대 중 더 먼 단계를 택하고 상한을 넘지 않는다", () => {
    expect(clusterFlyZoom(7.25)).toBe(10.25);
    expect(clusterFlyZoom(8, null)).toBe(11);
    expect(clusterFlyZoom(11, 12)).toBe(14);
    expect(clusterFlyZoom(11, 15)).toBe(15);
    expect(clusterFlyZoom(16)).toBe(17);
    expect(clusterFlyZoom(13, 20)).toBe(17);
  });

  it.each([
    [0, "0곳", 13],
    [79, "79곳", 13],
    [9_999, "9999곳", 12],
    [10_000, "1만곳", 13],
    [10_999, "1만곳", 13],
    [12_999, "1.2만곳", 11],
    [99_999, "9.9만곳", 11],
    [100_000, "10만곳", 13],
    [239_999, "23만곳", 13],
    [9_999_999, "999만곳", 11],
  ] as const)("집계 %i의 원 안 표기와 정확한 이름을 구분한다", (count, short, size) => {
    expect(clusterBubbleText(count)).toBe(short);
    expect(clusterBubbleFontSize(short)).toBe(size);
    expect(clusterCountLabel(count)).toBe(String(count) + "곳");
  });

  it("대상에 맞는 단위와 단위 없는 표기를 모두 지원한다", () => {
    expect(clusterCountLabel(12_345, "대")).toBe("12345대");
    expect(clusterBubbleText(12_345, "대")).toBe("1.2만대");
    expect(clusterBubbleText(5, "건")).toBe("5건");
    expect(clusterCountLabel(14, "")).toBe("14");
    expect(clusterBubbleText(100_001, "")).toBe("10만");
    expect(clusterBubbleFontSize("1234개소")).toBe(9);
  });
});
