// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useState } from "react";
import { AdminShell, AppMenu } from "@kor-travel/ui";
import { AiSearchPanel, AiSearchSettings } from "@kor-travel/ui/ai-search";
import { parseAiSearchSettings } from "@kor-travel/ui/ai-search-settings";
import "@kor-travel/ui/ai-search.css";

const groups = [{ id: "ops", label: "운영", items: [
  { id: "home", label: "운영 개요", href: "/ops-dashboard" },
  { id: "jobs", label: "적재 작업", href: "/ops-dashboard?view=dagster" },
  { id: "logs", label: "로그·요청 타임라인", href: "/ops-dashboard?view=logs" },
  { id: "research", label: "AI 검색", href: "/ai-search" },
] }];
const initial = parseAiSearchSettings({
  model: "gpt-6-luna", can_edit: true, models: [
    { id: "default", label: "기본 엔진", available: true },
    { id: "gpt-6-luna", label: "GPT-6 Luna", available: true },
    { id: "claude-haiku-5-5", label: "Claude Haiku 5.5", available: true },
  ],
})!;
export default function Page() {
  const [model, setModel] = useState(initial.model);
  const [searched, setSearched] = useState(false);
  return <AdminShell brand="Concierge" title="AI 검색" mainClassName="bg-kt-surface-page px-3 py-5 lg:p-7"
    menu={<AppMenu selection="solid" label="운영 콘솔 메뉴" groups={groups} activeItemId="research" />}>
    <div className="mx-auto grid max-w-3xl min-w-0 gap-4">
      <AiSearchSettings value={{ model }} models={initial.models} canEdit={initial.can_edit}
        onSave={async value => setModel(value.model)} />
      <AiSearchPanel title="수원 화성" status={searched ? "done" : undefined} onSearch={async () => setSearched(true)}
        content={searched ? "화홍문에서 방화수류정까지 성곽을 따라 걸으면 용연의 전경을 볼 수 있습니다." :
          "팔달문에서 화서문까지 성곽길을 따라 걸으며 수원 구도심을 내려다볼 수 있습니다. 서장대에 오르는 구간에는 계단이 많습니다."}
        sources={searched ? [] : ["https://example.org/suwon", "javascript:void(0)"]} />
    </div>
  </AdminShell>;
}
