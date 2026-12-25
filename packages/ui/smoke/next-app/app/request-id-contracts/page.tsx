// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useSyncExternalStore } from "react";
import { AdminAlert, AlertDescription, AlertTitle } from "@kor-travel/ui/admin-feedback";
import { AdminShell, AdminPageTitle } from "@kor-travel/ui/admin-shell";
import { AppMenu } from "@kor-travel/ui/app-menu";
import { Button } from "@kor-travel/ui/button";
import { createErrorHumanizer, errorFactsFromBody } from "@kor-travel/ui/human-error";
import { InlineError } from "@kor-travel/ui/inline-error";
import { OpsScreenFallback } from "@kor-travel/ui/ops";
import { publicRequestId, withRequestId } from "@kor-travel/ui/request-id";
import { ErrorText, RequestIdNote } from "@kor-travel/ui/request-id-note";

const ID = "0199c7a2-4b1e-7d53-9c0a-6f2e8b5d1a44";
const humanize = createErrorHumanizer({ read: (error) => errorFactsFromBody(503, JSON.stringify(error)) });

function PublicError({ status, children }: { status: number; children: string }) {
  const id = publicRequestId(status, ID);
  return <div role="alert" className="grid justify-items-start gap-1 rounded-kt-panel border border-kt-border bg-kt-surface-card p-4 text-kt-sm"><p>{children}</p>{id && <RequestIdNote id={id} />}</div>;
}

const never = () => () => {};
const heading = "text-kt-sm font-semibold";

/** 요청 번호가 보이는 자리. 탭 제목도 셸이 정한다. */
export default function RequestIdContracts() {
  const spaces = useSyncExternalStore(never, () => location.search === "?spaces", () => false);
  return (
    <AdminShell area="날씨" title="홈" brand="kor-travel-weather" menu={<AppMenu pathname="/request-id-contracts" groups={[{ id: "a", items: [{ id: "x", label: "수집 상태", href: "/request-id-contracts" }] }]} />}>
      <AdminPageTitle title={spaces ? "시청  앞\n광장" : "수집 상태"} />
      <div className="grid max-w-3xl gap-6 p-4">
        <section className="grid gap-2"><h2 className={heading}>화면을 불러오지 못했을 때</h2>
          <OpsScreenFallback slot="sample" onRetry={() => undefined} title="수집 목록을 불러오지 못했습니다" error={withRequestId("서버가 응답하지 않습니다. 잠시 뒤 다시 시도하세요.", ID)} /></section>
        <section className="grid gap-2"><h2 className={heading}>폼에서 저장하지 못했을 때</h2>
          <AdminAlert variant="destructive"><AlertTitle>저장하지 못했습니다</AlertTitle><AlertDescription><ErrorText>{withRequestId("다른 사람이 먼저 바꿨습니다. 새로 불러온 뒤 다시 저장하세요.", ID)}</ErrorText></AlertDescription></AdminAlert>
          <Button className="w-fit" variant="outline">다시 불러오기</Button></section>
        <section className="grid gap-2"><h2 className={heading}>원문까지 보이는 관리 도구</h2>
          <InlineError error={humanize({ detail: "뒤쪽 서비스가 답하지 않았습니다.", request_id: ID }, "백업")} /></section>
        <section className="grid gap-2"><h2 className={heading}>공개 화면, 서버 오류</h2>
          <PublicError status={503}>지금은 정보를 불러올 수 없습니다. 잠시 뒤 다시 시도해 주세요.</PublicError></section>
        <section className="grid gap-2"><h2 className={heading}>공개 화면, 입력이 틀렸을 때</h2>
          <PublicError status={422}>출발지와 도착지가 같습니다. 다른 곳을 골라 주세요.</PublicError></section>
      </div>
    </AdminShell>
  );
}
