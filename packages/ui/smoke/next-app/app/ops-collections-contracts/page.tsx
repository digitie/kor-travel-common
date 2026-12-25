// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useEffect, useState } from "react";
import type { OpsCollection, OpsCollectionPreview, OpsCollectionTimeline } from "@kor-travel/ui/ops";
import { OpsCollectionsScreen, type OpsCollectionsScreenProps, type OpsCollectionsView } from "@kor-travel/ui/ops-collections";

// 수집 화면의 폭 검사 자료. 이름과 숫자는 모두 가짜다. 오늘 날짜로 만들어 "지금" 선도 함께 그린다.
const DAY = 86_400_000;
const OFFSET = 9 * 3_600_000;
const start = Math.floor((Date.now() + OFFSET) / DAY) * DAY - OFFSET;
const at = (minutes: number) => new Date(start + minutes * 60_000).toISOString();
const every = (hours: number, first: number) => Array.from({ length: 24 / hours }, (_, index) => first + index * hours * 60);
const clock = (minutes: number) => String(Math.floor(minutes / 60)).padStart(2, "0") + ":" + String(minutes % 60).padStart(2, "0");
const often = (text: string | null, runs = 20) => ({ text, runs, needed: 10 });

type Seed = { id: string; label: string; first: number; hours: number; often?: OpsCollection["often"]; targets?: OpsCollection["targets"] };
const seeds: Seed[] = [
  { id: "video", label: "영상 채널", first: 0, hours: 24, targets: { count: 24, due: 0, min_interval_seconds: 21_600, max_interval_seconds: 604_800, next_check_at: at(1450) } },
  { id: "post", label: "여행 글", first: 0, hours: 24, targets: { count: 9, due: 2, min_interval_seconds: 86_400, max_interval_seconds: 86_400, next_check_at: at(0) } },
  { id: "hours", label: "장소 영업시간", first: 140, hours: 6, often: often("일주일에 한 번쯤") },
  { id: "photo", label: "장소 사진", first: 1025, hours: 24, often: often(null, 4) },
  // 새 값이 없는 옛 서버의 응답이다.
  { id: "old", label: "행정구역", first: 200, hours: 24 },
];

const cronView = (first: number, hours: number, notes: string[] = []) => ({
  cron: `${first % 60} ${hours === 24 ? Math.floor(first / 60) : `${Math.floor(first / 60)}-23/${hours}`} * * *`,
  text: hours === 24 ? `매일 ${clock(first)}` : `${Math.floor(first / 60)}시부터 ${hours}시간마다, ${first % 60}분`, notes,
});

function collection({ id, label, first, hours, often: frequency, targets }: Seed): OpsCollection {
  const view = targets ? { cron: "", text: "대상마다 다름", notes: [] } : cronView(first, hours);
  const busy = !targets && id !== "old";
  return {
    schedule: id, label, kind: "data", kind_label: "장소 정보", provides: label, applied: true, problem: null, revision: 1, current: view, default: view,
    recommended: { ...view, reason: "원천의 갱신 주기와 맞습니다.", decided_by_owner: false }, matches_recommended: true, enabled: true, seasonal: false, cadence: null,
    next_run_at: targets ? null : at(first + 1440), next_run_may_skip: false, crowded_runs: targets ? null : busy ? 1 : 0,
    crowd: busy ? { at: ["08:20"], together: 4, others: ["주유소 가격", "단기예보", "대기질"] } : null, recent_together: 3,
    last_run: { run_id: id, started_at: at(60), seconds: 960, status: "SUCCESS" },
    // 가장 긴 "최대 메모리" 칸(앞 실행만 잰 것)과 잰 적이 없는 칸을 함께 둔다.
    ...(busy ? { last_run_unmeasured: "too_short", last_load: { run_id: "old", started_at: at(0), seconds: 960, cpu_seconds: 30, peak_rss_bytes: 1.2e9, read_bytes: 0, write_bytes: 0,
      db_active_seconds: 0, db_lock_seconds: 0, db_read_bytes: 0, db_wal_bytes: 0, unusual: ["peak_rss_bytes"] } } as const : { last_run_unmeasured: "missed", last_load: null } as const),
    edit: { editable: targets ? [] : ["interval", "time"], locked_reason: targets ? "대상마다 앱에서 정하는 간격" : null, min_interval_seconds: targets ? null : 21_600, max_interval_seconds: targets ? null : 604_800 },
    allowed_actions: targets ? [] : [{ action: "schedule.set_cron", disabled_reason: null, confirm: "reason", required_role: "admin" }] as unknown as OpsCollection["allowed_actions"],
    ...(frequency === undefined ? {} : { often: frequency }), ...(targets === undefined ? {} : { targets }),
  } as OpsCollection;
}

// 앱 안에서 5분마다 도는 수집. 가장 긴 까닭과, 앱이 꺼져 끝을 적지 못한 실행 하나를 함께 둔다.
const LOOP_RUNS = Array.from({ length: 30 }, (_, index) => ({
  started_at: new Date(Date.now() - index * 300_000).toISOString(), seconds: index % 7 === 0 && index < 8 ? null : 1.4,
  ...(index === 0 || index === 7 ? { result: "running" as const, note: null }
    : index === 1 ? { result: "failure" as const, note: "원천이 응답하지 않아 전에 받은 값을 그대로 두었습니다." }
      : index === 4 ? { result: "skipped" as const, note: "오늘 호출 상한에 닿아 건너뛰었습니다." } : { result: "success" as const, note: null }),
}));
const loop: OpsCollection = {
  ...collection({ id: "old", label: "공항 주차장", first: 0, hours: 24 }), schedule: "parking", current: { cron: "", text: "5분마다", notes: [] },
  loop: { interval_seconds: 300, last: LOOP_RUNS[1]!, calls_today: 212, calls_limit: 1000 }, next_run_at: new Date(Date.now() + 120_000).toISOString(),
  last_run: null, last_run_unmeasured: null, crowded_runs: null, crowd: null, recent_together: null, allowed_actions: [],
  edit: { editable: [], locked_reason: "코드나 설정에 정해 둔 간격", min_interval_seconds: null, max_interval_seconds: null },
};

function timeline(own: Seed[], now: number): OpsCollectionTimeline {
  const row = (id: string, label: string, app: string, first: number, hours: number, minutes: number) => ({
    app, own: app === "장소", schedule: id, label, seasonal: false, cadence: null, typical_seconds: minutes * 60, long_seconds: minutes * 120, next_run_at: null,
    runs: every(hours, first).map((minute) => ({ start: at(minute), may_skip: false })),
  });
  return {
    start: at(0), end: at(1440), now: new Date(now).toISOString(), crowd_limit: 4, recent_max: 4, missing: [],
    counts: [{ start: at(0), end: at(500), count: 2 }, { start: at(500), end: at(555), count: 4 }, { start: at(555), end: at(1440), count: 1 }],
    rows: [...own.filter((seed) => !seed.targets).map((seed) => row(seed.id, seed.label, "장소", seed.first, seed.hours, 15)),
      row("w1", "단기예보", "날씨", 135, 3, 34), row("w2", "대기질", "날씨", 35, 1, 9), row("t1", "주유소 가격", "교통", 0, 8, 52)],
  };
}

function preview(seed: Seed, cron: string, now: number): OpsCollectionPreview {
  const first = Number(cron.split(" ")[0]) + Math.floor(seed.first / 60) * 60;
  const side = (minute: number, frequency: OpsCollection["often"], notes: string[] = []) => ({
    view: cronView(minute, seed.hours, notes), runs_per_day: 24 / seed.hours, calls_per_day: 1160, crowded: [clock(minute), clock((minute + 360) % 1440)],
    next_run_at: at(minute + 1440), ...(frequency === undefined ? {} : { often: frequency }),
  });
  const unknown = seed.often?.text === null;
  // 50분과 55분은 이 수집은 겹치지 않지만 다른 수집이 밀리거나 가끔 도는 수집과 겹치는 때다.
  const other = {
    50: { code: "DELAYS_OTHERS", message: "3분 넘게 늦게 시작하는 날이 늘어나는 수집: 주유소 가격 거의 매일(전에는 사흘에 한 번쯤), 대기질 이틀에 한 번쯤. 그래도 저장할 수 있습니다." },
    55: { code: "OVERLAP_LATER", message: `1월 2일(토) ${clock(first)} 회차에는 가끔 도는 수집(행정구역 전체, 오래된 기록 정리)과도 겹쳐 모두 5개가 함께 돕니다. 그래도 저장할 수 있습니다.` },
  }[first % 60];
  const after = side(first, other ? often(null) : unknown || !seed.often ? seed.often : often("사흘에 한 번쯤"));
  // 45분은 겹침이 없는 때다.
  const clear = first % 60 === 45;
  const day = timeline([{ ...seed, first }], now);
  return {
    revision: 1, daily_share: 1300, blockers: [], before: side(seed.first, seed.often, ["11~4월에는 4시간마다", "못 받으면 25일까지 매일 다시"]),
    after: other || clear ? { ...after, crowded: [], often: null } : after,
    warnings: clear ? [] : other ? [other] : [{ code: "OVERLAP", message: `${clock(first)} 회차에 모두 4개가 함께 돕니다(주유소 가격, 단기예보, 대기질).` }],
    timeline: clear ? { ...day, counts: [{ start: at(0), end: at(1440), count: 2 }] } : day, timeline_before: timeline([seed], now).rows[0]!,
  } as unknown as OpsCollectionPreview;
}

/** `?overlap=pending`은 시험이 `overlap-done`(값이 `failed`면 실패)을 보낼 때까지 겹침을 세고 있는 서버, `failed`는 세지 못한 서버다. */
let counted: string | null = null;
if (typeof window !== "undefined") window.addEventListener("overlap-done", (event) => { counted = (event as CustomEvent<string>).detail ?? "done"; });
const overlap = () => counted ?? new URLSearchParams(location.search).get("overlap");
function answered(value: OpsCollectionPreview): OpsCollectionPreview {
  const seen = window as unknown as { previews?: number };
  seen.previews = (seen.previews ?? 0) + 1;
  const state = overlap();
  if (state !== "pending" && state !== "failed") return state ? { ...value, overlap: "done" } : value;
  const bare = (side: OpsCollectionPreview["before"]) => ({ ...side, crowded: [], often: null });
  return { ...value, overlap: state, before: bare(value.before), after: value.after && bare(value.after), timeline: null, timeline_before: null, day_reason: null, warnings: [] };
}

let asked = 0;
/** `?slow`면 두 번째 미리 보기부터 시험이 `preview-done`을 보낼 때까지 답하지 않는다. */
async function slow(path: string) {
  if (!path.endsWith("/preview") || !new URLSearchParams(location.search).has("slow") || asked++ === 0) return;
  await new Promise((resolve) => { window.addEventListener("preview-done", resolve, { once: true }); });
}

/** `?pending`이면 겹침을 아직 세고 있는 목록이다. */
const listed = (item: OpsCollection): OpsCollection => item.crowded_runs === null || !new URLSearchParams(location.search).has("pending") ? item
  : { ...item, crowded_runs: null, crowd: null, overlap_pending: true };

async function read(_signal: AbortSignal, path: string, params?: Record<string, string>) {
  // `?late`는 모든 답이 2초 늦는 서버다.
  if (new URLSearchParams(location.search).has("late")) await new Promise((resolve) => setTimeout(resolve, 2000));
  await slow(path);
  const seed = seeds.find((one) => one.id === path.split("/")[2]);
  const data = path === "/collections" ? { items: [...seeds.map(collection), loop].map(listed) }
    : path === "/collections/timeline" ? { ...timeline(seeds, Date.now()), loops: [{ schedule: "parking", label: loop.label, interval_seconds: 300, enabled: true }] }
      : path.endsWith("/preview") ? answered(preview(seed!, params!.cron!, Date.now()))
        : { collection: seed ? collection(seed) : loop, loop_runs: seed ? [] : LOOP_RUNS, calls_yesterday: 38, changes: overlap() ? [{ at: at(60), actor: "보기용 관리자", before: "매일 02:20", after: "매일 02:40", applied: true, reason: "겹치는 시각을 피함", overlap: "pending" }] : [], loads: [], usual: [], recommended_crowded_runs: null,
          about: { source: "보기용 기관", source_update: "하루 한 번", terms: null, apply: { state: "not_required", url: null }, docs: { state: "not_required", url: null }, quota: { state: "known", daily_limit: 1000, daily_share: 200 }, to_confirm: [] } };
  return { data, meta: {} };
}
const accept = async (request?: { params?: Record<string, unknown> }) => ({ result: "accepted", effect: { applied: true, overlap: request?.params?.overlap ?? null } });

export default function OpsCollectionsContracts() {
  const [view, setView] = useState<OpsCollectionsView | null>(null);
  useEffect(() => {
    const schedule = new URLSearchParams(location.search).get("detail");
    setView(schedule ? { name: "detail", schedule } : { name: "list" });
  }, []);
  return (
    // 옆 메뉴를 펼친 관리 화면처럼 넓은 화면의 폭을 줄인다.
    <main data-kt-surface="admin" className="p-4 lg:ml-64">
      {view && <OpsCollectionsScreen view={view} read={read as unknown as OpsCollectionsScreenProps["read"]}
        actions={{ run: accept, checkStatus: accept } as unknown as OpsCollectionsScreenProps["actions"]}
        links={{ list: "?", load: "?", detail: (schedule) => `?detail=${schedule}` }} />}
    </main>
  );
}
