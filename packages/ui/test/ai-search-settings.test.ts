// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { describe, expect, it } from "vitest";
import { parseAiSearchSettings } from "../src/ai-search-settings.js";

const model = { id: "gpt-6-luna", label: "GPT-6 Luna", available: false };
const data = { model: model.id, can_edit: false, models: [model] };

describe("AI 검색 설정 응답", () => {
  it("기존 선택은 유지하되 서버 전용 필드를 버린다", () => {
    const response = { ...data, internal: 1, models: [{ ...model, debug: "extra" }] };
    expect(parseAiSearchSettings(response)).toStrictEqual(data);
  });
  it.each([
    null, [], {}, { ...data, can_edit: "true" }, { ...data, models: [] }, { ...data, model: "other" },
    { ...data, models: [model, model] }, { ...data, models: [model, null] },
    { ...data, models: [{ ...model, available: 1 }] }, { ...data, models: [{ ...model, label: " " }] },
  ])("잘못된 권한·선택지·선택값을 거절한다 %#", input => {
    expect(parseAiSearchSettings(input)).toBeNull();
  });
});
