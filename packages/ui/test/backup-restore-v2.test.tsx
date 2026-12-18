// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// manifest v2 표시: 이력 표 형식 열과 복원 계획 덤프 요약(엔진 1.9 후보). 옛 엔진 JSON(새 필드 없음)도 그대로 보인다.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { BACKUP_STANDARD_COLUMNS, BackupHistoryTable, RestorePlanView } from "../src/backup-restore";
import {
  RESTORE_PHASES, backupFormatLabel, restorePlanDumpLabel, type BackupRecord, type RestorePlan,
} from "../src/backup-restore-model";

function record(over: Partial<BackupRecord>): BackupRecord {
  return {
    role: "map_app", backup_id: "20261217T030000Z-1a2b3c4d", state: "available", reason: null,
    pinned: false, created_at: "2026-12-17T03:00:00Z", database: "kor_travel_map",
    size_bytes: 1024, sha256: "a".repeat(64), schema_revision: null, server_version: "18.1",
    source_instance: "shared", retention: "default", labels: {}, ...over,
  };
}

const PLAN: RestorePlan = {
  run_id: "20261217T040000Z-00aa11bb", backup_id: "20261217T030000Z-1a2b3c4d",
  database: "kor_travel_map", staging: "kor_travel_map__rs_00aa11bb",
  previous: "kor_travel_map__prev_20261217040000",
  confirm_phrase: "RESTORE kor_travel_map FROM 20261217T030000Z-1a2b3c4d", plan_digest: "t".repeat(64),
  findings: [], steps: [...RESTORE_PHASES], notes: [], can_run: true, current_oid: 1, dump_sha256: "a".repeat(64),
};

describe("manifest v2 표시", () => {
  it("형식 표기: directory 파일 수, custom, 옛 v1 표시, 모름", () => {
    expect(backupFormatLabel({ dump_format: "directory", file_count: 1204, schema_version: 2 })).toBe("directory · 파일 1,204개");
    expect(backupFormatLabel({ dump_format: "custom", file_count: 1, schema_version: 2 })).toBe("custom");
    expect(backupFormatLabel({ dump_format: "custom", file_count: 1, schema_version: 1 })).toBe("custom · v1");
    expect(backupFormatLabel({ dump_format: "directory", file_count: -1 })).toBe("directory");
    expect(backupFormatLabel({})).toBeNull();
  });

  it("계획 덤프 요약", () => {
    expect(restorePlanDumpLabel({ dump_format: "directory", dump_file_count: 12, restore_jobs: 4, manifest_version: 2 }))
      .toBe("directory · 파일 12개 · 병렬 복원 4 · manifest v2");
    expect(restorePlanDumpLabel({ dump_format: "custom", dump_file_count: 1, restore_jobs: 4, manifest_version: 1 }))
      .toBe("custom · 병렬 복원 4 · manifest v1(이전 형식)");
    expect(restorePlanDumpLabel({})).toBeNull();
  });

  it("형식 열은 표준 열이고 기본 열에는 없다", () => {
    expect(BACKUP_STANDARD_COLUMNS).toContain("format");
    const items = [
      record({ backup_id: "20261217T030000Z-00000002", schema_version: 2, dump_format: "directory", file_count: 7 }),
      record({ backup_id: "20261216T030000Z-00000001", schema_version: 1, dump_format: "custom", file_count: 1 }),
      record({ backup_id: "20261215T030000Z-00000000" }),
    ];
    const { unmount } = render(<BackupHistoryTable items={items} />);
    expect(screen.queryByRole("columnheader", { name: "형식" })).toBeNull();
    unmount();
    render(<BackupHistoryTable items={items} columns={["created_at", "backup_id", "format", "state"]} />);
    expect(screen.getByRole("columnheader", { name: "형식" })).toBeInTheDocument();
    const cells = Array.from(document.querySelectorAll('[data-slot="backup-history-format"]')).map((cell) => cell.textContent);
    expect(cells).toEqual(["directory · 파일 7개", "custom · v1", "—"]);
  });

  it("복원 계획은 덤프 형식을 보이고, 옛 엔진 계획은 줄을 그리지 않는다", () => {
    const { unmount } = render(<RestorePlanView plan={{ ...PLAN, manifest_version: 2, dump_format: "directory", dump_file_count: 12, restore_jobs: 4 }} />);
    expect(document.querySelector('[data-slot="restore-plan-dump"]')).toHaveTextContent("directory · 파일 12개 · 병렬 복원 4 · manifest v2");
    expect(screen.getByText("덤프")).toBeInTheDocument();
    unmount();
    render(<RestorePlanView plan={PLAN} />);
    expect(document.querySelector('[data-slot="restore-plan-dump"]')).toBeNull();
  });

  it("복원 확인 실패(RESTORE_INCOMPLETE)는 차단 finding으로 보인다", () => {
    render(<RestorePlanView plan={{ ...PLAN, can_run: false, findings: [
      { code: "RESTORE_INCOMPLETE", blocking: true, message: "복원에서 빠진 테이블 1개: app.things" },
    ] }} />);
    expect(screen.getByRole("alert")).toHaveTextContent("RESTORE_INCOMPLETE");
  });
});
