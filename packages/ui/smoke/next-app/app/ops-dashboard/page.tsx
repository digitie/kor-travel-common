// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { Suspense, use, useState } from "react";
import { Logs } from "./logs";
import { AdminShell, AppMenu } from "@kor-travel/ui";
import { DagsterCatalog, OpsDashboard, opsMenuGroups, type OpsDashboardRun } from "@kor-travel/ui/ops";

const at = "2026-12-12T01:42:00Z";
const names = ["geo", "map", "transport", "weather", "PinVi"];
const groups = opsMenuGroups({
  capabilities: ["overview", "dagster", "failures", "datasets", "resources", "calls", "logs"],
  routes: {
    overview: "/ops-dashboard", dagster: "/ops-dashboard?view=dagster", failures: "/ops-dashboard?view=failures",
    schedules: "/ops-dashboard?view=schedules", datasets: "/ops-dashboard?view=datasets",
    resources: "/ops-dashboard?view=resources", calls: "/ops-dashboard?view=calls", logs: "/ops-dashboard?view=logs",
  },
  extensions: [{ id: "files", label: "원천 파일", href: "/ops-dashboard?view=files" },
    { id: "history", label: "운영 이력", href: "/ops-dashboard?view=history" }],
  failureCount: 3,
});
const runs: (OpsDashboardRun & { app: string })[] = ["주소 적재", "feature_place_transport_fuel_stations", "교통량 수집", "중기예보 수집"].map((job, i) => ({
  href: "#job", id: ["51ab77f2", "3c0f81aa", "e91b2d07", "7a21c9e0"][i]!, app: names[i]!, job, at,
  elapsedMs: [5400000, 2220000, 130000, 13200000][i]!, progress: [28, 50, 80, 63][i],
  step: ["주소 적재", "좌표 변환", "현재값 반영", "예보 저장"][i], cpuPct: [93, 71, 18, 4][i],
  memoryBytes: [5800, 2400, 380, 1100][i]! * 1000000,
  status: i === 3 ? { label: "정체 의심", tone: "warning" } : { label: "실행 중", tone: "info" },
}));

export default function OverviewExample(props: { searchParams: Promise<{ example?: string; view?: string }> }) {
  return <Suspense fallback={null}><Example {...props} /></Suspense>;
}

function Example({ searchParams }: { searchParams: Promise<{ example?: string; view?: string }> }) {
  const { example, view } = use(searchParams);
  const scope = example && names.includes(example) ? example : "geo";
  const [query, setQuery] = useState("");
  const selected = (app: string) => scope === app;
  const active = runs.filter(run => selected(run.app));
  const failures = active.slice(0, 2).map((run, i) => ({
    ...run, id: "failure-" + run.id, reason: i ? "원천 행 수 감소로 게시 보류" : "원천 응답 지연",
    repeats: i ? "1회" : "3회 / 6시간", status: { label: "확인 안 함", tone: "destructive" as const },
  }));
  if (view === "logs") return <AdminShell brand="운영 콘솔" title="로그·요청 타임라인" mainClassName="bg-kt-surface-page px-3 py-5 lg:px-7"
    menu={<AppMenu selection="solid" label="운영 콘솔 메뉴" groups={groups} activeItemId="ops-logs" />}>
    <Logs example={example} />
  </AdminShell>;
  if (view === "dagster") return <AdminShell brand="운영 콘솔" title="Dagster 카탈로그" mainClassName="px-4 py-5"
    menu={<AppMenu selection="solid" label="운영 콘솔 메뉴" groups={groups} activeItemId="ops-dagster" />}>
    <DagsterCatalog data={{ locations: [{
      name: "example_location_".repeat(5), load_status: "LOADED", error_code: null, updated_at: at,
      jobs: [], asset_count: 0, schedule_count: 0, sensor_count: 0, assets_stale: null,
    }] }} />
  </AdminShell>;
  return <AdminShell brand="운영 콘솔" title="운영 콘솔" description="검증용 예시 자료"
    mainClassName="bg-kt-surface-page px-4 py-5 lg:px-7"
    menu={<AppMenu selection="solid" label="운영 콘솔 메뉴" groups={groups} activeItemId="ops-overview" />}>
    <OpsDashboard meta={{ request_id: "demo", duration_ms: 1, generated_at: at }} live="live"
      search={{ label: "현재 실행에서 job · run ID 검색", submit: setQuery }}
      summary={{
        running: { value: active.length, note: "가장 긴 실행 1시간 30분" },
        queued: { value: 2, note: "실행 슬롯 대기" },
        failed24h: { value: failures.length, note: "최근 24시간" },
        delayed: { value: Number(selected("map")), note: "예약 시각 기준" },
        stale: { value: Number(selected("weather")), note: "게시 시각 기준", warning: selected("weather") },
        heartbeat: { value: "1/1", note: "마지막 수신 4초 전" },
      }}
      notices={["주소 적재 완료 · 게시 시각 확인 필요"]}
      runs={active.filter(run => run.job.includes(query) || run.id.includes(query))}
      failures={failures} failuresHref="#failures" app={{
        name: scope, status: { label: "정상", tone: "success" }, host: "예시 호스트", location: scope,
        schedules: "9/10", sensors: "3/3", lastSuccess: at, cpuPct: 34, jobs: 12, href: "#jobs",
      }} />
  </AdminShell>;
}
