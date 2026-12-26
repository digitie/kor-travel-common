// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 앱 이관 2차 후속 gap(배지·쪽 넘김·필터·화면 상태·막대·바이트·상태 domain·정적 로그·자원·카탈로그·동작 이력·백업 표·패널 확인).
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Badge } from "../src/badge";
import { badgeVariants } from "../src/badge-variants";
import { BackupHistoryTable, sortBackupRows } from "../src/backup-restore";
import { formatBytes as formatBackupBytes, type BackupHistoryRow } from "../src/backup-restore-model";
import { usePanelConfirm } from "../src/confirm-dialog";
import { createOpsActionAdapter } from "../src/ops-action-adapter";
import { OpsStatusBadge, OpsStatusProvider } from "../src/ops-badges";
import type { OpsDagsterCatalog, OpsJobDetail, OpsResources } from "../src/ops-contract.gen";
import { CursorPager } from "../src/ops-cursor-pager";
import { DagsterCatalog } from "../src/ops-dagster-catalog";
import { FilterBar } from "../src/ops-filter-bar";
import { JobDetail } from "../src/ops-job-detail";
import { ResourceBoard } from "../src/ops-resource-board";
import { opsResourcesSchema } from "../src/ops-resource-screen";
import { OpsMeter, OpsScreenFallback, formatBytes } from "../src/ops-screen-parts";
import { OpsStaticLog } from "../src/ops-static-log";
import { createOpsStatusRegistry } from "../src/ops-status";

const T = (hm: string) => `2026-12-18T${hm}:00+09:00`;

describe("배지 상태 variant·size", () => {
  it("상태 variant는 불투명 tint 토큰이고 size md는 24px, 기본은 기존 20px 그대로다", () => {
    expect(badgeVariants({ variant: "info" })).toContain("bg-kt-info-tint");
    expect(badgeVariants({ variant: "success" })).toContain("bg-kt-success-tint");
    expect(badgeVariants({ variant: "warning" })).toContain("bg-kt-warning-tint");
    expect(badgeVariants({ variant: "destructive-tint" })).toContain("bg-kt-destructive-tint");
    expect(badgeVariants({ variant: "neutral" })).toContain("bg-muted");
    expect(badgeVariants()).toContain("h-[max(--spacing(5),");
    expect(badgeVariants({ size: "md" })).toContain("h-[max(--spacing(6),");
    expect(badgeVariants({ size: "md" })).not.toContain("--spacing(5)");
    render(<><Badge variant="info" size="md">안내</Badge><Badge tone="info">정보</Badge><Badge>기본</Badge></>);
    expect(screen.getByText("안내")).toHaveAttribute("data-size", "md");
    expect(screen.getByText("안내")).toHaveAttribute("data-variant", "info");
    expect(screen.getByText("정보").className).toContain("bg-kt-info-tint");
    expect(screen.getByText("기본")).toHaveAttribute("data-size", "sm");
  });
});

describe("CursorPager 더 보기·전체 수", () => {
  it("append 모드: 더 보기가 다음 cursor를 부르고, 읽는 중에는 잠기며, 끝이면 끝 문구", () => {
    const onNext = vi.fn();
    const onFirst = vi.fn();
    const { rerender } = render(<CursorPager mode="append" hasPrev={false} nextCursor="c2" onFirst={onFirst} onNext={onNext}
      loadedCount={50} total={1234} />);
    expect(screen.queryByRole("button", { name: "처음부터" })).toBeNull();
    expect(screen.getByText("50 / 전체 1,234건")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "더 보기" }));
    expect(onNext).toHaveBeenCalledWith("c2");
    const more = screen.getByRole("button", { name: "더 보기" });
    more.focus();
    rerender(<CursorPager mode="append" hasPrev nextCursor="c3" onFirst={onFirst} onNext={onNext} loading loadedCount={100} total={1234} />);
    // 읽는 중에도 초점을 잃지 않는다(aria-disabled, 같은 버튼).
    expect(screen.getByRole("button", { name: "불러오는 중…" })).toHaveAttribute("aria-disabled", "true");
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "불러오는 중…" }));
    fireEvent.click(screen.getByRole("button", { name: "불러오는 중…" }));
    fireEvent.click(screen.getByRole("button", { name: "처음부터" }));
    expect(onNext).toHaveBeenCalledTimes(1);
    expect(onFirst).not.toHaveBeenCalled();
    rerender(<CursorPager mode="append" hasPrev nextCursor={null} onFirst={onFirst} onNext={onNext} loadedCount={1234} total={null} />);
    expect(screen.getByText("마지막까지 불러왔습니다")).toBeTruthy();
    // 버튼이 사라져도 초점은 끝 문구로 옮겨진다.
    expect(document.activeElement).toBe(screen.getByText("마지막까지 불러왔습니다"));
    expect(screen.getByText("1,234건 표시")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "처음부터" }));
    expect(onFirst).toHaveBeenCalledOnce();
  });

  it("기본 pages 모드는 그대로이고 전체 수만 덧붙는다, 잘못된 수는 쓰지 않는다", () => {
    render(<CursorPager hasPrev nextCursor="n" onFirst={vi.fn()} onNext={vi.fn()} total={Number.NaN} loadedCount={-1} />);
    expect(screen.getByRole("button", { name: "처음" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "다음" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "다음" })).not.toHaveAttribute("aria-disabled");
    expect(document.querySelector('[data-slot="ops-cursor-pager-count"]')).toBeNull();
  });

  it("pages 모드: 다음으로 마지막 쪽에 닿아도 초점은 다음 버튼에 남고 aria-disabled로 잠긴다", () => {
    const onNext = vi.fn();
    const onFirst = vi.fn();
    const { rerender } = render(<CursorPager hasPrev={false} nextCursor="c2" onFirst={onFirst} onNext={onNext} />);
    const nextButton = screen.getByRole("button", { name: "다음" });
    nextButton.focus();
    fireEvent.click(nextButton);
    expect(onNext).toHaveBeenCalledWith("c2");
    // 읽는 중(aria-disabled) — 같은 버튼에 초점이 남는다.
    rerender(<CursorPager hasPrev={false} nextCursor="c2" onFirst={onFirst} onNext={onNext} loading />);
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "다음" }));
    // 마지막 쪽: native disabled로 초점이 body에 빠지지 않고, 반대 동작("처음")으로 옮기지도 않는다.
    rerender(<CursorPager hasPrev nextCursor={null} onFirst={onFirst} onNext={onNext} />);
    const held = screen.getByRole("button", { name: "다음" });
    expect(document.activeElement).toBe(held);
    expect(held).not.toBeDisabled();
    expect(held).toHaveAttribute("aria-disabled", "true");
    // Enter를 이어 눌러도 아무 일도 없다.
    fireEvent.click(held);
    expect(onNext).toHaveBeenCalledOnce();
    expect(onFirst).not.toHaveBeenCalled();
    // 초점이 떠나면 native disabled로 돌아가 Tab 순서에서 빠진다.
    act(() => { screen.getByRole("button", { name: "처음" }).focus(); });
    expect(screen.getByRole("button", { name: "다음" })).toBeDisabled();
    // "처음"도 같은 방식: 첫 쪽에 닿아도 초점이 남는다.
    fireEvent.click(screen.getByRole("button", { name: "처음" }));
    expect(onFirst).toHaveBeenCalledOnce();
    rerender(<CursorPager hasPrev={false} nextCursor="c2" onFirst={onFirst} onNext={onNext} />);
    const firstHeld = screen.getByRole("button", { name: "처음" });
    expect(document.activeElement).toBe(firstHeld);
    expect(firstHeld).toHaveAttribute("aria-disabled", "true");
    fireEvent.click(firstHeld);
    expect(onFirst).toHaveBeenCalledOnce();
  });

  it("pages 모드: 초점이 없는 끝 버튼은 예전처럼 native disabled이고 pager는 초점을 받지 않는다", () => {
    render(
      <>
        <button type="button">밖</button>
        <CursorPager hasPrev={false} nextCursor={null} onFirst={vi.fn()} onNext={vi.fn()} />
      </>,
    );
    screen.getByRole("button", { name: "밖" }).focus();
    expect(screen.getByRole("button", { name: "처음" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "다음" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "다음" })).not.toHaveAttribute("aria-disabled");
    expect(screen.getByRole("navigation", { name: "목록 쪽 이동" })).not.toHaveAttribute("tabindex");
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "밖" }));
  });
});

describe("FilterBar id·testid·초기화 숨김", () => {
  it("주어진 id·testId를 입력에 쓰고 초기화를 숨길 수 있다", () => {
    const { container, rerender } = render(<FilterBar values={{}} onChange={vi.fn()} resetTestId="reset" fields={[
      { kind: "text", name: "q", label: "검색", id: "job-search", testId: "job-search-input" },
      { kind: "select", name: "state", label: "상태", options: [{ value: "a", label: "A" }], testId: "state-select" },
      { kind: "toggle", name: "mine", label: "내 것만", testId: "mine-toggle" },
    ]} />);
    expect(screen.getByLabelText("검색")).toHaveAttribute("id", "job-search");
    expect(screen.getByTestId("job-search-input")).toBe(screen.getByLabelText("검색"));
    expect(screen.getByTestId("state-select").tagName).toBe("SELECT");
    expect(screen.getByTestId("mine-toggle")).toHaveAttribute("role", "switch");
    expect(screen.getByTestId("reset")).toBeTruthy();
    rerender(<FilterBar values={{}} onChange={vi.fn()} hideReset fields={[{ kind: "text", name: "q", label: "검색" }]} />);
    expect(within(container).queryByRole("button", { name: "초기화" })).toBeNull();
  });
});

describe("화면 상태·막대·바이트", () => {
  it("OpsScreenFallback: 제목과 긴 상세(접힘, 다시 가림)를 나눠 그린다", () => {
    render(<OpsScreenFallback slot="x" error="잠시 후 다시 시도하세요." title="목록을 불러오지 못했습니다"
      detail={"request_id=abc\npassword=hunter22 at /v1/jobs"} onRetry={vi.fn()} />);
    const alert = screen.getByRole("alert");
    expect(within(alert).getByText("목록을 불러오지 못했습니다")).toBeTruthy();
    const detail = alert.querySelector('[data-slot="x-error-detail"]')!;
    expect(detail.tagName).toBe("DETAILS");
    expect(detail.textContent).not.toContain("hunter22");
    expect(detail.textContent).toContain("request_id");
  });

  it("OpsScreenFallback: 제목·상세가 없으면 기존 모양", () => {
    render(<OpsScreenFallback slot="y" error="실패" />);
    expect(document.querySelector('[data-slot="y-error-detail"]')).toBeNull();
    expect(document.querySelector('[data-slot="y-error-title"]')).toBeNull();
  });

  it("OpsMeter 폭: 기본 sm(64px), fill은 칸을 채운다", () => {
    const { container } = render(<><OpsMeter ratio={0.5} label="a" text="50%" /><OpsMeter ratio={0.5} label="b" text="50%" width="fill" className="w-full" /></>);
    const [a, b] = [...container.querySelectorAll('[data-slot="ops-meter"]')];
    expect(a!.querySelector('[aria-hidden="true"]')!.className).toContain("w-16");
    expect(b).toHaveAttribute("data-width", "fill");
    expect(b!.querySelector('[aria-hidden="true"]')!.className).toContain("flex-1");
  });

  it("formatBytes: 기본 10진, base 1024는 KiB, 천 단위 쉼표", () => {
    expect(formatBytes(1536)).toBe("1.5 KB");
    expect(formatBytes(1536, { base: 1024 })).toBe("1.5 KiB");
    expect(formatBytes(2 * 1024 ** 3, { base: 1024 })).toBe("2.0 GiB");
    expect(formatBytes(8e15)).toBe("8,000.0 TB");
    expect(formatBytes(999)).toBe("999 B");
    expect(formatBytes(999_999)).toBe("1.0 MB");
    expect(formatBytes(1_048_575, { base: 1024 })).toBe("1.0 MiB");
    expect(formatBytes(1023.5 * 1024, { base: 1024 })).toBe("1,023.5 KiB");
    expect(formatBackupBytes(1_048_575)).toBe("1.0 MiB");
    expect(formatBytes(-1)).toBe("—");
    expect(formatBackupBytes(1536)).toBe("1.5 KiB");
    expect(formatBackupBytes(1536, { base: 1000 })).toBe("1.5 KB");
    expect(formatBackupBytes(3 * 1024 ** 5)).toBe("3,072.0 TiB");
  });
});

describe("앱 상태 domain", () => {
  it("app: 접두 domain을 확장 표로 정의하고 모르는 접두는 버린다", () => {
    const registry = createOpsStatusRegistry({
      "app:collect_job": { QUEUED: { label: "대기 중", tone: "info" }, DONE: { label: "완료", tone: "success" } },
    } as never);
    expect(registry.get("app:collect_job", "DONE")).toEqual({ label: "완료", tone: "success" });
    expect(registry.get("run", "SUCCESS").tone).toBe("success");
    const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    expect(registry.get("app:other", "X")).toEqual({ label: "X", tone: "neutral" });
    warn.mockRestore();
    expect(Object.keys(createOpsStatusRegistry({ "bogus": { A: { label: "가", tone: "info" } } } as never).table)).not.toContain("bogus");
    render(<OpsStatusProvider registry={registry}><OpsStatusBadge domain="app:collect_job" value="QUEUED" /></OpsStatusProvider>);
    expect(screen.getByText("대기 중").closest('[data-slot="ops-status-badge"]')).toHaveAttribute("data-tone", "info");
  });

  it("규칙에 맞지 않는 app: 이름은 개발 모드에서 거부한다", () => {
    expect(() => createOpsStatusRegistry({ "app:collectJob": { A: { label: "가", tone: "info" } } })).toThrow(/앱 domain 이름/);
  });

  it("앱 domain도 같은 라벨⇒같은 tone 불변을 지킨다", () => {
    expect(() => createOpsStatusRegistry({ "app:x": { A: { label: "성공", tone: "warning" } } })).toThrow(/같은 라벨/);
  });
});

describe("정적 로그 목록", () => {
  afterEach(() => vi.restoreAllMocks());

  it("줄 번호·가림·생략 안내와 전체 복사", async () => {
    const writeText = vi.fn(async () => undefined);
    Object.defineProperty(window, "isSecureContext", { value: true, configurable: true });
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    render(<OpsStaticLog label="적재 로그" maxLines={2} lines={"첫 줄\nAuthorization: Bearer abc.def.ghi\n<b>끝</b>\n"} />);
    const region = screen.getByRole("region", { name: "적재 로그" });
    expect(region).toHaveAttribute("tabindex", "0");
    const lines = [...region.querySelectorAll('[data-slot="ops-static-log-line"]')];
    expect(lines).toHaveLength(2);
    expect(lines[0]!.textContent).toMatch(/^2/);
    expect(region.textContent).not.toContain("abc.def.ghi");
    expect(region.querySelector("b")).toBeNull();
    expect(screen.getByText(/앞의 1줄은 생략/)).toBeTruthy();
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "보이는 줄 복사" })); });
    expect(writeText).toHaveBeenCalledOnce();
    const copied = (writeText.mock.calls[0] as unknown as [string])[0];
    expect(copied.split("\n")).toHaveLength(2);
    expect(copied).not.toContain("abc.def.ghi");
    expect(screen.getByRole("button", { name: "복사됨" })).toBeTruthy();
  });

  it("비었으면 복사를 잠그고, 복사할 수 없으면 직접 선택 안내", async () => {
    const { rerender } = render(<OpsStaticLog label="로그" lines={null} />);
    expect(screen.getByRole("button", { name: "전체 복사" })).toBeDisabled();
    expect(screen.getByText("로그가 없습니다.")).toBeTruthy();
    Object.defineProperty(navigator, "clipboard", { value: undefined, configurable: true });
    rerender(<OpsStaticLog label="로그" lines={["a", "b"]} />);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "전체 복사" })); });
    expect(screen.getByRole("status").textContent).toContain("직접 선택");
  });
});

const resources: OpsResources = {
  hosts: null,
  containers: [{
    host: "node", name: "api", cpu_pct: 33, mem_bytes: 1, mem_limit_bytes: 2, net_rx_bps: 1, net_tx_bps: 1, state: "running", health: null,
    container_id: "0123456789abcdef", image: "ghcr.io/x/api:1", service: "api", status_text: "Up 3 hours", sampled: true,
  }],
  db: null, valkey: null, concurrency: null, run_queue: null,
};

describe("자원 화면 Docker 필드", () => {
  it("Prometheus가 불가여도 Docker 컨테이너 목록과 메타데이터는 보이고 지표는 숨긴다", () => {
    render(<ResourceBoard data={resources} meta={{ request_id: "r", duration_ms: 1, sources: [
      { name: "prometheus", status: "unavailable", checked_at: T("10:00") },
    ] }} />);
    expect(screen.getByText(/node · api/)).toBeTruthy();
    expect(screen.getByText(/서비스 api/)).toBeTruthy();
    expect(screen.getByText("최근 표본 없음")).toBeTruthy();
    expect(screen.queryByText("33.0%")).toBeNull();
    const section = document.querySelector('[data-slot="resource-containers"]')!;
    expect(within(section as HTMLElement).queryByText("확인 불가")).toBeNull();
    expect(section.textContent).toContain("앱별 표본 확인 불가");
  });

  it("opsResourcesSchema가 Docker 필드를 버리지 않는다", () => {
    const parsed = opsResourcesSchema.parse(resources);
    expect(parsed.containers![0]).toMatchObject({ container_id: "0123456789abcdef", image: "ghcr.io/x/api:1", service: "api", status_text: "Up 3 hours" });
  });
});

const catalog: OpsDagsterCatalog = {
  locations: [{
    name: "loc", load_status: "LOADED", error_code: null, updated_at: T("09:00"), asset_count: 1, schedule_count: 1, sensor_count: 1, assets_stale: 0,
    jobs: [
      { job_key: "loc:a", name: "a", last_runs: [], stats_7d: { runs: 0, success_rate: null, avg_ms: null, p95_ms: null }, next_run_at: null,
        schedule_names: [], open_signatures: 0, description: "원천 목록을 받아 적재한다", triggers: ["schedule", "sensor"] },
      { job_key: "loc:b", name: "b", last_runs: [], stats_7d: { runs: 0, success_rate: null, avg_ms: null, p95_ms: null }, next_run_at: null,
        schedule_names: [], open_signatures: 0, triggers: [] },
      { job_key: "loc:d", name: "d", last_runs: [], stats_7d: { runs: 0, success_rate: null, avg_ms: null, p95_ms: null }, next_run_at: null,
        schedule_names: [], open_signatures: 0, triggers: ["automation"], description: ["to", "ken=abcdef0123456789zz 갱신"].join("") },
      { job_key: "loc:c", name: "c", last_runs: [], stats_7d: { runs: 0, success_rate: null, avg_ms: null, p95_ms: null }, next_run_at: null,
        schedule_names: [], open_signatures: 0 },
    ],
  }],
};

describe("카탈로그 설명·시작 방식", () => {
  it("job 설명과 시작 방식을 보이고, 미제공이면 그리지 않는다", () => {
    const { container } = render(<DagsterCatalog data={catalog} />);
    expect(screen.getByText("원천 목록을 받아 적재한다")).toBeTruthy();
    const triggers = [...container.querySelectorAll('[data-slot="dagster-catalog-job-triggers"]')].map((n) => n.textContent);
    expect(triggers).toEqual(["시작 스케줄 · 센서", "시작 자동 시작 없음", "시작 기타(automation)"]);
    expect(container.textContent).not.toContain("abcdef0123456789zz");
  });

  it("job 상세 asset 설명과 실행 막대 링크의 누르는 영역", () => {
    const job: OpsJobDetail = {
      job_key: "loc:a", name: "a", location: "loc", policy: { concurrency_key: null, tags: {}, max_runtime_ms: null, retry: null, schedules: [] },
      stats_7d: null, duration_trend: [{ run_id: "r1", started_at: T("08:00"), duration_ms: 1000, status: "SUCCESS" }],
      failure_causes: [], trigger_distribution: [], assets: [{ asset_key: "kma/vilage", description: "단기예보 격자" }], allowed_actions: [],
    } as unknown as OpsJobDetail;
    const { container } = render(<JobDetail data={job} links={{ run: (id) => `/runs/${id}` }} />);
    expect(screen.getByText("단기예보 격자")).toBeTruthy();
    const link = container.querySelector('[data-slot="job-detail-duration-bar"] a')!;
    expect(link.className).toContain("min-w-6");
    expect(link.className).toContain("h-full");
  });
});

describe("동작 adapter 확정·이력", () => {
  it("resolve는 POST /actions/{id}/resolve, history는 GET /actions 질의와 next cursor", async () => {
    const calls: { path: string; init: RequestInit }[] = [];
    const request = vi.fn(async (path: string, init: RequestInit) => {
      calls.push({ path, init });
      if (path.includes("/resolve")) {
        return Response.json({ data: { action: "job.launch", action_id: "a/1", result: "accepted", target: { kind: "job", id: "x" } } });
      }
      return Response.json({ data: { items: [{ action_id: "a1" }] }, meta: { request_id: "r", duration_ms: 1, page: { page_size: 20, next_cursor: "n2" } } });
    });
    const adapter = createOpsActionAdapter({ request });
    const outcome = await adapter.resolve("a/1", { resolution: "applied", reason: "대상 상태 확인함", actor: "kim" });
    expect(outcome.result).toBe("accepted");
    expect(calls[0]!.path).toBe("/actions/a%2F1/resolve");
    expect(JSON.parse(String(calls[0]!.init.body))).toEqual({ resolution: "applied", reason: "대상 상태 확인함", actor: "kim" });
    const page = await adapter.history({ targetKind: "job", targetId: "loc:a b", pageSize: 20, cursor: "c1" });
    expect(calls[1]!.path).toBe("/actions?target_kind=job&target_id=loc%3Aa+b&page_size=20&cursor=c1");
    expect(page.nextCursor).toBe("n2");
    expect(page.items).toHaveLength(1);
  });

  it("history 실패는 createError로, 401이면 onUnauthorized", async () => {
    const onUnauthorized = vi.fn();
    const adapter = createOpsActionAdapter({
      request: async () => Response.json({ code: "AUTH_REQUIRED", request_id: "q" }, { status: 401 }),
      onUnauthorized,
      createError: (status, code, requestId) => new Error(`${status}:${code}:${requestId}`),
    });
    await expect(adapter.history({ targetKind: "job", targetId: "x" })).rejects.toThrow("401:AUTH_REQUIRED:q");
    expect(onUnauthorized).toHaveBeenCalledOnce();
  });
});

function row(over: Partial<BackupHistoryRow> & Pick<BackupHistoryRow, "backup_id">): BackupHistoryRow {
  return { role: "map_app", state: "available", created_at: "2026-12-17T03:00:00Z", size_bytes: 1000, ...over };
}

describe("백업 이력 표 후속", () => {
  it("백업 ID 열과 머리글 정렬(aria-sort), 값 없는 행은 끝", () => {
    const items = [
      row({ backup_id: "b-2", created_at: "2026-12-16T03:00:00Z", size_bytes: 5 }),
      row({ backup_id: "b-1", created_at: "2026-12-17T03:00:00Z", size_bytes: null }),
      row({ backup_id: "b-3", created_at: null, size_bytes: 9 }),
    ];
    render(<BackupHistoryTable items={items} showBackupId sortable />);
    const ids = () => [...document.querySelectorAll('[data-slot="backup-history-id"]')].map((n) => n.textContent);
    expect(ids()).toEqual(["b-1", "b-2", "b-3"]);
    const created = screen.getByRole("button", { name: /생성 시각/ });
    expect(created.closest("th")).toHaveAttribute("aria-sort", "descending");
    fireEvent.click(created);
    expect(created.closest("th")).toHaveAttribute("aria-sort", "ascending");
    expect(ids()).toEqual(["b-2", "b-1", "b-3"]);
    fireEvent.click(screen.getByRole("button", { name: /크기/ }));
    expect(ids()).toEqual(["b-3", "b-2", "b-1"]);
    expect(sortBackupRows(items, { key: "backup_id", direction: "asc" }).map((r) => r.backup_id)).toEqual(["b-1", "b-2", "b-3"]);
  });

  it("신선도는 거르지 않은 목록으로 판정하고, 그 목록을 아직 못 읽었으면 판정하지 않는다", () => {
    const now = new Date("2026-12-17T12:00:00Z");
    const all = [row({ backup_id: "a" }), row({ backup_id: "d", role: "map_dagster" })];
    const { rerender } = render(<BackupHistoryTable items={[all[0]!]} freshnessItems={all} now={now}
      expectedIntervalHours={{ map_app: 24, map_dagster: 24 }} />);
    expect(screen.queryByRole("status")).toBeNull();
    rerender(<BackupHistoryTable items={[all[0]!]} freshnessItems={null} now={now} expectedIntervalHours={{ map_app: 24, map_dagster: 24 }} />);
    expect(screen.queryByRole("status")).toBeNull();
    rerender(<BackupHistoryTable items={[all[0]!]} now={now} expectedIntervalHours={{ map_app: 24, map_dagster: 24 }} />);
    expect(screen.getByRole("status").textContent).toContain("map_dagster: 백업 없음");
  });

  it("엔진 manifest 밖 행(sha256·revision 없음)과 크기 단위·머리글 이름", () => {
    render(<BackupHistoryTable items={[row({ backup_id: "legacy.dump", size_bytes: 1500 })]} sizeBase={1000} revisionLabel="alembic" />);
    expect(screen.getByText("1.5 KB")).toBeTruthy();
    expect(screen.getByRole("columnheader", { name: "alembic" })).toBeTruthy();
    expect(screen.getAllByText("—").length).toBeGreaterThanOrEqual(2);
    expect(screen.queryByRole("button", { name: /생성 시각/ })).toBeNull();
  });
});

function PanelHarness({ enabled, onResult }: { enabled: boolean; onResult: (value: boolean) => void }) {
  const { confirm, confirmation } = usePanelConfirm({ enabled });
  const ask = () => { void confirm({ title: "다시 시작할까요?", description: "컨테이너가 잠시 멈춥니다.", confirmLabel: "다시 시작" }).then(onResult); };
  return <section><button type="button" onClick={ask}>요청</button><button type="button" onClick={ask}>또 요청</button>{confirmation}</section>;
}

describe("패널 묶음 확인", () => {
  it("동시 요청은 곧바로 거부하고 확인하면 참", async () => {
    const results: boolean[] = [];
    render(<PanelHarness enabled onResult={(v) => results.push(v)} />);
    fireEvent.click(screen.getByRole("button", { name: "요청" }));
    const dialog = await screen.findByRole("alertdialog");
    expect(within(dialog).getByText("다시 시작할까요?")).toBeTruthy();
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "또 요청", hidden: true })); });
    expect(results).toEqual([false]);
    await act(async () => { fireEvent.click(within(dialog).getByRole("button", { name: "다시 시작" })); });
    await waitFor(() => expect(results).toEqual([false, true]));
  });

  it("enabled가 거짓이 되면 대기 중인 확인은 거짓, 거짓이면 열지 않는다", async () => {
    const results: boolean[] = [];
    const { rerender } = render(<PanelHarness enabled onResult={(v) => results.push(v)} />);
    fireEvent.click(screen.getByRole("button", { name: "요청" }));
    await screen.findByRole("alertdialog");
    rerender(<PanelHarness enabled={false} onResult={(v) => results.push(v)} />);
    await waitFor(() => expect(results).toEqual([false]));
    fireEvent.click(screen.getByRole("button", { name: "요청" }));
    await waitFor(() => expect(results).toEqual([false, false]));
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });

  it("일반 확인 라벨은 개발 중 거부한다", () => {
    let caught: unknown = null;
    function Bad() {
      const { confirm } = usePanelConfirm();
      return <button type="button" onClick={() => { try { void confirm({ title: "t", description: "d", confirmLabel: "확인" as never }); } catch (error) { caught = error; } }}>x</button>;
    }
    render(<Bad />);
    fireEvent.click(screen.getByRole("button", { name: "x" }));
    expect(String(caught)).toMatch(/동사/);
  });

  it("await 너머로 들고 있던 confirm도 지금 enabled를 읽고, unmount면 거짓", async () => {
    const results: boolean[] = [];
    let held: ReturnType<typeof usePanelConfirm>["confirm"] | null = null;
    function Hold({ enabled }: { enabled: boolean }) {
      const { confirm, confirmation } = usePanelConfirm({ enabled });
      if (held === null) held = confirm;
      return <>{confirmation}</>;
    }
    const { rerender, unmount } = render(<Hold enabled />);
    rerender(<Hold enabled={false} />);
    await act(async () => { results.push(await held!({ title: "t", description: "d", confirmLabel: "삭제" })); });
    expect(results).toEqual([false]);
    expect(screen.queryByRole("alertdialog")).toBeNull();
    rerender(<Hold enabled />);
    let pending: Promise<boolean> | null = null;
    act(() => { pending = held!({ title: "t", description: "d", confirmLabel: "삭제" }); });
    await screen.findByRole("alertdialog");
    unmount();
    expect(await pending!).toBe(false);
  });
});
