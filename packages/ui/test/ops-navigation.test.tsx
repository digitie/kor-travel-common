// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { render, screen } from "@testing-library/react";
import { it, expect, vi } from "vitest";
import { OpsNavigation, opsNavLabel, activeOpsMenuId, opsMenuGroups, OPS_COLLECTIONS_LABEL, OPS_EXTENSIONS_GROUP_LABEL, type OpsNavView } from "../src/ops-navigation";

const path = (view: OpsNavView) => "/ops/" + view;

it("설계 §3.1 순서와 화면명을 보존하고 링크에는 상위 항목 하나만 표시한다", () => {
  render(<OpsNavigation capabilities={["logs", "calls", "resources", "datasets", "dagster", "overview", "failures"]}
    active="dagster" hrefFor={path} />);
  const nav = screen.getByRole("navigation", { name: "운영 콘솔 화면" });
  expect(screen.getAllByRole("link").map(a => a.textContent)).toEqual([
    "운영 개요", "Dagster 카탈로그", "실패 알림", "스케줄·센서", "데이터셋 신선도", "자원·실시간 지표", "API 호출", "로그·요청 타임라인",
  ]);
  expect(nav.querySelectorAll('[aria-current="page"]')).toHaveLength(1);
  expect(screen.getByRole("link", { current: "page" }).textContent).toBe(opsNavLabel("dagster"));
});

it("허용된 경로만 만들고 앱 전용 링크를 뒤에 둔다", () => {
  const hrefFor = vi.fn((view: OpsNavView) => "/ops?view=" + view);
  render(<OpsNavigation capabilities={["dagster", "dagster", "other"]} active="request" hrefFor={hrefFor}
    extensions={[{ label: "요청 추적", href: "/ops?view=request", active: true }]}
    linkComponent={props => <a {...props} data-test-link="" />} />);
  expect(hrefFor.mock.calls).toEqual([["dagster"], ["schedules"]]);
  expect(screen.getAllByRole("link").map(a => a.getAttribute("href"))).toEqual([
    "/ops?view=dagster", "/ops?view=schedules", "/ops?view=request",
  ]);
  expect(screen.getByRole("link", { current: "page" }).hasAttribute("data-test-link")).toBe(true);
  expect(screen.getByRole("link", { current: "page" }).textContent).toBe("요청 추적");
});

it("표시할 화면이 없으면 빈 탐색 영역을 만들지 않는다", () => {
  render(<OpsNavigation capabilities={[]} active="logs" hrefFor={path} />);
  expect(screen.queryByRole("navigation")).toBeNull();
});

it("메뉴 순서와 이름을 고정하고 허용하지 않은 화면과 빈 그룹을 생략한다", () => {
  const groups = opsMenuGroups({
    capabilities: ["dagster", "overview", "failures", "logs"],
    routes: { logs: "/logs", dagster: "/jobs", calls: "/calls", failures: "/alerts", overview: "/ops" },
    extensions: [{ id: "files", label: "원천 파일", href: "/files" }], failureCount: 3,
  });
  expect(groups.map(g => g.label)).toEqual(["수집 파이프라인", "모니터링", "운영 도구"]);
  expect(groups.flatMap(g => g.items.map(i => i.label))).toEqual([
    "운영 개요", "Dagster 카탈로그", "실패 알림", "로그·요청 타임라인", "원천 파일",
  ]);
  expect(groups[0]?.items[2]?.alertCount).toBe(3);
  expect(opsMenuGroups({ capabilities: [], routes: { overview: "/ops" } })).toEqual([]);
});

it("앱 전용 그룹 이름은 앱이 정하고, 기본은 중립 이름이며, 링크가 없으면 그룹이 없다", () => {
  const base = { capabilities: ["overview"], routes: { overview: "/ops" } } as const;
  const extensions = [{ id: "uploads", label: "오프라인 업로드", href: "/uploads" }];
  const ext = (groups: ReturnType<typeof opsMenuGroups>) => groups.find(g => g.id === "ops-extensions");
  expect(OPS_EXTENSIONS_GROUP_LABEL).toBe("운영 도구");
  expect(ext(opsMenuGroups({ ...base, extensions }))?.label).toBe(OPS_EXTENSIONS_GROUP_LABEL);
  expect(ext(opsMenuGroups({ ...base, extensions, extensionsLabel: "  지도 데이터 " }))).toMatchObject({
    id: "ops-extensions", label: "지도 데이터",
  });
  expect(ext(opsMenuGroups({ ...base, extensions, extensionsLabel: " 	" }))?.label).toBe(OPS_EXTENSIONS_GROUP_LABEL);
  expect(ext(opsMenuGroups({ ...base, extensionsLabel: "지도 데이터" }))).toBeUndefined();
  expect(ext(opsMenuGroups({ ...base, extensions: [{ id: "ops-x", label: "예약", href: "/x" }], extensionsLabel: "지도 데이터" })))
    .toBeUndefined();
  const labels = opsMenuGroups({ ...base, extensions }).map(g => g.label ?? "");
  expect(labels.some(label => label.includes("확장 칸"))).toBe(false);
});

it("경로와 쿼리로 한 항목만 선택하고 권한 없는 부모를 복원하지 않는다", () => {
  const groups = opsMenuGroups({
    capabilities: ["overview", "calls", "logs", "dagster"],
    routes: { overview: "/ops", calls: "/ops/logs?tab=api", logs: "/ops/logs", dagster: "/ops?view=dagster", schedules: "/ops?view=schedules" },
    extensions: [{ id: "duplicate", label: "중복", href: "/ops/logs" }],
  });
  expect(groups).toHaveLength(2);
  expect(activeOpsMenuId(groups, "/ops/logs?p=1&tab=api")).toBe("ops-calls");
  expect(activeOpsMenuId(groups, "/ops/logs")).toBe("ops-logs");
  expect(activeOpsMenuId(groups, "/ops?view=schedules")).toBe("ops-schedules");
  expect(activeOpsMenuId(groups, "/ops?view=request&id=1", { logs: ["/ops?view=request"] })).toBe("ops-logs");
  expect(activeOpsMenuId(groups, "/admin/etl/runs/1", { dagster: ["/admin/etl/runs"] })).toBe("ops-dagster");
  expect(activeOpsMenuId(groups, "/requests/1", { failures: ["/requests"] })).toBeNull();
});

it("같은 주소·예약 ID·모호한 쿼리와 숨겨진 부모를 선택하지 않는다", () => {
  const groups = opsMenuGroups({ capabilities: ["logs"], routes: { logs: "/ops?a=1&b=2" },
    extensions: [
      { id: "ops-dagster", label: "충돌", href: "/other" },
      { id: "duplicate", label: "중복", href: "/ops/?b=2&a=1#tab" },
      { id: "files", label: "파일", href: "/files" },
      { id: "files", label: "다른 항목", href: "/other" },
    ] });
  expect(groups.flatMap(g => g.items.map(i => i.id))).toEqual(["ops-logs", "files"]);
  expect(activeOpsMenuId(groups, "/ops?a=1&b=2&a=2")).toBeNull();
  expect(activeOpsMenuId(groups, "/ops?a=1&b=2")).toBe("ops-logs");
  expect(activeOpsMenuId(groups, "/run/1", { dagster: ["/run"] })).toBeNull();
});

it("수집 일정은 경로를 넘긴 앱에만 스케줄·센서 다음에 보이고, 같은 경로의 앱 전용 링크를 대신한다", () => {
  const base = { capabilities: ["dagster", "datasets"], routes: { dagster: "/ops/dagster", schedules: "/ops/schedules", datasets: "/ops/datasets" } };
  const extensions = [{ id: "schedules", label: "수집 시각", href: "/ops/x/schedules" }, { id: "files", label: "원천 파일", href: "/files" }];
  const labels = (groups: ReturnType<typeof opsMenuGroups>) => groups.map(g => g.items.map(i => i.label));
  // 아직 앱 전용 링크로 둔 앱은 그대로다.
  expect(labels(opsMenuGroups({ ...base, extensions }))).toEqual([["Dagster 카탈로그", "스케줄·센서", "데이터셋 신선도"], ["수집 시각", "원천 파일"]]);
  const groups = opsMenuGroups({ ...base, extensions, collections: "/ops/x/schedules", icons: {} });
  expect(labels(groups)).toEqual([["Dagster 카탈로그", "스케줄·센서", OPS_COLLECTIONS_LABEL, "데이터셋 신선도"], ["원천 파일"]]);
  expect(groups[0]?.items[2]?.icon).toBeTruthy();
  expect(activeOpsMenuId(groups, "/ops/x/schedules/load?schedule=a")).toBe("ops-collections");
  expect(labels(opsMenuGroups({ capabilities: [], routes: {}, collections: "/c" }))).toEqual([[OPS_COLLECTIONS_LABEL]]);
  expect(opsMenuGroups({ capabilities: [], routes: {}, collections: "https://example.com/c" })).toEqual([]);
});
