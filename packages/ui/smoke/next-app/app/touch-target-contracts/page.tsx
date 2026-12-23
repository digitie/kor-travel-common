// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { AdminButton } from "@kor-travel/ui/admin-feedback";
import { AdminSectionCard } from "@kor-travel/ui/admin-section-card";
import { BackupHistoryTable } from "@kor-travel/ui/backup-restore";
import { InlineError } from "@kor-travel/ui/inline-error";
import { OpsStatusPanels, RunStrip } from "@kor-travel/ui/ops";
import { AdminAccountsSection } from "@kor-travel/ui/settings-accounts";

// 모두 지어낸 값이다. 계정 목록은 시험이 가짜 응답으로 채운다.
const AT = "2026-12-23T01:02:03Z";
const SESSION = { sessionKey: "example", account: { username: "admin", isAdmin: true } };

export default function Page() {
  return (
    <main id="list" className="mx-auto grid w-full max-w-4xl gap-4 p-4">
      <h1 className="text-lg font-semibold">누르는 영역</h1>
      <AdminSectionCard title="구역의 버튼" description="작은 버튼과 링크" actions={<>
        <AdminButton type="button" size="sm">작은 버튼</AdminButton>
        <AdminButton type="button" variant="outline">보통 버튼</AdminButton>
        <AdminButton asChild size="sm" variant="outline"><a href="#list">링크 버튼</a></AdminButton>
        <AdminButton type="button" size="sm" variant="outline">글자가 길어서 좁은 화면에서는 두 줄이나 세 줄로 나뉘는 버튼</AdminButton>
      </>}>본문</AdminSectionCard>
      <InlineError error={{ title: "불러오지 못했습니다", hint: "잠시 뒤 다시 시도하세요.", raw: "HTTP 503" }} />
      <BackupHistoryTable sortable items={[{ backup_id: "example", role: "app", state: "available", created_at: AT, size_bytes: 1_500_000 }]} />
      <OpsStatusPanels items={[{ key: "outbox", label: "메일 보내기", state: "warning", checked_at: AT, metrics: [{ key: "pending", label: "대기", value: 12, unit: "건" }] }]} />
      <RunStrip runHref={(id) => `#${id}`} runs={["a", "b", "c"].map((id) => ({ run_id: id, status: "SUCCESS", started_at: AT, duration_ms: 1000 }))} />
      <AdminAccountsSection session={SESSION} />
    </main>
  );
}
