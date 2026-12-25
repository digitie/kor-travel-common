// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 간격과 시각 바꾸기. 고칠 때마다 서버의 미리 보기(`GET {ops}/collections/{schedule}/preview`)로 막는 이유와 경고를
// 받는다. 막는 판정은 저장할 때 서버가 다시 한다. 결과를 모르는 요청은 같은 키와 본문으로만 다시 보낸다.
"use client";

import { AlertTriangle, CircleCheck, CircleHelp, LoaderCircle } from "lucide-react";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import type { OpsCollection, OpsCollectionPreview, OpsCronView, OpsPreviewSide } from "./ops-contract.js";
import { Alert, AlertDescription, AlertTitle } from "./alert.js";
import { Button } from "./button.js";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "./dialog.js";
import { useDialogFocusReturn } from "./dialog-focus-return.js";
import { Input } from "./input.js";
import { Label } from "./label.js";
import { NativeSelect, NativeSelectOption } from "./native-select.js";
import { newActionId } from "./ops-action-button.js";
import type { OpsActionIntentResponse } from "./ops-action-state.js";
import {
  SCHEDULE_INTERVALS, WEEKDAY_NAMES, choiceFromCron, choiceStep, cronFromChoice, formatDay, formatSpan, formatWhen,
  isOverlapUnknown, overlapNote, overlapState, overlappingRows, type OverlapState, type ScheduleChoice,
} from "./ops-collection-model.js";
import { CollectionTimeline } from "./ops-collection-timeline.js";
import { CronText } from "./ops-collection-parts.js";
import { isReasonValid } from "./ops-confirm.js";
import { useOpsQuery } from "./ops-query.js";
import type { OpsActionHandlers, OpsScreenActionRequest } from "./ops-screen-parts.js";
import { disabledReasonLabel } from "./ops-status.js";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "./table.js";
import { cn } from "./utils.js";

export type CollectionEditorProps = {
  item: OpsCollection;
  /** 열 때 채울 주기. "추천대로 바꾸기"면 추천 cron이다. */
  initialCron?: string;
  /** `windowId`는 이 창의 모든 미리 보기에 같다. 같은 계정의 다른 창이 하는 계산을 끊지 않게 한다. */
  loadPreview: (schedule: string, cron: string, windowId: string, signal: AbortSignal) => Promise<OpsCollectionPreview>;
  actions: Pick<OpsActionHandlers, "run" | "checkStatus">;
  onClose: () => void;
  /** 저장이 확정된 뒤. `applied`가 거짓이면 저장만 되고 아직 반영되지 않았다. */
  onSaved: (message: string) => void;
  dialogClassName?: string;
};

const TITLES: Readonly<Record<string, string>> = {
  OVERLAP: "다른 수집과 많이 겹칩니다",
  MEMORY_SHORT: "메모리가 모자랄 수 있습니다",
  WAITS: "줄을 서서 늦게 시작합니다",
  RUNS_NOW: "저장하자마자 한 번 돌 수 있습니다",
  SKIPS_RUN: "다음 실행이 늦어집니다",
  DELAYS_OTHERS: "다른 수집이 늦어집니다",
  OVERLAP_LATER: "다른 날에 많이 겹칩니다",
};
/** 시각만 보고 아는 경고. 이것뿐이면 겹침에는 문제가 없다. */
const TIME_ONLY = ["RUNS_NOW", "SKIPS_RUN"];
/** 겹침을 계산하는 동안 답을 받고 다시 물을 때까지 쉬는 시간(ms). 서버도 계산을 기다렸다가 답한다. */
const PREVIEW_REST = 300;
/** 답을 받지 못했을 때 다시 묻는 간격(ms). */
const PREVIEW_RETRY = 1000;
const TIGHT = "[&_p:not(:last-child)]:mb-1";
const range = (count: number, from = 0) => Array.from({ length: count }, (_, index) => index + from);

function Field({ label, id, children }: { label: string; id: string; children: ReactNode }) {
  return <div className="grid min-w-0 content-start gap-1.5"><Label htmlFor={id}>{label}</Label>{children}</div>;
}

type ChoiceProps = { value: ScheduleChoice; set: (part: Partial<ScheduleChoice>) => void; disabled: boolean };

function DayFields({ value, set, disabled }: ChoiceProps) {
  const id = useId();
  if (value.every === "week") return (
    <Field label="요일" id={id}>
      <NativeSelect id={id} className="w-full" value={value.weekday} disabled={disabled} onChange={(event) => set({ weekday: Number(event.target.value) })}>
        {WEEKDAY_NAMES.map((name, index) => <NativeSelectOption key={name} value={index}>{name}요일</NativeSelectOption>)}
      </NativeSelect>
    </Field>
  );
  if (value.every === "month") return (
    <Field label="날짜" id={id}>
      <NativeSelect id={id} className="w-full" value={value.day} disabled={disabled} onChange={(event) => set({ day: Number(event.target.value) })}>
        {range(28, 1).map((day) => <NativeSelectOption key={day} value={day}>{day}일</NativeSelectOption>)}
      </NativeSelect>
    </Field>
  );
  return null;
}

function TimeFields({ value, set, disabled }: ChoiceProps) {
  const id = useId();
  const step = choiceStep(value.every);
  const minutes = step > 0 && value.every.startsWith("m");
  const hours = step > 0 && !minutes;
  const minuteCount = minutes ? step : 60;
  const hourCount = hours ? step : 24;
  return (
    <>
      {!minutes && hourCount > 1 && (
        <Field label={hours ? "첫 회차" : "시"} id={`${id}hour`}>
          <NativeSelect id={`${id}hour`} className="w-full" value={value.hour % hourCount} disabled={disabled} onChange={(event) => set({ hour: Number(event.target.value) })}>
            {range(hourCount).map((hour) => <NativeSelectOption key={hour} value={hour}>{hour}시</NativeSelectOption>)}
          </NativeSelect>
        </Field>
      )}
      <Field label="시작 분" id={`${id}minute`}>
        <NativeSelect id={`${id}minute`} className="w-full" value={value.minute % minuteCount} disabled={disabled} onChange={(event) => set({ minute: Number(event.target.value) })}>
          {range(minuteCount).map((minute) => <NativeSelectOption key={minute} value={minute}>{String(minute).padStart(2, "0")}분</NativeSelectOption>)}
        </NativeSelect>
      </Field>
    </>
  );
}

function Choices({ value, onChange, timeOnly, disabled }: {
  value: ScheduleChoice; onChange: (next: ScheduleChoice) => void; timeOnly: boolean; disabled: boolean;
}) {
  const id = useId();
  const set = (part: Partial<ScheduleChoice>) => onChange({ ...value, ...part });
  return (
    <>
      <Field label="간격" id={`${id}every`}>
        <NativeSelect id={`${id}every`} className="w-full" value={value.every} disabled={disabled || timeOnly}
          onChange={(event) => set({ every: event.target.value, raw: cronFromChoice(value) ?? value.raw })}>
          {SCHEDULE_INTERVALS.map(([key, label]) => <NativeSelectOption key={key} value={key}>{label}</NativeSelectOption>)}
        </NativeSelect>
      </Field>
      {value.every === "raw" ? (
        <Field label="cron" id={`${id}raw`}>
          <Input id={`${id}raw`} className="font-mono" value={value.raw} disabled={disabled} maxLength={120} autoComplete="off" spellCheck={false}
            onChange={(event) => set({ raw: event.target.value })} />
        </Field>
      ) : (
        <div className="grid grid-cols-2 gap-3">
          <DayFields value={value} set={set} disabled={disabled} />
          <TimeFields value={value} set={set} disabled={disabled} />
        </div>
      )}
    </>
  );
}

const isUnknown = (side: OpsPreviewSide | null | undefined) => !!side && isOverlapUnknown(side.crowded.length, side.often);

function Compare({ preview, now }: { preview: OpsCollectionPreview; now: number }) {
  const { before, after } = preview;
  if (!after) return null;
  const runs = (side: OpsPreviewSide) => (side.crowded.length ? side.crowded.slice(0, 6).join(", ") + (side.crowded.length > 6 ? ` 외 ${side.crowded.length - 6}개` : "") : "없음");
  const overlap = overlapState(preview);
  const often = before.often || after.often || overlap !== "done";
  const crowded = (side: OpsPreviewSide) => (overlap !== "done" ? <span className="font-normal text-kt-text-secondary">{overlap === "pending" ? "계산 중" : "세지 못함"}</span> : !side.often || !side.crowded.length ? runs(side)
    : <span className="grid gap-0.5"><span>{side.often.text ?? "기록이 모자라 모름"}</span><span className="text-xs font-normal text-kt-text-secondary">{runs(side)}</span></span>);
  const calls = (side: OpsPreviewSide) => (side.calls_per_day === null ? "모름" : `최대 ${side.calls_per_day.toLocaleString("ko-KR")}번`);
  // 막힌 주기는 겹침을 세지 않는다. 비어 있다고 "없음"으로 적지 않게 줄을 뺀다.
  const uncounted = overlap === "done" && (preview.blockers.length > 0 || preview.timeline?.crowd_limit === null);
  const over = preview.blockers.some((issue) => issue.code === "DAILY_BUDGET_EXCEEDED");
  const all: [string, ReactNode, ReactNode, boolean?, boolean?][] = [
    ["간격과 시각", <CronText key="a" view={before.view} />, <CronText key="b" view={after.view} />],
    ["하루 실행", `${before.runs_per_day}번`, `${after.runs_per_day}번`, false, before.runs_per_day === 1 && after.runs_per_day === 1],
    ["하루 호출", calls(before), <>{calls(after)}{preview.daily_share !== null && ` (정한 몫 ${preview.daily_share.toLocaleString("ko-KR")}번)`}</>, over, before.calls_per_day === null && after.calls_per_day === null],
    [often ? "많이 겹침" : "많이 겹치는 회차", crowded(before), crowded(after), after.crowded.length > 0 && !isUnknown(after), uncounted],
    ["다음 실행", formatWhen(before.next_run_at, now), formatWhen(after.next_run_at, now)],
  ];
  // 하루 한 번으로 같거나 모르는 값은 견줄 것이 없어 뺀다.
  const rows = all.filter(([, , , , hidden]) => !hidden);
  return (
    <>
      <div className="hidden sm:block">
        <Table aria-label="바꾸기 전과 뒤">
          <TableHeader><TableRow><TableHead className="w-28"><span className="sr-only">항목</span></TableHead><TableHead>지금</TableHead><TableHead>바꾼 뒤</TableHead></TableRow></TableHeader>
          <TableBody>{rows.map(([name, old, next, warn]) => (
            <TableRow key={name}>
              <TableCell className="whitespace-normal">{name}</TableCell>
              <TableCell className="whitespace-normal text-kt-text-secondary">{old}</TableCell>
              <TableCell className={cn("whitespace-normal", warn && "font-medium text-kt-warning")}>{next}</TableCell>
            </TableRow>
          ))}</TableBody>
        </Table>
      </div>
      <ul aria-label="바꾸기 전과 뒤" className="m-0 list-none divide-y divide-kt-border border-t border-kt-border p-0 sm:hidden">{rows.map(([name, old, next, warn]) => (
        <li key={name} className="grid gap-1.5 py-3 text-sm">
          <span className="font-medium">{name}</span>
          <dl className="m-0 grid grid-cols-[fit-content(35%)_minmax(0,1fr)] gap-x-4 gap-y-1.5 break-keep wrap-anywhere [&_dt]:text-xs [&_dt]:leading-5 [&_dt]:text-kt-text-secondary">
            <dt>지금</dt><dd className="min-w-0 text-kt-text-secondary">{old}</dd>
            <dt>바꾼 뒤</dt><dd className={cn("min-w-0", warn && "font-medium text-kt-warning")}>{next}</dd>
          </dl>
        </li>
      ))}</ul>
    </>
  );
}

function savedMessage(label: string, effect: Record<string, unknown> | null | undefined): string {
  const saved = effect?.applied === false ? `${label} 주기를 저장했습니다. 아직 반영하지 못해 몇 분 안에 다시 시도합니다.` : `${label} 주기를 바꿨습니다.`;
  const overlap = effect?.overlap === "pending" ? " 겹침은 아직 계산하기 전입니다." : effect?.overlap === "failed" ? " 겹침은 계산하지 못했습니다." : "";
  return saved + overlap;
}

function Suggestion({ label, text, note, action, disabled, onApply }: {
  label: string; text: string; note?: string; action: string; disabled: boolean;
  /** 이미 그 값이면 주지 않는다. */
  onApply?: () => void;
}) {
  return (
    <div className="grid gap-2 rounded-kt-control bg-kt-info-tint p-3 text-sm">
      <p><strong className="font-semibold">{label}:</strong> {text}</p>
      {note && <p className="text-xs text-kt-text-secondary">{note}</p>}
      {onApply && <Button variant="outline" size="sm" className="w-fit" disabled={disabled} onClick={onApply}>{action}</Button>}
    </div>
  );
}

function Suggestions({ item, cron, disabled, onApply }: { item: OpsCollection; cron: string | null; disabled: boolean; onApply: (cron: string) => void }) {
  const { recommended, default: base } = item;
  const apply = (value: string) => (value === cron ? undefined : () => onApply(value));
  return (
    <>
      <Suggestion label="추천" text={[recommended.text, ...recommended.notes].join(", ")} note={recommended.reason} action="추천대로 바꾸기" disabled={disabled} onApply={apply(recommended.cron)} />
      {base.cron !== recommended.cron && base.cron !== item.current.cron
        && <Suggestion label="기본값" text={base.text} action="기본값으로 되돌리기" disabled={disabled || !!clearAction(item)?.disabled_reason} onApply={apply(base.cron)} />}
    </>
  );
}

/** 겹침 계산의 진행. 다시 물을 때마다 글이 바뀌지 않아 낭독기는 한 번만 읽는다. */
function OverlapProgress({ overlap, stale, onRetry }: { overlap: Exclude<OverlapState, "done">; stale: boolean; onRetry: () => void }) {
  return overlap === "pending" ? (
    <Alert role={undefined} className="border-kt-border bg-kt-surface-subtle"><LoaderCircle aria-hidden="true" className="animate-spin text-kt-text-secondary" />
      <AlertTitle>겹침은 아직 계산하고 있습니다</AlertTitle>
      <AlertDescription className="text-kt-text-primary">{stale ? "잠시 읽지 못했습니다. 이어서 다시 확인합니다." : "끝나면 하루 시간표와 함께 보입니다."}</AlertDescription></Alert>
  ) : (
    <Alert role={undefined} className="border-kt-warning bg-kt-warning-tint"><AlertTriangle aria-hidden="true" className="text-kt-warning" />
      <AlertTitle>겹침을 계산하지 못했습니다</AlertTitle>
      <AlertDescription className="grid justify-items-start gap-2 text-kt-text-primary">다른 수집과 겹치는지 모릅니다.<Button variant="outline" size="sm" onClick={onRetry}>다시 확인</Button></AlertDescription></Alert>
  );
}

/** 겹침까지 계산했고 알릴 겹침이 없다. 함께 도는 수의 기준이나 다른 일정을 모르면 그렇게 말하지 않는다. */
function isClear({ after, timeline, warnings }: OpsCollectionPreview): boolean {
  return !!after && !after.crowded.length && !!timeline && timeline.crowd_limit !== null && !timeline.missing.length
    && warnings.every((issue) => TIME_ONLY.includes(issue.code));
}

type IssuesProps = { preview: OpsCollectionPreview | undefined; same: boolean };

/** 겹침을 아직 모르거나, 다 세었는데 알릴 겹침이 없을 때의 안내. */
function OverlapNotice({ preview, same, stale, onRetry }: IssuesProps & { stale: boolean; onRetry: () => void }) {
  const overlap = overlapState(preview);
  if (overlap !== "done") return <OverlapProgress overlap={overlap} stale={stale} onRetry={onRetry} />;
  if (!preview || same || preview.blockers.length || !isClear(preview)) return null;
  return (
    <Alert role={undefined} className="border-kt-border bg-kt-surface-subtle"><CircleCheck aria-hidden="true" className="text-kt-success" />
      <AlertTitle>다른 수집과 많이 겹치지 않습니다</AlertTitle></Alert>
  );
}

/** 안내 전체가 `status` 하나다. 안쪽 `Alert`의 role을 비워 두 번 읽히지 않게 한다. */
function Issues({ preview, same, children }: IssuesProps & { children: ReactNode }) {
  const blockers = preview?.blockers ?? [];
  const all = same || blockers.length ? [] : preview?.warnings ?? [];
  // 얼마나 자주인지 모르는 겹침은 경고로 알리지 않는다. 메모리 같은 다른 경고는 그대로 둔다.
  const hidden = isUnknown(preview?.after) ? "OVERLAP" : null;
  const unknown = all.filter((issue) => issue.code === hidden);
  const warnings = all.filter((issue) => issue.code !== hidden);
  const first = warnings[0];
  const often = first?.code === "OVERLAP" ? preview?.after?.often?.text : null;
  return (
    <div role="status" className="grid gap-4 break-keep wrap-anywhere empty:hidden">
      {blockers.length > 0 && (
        <Alert role={undefined} variant="destructive"><AlertTriangle aria-hidden="true" /><AlertTitle>저장할 수 없습니다</AlertTitle>
          <AlertDescription className={TIGHT}>{blockers.map((issue) => <p key={issue.code}>{issue.message}</p>)}</AlertDescription></Alert>
      )}
      {children}
      {unknown.length > 0 && (
        <Alert role={undefined} className="border-kt-border bg-kt-surface-subtle"><CircleHelp aria-hidden="true" className="text-kt-text-secondary" />
          <AlertTitle>얼마나 자주 겹칠지 아직 모릅니다</AlertTitle>
          <AlertDescription className={cn("text-kt-text-primary", TIGHT)}>{unknown.map((issue) => <p key={issue.code}>{issue.message}</p>)}</AlertDescription></Alert>
      )}
      {first && (
        <Alert role={undefined} className="border-kt-warning bg-kt-warning-tint"><AlertTriangle aria-hidden="true" className="text-kt-warning" />
          <AlertTitle>{often ? `${often} 다른 수집과 많이 겹칩니다` : TITLES[first.code] ?? "확인해 주세요"}</AlertTitle>
          <AlertDescription className={cn("text-kt-text-primary", TIGHT)}>{warnings.map((issue) => <p key={issue.code}>{issue.message}</p>)}</AlertDescription></Alert>
      )}
    </div>
  );
}

function DayPreview({ preview, same }: { preview: OpsCollectionPreview; same: boolean }) {
  const { timeline } = preview;
  if (!timeline || preview.blockers.length) return null;
  const day = formatDay(timeline.start);
  const today = day === formatDay(timeline.now);
  const why = { crowded: "많이 겹치는 날의 예로 ", not_today: "오늘은 돌지 않아 " };
  return (
    <div className="grid gap-2">
      {!today && <p className="text-xs text-kt-text-secondary">{(preview.day_reason && why[preview.day_reason]) ?? ""}{day} 하루를 보입니다.</p>}
      <CollectionTimeline data={{ ...timeline, rows: overlappingRows(timeline) }} before={same ? null : preview.timeline_before} legend={false} sameDay={today} />
    </div>
  );
}

/** 앞 요청이 끝날(`settled`) 때마다 `ms`만큼 쉬고 한 번만 더 묻는다. 묻고 기다리는 동안에는 탭을 다시 보아도 묻지 않는다. */
function useAskAgain(refresh: () => void, settled: unknown, ms: number, active: boolean) {
  useEffect(() => {
    if (!active) return;
    let asked = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const rest = () => {
      if (asked) return;
      clearTimeout(timer);
      if (document.visibilityState === "visible") timer = setTimeout(() => { asked = true; refresh(); }, ms);
    };
    rest();
    document.addEventListener("visibilitychange", rest);
    return () => { clearTimeout(timer); document.removeEventListener("visibilitychange", rest); };
  }, [refresh, settled, ms, active]);
}

/** 고른 cron의 미리 보기. 새 결과가 올 때까지 앞 결과(`shown`)를 흐리게 남겨 화면이 출렁이지 않게 한다. */
function usePreview(schedule: string, choice: ScheduleChoice, load: CollectionEditorProps["loadPreview"]) {
  const cron = cronFromChoice(choice);
  const [windowId] = useState(newActionId);
  // 직접 쓰는 동안에는 칸 다섯 개가 다 찬 뒤, 손을 멈추고 나서 묻는다.
  const raw = choice.every === "raw";
  const complete = cron !== null && (!raw || cron.startsWith("[") || /^\S+( \S+){4}$/.test(cron));
  const query = useOpsQuery(["collection-preview", schedule, cron], async (signal) => ({
    preview: await load(schedule, cron ?? "", windowId, signal), at: Date.now(),
  }), { enabled: complete, delayMs: raw ? 800 : 300, keep: true });
  // 서버는 겹침을 세기 전에 먼저 답한다. 다 셀 때까지 같은 주소를 다시 묻는다.
  const counting = overlapState(query.data?.preview) === "pending";
  useAskAgain(query.refresh, query.settled, query.stale ? PREVIEW_RETRY : PREVIEW_REST, counting);
  const [last, setLast] = useState(query.data);
  if (query.data && query.data !== last) setLast(query.data);
  return { ...query, complete, shown: query.data ?? last };
}

/** `active`가 0.4초 넘게 이어질 때만 참이다. 빨리 끝나는 일에 글이 깜빡이지 않게 한다. */
function useLasting(active: boolean): boolean {
  const [lasting, setLasting] = useState(false);
  useEffect(() => {
    if (!active) return;
    const timer = setTimeout(() => setLasting(true), 400);
    return () => { clearTimeout(timer); setLasting(false); };
  }, [active]);
  return active && lasting;
}

function PreviewPane({ query, same, empty }: { query: ReturnType<typeof usePreview>; same: boolean; empty: boolean }) {
  const { shown, loading, failed, stale, retry } = query;
  const again = loading && shown !== undefined;
  const lasting = useLasting(again);
  return (
    <div className="relative min-w-0">
      {/* 구역 위의 빈 간격에 띄워 결과를 밀거나 가리지 않는다. 낭독기가 바뀐 글을 읽도록 자리는 늘 둔다. */}
      <p role="status" data-slot="preview-again" className="absolute bottom-full left-0 max-w-full truncate text-xs leading-4 text-kt-text-primary">{lasting ? "다시 확인하고 있습니다…" : null}</p>
      <div aria-busy={loading || undefined} className={cn("grid min-w-0 content-start gap-4", again && "opacity-60")}>
      {empty && <p className="text-sm text-kt-text-secondary">간격과 시각을 정해 주세요.</p>}
      {failed && <Alert><AlertTriangle aria-hidden="true" /><AlertTitle>겹치는지 확인하지 못했습니다</AlertTitle><AlertDescription><Button variant="outline" size="sm" onClick={retry}>다시 확인</Button></AlertDescription></Alert>}
      {!shown && loading && <p role="status" className="text-sm text-kt-text-secondary">겹치는지 확인하고 있습니다…</p>}
      <Issues preview={shown?.preview} same={same}><OverlapNotice preview={shown?.preview} same={same} stale={stale} onRetry={retry} /></Issues>
      {shown && <><Compare preview={shown.preview} now={shown.at} /><DayPreview preview={shown.preview} same={same} /></>}
      </div>
    </div>
  );
}

const UNKNOWN = "저장됐는지 확인하지 못했습니다. 다시 확인해 주세요.";

type Shown = { revision: number; view: OpsCronView };

/** 화면이 "지금"이라고 보이는 주기. 저장할 때 함께 보내 그 사이 바뀐 것을 서버가 거절하게 한다.
 * 거절되면 `renew`로 비우고, 다시 읽은 값으로 바꾼 뒤에만 저장할 수 있다. */
function useShown(item: OpsCollection, preview: OpsCollectionPreview | undefined) {
  const [shown, setShown] = useState<Shown | null>({ revision: item.revision, view: item.current });
  if (!shown && preview) setShown({ revision: preview.revision, view: preview.before.view });
  return { shown, renew: () => setShown(null) };
}

const clearAction = (item: OpsCollection) => item.allowed_actions.find((action) => action.action === "schedule.clear_cron");
/** 저장한 값이 있어 지울 수 있다. 저장한 값을 쓸 수 없어 이미 기본값으로 돌 때도 지워야 한다. */
const canReset = (item: OpsCollection) => { const action = clearAction(item); return action !== undefined && !action.disabled_reason; };

/** 저장 요청. 결과를 모르면 `unconfirmed`에 남기고, 그동안은 같은 키와 본문으로만 다시 보낸다. */
function useSave({ item, actions, onSaved, onRejected }: Pick<CollectionEditorProps, "item" | "actions" | "onSaved"> & { onRejected: (code: string | null | undefined) => void }) {
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [unconfirmed, setUnconfirmed] = useState<OpsScreenActionRequest | null>(null);

  async function send(request: OpsScreenActionRequest, check: boolean) {
    setBusy(true);
    setNotice(null);
    let response: OpsActionIntentResponse | null = null;
    try {
      if (check) response = await actions.checkStatus(request.actionId).catch(() => null);
      response ??= await actions.run(request);
    } catch {
      response = null;
    } finally {
      setBusy(false);
    }
    const settled = response && response.result !== "unknown" ? response : null;
    setUnconfirmed(settled ? null : request);
    if (!settled) return setNotice(UNKNOWN);
    if (settled.result === "accepted" || settled.result === "unchanged") return onSaved(savedMessage(item.label, settled.effect));
    setNotice(disabledReasonLabel(settled.reason_code) || "저장하지 못했습니다.");
    onRejected(settled.reason_code);
  }

  return { busy, notice, unconfirmed, send };
}

function saveRequest(item: OpsCollection, cron: string, reason: string, shown: Shown, overlap: OverlapState): OpsScreenActionRequest {
  const reset = cron === item.default.cron && canReset(item);
  return {
    action: reset ? "schedule.clear_cron" : "schedule.set_cron", actionId: newActionId(),
    target: { kind: "schedule", id: item.schedule }, reason: reason.trim(),
    params: { expected_revision: shown.revision, expected_cron: shown.view.cron, ...(reset ? {} : { cron }), ...(overlap === "done" ? {} : { overlap }) },
  };
}

function intervalHint(item: OpsCollection): string {
  if (!item.edit.editable.includes("interval")) return "간격은 정해져 있습니다. 시각이나 날짜만 바꿀 수 있습니다.";
  const { min_interval_seconds: min, max_interval_seconds: max } = item.edit;
  return [min !== null && `가장 짧게 ${formatSpan(min)}`, max !== null && `가장 길게 ${formatSpan(max)}`].filter(Boolean).join(", ");
}

function saveLabel(busy: boolean, preview: OpsCollectionPreview | undefined, same: boolean): string {
  if (busy) return "저장하고 반영하는 중…";
  const crowded = !same && !preview?.blockers.length && preview?.warnings.some((issue) => (issue.code === "OVERLAP" && !isUnknown(preview.after)) || issue.code === "MEMORY_SHORT");
  return crowded ? "겹쳐도 저장" : "저장";
}

/** 지금 도는 주기와 같아 저장할 것이 없는지. 저장한 값을 지우는 일은 주기가 같아도 할 수 있다. */
function isUnchanged(item: OpsCollection, current: OpsCronView, cron: string | null): boolean {
  return cron === current.cron && item.applied && !(cron === item.default.cron && canReset(item));
}

function IntervalHint({ item, preview }: { item: OpsCollection; preview: OpsCollectionPreview | undefined }) {
  const issue = preview?.blockers.find((one) => one.code === "INTERVAL_OUT_OF_RANGE");
  return <p className={cn("text-xs", issue ? "text-kt-destructive" : "text-kt-text-secondary")}>{issue?.message ?? intervalHint(item)}</p>;
}

// 겹침이 채워져도 단추가 제자리에 있어야 한다. 창의 높이를 정해 두고 단추 줄은 늘 바닥에 붙인다. 넓은 화면은 가운데
// 칸만 스크롤하고, 막대의 자리를 미리 비운다. 칸의 안쪽 여백은 초점 테두리와 "다시 확인하고 있습니다" 글의 자리다.
const FRAME = "grid-rows-[auto_1fr_auto] sm:h-[min(48rem,calc(100dvh-2rem))] sm:grid-rows-[auto_minmax(0,1fr)_auto] sm:overflow-hidden";
const BODY = "grid gap-5 lg:grid-cols-[19rem_minmax(0,1fr)] sm:-mx-4 sm:-my-4 sm:content-start sm:overflow-y-auto sm:overscroll-contain sm:px-4 sm:py-4 sm:[scrollbar-gutter:stable] focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-kt-focus";
// 글은 휴대폰에서 단추 위에 놓는다(`col-reverse`의 마지막).
const FOOTER_NOTE = "min-w-0 text-sm break-keep max-sm:order-last sm:mr-auto sm:self-center";

function EditorFooter({ save: { busy, notice, unconfirmed, send }, label, note, onClose, onSave }: {
  save: ReturnType<typeof useSave>; label: string; onClose: () => void;
  /** 겹침을 모르는 채 저장하면 기록에 남는 글. */
  note: string | null;
  /** 저장할 수 있을 때만 준다. */
  onSave?: () => void;
}) {
  const id = useId();
  const hint = note && !notice && !unconfirmed && !busy;
  return (
    <DialogFooter className="z-20 bg-kt-surface-subtle *:[button]:shrink-0 max-sm:sticky max-sm:-bottom-4 max-sm:rounded-none sm:items-end">
      {notice && <p role="alert" className={cn(FOOTER_NOTE, "text-kt-destructive")}>{notice}</p>}
      {hint && <p id={id} className={cn(FOOTER_NOTE, "text-kt-text-secondary")}>지금 저장하면 기록에 ‘{note}’{note.endsWith("전") ? "으로" : "로"} 남습니다.</p>}
      <Button variant="outline" disabled={busy} onClick={onClose}>{unconfirmed ? "닫기" : "취소"}</Button>
      {unconfirmed ? <Button loading={busy} onClick={() => void send(unconfirmed, true)}>{busy ? "확인하는 중…" : "다시 확인"}</Button>
        : <Button className="sm:min-w-26" aria-describedby={hint ? id : undefined} loading={busy} disabled={!onSave} onClick={onSave}>{label}</Button>}
    </DialogFooter>
  );
}

export function CollectionEditor({ item, initialCron, loadPreview, actions, onClose, onSaved, dialogClassName }: CollectionEditorProps) {
  const id = useId();
  const [choice, setChoice] = useState(() => choiceFromCron(initialCron ?? item.current.cron));
  const [reason, setReason] = useState("");
  const cron = cronFromChoice(choice);
  const query = usePreview(item.schedule, choice, loadPreview);
  const { shown, renew } = useShown(item, query.data?.preview);
  const current = shown?.view ?? item.current;
  const same = isUnchanged(item, current, cron);
  const save = useSave({ item, actions, onSaved, onRejected: (code) => {
    if (code === "REVISION_CONFLICT") renew();
    query.retry();
  } });
  const { busy, unconfirmed, send } = save;
  const title = useRef<HTMLHeadingElement>(null);
  const focus = useDialogFocusReturn({ initialFocus: title });
  const preview = query.shown?.preview;
  const locked = busy || unconfirmed !== null;
  const overlap = overlapState(preview);
  const ready = shown && query.data && !same && query.data.preview.blockers.length === 0 && isReasonValid(reason);

  return (
    <Dialog open backDismiss onOpenChange={(open) => { if (!open && !busy) onClose(); }}>
      <DialogContent size="xl" {...focus}
        className={cn("max-sm:top-0 max-sm:left-0 max-sm:h-dvh max-sm:max-h-dvh max-sm:w-full max-sm:max-w-none max-sm:translate-x-0 max-sm:translate-y-0 max-sm:rounded-none", FRAME, dialogClassName)}>
        <DialogHeader>
          <DialogTitle ref={title} tabIndex={-1} className="text-kt-lg font-semibold outline-none">{item.label} 주기 바꾸기</DialogTitle>
          <DialogDescription>지금 {[current.text, ...current.notes.slice(0, 1)].join(", ")}</DialogDescription>
        </DialogHeader>
        {/* 이 칸만 스크롤한다. 초점을 받아야 방향키로 끝까지 내려 본다. */}
        <div className={BODY} role="group" aria-label="주기와 겹침" tabIndex={0}>
          <div className="grid content-start gap-4">
            <Choices value={choice} onChange={setChoice} timeOnly={!item.edit.editable.includes("interval")} disabled={locked} />
            <IntervalHint item={item} preview={preview} />
            <Suggestions item={item} cron={cron} disabled={locked} onApply={(value) => setChoice(choiceFromCron(value))} />
            <Field label="바꾸는 이유" id={`${id}why`}>
              <Input id={`${id}why`} value={reason} placeholder="5자 이상" maxLength={500} disabled={locked} onChange={(event) => setReason(event.target.value)} />
            </Field>
          </div>
          <PreviewPane query={query} same={same} empty={!query.complete} />
        </div>
        <EditorFooter save={save} label={saveLabel(busy, preview, same)} note={same ? null : overlapNote(overlap)} onClose={onClose}
          onSave={ready && cron !== null ? () => void send(saveRequest(item, cron, reason, shown, overlap), false) : undefined} />
      </DialogContent>
    </Dialog>
  );
}
