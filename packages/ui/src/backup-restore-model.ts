// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// DB 백업·복원 hot-swap 관리 UI의 JSON 형식. Python `kortravelcommon.db_backup`·`db_restore_swap`의
// `to_json()`·실행 기록과 같다(설계 docs/architecture/backup-restore.md §8). 서버 전용 코드 없음.
import { pyStrip } from "./ops-redaction.js";

/** 복원 교체 단계 순서(Python `PHASES`). */
export const RESTORE_PHASES = [
  "preflight", "restoring", "carrying", "validating", "draining", "switching", "verifying", "done",
] as const;
export type RestorePhaseName = (typeof RESTORE_PHASES)[number];

/** 실행 기록 상태(Python `RUN_STATES`). */
export const RESTORE_RUN_STATES = ["running", "done", "failed", "rolled_back", "failed_latched"] as const;
export type RestoreRunState = (typeof RESTORE_RUN_STATES)[number];

export type RestorePhaseStatus = "pending" | "running" | "done" | "failed" | "rolled_back";

export const RESTORE_PHASE_LABELS: Record<RestorePhaseName, string> = {
  preflight: "사전 점검",
  restoring: "staging 복원",
  carrying: "DB 속성 이월",
  validating: "검증",
  draining: "쓰기 정지·세션 종료",
  switching: "이름 교체",
  verifying: "교체 확인",
  done: "완료",
};

export type BackupRecord = {
  role: string;
  backup_id: string;
  /** 엔진은 `available`·`unreadable`을 낸다. 앱이 최근 검증 결과를 합쳐 `verified`로 바꿀 수 있다. */
  state: "available" | "verified" | "unreadable";
  reason: string | null;
  pinned: boolean;
  created_at: string | null;
  database: string | null;
  size_bytes: number | null;
  sha256: string | null;
  schema_revision: string | null;
  server_version: string | null;
  source_instance: string | null;
  retention: "default" | "scheduled" | "pinned" | null;
  labels: Record<string, string>;
  /** manifest 판(엔진 1.9 후보부터). 1은 옛 custom 한 파일 형식이다. 옛 엔진 JSON에는 없다. */
  schema_version?: 1 | 2 | (number & {}) | null;
  /** 덤프 형식(`directory`·`custom`). 옛 엔진 JSON에는 없다. */
  dump_format?: BackupDumpFormat | null;
  /** 덤프를 이루는 파일 수(custom은 1). 옛 엔진 JSON에는 없다. */
  file_count?: number | null;
  /**
   * `sha256`의 뜻: `file`은 덤프 파일 하나의 sha256, `content_digest`는 directory 덤프의 파일 목록 digest
   * (`SHA256SUMS`의 `db.dir/…` 줄을 `sha256sum`한 값). 옛 엔진 JSON에는 없다.
   */
  sha256_kind?: BackupSha256Kind | null;
};

/** `BackupRecord.sha256`의 뜻. 모르는 값도 그대로 받는다. */
export type BackupSha256Kind = "file" | "content_digest" | (string & {});

/** 덤프 형식. 엔진은 `directory`(manifest v2 기본)와 `custom`을 낸다. 모르는 값도 그대로 받는다. */
export type BackupDumpFormat = "directory" | "custom" | (string & {});

export type RestoreFinding = { code: string; blocking: boolean; message: string };

export type RestorePlan = {
  run_id: string;
  backup_id: string;
  database: string;
  staging: string;
  previous: string;
  confirm_phrase: string;
  plan_digest: string;
  findings: RestoreFinding[];
  steps: RestorePhaseName[];
  notes: string[];
  can_run: boolean;
  current_oid: number | null;
  dump_sha256: string | null;
  /** 덤프 manifest 판·형식·파일 수·복원 병렬 수(엔진 1.9 후보부터, 옛 엔진 JSON에는 없다). */
  manifest_version?: number | null;
  dump_format?: BackupDumpFormat | null;
  dump_file_count?: number | null;
  restore_jobs?: number | null;
};

export type RestorePhase = {
  name: RestorePhaseName;
  status: Exclude<RestorePhaseStatus, "pending">;
  started_at: string | null;
  finished_at: string | null;
  code: string | null;
  message: string;
};

export type RestoreRun = {
  run_id: string;
  kind: "restore_swap" | "rollback" | "drill";
  role: string;
  backup_id?: string;
  database: { name: string; oid: number | null };
  staging?: { name: string; oid: number | null };
  previous?: { name: string; oid: number | null };
  state: RestoreRunState;
  phases: RestorePhase[];
  executor: string;
  requester: string | null;
  reason: string;
  started_at: string;
  finished_at: string | null;
  plan_digest?: string;
  parent_run_id?: string;
  ever_latched?: boolean;
  rolled_back_by?: string;
  resolved_by?: string;
  resolved_at?: string;
  resolution?: "smoke_passed" | "kept_restored" | "rolled_back" | "not_swapped";
};

/** 실행 요청 본문. 서버가 문구·token·권한을 다시 판정한다. */
export type RestoreExecuteRequest = {
  backup_id: string;
  run_id: string;
  plan_digest: string;
  confirm: string;
  reason: string;
};

/** 엔진 `db_restore_swap._check_reason`(Python `str.strip()` 뒤 5~500자)과 같은 판정. */
export const RESTORE_REASON_MIN = 5;
export const RESTORE_REASON_MAX = 500;
/** 진행 조회 간격(설계 §8). */
export const RESTORE_POLL_MS = 2000;

export function isRestoreReasonValid(reason: string): boolean {
  const length = [...pyStrip(reason)].length;
  return length >= RESTORE_REASON_MIN && length <= RESTORE_REASON_MAX;
}

/** 단계별 표시 상태. 기록에 없는 단계는 대기. */
export function phaseStatuses(run: RestoreRun | null | undefined, steps: readonly RestorePhaseName[] = RESTORE_PHASES):
  { name: RestorePhaseName; status: RestorePhaseStatus; code: string | null; message: string }[] {
  const byName = new Map((run?.phases ?? []).map((phase) => [phase.name, phase]));
  return steps.map((name) => {
    const phase = byName.get(name);
    return { name, status: phase?.status ?? "pending", code: phase?.code ?? null, message: phase?.message ?? "" };
  });
}

/** 원천·부가 파일 대조 요약(예: Geo source 인벤토리). `ok`가 `null`이면 대조하지 않았다(미검증). */
export type BackupInventorySummary = {
  ok: boolean | null;
  /** 대조한 항목 수. */
  total?: number | null;
  /** 일치한 항목 수. */
  present?: number | null;
  /** 없거나 어긋난 항목 수. */
  missing?: number | null;
};

/**
 * 이력 표가 읽는 최소 행. manifest v1 엔진의 `BackupRecord`가 이 모양을 만족하고, 다른 형식(예: Manager의 옛
 * manifest·파일 목록, Geo artifact 카탈로그)도 이 필드만 채우면 같은 표를 쓴다. v1 전용 값(sha256·schema revision
 * 등)은 없으면 `—`다. `state`·`retention`은 엔진 값 밖의 문자열도 받는다(Geo `creating`·`failed`, 앱 정의 보존 등급).
 * `display_name`·`profile`·`expires_at`·`inventory`는 엔진이 내지 않는 앱 공급 값이다(manifest v1은 그대로).
 */
export type BackupHistoryRow = Pick<BackupRecord, "role" | "backup_id"> & {
  state: BackupRecord["state"] | (string & {});
  retention?: BackupRecord["retention"] | (string & {});
  /** 사람이 읽는 파일·artifact 이름. "파일" 열은 이것이 없으면 `backup_id`를 보인다. */
  display_name?: string | null;
  /** 백업 profile(예: Geo `serving-ready`·`lean-serving`·`forensic`). */
  profile?: string | null;
  /** 보존 만료 시각(ISO 8601). 없으면 만료 없음. */
  expires_at?: string | null;
  inventory?: BackupInventorySummary | null;
} & Partial<Pick<BackupRecord, "reason" | "pinned" | "created_at" | "size_bytes" | "sha256" | "schema_revision"
  | "schema_version" | "dump_format" | "file_count" | "sha256_kind">>;

function countLabel(value: number | null | undefined): string | null {
  return typeof value === "number" && Number.isInteger(value) && value >= 0 ? value.toLocaleString("en-US") : null;
}

/**
 * 형식 열 표기: `directory · 파일 1,204개`, `custom`, 옛 manifest는 끝에 `· v1`. 형식을 모르면 `null`(빈 칸 표기).
 */
export function backupFormatLabel(row: Pick<BackupHistoryRow, "dump_format" | "file_count" | "schema_version">): string | null {
  if (!row.dump_format) return null;
  const parts: string[] = [String(row.dump_format)];
  const files = countLabel(row.file_count);
  if (row.dump_format === "directory" && files !== null) parts.push(`파일 ${files}개`);
  if (row.schema_version === 1) parts.push("v1");
  return parts.join(" · ");
}

/** 계획의 덤프 요약: `directory · 파일 12개 · 병렬 복원 4 · manifest v2`. 옛 엔진 계획(형식 없음)이면 `null`. */
export function restorePlanDumpLabel(plan: Pick<RestorePlan, "dump_format" | "dump_file_count" | "restore_jobs" | "manifest_version">): string | null {
  if (!plan.dump_format) return null;
  const parts: string[] = [String(plan.dump_format)];
  const files = countLabel(plan.dump_file_count);
  if (plan.dump_format === "directory" && files !== null) parts.push(`파일 ${files}개`);
  const jobs = countLabel(plan.restore_jobs);
  if (jobs !== null && plan.restore_jobs! > 0) parts.push(`병렬 복원 ${jobs}`);
  const version = countLabel(plan.manifest_version);
  if (version !== null) parts.push(plan.manifest_version === 1 ? "manifest v1(이전 형식)" : `manifest v${version}`);
  return parts.join(" · ");
}

/** 복원·신선도 판정에 쓸 수 없는 상태(엔진 `unreadable`과 앱 카탈로그의 진행·실패·삭제·만료). */
export const BACKUP_UNUSABLE_STATES: ReadonlySet<string> = new Set(["unreadable", "creating", "failed", "deleted", "expired"]);

/** 역할의 최신 백업 생성 시각(정렬 순서와 무관하게 최댓값). 쓸 수 없는 상태(`BACKUP_UNUSABLE_STATES`)는 뺀다. */
export function latestCreatedAt(items: readonly BackupHistoryRow[], role: string): string | null {
  let best: { at: number; iso: string } | null = null;
  for (const item of items) {
    if (item.role !== role || BACKUP_UNUSABLE_STATES.has(item.state) || !item.created_at) continue;
    const at = Date.parse(item.created_at);
    if (!Number.isNaN(at) && (best === null || at > best.at)) best = { at, iso: item.created_at };
  }
  return best?.iso ?? null;
}

/** 확정 거부(서버가 코드로 거절: 문구·token·권한·계획 차단). 그 밖의 실패는 결과 불명으로 본다. */
export class RestoreRejectedError extends Error {
  constructor(readonly code: string, message?: string) {
    super(message ?? code);
    this.name = "RestoreRejectedError";
  }
}

/** 최신 백업이 기대 간격의 1.25배를 넘었는지(신선도 경고). 시각을 읽지 못하면 null. */
export function isBackupStale(latestCreatedAt: string | null | undefined, expectedIntervalHours: number, now: Date = new Date()): boolean | null {
  if (!latestCreatedAt || !(expectedIntervalHours > 0)) return null;
  const created = Date.parse(latestCreatedAt);
  if (Number.isNaN(created)) return null;
  return now.getTime() - created > expectedIntervalHours * 1.25 * 3_600_000;
}

/**
 * 백업 크기 표기. 기본 2진(`1.5 KiB`), `{ base: 1000 }`이면 10진(`1.5 KB`). 숫자가 1000 이상이면 천 단위
 * 쉼표를 넣는다(`1,023.5 KiB`, `3,072.0 TiB`). 반올림해 다음 단위에 닿으면 올린다.
 */
export function formatBytes(bytes: number | null | undefined, options: { base?: 1000 | 1024 } = {}): string {
  if (bytes == null || !Number.isFinite(bytes) || bytes < 0) return "—";
  const base = options.base === 1000 ? 1000 : 1024;
  const units = base === 1024 ? ["B", "KiB", "MiB", "GiB", "TiB"] : ["B", "KB", "MB", "GB", "TB"];
  let value = bytes;
  let unit = 0;
  while (value >= base && unit < units.length - 1) {
    value /= base;
    unit += 1;
  }
  // 반올림 뒤 기준값에 닿으면(999,999 B → 1,000.0 KB) 한 단위 올린다.
  if (unit > 0 && unit < units.length - 1 && Number(value.toFixed(1)) >= base) {
    value /= base;
    unit += 1;
  }
  const text = unit === 0
    ? Math.trunc(value).toLocaleString("en-US")
    : value.toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  return `${text} ${units[unit]}`;
}
