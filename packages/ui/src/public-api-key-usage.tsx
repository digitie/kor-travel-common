// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 외부 키 하나의 사용량. 막은 호출은 색과 함께 빗금과 글자로 구분하고, 막대의 숫자는 아래 표에도 있다.
"use client";

import { useState, type ReactNode } from "react";

import { AdminSectionCard } from "./admin-section-card.js";
import { useOpsQuery } from "./ops-query.js";
import { OpsScreenFallback } from "./ops-screen-parts.js";
import {
  USAGE_DAYS, chartScale, dayText, expiryText, formatCount, keyName, lastUsedText, limitText, usageByDay, usageByRoute,
  type ExternalKey, type ExternalKeyUsage, type UsageDay,
} from "./public-api-key-model.js";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "./table.js";
import { cn } from "./utils.js";

const HATCH = { backgroundImage: "repeating-linear-gradient(135deg, var(--kt-warning) 0 2px, transparent 2px 5px)" };
const HATCHED = "border border-kt-warning bg-kt-warning-tint";
const ROUTE_ROWS = 20;
const blockedText = (count: number) => (count ? formatCount(count) : "–");

function DayChart({ days, perDay, now }: { days: readonly UsageDay[]; perDay: number | null; now: number }) {
  const [picked, setPicked] = useState<number | null>(null);
  const { limit, ticks, top } = chartScale(days, perDay);
  const height = (value: number) => `${(value / top) * 100}%`;
  const last = days.length - 1;
  const shown = days[picked ?? last];
  const name = (index: number) => (index === last ? "오늘" : dayText(days[index]?.day ?? "", now));
  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-xs text-kt-text-secondary">
        <span className="flex flex-wrap gap-x-4 gap-y-1">
          <span className="flex items-center gap-1.5"><span aria-hidden="true" className="size-2.5 rounded-sm bg-kt-brand" />받은 호출</span>
          <span className="flex items-center gap-1.5"><span aria-hidden="true" className={cn("size-2.5 rounded-sm", HATCHED)} style={HATCH} />한도를 넘어 막은 호출(빗금)</span>
        </span>
        {shown && <span aria-hidden="true" className="tabular-nums text-kt-text-primary">{name(picked ?? last)}: 받음 {formatCount(shown.requests)}회, 막음 {formatCount(shown.limited)}회</span>}
      </div>
      {/* 막대의 숫자는 아래 표가 읽어 준다. */}
      <div aria-hidden="true" data-slot="external-key-chart">
        <div className="relative ml-12 h-44" onPointerLeave={() => setPicked(null)}>
          {ticks.map((tick) => (
            <div key={tick} className="absolute inset-x-0 border-t border-kt-border" style={{ bottom: height(tick) }}>
              <span className="absolute -left-12 w-11 -translate-y-1/2 text-right text-xs tabular-nums text-kt-text-secondary">{formatCount(tick)}</span>
            </div>
          ))}
          {limit !== null && (
            <div className="absolute inset-x-0 border-t border-dashed border-kt-text-secondary" style={{ bottom: height(limit) }}>
              <span className="absolute bottom-0.5 left-0 text-xs text-kt-text-secondary">하루 한도</span>
            </div>
          )}
          <div className="absolute inset-0 flex items-end">
            {days.map((day, index) => (
              <div key={day.day} data-day={day.day} className={cn("flex h-full min-w-0 flex-1 flex-col justify-end gap-0.5 px-px", index === picked && "bg-kt-surface-muted")} onPointerEnter={() => setPicked(index)}>
                {day.limited > 0 && <span className={cn("block min-h-1 rounded-t-[3px]", HATCHED)} style={{ ...HATCH, height: height(day.limited) }} />}
                {day.requests > 0 && <span className={cn("block min-h-px bg-kt-brand", !day.limited && "rounded-t-[3px]")} style={{ height: height(day.requests) }} />}
              </div>
            ))}
          </div>
        </div>
        <div className="mt-1 ml-12 flex justify-between text-xs text-kt-text-secondary"><span>{name(0)}</span><span>{name(Math.floor(days.length / 2))}</span><span>오늘</span></div>
      </div>
      <details className="text-sm">
        <summary className="w-fit cursor-pointer text-kt-text-secondary content-center max-md:min-h-11 pointer-coarse:min-h-11">날짜별 숫자 보기</summary>
        <CountTable caption="날짜별 호출 수" head="날짜" rows={days.map((day, index) => ({ key: day.day, name: name(index), ...day })).reverse()} />
      </details>
    </div>
  );
}

function CountTable({ caption, head, rows }: { caption: string; head: string; rows: readonly { key: string; name: ReactNode; requests: number; limited: number }[] }) {
  return (
    <Table aria-label={caption}>
      <TableHeader><TableRow><TableHead>{head}</TableHead><TableHead className="text-right">받은 호출</TableHead><TableHead className="text-right">막은 호출</TableHead></TableRow></TableHeader>
      <TableBody>{rows.map((row) => (
        <TableRow key={row.key}>
          <TableCell className="whitespace-normal wrap-anywhere">{row.name}</TableCell>
          <TableCell className="text-right tabular-nums">{formatCount(row.requests)}</TableCell>
          <TableCell className="text-right tabular-nums">{blockedText(row.limited)}</TableCell>
        </TableRow>
      ))}</TableBody>
    </Table>
  );
}

function Routes({ rows, since }: { rows: readonly ExternalKeyUsage[]; since: string }) {
  const routes = usageByRoute(rows, since);
  if (!routes.length) return <p className="text-sm text-kt-text-secondary">최근 {USAGE_DAYS}일 동안 부른 기록이 없습니다.</p>;
  const rest = routes.length - ROUTE_ROWS;
  return (
    <div className="grid gap-2">
      <CountTable caption="경로별 호출 수" head="경로" rows={routes.slice(0, ROUTE_ROWS).map((route) => ({ key: route.operation, name: <span className="font-mono text-xs">{route.operation}</span>, ...route }))} />
      {rest > 0 && <p className="text-xs text-kt-text-secondary">많이 부른 {ROUTE_ROWS}개만 보입니다. 나머지 {rest}개는 뺐습니다.</p>}
    </div>
  );
}

export function KeyUsage({ item, scopeText, place, actions, load, now }: {
  item: ExternalKey; scopeText: string; place: string; actions: ReactNode; load: (id: string, signal: AbortSignal) => Promise<readonly ExternalKeyUsage[]>; now: number;
}) {
  const query = useOpsQuery(["external-key-usage", item.id, item.today_requests, item.today_limited], (signal) => load(item.id, signal));
  const [kept, setKept] = useState(query.data);
  if (query.data && query.data !== kept) setKept(query.data);
  const rows = query.data ?? kept;
  const days = usageByDay(rows ?? [], now);
  const total = (name: "requests" | "limited") => (rows ? `${formatCount(days.reduce((sum, day) => sum + day[name], 0))}회` : "—");
  const stats: [string, string][] = [
    ["오늘", item.per_day === null ? `${formatCount(item.today_requests)}회` : `${formatCount(item.today_requests)} / ${formatCount(item.per_day)}회`],
    [`최근 ${USAGE_DAYS}일`, total("requests")], [`막은 호출(${USAGE_DAYS}일)`, total("limited")], ["마지막 사용", lastUsedText(item, now)],
  ];
  const fallback = <OpsScreenFallback slot="external-key-usage" loading={query.loading} error={query.failed ? "사용량을 읽지 못했습니다." : null} onRetry={query.retry} />;
  return (
    <div className="grid min-w-0 gap-4">
      <AdminSectionCard title={keyName(item)} actions={actions}
        description={<><span className="font-mono">…{item.key_hint}</span> · {place} · {scopeText} · 만료 {expiryText(item, now)} · {limitText(item)}</>}>
        <dl className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {stats.map(([name, value]) => <div key={name} className="grid content-start gap-0.5"><dt className="text-xs text-kt-text-secondary">{name}</dt><dd className="text-base font-semibold tabular-nums">{value}</dd></div>)}
        </dl>
      </AdminSectionCard>
      <AdminSectionCard title="날짜별 호출" description={`최근 ${USAGE_DAYS}일, 한국 시각 기준입니다. 오늘 숫자는 몇 초 늦을 수 있습니다.`}>
        {rows ? <DayChart days={days} perDay={item.per_day} now={now} /> : fallback}
      </AdminSectionCard>
      <AdminSectionCard title="무엇을 불렀나" description={`최근 ${USAGE_DAYS}일입니다. 주소에 든 번호나 검색어는 남기지 않습니다.`}>
        {rows ? <Routes rows={rows} since={days[0]?.day ?? ""} /> : fallback}
      </AdminSectionCard>
    </div>
  );
}
