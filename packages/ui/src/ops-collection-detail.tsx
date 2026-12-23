// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 수집 하나의 설명: 간격과 시각(지금·추천·기본값), 자료 설명과 링크, 호출과 부하, 바꾼 기록.
"use client";

import { ExternalLink } from "lucide-react";
import type { ReactNode } from "react";
import type { OpsCollectionDetail, OpsCollectionLink } from "./ops-contract.js";
import { AdminSectionCard } from "./admin-section-card.js";
import { Button } from "./button.js";
import { formatSize, formatSpan, formatWhen } from "./ops-collection-model.js";
import { CollectionRecords, CronText, LastRun, LockedReason, NextRun } from "./ops-collection-parts.js";
import { opsSafeHref } from "./ops-screen-parts.js";
import { cn } from "./utils.js";

const LIST = "grid gap-x-4 gap-y-1 text-sm sm:grid-cols-[8.5rem_minmax(0,1fr)] sm:gap-y-3";
const muted = (text: string) => <span className="text-kt-text-secondary">{text}</span>;

function Item({ name, children }: { name: string; children: ReactNode }) {
  return <><dt className="text-kt-text-secondary">{name}</dt><dd className="mb-2 min-w-0 break-keep wrap-anywhere sm:mb-0">{children}</dd></>;
}

function External({ link, label, none }: { link: OpsCollectionLink; label: string; none: string }) {
  const href = opsSafeHref(link.url);
  if (link.state !== "url" || !href) return muted(link.state === "not_required" ? none : "확인 필요");
  return <a href={href} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-kt-brand underline underline-offset-4">{label}<ExternalLink aria-label="새 창" className="size-3.5 shrink-0" /></a>;
}

export function CollectionDetailView({ detail, now, onEdit }: {
  detail: OpsCollectionDetail;
  now: number;
  /** 바꿀 수 있을 때만 준다. cron을 주면 그 값으로 채워 연다. */
  onEdit?: (cron?: string) => void;
}) {
  const { collection: item, about } = detail;
  const { quota } = about;
  const usual = (field: string) => detail.usual.find((entry) => entry.field === field);
  const seconds = usual("seconds");
  const memory = usual("peak_rss_bytes");
  const compared = item.crowded_runs !== null && detail.recommended_crowded_runs !== null && !item.matches_recommended
    ? `많이 겹치는 회차 하루 ${item.crowded_runs}번 → ${detail.recommended_crowded_runs}번` : null;
  const boxes: { name: string; view: typeof item.current; note: ReactNode; best?: boolean }[] = [
    { name: "지금", view: item.current, note: <>다음 실행 <NextRun item={item} now={now} /></> },
    { name: "추천", view: item.recommended, note: compared ?? (item.matches_recommended ? "지금과 같음" : null), best: true },
    { name: "기본값", view: item.default, note: "코드에 적힌 값" },
  ];
  const quotaText = { known: null, not_required: "한도 없음", to_confirm: "확인 필요", none: "—" }[quota.state];
  return (
    <>
      <AdminSectionCard title="간격과 시각" contentClassName="grid gap-4"
        actions={onEdit ? <Button size="sm" onClick={() => onEdit()}>다르게 바꾸기</Button> : item.edit.locked_reason ? <LockedReason reason={item.edit.locked_reason} /> : undefined}>
        <div className="grid gap-3 sm:grid-cols-3">
          {boxes.map(({ name, view, note, best }) => (
            <div key={name} className={cn("grid content-start gap-1 rounded-kt-control border p-3", best ? "border-kt-info bg-kt-info-tint" : "border-kt-border")}>
              <span className="text-xs text-kt-text-secondary">{name}</span>
              <span className="text-sm font-medium"><CronText view={view} /></span>
              {note && <span className="text-xs text-kt-text-secondary">{note}</span>}
              {best && onEdit && !item.matches_recommended && <Button variant="outline" size="sm" className="mt-1 w-fit" onClick={() => onEdit(item.recommended.cron)}>추천대로 바꾸기</Button>}
            </div>
          ))}
        </div>
        <p className="text-sm break-keep"><span className="text-kt-text-secondary">추천 근거: </span>{item.recommended.reason}{item.recommended.decided_by_owner && " (소유자가 정함)"}</p>
        {!item.applied && <p className="text-sm text-kt-warning">저장한 주기를 아직 반영하지 못했습니다. 몇 분 안에 다시 시도합니다.</p>}
        {item.problem && <p className="text-sm text-kt-warning">{item.problem}</p>}
      </AdminSectionCard>
      <div className="grid items-start gap-5 lg:grid-cols-2">
        <AdminSectionCard title="자료 설명">
          <dl className={LIST}>
            <Item name="종류">{item.kind_label}</Item>
            <Item name={item.kind === "internal" ? "하는 일" : "받는 내용"}>{item.provides}</Item>
            {item.kind !== "internal" && <>
              <Item name="데이터 출처">{about.source ?? muted("확인 필요")}</Item>
              <Item name="원천 갱신">{about.source_update ?? muted("확인 필요")}</Item>
              <Item name="이용 조건">{about.terms ?? muted("확인 필요")}</Item>
              <Item name="이용 신청"><External link={about.apply} label="신청 페이지" none="신청 필요 없음" /></Item>
              <Item name="자료 설명"><External link={about.docs} label="기관의 설명 페이지" none="—" /></Item>
            </>}
          </dl>
        </AdminSectionCard>
        <AdminSectionCard title="호출과 부하">
          <dl className={LIST}>
            {item.kind !== "internal" && <>
              <Item name="하루 호출 한도">{quota.daily_limit === null ? muted(quotaText ?? "확인 필요") : <>{quota.daily_limit.toLocaleString("ko-KR")}번 {muted("(원천이 정한 값)")}</>}</Item>
              {quota.daily_share !== null && <Item name="이 수집의 몫">{quota.daily_share.toLocaleString("ko-KR")}번</Item>}
              {detail.calls_yesterday !== null && <Item name="어제 쓴 호출">{detail.calls_yesterday.toLocaleString("ko-KR")}번</Item>}
            </>}
            {item.edit.min_interval_seconds !== null && <Item name="가장 짧은 간격">{formatSpan(item.edit.min_interval_seconds)}</Item>}
            <Item name="평소 걸리는 시간">{seconds ? `${formatSpan(seconds.typical)}, 길면 ${formatSpan(seconds.high)}` : muted("기록이 모자람")}</Item>
            <Item name="평소 최대 메모리">{memory ? formatSize(memory.typical) : muted("기록이 모자람")}</Item>
            <Item name="최근 실행"><LastRun run={item.last_run} now={now} unusual={!!item.last_load?.unusual.length} /></Item>
          </dl>
        </AdminSectionCard>
      </div>
      <AdminSectionCard title="바꾼 기록">
        {detail.changes.length ? <CollectionRecords caption="바꾼 기록" head={["언제", "누가", "전", "뒤", "이유"]}
          rows={detail.changes.map((change) => ({ key: `${change.at}|${change.actor}`, cells: [
            formatWhen(change.at, now), change.actor, change.before ?? "—", change.after ?? "—", change.reason ?? "—",
          ] }))} /> : <p className="text-sm text-kt-text-secondary">화면에서 바꾼 적이 없습니다.</p>}
      </AdminSectionCard>
    </>
  );
}
