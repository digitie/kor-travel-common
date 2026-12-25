// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 데이터셋 상세(parity G8·§3.3, `GET {ops}/datasets/{dataset_key}`): 머리(라벨·key·차원·동작), 탭 "상태·이력"(범위별 상태·
// cursor JSON·진행 중/최근 작업·최근 작업 목록·최근 이벤트), "갱신 정책"(`PolicyEditor`, 문서가 있을 때만), 앱 확장 탭.
// 탭은 앱이 제어할 수 있다(`panel`·`onPanelChange` — URL `panel` 쿼리와 잇는다). 주지 않으면 화면이 쥔다.
"use client";

import * as React from "react";
import type { OpsActionTarget, OpsDatasetDetail, OpsDatasetScope, OpsMeta, OpsWorkItem, OpsWorkItemRef } from "./ops-contract.gen.js";
import { OpsStatusBadge } from "./ops-badges.js";
import { KstTime } from "./ops-time.js";
import {
  OpsActionBar, OpsGeneratedAt, OpsHeadingBaseContext, OpsLink, OpsScreenFallback, OpsSection, OpsSourceNotice, formatCount, opsHeadingTag,
  type OpsActionHandlers, type OpsHeadingLevel, type OpsScreenStateProps,
} from "./ops-screen-parts.js";
import { OpsActionStateProvider, type OpsActionStateStore, type OpsSnapshotVersion } from "./ops-action-state.js";
import { JsonModal } from "./ops-json.js";
import { RefreshActions } from "./ops-dataset-freshness.js";
import { PolicyEditor } from "./ops-policy-editor.js";
import { Button } from "./button.js";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./tabs.js";
import { cn } from "./utils.js";

export type DatasetDetailLinks = {
  workItem?: (ref: OpsWorkItemRef) => string;
  run?: (runId: string) => string;
  issues?: (datasetKey: string) => string;
};

export type DatasetDetailPanel = { key: string; label: string; render: () => React.ReactNode };

export type DatasetDetailProps = OpsScreenStateProps & {
  data: OpsDatasetDetail | null;
  meta?: OpsMeta | null;
  /** 선택한 탭(`history`·`policy`·확장 key). 주면 제어 모드. */
  panel?: string;
  onPanelChange?: (panel: string) => void;
  links?: DatasetDetailLinks;
  actions?: OpsActionHandlers;
  actionStore?: OpsActionStateStore;
  snapshotVersion?: OpsSnapshotVersion;
  /** 앱 확장 탭(예: fixture 미리보기). */
  extraPanels?: readonly DatasetDetailPanel[];
  /** 닫기 버튼(상세 drawer). */
  onClose?: () => void;
  /** 저장 뒤 앱이 다시 읽을 때. */
  onPolicySaved?: () => void;
  headingLevel?: OpsHeadingLevel;
  className?: string;
};

function refOf(item: OpsWorkItem): OpsWorkItemRef {
  return { kind: item.kind, item_id: item.item_id, status: item.status, label: item.label ?? null };
}

function ScopeCursor({ scope }: { scope: OpsDatasetScope }) {
  const [open, setOpen] = React.useState(false);
  if (!scope.cursor) return <span className="text-muted-foreground">—</span>;
  return (
    <>
      <Button variant="outline" size="sm" className="max-md:min-h-11" onClick={() => setOpen(true)} aria-label={`${scope.label} cursor JSON 보기`}>cursor</Button>
      {open && <JsonModal value={scope.cursor} title={`${scope.label} cursor`} open onOpenChange={setOpen} />}
    </>
  );
}

function ScopesTable({ scopes }: { scopes: readonly OpsDatasetScope[] }) {
  if (!scopes.length) return <p className="text-sm text-muted-foreground">범위 상태가 없습니다.</p>;
  return (
    <div className="overflow-x-auto">
      <table data-slot="dataset-detail-scopes" className="w-full text-sm break-keep whitespace-nowrap [&_:is(td,th):not(:first-child)]:pl-3">
        <thead className="text-left text-xs text-muted-foreground">
          <tr><th scope="col">범위</th><th scope="col">상태</th><th scope="col">마지막 성공</th><th scope="col">마지막 실패</th><th scope="col">재호출 가능</th><th scope="col" className="text-right">연속 실패</th><th scope="col">cursor</th></tr>
        </thead>
        <tbody>
          {scopes.map((scope) => (
            <tr key={scope.key} data-scope={scope.key} className="border-t border-kt-border">
              <th scope="row" className="min-w-28 py-1.5 text-left font-normal whitespace-normal">{scope.label}</th>
              <td><OpsStatusBadge domain="freshness" value={scope.state} /></td>
              <td><KstTime value={scope.last_success_at} relative className="text-xs" /></td>
              <td><KstTime value={scope.last_failure_at} relative className={cn("text-xs", scope.last_failure_at && "text-destructive")} /></td>
              <td><KstTime value={scope.eligible_after ?? null} relative className="text-xs" /></td>
              <td className={cn("text-right tabular-nums", scope.consecutive_failures > 0 && "font-medium text-destructive")}>{formatCount(scope.consecutive_failures)}</td>
              <td><ScopeCursor scope={scope} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function RecentWorkItems({ items, href }: { items: readonly OpsWorkItem[]; href?: (ref: OpsWorkItemRef) => string }) {
  if (!items.length) return <p className="text-sm text-muted-foreground">최근 작업이 없습니다.</p>;
  return (
    <ul data-slot="dataset-detail-work-items" className="grid gap-1.5 text-sm">
      {items.map((item) => (
        <li key={`${item.kind}:${item.item_id}`} className="flex flex-wrap items-center gap-2">
          <OpsLink href={href?.(refOf(item))} className="font-mono text-xs">{item.label ?? `${item.kind}:${item.item_id.slice(0, 8)}`}</OpsLink>
          <OpsStatusBadge domain="work_item" value={item.status} />
          <KstTime value={item.created_at} relative className="text-xs text-muted-foreground" />
          {item.error?.message && <span className="text-xs text-destructive">{item.error.message}</span>}
        </li>
      ))}
    </ul>
  );
}

function RecentEvents({ events }: { events: OpsDatasetDetail["recent_events"] }) {
  if (!events.length) return <p className="text-sm text-muted-foreground">최근 이벤트가 없습니다.</p>;
  return (
    <ul data-slot="dataset-detail-events" className="grid gap-1.5 text-sm">
      {events.map((event) => (
        <li key={event.log_id} className="grid gap-0.5" data-level={event.level}>
          <span className="flex flex-wrap items-center gap-2">
            <OpsStatusBadge domain="log_level" value={event.level} />
            <KstTime value={event.at} className="text-xs text-muted-foreground" />
            <code className="text-xs">{event.event}</code>
          </span>
          {event.message && <span className="text-xs break-keep wrap-anywhere">{event.message}</span>}
        </li>
      ))}
    </ul>
  );
}

function CurrentRef({ label, slot, item, href }: { label: string; slot: string; item: OpsWorkItemRef; href?: (ref: OpsWorkItemRef) => string }) {
  return (
    <span className="flex flex-wrap items-center gap-2" data-slot={slot}>
      <span className="text-muted-foreground">{label}</span>
      <OpsLink href={href?.(item)} className="font-mono text-xs">{item.label ?? item.item_id}</OpsLink>
      <OpsStatusBadge domain="work_item" value={item.status} />
    </span>
  );
}

function DetailHeader({ data, meta, links, actions, onClose, headingLevel }: {
  data: OpsDatasetDetail;
  meta?: OpsMeta | null;
  links?: DatasetDetailLinks;
  actions?: OpsActionHandlers;
  onClose?: () => void;
  headingLevel: OpsHeadingLevel;
}) {
  const Title = opsHeadingTag(headingLevel);
  const { item } = data;
  const dimensions = item.dimensions ?? [];
  const openIssues = item.issues?.open_count ?? 0;
  const target: OpsActionTarget = { kind: "dataset", id: item.dataset_key };
  return (
    <header className="grid gap-2">
      <div className="flex flex-wrap items-center gap-3">
        <Title className="text-xl font-semibold">{item.label}</Title>
        <code className="text-xs text-muted-foreground">{item.dataset_key}</code>
        <OpsStatusBadge domain="freshness" value={item.state} />
        {onClose && <Button variant="outline" size="sm" className="ml-auto" onClick={onClose}>닫기</Button>}
      </div>
      {dimensions.length > 0 && (
        <dl data-slot="dataset-detail-dimensions" className="flex flex-wrap gap-x-4 gap-y-1 text-xs">
          {dimensions.map((d) => (
            <span key={d.key} className="flex max-w-full gap-1"><dt className="shrink-0 text-muted-foreground">{d.label}</dt><dd className="min-w-0 font-mono wrap-anywhere">{d.value ?? "—"}</dd></span>
          ))}
        </dl>
      )}
      {openIssues > 0 && (
        <OpsLink href={links?.issues?.(item.dataset_key)} className="text-sm text-destructive">열린 이슈 {formatCount(openIssues)}건</OpsLink>
      )}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <OpsSourceNotice meta={meta} />
        <OpsGeneratedAt meta={meta} />
      </div>
      {actions && (
        <div className="grid gap-2">
          <RefreshActions item={item} handlers={actions} />
          <OpsActionBar actions={item.allowed_actions} exclude={["dataset.refresh", "dataset.policy_update"]} target={target} handlers={actions} />
        </div>
      )}
    </header>
  );
}

function HistoryPanel({ data, links }: { data: OpsDatasetDetail; links?: DatasetDetailLinks }) {
  const { item } = data;
  return (
    <>
      <OpsSection title="범위별 상태" slot="dataset-detail-scope-section">
        <ScopesTable scopes={data.scopes} />
      </OpsSection>
      {(item.active_work_item || item.latest_work_item) && (
        <OpsSection title="진행 중·최근 작업" slot="dataset-detail-current">
          <div className="grid gap-1 text-sm">
            {item.active_work_item && <CurrentRef label="진행 중" slot="dataset-detail-active" item={item.active_work_item} href={links?.workItem} />}
            {item.latest_work_item && <CurrentRef label="최근 종료" slot="dataset-detail-latest" item={item.latest_work_item} href={links?.workItem} />}
          </div>
        </OpsSection>
      )}
      <OpsSection title="최근 작업" slot="dataset-detail-work-item-section">
        <RecentWorkItems items={data.recent_work_items} href={links?.workItem} />
      </OpsSection>
      <OpsSection title="최근 이벤트" slot="dataset-detail-event-section">
        <RecentEvents events={data.recent_events} />
      </OpsSection>
    </>
  );
}

/** 탭 선택: 제어 모드(`panel`)면 그 값, 아니면 화면 상태. 없는 탭은 상태·이력. */
function useDetailPanel(keys: readonly string[], panel: string | undefined, onPanelChange: ((panel: string) => void) | undefined) {
  const [ownPanel, setOwnPanel] = React.useState("history");
  const requested = panel ?? ownPanel;
  const current = keys.includes(requested) ? requested : "history";
  const change = (next: string) => {
    if (panel === undefined) setOwnPanel(next);
    onPanelChange?.(next);
  };
  return [current, change] as const;
}

function DetailTabs({ data, links, actions, extraPanels, panel, onPanelChange, onPolicySaved }: {
  data: OpsDatasetDetail;
  links?: DatasetDetailLinks;
  actions?: OpsActionHandlers;
  extraPanels: readonly DatasetDetailPanel[];
  panel?: string;
  onPanelChange?: (panel: string) => void;
  onPolicySaved?: () => void;
}) {
  const { item, policy_document: policy } = data;
  const keys = ["history", ...(policy ? ["policy"] : []), ...extraPanels.map((p) => p.key)];
  const [current, change] = useDetailPanel(keys, panel, onPanelChange);
  const target: OpsActionTarget = { kind: "dataset", id: item.dataset_key };
  const policyAllowed = item.allowed_actions.find((a) => a.action === "dataset.policy_update" && !a.dry_run) ?? null;
  return (
    <Tabs value={current} onValueChange={change}>
      <TabsList>
        <TabsTrigger value="history">상태·이력</TabsTrigger>
        {policy && <TabsTrigger value="policy">갱신 정책</TabsTrigger>}
        {extraPanels.map((p) => <TabsTrigger key={p.key} value={p.key}>{p.label}</TabsTrigger>)}
      </TabsList>
      <TabsContent value="history" className="grid gap-4" data-panel="history">
        <HistoryPanel data={data} links={links} />
      </TabsContent>
      {policy && (
        // 탭을 옮겨도 저장하지 않은 초안을 잃지 않게 늘 mount하고 보이지만 않게 한다.
        <TabsContent value="policy" data-panel="policy" forceMount hidden={current !== "policy"}>
          <PolicyEditor key={item.dataset_key} documentKey={item.dataset_key} document={policy} target={target}
            handlers={actions} allowed={policyAllowed} onSaved={onPolicySaved} />
        </TabsContent>
      )}
      {extraPanels.map((p) => (
        <TabsContent key={p.key} value={p.key} data-panel={p.key}>{current === p.key ? p.render() : null}</TabsContent>
      ))}
    </Tabs>
  );
}

export function DatasetDetail({
  data, meta, panel, onPanelChange, links, actions, actionStore, snapshotVersion, extraPanels = [], onClose, onPolicySaved,
  headingLevel = 2, loading, error, onRetry, className,
}: DatasetDetailProps) {
  if (!data) {
    return <div data-slot="dataset-detail" className={className}><OpsScreenFallback slot="dataset-detail" loading={loading} error={error} onRetry={onRetry} /></div>;
  }
  const version = snapshotVersion !== undefined ? snapshotVersion : (meta?.generated_at ?? undefined);
  return (
    <OpsHeadingBaseContext.Provider value={headingLevel}>
    <OpsActionStateProvider store={actionStore} snapshotVersion={version}>
    <div data-slot="dataset-detail" className={cn("grid gap-4", className)}>
      <DetailHeader data={data} meta={meta} links={links} actions={actions} onClose={onClose} headingLevel={headingLevel} />
      <DetailTabs data={data} links={links} actions={actions} extraPanels={extraPanels} panel={panel} onPanelChange={onPanelChange}
        onPolicySaved={onPolicySaved} />
    </div>
    </OpsActionStateProvider>
    </OpsHeadingBaseContext.Provider>
  );
}
