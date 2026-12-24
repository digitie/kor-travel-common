// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
// 앱처럼 화면 전용 CSS까지 불러온다. 레이어 밖의 규칙이라 부품의 높이 class를 이긴다.
import "@kor-travel/ui/ops-call-explorer.css";
import { useEffect, useState } from "react";
import { CallExplorer, CursorPager, FailureInbox, OpsScreenFallback, type CallExplorerProps, type OpsCallRecord } from "@kor-travel/ui/ops";
import { createAppErrorPanel } from "@kor-travel/ui/app-error-panel";
import { Button } from "@kor-travel/ui/button";
import { MultiFilterCombobox } from "@kor-travel/ui/filter-combobox";
import { Input } from "@kor-travel/ui/input";
import { NativeSelect } from "@kor-travel/ui/native-select";
import { AdminPasswordSection, ApiCheckSection, AuthEventTable, PublicApiKeyPanel, SecretSettingsForm } from "@kor-travel/ui/settings";

// 모두 지어낸 값이다. 비밀번호 화면은 시험이 가짜 응답으로 채운다.
const AT = "2026-12-23T01:02:03Z";
const RUN = "5f0c1a2b-1111-4222-8333-444455556666";
const call: OpsCallRecord = {
  call_id: "c1", direction: "outbound", target: "places-api", operation: "getPlace", method: "GET", url: "https://api.example/places", status: 200, result_code: "00",
  duration_ms: 812, attempt: 1, started_at: AT, ended_at: AT, request_id: RUN, run_id: RUN,
};
const explorer: CallExplorerProps = {
  fetchOutbound: async () => ({ data: { window_from: AT, window_to: AT, targets: [{ target: "places-api", calls: 4821, errors: 31, p95_ms: 812, last_call_at: AT, quota: { used: 9800, limit: 10_000 } }] } }),
  fetchCalls: async () => ({ items: [call], nextCursor: "next" }),
  fetchInbound: async () => ({ nextCursor: "next", items: [{ request_log_id: "q1", at: AT, route: "/v1/places", method: "GET", status: 503, duration_ms: 40, actor: "operator", error_code: "UPSTREAM_TIMEOUT", request_id: RUN }] }),
  requestHref: () => "#request", runHref: () => "#run", callHref: () => "#call",
};
const fail = async () => { throw new Error("example"); };
const none = () => undefined;
const done = async () => undefined;

const ErrorPanel = createAppErrorPanel({ Button, useRecovery: () => ({ recoverable: false, details: "예시 오류", retry: none, goBack: none }) });
const FilterInput = ({ size: _size, ...props }: Omit<React.ComponentProps<"input">, "size"> & { size?: "sm" }) => <Input {...props} />;
const normalize = (values: readonly string[]) => [...new Set(values)];
/** 좁은 칸에서 칩이 여러 줄로 쌓인 필터. */
function ChipFilter() {
  const [values, setValues] = useState(["하나", "둘", "셋", "넷", "다섯", "여섯", "일곱", "여덟"]);
  return <div className="w-64"><MultiFilterCombobox Input={FilterInput} normalize={normalize} options={[]} values={values} onChange={setValues} ariaLabel="칩 필터" placeholder="검색" /></div>;
}

/** `?failed`면 자료를 읽지 못한 화면이다. "다시 시도" 단추가 나온다. */
export default function Page() {
  const [failed, setFailed] = useState<boolean | null>(null);
  useEffect(() => setFailed(location.search === "?failed"), []);
  if (failed === null) return null;
  if (failed) return (
    <main className="mx-auto grid w-full max-w-5xl grid-cols-[minmax(0,1fr)] gap-6 p-4">
      <h1 className="text-lg font-semibold">자료를 읽지 못한 화면</h1>
      {(["outbound", "calls", "inbound"] as const).map((tab) => <CallExplorer key={tab} defaultTab={tab} fetchOutbound={fail} fetchCalls={fail} fetchInbound={fail} />)}
      <FailureInbox items={null} error="실패 목록을 읽지 못했습니다." onRetry={none} filters={{}} onFiltersChange={none} hasPrev={false} onFirst={none} onNext={none} />
      <OpsScreenFallback slot="example" title="작업을 불러오지 못했습니다" error="잠시 뒤 다시 시도해 주세요." detail="예시 상세" onRetry={none} />
      <ErrorPanel error={new Error("example")} />
      <AdminPasswordSection sessionKey="example" />
    </main>
  );
  return (
    <main className="mx-auto grid w-full max-w-5xl grid-cols-[minmax(0,1fr)] gap-6 p-4">
      <h1 className="text-lg font-semibold">화면 전용 CSS까지 불러온 단추와 입력 칸</h1>
      <form className="flex flex-wrap items-end gap-3">
        {/* 앱이 호출 표 위에 두는 조회 조건. */}
        <label className="grid gap-1 text-xs">공급자<Input name="target" /></label>
        <label className="grid gap-1 text-xs">상태<NativeSelect name="status"><option>전체</option></NativeSelect></label>
        <Button type="button" variant="outline">조회</Button>
        {/* 앱이 크기를 넘겨도 터치 화면에서는 44px이다. 까닭이 있어 작게 두는 방법은 하나다. */}
        <Button type="button" className="h-7">높이를 넘긴 단추</Button>
        <Button type="button" className="min-h-9">최소 높이를 넘긴 단추</Button>
        <Button type="button" size="icon-xs" className="size-6" aria-label="크기를 넘긴 단추">+</Button>
        <Button type="button" className="h-7 pointer-coarse:min-h-0 pointer-coarse:min-w-0" data-small-on-purpose="">작게 둔 단추</Button>
      </form>
      <ChipFilter />
      {(["outbound", "calls", "inbound"] as const).map((tab) => <CallExplorer key={tab} defaultTab={tab} {...explorer} />)}
      <CursorPager hasPrev nextCursor="next" onFirst={none} onNext={none} mode="append" loadedCount={50} />
      <AdminPasswordSection sessionKey="example" />
      <ApiCheckSection sessionKey="example" checks={[{ id: "places", label: "장소 원천" }]} run={done} />
      <SecretSettingsForm title="외부 키" fields={[{ key: "places", label: "장소 원천 키", status: { configured: true, hint: "ab12" }, source: "db", updatedAt: AT }]} onSave={done} onClear={done} />
      <AuthEventTable rows={[{ id: "1", at: AT, type: "login", outcome: "failure", username: "operator", reason: "invalid_credentials", client: "192.0.2.10" }]} />
      <PublicApiKeyPanel keys={[{ id: "1", label: "여행 일정 앱", keyHint: "aaaa01", state: "active", createdAt: AT, scope: "public" }]} onCreate={async () => ({ key: "" })} onRevoke={done} scopeOptions={[{ value: "public", label: "공개 자료 읽기" }]} />
    </main>
  );
}
