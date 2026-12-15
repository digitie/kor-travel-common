// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import type { AiSearchConfig, AiSearchModel } from "./ai-search.js";

export type AiSearchSettingsResponse = AiSearchConfig & {
  models: AiSearchModel[];
  can_edit: boolean;
};

function record(input: unknown): input is Record<string, unknown> {
  return typeof input === "object" && input !== null && !Array.isArray(input);
}

/** 보관할 필드만 새 객체로 복사한다. 선택한 모델의 설정이 사라져도 다른 모델로 바꾸지 않는다. */
export function parseAiSearchSettings(input: unknown): AiSearchSettingsResponse | null {
  if (!record(input) || typeof input.model !== "string" || typeof input.can_edit !== "boolean" ||
      !Array.isArray(input.models) || input.models.length > 32) return null;

  const models: AiSearchModel[] = [];
  const ids = new Set<string>();
  for (const row of input.models) {
    if (!record(row)) return null;
    const { id, label, available } = row;
    if (typeof id !== "string" || !/^[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,127}$/.test(id) || ids.has(id) ||
        typeof label !== "string" || !label.trim() || label.length > 100 || typeof available !== "boolean") {
      return null;
    }
    models.push({ id, label: label.trim(), available });
    ids.add(id);
  }
  return ids.has(input.model) ? { model: input.model, can_edit: input.can_edit, models } : null;
}
