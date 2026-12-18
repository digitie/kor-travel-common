// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 형식 검사 전용(`npm run check:examples`): manifest v2 선택 필드가 앱 행 타입과 맞물리는 방식을 고정한다.
// vitest가 아니라 tsc가 읽는다 — 어긋나면 컴파일 오류다.
import type { BackupHistoryRow, BackupRecord } from "../src/backup-restore-model";
import { BackupHistoryTable } from "../src/backup-restore";

// 1) 형식 필드가 없는 행(앱 카탈로그 등)과 엔진 JSON 모두 행으로 받는다.
export const legacyRow: BackupHistoryRow = { role: "map_app", backup_id: "20261217T030000Z-1a2b3c4d", state: "available" };
export const v2Row: BackupHistoryRow = {
  ...legacyRow, schema_version: 2, dump_format: "directory", file_count: 7, sha256_kind: "content_digest",
};
export const record = (row: BackupRecord): BackupHistoryRow => row;

// 2) 앱 행 타입이 예약 필드(schema_version·dump_format·file_count)를 같은 형으로 확장하면 제약을 만족한다.
type CompatibleRow = BackupHistoryRow & { schema_version?: BackupRecord["schema_version"]; file_count?: number | null; extra: string };
export const compatible = <T extends BackupHistoryRow>(items: T[]) => BackupHistoryTable<T>({ items });
export const okItems: CompatibleRow[] = [{ ...legacyRow, extra: "x" }];
compatible(okItems);

// 3) 예약 필드를 다른 형으로 쓰는 앱 행 타입은 `T extends BackupHistoryRow` 제약에서 컴파일 오류다
//    (CHANGELOG Breaking: UI 예약 필드). 아래 줄이 오류가 아니게 되면 예약이 풀린 것이다.
type ConflictingRow = { role: string; backup_id: string; state: string; schema_version: string };
export const conflicting: ConflictingRow[] = [{ role: "r", backup_id: "b", state: "s", schema_version: "two" }];
// @ts-expect-error schema_version이 문자열이면 BackupHistoryRow(숫자 또는 null)와 맞지 않는다.
compatible(conflicting);
