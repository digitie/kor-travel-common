// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
import { expect, it } from "vitest";
import { hiddenSelectionDirection } from "../src/selection-direction.js";

const strip = { viewportWidth: 100, contentWidth: 240, offset: 40 };

it("단일 탭은 목록 기준 중심을 콘텐츠 좌표로 바꾸고 양 끝의 2px 오차만 무시한다", () => {
  function tab(offset: number, center: number) {
    return hiddenSelectionDirection({ ...strip, offset, centers: [offset + center], edgeTolerance: 2 });
  }
  expect(tab(2, -1)).toBeNull();
  expect(tab(3, -1)).toBe("left");
  expect(tab(138, 101)).toBeNull();
  expect(tab(137, 101)).toBe("right");
  expect(tab(40, 0)).toBeNull();
  expect(tab(40, 100)).toBeNull();
});

it("여러 선택 칩과 정확히 절반인 경계, 제거·회전·글자 크기 변경을 구분한다", () => {
  const centers = [39.9, 85, 140.1];
  expect(hiddenSelectionDirection({ ...strip, centers })).toBe("both");
  expect(hiddenSelectionDirection({ ...strip, centers: [40, 140] })).toBeNull();
  expect(hiddenSelectionDirection({ ...strip, centers: [] })).toBeNull();
  expect(hiddenSelectionDirection({ ...strip, centers, viewportWidth: 240 })).toBeNull();
  expect(hiddenSelectionDirection({ ...strip, centers: [141], contentWidth: 260 })).toBe("right");
});

it("네이티브 스크롤 반동을 양 끝으로 제한하고 미측정·잘못된 값은 표시하지 않는다", () => {
  const centers = [10, 230];
  expect(hiddenSelectionDirection({ ...strip, centers, offset: -80 })).toBe("right");
  expect(hiddenSelectionDirection({ ...strip, centers, offset: 300 })).toBe("left");
  expect(hiddenSelectionDirection({ ...strip, centers, viewportWidth: 0 })).toBeNull();
  expect(hiddenSelectionDirection({ ...strip, centers, offset: NaN })).toBeNull();
  expect(hiddenSelectionDirection({ ...strip, centers, contentWidth: Infinity })).toBeNull();
  expect(hiddenSelectionDirection({ ...strip, centers: [-1, NaN, Infinity, 241] })).toBeNull();
});
