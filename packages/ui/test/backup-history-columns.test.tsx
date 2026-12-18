// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 백업 이력 표 표준 선택 열·extraColumns·행 선택·신선도 목록(앱 목록 대체, UI 1.6.1 후보).
import { fireEvent, render, screen, within } from "@testing-library/react";
import { createPortal } from "react-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BackupHistoryTable, sortBackupRows, type BackupExtraColumn } from "../src/backup-restore";
import { latestCreatedAt, type BackupHistoryRow } from "../src/backup-restore-model";

type GeoRow = BackupHistoryRow & { serving_version: string | null };

function geo(over: Partial<GeoRow> & Pick<GeoRow, "backup_id">): GeoRow {
  return {
    role: "geo", state: "available", created_at: "2026-12-17T03:00:00Z", size_bytes: 1_500_000,
    display_name: `${over.backup_id}.dump`, profile: "serving-ready", retention: "scheduled",
    expires_at: "2027-01-17T03:00:00Z", inventory: { ok: true, total: 1240, present: 1240, missing: 0 },
    serving_version: "dv1-0123456789abcdef0123456789abcdef", ...over,
  };
}

const SERVING_COL: BackupExtraColumn<GeoRow> = {
  id: "serving", header: "백업 시점 토큰", className: "font-mono text-xs",
  cell: (item) => item.serving_version ? `${item.serving_version.slice(0, 16)}…` : "-",
  sortValue: (item) => item.serving_version,
};

const headers = () => screen.getAllByRole("columnheader").map((th) => th.textContent?.replace(/[▲▼↕]/g, "").trim());

afterEach(() => vi.restoreAllMocks());

describe("백업 이력 표 — 열 구성", () => {
  it("열을 주지 않으면 예전 기본 열 그대로다", () => {
    const { unmount } = render(<BackupHistoryTable items={[geo({ backup_id: "a" })]} extraColumns={[]} />);
    expect(headers()).toEqual(["생성 시각", "역할", "크기", "schema revision", "SHA-256", "상태"]);
    unmount();
    render(<BackupHistoryTable items={[]} showBackupId renderActions={() => null} />);
    expect(headers()).toEqual(["생성 시각", "역할", "백업 ID", "크기", "schema revision", "SHA-256", "상태", "동작"]);
    expect(screen.getByText("백업이 없습니다.").closest("td")).toHaveAttribute("colspan", "8");
  });

  it("Geo 목록을 1:1로 옮긴다: 순서·머리글·표준 선택 열·토큰 extra 열", () => {
    render(
      <BackupHistoryTable<GeoRow>
        caption="백업 artifact 목록"
        items={[
          geo({ backup_id: "b1", inventory: { ok: false, total: 1240, present: 1237, missing: 3 } }),
          geo({ backup_id: "b2", state: "creating", inventory: { ok: null }, profile: "forensic", retention: "pinned", expires_at: null, serving_version: null }),
        ]}
        columns={["name", "state", "serving", "profile", "size", "retention", "expires_at", "inventory"]}
        extraColumns={[SERVING_COL]}
        headerLabels={{ name: "file", state: "state", profile: "profile", size: "size", retention: "retention", expires_at: "expires", actions: "action" }}
        retentionLabels={{ default: "default", scheduled: "scheduled", pinned: "pinned" }}
        profileLabels={{ "serving-ready": "serving-ready" }}
        formatDate={(iso) => iso.slice(0, 10)}
        sizeBase={1000}
        placeholder="-"
        renderActions={(item) => <button type="button" title="삭제">삭제 {item.backup_id}</button>}
      />,
    );
    expect(screen.getByRole("table", { name: "백업 artifact 목록" })).toBeTruthy();
    expect(headers()).toEqual(["file", "state", "백업 시점 토큰", "profile", "size", "retention", "expires", "인벤토리", "action"]);
    const first = screen.getByTestId("backup-row-b1");
    const cell = (row: HTMLElement, column: string) => row.querySelector(`[data-column="${column}"]`)!;
    expect(cell(first, "name").textContent).toBe("b1.dump");
    expect(cell(first, "serving").textContent).toBe("dv1-0123456789ab…");
    expect(cell(first, "serving").className).toContain("font-mono");
    expect(cell(first, "size").textContent).toBe("1.5 MB");
    expect(cell(first, "retention").textContent).toBe("scheduled");
    expect(cell(first, "expires_at").textContent).toBe("2027-01-17");
    expect(cell(first, "inventory").textContent).toBe("불일치1,237/1,240일치 1,237 / 전체 1,240누락 3");
    expect(within(cell(first, "inventory") as HTMLElement).getByText("1,237/1,240")).toHaveAttribute("aria-hidden", "true");
    const second = screen.getByTestId("backup-row-b2");
    expect(cell(second, "state").textContent).toBe("생성 중");
    expect(cell(second, "profile").textContent).toBe("forensic");
    expect(cell(second, "expires_at").textContent).toBe("-");
    expect(cell(second, "inventory").textContent).toBe("미검증");
    expect(cell(second, "serving").textContent).toBe("-");
    expect(screen.queryByText("생성 시각")).toBeNull();
  });

  it("표준 열 id와 겹치거나 모르는 열은 빼고 개발에서 한 번 알린다", () => {
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    const clash: BackupExtraColumn<GeoRow> = { id: "size", header: "겹침", cell: () => "x" };
    render(<BackupHistoryTable<GeoRow> items={[geo({ backup_id: "a" })]} columns={["name", "nope", "name", "size"]}
      extraColumns={[clash, SERVING_COL, { ...SERVING_COL, header: "둘째" }]} />);
    expect(headers()).toEqual(["파일", "크기", "백업 시점 토큰"]);
    const messages = error.mock.calls.map((call) => String(call[0]));
    expect(messages.some((m) => m.includes('"size"'))).toBe(true);
    expect(messages.some((m) => m.includes('"nope"'))).toBe(true);
    expect(messages.some((m) => m.includes('"name"가 두 번'))).toBe(true);
    expect(messages.some((m) => m.includes('"serving"가 겹쳐'))).toBe(true);
  });

  it("동작 머리글은 기본 화면 낭독기 전용이고 headerLabels.actions를 주면 보인다", () => {
    const { rerender } = render(<BackupHistoryTable items={[]} renderActions={() => null} />);
    expect(screen.getByText("동작").className).toContain("sr-only");
    rerender(<BackupHistoryTable items={[]} renderActions={() => null} headerLabels={{ actions: "restore", revision: "alembic" }} revisionLabel="무시" />);
    expect(screen.getByRole("columnheader", { name: "restore" })).toBeTruthy();
    expect(screen.getByRole("columnheader", { name: "alembic" })).toBeTruthy();
  });

  it("상태 표기 덧쓰기와 프로토타입 이름 상태", () => {
    render(<BackupHistoryTable items={[
      geo({ backup_id: "a", state: "pending_review" }), geo({ backup_id: "b", state: "constructor" }), geo({ backup_id: "c", state: "failed" }),
    ]} stateLabels={{ pending_review: { label: "검토 대기", tone: "warn" } }} />);
    expect(screen.getByText("검토 대기")).toBeTruthy();
    expect(screen.getByText("constructor")).toBeTruthy();
    expect(screen.getByText("실패")).toBeTruthy();
  });
});

describe("백업 이력 표 — 앱 선택자·이름", () => {
  it("정렬 버튼·스크롤 영역 testid와 읽는 중 문구", () => {
    const { rerender } = render(<BackupHistoryTable items={[geo({ backup_id: "a" })]} sortable containerTestId="admin-table-scroll"
      sortButtonTestId={(key) => `admin-table-sort-${key === "state" ? "status" : key}`} columns={["name", "state"]} />);
    expect(screen.getByTestId("admin-table-scroll")).toBeTruthy();
    expect(screen.getByTestId("admin-table-sort-name").closest("th")).toHaveAttribute("aria-sort", "none");
    expect(screen.getByTestId("admin-table-sort-status")).toBeTruthy();
    rerender(<BackupHistoryTable items={[]} isLoading loadingText="백업 이력을 불러오는 중입니다." />);
    expect(screen.getByText("백업 이력을 불러오는 중입니다.")).toBeTruthy();
  });

  it("글자가 아닌 extra 머리글은 headerLabel로 이름을 받고, 없으면 개발에서 알린다", () => {
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    const icon: BackupExtraColumn<GeoRow> = { id: "lock", header: <span aria-hidden="true">🔒</span>, headerLabel: "잠금", cell: () => null, sortValue: () => 1 };
    const bare: BackupExtraColumn<GeoRow> = { id: "bare", header: <span aria-hidden="true">★</span>, cell: () => null };
    render(<BackupHistoryTable<GeoRow> items={[geo({ backup_id: "a" })]} sortable columns={["name"]} extraColumns={[icon, bare]} />);
    expect(screen.getByRole("button", { name: "잠금" }).closest("th")).toHaveAttribute("aria-sort", "none");
    expect(error.mock.calls.some((call) => String(call[0]).includes('"bare" 머리글'))).toBe(true);
    expect(error.mock.calls.some((call) => String(call[0]).includes('"lock" 머리글'))).toBe(false);
  });

  it("값이 이상한 크기도 placeholder로 보인다", () => {
    render(<BackupHistoryTable items={[geo({ backup_id: "a", size_bytes: -1 }), geo({ backup_id: "b", size_bytes: Number.NaN })]} placeholder="없음" columns={["name", "size"]} />);
    expect([...document.querySelectorAll('[data-column="size"]')].map((n) => n.textContent)).toEqual(["없음", "없음"]);
  });
});

describe("백업 이력 표 — 정렬", () => {
  it("표준 선택 열·상태·extra 열 머리글로 정렬하고 aria-sort를 단다", () => {
    const items = [
      geo({ backup_id: "a", serving_version: "dv1-b", expires_at: "2027-03-01T00:00:00Z", state: "available" }),
      geo({ backup_id: "b", serving_version: null, expires_at: "2027-01-01T00:00:00Z", state: "verified" }),
      geo({ backup_id: "c", serving_version: "dv1-a", expires_at: null, state: "failed" }),
    ];
    render(<BackupHistoryTable<GeoRow> items={items} sortable columns={["name", "state", "expires_at", "serving", "inventory"]} extraColumns={[SERVING_COL]} />);
    const names = () => [...document.querySelectorAll('[data-column="name"]')].map((n) => n.textContent);
    expect(names()).toEqual(["a.dump", "b.dump", "c.dump"]); // 기본 정렬 created_at이 같아 받은 순서
    const versionHead = screen.getByRole("button", { name: /백업 시점 토큰/ });
    fireEvent.click(versionHead);
    expect(versionHead.closest("th")).toHaveAttribute("aria-sort", "ascending");
    expect(names()).toEqual(["c.dump", "a.dump", "b.dump"]);
    fireEvent.click(versionHead);
    expect(names()).toEqual(["a.dump", "c.dump", "b.dump"]); // 값 없는 행은 방향과 무관하게 끝
    fireEvent.click(screen.getByRole("button", { name: /만료/ }));
    expect(names()).toEqual(["b.dump", "a.dump", "c.dump"]);
    fireEvent.click(screen.getByRole("button", { name: /상태/ }));
    expect(names()).toEqual(["b.dump", "a.dump", "c.dump"]); // 검증됨 < 사용 가능 < 실패(가나다)
    expect(screen.getByRole("columnheader", { name: "인벤토리" }).querySelector("button")).toBeNull();
    expect(versionHead.closest("th")).toHaveAttribute("aria-sort", "none");
  });

  it("extra 열의 첫 방향과 sortBackupRows 옵션", () => {
    const sizeExtra: BackupExtraColumn<GeoRow> = { id: "bytes", header: "바이트", cell: () => null, sortValue: (item) => item.size_bytes, firstSortDirection: "desc" };
    const items = [geo({ backup_id: "a", size_bytes: 1 }), geo({ backup_id: "b", size_bytes: 3 }), geo({ backup_id: "c", size_bytes: Number.NaN })];
    render(<BackupHistoryTable<GeoRow> items={items} sortable columns={["name"]} extraColumns={[sizeExtra]} />);
    fireEvent.click(screen.getByRole("button", { name: /바이트/ }));
    expect(screen.getByRole("button", { name: /바이트/ }).closest("th")).toHaveAttribute("aria-sort", "descending");
    expect(sortBackupRows(items, { key: "bytes", direction: "asc" }, { extraColumns: [sizeExtra] }).map((r) => r.backup_id)).toEqual(["a", "b", "c"]);
    expect(sortBackupRows(items, { key: "unknown", direction: "asc" }).map((r) => r.backup_id)).toEqual(["a", "b", "c"]);
  });
});

describe("백업 이력 표 — 행 선택", () => {
  it("행 누름·Enter로 고르고, 동작 칸 버튼 누름은 행 선택이 아니다", () => {
    const onRowClick = vi.fn();
    const onAction = vi.fn();
    render(<BackupHistoryTable items={[geo({ backup_id: "a" }), geo({ backup_id: "b" })]} onRowClick={onRowClick}
      isRowActive={(item) => item.backup_id === "b"} getRowTestId={(item) => `admin-backup-row-${item.display_name}`}
      renderActions={(item) => <button type="button" onClick={() => onAction(item.backup_id)}>복원</button>} />);
    const rowA = screen.getByTestId("admin-backup-row-a.dump");
    const rowB = screen.getByTestId("admin-backup-row-b.dump");
    expect(rowB).toHaveAttribute("aria-current", "true");
    expect(rowA).not.toHaveAttribute("aria-current");
    expect(rowA).toHaveAttribute("tabindex", "0");
    fireEvent.click(within(rowA).getByText("geo"));
    expect(onRowClick).toHaveBeenLastCalledWith(expect.objectContaining({ backup_id: "a" }));
    fireEvent.click(within(rowA).getByRole("button", { name: "복원" }));
    expect(onAction).toHaveBeenCalledWith("a");
    expect(onRowClick).toHaveBeenCalledTimes(1);
    fireEvent.keyDown(rowB, { key: "Enter" });
    fireEvent.keyDown(rowB, { key: " " });
    expect(onRowClick).toHaveBeenCalledTimes(3);
    fireEvent.keyDown(within(rowA).getByRole("button", { name: "복원" }), { key: "Enter" });
    expect(onRowClick).toHaveBeenCalledTimes(3);
  });

  it("portal(대화·메뉴)과 동작 칸 여백 누름, 글자 고르기는 행 선택이 아니다", () => {
    const onRowClick = vi.fn();
    render(<BackupHistoryTable items={[geo({ backup_id: "a" })]} onRowClick={onRowClick} getRowLabel={(item) => `${item.backup_id} 상세 보기`}
      renderActions={() => (
        <span data-testid="pad">
          <button type="button" disabled>잠김</button>
          {createPortal(<div role="dialog"><button type="button">삭제 확인</button><p>대화 본문</p></div>, document.body)}
        </span>
      )} />);
    fireEvent.click(screen.getByRole("button", { name: "삭제 확인" }));
    fireEvent.click(screen.getByText("대화 본문"));
    fireEvent.click(screen.getByTestId("pad"));
    expect(onRowClick).not.toHaveBeenCalled();
    const row = screen.getByRole("row", { name: "a 상세 보기" });
    const name = within(row).getByText("geo");
    const range = document.createRange();
    range.selectNodeContents(name);
    window.getSelection()!.removeAllRanges();
    window.getSelection()!.addRange(range);
    fireEvent.click(name);
    expect(onRowClick).not.toHaveBeenCalled();
    window.getSelection()!.removeAllRanges();
    fireEvent.click(name);
    expect(onRowClick).toHaveBeenCalledTimes(1);
  });

  it("onRowClick이 없으면 행이 초점을 받지 않는다", () => {
    render(<BackupHistoryTable items={[geo({ backup_id: "a" })]} />);
    expect(screen.getByTestId("backup-row-a")).not.toHaveAttribute("tabindex");
  });
});

describe("백업 이력 표 — 신선도", () => {
  const now = new Date("2026-12-18T12:00:00Z");

  it("진행·실패·삭제·만료 상태는 최신 백업으로 치지 않는다", () => {
    const rows = [geo({ backup_id: "x", state: "failed", created_at: "2026-12-18T11:00:00Z" }), geo({ backup_id: "y", created_at: "2026-12-16T00:00:00Z" })];
    expect(latestCreatedAt(rows, "geo")).toBe("2026-12-16T00:00:00Z");
    expect(latestCreatedAt([geo({ backup_id: "z", state: "creating" })], "geo")).toBeNull();
  });

  it("freshnessDisplay=all은 역할마다 경과 시간을 보이고 오래된 역할을 표시한다", () => {
    const all = [
      geo({ backup_id: "a", role: "pinvi", created_at: "2026-12-18T09:00:00Z" }),
      geo({ backup_id: "b", role: "transport", created_at: "2026-12-10T00:00:00Z" }),
    ];
    render(<BackupHistoryTable items={[all[0]!]} freshnessItems={all} now={now} freshnessDisplay="all"
      expectedIntervalHours={{ pinvi: 24, transport: 72, concierge: 24 }} />);
    const items = within(screen.getByRole("list", { name: "역할별 마지막 백업" })).getAllByRole("listitem");
    expect(items.map((li) => li.textContent)).toEqual([
      "pinvi: 마지막 백업 3시간 전",
      "transport: 마지막 백업 204시간 전 — 기대 간격보다 오래됨",
      "concierge: 백업 없음",
    ]);
    expect(items[0]).not.toHaveAttribute("data-stale");
    expect(items[1]).toHaveAttribute("data-stale", "true");
    // live region에는 경고할 역할만 있고, 매번 바뀌는 경과 시간 목록은 밖에 있다.
    const status = screen.getByRole("status");
    expect(status.textContent).toBe("transport: 최근 백업이 기대 간격보다 오래됨 · concierge: 백업 없음");
    expect(status.querySelector("ul")).toBeNull();
  });

  it("기본(stale)은 예전처럼 경고할 역할만 한 줄로 보인다", () => {
    render(<BackupHistoryTable items={[geo({ backup_id: "a", role: "pinvi", created_at: "2026-12-18T09:00:00Z" })]} now={now}
      expectedIntervalHours={{ pinvi: 24 }} />);
    expect(screen.queryByRole("status")).toBeNull();
  });
});
