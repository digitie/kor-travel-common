// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 앱 정의 상태 패널(`OpsStatusPanel`, parity §3.4 G9) — outbox 적체·보존 dry-run·큐 센서처럼 앱마다 다른 운영 요약을
// 같은 카드 모양으로 보인다. 값·임계·tone은 앱 서버가 정하고 화면은 그대로 그린다. 값이 null이면 "확인 불가"다.
"use client";

import * as React from "react";
import { CircleCheckIcon, CircleHelpIcon, CircleXIcon, TriangleAlertIcon } from "lucide-react";
import type { OpsMeta, OpsPanelMetric, OpsStatusPanel } from "./ops-contract.gen.js";
import { OpsStatusBadge } from "./ops-badges.js";
import { JsonModal } from "./ops-json.js";
import { occurrenceKeys } from "./ops-work-items.js";
import { KstTime } from "./ops-time.js";
import {
  OpsGeneratedAt, OpsHeadingBaseContext, OpsScreenFallback, OpsSourceNotice, formatCount, opsHeadingTag,
  type OpsHeadingLevel, type OpsScreenStateProps,
} from "./ops-screen-parts.js";
import type { OpsTone } from "./ops-status.js";
import { Button } from "./button.js";
import { cn } from "./utils.js";

export type OpsStatusPanelsProps = OpsScreenStateProps & {
  items: OpsStatusPanel[] | null;
  meta?: OpsMeta | null;
  /** 카드 제목의 heading 수준. 기본은 둘러싼 화면 제목(`OpsHeadingBaseContext`)보다 한 단계 아래. */
  headingLevel?: OpsHeadingLevel;
  className?: string;
};

const TONE_TEXT: Readonly<Record<OpsTone, string>> = {
  neutral: "",
  info: "text-kt-info",
  success: "text-kt-success",
  warning: "text-kt-warning",
  destructive: "text-destructive",
};

function formatMetric(metric: OpsPanelMetric): string {
  if (metric.value === null) return "확인 불가";
  const value = Number.isInteger(metric.value)
    ? formatCount(metric.value)
    : metric.value.toLocaleString("ko-KR", { maximumFractionDigits: 2 });
  return metric.unit ? `${value} ${metric.unit}` : value;
}

const STATES = {
  error: { order: 0, label: "장애", color: "text-destructive", Icon: CircleXIcon },
  warning: { order: 1, label: "주의", color: "text-kt-warning", Icon: TriangleAlertIcon },
  unknown: { order: 2, label: "확인 불가", color: "text-muted-foreground", Icon: CircleHelpIcon },
  ok: { order: 3, label: "정상", color: "text-kt-success", Icon: CircleCheckIcon },
} as const;

function PanelSummary({ panels }: { panels: OpsStatusPanel[] }) {
  const counts = { error: 0, warning: 0, unknown: 0, ok: 0 };
  for (const panel of panels) counts[panel.state]++;
  return (
    <ul aria-label="상태별 서비스 수" className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-kt-border bg-kt-border sm:grid-cols-4">
      {(["error", "warning", "unknown", "ok"] as const).map(state => {
        const { label, color, Icon } = STATES[state];
        return <li key={state} className="flex items-center gap-2 bg-background px-3 py-3 md:px-4">
          <Icon className={counts[state] ? color : "text-muted-foreground"} size={17} aria-hidden="true" />
          <span className="text-sm font-medium">{label} <span className="sr-only">서비스</span></span>
          <strong className="ml-auto text-xl tabular-nums">{formatCount(counts[state])}</strong>
        </li>;
      })}
    </ul>
  );
}

function Panel({ panel, headingLevel }: { panel: OpsStatusPanel; headingLevel: number }) {
  const [open, setOpen] = React.useState(false);
  const [expanded, setExpanded] = React.useState(false);
  const regionId = React.useId();
  const Heading = opsHeadingTag(headingLevel);
  const metrics = panel.metrics ?? [];
  const notes = panel.notes ?? [];
  return (
    <li data-slot="ops-status-panel" data-key={panel.key} data-state={panel.state} className="grid content-start gap-2 rounded-lg border border-kt-border p-3">
      <div className="flex flex-wrap items-center gap-2">
        <Heading className="text-sm font-medium">{panel.label}</Heading>
        <OpsStatusBadge domain="panel" value={panel.state} />
        <span className="ml-auto text-xs text-muted-foreground">
          {panel.checked_at ? <>확인 <KstTime value={panel.checked_at} relative /></> : "확인 시각 없음"}
        </span>
      </div>
      {Boolean(metrics.length || notes.length || panel.details) && (
        <button type="button" className="flex min-h-10 max-md:min-h-11 pointer-coarse:min-h-11 items-center justify-between rounded-md text-left text-sm text-muted-foreground hover:text-foreground"
          aria-label={[expanded ? "상세 접기" : "상세 보기", panel.label].join(" ")} aria-expanded={expanded} aria-controls={regionId} onClick={() => setExpanded(value => !value)}>
          <span>{expanded ? "상세 접기" : "상세 보기"}</span>
          <span className="text-lg" aria-hidden="true">{expanded ? "−" : "+"}</span>
        </button>
      )}
      <div id={regionId} hidden={!expanded}>
      {metrics.length > 0 && (
        <dl className="grid grid-cols-[1fr_max-content] gap-x-4 gap-y-1 text-sm">
          {metrics.map((metric) => (
            <React.Fragment key={metric.key}>
              <dt className="text-muted-foreground">{metric.label}</dt>
              <dd data-slot="ops-status-panel-metric" data-key={metric.key} data-tone={metric.tone ?? undefined}
                className={cn("text-right tabular-nums", metric.value === null ? "text-muted-foreground" : metric.tone ? TONE_TEXT[metric.tone] : "")}>
                {formatMetric(metric)}
              </dd>
            </React.Fragment>
          ))}
        </dl>
      )}
      {notes.length > 0 && (
        <ul data-slot="ops-status-panel-notes" className="grid gap-0.5 text-xs text-muted-foreground">
          {occurrenceKeys(notes).map(([key, note]) => <li key={key}>{note}</li>)}
        </ul>
      )}
      {panel.details && (
        <>
          <Button variant="outline" size="sm" className="justify-self-start" onClick={() => setOpen(true)}>JSON 보기</Button>
          {open && <JsonModal value={panel.details} title={`${panel.label} JSON`} open onOpenChange={setOpen} />}
        </>
      )}
      </div>
    </li>
  );
}

export function OpsStatusPanels({ items, meta, headingLevel, loading, error, onRetry, className }: OpsStatusPanelsProps) {
  const base = React.useContext(OpsHeadingBaseContext);
  const level = headingLevel ?? base + 1;
  return (
    <div data-slot="ops-status-panels" className={cn("grid gap-3", className)}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <OpsSourceNotice meta={meta} />
        <OpsGeneratedAt meta={meta} />
      </div>
      {items === null ? (
        <OpsScreenFallback slot="ops-status-panels" loading={loading} error={error} onRetry={onRetry} />
      ) : items.length ? (
        <>
        <PanelSummary panels={items} />
        <ul className="grid items-start gap-3 md:grid-cols-2 xl:grid-cols-3">
          {[...items].sort((a, b) => STATES[a.state].order - STATES[b.state].order).map((panel) => <Panel key={panel.key} panel={panel} headingLevel={level} />)}
        </ul>
        </>
      ) : (
        <p className="text-sm text-muted-foreground">표시할 상태 패널이 없습니다.</p>
      )}
    </div>
  );
}
