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
import {
  RESTORE_PHASE_LABELS, RESTORE_POLL_MS, RESTORE_REASON_MAX, RESTORE_REASON_MIN, formatBytes,
  isBackupStale, isRestoreReasonValid, phaseStatuses,
  type BackupRecord, type RestoreExecuteRequest, type RestorePhaseStatus, type RestorePlan,
  type RestoreRun,
} from "./backup-restore-model.js";

const STATE_LABEL: Record<BackupRecord["state"], { label: string; tone: "ok" | "neutral" | "error" }> = {
  verified: { label: "검증됨", tone: "ok" },
  available: { label: "사용 가능", tone: "neutral" },
  unreadable: { label: "읽을 수 없음", tone: "error" },
};

export type BackupHistoryTableProps = {
  items: BackupRecord[];
  /** 역할별 기대 백업 간격(시간). 최신 백업이 1.25배를 넘으면 신선도 경고. */
  expectedIntervalHours?: Record<string, number>;
  /** 행 동작(복원·검증·삭제). 권한에 따라 앱이 넣는다. */
  renderActions?: (item: BackupRecord) => React.ReactNode;
  /** 시각 표시(기본 ko-KR 로컬). */
  formatTime?: (iso: string) => string;
  isLoading?: boolean;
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
  emptyText = "백업이 없습니다.", now,
}: BackupHistoryTableProps) {
  const stale = Object.entries(expectedIntervalHours).flatMap(([role, hours]) => {
    const latest = items.find((item) => item.role === role && item.state !== "unreadable" && item.created_at);
    const verdict = isBackupStale(latest?.created_at, hours, now);
    return verdict === false ? [] : [{ role, missing: verdict === null }];
  });
  return (
    <div data-slot="backup-history" className="grid gap-2">
      {!isLoading && stale.length > 0 && (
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
          {isLoading ? (
            <TableRow><TableCell colSpan={renderActions ? 7 : 6} className="text-muted-foreground">불러오는 중…</TableCell></TableRow>
          ) : items.length === 0 ? (
            <TableRow><TableCell colSpan={renderActions ? 7 : 6} className="text-muted-foreground">{emptyText}</TableCell></TableRow>
          ) : items.map((item) => {
            const state = STATE_LABEL[item.state];
            return (
              <TableRow key={`${item.role}/${item.backup_id}`} data-state={item.state} data-testid={`backup-row-${item.backup_id}`}>
                <TableCell className="whitespace-nowrap">{item.created_at ? formatTime(item.created_at) : "—"}</TableCell>
                <TableCell>{item.role}</TableCell>
                <TableCell className="text-right tabular-nums">{formatBytes(item.size_bytes)}</TableCell>
                <TableCell className="font-mono text-xs">{item.schema_revision ?? "—"}</TableCell>
                <TableCell className="font-mono text-xs" title={item.sha256 ?? undefined}>{item.sha256 ? item.sha256.slice(0, 12) : "—"}</TableCell>
                <TableCell>
                  <span className="inline-flex flex-wrap gap-1">
                    <Badge tone={state.tone} title={item.reason ?? undefined}>{state.label}</Badge>
                    {item.pinned && <Badge variant="outline">고정</Badge>}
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
          <ul className="grid gap-1">
            {blocking.map((finding, index) => (
              <li key={`${finding.code}-${index}`}><code className="text-xs">{finding.code}</code>{finding.message ? ` — ${finding.message}` : ""}</li>
            ))}
          </ul>
        </div>
      )}
      {warnings.length > 0 && (
        <ul data-slot="restore-plan-warnings" className="grid gap-1 text-kt-warning">
          {warnings.map((finding, index) => (
            <li key={`${finding.code}-${index}`}><code className="text-xs">{finding.code}</code>{finding.message ? ` — ${finding.message}` : ""}</li>
          ))}
        </ul>
      )}
      {plan.notes.length > 0 && (
        <ul className="grid list-disc gap-1 pl-5 text-muted-foreground">
          {plan.notes.map((note) => <li key={note}>{note}</li>)}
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
  /** 진행 조회가 실패했는가. 교체 중이면 성공으로 표시하지 않고 "확인 불가"로 둔다. */
  pollFailed?: boolean;
};

/** 단계별 진행. */
export function RestorePhaseList({ run, steps, pollFailed = false }: RestorePhaseListProps) {
  const rows = phaseStatuses(run, steps);
  return (
    <ol data-slot="restore-phases" data-state={run?.state ?? "pending"} aria-live="polite" className="grid gap-1 text-sm">
      {rows.map((row) => {
        const unknown = pollFailed && row.status === "running";
        const status = unknown ? "unknown" : row.status;
        return (
          <li key={row.name} data-status={status} className="flex flex-wrap items-baseline gap-2">
            <span className="min-w-28">{RESTORE_PHASE_LABELS[row.name]}</span>
            <Badge tone={status === "done" ? "ok" : status === "failed" ? "error" : status === "rolled_back" || status === "unknown" ? "warn" : "neutral"}>
              {PHASE_STATUS_LABEL[status]}
            </Badge>
            {row.code && <code className="text-xs text-muted-foreground">{row.code}</code>}
            {row.message && <span className="text-xs text-muted-foreground">{row.message}</span>}
          </li>
        );
      })}
    </ol>
  );
}

const RUN_RESULT: Record<RestoreRun["state"], string> = {
  running: "진행 중입니다.",
  done: "교체를 마쳤습니다. 이전 DB는 보존 기간 동안 남아 있습니다.",
  failed: "교체하지 못했습니다. 서비스 DB는 바뀌지 않았습니다.",
  rolled_back: "확인에 실패해 원래 DB로 되돌렸습니다.",
  failed_latched: "운영자 확인이 필요합니다. 다음 복원은 해소 전까지 막힙니다.",
};

export type RestoreSwapDialogProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** 계획 조회. 대화가 열릴 때 부른다. */
  loadPlan: () => Promise<RestorePlan>;
  /** 실행 요청. 서버는 run_id를 즉시 돌려주고 비동기로 진행한다. */
  execute: (request: RestoreExecuteRequest) => Promise<{ run_id: string }>;
  /** 실행 기록 조회(2초 간격). */
  loadRun: (runId: string) => Promise<RestoreRun>;
  title?: string;
};

type DialogState =
  | { step: "loading" }
  | { step: "error"; message: string }
  | { step: "confirm"; plan: RestorePlan }
  | { step: "running"; plan: RestorePlan; runId: string; run: RestoreRun | null; pollFailed: boolean };

/** 복원 교체 대화: 계획 → 사유·정확 문구 → 단계 진행. 실행 중에는 닫히지 않는다. */
export function RestoreSwapDialog({ open, onOpenChange, loadPlan, execute, loadRun, title = "백업으로 복원 교체" }: RestoreSwapDialogProps) {
  const [state, setState] = React.useState<DialogState>({ step: "loading" });
  const [reason, setReason] = React.useState("");
  const [typed, setTyped] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);
  const [submitError, setSubmitError] = React.useState<string | null>(null);
  const id = React.useId();

  React.useEffect(() => {
    if (!open) return;
    let alive = true;
    setState({ step: "loading" });
    setReason("");
    setTyped("");
    setSubmitError(null);
    loadPlan().then(
      (plan) => { if (alive) setState({ step: "confirm", plan }); },
      () => { if (alive) setState({ step: "error", message: "계획을 불러오지 못했습니다." }); },
    );
    return () => { alive = false; };
  }, [open, loadPlan]);

  const runId = state.step === "running" ? state.runId : null;
  const finished = state.step === "running" && state.run !== null && state.run.state !== "running";
  React.useEffect(() => {
    if (!runId || finished) return;
    let alive = true;
    const tick = () => {
      loadRun(runId).then(
        (run) => { if (alive) setState((prev) => prev.step === "running" ? { ...prev, run, pollFailed: false } : prev); },
        () => { if (alive) setState((prev) => prev.step === "running" ? { ...prev, pollFailed: true } : prev); },
      );
    };
    tick();
    const timer = setInterval(tick, RESTORE_POLL_MS);
    return () => { alive = false; clearInterval(timer); };
  }, [runId, finished, loadRun]);

  const locked = submitting || (state.step === "running" && !finished);
  const handleOpenChange = (next: boolean) => {
    if (!next && locked) return;
    onOpenChange(next);
  };

  const plan = state.step === "confirm" || state.step === "running" ? state.plan : null;
  const reasonOk = isRestoreReasonValid(reason);
  const phraseOk = plan !== null && typed === plan.confirm_phrase;
  const canSubmit = state.step === "confirm" && state.plan.can_run && reasonOk && phraseOk && !submitting;

  const submit = () => {
    if (state.step !== "confirm" || !canSubmit) return;
    const current = state.plan;
    setSubmitting(true);
    setSubmitError(null);
    execute({ backup_id: current.backup_id, run_id: current.run_id, plan_token: current.plan_token, confirm: typed, reason: reason.trim() }).then(
      (result) => { setState({ step: "running", plan: current, runId: result.run_id, run: null, pollFailed: false }); setSubmitting(false); },
      () => { setSubmitError("실행 요청이 거부되었습니다. 계획을 다시 확인하세요."); setSubmitting(false); },
    );
  };

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent
        size="lg"
        data-slot="restore-swap-dialog"
        data-step={state.step}
        showCloseButton={!locked}
        onEscapeKeyDown={(event) => { if (locked) event.preventDefault(); }}
        onPointerDownOutside={(event) => { if (locked) event.preventDefault(); }}
        onInteractOutside={(event) => { if (locked) event.preventDefault(); }}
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
          <div className="grid gap-4">
            <RestorePlanView plan={state.plan} />
            {state.plan.can_run && (
              <>
                <div className="grid gap-1.5">
                  <Label htmlFor={`${id}-reason`}>사유(감사 기록, {RESTORE_REASON_MIN}~{RESTORE_REASON_MAX}자)</Label>
                  <Textarea id={`${id}-reason`} value={reason} maxLength={RESTORE_REASON_MAX}
                    onChange={(event) => setReason(event.target.value)}
                    aria-invalid={reason.length > 0 && !reasonOk} />
                </div>
                <div className="grid gap-1.5">
                  <p className="text-sm" id={`${id}-phrase-hint`}>
                    확인하려면 <strong data-slot="restore-confirm-phrase" className="font-mono select-text">{state.plan.confirm_phrase}</strong>을(를) 그대로 입력하세요.
                  </p>
                  <Label htmlFor={`${id}-phrase`}>확인 문구</Label>
                  <Input id={`${id}-phrase`} value={typed} autoComplete="off" spellCheck={false}
                    onChange={(event) => setTyped(event.target.value)}
                    onPaste={(event) => event.preventDefault()}
                    aria-describedby={`${id}-phrase-hint ${id}-phrase-match`} />
                  <p id={`${id}-phrase-match`} aria-live="polite" className="text-xs text-muted-foreground">
                    {typed.length === 0 ? "" : phraseOk ? "문구가 일치합니다." : "문구가 일치하지 않습니다."}
                  </p>
                </div>
              </>
            )}
            {submitError && <p className="text-sm text-destructive" role="alert">{submitError}</p>}
          </div>
        )}
        {state.step === "running" && (
          <div className="grid gap-3">
            <RestorePhaseList run={state.run} steps={state.plan.steps} pollFailed={state.pollFailed} />
            {state.pollFailed && <p className="text-sm text-kt-warning" role="status">진행 상태를 확인하지 못했습니다. 다시 확인하는 중입니다.</p>}
            {finished && state.run && <p className="text-sm" role="status" data-slot="restore-result" data-state={state.run.state}>{RUN_RESULT[state.run.state]}</p>}
          </div>
        )}
        <DialogFooter>
          {state.step === "confirm" ? (
            <>
              <Button variant="outline" onClick={() => handleOpenChange(false)} disabled={submitting}>닫기</Button>
              <Button variant="destructive" onClick={submit} disabled={!canSubmit} loading={submitting}>복원 교체 실행</Button>
            </>
          ) : (
            <Button variant="outline" onClick={() => handleOpenChange(false)} disabled={locked}>닫기</Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
