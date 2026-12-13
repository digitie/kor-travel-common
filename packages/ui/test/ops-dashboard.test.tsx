// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { render, screen } from "@testing-library/react";
import { it, expect, vi } from "vitest";
import { AppMenu } from "../src/app-menu";
import { OpsDashboard, type OpsDashboardProps } from "../src/ops-dashboard";

const at = "2026-12-12T01:42:00Z";
const data: OpsDashboardProps = {
  meta: { request_id: "test", duration_ms: 0, generated_at: at },
  summary: { running: { value: 0 }, queued: { value: null } }, apps: [], runs: [],
  failures: [{ id: "failure", at, app: "geo", job: "job1", href: "javascript:alert(1)",
    reason: null, status: { label: "미확인", tone: "warning" } }],
};
it("0·결측·비공개 사유와 잘못된 링크를 구분한다", () => {
  render(<OpsDashboard {...data} />);
  screen.getByText("0");
  screen.getByText("확인 불가");
  screen.getByText("상세 원인 미제공");
  expect(screen.queryByRole("link")).toBeNull();
  expect(screen.queryByText("지연된 스케줄")).toBeNull();
});
it("장애 원천과 누락 원천의 값은 숨기고 오래된 결과에는 시각을 표시한다", () => {
  render(<OpsDashboard {...data} meta={{ ...data.meta, sources: [
    { name: "db", status: "unavailable", checked_at: at }, { name: "ds", status: "stale", checked_at: at },
  ] }} lastSuccessAt={{ runs: "2026-12-11T23:05:00Z" }} sources={{ running: ["missing"], failures: ["db"], runs: ["ds"] }} />);
  expect(screen.queryByText("0")).toBeNull();
  expect(screen.queryByText("job1")).toBeNull();
  screen.getByText(/오래됨 · 마지막 정상/);
  screen.getByText("12-12 08:05");
});
it("앱 전환 도중 다른 범위의 자료를 숨기고 권한 없는 전체를 제외한다", () => {
  const scope = { apps: ["geo", "map"], value: "map", snapshot: "geo", allowAll: false, onChange: vi.fn() };
  const { rerender } = render(<OpsDashboard {...data} scope={scope} />);
  expect(screen.queryByText("job1")).toBeNull();
  const control = screen.getByRole("button", { name: "geo" });
  control.focus();
  control.click();
  expect(scope.onChange).toHaveBeenCalledWith("geo");
  rerender(<OpsDashboard {...data} scope={{ ...scope, value: "geo" }} />);
  expect(document.activeElement).toBe(control);
  expect(screen.queryByText("전체")).toBeNull();
  screen.getByText("job1");
});
it("좁은 레일에서도 미확인 수를 읽고 볼 수 있다", () => {
  render(<AppMenu compact orientation="vertical" groups={[{ id: "ops", items: [
    { id: "failed", label: "실패 알림", href: "/failed", alertCount: 3 },
  ] }]} />);
  screen.getByRole("link", { name: "실패 알림, 미확인 3건" });
  screen.getByText("3");
});
