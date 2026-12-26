// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-weather@ab6a2b21010b8e443e5d5e6f12f1fc9f7fc83204 packages/kor-travel-weather-admin/frontend/components/address-refresh.tsx (GPL-3.0-or-later)
// Derived-From: kor-travel-transport@1c52b06a44c97ff1a095e17a637d152e739bc723 packages/kor-travel-transport-admin/frontend/components/address-refresh.tsx
// Modified: 2026-12-15 — 두 관리자 화면의 계약에 맞춰 예약 확인·조회 취소와 반응형 결과표를 독립 구현했다.
"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { z } from "zod";
import { Button } from "./button.js";
import { RefreshCwIcon, MapPinCheckIcon } from "lucide-react";
import { cn } from "./utils.js";
import { VirtualTable, type ColumnDef } from "./virtual-table.js";
import { responseRequestId, withRequestId } from "./request-id.js";
import { ErrorText } from "./request-id-note.js";

const endpoint = "/api/address-refresh";
const timestamp = z.iso.datetime({ offset: true }).nullable();
const count = z.int().nonnegative();
const summarySchema = z.object({
  total: count, due: count, failed: count, refresh_months: z.int().positive(),
  auto_enabled: z.boolean(), configured: z.boolean(), in_progress: z.boolean(),
  manual_cycle: z.boolean(), last_resolved_at: timestamp,
  items: z.array(z.object({
    target_key: z.string().min(1), name: z.string().nullish(),
    stale: z.boolean(), status: z.string().min(1), provider: z.string().nullish(),
    address: z.object({ full: z.string().nullish() }).nullish(),
    error_code: z.string().nullish(),
    resolved_at: timestamp.optional(), next_refresh_at: timestamp.optional(),
  })).max(50),
});

const receiptSchema = z.object({
  runId: z.guid(), replayed: z.boolean(),
  status: z.enum(["NOT_STARTED", "QUEUED", "STARTING", "STARTED", "SUSPENDED", "CANCELING", "CANCELED", "SUCCESS", "FAILURE"]),
});

export type AddressRefreshSummary = z.infer<typeof summarySchema>;
type AddressRow = AddressRefreshSummary["items"][number];
type Receipt = z.infer<typeof receiptSchema>;

const uncertain = "예약 결과를 확인하지 못했습니다. 다시 누르면 같은 요청의 예약 여부를 확인합니다.";
const loadFailure = "주소 갱신 상태를 읽지 못했습니다. 상태 새로고침으로 재시도하세요.";

function reservationMessage(run: Receipt) {
  switch (run.status) {
    case "FAILURE": return "기존 요청의 실행이 실패했습니다. 실행 기록을 확인한 뒤 새 수동 요청으로 재시도할 수 있습니다.";
    case "CANCELED": return "기존 요청의 실행이 취소됐습니다. 실행 기록을 확인한 뒤 새 수동 요청으로 재시도할 수 있습니다.";
    case "SUCCESS": return "이 요청의 실행이 정상 완료되었습니다. 실행 기록에서 결과를 확인하세요.";
    case "CANCELING": return "기존 요청의 실행을 취소하고 있습니다. 실행 기록에서 결과를 확인하세요.";
    default: return (run.replayed ? "기존 요청의 실행을 확인했습니다." : "실행을 예약했습니다.")
      + " 실행 기록에서 주소 갱신 완료 여부를 확인하세요. Daemon이 중지되어 있으면 대기합니다.";
  }
}

function launchFailure(status: number) {
  if (status === 401) return "로그인이 필요합니다.";
  if (status === 403) return "허용되지 않은 요청입니다.";
  if (status === 409) return "주소 갱신이 예약되었거나 처리 중입니다. 잠시 후 같은 요청으로 확인하세요.";
  return uncertain;
}

/** 조회와 예약은 서로의 오류를 지우지 않는다. 예약 확인은 사용자가 다시 누를 때만 한다. */
export function useAddressRefresh() {
  const [summary, setSummary] = useState<AddressRefreshSummary | null>(null);
  const [loadError, setLoadError] = useState("");
  const [launchError, setLaunchError] = useState("");
  const [reservation, setReservation] = useState<Receipt | "pending" | null>(null);
  const busy = reservation === "pending";
  const receipt = busy ? null : reservation;
  const read = useRef<AbortController | null>(null);
  const write = useRef<AbortController | null>(null);
  const intent = useRef<string | null>(null);

  const expire = useCallback((status: number) => {
    read.current?.abort();
    write.current?.abort();
    intent.current = null;
    setSummary(null);
    setReservation(null);
    setLoadError(launchFailure(status));
    setLaunchError("");
  }, []);

  const reload = useCallback(async () => {
    read.current?.abort();
    const request = new AbortController();
    read.current = request;
    try {
      const response = await fetch(endpoint, {
        cache: "no-store", signal: request.signal, redirect: "error",
      });
      if (request.signal.aborted) return;
      if (response.status === 401 || response.status === 403) return expire(response.status);
      if (!response.ok) {
        const message = withRequestId(loadFailure, await responseRequestId(response));
        if (request.signal.aborted) return;
        setSummary(null);
        setLoadError(message);
        return;
      }
      const result = summarySchema.parse(await response.json());
      if (request.signal.aborted) return;
      setSummary(result);
      setLoadError("");
    } catch {
      if (request.signal.aborted) return;
      setSummary(null);
      setLoadError(loadFailure);
    }
  }, [expire]);

  useEffect(() => {
    void reload();
    return () => {
      read.current?.abort();
      write.current?.abort();
      write.current = null;
    };
  }, [reload]);

  async function launch() {
    if (!summary?.configured || write.current) return;
    const request = new AbortController();
    write.current = request;
    const timer = setTimeout(() => {
      if (request.signal.aborted) return;
      request.abort();
      setLaunchError(uncertain);
    }, 35_000);
    let confirmed: Receipt | null = null;
    setReservation("pending");
    setLaunchError("");
    try {
      // 시간 초과·충돌·잘못된 응답은 미확정이다. 실행 ID와 상태를 함께 확인해야 키를 해제한다.
      intent.current ??= crypto.randomUUID();
      const { signal } = request;
      const response = await fetch(endpoint, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ requestId: intent.current }), signal, redirect: "error",
      });
      if (signal.aborted) return;
      if (response.status === 401 || response.status === 403) return expire(response.status);
      if (response.status !== 202) {
        const requestId = await responseRequestId(response);
        if (!signal.aborted) setLaunchError(withRequestId(launchFailure(response.status), requestId));
        return;
      }
      const run = receiptSchema.parse(await response.json());
      if (signal.aborted) return;
      // 두 BFF 모두 아직 시작하지 않은 실행은 같은 키로 다시 예약할 수 있다.
      if (run.status === "NOT_STARTED") {
        setLaunchError(uncertain);
        return;
      }
      intent.current = null;
      confirmed = run;
      if (run.status === "FAILURE" || run.status === "CANCELED") {
        setLaunchError(reservationMessage(run));
      } else {
        void reload();
      }
    } catch {
      if (!request.signal.aborted) setLaunchError(uncertain);
    } finally {
      clearTimeout(timer);
      if (write.current === request) {
        write.current = null;
        setReservation(confirmed);
      }
    }
  }

  return {
    summary, reload, launch, busy, loadError, launchError, runId: receipt?.runId,
    notice: receipt && !launchError ? reservationMessage(receipt) : "",
  };
}

const kst = new Intl.DateTimeFormat("ko-KR", { timeZone: "Asia/Seoul", dateStyle: "medium", timeStyle: "medium" });

function date(value?: string | null) {
  return value ? <time dateTime={value}>{kst.format(new Date(value))}</time> : "미확인";
}

function AddressStatus({ item }: { item: AddressRow }) {
  const stale = item.stale || item.status !== "ok" || Boolean(item.error_code);
  return (
    <div className="flex flex-col items-start gap-1">
      <span className={cn("rounded-kt-control px-2 py-0.5 text-[length:var(--text-kt-2xs)] font-semibold",
        stale ? "bg-kt-warning-tint text-kt-warning" : "bg-kt-success-tint text-kt-success")}>
        {stale ? "재확인 필요" : "정상"}
      </span>
      <span className="text-kt-xs text-kt-text-secondary">
        {item.status !== "ok" && <>{item.status} / </>}{item.provider || "미확인"}
      </span>
      {item.error_code && <span className="text-kt-destructive">{item.error_code}</span>}
    </div>
  );
}

const columns: ColumnDef<AddressRow>[] = [
  { id: "location", header: "위치", enableSorting: false,
    cell: ({ row }) => <span className="font-medium">{row.original.name || row.original.target_key}</span> },
  { id: "address", header: "확인 주소", enableSorting: false,
    cell: ({ row }) => row.original.address?.full || "주소 없음" },
  { id: "status", header: "상태 / 제공자", enableSorting: false,
    cell: ({ row }) => <AddressStatus item={row.original} /> },
  { id: "dates", header: "확인일 / 다음 갱신일", enableSorting: false,
    cell: ({ row }) => <div className="whitespace-nowrap tabular-nums">
      {date(row.original.resolved_at)}<br />
      <span className="text-kt-text-secondary">{date(row.original.next_refresh_at)}</span>
    </div> },
];

function AddressResults({ items }: Pick<AddressRefreshSummary, "items">) {
  return (
    <div className="min-w-0 space-y-3 border-t border-kt-border pt-4">
      <h3 className="text-kt-md font-semibold tracking-tight">최근 주소 확인 결과</h3>
      {items.length ? <>
        <p className="text-kt-xs text-kt-text-secondary">
          최근 확인한 위치를 최대 50개까지 표시합니다. 실패하거나 기한이 지난 주소는 다시 확인해 주세요.
          <span className="sm:hidden"> 표를 좌우로 이동해 확인하세요.</span>
        </p>
        <VirtualTable
          ariaLabel="최근 주소 확인 결과" containerAriaLabel="최근 주소 확인 결과"
          containerRole="region" containerTabIndex={0} virtualized={false} wrapCells
          containerClassName="rounded-kt-control border border-kt-border focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-kt-focus [&_table]:min-w-[40rem] [&_th:first-child]:min-w-[7.5rem] [&_th:nth-child(2)]:min-w-[13rem] [&_th]:bg-kt-surface-subtle [&_tr]:border-kt-border [&_th]:text-kt-text-secondary [&_th]:text-kt-xs [&_td]:text-kt-sm [&_td]:py-3 [&_td]:px-3 [&_th]:px-3 [&_td]:break-words"
          data={items} getRowId={item => item.target_key} columns={columns}
        />
      </> : <p className="text-kt-xs text-kt-text-secondary">아직 확인한 위치가 없습니다.</p>}
    </div>
  );
}

function AddressSummary({ summary }: { summary: AddressRefreshSummary }) {
  return (
    <div className="space-y-2.5">
      <ul className="grid grid-cols-2 gap-y-4 rounded-kt-control bg-kt-surface-subtle py-4 text-kt-xs text-kt-text-secondary tabular-nums sm:grid-cols-4 [&_li]:min-w-0 [&_li]:px-4 [&_li:nth-child(even)]:border-l [&_li]:border-kt-border sm:[&_li+li]:border-l [&_strong]:mt-1 [&_strong]:block [&_strong]:text-kt-lg [&_strong]:font-semibold">
        <li>전체 <strong className="text-kt-text-primary">{summary.total.toLocaleString("ko-KR")}개</strong></li>
        <li>갱신 대상 <strong className="text-kt-brand">{summary.due.toLocaleString("ko-KR")}개</strong></li>
        <li>실패 <strong className={summary.failed ? "text-kt-destructive" : "text-kt-text-primary"}>{summary.failed.toLocaleString("ko-KR")}개</strong></li>
        <li>자동 갱신 <strong className="text-kt-text-primary">{summary.auto_enabled ? "켜짐" : "꺼짐"}</strong></li>
      </ul>
      <p className="text-kt-xs text-kt-text-secondary">최근 정상 확인: {date(summary.last_resolved_at)}
        {summary.in_progress && " · 배치 진행 또는 재개 대기"}
      </p>
      {!summary.configured && <p role="status">VWorld 또는 Kakao 서버 키를 설정해야 실행할 수 있습니다.</p>}
    </div>
  );
}

export interface AddressRefreshPanelProps {
  runHref: (runId: string) => string;
  className?: string;
}

export function AddressRefreshPanel({ runHref, className }: AddressRefreshPanelProps) {
  const { summary, busy, reload, launch, runId, loadError, launchError, notice } = useAddressRefresh();
  return (
    <section aria-label="주소 갱신" data-kt-surface="" data-slot="address-refresh"
      className={cn("min-w-0 space-y-5 rounded-kt-panel border border-kt-border bg-kt-surface-card p-4 text-[length:var(--text-kt-sm)] text-kt-text-primary sm:p-5", className)}>
      <header className="space-y-1.5">
        <h2 className="text-kt-lg font-semibold tracking-tight">주소 갱신</h2>
        <p className="text-kt-xs leading-relaxed text-kt-text-secondary">
          마지막 확인일로부터 {summary?.refresh_months ?? 6}개월마다 VWorld와 Kakao 순으로 주소를 확인합니다. 원본 주소와 관리자 좌표는 유지합니다.
        </p>
      </header>
      {summary ? <AddressSummary summary={summary} />
        : !loadError && !launchError && <p role="status">주소 갱신 상태 확인 중…</p>}
      <div className="flex flex-wrap items-center gap-2">
        <Button className="min-h-11 px-4" loading={busy} disabled={!summary?.configured} onClick={() => void launch()}>
          <MapPinCheckIcon aria-hidden="true" className="size-4" />
          {busy ? "예약 중…" : "전체 주소 수동 갱신"}
        </Button>
        <Button variant="outline" className="min-h-11" onClick={() => void reload()}>
          <RefreshCwIcon aria-hidden="true" className="size-4" />상태 새로고침</Button>
        {runId && <a href={runHref(runId)} target="_blank" rel="noreferrer"
          className="inline-flex min-h-11 items-center px-2 text-kt-xs font-medium text-kt-brand underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-kt-focus">실행 기록 보기 ↗</a>}
      </div>
      {loadError && <p role="alert" className="text-kt-destructive"><ErrorText>{loadError}</ErrorText></p>}
      {launchError && <p role="alert" className="text-kt-destructive"><ErrorText>{launchError}</ErrorText></p>}
      {notice && <p role="status" className="rounded-kt-control bg-kt-surface-subtle px-3 py-2">{notice}</p>}
      {summary && <AddressResults items={summary.items} />}
    </section>
  );
}
