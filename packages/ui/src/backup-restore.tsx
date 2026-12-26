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
import { pyStrip, redactText } from "./ops-redaction.js";
import { cn } from "./utils.js";
import {
  RESTORE_PHASE_LABELS, RESTORE_POLL_MS, RESTORE_REASON_MAX, RESTORE_REASON_MIN, RestoreRejectedError, backupFormatLabel,
  formatBytes, isBackupStale, isRestoreReasonValid, latestCreatedAt, phaseStatuses, restorePlanDumpLabel,
  type BackupHistoryRow, type BackupRecord, type RestoreExecuteRequest, type RestorePhaseStatus, type RestorePlan,
  type RestoreRun,
} from "./backup-restore-model.js";
import { splitRequestId, thrownMessage, thrownRequestId, withRequestId } from "./request-id.js";
import { ErrorText } from "./request-id-note.js";

/** 상태 배지 색. `Badge`의 `tone`과 같다. */
export type BackupBadgeTone = "ok" | "neutral" | "error" | "warn" | "info";
export type BackupStateLabel = { label: string; tone: BackupBadgeTone };

/** 기본 상태 표기. 엔진 값(`available`·`verified`·`unreadable`)과 앱 카탈로그의 진행·실패·삭제·만료. */
export const BACKUP_STATE_LABELS: Readonly<Record<string, BackupStateLabel>> = {
  verified: { label: "검증됨", tone: "ok" },
  available: { label: "사용 가능", tone: "neutral" },
  unreadable: { label: "읽을 수 없음", tone: "error" },
  creating: { label: "생성 중", tone: "info" },
  failed: { label: "실패", tone: "error" },
  deleted: { label: "삭제됨", tone: "neutral" },
  expired: { label: "만료됨", tone: "neutral" },
};

/** 기본 보존 등급 표기(엔진 `retention`). 모르는 값은 그대로 보인다. */
export const BACKUP_RETENTION_LABELS: Readonly<Record<string, string>> = {
  default: "기본",
  scheduled: "정기",
  pinned: "고정",
};

export type BackupInventoryLabels = { ok: string; mismatch: string; unverified: string };
export const BACKUP_INVENTORY_LABELS: BackupInventoryLabels = { ok: "검증됨", mismatch: "불일치", unverified: "미검증" };

/**
 * 연속 조회 실패가 이 횟수를 넘으면 대화를 닫을 수 있게 한다(실행은 서버에서 계속된다). 조회는 계속하며
 * 다시 성공하면 실패 수가 0이 되어 다시 잠긴다(진행 중인 교체를 닫아 버리지 않기 위한 의도된 동작).
 */
export const RESTORE_POLL_FAILURE_UNLOCK = 5;

/**
 * 표준 열. `columns`에 적으면 그 순서로 보인다. 적지 않으면 예전 기본 열(`created_at`·`role`·(`showBackupId`면)
 * `backup_id`·`size`·`revision`·`sha256`·`state`)만 보인다.
 * - `name`: `display_name`, 없으면 `backup_id`(파일 이름형 목록 — PinVi·Manager·Geo).
 * - `profile`·`retention`·`expires_at`·`inventory`: 앱 공급 값(`BackupHistoryRow` 선택 필드).
 * - `dump_format`: 엔진 `dump_format`·`file_count`(`backupFormatLabel`). 형식이 없는 행은 빈 칸.
 */
export const BACKUP_STANDARD_COLUMNS = [
  "created_at", "role", "name", "backup_id", "size", "revision", "sha256", "state",
  "profile", "retention", "expires_at", "inventory", "dump_format",
] as const;
export type BackupStandardColumnId = (typeof BACKUP_STANDARD_COLUMNS)[number];

/** 정렬할 수 있는 표준 열. `extraColumns`의 `sortValue`가 있는 열은 그 `id`로 정렬한다. */
export type BackupStandardSortKey = "created_at" | "role" | "name" | "backup_id" | "size" | "state" | "profile" | "retention" | "expires_at";
/** 정렬 키: 표준 정렬 열 또는 `extraColumns`의 `id`. */
export type BackupSortKey = BackupStandardSortKey | (string & {});
export type BackupSort = { key: BackupSortKey; direction: "asc" | "desc" };

/** 앱 전용 열(예: Geo 백업 시점 토큰). 표준 열 `id`와 겹치면 쓰지 않는다. */
export type BackupExtraColumn<T extends BackupHistoryRow = BackupRecord> = {
  /** 열 식별자. `columns` 순서·정렬 키·`data-column`에 쓴다. 표준 열 이름·`actions`와 겹치면 안 된다. */
  id: string;
  /** 머리글. 글자가 아니면(아이콘 등) `headerLabel`을 함께 준다. */
  header: React.ReactNode;
  /** 머리글의 접근 가능한 이름(정렬 버튼·`th`의 `aria-label`). `header`가 문자열이 아니면 필수다(없으면 개발에서 알린다). */
  headerLabel?: string;
  cell: (item: T) => React.ReactNode;
  /** 주면 `sortable` 표에서 이 열로 정렬한다. `null`·`undefined`·NaN은 방향과 무관하게 끝. */
  sortValue?: (item: T) => number | string | null | undefined;
  /** 처음 누를 때 방향. 기본 `asc`. */
  firstSortDirection?: "asc" | "desc";
  /** 칸 정렬. 기본 `start`. */
  align?: "start" | "center" | "end";
  /** 머리글 폭(CSS 길이, 예: `8rem`). */
  width?: string;
  /** 칸 class(예: `font-mono text-xs`). */
  className?: string;
};

export type BackupHeaderLabels = Partial<Record<BackupStandardColumnId | "actions", string>>;

export type BackupHistoryTableProps<T extends BackupHistoryRow = BackupRecord> = {
  /** 표에 보일 행(앱이 역할 등으로 거른 목록이어도 된다). */
  items: T[];
  /**
   * 신선도 판정에 쓸 전체 목록(거르지 않은 목록). 주지 않으면 `items`로 판정한다. 역할 필터로 `items`를 줄이는
   * 화면은 여기에 전체 목록을 줘야 다른 역할이 "백업 없음"으로 잘못 보이지 않는다. `null`이면 아직 읽지 못한
   * 것이라 신선도를 판정하지 않는다.
   */
  freshnessItems?: readonly BackupHistoryRow[] | null;
  /** 역할별 기대 백업 간격(시간). 최신 백업이 1.25배를 넘으면 신선도 경고. */
  expectedIntervalHours?: Record<string, number>;
  /**
   * 신선도 표시. `stale`(기본)은 경고할 역할만 한 줄로, `all`은 기대 간격이 있는 역할마다 마지막 백업 경과 시간을
   * 목록으로 보이고 오래된 역할을 강조한다(Manager 패널).
   */
  freshnessDisplay?: "stale" | "all";
  /**
   * 보일 열과 순서(표준 열 `id`와 `extraColumns`의 `id`). 주면 `showBackupId`는 무시한다. 여기에 없는
   * `extraColumns`는 뒤에 붙는다. 동작 열은 `renderActions`가 있으면 늘 마지막이다.
   */
  columns?: readonly (BackupStandardColumnId | (string & {}))[];
  /** 앱 전용 열. */
  extraColumns?: readonly BackupExtraColumn<T>[];
  /** 표준 열 머리글 바꾸기(예: `{ revision: "alembic", name: "파일명", actions: "동작" }`). `actions`를 주면 보이는 글자가 된다. */
  headerLabels?: BackupHeaderLabels;
  /** 상태 표기 덧쓰기(기본 `BACKUP_STATE_LABELS`에 합친다). 모르는 상태는 값 그대로 neutral. */
  stateLabels?: Readonly<Record<string, BackupStateLabel>>;
  /** 보존 등급 표기 덧쓰기(기본 `BACKUP_RETENTION_LABELS`에 합친다). */
  retentionLabels?: Readonly<Record<string, string>>;
  /** profile 표기(값 → 이름). 없는 값은 그대로. */
  profileLabels?: Readonly<Record<string, string>>;
  /** 인벤토리 배지 문구. */
  inventoryLabels?: Partial<BackupInventoryLabels>;
  /** 행 동작(복원·검증·삭제). 권한에 따라 앱이 넣는다. */
  renderActions?: (item: T) => React.ReactNode;
  /** 행을 누르거나(동작 칸의 버튼·링크 제외) 행에 초점을 두고 Enter·Space를 누르면 부른다(상세 패널 선택). */
  onRowClick?: (item: T) => void;
  /** 선택된 행(`aria-current`·`data-active`). */
  isRowActive?: (item: T) => boolean;
  /** 행 `data-testid`. 기본 `backup-row-<backup_id>`. */
  getRowTestId?: (item: T) => string;
  /** 고를 수 있는 행(`onRowClick`)의 접근 가능한 이름(예: `백업 20261217… 상세 보기`). 주지 않으면 칸 내용을 읽는다. */
  getRowLabel?: (item: T) => string;
  /** 정렬 버튼 `data-testid`(정렬 키 → id, 예: PinVi `admin-table-sort-${key}`). 기본 없음. */
  sortButtonTestId?: (key: string) => string;
  /** 가로 스크롤 영역 `data-testid`(예: PinVi `admin-table-scroll`). */
  containerTestId?: string;
  /** 표 이름(화면 낭독기 caption). 가로 스크롤 영역 이름에도 쓴다. */
  caption?: string;
  /** 읽는 중 문구. 기본 `불러오는 중…`. */
  loadingText?: string;
  /** 시각 표시(기본 ko-KR 로컬). */
  formatTime?: (iso: string) => string;
  /** 만료 시각 표시(기본 ko-KR 날짜). */
  formatDate?: (iso: string) => string;
  /** 크기 단위. 기본 1024(KiB). */
  sizeBase?: 1000 | 1024;
  /** 크기 표기를 통째로 바꾼다(주면 `sizeBase`는 무시). */
  formatSize?: (bytes: number | null | undefined) => string;
  /** 값이 없는 칸 표기. 기본 `—`. */
  placeholder?: string;
  /** 백업 ID 열을 보인다. 기본 거짓. `columns`를 주면 무시한다. */
  showBackupId?: boolean;
  /** schema revision 열 머리글(예: Manager `alembic`). `headerLabels.revision`이 우선한다. */
  revisionLabel?: string;
  /** 열 머리글로 정렬한다. 기본 거짓(받은 순서 그대로). */
  sortable?: boolean;
  /** 처음 정렬(마운트 때 한 번만 읽는다). `sortable`일 때만 쓴다. 기본 생성 시각 내림차순. */
  defaultSort?: BackupSort;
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

function defaultDate(iso: string): string {
  const value = Date.parse(iso);
  return Number.isNaN(value) ? iso : new Date(value).toLocaleDateString("ko-KR");
}

/** 천 단위 쉼표 정수(음수·NaN은 `null`). */
function countText(value: number | null | undefined): string | null {
  return typeof value === "number" && Number.isFinite(value) && value >= 0 ? Math.trunc(value).toLocaleString("en-US") : null;
}

const DEFAULT_BACKUP_SORT: BackupSort = { key: "created_at", direction: "desc" };
const LEGACY_COLUMNS: readonly BackupStandardColumnId[] = ["created_at", "role", "size", "revision", "sha256", "state"];
const STANDARD_SET: ReadonlySet<string> = new Set([...BACKUP_STANDARD_COLUMNS, "actions"]);
const STANDARD_SORT_KEYS: ReadonlySet<string> = new Set<BackupStandardSortKey>([
  "created_at", "role", "name", "backup_id", "size", "state", "profile", "retention", "expires_at",
]);
const DESC_FIRST: ReadonlySet<string> = new Set(["created_at", "size"]);

function own<V>(table: Readonly<Record<string, V>> | undefined, key: string | null | undefined): V | undefined {
  return table && typeof key === "string" && Object.hasOwn(table, key) ? table[key] : undefined;
}

function timeValue(iso: string | null | undefined): number | null {
  const at = iso ? Date.parse(iso) : Number.NaN;
  return Number.isNaN(at) ? null : at;
}

type SortValue = number | string | null;

function standardSortValue(item: BackupHistoryRow, key: BackupStandardSortKey, stateLabels?: Readonly<Record<string, BackupStateLabel>>): SortValue {
  switch (key) {
    case "created_at": return timeValue(item.created_at);
    case "expires_at": return timeValue(item.expires_at);
    case "size": return typeof item.size_bytes === "number" && Number.isFinite(item.size_bytes) ? item.size_bytes : null;
    case "role": return item.role;
    case "backup_id": return item.backup_id;
    case "name": return item.display_name || item.backup_id;
    case "state": return (own(stateLabels, item.state) ?? own(BACKUP_STATE_LABELS, item.state))?.label ?? String(item.state);
    case "profile": return item.profile ?? null;
    case "retention": return item.retention ?? null;
  }
}

function normalizeSortValue(value: unknown): SortValue {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  return typeof value === "string" ? value : null;
}

export type BackupSortOptions<T extends BackupHistoryRow> = {
  /** 이 열들의 `sortValue`로도 정렬한다. */
  extraColumns?: readonly BackupExtraColumn<T>[];
  /** 상태는 보이는 이름으로 정렬한다(표의 `stateLabels`와 같은 덧쓰기). */
  stateLabels?: Readonly<Record<string, BackupStateLabel>>;
};

/**
 * 값이 없는 행은 방향과 무관하게 끝에 둔다. 같은 값은 받은 순서를 지킨다. 상태는 보이는 이름으로, 만료는 시각으로
 * 정렬한다. 모르는 키(정렬 값이 없는 열 포함)는 받은 순서 그대로다.
 */
export function sortBackupRows<T extends BackupHistoryRow>(items: readonly T[], sort: BackupSort,
  options: BackupSortOptions<T> = {}): T[] {
  const { extraColumns = [], stateLabels } = options;
  const extra = STANDARD_SORT_KEYS.has(sort.key) ? undefined : extraColumns.find((column) => column.id === sort.key);
  if (!STANDARD_SORT_KEYS.has(sort.key) && !extra?.sortValue) return [...items];
  const valueOf = (item: T): SortValue => extra?.sortValue
    ? normalizeSortValue(extra.sortValue(item))
    : standardSortValue(item, sort.key as BackupStandardSortKey, stateLabels);
  const sign = sort.direction === "asc" ? 1 : -1;
  return items
    .map((item, index) => ({ item, index, value: valueOf(item) }))
    .sort((a, b) => {
      if (a.value === null || b.value === null) {
        return a.value === b.value ? a.index - b.index : a.value === null ? 1 : -1;
      }
      const order = typeof a.value === "number" && typeof b.value === "number"
        ? a.value - b.value
        : String(a.value).localeCompare(String(b.value), "ko-KR");
      return order !== 0 ? order * sign : a.index - b.index;
    })
    .map(({ item }) => item);
}

type Align = "start" | "center" | "end";
const ALIGN_CLASS: Record<Align, string | undefined> = { start: undefined, center: "text-center", end: "text-right" };

function SortHead({ label, accessibleLabel, sortKey, sort, onSort, sortButtonTestId, className, style }: {
  label: React.ReactNode; accessibleLabel?: string; sortKey: string | null; sort: BackupSort | null;
  onSort: ((key: string) => void) | null; sortButtonTestId?: (key: string) => string;
  className?: string; style?: React.CSSProperties;
}) {
  if (!onSort || sortKey === null) {
    return <TableHead className={className} style={style} aria-label={accessibleLabel}>{label}</TableHead>;
  }
  const active = sort?.key === sortKey;
  const ariaSort = active ? (sort.direction === "asc" ? "ascending" : "descending") : "none";
  return (
    <TableHead className={className} style={style} aria-sort={ariaSort}>
      <button type="button" data-slot="backup-history-sort" data-sort-key={sortKey} aria-label={accessibleLabel}
        data-testid={sortButtonTestId?.(sortKey)}
        className="inline-flex min-h-6 max-md:min-h-11 pointer-coarse:min-h-11 pointer-coarse:min-w-11 items-center gap-1 rounded-sm font-medium focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-kt-focus"
        onClick={() => onSort(sortKey)}>
        {label}
        <span aria-hidden="true" className="text-muted-foreground">{active ? (sort.direction === "asc" ? "▲" : "▼") : "↕"}</span>
      </button>
    </TableHead>
  );
}

/** 칸을 그릴 때 쓰는 해석된 설정. */
type CellContext = {
  formatTime: (iso: string) => string;
  formatDate: (iso: string) => string;
  size: (bytes: number | null | undefined) => string;
  placeholder: string;
  stateLabels?: Readonly<Record<string, BackupStateLabel>>;
  retentionLabels?: Readonly<Record<string, string>>;
  profileLabels?: Readonly<Record<string, string>>;
  inventoryLabels: BackupInventoryLabels;
};

function InventoryCell({ inventory, ctx }: { inventory: BackupHistoryRow["inventory"]; ctx: CellContext }) {
  if (inventory === undefined || inventory === null) return <>{ctx.placeholder}</>;
  const { ok } = inventory;
  const badge = ok === true
    ? <Badge tone="ok">{ctx.inventoryLabels.ok}</Badge>
    : ok === false ? <Badge tone="error">{ctx.inventoryLabels.mismatch}</Badge>
      : <Badge tone="warn">{ctx.inventoryLabels.unverified}</Badge>;
  const present = countText(inventory.present);
  const total = countText(inventory.total);
  const missing = countText(inventory.missing);
  return (
    <span className="inline-flex flex-wrap items-center gap-1">
      {badge}
      {present !== null && total !== null && (
        <span className="text-xs tabular-nums text-muted-foreground">
          <span aria-hidden="true">{present}/{total}</span>
          <span className="sr-only">일치 {present} / 전체 {total}</span>
        </span>
      )}
      {missing !== null && inventory.missing! > 0 && <span className="text-xs tabular-nums text-destructive">누락 {missing}</span>}
    </span>
  );
}

function standardCell(id: BackupStandardColumnId, item: BackupHistoryRow, ctx: CellContext): React.ReactNode {
  const empty = ctx.placeholder;
  switch (id) {
    case "created_at":
      return <TableCell key={id} data-column={id} className="whitespace-nowrap">{item.created_at ? ctx.formatTime(item.created_at) : empty}</TableCell>;
    case "role":
      return <TableCell key={id} data-column={id}>{item.role || empty}</TableCell>;
    case "name":
      return <TableCell key={id} data-column={id} data-slot="backup-history-name" className="break-all select-text">{item.display_name || item.backup_id}</TableCell>;
    case "backup_id":
      return <TableCell key={id} data-column={id} data-slot="backup-history-id" className="font-mono text-xs break-all select-text">{item.backup_id}</TableCell>;
    case "size":
      return <TableCell key={id} data-column={id} className="text-right tabular-nums">{ctx.size(item.size_bytes)}</TableCell>;
    case "revision":
      return <TableCell key={id} data-column={id} className="font-mono text-xs">{item.schema_revision ?? empty}</TableCell>;
    case "sha256":
      return (
        <TableCell key={id} data-column={id} className="font-mono text-xs">
          {item.sha256 ? (
            <>
              <span aria-hidden="true" title={item.sha256}>{item.sha256.slice(0, 12)}</span>
              <span className="sr-only">{item.sha256}</span>
            </>
          ) : empty}
        </TableCell>
      );
    case "state": {
      const state = own(ctx.stateLabels, item.state) ?? own(BACKUP_STATE_LABELS, item.state) ?? { label: String(item.state), tone: "neutral" as const };
      return (
        <TableCell key={id} data-column={id}>
          <span className="inline-flex flex-wrap items-center gap-1">
            <Badge tone={state.tone}>{state.label}</Badge>
            {item.pinned && <Badge variant="outline">고정</Badge>}
            {item.reason && <code className="text-xs text-muted-foreground">{item.reason}</code>}
          </span>
        </TableCell>
      );
    }
    case "profile":
      return <TableCell key={id} data-column={id}>{item.profile ? own(ctx.profileLabels, item.profile) ?? item.profile : empty}</TableCell>;
    case "retention":
      return <TableCell key={id} data-column={id}>{item.retention
        ? own(ctx.retentionLabels, item.retention) ?? own(BACKUP_RETENTION_LABELS, item.retention) ?? item.retention
        : empty}</TableCell>;
    case "expires_at":
      return <TableCell key={id} data-column={id} className="whitespace-nowrap">{item.expires_at ? ctx.formatDate(item.expires_at) : empty}</TableCell>;
    case "inventory":
      return <TableCell key={id} data-column={id}><InventoryCell inventory={item.inventory} ctx={ctx} /></TableCell>;
    case "dump_format":
      return <TableCell key={id} data-column={id} data-slot="backup-history-format" className="whitespace-nowrap text-xs">{backupFormatLabel(item) ?? empty}</TableCell>;
  }
}

/** 해석된 열 하나: 표준 열 또는 앱 전용 열. */
type ResolvedColumn<T extends BackupHistoryRow> =
  | { kind: "standard"; id: BackupStandardColumnId }
  | { kind: "extra"; id: string; column: BackupExtraColumn<T> };

const DEFAULT_HEADERS: Record<BackupStandardColumnId, string> = {
  created_at: "생성 시각", role: "역할", name: "파일", backup_id: "백업 ID", size: "크기", revision: "schema revision",
  sha256: "SHA-256", state: "상태", profile: "profile", retention: "보존", expires_at: "만료", inventory: "인벤토리",
  dump_format: "형식",
};

declare const process: { env: { NODE_ENV?: string } } | undefined;
const reportedColumnIssues = new Set<string>();

/** 열 설정 실수는 운영에서 표를 멈추지 않고 그 열만 뺀다. 개발·시험에서는 같은 문구를 한 번 `console.error`로 알린다. */
function reportColumnIssue(message: string): void {
  if (typeof process !== "undefined" && process.env.NODE_ENV === "production") return;
  if (reportedColumnIssues.has(message)) return;
  reportedColumnIssues.add(message);
  console.error(`BackupHistoryTable: ${message}`);
}

function resolveColumns<T extends BackupHistoryRow>(columns: readonly string[] | undefined, showBackupId: boolean,
  extraColumns: readonly BackupExtraColumn<T>[]): ResolvedColumn<T>[] {
  const extras = new Map<string, BackupExtraColumn<T>>();
  for (const column of extraColumns) {
    if (STANDARD_SET.has(column.id)) reportColumnIssue(`extraColumns id "${column.id}"가 표준 열과 겹쳐 쓰지 않습니다.`);
    else if (extras.has(column.id)) reportColumnIssue(`extraColumns id "${column.id}"가 겹쳐 뒤의 것을 쓰지 않습니다.`);
    else {
      if (typeof column.header !== "string" && typeof column.header !== "number" && !column.headerLabel) {
        reportColumnIssue(`extraColumns "${column.id}" 머리글이 문자열이 아닙니다 — 글자로 읽히지 않으면(아이콘 등) headerLabel을 주세요.`);
      }
      extras.set(column.id, column);
    }
  }
  const order = columns ?? (showBackupId ? ["created_at", "role", "backup_id", ...LEGACY_COLUMNS.slice(2)] : LEGACY_COLUMNS);
  const seen = new Set<string>();
  const out: ResolvedColumn<T>[] = [];
  for (const id of order) {
    if (seen.has(id)) { reportColumnIssue(`columns에 "${id}"가 두 번 있습니다.`); continue; }
    const extra = extras.get(id);
    if (extra) out.push({ kind: "extra", id, column: extra });
    else if (STANDARD_SET.has(id) && id !== "actions") out.push({ kind: "standard", id: id as BackupStandardColumnId });
    else { reportColumnIssue(`columns의 "${id}"는 표준 열도 extraColumns도 아닙니다.`); continue; }
    seen.add(id);
  }
  for (const [id, column] of extras) if (!seen.has(id)) out.push({ kind: "extra", id, column });
  return out;
}

/**
 * 행 선택으로 보지 않을 누름: portal(대화·메뉴)에서 React로 올라온 누름, 동작 칸 안의 누름, 칸 안의 버튼·링크·입력.
 */
function ignoredRowEvent(event: React.SyntheticEvent<HTMLTableRowElement>): boolean {
  const target = event.target as Element | null;
  if (!target || !event.currentTarget.contains(target)) return true;
  if (target.closest?.('[data-slot="backup-history-actions"]')) return true;
  const hit = target.closest?.("a,button,input,select,textarea,summary,label,[role=button],[role=link],[role=checkbox],[role=menuitem],[contenteditable=true]");
  return !!hit && hit !== event.currentTarget && event.currentTarget.contains(hit);
}

/** 칸 글자를 끌어 고른 뒤 손을 뗀 누름(백업 ID 복사)은 행 선택으로 보지 않는다. */
function selectingText(row: HTMLElement): boolean {
  const selection = typeof window === "undefined" ? null : window.getSelection?.();
  return !!selection && !selection.isCollapsed && selection.toString().length > 0 && !!selection.anchorNode && row.contains(selection.anchorNode);
}

function BackupRow<T extends BackupHistoryRow>({ item, columns, ctx, renderActions, onRowClick, active, testId, label }: {
  item: T;
  columns: ResolvedColumn<T>[];
  ctx: CellContext;
  renderActions?: (item: T) => React.ReactNode;
  onRowClick?: (item: T) => void;
  active: boolean;
  testId: string;
  label?: string;
}) {
  const clickable = !!onRowClick;
  return (
    <TableRow data-state={item.state} data-testid={testId}
      data-active={active || undefined} aria-current={active ? "true" : undefined}
      tabIndex={clickable ? 0 : undefined} aria-label={clickable ? label : undefined}
      className={cn(clickable && "cursor-pointer focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-kt-focus",
        active && "bg-muted")}
      onClick={clickable ? (event) => { if (!ignoredRowEvent(event) && !selectingText(event.currentTarget)) onRowClick(item); } : undefined}
      onKeyDown={clickable ? (event) => {
        if (event.target !== event.currentTarget || (event.key !== "Enter" && event.key !== " ")) return;
        event.preventDefault();
        onRowClick(item);
      } : undefined}>
      {columns.map((column) => column.kind === "standard"
        ? standardCell(column.id, item, ctx)
        : (
          <TableCell key={`x:${column.id}`} data-column={column.id}
            className={cn(ALIGN_CLASS[column.column.align ?? "start"], column.column.className)}>
            {column.column.cell(item)}
          </TableCell>
        ))}
      {renderActions && <TableCell data-slot="backup-history-actions" className="text-right">{renderActions(item)}</TableCell>}
    </TableRow>
  );
}

/** 역할별 신선도 판정. 기대 간격이 있는 모든 역할의 최신 백업과 판정(`stale` 참·거짓, 백업 없음은 `missing`). */
function roleFreshness(items: readonly BackupHistoryRow[], expected: Record<string, number>, now?: Date):
  { role: string; latest: string | null; stale: boolean; missing: boolean }[] {
  return Object.entries(expected).map(([role, hours]) => {
    const latest = latestCreatedAt(items, role);
    const verdict = isBackupStale(latest, hours, now);
    return { role, latest, stale: verdict !== false, missing: verdict === null };
  });
}

function hoursAgo(iso: string, now?: Date): string {
  const hours = Math.max(0, Math.floor(((now ?? new Date()).getTime() - Date.parse(iso)) / 3_600_000));
  return `${hours.toLocaleString("en-US")}시간 전`;
}

function FreshnessNotice({ entries, display, now }: {
  entries: ReturnType<typeof roleFreshness>; display: "stale" | "all"; now?: Date;
}) {
  const stale = entries.filter((entry) => entry.stale);
  // 알림(live region)에는 경고할 역할만 둔다. `all`의 경과 시간 목록은 매 렌더 바뀌므로 live region 밖에 둔다.
  const notice = stale.length > 0 && (
    <p role="status" data-slot="backup-history-stale" className="text-sm text-kt-warning">
      {stale.map(({ role, missing }) => missing ? `${role}: 백업 없음` : `${role}: 최근 백업이 기대 간격보다 오래됨`).join(" · ")}
    </p>
  );
  if (display === "stale" || entries.length === 0) return notice || null;
  return (
    <>
      <ul data-slot="backup-history-freshness" aria-label="역할별 마지막 백업" className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
        {entries.map(({ role, latest, stale: old, missing }) => (
          <li key={role} data-role={role} data-stale={old || undefined} className={old ? "text-kt-warning" : "text-muted-foreground"}>
            {missing || !latest
              ? `${role}: 백업 없음`
              : `${role}: 마지막 백업 ${hoursAgo(latest, now)}${old ? " — 기대 간격보다 오래됨" : ""}`}
          </li>
        ))}
      </ul>
      {notice}
    </>
  );
}

/** 정렬 상태. `sortable`이 아니면 받은 순서 그대로이고 머리글 버튼도 없다. */
function useBackupSort<T extends BackupHistoryRow>(items: T[], sortable: boolean, defaultSort: BackupSort,
  extraColumns: readonly BackupExtraColumn<T>[], stateLabels?: Readonly<Record<string, BackupStateLabel>>) {
  const [sort, setSort] = React.useState<BackupSort>(defaultSort);
  if (sortable && !STANDARD_SORT_KEYS.has(defaultSort.key) && !extraColumns.some((column) => column.id === defaultSort.key && column.sortValue)) {
    reportColumnIssue(`defaultSort 키 "${defaultSort.key}"로 정렬할 열이 없어 받은 순서로 둡니다.`);
  }
  const firstDirection = React.useCallback((key: string): "asc" | "desc" => {
    if (STANDARD_SORT_KEYS.has(key)) return DESC_FIRST.has(key) ? "desc" : "asc";
    return extraColumns.find((column) => column.id === key)?.firstSortDirection ?? "asc";
  }, [extraColumns]);
  const onSort = React.useCallback((key: string) => {
    setSort((prev) => prev.key === key
      ? { key, direction: prev.direction === "asc" ? "desc" : "asc" }
      : { key, direction: firstDirection(key) });
  }, [firstDirection]);
  const rows = React.useMemo(() => sortable ? sortBackupRows(items, sort, { extraColumns, stateLabels }) : items,
    [items, sort, sortable, extraColumns, stateLabels]);
  return { rows, sort: sortable ? sort : null, onSort: sortable ? onSort : null };
}

function sortKeyOf<T extends BackupHistoryRow>(column: ResolvedColumn<T>): string | null {
  if (column.kind === "extra") return column.column.sortValue ? column.id : null;
  return STANDARD_SORT_KEYS.has(column.id) ? column.id : null;
}

function BackupTableHead<T extends BackupHistoryRow>({ columns, sort, onSort, sortButtonTestId, headerLabels, revisionLabel, hasActions }: {
  columns: ResolvedColumn<T>[];
  sort: BackupSort | null;
  onSort: ((key: string) => void) | null;
  sortButtonTestId?: (key: string) => string;
  headerLabels?: BackupHeaderLabels;
  revisionLabel?: string;
  hasActions: boolean;
}) {
  const headerOf = (id: BackupStandardColumnId): string =>
    own(headerLabels, id) ?? (id === "revision" ? revisionLabel : undefined) ?? DEFAULT_HEADERS[id];
  const actionsLabel = own(headerLabels, "actions");
  return (
    <TableHeader>
      <TableRow>
        {columns.map((column) => column.kind === "standard" ? (
          <SortHead key={column.id} label={headerOf(column.id)} sortKey={sortKeyOf(column)} sort={sort} onSort={onSort}
            sortButtonTestId={sortButtonTestId} className={column.id === "size" ? "text-right" : undefined} />
        ) : (
          <SortHead key={`x:${column.id}`} label={column.column.header} accessibleLabel={column.column.headerLabel}
            sortKey={sortKeyOf(column)} sort={sort} onSort={onSort} sortButtonTestId={sortButtonTestId}
            className={ALIGN_CLASS[column.column.align ?? "start"]}
            style={column.column.width ? { width: column.column.width } : undefined} />
        ))}
        {hasActions && (
          <TableHead className={actionsLabel ? "text-right" : undefined}>
            {actionsLabel ?? <span className="sr-only">동작</span>}
          </TableHead>
        )}
      </TableRow>
    </TableHeader>
  );
}

function BackupTableBody<T extends BackupHistoryRow>({ rows, columns, ctx, error, isLoading, loadingText, emptyText, renderActions,
  onRowClick, isRowActive, getRowTestId, getRowLabel }: {
  rows: T[];
  columns: ResolvedColumn<T>[];
  ctx: CellContext;
  error: React.ReactNode;
  isLoading: boolean;
  loadingText: string;
  emptyText: string;
  renderActions?: (item: T) => React.ReactNode;
  onRowClick?: (item: T) => void;
  isRowActive?: (item: T) => boolean;
  getRowTestId?: (item: T) => string;
  getRowLabel?: (item: T) => string;
}) {
  const span = columns.length + Number(!!renderActions);
  let message: React.ReactNode = null;
  if (error) message = <TableCell colSpan={span}><span role="alert" className="text-destructive">{typeof error === "string" ? <ErrorText>{error}</ErrorText> : error}</span></TableCell>;
  else if (isLoading) message = <TableCell colSpan={span} className="text-muted-foreground">{loadingText}</TableCell>;
  else if (rows.length === 0) message = <TableCell colSpan={span} className="text-muted-foreground">{emptyText}</TableCell>;
  return (
    <TableBody>
      {message ? <TableRow>{message}</TableRow> : keyed(rows, (item) => `${item.role}/${item.backup_id}`).map(({ key, item }) => (
        <BackupRow key={key} item={item} columns={columns} ctx={ctx} renderActions={renderActions} onRowClick={onRowClick}
          active={isRowActive?.(item) ?? false} testId={getRowTestId?.(item) ?? `backup-row-${item.backup_id}`}
          label={getRowLabel?.(item)} />
      ))}
    </TableBody>
  );
}

function cellContext<T extends BackupHistoryRow>(props: BackupHistoryTableProps<T>): CellContext {
  const placeholder = props.placeholder ?? "—";
  const { formatSize, sizeBase = 1024 } = props;
  return {
    formatTime: props.formatTime ?? defaultTime,
    formatDate: props.formatDate ?? defaultDate,
    placeholder,
    stateLabels: props.stateLabels,
    retentionLabels: props.retentionLabels,
    profileLabels: props.profileLabels,
    // 앱 `formatSize`는 예전처럼 값이 없어도 부른다. 기본 표기만 `placeholder`를 쓴다.
    size: formatSize ?? ((bytes: number | null | undefined) =>
      bytes == null || !Number.isFinite(bytes) || bytes < 0 ? placeholder : formatBytes(bytes, { base: sizeBase })),
    inventoryLabels: { ...BACKUP_INVENTORY_LABELS, ...props.inventoryLabels },
  };
}

/** 백업 이력 표. 역할마다 최신 백업 신선도를 표 위에 알린다. */
export function BackupHistoryTable<T extends BackupHistoryRow = BackupRecord>(props: BackupHistoryTableProps<T>) {
  const { items, freshnessItems, expectedIntervalHours = EMPTY_INTERVALS, freshnessDisplay = "stale", columns: columnOrder,
    extraColumns = EMPTY_EXTRAS, showBackupId = false, sortable = false, defaultSort = DEFAULT_BACKUP_SORT,
    isLoading = false, error, emptyText = "백업이 없습니다.", loadingText = "불러오는 중…", now, caption } = props;
  const typedExtras = extraColumns as readonly BackupExtraColumn<T>[];
  const columns = React.useMemo(() => resolveColumns(columnOrder, showBackupId, typedExtras), [columnOrder, showBackupId, typedExtras]);
  const { rows, sort, onSort } = useBackupSort(items, sortable, defaultSort, typedExtras, props.stateLabels);
  const freshnessSource = freshnessItems === undefined ? items : freshnessItems;
  const freshness = !isLoading && !error && freshnessSource !== null ? roleFreshness(freshnessSource, expectedIntervalHours, now) : [];
  return (
    <div data-slot="backup-history" className="grid gap-2">
      <FreshnessNotice entries={freshness} display={freshnessDisplay} now={now} />
      <Table aria-busy={isLoading || undefined} containerAriaLabel={caption ? `${caption} (가로 스크롤)` : undefined}
        containerTestId={props.containerTestId}>
        {caption && <caption className="sr-only">{caption}</caption>}
        <BackupTableHead columns={columns} sort={sort} onSort={onSort} sortButtonTestId={props.sortButtonTestId} headerLabels={props.headerLabels}
          revisionLabel={props.revisionLabel} hasActions={!!props.renderActions} />
        <BackupTableBody rows={rows} columns={columns} ctx={cellContext(props)} error={error} isLoading={isLoading}
          loadingText={loadingText} emptyText={emptyText} renderActions={props.renderActions} onRowClick={props.onRowClick}
          isRowActive={props.isRowActive} getRowTestId={props.getRowTestId} getRowLabel={props.getRowLabel} />
      </Table>
    </div>
  );
}

const EMPTY_INTERVALS: Record<string, number> = {};
const EMPTY_EXTRAS: readonly BackupExtraColumn<never>[] = [];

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
  const dumpLabel = restorePlanDumpLabel(plan);
  return (
    <div data-slot="restore-plan" data-can-run={plan.can_run} className="grid gap-3 text-sm">
      <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1">
        <dt className="text-muted-foreground">대상 DB</dt><dd className="font-mono break-all">{plan.database}</dd>
        <dt className="text-muted-foreground">백업</dt><dd className="font-mono break-all">{plan.backup_id}</dd>
        <dt className="text-muted-foreground">이전 DB 보존 이름</dt><dd className="font-mono break-all">{plan.previous}</dd>
        {dumpLabel !== null && (
          <><dt className="text-muted-foreground">덤프</dt><dd data-slot="restore-plan-dump">{dumpLabel}</dd></>
        )}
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

const RESTORE_POLL_LIMIT_MS = 5 * 60_000;

const RUN_RESULT: Record<RestoreRun["state"], { text: string; alert: boolean }> = {
  running: { text: "진행 중입니다.", alert: false },
  done: { text: "교체를 마쳤습니다. 복원본으로 서비스 중이며 이전 DB는 보존 기간 동안 남아 있습니다.", alert: false },
  failed: { text: "복원 교체에 실패했습니다. 상태 화면에서 서비스 중인 DB를 확인하세요.", alert: true },
  rolled_back: { text: "교체 확인에 실패해 원래 DB로 되돌렸습니다. 복원본은 조사용으로 남아 있습니다.", alert: true },
  failed_latched: { text: "운영자 확인이 필요합니다. 복원본으로 서비스 중일 수 있습니다. 해소 전까지 다음 복원은 막힙니다.", alert: true },
};

function restoreResult(run: RestoreRun, runId: string) {
  if (run.state === "running" && run.abandoned === true) {
    return { alert: true, text: `복원 작업이 중단되었습니다. 다시 실행하지 마세요. 운영자에게 실행 ID ${runId}를 전달해 서비스 중인 DB 확인과 잠금 해소를 요청하세요.` };
  }
  if (run.state === "failed" && run.resolution === "kept_restored") {
    return { alert: true, text: "교체 후 확인에 실패했지만 복원본을 유지했습니다. 서비스 상태와 쓰기 재개 여부를 확인하세요." };
  }
  return Object.hasOwn(RUN_RESULT, run.state) ? RUN_RESULT[run.state]
    : { alert: true, text: `결과를 확인할 수 없습니다. 다시 실행하지 말고 실행 ID ${runId}로 상태를 확인하세요.` };
}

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

/** 정해 둔 안내와, 앱이 넘긴 오류의 문구. */
type Failure = { message: string; reason: string | null };

/** 번호는 한 번만 보인다. 앱의 문구가 있으면 그 끝에 붙인다. */
function failure(message: string, reason: string | null, error: unknown): Failure {
  const requestId = thrownRequestId(error);
  return reason ? { message, reason: withRequestId(redactText(splitRequestId(reason).message), requestId) } : { message: withRequestId(message, requestId), reason };
}

function FailureText({ message, reason }: Failure) {
  return <div role="alert" className="grid gap-1 text-sm text-destructive"><ErrorText>{message}</ErrorText>{reason && <ErrorText>{reason}</ErrorText>}</div>;
}

type DialogState =
  | { step: "loading" }
  | { step: "error"; failure: Failure }
  | { step: "confirm"; plan: RestorePlan }
  | { step: "running"; plan: RestorePlan; runId: string; run: RestoreRun | null; failures: number; expired: boolean; polls: number };

type ConfirmFormProps = {
  id: string; plan: RestorePlan; reason: string; typed: string; reasonOk: boolean; phraseOk: boolean;
  onReason: (value: string) => void; onTyped: (value: string) => void; submitError: Failure | null;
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
      {submitError && <FailureText {...submitError} />}
    </div>
  );
}

type RunningViewProps = {
  run: RestoreRun | null; plan: RestorePlan; runId: string; pollFailed: boolean; giveUp: boolean; finished: boolean;
};

function RunningView({ run, plan, runId, pollFailed, giveUp, finished }: RunningViewProps) {
  const result = finished && run ? restoreResult(run, runId) : null;
  return (
    <div className="grid gap-3">
      <RestorePhaseList run={run} steps={plan.steps} pollFailed={pollFailed || finished} />
      {pollFailed && (
        <p className="text-sm text-kt-warning" role="status" data-slot="restore-poll-failed">
          {giveUp
            ? `진행 상태를 확인할 수 없습니다. 서버에서 교체가 계속될 수 있습니다. 다시 실행하지 말고 실행 ID ${runId}로 상태를 확인하세요.`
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
  const finished = running !== null && running.run !== null && (running.run.state !== "running" || running.run.abandoned === true);
  const stopped = finished || running?.expired === true;
  // 성공 응답이 반복되거나 응답이 오지 않아도 최초 조회부터 같은 기한을 적용한다.
  React.useEffect(() => {
    if (!open || !runId || stopped) return;
    const deadline = setTimeout(() => {
      setState((prev) => prev.step === "running" && prev.runId === runId ? { ...prev, expired: true } : prev);
    }, RESTORE_POLL_LIMIT_MS);
    return () => clearTimeout(deadline);
  }, [open, runId, stopped, setState]);
  const polls = running?.polls ?? 0;
  React.useEffect(() => {
    if (!open || !runId || stopped) return;
    let alive = true;
    const settle = (patch: (prev: RunningState) => Partial<RunningState>) => {
      if (!alive) return;
      setState((prev) => prev.step === "running" && prev.runId === runId && !prev.expired ? { ...prev, ...patch(prev), polls: prev.polls + 1 } : prev);
    };
    const timer = setTimeout(() => {
      loadRunRef.current(runId).then(
        (run) => settle(() => ({ run, failures: 0 })),
        () => settle((prev) => ({ failures: prev.failures + 1 })),
      );
    }, polls === 0 ? 0 : RESTORE_POLL_MS);
    return () => { alive = false; clearTimeout(timer); };
  }, [open, runId, stopped, polls, setState, loadRunRef]);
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
  const [submitError, setSubmitError] = React.useState<Failure | null>(null);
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
      (error: unknown) => { if (generation.current === mine) setState({ step: "error", failure: failure("계획을 불러오지 못했습니다.", thrownMessage(error), error) }); },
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
  const giveUp = (state.step === "running" && state.expired && !finished) || failures >= RESTORE_POLL_FAILURE_UNLOCK;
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
    const toRunning = (id: string) => setState({ step: "running", plan, runId: id, run: null, failures: 0, expired: false, polls: 0 });
    executeRef.current({ backup_id: plan.backup_id, run_id: plan.run_id, plan_digest: plan.plan_digest, confirm: typed, reason: pyStrip(reason) }).then(
      (result) => { if (generation.current === mine) { toRunning(result.run_id); setSubmitting(false); } },
      (error: unknown) => {
        if (generation.current !== mine) return;
        setSubmitting(false);
        const rejected = error instanceof RestoreRejectedError
          || (error instanceof Error && error.name === "RestoreRejectedError");
        if (rejected) {
          const { code = "unknown", message } = error as RestoreRejectedError;
          // 문구를 넘기지 않으면 문구 자리에 코드가 들어 있다.
          const reason = splitRequestId(message).message === code ? null : message;
          setSubmitError(failure(`실행 요청이 거부되었습니다(${code}). 계획을 다시 조회하세요.`, reason, error));
        }
        else toRunning(plan.run_id); // 결과 불명: 서버가 받았을 수 있으므로 진행을 조회한다
      },
    );
  };
  return {
    state, reason, setReason, typed, setTyped, submitting, submitError, finished, giveUp, locked,
    pollFailed: giveUp || failures > 0, reasonOk, phraseOk, canSubmit, handleOpenChange, fetchPlan, submit,
  };
}

/** 복원 교체 대화: 계획 → 사유·정확 문구 → 단계 진행. 진행 확인 중에는 닫기를 제한한다. */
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
            staging DB에 복원하고 검증한 뒤 쓰기를 멈추고 이름을 바꿉니다. 교체 후에는 서비스 상태를 확인하세요.
          </DialogDescription>
        </DialogHeader>
        {state.step === "loading" && <p className="text-sm text-muted-foreground" role="status">계획을 확인하는 중…</p>}
        {state.step === "error" && <FailureText {...state.failure} />}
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
