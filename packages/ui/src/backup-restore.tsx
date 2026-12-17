// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// DB 백업 이력 표와 복원 hot-swap 대화(설계 docs/architecture/backup-restore.md §8).
// 실행 경로·권한·감사는 앱 서버가 정한다. UI 확인은 편의이고 서버가 문구·token·권한을 다시 판정한다.
"use client";

import * as React from "react";
import { Badge } from "./badge.js";
import { Button } from "./button.js";
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "./dialog.js";
import { Input } from "./input.js";
import { Label } from "./label.js";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "./table.js";
import { Textarea } from "./textarea.js";
import { pyStrip } from "./ops-redaction.js";
import {
  RESTORE_PHASE_LABELS, RESTORE_POLL_MS, RESTORE_REASON_MAX, RESTORE_REASON_MIN, RestoreRejectedError,
  formatBytes, isBackupStale, isRestoreReasonValid, latestCreatedAt, phaseStatuses,
  type BackupRecord, type RestoreExecuteRequest, type RestorePhaseStatus, type RestorePlan,
  type RestoreRun,
} from "./backup-restore-model.js";

type Tone = "ok" | "neutral" | "error";
const STATE_LABEL: Record<string, { label: string; tone: Tone }> = {
  verified: { label: "검증됨", tone: "ok" },
  available: { label: "사용 가능", tone: "neutral" },
  unreadable: { label: "읽을 수 없음", tone: "error" },
};

/**
 * 연속 조회 실패가 이 횟수를 넘으면 대화를 닫을 수 있게 한다(실행은 서버에서 계속된다). 조회는 계속하며
 * 다시 성공하면 실패 수가 0이 되어 다시 잠긴다(진행 중인 교체를 닫아 버리지 않기 위한 의도된 동작).
 */
export const RESTORE_POLL_FAILURE_UNLOCK = 5;

export type BackupHistoryTableProps = {
  items: BackupRecord[];
  /** 역할별 기대 백업 간격(시간). 최신 백업이 1.25배를 넘으면 신선도 경고. */
  expectedIntervalHours?: Record<string, number>;
  /** 행 동작(복원·검증·삭제). 권한에 따라 앱이 넣는다. */
  renderActions?: (item: BackupRecord) => React.ReactNode;
  /** 시각 표시(기본 ko-KR 로컬). */
  formatTime?: (iso: string) => string;
  isLoading?: boolean;
  /** 목록 조회 실패. 빈 목록·신선도 판정을 보이지 않는다. */
  error?: React.ReactNode;
  emptyText?: string;
  now?: Date;
};

function defaultTime(iso: string): string {
  const value = Date.parse(iso);
  return Number.isNaN(value) ? iso : new Date(value).toLocaleString("ko-KR", { hour12: false });
}

/** 백업 이력 표. 역할마다 최신 백업 신선도를 표 위에 알린다. */
export function BackupHistoryTable({
  items, expectedIntervalHours = {}, renderActions, formatTime = defaultTime, isLoading = false,
  error, emptyText = "백업이 없습니다.", now,
}: BackupHistoryTableProps) {
  const ready = !isLoading && !error;
  const stale = ready ? Object.entries(expectedIntervalHours).flatMap(([role, hours]) => {
    const verdict = isBackupStale(latestCreatedAt(items, role), hours, now);
    return verdict === false ? [] : [{ role, missing: verdict === null }];
  }) : [];
  const columns = renderActions ? 7 : 6;
  return (
    <div data-slot="backup-history" className="grid gap-2">
      {stale.length > 0 && (
        <p role="status" data-slot="backup-history-stale" className="text-sm text-kt-warning">
          {stale.map(({ role, missing }) => missing ? `${role}: 백업 없음` : `${role}: 최근 백업이 기대 간격보다 오래됨`).join(" · ")}
        </p>
      )}
      <Table aria-busy={isLoading || undefined}>
        <TableHeader>
          <TableRow>
            <TableHead>생성 시각</TableHead>
            <TableHead>역할</TableHead>
            <TableHead className="text-right">크기</TableHead>
            <TableHead>schema revision</TableHead>
            <TableHead>SHA-256</TableHead>
            <TableHead>상태</TableHead>
            {renderActions && <TableHead><span className="sr-only">동작</span></TableHead>}
          </TableRow>
        </TableHeader>
        <TableBody>
          {error ? (
            <TableRow><TableCell colSpan={columns}><span role="alert" className="text-destructive">{error}</span></TableCell></TableRow>
          ) : isLoading ? (
            <TableRow><TableCell colSpan={columns} className="text-muted-foreground">불러오는 중…</TableCell></TableRow>
          ) : items.length === 0 ? (
            <TableRow><TableCell colSpan={columns} className="text-muted-foreground">{emptyText}</TableCell></TableRow>
          ) : items.map((item) => {
            const state = STATE_LABEL[item.state] ?? { label: String(item.state), tone: "neutral" as const };
            return (
              <TableRow key={`${item.role}/${item.backup_id}`} data-state={item.state} data-testid={`backup-row-${item.backup_id}`}>
                <TableCell className="whitespace-nowrap">{item.created_at ? formatTime(item.created_at) : "—"}</TableCell>
                <TableCell>{item.role}</TableCell>
                <TableCell className="text-right tabular-nums">{formatBytes(item.size_bytes)}</TableCell>
                <TableCell className="font-mono text-xs">{item.schema_revision ?? "—"}</TableCell>
                <TableCell className="font-mono text-xs">
                  {item.sha256 ? (
                    <>
                      <span aria-hidden="true" title={item.sha256}>{item.sha256.slice(0, 12)}</span>
                      <span className="sr-only">{item.sha256}</span>
                    </>
                  ) : "—"}
                </TableCell>
                <TableCell>
                  <span className="inline-flex flex-wrap items-center gap-1">
                    <Badge tone={state.tone}>{state.label}</Badge>
                    {item.pinned && <Badge variant="outline">고정</Badge>}
                    {item.reason && <code className="text-xs text-muted-foreground">{item.reason}</code>}
                  </span>
                </TableCell>
                {renderActions && <TableCell className="text-right">{renderActions(item)}</TableCell>}
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </div>
  );
}

/** 같은 값이 겹쳐도 React key가 유일하도록 값과 출현 순번으로 key를 만든다. */
function keyed<T>(items: readonly T[], toKey: (item: T) => string): { key: string; item: T }[] {
  const seen = new Map<string, number>();
  return items.map((item) => {
    const base = toKey(item);
    const n = (seen.get(base) ?? 0) + 1;
    seen.set(base, n);
    return { key: `${base}#${n}`, item };
  });
}

function FindingList({ findings, ...props }: { findings: RestorePlan["findings"] } & React.ComponentProps<"ul">) {
  return (
    <ul {...props}>
      {keyed(findings, (f) => `${f.code}:${f.message}`).map(({ key, item }) => (
        <li key={key}><code className="text-xs">{item.code}</code>{item.message ? ` — ${item.message}` : ""}</li>
      ))}
    </ul>
  );
}

/** 복원 교체 계획: finding(차단 강조)·단계·안내. 읽기 전용 화면에서도 쓴다. */
export function RestorePlanView({ plan }: { plan: RestorePlan }) {
  const blocking = plan.findings.filter((finding) => finding.blocking);
  const warnings = plan.findings.filter((finding) => !finding.blocking);
  return (
    <div data-slot="restore-plan" data-can-run={plan.can_run} className="grid gap-3 text-sm">
      <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1">
        <dt className="text-muted-foreground">대상 DB</dt><dd className="font-mono break-all">{plan.database}</dd>
        <dt className="text-muted-foreground">백업</dt><dd className="font-mono break-all">{plan.backup_id}</dd>
        <dt className="text-muted-foreground">이전 DB 보존 이름</dt><dd className="font-mono break-all">{plan.previous}</dd>
      </dl>
      {blocking.length > 0 && (
        <div role="alert" data-slot="restore-plan-blocking" className="grid gap-1 rounded-md border border-destructive/40 p-2">
          <p className="font-medium text-destructive">실행할 수 없습니다</p>
          <FindingList findings={blocking} className="grid gap-1" />
        </div>
      )}
      {warnings.length > 0 && (
        <FindingList findings={warnings} data-slot="restore-plan-warnings" className="grid gap-1 text-kt-warning" />
      )}
      {plan.notes.length > 0 && (
        <ul className="grid list-disc gap-1 pl-5 text-muted-foreground">
          {keyed(plan.notes, (note) => note).map(({ key, item }) => <li key={key}>{item}</li>)}
        </ul>
      )}
      <ol className="grid gap-0.5 text-muted-foreground" aria-label="실행 단계">
        {plan.steps.map((step, index) => <li key={step}>{index + 1}. {RESTORE_PHASE_LABELS[step] ?? step}</li>)}
      </ol>
    </div>
  );
}

const PHASE_STATUS_LABEL: Record<RestorePhaseStatus | "unknown", string> = {
  pending: "대기", running: "진행 중", done: "완료", failed: "실패", rolled_back: "되돌림", unknown: "확인 불가",
};

export type RestorePhaseListProps = {
  run: RestoreRun | null;
  steps?: RestorePlan["steps"];
  /** 진행 조회가 실패했는가. 진행 중 단계는 성공으로 표시하지 않고 "확인 불가"로 둔다(설계 §8보다 넓게 모든 진행 단계). */
  pollFailed?: boolean;
};

/** 단계별 진행. 화면 낭독기에는 마지막으로 바뀐 단계만 알린다. */
export function RestorePhaseList({ run, steps, pollFailed = false }: RestorePhaseListProps) {
  const rows = phaseStatuses(run, steps).map((row) => ({
    ...row, status: (pollFailed && row.status === "running" ? "unknown" : row.status) as RestorePhaseStatus | "unknown",
  }));
  const latest = [...rows].reverse().find((row) => row.status !== "pending");
  return (
    <div data-slot="restore-phases" data-state={run?.state ?? "pending"} className="grid gap-1">
      <ol className="grid gap-1 text-sm">
        {rows.map((row) => (
          <li key={row.name} data-status={row.status} className="flex flex-wrap items-baseline gap-2">
            <span className="min-w-28">{RESTORE_PHASE_LABELS[row.name]}</span>
            <Badge tone={row.status === "done" ? "ok" : row.status === "failed" ? "error" : row.status === "rolled_back" || row.status === "unknown" ? "warn" : "neutral"}>
              {PHASE_STATUS_LABEL[row.status]}
            </Badge>
            {row.code && <code className="text-xs text-muted-foreground">{row.code}</code>}
            {row.message && <span className="text-xs text-muted-foreground">{row.message}</span>}
          </li>
        ))}
      </ol>
      <p className="sr-only" aria-live="polite">
        {latest ? `${RESTORE_PHASE_LABELS[latest.name]}: ${PHASE_STATUS_LABEL[latest.status]}` : ""}
      </p>
    </div>
  );
}

const RUN_RESULT: Record<RestoreRun["state"], { text: string; alert: boolean }> = {
  running: { text: "진행 중입니다.", alert: false },
  done: { text: "교체를 마쳤습니다. 복원본으로 서비스 중이며 이전 DB는 보존 기간 동안 남아 있습니다.", alert: false },
  failed: { text: "교체 전 단계에서 중단했습니다. 원래 DB로 서비스 중인지 상태 화면에서 확인하세요.", alert: true },
  rolled_back: { text: "교체 확인에 실패해 원래 DB로 되돌렸습니다. 복원본은 조사용으로 남아 있습니다.", alert: true },
  failed_latched: { text: "운영자 확인이 필요합니다. 복원본으로 서비스 중일 수 있습니다. 해소 전까지 다음 복원은 막힙니다.", alert: true },
};

export type RestoreSwapDialogProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** 계획 조회. 대화가 열릴 때와 "계획 다시 조회"에서 부른다. */
  loadPlan: () => Promise<RestorePlan>;
  /**
   * 실행 요청. 서버는 run_id를 즉시 돌려주고 비동기로 진행한다. 서버가 거절한 응답(4xx·오류 코드)은
   * 앱이 반드시 `RestoreRejectedError`로 바꿔 던진다. 그 밖의 실패(네트워크·시간 초과)는 결과를 모르는
   * 것으로 보고 계획의 run_id로 진행을 조회한다.
   */
  execute: (request: RestoreExecuteRequest) => Promise<{ run_id: string }>;
  /** 실행 기록 조회(앞 조회가 끝난 뒤 2초 간격). */
  loadRun: (runId: string) => Promise<RestoreRun>;
  title?: string;
};

type DialogState =
  | { step: "loading" }
  | { step: "error"; message: string }
  | { step: "confirm"; plan: RestorePlan }
  | { step: "running"; plan: RestorePlan; runId: string; run: RestoreRun | null; failures: number; polls: number };

type ConfirmFormProps = {
  id: string; plan: RestorePlan; reason: string; typed: string; reasonOk: boolean; phraseOk: boolean;
  onReason: (value: string) => void; onTyped: (value: string) => void; submitError: string | null;
};

function ConfirmForm({ id, plan, reason, typed, reasonOk, phraseOk, onReason, onTyped, submitError }: ConfirmFormProps) {
  return (
    <div className="grid gap-4">
      <RestorePlanView plan={plan} />
      {plan.can_run && (
        <>
          <div className="grid gap-1.5">
            <Label htmlFor={`${id}-reason`}>사유(감사 기록, {RESTORE_REASON_MIN}~{RESTORE_REASON_MAX}자)</Label>
            <Textarea id={`${id}-reason`} value={reason}
              onChange={(event) => onReason(event.target.value)}
              aria-invalid={reason.length > 0 && !reasonOk} />
          </div>
          <div className="grid gap-1.5">
            <p className="text-sm" id={`${id}-phrase-hint`}>
              확인하려면 <strong data-slot="restore-confirm-phrase" className="font-mono select-text">{plan.confirm_phrase}</strong>을(를) 그대로 입력하세요.
            </p>
            <Label htmlFor={`${id}-phrase`}>확인 문구</Label>
            <Input id={`${id}-phrase`} value={typed} autoComplete="off" spellCheck={false}
              onChange={(event) => onTyped(event.target.value)}
              aria-describedby={`${id}-phrase-hint ${id}-phrase-match`} />
            <p id={`${id}-phrase-match`} aria-live="polite" className="text-xs text-muted-foreground">
              {typed.length === 0 ? "" : phraseOk ? "문구가 일치합니다." : "문구가 일치하지 않습니다."}
            </p>
          </div>
        </>
      )}
      {submitError && <p className="text-sm text-destructive" role="alert">{submitError}</p>}
    </div>
  );
}

type RunningViewProps = {
  run: RestoreRun | null; plan: RestorePlan; runId: string; pollFailed: boolean; giveUp: boolean; finished: boolean;
};

function RunningView({ run, plan, runId, pollFailed, giveUp, finished }: RunningViewProps) {
  const result = finished && run ? RUN_RESULT[run.state] : null;
  return (
    <div className="grid gap-3">
      <RestorePhaseList run={run} steps={plan.steps} pollFailed={pollFailed} />
      {pollFailed && (
        <p className="text-sm text-kt-warning" role="status" data-slot="restore-poll-failed">
          {giveUp
            ? `진행 상태를 확인하지 못했습니다. 요청이 서버에 닿지 않았거나 교체가 서버에서 계속되고 있을 수 있습니다. 실행 ID ${runId}로 상태를 확인하세요.`
            : "진행 상태를 확인하지 못했습니다. 다시 확인하는 중입니다."}
        </p>
      )}
      {result && run && (
        <p className="text-sm" role={result.alert ? "alert" : "status"} data-slot="restore-result" data-state={run.state}>{result.text}</p>
      )}
    </div>
  );
}

type RunningState = Extract<DialogState, { step: "running" }>;

/** 실행 기록 조회. 조회 한 번 = effect 한 번이고, 앞 응답이 반영된 뒤(polls 증가) 다음 조회를 예약하므로 겹치지 않는다. */
function useRunPolling(
  open: boolean, state: DialogState, setState: React.Dispatch<React.SetStateAction<DialogState>>,
  loadRunRef: React.RefObject<(runId: string) => Promise<RestoreRun>>,
): boolean {
  const running = state.step === "running" ? state : null;
  const runId = running?.runId ?? null;
  const finished = running !== null && running.run !== null && running.run.state !== "running";
  const polls = running?.polls ?? 0;
  React.useEffect(() => {
    if (!open || !runId || finished) return;
    let alive = true;
    const settle = (patch: (prev: RunningState) => Partial<RunningState>) => {
      if (!alive) return;
      setState((prev) => prev.step === "running" && prev.runId === runId ? { ...prev, ...patch(prev), polls: prev.polls + 1 } : prev);
    };
    const timer = setTimeout(() => {
      loadRunRef.current(runId).then(
        (run) => settle(() => ({ run, failures: 0 })),
        () => settle((prev) => ({ failures: prev.failures + 1 })),
      );
    }, polls === 0 ? 0 : RESTORE_POLL_MS);
    return () => { alive = false; clearTimeout(timer); };
  }, [open, runId, finished, polls, setState, loadRunRef]);
  return finished;
}

type DialogActionsProps = {
  step: DialogState["step"]; submitting: boolean; locked: boolean; canSubmit: boolean; showRetry: boolean;
  onClose: () => void; onRetry: () => void; onSubmit: () => void;
};

function DialogActions({ step, submitting, locked, canSubmit, showRetry, onClose, onRetry, onSubmit }: DialogActionsProps) {
  if (step !== "confirm" && step !== "error") {
    return <DialogFooter><Button variant="outline" onClick={onClose} disabled={locked}>닫기</Button></DialogFooter>;
  }
  return (
    <DialogFooter>
      <Button variant="outline" onClick={onClose} disabled={submitting}>닫기</Button>
      {showRetry && <Button variant="outline" onClick={onRetry} disabled={submitting}>계획 다시 조회</Button>}
      {step === "confirm" && <Button variant="destructive" onClick={onSubmit} disabled={!canSubmit} loading={submitting}>복원 교체 실행</Button>}
    </DialogFooter>
  );
}

function blockWhen(locked: boolean) {
  return (event: Event) => { if (locked) event.preventDefault(); };
}

function useLatest<T>(value: T): React.RefObject<T> {
  const ref = React.useRef(value);
  React.useLayoutEffect(() => { ref.current = value; });
  return ref;
}

function useRestoreDialog({ open, onOpenChange, loadPlan, execute, loadRun }: RestoreSwapDialogProps) {
  const [state, setState] = React.useState<DialogState>({ step: "loading" });
  const [reason, setReason] = React.useState("");
  const [typed, setTyped] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);
  const [submitError, setSubmitError] = React.useState<string | null>(null);
  const loadPlanRef = useLatest(loadPlan);
  const executeRef = useLatest(execute);
  const loadRunRef = useLatest(loadRun);
  // 열 때마다 바뀌는 세대. 닫힌 뒤·다시 연 뒤 도착한 응답을 버린다.
  const generation = React.useRef(0);

  const fetchPlan = React.useCallback(() => {
    // 다시 조회할 때도 세대를 올려 늦게 도착한 이전 계획이 새 계획을 덮지 않게 한다.
    generation.current += 1;
    const mine = generation.current;
    setState({ step: "loading" });
    setSubmitError(null);
    loadPlanRef.current().then(
      (plan) => { if (generation.current === mine) setState({ step: "confirm", plan }); },
      () => { if (generation.current === mine) setState({ step: "error", message: "계획을 불러오지 못했습니다." }); },
    );
  }, [loadPlanRef]);

  React.useEffect(() => {
    if (!open) return;
    setReason("");
    setTyped("");
    setSubmitting(false);
    fetchPlan();
    return () => { generation.current += 1; };
  }, [open, fetchPlan]);

  const finished = useRunPolling(open, state, setState, loadRunRef);
  const failures = state.step === "running" ? state.failures : 0;
  const giveUp = failures >= RESTORE_POLL_FAILURE_UNLOCK;
  const locked = submitting || (state.step === "running" && !finished && !giveUp);
  const handleOpenChange = (next: boolean) => {
    if (!next && locked) return;
    onOpenChange(next);
  };
  const plan = state.step === "confirm" ? state.plan : null;
  const reasonOk = isRestoreReasonValid(reason);
  const phraseOk = plan !== null && typed === plan.confirm_phrase;
  const canSubmit = plan !== null && plan.can_run && reasonOk && phraseOk && !submitting;

  const submit = () => {
    if (plan === null || !canSubmit) return;
    const mine = generation.current;
    setSubmitting(true);
    setSubmitError(null);
    const toRunning = (id: string) => setState({ step: "running", plan, runId: id, run: null, failures: 0, polls: 0 });
    executeRef.current({ backup_id: plan.backup_id, run_id: plan.run_id, plan_digest: plan.plan_digest, confirm: typed, reason: pyStrip(reason) }).then(
      (result) => { if (generation.current === mine) { toRunning(result.run_id); setSubmitting(false); } },
      (error: unknown) => {
        if (generation.current !== mine) return;
        setSubmitting(false);
        const rejected = error instanceof RestoreRejectedError
          || (error instanceof Error && error.name === "RestoreRejectedError");
        if (rejected) setSubmitError(`실행 요청이 거부되었습니다(${(error as RestoreRejectedError).code ?? "unknown"}). 계획을 다시 조회하세요.`);
        else toRunning(plan.run_id); // 결과 불명: 서버가 받았을 수 있으므로 진행을 조회한다
      },
    );
  };
  return {
    state, reason, setReason, typed, setTyped, submitting, submitError, finished, giveUp, locked,
    pollFailed: failures > 0, reasonOk, phraseOk, canSubmit, handleOpenChange, fetchPlan, submit,
  };
}

/** 복원 교체 대화: 계획 → 사유·정확 문구 → 단계 진행. 실행 중에는 닫히지 않는다. */
export function RestoreSwapDialog(props: RestoreSwapDialogProps) {
  const { open, title = "백업으로 복원 교체" } = props;
  const id = React.useId();
  const {
    state, reason, setReason, typed, setTyped, submitting, submitError, finished, giveUp, locked,
    pollFailed, reasonOk, phraseOk, canSubmit, handleOpenChange, fetchPlan, submit,
  } = useRestoreDialog(props);
  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent
        size="lg"
        data-slot="restore-swap-dialog"
        data-step={state.step}
        showCloseButton={!locked}
        onEscapeKeyDown={blockWhen(locked)}
        onPointerDownOutside={blockWhen(locked)}
        onInteractOutside={blockWhen(locked)}
      >
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>
            staging DB에 복원하고 검증한 뒤 쓰기를 멈추고 이름을 바꿉니다. 실패하면 원래 DB를 유지하거나 되돌립니다.
          </DialogDescription>
        </DialogHeader>
        {state.step === "loading" && <p className="text-sm text-muted-foreground" role="status">계획을 확인하는 중…</p>}
        {state.step === "error" && <p className="text-sm text-destructive" role="alert">{state.message}</p>}
        {state.step === "confirm" && (
          <ConfirmForm id={id} plan={state.plan} reason={reason} typed={typed} reasonOk={reasonOk} phraseOk={phraseOk}
            onReason={setReason} onTyped={setTyped} submitError={submitError} />
        )}
        {state.step === "running" && (
          <RunningView run={state.run} plan={state.plan} runId={state.runId} pollFailed={pollFailed} giveUp={giveUp} finished={finished} />
        )}
        <DialogActions step={state.step} submitting={submitting} locked={locked} canSubmit={canSubmit}
          showRetry={state.step === "error" || submitError !== null}
          onClose={() => handleOpenChange(false)} onRetry={fetchPlan} onSubmit={submit} />
      </DialogContent>
    </Dialog>
  );
}
