// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 실패 알림(설계 §3.2 화면 5, §4.6·§8): 서명별 묶음, 첫·마지막 발생, 24시간·전체 횟수, 영향 job, ack 메모, 음소거 기한,
// CANCELED 포함 토글, Telegram 전달 상태. 동작은 `failure.ack`(params.memo)·`failure.mute`(params.hours, 기본 24·최대 168)·
// `failure.unmute`를 서버 목록에 있을 때만 그린다. 자유 텍스트(`sample_message`·`ack.memo`)는 scope에 따라 빠질 수 있다(§10.1).
"use client";

import * as React from "react";
import type { OpsActionTarget, OpsMeta } from "./ops-contract.gen.js";
import type { OpsFailureSignature } from "./ops-contract-pipeline.js";
import { OpsStatusBadge, useOpsStatusRegistry } from "./ops-badges.js";
import { CursorPager } from "./ops-cursor-pager.js";
import { FilterBar, type FilterValues } from "./ops-filter-bar.js";
import { KstTime } from "./ops-time.js";
import {
  OpsActionBar, OpsFacts, OpsGeneratedAt, OpsHeadingBaseContext, OpsLink, OpsScreenAction, OpsScreenFallback, OpsSection, OpsSourceNotice, codeLabel,
  formatCount, opsActionStateKey, opsEmptyMessage, opsHeadingTag, type OpsActionHandlers, type OpsHeadingLevel, type OpsScreenStateProps, identityLabel,
} from "./ops-screen-parts.js";
import { OPS_FAILURE_REASON_LABELS } from "./ops-run-detail.js";
import { Input } from "./input.js";
import { Label } from "./label.js";
import { NativeSelect, NativeSelectOption } from "./native-select.js";
import { OpsActionStateProvider, useOpsActionDraft, useOpsActionEntry, type OpsActionStateStore, type OpsSnapshotVersion } from "./ops-action-state.js";
import { VirtualTable, type ColumnDef } from "./virtual-table.js";
import { cn } from "./utils.js";

export const OPS_MUTE_DEFAULT_HOURS = 24;
export const OPS_MUTE_MAX_HOURS = 168;
/** 음소거 시간 선택지(시간). 최대 168(§4.9). */
export const OPS_MUTE_HOUR_CHOICES: readonly number[] = [1, 3, 6, 12, 24, 48, 72, 168];

export type FailureInboxLinks = {
  signature?: (signature: string) => string;
  run?: (runId: string) => string;
  job?: (jobKey: string) => string;
};

/** 목록 필터. `include_canceled`는 사람이 한 취소(`CANCELED:manual`)를 포함한다(§8). */
export type FailureInboxFilters = { state?: string; include_canceled?: boolean };

export type FailureInboxProps = OpsScreenStateProps & {
  items: OpsFailureSignature[] | null;
  meta?: OpsMeta | null;
  filters: FailureInboxFilters;
  onFiltersChange: (filters: FailureInboxFilters) => void;
  /** cursor 이동(`meta.page.next_cursor`). */
  hasPrev: boolean;
  onFirst: () => void;
  onNext: (cursor: string) => void;
  pageSize?: number;
  pageSizes?: readonly number[];
  onPageSize?: (size: number) => void;
  links?: FailureInboxLinks;
  actions?: OpsActionHandlers;
  /** 동작 상태 저장소. 주면 화면이 다시 mount돼도 진행 중 동작·초안이 남는다. 기본은 화면마다 하나. */
  actionStore?: OpsActionStateStore;
  /** 스냅샷 토큰. 기본은 `meta.generated_at`. 바뀌면 동작 버튼의 반영 대기가 풀린다. 둘 다 없으면 잠그지 않는다. */
  snapshotVersion?: OpsSnapshotVersion;
  jobLabel?: (jobKey: string) => string;
  /** 목록 원천 이름(`meta.sources`). 확인 불가면 빈 목록을 "없음"으로 보이지 않는다. 기본은 없음(앱 원장). */
  listSources?: readonly string[];
  height?: React.CSSProperties["height"];
  className?: string;
};

const NO_SOURCES: readonly string[] = [];
const ALERT_STATES = ["open", "acked", "muted", "resolved"] as const;
const OWN_ACTIONS = ["failure.ack", "failure.mute", "failure.unmute"];

/** ack 메모 최대 길이(code point). 서버도 같은 상한을 둔다고 가정한다(설계 미정). */
export const OPS_ACK_MEMO_MAX_LENGTH = 500;

/** 의도가 확정되지 않았거나 요청 중이면 참 — 그동안 입력을 바꾸면 고정된 params와 화면이 어긋난다. */
function useUnresolved(target: OpsActionTarget, action: string): boolean {
  const [entry] = useOpsActionEntry(opsActionStateKey(target, action));
  return entry.pending || entry.intent !== null;
}

function SignatureActions({ item, handlers }: { item: OpsFailureSignature; handlers?: OpsActionHandlers }) {
  const id = React.useId();
  const target: OpsActionTarget = { kind: "failure_signature", id: item.signature };
  const [memo, setMemo] = useOpsActionDraft(`failure-memo:${item.signature}`, "");
  const [hours, setHours] = useOpsActionDraft(`failure-hours:${item.signature}`, OPS_MUTE_DEFAULT_HOURS);
  const ackBusy = useUnresolved(target, "failure.ack");
  const muteBusy = useUnresolved(target, "failure.mute");
  if (!handlers) return null;
  const find = (action: string) => item.allowed_actions.find((a) => a.action === action);
  const ack = find("failure.ack");
  const mute = find("failure.mute");
  const unmute = find("failure.unmute");
  const trimmedMemo = memo.trim();
  const memoLocked = ackBusy || Boolean(ack?.disabled_reason);
  return (
    <div className="grid gap-2 max-md:[&_:is(input,select)]:min-h-11" data-slot="failure-inbox-actions">
      {ack && (
        <div className="grid gap-1">
          <Label htmlFor={`${id}-memo`} className="text-xs">확인 메모(선택)</Label>
          <div className="flex flex-wrap items-start gap-2">
            <Input id={`${id}-memo`} value={memo} onChange={(event) => setMemo(event.target.value)} className="h-8 w-full max-w-48 min-w-40"
              aria-describedby={`${id}-memo-hint`} autoComplete="off" maxLength={OPS_ACK_MEMO_MAX_LENGTH} disabled={memoLocked} />
            <OpsScreenAction allowed={ack} target={target} handlers={handlers}
              params={trimmedMemo ? { memo: trimmedMemo } : undefined}
              onResult={(response) => { if (response.result === "accepted") setMemo(""); }} />
          </div>
          <p id={`${id}-memo-hint`} className="text-xs text-muted-foreground">
            비밀·개인정보는 적지 마세요. 저장 전에 가립니다.{ackBusy ? " 보내는 중인 요청이 확정될 때까지 고칠 수 없습니다." : ""}
          </p>
        </div>
      )}
      {mute && (
        <div className="flex flex-wrap items-center gap-2">
          <Label htmlFor={`${id}-hours`} className="text-xs">음소거 시간</Label>
          <NativeSelect id={`${id}-hours`} size="sm" value={String(hours)} disabled={muteBusy || Boolean(mute.disabled_reason)}
            onChange={(event) => setHours(Number(event.target.value))}>
            {OPS_MUTE_HOUR_CHOICES.map((choice) => <NativeSelectOption key={choice} value={String(choice)}>{choice}시간</NativeSelectOption>)}
          </NativeSelect>
          <OpsScreenAction allowed={mute} target={target} handlers={handlers} params={{ hours }}
            description={`이 서명의 경보를 ${hours}시간 동안 보내지 않습니다. 발생 횟수는 계속 셉니다.`} />
        </div>
      )}
      {unmute && <OpsScreenAction allowed={unmute} target={target} handlers={handlers} />}
      <OpsActionBar actions={item.allowed_actions} exclude={OWN_ACTIONS} target={target} handlers={handlers} />
    </div>
  );
}

function Delivery({ item }: { item: OpsFailureSignature }) {
  const { delivery } = item;
  if (!delivery) return <span className="text-muted-foreground">—</span>;
  return (
    <span className="grid gap-0.5 text-xs" data-slot="failure-inbox-delivery" data-channel={delivery.channel}>
      <span className="flex flex-wrap items-center gap-1">
        <span className="text-muted-foreground">{delivery.channel === "telegram" ? "Telegram" : delivery.channel}</span>
        <OpsStatusBadge domain="delivery" value={delivery.status} />
      </span>
      {delivery.at && <KstTime value={delivery.at} relative className="text-muted-foreground" />}
      {delivery.error_code && <span className="text-muted-foreground">{codeLabel({}, delivery.error_code, "오류")}</span>}
    </span>
  );
}

export function FailureInbox({ actionStore, snapshotVersion, listSources = NO_SOURCES,
  items, meta, filters, onFiltersChange, hasPrev, onFirst, onNext, pageSize, pageSizes, onPageSize, links, actions,
  jobLabel = identityLabel, height, loading, error, onRetry, className,
}: FailureInboxProps) {
  const registry = useOpsStatusRegistry();
  const columns = React.useMemo<ColumnDef<OpsFailureSignature>[]>(() => [
    { id: "state", header: "상태", cell: ({ row }) => <OpsStatusBadge domain="alert" value={row.original.state} /> },
    {
      id: "signature", header: "서명", size: 208, meta: { rowHeader: true, wrap: true, className: "min-w-52" },
      cell: ({ row }) => {
        const item = row.original;
        return (
          <span className="grid gap-1">
            <OpsLink href={links?.signature?.(item.signature)} className="font-mono text-xs font-medium">{item.signature}</OpsLink>
            <span className="text-xs">{codeLabel(OPS_FAILURE_REASON_LABELS, item.reason, "실패 사유")}</span>
            <span className="flex flex-wrap gap-x-3 text-xs text-muted-foreground">
              {item.step_key && <span>step <code>{item.step_key}</code></span>}
              {item.error_class && <code>{item.error_class}</code>}
              {item.sqlstate && <span>SQLSTATE <code>{item.sqlstate}</code></span>}
              {item.upstream && <span>상위 <code>{item.upstream}</code></span>}
            </span>
            {item.sample_message
              ? <span data-slot="failure-inbox-sample" className="text-xs break-words whitespace-pre-wrap">{item.sample_message}</span>
              : null}
          </span>
        );
      },
    },
    {
      id: "seen", header: "발생",
      cell: ({ row }) => (
        <span className="grid gap-0.5 text-xs whitespace-nowrap">
          <span>처음 <KstTime value={row.original.first_seen_at} relative /></span>
          <span>마지막 <KstTime value={row.original.last_seen_at} relative /></span>
          {row.original.last_run_id && <OpsLink href={links?.run?.(row.original.last_run_id)} className="font-mono text-muted-foreground" label="마지막 실패 실행">마지막 실행</OpsLink>}
        </span>
      ),
    },
    {
      id: "count", header: "24시간 / 전체", meta: { align: "right" },
      cell: ({ row }) => <span className="tabular-nums">{formatCount(row.original.count_24h)} / {formatCount(row.original.count_total)}</span>,
    },
    {
      id: "jobs", header: "영향 job", size: 176, meta: { wrap: true, className: "min-w-32 wrap-anywhere" },
      cell: ({ row }) => (
        <ul className="grid gap-0.5 text-xs">
          {row.original.job_keys.map((key) => <li key={key}><OpsLink href={links?.job?.(key)}>{jobLabel(key)}</OpsLink></li>)}
        </ul>
      ),
    },
    {
      id: "ack", header: "확인·음소거", size: 176, meta: { wrap: true, className: "min-w-40" },
      cell: ({ row }) => {
        const { ack, mute_until: muteUntil } = row.original;
        if (!ack && !muteUntil) return "—";
        return (
          <span className="grid gap-0.5 text-xs" data-slot="failure-inbox-ack">
            {ack && <span>{ack.by} · <KstTime value={ack.at} relative /></span>}
            {ack?.memo && <span data-slot="failure-inbox-memo" className="break-words whitespace-pre-wrap">{ack.memo}</span>}
            {muteUntil && <span>음소거 ~ <KstTime value={muteUntil} /></span>}
          </span>
        );
      },
    },
    { id: "delivery", header: "경보 전달", cell: ({ row }) => <Delivery item={row.original} /> },
    { id: "actions", header: "동작", size: 224, cell: ({ row }) => <SignatureActions item={row.original} handlers={actions} /> },
  ], [links, actions, jobLabel]);

  const filterValues: FilterValues = { state: filters.state, include_canceled: filters.include_canceled };
  const filterBar = (
    <FilterBar label="실패 알림 필터" values={filterValues}
      onChange={(next) => onFiltersChange({
        state: typeof next.state === "string" && next.state ? next.state : undefined,
        include_canceled: next.include_canceled === true,
      })}
      fields={[
        { kind: "select", name: "state", label: "상태", options: ALERT_STATES.map((value) => ({ value, label: registry.get("alert", value).label })) },
        { kind: "toggle", name: "include_canceled", label: "사람이 한 취소 포함" },
      ]} />
  );

  return (
    <OpsActionStateProvider store={actionStore} snapshotVersion={snapshotVersion !== undefined ? snapshotVersion : (meta?.generated_at ?? undefined)}>
    <div data-slot="failure-inbox" className={cn("grid gap-4", className)}>
      {filterBar}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <OpsSourceNotice meta={meta} />
        <OpsGeneratedAt meta={meta} />
      </div>
      {items === null ? (
        <OpsScreenFallback slot="failure-inbox" loading={loading} error={error} onRetry={onRetry} />
      ) : (
        <>
          <VirtualTable columns={columns} data={items} getRowId={(item) => item.signature} ariaLabel="실패 서명 표"
            containerRole="region" containerAriaLabel="실패 서명 표" tableSlot="failure-inbox-table" wrapCells
            virtualized={height !== undefined} height={height} stickyHeader={height !== undefined} estimateRowSize={120}
            rowProps={(item) => ({ "data-state": item.state } as React.ComponentProps<"tr">)}
            emptyMessage={opsEmptyMessage(meta, listSources, "열린 실패가 없습니다.")} />
          <CursorPager hasPrev={hasPrev} nextCursor={meta?.page?.next_cursor} onFirst={onFirst} onNext={onNext}
            pageSize={pageSize} pageSizes={pageSizes} onPageSize={onPageSize} />
        </>
      )}
    </div>
    </OpsActionStateProvider>
  );
}

export type FailureSignatureDetailProps = OpsScreenStateProps & {
  /** 서명 하나(`GET {ops}/failures/{signature}`의 `data` — 목록 항목과 같은 모양). */
  data: OpsFailureSignature | null;
  meta?: OpsMeta | null;
  links?: FailureInboxLinks;
  actions?: OpsActionHandlers;
  actionStore?: OpsActionStateStore;
  snapshotVersion?: OpsSnapshotVersion;
  jobLabel?: (jobKey: string) => string;
  /** 서명 아래에 앱이 붙이는 구역(같은 서명의 최근 실행 목록 등). */
  children?: React.ReactNode;
  /** 화면 제목의 heading 수준(기본 2). 구역 제목은 한 단계 아래다. */
  headingLevel?: OpsHeadingLevel;
  className?: string;
};

/**
 * 실패 서명 하나의 상세(§4.6) — 원인 묘사·발생·영향 job·대표 message·확인/음소거·경보 전달·동작.
 * 목록(`FailureInbox`)과 같은 동작 부품을 쓰므로 ack 메모·음소거 시간 초안과 진행 중 의도가 같은 저장소에 남는다.
 */
export function FailureSignatureDetail({ data, meta, links, actions, actionStore, snapshotVersion, jobLabel = identityLabel,
  children, headingLevel = 2, loading, error, onRetry, className }: FailureSignatureDetailProps) {
  if (!data) {
    return <div data-slot="failure-signature-detail" className={className}><OpsScreenFallback slot="failure-signature-detail" loading={loading} error={error} onRetry={onRetry} /></div>;
  }
  const Title = opsHeadingTag(headingLevel);
  const facts: Array<readonly [string, React.ReactNode]> = [
    ["실패 사유", codeLabel(OPS_FAILURE_REASON_LABELS, data.reason, "실패 사유")],
    ["step", data.step_key ? <code>{data.step_key}</code> : null],
    ["예외", data.error_class ? <code>{data.error_class}</code> : null],
    ["SQLSTATE", data.sqlstate ? <code>{data.sqlstate}</code> : null],
    ["상위 API", data.upstream ? <code>{data.upstream}</code> : null],
    ["처음 발생", <KstTime key="first" value={data.first_seen_at} relative />],
    ["마지막 발생", <KstTime key="last" value={data.last_seen_at} relative />],
    ["발생 횟수", `24시간 ${formatCount(data.count_24h)} · 전체 ${formatCount(data.count_total)}`],
    ["마지막 실행", data.last_run_id ? <OpsLink href={links?.run?.(data.last_run_id)} className="font-mono">{data.last_run_id}</OpsLink> : null],
  ];
  return (
    <OpsHeadingBaseContext.Provider value={headingLevel}>
    <OpsActionStateProvider store={actionStore} snapshotVersion={snapshotVersion !== undefined ? snapshotVersion : (meta?.generated_at ?? undefined)}>
    <div data-slot="failure-signature-detail" data-state={data.state} className={cn("grid gap-4", className)}>
      <header className="grid gap-2">
        <div className="flex flex-wrap items-center gap-3">
          <Title className="font-mono text-lg font-semibold break-all">{data.signature}</Title>
          <OpsStatusBadge domain="alert" value={data.state} />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <OpsSourceNotice meta={meta} />
          <OpsGeneratedAt meta={meta} />
        </div>
      </header>
      <OpsSection title="원인" slot="failure-signature-cause">
        <OpsFacts items={facts} />
        {data.sample_message
          ? <pre data-slot="failure-signature-sample" className="max-h-60 overflow-auto rounded-md bg-muted p-3 text-xs break-words whitespace-pre-wrap">{data.sample_message}</pre>
          : null}
      </OpsSection>
      <OpsSection title="영향 job" slot="failure-signature-jobs">
        {data.job_keys.length
          ? <ul className="grid gap-1 text-sm">{data.job_keys.map((key) => <li key={key}><OpsLink href={links?.job?.(key)}>{jobLabel(key)}</OpsLink></li>)}</ul>
          : <p className="text-sm text-muted-foreground">영향 job이 없습니다.</p>}
      </OpsSection>
      <OpsSection title="확인·경보" slot="failure-signature-alert">
        <OpsFacts items={[
          ["확인", data.ack ? <span key="ack">{data.ack.by} · <KstTime value={data.ack.at} relative /></span> : null],
          ["확인 메모", data.ack?.memo ? <span key="memo" className="whitespace-pre-wrap">{data.ack.memo}</span> : null],
          ["음소거", data.mute_until ? <span key="mute">~ <KstTime value={data.mute_until} /></span> : null],
          ["경보 전달", <Delivery key="delivery" item={data} />],
        ]} />
        <SignatureActions item={data} handlers={actions} />
      </OpsSection>
      {children}
    </div>
    </OpsActionStateProvider>
    </OpsHeadingBaseContext.Provider>
  );
}
