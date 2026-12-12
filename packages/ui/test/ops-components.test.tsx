// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { OpsFlagBadges, OpsHttpStatusBadge, OpsLevelBadge, OpsLiveBadge, OpsStatusBadge, OpsStatusProvider } from "../src/ops-badges";
import { CursorPager } from "../src/ops-cursor-pager";
import { FilterBar } from "../src/ops-filter-bar";
import { createOpsStatusRegistry } from "../src/ops-status";

describe("운영 배지", () => {
  it("dot + 레지스트리 라벨, 안정 data-slot·data-tone", () => {
    const { container } = render(<>
      <OpsStatusBadge domain="run" value="FAILURE" />
      <OpsLevelBadge level="WARNING" />
      <OpsHttpStatusBadge status={503} />
    </>);
    const run = container.querySelector('[data-slot="ops-status-badge"][data-domain="run"]')!;
    expect(run.textContent).toBe("실패");
    expect(run).toHaveAttribute("data-tone", "destructive");
    expect(run.querySelector('[data-slot="ops-status-dot"]')).toHaveAttribute("aria-hidden", "true");
    expect(container.querySelector('[data-domain="log_level"]')).toHaveAttribute("data-tone", "warning");
    expect(container.querySelector('[data-slot="ops-http-status-badge"]')).toHaveAttribute("data-tone", "destructive");
  });

  it("플래그는 목록·객체 둘 다 받고 꺼진 플래그는 그리지 않는다", () => {
    const { container, rerender } = render(<OpsFlagBadges flags={{ override: true, overdue: false }} />);
    expect([...container.querySelectorAll('[data-slot="ops-flag-badge"]')].map((n) => n.textContent)).toEqual(["코드 기본값과 다름"]);
    rerender(<OpsFlagBadges flags={["held", "cooldown"]} />);
    expect(container.querySelectorAll('[data-slot="ops-flag-badge"]')).toHaveLength(2);
    rerender(<OpsFlagBadges flags={[]} />);
    expect(container.firstChild).toBeNull();
  });

  it("앱 확장 레지스트리(geo run CANCELED → warning)", () => {
    const registry = createOpsStatusRegistry({ run: { CANCELED: { label: "취소됨", tone: "warning" } } });
    const { container } = render(<OpsStatusProvider registry={registry}><OpsStatusBadge domain="run" value="CANCELED" /></OpsStatusProvider>);
    expect(container.querySelector('[data-slot="ops-status-badge"]')).toHaveAttribute("data-tone", "warning");
  });

  it("연결 배지는 polling·offline에서 마지막 갱신 시각을 보인다", () => {
    const { container, rerender } = render(<OpsLiveBadge state="live" lastUpdatedAt="2026-12-12T10:00:00+09:00" />);
    expect(container.textContent).toBe("실시간");
    rerender(<OpsLiveBadge state="polling" lastUpdatedAt="2026-12-12T10:00:00+09:00" now={new Date("2026-12-12T10:05:00+09:00")} />);
    expect(container.textContent).toContain("주기 조회");
    expect(container.querySelector("time")).toHaveAttribute("title", "2026-12-12 10:00:00 KST");
    rerender(<OpsLiveBadge state="offline" lastUpdatedAt={null} />);
    expect(container.querySelector('[data-slot="ops-live-updated"]')?.textContent).toContain("—");
  });
});

describe("필터·cursor", () => {
  it("FilterBar는 제어형이고 초기화를 부른다", () => {
    const change = vi.fn();
    render(<FilterBar values={{ status: "FAILURE", q: "" }} onChange={change} fields={[
      { kind: "select", name: "status", label: "상태", options: [{ value: "FAILURE", label: "실패" }] },
      { kind: "text", name: "q", label: "검색" },
      { kind: "toggle", name: "include_canceled", label: "취소 포함" },
    ]} />);
    expect(screen.getByLabelText("상태")).toHaveValue("FAILURE");
    fireEvent.change(screen.getByLabelText("검색"), { target: { value: "sync" } });
    expect(change).toHaveBeenLastCalledWith({ status: "FAILURE", q: "sync" });
    fireEvent.click(screen.getByRole("switch", { name: "취소 포함" }));
    expect(change).toHaveBeenLastCalledWith({ status: "FAILURE", q: "", include_canceled: true });
    fireEvent.click(screen.getByRole("button", { name: "초기화" }));
    expect(change).toHaveBeenLastCalledWith({});
  });

  it("CursorPager는 처음·다음만 있고 쪽 크기는 200 이하만", () => {
    const next = vi.fn();
    const size = vi.fn();
    const { rerender } = render(<CursorPager hasPrev={false} nextCursor="c2" onFirst={vi.fn()} onNext={next}
      onPageSize={size} pageSizes={[50, 200, 500]} />);
    expect(screen.getByRole("button", { name: "처음" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "다음" }));
    expect(next).toHaveBeenCalledWith("c2");
    const select = screen.getByLabelText("쪽 크기");
    expect(select).toHaveValue("50");
    expect([...select.querySelectorAll("option")].map((o) => o.textContent)).toEqual(["50", "200"]);
    fireEvent.change(select, { target: { value: "200" } });
    expect(size).toHaveBeenCalledWith(200);
    rerender(<CursorPager hasPrev nextCursor={null} onFirst={vi.fn()} onNext={next} />);
    expect(screen.getByRole("button", { name: "다음" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "처음" })).toBeEnabled();
  });
});
