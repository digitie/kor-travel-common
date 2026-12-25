// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 수집 하나의 설명: 간격과 시각(지금·추천·기본값), 자료 설명과 링크, 호출과 부하, 바꾼 기록.
"use client";

import { ExternalLink } from "lucide-react";
import type { ReactNode } from "react";
import type { OpsCollection, OpsCollectionDetail, OpsCollectionLink, OpsCollectionLoop, OpsCollectionTargets, OpsCronView } from "./ops-contract.js";
import { AdminSectionCard } from "./admin-section-card.js";
import { Button } from "./button.js";
import { formatEvery, formatSize, formatSpan, formatWhen, overlapNote, targetsText } from "./ops-collection-model.js";
import { CollectionRecords, CronText, CrowdedRuns, LastRun, LockedReason, LoopResult, NextRun, nextCheck } from "./ops-collection-parts.js";
import { opsSafeHref } from "./ops-screen-parts.js";
import { cn } from "./utils.js";

const LIST = "grid gap-x-4 gap-y-1 text-sm sm:grid-cols-[8.5rem_minmax(0,1fr)] sm:gap-y-3";
const muted = (text: string) => <span className="text-kt-text-secondary">{text}</span>;

function Item({ name, children }: { name: string; children: ReactNode }) {
  return <><dt className="text-kt-text-secondary">{name}</dt><dd className="mb-2 min-w-0 break-keep wrap-anywhere sm:mb-0">{children}</dd></>;
}

function External({ link, label, none }: { link: OpsCollectionLink; label: string; none: string }) {
  // 밖으로 나가는 주소라 https만 연다. 서버도 같은 규칙으로 막는다.
  const href = /^https:\/\//i.test(link.url ?? "") ? opsSafeHref(link.url) : null;
  if (link.state !== "url" || !href) return muted(link.state === "not_required" ? none : "확인 필요");
  return <a href={href} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-kt-brand max-md:min-h-11 pointer-coarse:min-h-11 underline underline-offset-4">{label}<ExternalLink aria-label="새 창" className="size-3.5 shrink-0" /></a>;
}

type Section = { detail: OpsCollectionDetail; now: number };

function IntervalBox({ name, view, best, children }: { name: string; view: OpsCronView; best?: boolean; children: ReactNode }) {
  return (
    <div className={cn("grid content-start gap-1 rounded-kt-control border p-3", best ? "border-kt-info bg-kt-info-tint" : "border-kt-border")}>
      <span className="text-xs text-kt-text-secondary">{name}</span>
      <span className="text-sm font-medium"><CronText view={view} /></span>
      {children}
    </div>
  );
}

function RecommendedBox({ detail, onEdit }: Omit<Section, "now"> & { onEdit?: (cron: string) => void }) {
  const { collection: item, recommended_crowded_runs: after, recommended_pending: counting } = detail;
  const note = item.matches_recommended ? "지금과 같음" : counting ? "겹침은 계산 중"
    : item.crowded_runs === null || after === null || (!item.crowded_runs && !after) ? null : `많이 겹치는 회차 하루 ${item.crowded_runs}번 → ${after}번`;
  return (
    <IntervalBox name="추천" view={item.recommended} best>
      {note && <span className="text-xs text-kt-text-secondary">{note}</span>}
      {onEdit && !item.matches_recommended && <Button variant="outline" size="sm" className="mt-1 w-fit" onClick={() => onEdit(item.recommended.cron)}>추천대로 바꾸기</Button>}
    </IntervalBox>
  );
}

function Fact({ name, value, note }: { name: string; value: string; note?: string | null }) {
  return (
    <div className="grid content-start gap-1 rounded-kt-control border border-kt-border p-3 break-keep wrap-anywhere">
      <span className="text-xs text-kt-text-secondary">{name}</span>
      <span className="text-sm font-medium">{value}</span>
      {note && <span className="text-xs text-kt-text-secondary">{note}</span>}
    </div>
  );
}

/** 감지기로 도는 수집. 간격은 앱이 정해 여기서 바꾸지 않는다. */
function TargetsSection({ item, targets, now }: { item: OpsCollection; targets: OpsCollectionTargets; now: number }) {
  const { interval_seconds: fixed, none_reason: reason } = targets;
  // 대상이 없는 까닭은 간격이 아니라 대상 칸에 적는다.
  const [interval, intervalNote] = reason ? [fixed ? `${formatEvery(fixed)}마다` : "—", null] : targetsText(targets);
  const [when, whenNote] = nextCheck(item, now);
  // 간격이 하나로 정해진 수집은 대상을 세지 않을 수 있다.
  const counted = !fixed || targets.count !== null;
  return (
    <AdminSectionCard title="간격과 시각">
      <div className="grid gap-3 sm:grid-cols-3">
        <Fact name="간격" value={interval} note={intervalNote} />
        {counted && <Fact name="대상" value={targets.count === null ? "—" : `${targets.count.toLocaleString("ko-KR")}개`} note={reason} />}
        <Fact name={counted ? "가장 빠른 다음 확인" : "다음 확인"} value={when} note={targets.due ? whenNote : null} />
      </div>
      <p className="text-sm break-keep text-kt-text-secondary">{!reason && (fixed ? "앱의 코드나 설정에 정해 둔 간격으로 확인합니다. " : "때가 된 대상부터 확인합니다. ")}정해진 시각이 없어 하루 시간표와 겹침 계산에는 들어가지 않습니다.</p>
      {item.problem && <p className="text-sm text-kt-warning">{item.problem}</p>}
    </AdminSectionCard>
  );
}

/** 앱의 프로세스 안에서 도는 수집. 보기만 한다. */
function LoopSection({ item, now }: { item: OpsCollection; now: number }) {
  const state = item.enabled === null ? (item.overlap_pending ? "읽는 중" : "읽지 못함") : item.enabled ? "켜짐" : "꺼 둠";
  return (
    <AdminSectionCard title="간격과 시각">
      <div className="grid gap-3 sm:grid-cols-3">
        <Fact name="간격" value={item.current.text} />
        <Fact name="상태" value={state} />
        <Fact name="다음 실행" value={item.enabled === false ? "꺼 둠" : formatWhen(item.next_run_at, now)} />
      </div>
      <p className="text-sm break-keep text-kt-text-secondary">Dagster가 아니라 앱 안에서 돕니다. 간격은 앱이 정하고 여기서는 바꿀 수 없습니다. 겹침 계산에는 들어가지 않습니다.</p>
      {item.problem && <p className="text-sm text-kt-warning">{item.problem}</p>}
    </AdminSectionCard>
  );
}

function LoopCalls({ detail, loop: { calls_today: today, calls_limit: limit } }: Pick<Section, "detail"> & { loop: OpsCollectionLoop }) {
  return (
    <AdminSectionCard title="호출">
      <dl className={LIST}>
        <Item name="오늘 쓴 호출">{today === null ? muted("모름") : calls(today)}</Item>
        <Item name="앱이 정한 하루 상한">{limit === null ? muted("없음") : calls(limit)}</Item>
        {detail.collection.kind !== "internal" && <CallItems detail={detail} />}
      </dl>
    </AdminSectionCard>
  );
}

function LoopRuns({ detail: { collection: item, loop_runs: runs = [] }, now }: Section) {
  return (
    <AdminSectionCard title="최근 실행" description={runs.length ? "새것부터 30개까지 보입니다." : undefined}>
      {runs.length ? <CollectionRecords caption="최근 실행" head={["시작", "결과", "걸린 시간", "까닭"]}
        rows={runs.map((run, index) => {
          // 한 번에 하나만 돈다. 뒤에 새 실행이 있는데 아직 도는 것으로 남았으면 끝을 적지 못한 것이다.
          const interrupted = run.result === "running" && index > 0;
          return { key: `${run.started_at}|${run.result}`, cells: [
            formatWhen(run.started_at, now), <LoopResult key="result" result={run.result} interrupted={interrupted} />, formatSpan(run.seconds),
            run.note ?? (interrupted ? "끝난 기록이 없습니다. 도는 중에 앱이 꺼졌을 수 있습니다." : "—"),
          ] };
        })} /> : <p className="text-sm text-kt-text-secondary">{item.problem ?? "아직 돈 적이 없습니다."}</p>}
    </AdminSectionCard>
  );
}

function IntervalSection({ detail, now, onEdit }: Section & { onEdit?: (cron?: string) => void }) {
  const item = detail.collection;
  const locked = item.edit.locked_reason;
  return (
    <AdminSectionCard title="간격과 시각" contentClassName="grid gap-4"
      actions={onEdit ? <Button size="sm" onClick={() => onEdit()}>다르게 바꾸기</Button> : locked ? <LockedReason reason={locked} /> : undefined}>
      <div className="grid gap-3 sm:grid-cols-3">
        <IntervalBox name="지금" view={item.current}><span className="text-xs text-kt-text-secondary">다음 실행 <NextRun item={item} now={now} /></span></IntervalBox>
        <RecommendedBox detail={detail} onEdit={onEdit} />
        <IntervalBox name="기본값" view={item.default}><span className="text-xs text-kt-text-secondary">코드에 적힌 값</span></IntervalBox>
      </div>
      <p className="text-sm break-keep"><span className="text-kt-text-secondary">추천 근거: </span>{item.recommended.reason}{item.recommended.decided_by_owner && " (소유자가 정함)"}</p>
      {!item.applied && <p className="text-sm text-kt-warning">저장한 주기를 아직 반영하지 못했습니다. 몇 분 안에 다시 시도합니다.</p>}
      {item.problem && <p className="text-sm text-kt-warning">{item.problem}</p>}
    </AdminSectionCard>
  );
}

function AboutSection({ detail: { collection: item, about } }: Pick<Section, "detail">) {
  const internal = item.kind === "internal";
  return (
    <AdminSectionCard title="자료 설명">
      <dl className={LIST}>
        <Item name="종류">{item.kind_label}</Item>
        <Item name={internal ? "하는 일" : "받는 내용"}>{item.provides}</Item>
        {!internal && <>
          <Item name="데이터 출처">{about.source ?? muted("확인 필요")}</Item>
          <Item name="원천 갱신">{about.source_update ?? muted("확인 필요")}</Item>
          <Item name="이용 조건">{about.terms ?? muted("확인 필요")}</Item>
          <Item name="이용 신청"><External link={about.apply} label="신청 페이지" none="신청 필요 없음" /></Item>
          <Item name="자료 설명"><External link={about.docs} label="기관의 설명 페이지" none="—" /></Item>
        </>}
      </dl>
    </AdminSectionCard>
  );
}

const QUOTA_TEXT = { known: "확인 필요", not_required: "한도 없음", to_confirm: "확인 필요", none: "—" } as const;
const calls = (count: number) => `${count.toLocaleString("ko-KR")}번`;

function CallItems({ detail: { about: { quota }, calls_yesterday: used } }: Pick<Section, "detail">) {
  return (
    <>
      <Item name="하루 호출 한도">{quota.daily_limit === null ? muted(QUOTA_TEXT[quota.state]) : <>{calls(quota.daily_limit)} {muted("(원천이 정한 값)")}</>}</Item>
      {quota.daily_share !== null && <Item name="이 수집의 몫">{calls(quota.daily_share)}</Item>}
      {used !== null && <Item name="어제 쓴 호출">{calls(used)}</Item>}
    </>
  );
}

function UsageSection({ detail, now }: Section) {
  const item = detail.collection;
  const usual = (field: string) => detail.usual.find((entry) => entry.field === field);
  const seconds = usual("seconds");
  const memory = usual("peak_rss_bytes");
  return (
    <AdminSectionCard title="호출과 부하">
      <dl className={LIST}>
        {item.kind !== "internal" && <CallItems detail={detail} />}
        {item.edit.min_interval_seconds !== null && <Item name="가장 짧은 간격">{formatSpan(item.edit.min_interval_seconds)}</Item>}
        <Item name="평소 걸리는 시간">{seconds ? `${formatSpan(seconds.typical)}, 길면 ${formatSpan(seconds.high)}` : muted("기록이 모자람")}</Item>
        <Item name="평소 최대 메모리">{memory ? formatSize(memory.typical) : muted("기록이 모자람")}</Item>
        <Item name="겹침"><CrowdedRuns item={item} /></Item>
        <Item name="최근 실행"><LastRun run={item.last_run} now={now} reading={item.overlap_pending} unusual={!!item.last_load?.unusual.length} /></Item>
      </dl>
    </AdminSectionCard>
  );
}

/** 바꾼 뒤의 주기. 겹침을 모르는 채 저장했으면 함께 적는다. */
function ChangedTo({ change }: { change: OpsCollectionDetail["changes"][number] }) {
  const note = overlapNote(change.overlap);
  return <span className="grid gap-0.5">{change.after ?? "—"}{note && <span className="text-xs text-kt-text-secondary">{note}</span>}</span>;
}

export function CollectionDetailView({ detail, now, onEdit }: Section & {
  /** 바꿀 수 있을 때만 준다. cron을 주면 그 값으로 채워 연다. */
  onEdit?: (cron?: string) => void;
}) {
  const item = detail.collection;
  if (item.loop) {
    return (
      <>
        <LoopSection item={item} now={now} />
        <div className="grid items-start gap-5 lg:grid-cols-2">
          <AboutSection detail={detail} />
          <LoopCalls detail={detail} loop={item.loop} />
        </div>
        <LoopRuns detail={detail} now={now} />
      </>
    );
  }
  return (
    <>
      {item.targets ? <TargetsSection item={item} targets={item.targets} now={now} /> : <IntervalSection detail={detail} now={now} onEdit={onEdit} />}
      <div className="grid items-start gap-5 lg:grid-cols-2">
        <AboutSection detail={detail} />
        <UsageSection detail={detail} now={now} />
      </div>
      {!item.targets && <AdminSectionCard title="바꾼 기록">
        {detail.changes.length ? <CollectionRecords caption="바꾼 기록" head={["언제", "누가", "전", "뒤", "이유"]}
          rows={detail.changes.map((change) => ({ key: `${change.at}|${change.actor}`, cells: [
            formatWhen(change.at, now), change.actor, change.before ?? "—", <ChangedTo key="after" change={change} />, change.reason ?? "—",
          ] }))} /> : <p className="text-sm text-kt-text-secondary">화면에서 바꾼 적이 없습니다.</p>}
      </AdminSectionCard>}
    </>
  );
}
