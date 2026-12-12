// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 요청 타임라인(`RequestTimeline`, 설계 §3.2 로그·§4.8·§9.3). `request_id` 하나에 묶인 항목을 앱을 가로질러
// 시각순으로 보인다. 부른 앱마다 `meta.sources` 결과를 띠로 보이고, `ok`가 아닌 앱이 있으면 불완전 결과임을
// 분명히 표시한다. 시계 차이는 보정하지 않고 안내만 한다. 요약(`summary`)은 React text로만 그린다.
"use client";

import * as React from "react";
import { ActivityIcon, ArrowDownLeftIcon, ArrowUpRightIcon, FileTextIcon, PlayIcon, type LucideIcon } from "lucide-react";
import { Badge } from "./badge.js";
import { OpsLevelBadge } from "./ops-badges.js";
import type { OpsSourceStatus, OpsTimelineData, OpsTimelineItem } from "./ops-contract.gen.js";
import { OPS_TIMELINE_KIND_LABELS, isPartialSources, sortTimelineItems, type OpsTimelineKind } from "./ops-explorer-model.js";
import { OpsListError, OpsRefLink, OpsSourcesStrip } from "./ops-explorer-parts.js";
import { formatDurationMs, toKstDate } from "./ops-time-format.js";
import { KstTime } from "./ops-time.js";
import { Skeleton } from "./skeleton.js";
import { cn } from "./utils.js";

const KIND_ICON: Readonly<Record<OpsTimelineKind, LucideIcon>> = {
  request: ArrowDownLeftIcon,
  call: ArrowUpRightIcon,
  log: FileTextIcon,
  action: PlayIcon,
  run_event: ActivityIcon,
};

/** 같은 (앱·종류·ref·시각) 항목이 겹쳐도 겹친 횟수로 구분하는 key. 배열 위치를 key로 쓰지 않는다. */
function withStableKeys(items: readonly OpsTimelineItem[]): Array<{ item: OpsTimelineItem; key: string }> {
  const seen = new Map<string, number>();
  return items.map((item) => {
    const base = `${item.app}|${item.kind}|${item.ref}|${item.at}`;
    const n = seen.get(base) ?? 0;
    seen.set(base, n + 1);
    return { item, key: n ? `${base}#${n}` : base };
  });
}

function TimelineRow({ item, firstAt, refHref }: {
  item: OpsTimelineItem;
  firstAt: number | undefined;
  refHref?: (item: OpsTimelineItem) => string | null | undefined;
}) {
  const Icon = KIND_ICON[item.kind] ?? ActivityIcon;
  const at = toKstDate(item.at)?.getTime();
  const offset = at !== undefined && firstAt !== undefined ? at - firstAt : null;
  return (
    <li data-slot="ops-timeline-item" data-kind={item.kind} data-app={item.app} data-level={item.level ?? undefined}
      className="grid grid-cols-[auto_auto_1fr] items-start gap-x-3 gap-y-1 rounded-md border-l-2 border-muted px-2 py-1.5 text-sm">
      <span className="grid text-xs tabular-nums">
        <KstTime value={item.at} />
        <span className="text-muted-foreground" data-slot="ops-timeline-offset">{offset === null ? "—" : `+${formatDurationMs(Math.max(0, offset))}`}</span>
      </span>
      <span className="flex flex-wrap items-center gap-1">
        <Badge variant="outline" data-slot="ops-timeline-app">{item.app}</Badge>
        <span data-slot="ops-timeline-kind" className="inline-flex items-center gap-1 text-xs">
          <Icon aria-hidden="true" className="size-3.5" />{OPS_TIMELINE_KIND_LABELS[item.kind] ?? "기타"}
        </span>
        {item.level && <OpsLevelBadge level={item.level} />}
      </span>
      <span className="grid gap-0.5">
        <span data-slot="ops-timeline-summary" className="break-words whitespace-pre-wrap">{item.summary}</span>
        <OpsRefLink id={item.ref} href={refHref ? () => refHref(item) : undefined} />
      </span>
    </li>
  );
}

function TimelineBody({ data, isLoading, partial, children }: {
  data: OpsTimelineData | null | undefined;
  isLoading?: boolean;
  partial: boolean;
  children: React.ReactNode;
}) {
  if (isLoading && !data) {
    return (
      <div data-slot="ops-timeline-loading" aria-busy="true" className="grid gap-2">
        <Skeleton className="h-6 w-full" /><Skeleton className="h-6 w-full" /><Skeleton className="h-6 w-2/3" />
      </div>
    );
  }
  if (!data) return null;
  if (!data.items.length) {
    return (
      <p data-slot="ops-timeline-empty" className="text-sm text-muted-foreground">
        {partial ? "가져온 앱에는 이 요청 ID로 기록된 항목이 없습니다." : "이 요청 ID로 기록된 항목이 없습니다."}
      </p>
    );
  }
  return <>{children}</>;
}

export type RequestTimelineProps = {
  /** `GET {ops}/timeline/{request_id}`의 `data`. 불러오는 중이면 null. */
  data: OpsTimelineData | null | undefined;
  /** 응답 `meta.sources`(앱별 조회 결과, `name` = 앱). */
  sources?: readonly OpsSourceStatus[] | null;
  isLoading?: boolean;
  isError?: boolean;
  onRetry?: () => void;
  /** 항목의 `ref`로 갈 앱 경로(kind에 따라 run·call·log·action 화면). 없거나 안전하지 않으면 텍스트로 보인다. */
  refHref?: (item: OpsTimelineItem) => string | null | undefined;
  className?: string;
};

export function RequestTimeline({ data, sources, isLoading, isError, onRetry, refHref, className }: RequestTimelineProps) {
  const items = React.useMemo(() => sortTimelineItems(data?.items ?? []), [data]);
  const apps = React.useMemo(() => [...new Set(items.map((item) => item.app))], [items]);
  const partial = isPartialSources(sources);
  const firstAt = items.length ? toKstDate(items[0]?.at)?.getTime() : undefined;
  const keyed = React.useMemo(() => withStableKeys(items), [items]);

  return (
    <section data-slot="ops-request-timeline" data-partial={partial || undefined} aria-label="요청 타임라인"
      className={cn("grid gap-3", className)}>
      {data && (
        <p className="text-sm">
          요청 <span className="font-mono" data-slot="ops-timeline-request-id">{data.request_id}</span>
          <span className="ml-2 text-muted-foreground">항목 {items.length}건 · 앱 {apps.length}곳</span>
        </p>
      )}
      <OpsSourcesStrip sources={sources} label="앱별 조회 결과"
        partialMessage="일부 앱의 기록을 가져오지 못했습니다. 이 타임라인은 불완전합니다." />
      {apps.length > 1 && (
        <p role="note" data-slot="ops-timeline-clock-note" className="text-xs text-muted-foreground">
          앱마다 시계가 조금 다를 수 있습니다. 시각은 각 앱이 기록한 값 그대로이며 보정하지 않습니다.
        </p>
      )}
      {isError && <OpsListError message="요청 타임라인을 불러오지 못했습니다." onRetry={onRetry} />}
      <TimelineBody data={data} isLoading={isLoading} partial={partial}>
        <ol data-slot="ops-timeline-items" className="grid gap-1">
          {keyed.map(({ item, key }) => <TimelineRow key={key} item={item} firstAt={firstAt} refHref={refHref} />)}
        </ol>
      </TimelineBody>
    </section>
  );
}
