// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { OpsCollection, OpsCollectionPreview, OpsCollectionTimeline, OpsTimelineRow } from "../src/ops-contract";
import { choiceFromCron, cronFromChoice, crowdedBands, formatSpan, formatWhen, overlappingRows, timelineBins } from "../src/ops-collection-model";
import { CollectionTimeline } from "../src/ops-collection-timeline";
import { OpsCollectionsScreen, type OpsCollectionsScreenProps } from "../src/ops-collections";

vi.mock("../src/echarts-line-chart", () => {
  const Chart = () => <div data-testid="chart" />;
  return { EChartsLineChart: Object.assign(Chart, { Grid: Chart, XAxis: Chart, YAxis: Chart, Tooltip: Chart, Line: Chart }) };
});

const NOW = Date.parse("2026-12-22T11:38:00+09:00");
const at = (time: string) => `2026-12-22T${time}:00+09:00`;
const view = (cron: string, text: string, notes: string[] = []) => ({ cron, text, notes });
const row = (part: Partial<OpsTimelineRow>): OpsTimelineRow => ({
  app: "교통", own: true, schedule: "ferry", label: "여객선", seasonal: false, cadence: null,
  typical_seconds: 600, long_seconds: 1200, next_run_at: null, runs: [{ start: at("08:45"), may_skip: false }], ...part,
});
const timeline = (rows: OpsTimelineRow[], now = at("11:38")): OpsCollectionTimeline => ({
  start: at("00:00"), end: "2026-12-23T00:00:00+09:00", now, crowd_limit: 2, missing: [], rows,
  counts: [{ start: at("08:50"), end: at("09:01"), count: 2 }],
});
const item = (part: Partial<OpsCollection> = {}): OpsCollection => ({
  schedule: "ferry", label: "여객선 시간표", kind: "data", kind_label: "시간표", provides: "항로", applied: true, problem: null, revision: 3,
  current: view("45 */4 * * *", "0시부터 4시간마다, 45분"), default: view("45 */4 * * *", "0시부터 4시간마다, 45분"),
  recommended: { ...view("45 2-23/4 * * *", "2시부터 4시간마다, 45분"), reason: "겹치지 않습니다.", decided_by_owner: false },
  matches_recommended: false, enabled: true, seasonal: false, cadence: null, next_run_at: at("12:45"), next_run_may_skip: false,
  crowded_runs: 2, last_run: { run_id: "r", started_at: at("08:45"), seconds: 1440, status: "SUCCESS" }, last_load: null,
  edit: { editable: ["interval", "time"], locked_reason: null, min_interval_seconds: 14400, max_interval_seconds: 86400 },
  allowed_actions: [{ action: "schedule.set_cron", disabled_reason: null, confirm: "reason", required_role: "admin" }] as OpsCollection["allowed_actions"],
  ...part,
});
const locked = item({
  schedule: "slide", label: "산사태 예보", matches_recommended: true, seasonal: true,
  edit: { editable: [], locked_reason: "소유자가 정한 주기", min_interval_seconds: null, max_interval_seconds: null },
  allowed_actions: [{ action: "schedule.set_cron", disabled_reason: "SCHEDULE_LOCKED", confirm: "reason", required_role: "admin" }] as OpsCollection["allowed_actions"],
});
const preview = (cron: string, part: Partial<OpsCollectionPreview> = {}): OpsCollectionPreview => {
  const side = { view: view(cron, `미리 ${cron}`), runs_per_day: 6, calls_per_day: 180, crowded: [], next_run_at: at("12:10") };
  return { revision: 7, daily_share: 300, before: side, after: side, blockers: [], warnings: [], timeline: timeline([row({})]), timeline_before: row({}), ...part };
};

const answers = { preview: (cron: string) => preview(cron) };
const read = vi.fn(async (_signal: AbortSignal, path: string, params?: Record<string, string>) => {
  const data = path === "/collections" ? { items: [item(), locked] }
    : path === "/collections/timeline" ? timeline([row({})])
      : path === "/collections/live" ? { server: { cpu_count: 4, cpu_pct: 50, io_wait_pct: null, mem_total_bytes: 8e9, mem_used_bytes: 7e9 }, db: null, runs: [
        { run_id: "o", app: "날씨", own: false, label: "대기질", schedule: null, started_at: at("11:35"), typical_seconds: 60, long_seconds: 90, load: null }] }
        : path.endsWith("/preview") ? answers.preview(params?.cron ?? "")
          : { collection: item(), about: { source: null, source_update: "하루 한 번", terms: null, apply: { state: "not_required", url: null }, docs: { state: "url", url: "https://www.example.go.kr/a" }, quota: { state: "known", daily_limit: 1000, daily_share: 300 }, to_confirm: [] },
            calls_yesterday: null, changes: [], loads: [], usual: [], recommended_crowded_runs: 1 };
  return { data, meta: {} };
});
const run = vi.fn();
const checkStatus = vi.fn();
const props = (part: Partial<OpsCollectionsScreenProps> = {}) => ({
  read: read as unknown as OpsCollectionsScreenProps["read"], actions: { run, checkStatus } as OpsCollectionsScreenProps["actions"], view: { name: "list" } as const,
  links: { list: "/l", load: "/b", detail: (schedule: string) => `/d/${schedule}` }, ...part,
});
const openEditor = async () => {
  render(<OpsCollectionsScreen {...props()} />);
  fireEvent.click((await screen.findAllByRole("button", { name: "여객선 시간표 주기 바꾸기" }))[0]!);
  return screen.findByRole("dialog");
};
const change = (dialog: HTMLElement, label: string, value: string) => fireEvent.change(within(dialog).getByLabelText(label), { target: { value } });
const saveButton = async (dialog: HTMLElement, name = "저장") => {
  await waitFor(() => expect((within(dialog).getByRole("button", { name }) as HTMLButtonElement).disabled).toBe(false));
  return within(dialog).getByRole("button", { name });
};

beforeEach(() => { vi.spyOn(Date, "now").mockReturnValue(NOW); });
afterEach(() => { cleanup(); vi.useRealTimers(); vi.restoreAllMocks(); read.mockClear(); run.mockReset(); checkStatus.mockReset(); answers.preview = (cron) => preview(cron); });

it.each([
  "*/15 * * * *", "7-59/15 * * * *", "5 * * * *", "45 */4 * * *", "45 2-23/4 * * *", "0 3 * * *", "0 3 * * 1", "12 4 22 * *",
])("고를 수 있는 cron %s은 고른 값으로 갔다가 그대로 돌아온다", (cron) => {
  const choice = choiceFromCron(cron);
  expect(choice.every).not.toBe("raw");
  expect(cronFromChoice(choice)).toBe(cron);
});

it("고를 수 없는 cron은 직접 입력으로 열고 뜻을 바꾸지 않는다", () => {
  for (const cron of ["0 3 31 * *", "20 4 2-8 1,7 *", "0 0,7,13 * * *", "0 5-22/4 * * *", '["20 * * 5-10 *","20 1-23/4 * 1-4,11,12 *"]']) {
    expect(choiceFromCron(cron)).toMatchObject({ every: "raw", raw: cron });
    expect(cronFromChoice(choiceFromCron(cron))).toBe(cron);
  }
  expect(choiceFromCron("0 0,8,16 * * *")).toMatchObject({ every: "h8", hour: 0 });
  expect(cronFromChoice({ ...choiceFromCron("0 3 * * *"), minute: 60 })).toBeNull();
});

it("시각과 걸린 시간을 읽기 쉽게 적는다", () => {
  expect(formatWhen(at("16:00"), NOW)).toBe("오늘 16:00");
  expect(formatWhen("2026-12-22T15:30:00Z", NOW)).toBe("내일 00:30");
  expect(formatWhen("2027-01-02T04:20:00+09:00", NOW)).toBe("1월 2일 04:20");
  expect([formatSpan(3599), formatSpan(86399), formatSpan(172800), formatSpan(null)]).toEqual(["1시간", "1일", "2일", "—"]);
});

it("15분 칸마다 가장 많이 겹친 수를 구하고 이어진 칸을 묶는다", () => {
  const bins = timelineBins(timeline([]));
  expect(bins.map((count, index) => (count ? index : -1)).filter((index) => index >= 0)).toEqual([35, 36]);
  expect(crowdedBands(bins, 2)).toEqual([[35, 2]]);
});

it("바꾸기 창에는 많이 겹치는 회차와 함께 도는 줄만 남긴다", () => {
  const near = row({ schedule: "near", runs: [{ start: at("08:55"), may_skip: false }] });
  const far = row({ schedule: "far", runs: [{ start: at("20:45"), may_skip: false }] });
  const own = row({ runs: [{ start: at("08:45"), may_skip: false }, { start: at("20:45"), may_skip: false }] });
  expect(overlappingRows(timeline([own, near, far])).map((one) => one.schedule)).toEqual(["ferry", "near"]);
  expect(overlappingRows({ ...timeline([own, near, far]), counts: [] })).toHaveLength(3);
});

it.each(["00:00", "00:03", "11:38", "23:59"])("%s에도 오늘 돌지 않는 줄에는 지금 선이 없다", (time) => {
  const { container } = render(<CollectionTimeline data={timeline([
    row({}), row({ schedule: "amenity", label: "지하철 편의시설", seasonal: true, cadence: "retry", runs: [], next_run_at: "2027-01-02T04:20:00+09:00" }),
  ], at(time))} />);
  const [running, idle] = container.querySelectorAll("[data-slot=collection-timeline-row]");
  expect(running!.querySelectorAll("[data-slot=collection-timeline-now]")).toHaveLength(1);
  expect(idle!.querySelector("[data-slot=collection-timeline-now]")).toBeNull();
  expect(idle!.textContent).toBe("지하철 편의시설계절별재시도 기간오늘은 실행하지 않음 (다음 1월 2일)");
});

it("소유자가 정한 주기에는 바꾸기 단추가 없고 이유를 보인다", async () => {
  render(<OpsCollectionsScreen {...props()} />);
  expect((await screen.findAllByText("소유자가 정한 주기")).length).toBeGreaterThan(0);
  expect(screen.queryByRole("button", { name: "산사태 예보 주기 바꾸기" })).toBeNull();
});

it("동작 처리기가 없으면 보기만 한다", async () => {
  render(<OpsCollectionsScreen {...props({ actions: undefined })} />);
  await screen.findAllByText("산사태 예보");
  expect(screen.queryByRole("button", { name: /주기 바꾸기/ })).toBeNull();
});

it("미리 본 번호와 사유로 저장하고 저장 뒤 목록을 다시 읽는다", async () => {
  run.mockResolvedValue({ result: "accepted", effect: { applied: false } });
  const dialog = await openEditor();
  change(dialog, "시작 분", "10");
  change(dialog, "바꾸는 이유", " 첫 배 전에 받기 ");
  fireEvent.click(await saveButton(dialog));
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(run).toHaveBeenCalledTimes(1);
  expect(run.mock.calls[0]![0]).toMatchObject({
    action: "schedule.set_cron", target: { kind: "schedule", id: "ferry" }, reason: "첫 배 전에 받기", params: { cron: "10 */4 * * *", expected_revision: 7 },
  });
  expect(screen.getByText(/아직 반영하지 못해/)).toBeTruthy();
  await waitFor(() => expect(read.mock.calls.filter(([, path]) => path === "/collections")).toHaveLength(2));
});

it("많이 겹치면 경고하지만 저장할 수 있고, 막는 이유가 있으면 저장할 수 없다", async () => {
  answers.preview = (cron) => preview(cron, cron.startsWith("10 ")
    ? { warnings: [{ code: "OVERLAP", message: "세 번 겹칩니다." }, { code: "MEMORY_SHORT", message: "모자랍니다." }] }
    : cron === "45 * * * *" ? { blockers: [{ code: "INTERVAL_OUT_OF_RANGE", message: "가장 짧은 간격은 4시간입니다." }], warnings: [{ code: "OVERLAP", message: "세 번 겹칩니다." }] } : {});
  const dialog = await openEditor();
  change(dialog, "바꾸는 이유", "시험해 봅니다");
  change(dialog, "시작 분", "10");
  await saveButton(dialog, "겹쳐도 저장");
  expect(within(dialog).getByText("모자랍니다.")).toBeTruthy();
  change(dialog, "시작 분", "45");
  change(dialog, "간격", "h1");
  expect(await within(dialog).findByText("저장할 수 없습니다")).toBeTruthy();
  expect(within(dialog).queryByText("세 번 겹칩니다.")).toBeNull();
  expect((within(dialog).getByRole("button", { name: "저장" }) as HTMLButtonElement).disabled).toBe(true);
});

it("결과를 모르면 같은 요청만 다시 보낸다", async () => {
  run.mockRejectedValueOnce(new Error("offline")).mockResolvedValueOnce({ result: "accepted", effect: { applied: true } });
  checkStatus.mockRejectedValue(new Error("offline"));
  const dialog = await openEditor();
  change(dialog, "시작 분", "10");
  change(dialog, "바꾸는 이유", "첫 배 전에 받기");
  fireEvent.click(await saveButton(dialog));
  const again = await within(dialog).findByRole("button", { name: "다시 확인" });
  expect((within(dialog).getByLabelText("시작 분") as HTMLSelectElement).disabled).toBe(true);
  fireEvent.click(again);
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(checkStatus).toHaveBeenCalledWith(run.mock.calls[0]![0].actionId);
  expect(run.mock.calls[1]![0]).toEqual(run.mock.calls[0]![0]);
});

it("그 사이 바뀌었으면 알리고 새 번호로 다시 저장한다", async () => {
  let revision = 7;
  answers.preview = (cron) => preview(cron, { revision });
  run.mockImplementationOnce(async () => { revision = 8; return { result: "blocked", reason_code: "REVISION_CONFLICT" }; }).mockResolvedValueOnce({ result: "accepted", effect: {} });
  const dialog = await openEditor();
  change(dialog, "시작 분", "10");
  change(dialog, "바꾸는 이유", "첫 배 전에 받기");
  fireEvent.click(await saveButton(dialog));
  expect(await within(dialog).findByText(/그 사이 다른 변경/)).toBeTruthy();
  fireEvent.click(await saveButton(dialog));
  await waitFor(() => expect(run).toHaveBeenCalledTimes(2));
  expect(run.mock.calls[1]![0].params.expected_revision).toBe(8);
  expect(run.mock.calls[1]![0].actionId).not.toBe(run.mock.calls[0]![0].actionId);
});

it("부하 화면은 5초마다 읽고 화면을 가리면 멈춘다", async () => {
  vi.useFakeTimers();
  const count = () => read.mock.calls.filter(([, path]) => path === "/collections/live").length;
  const { unmount } = render(<OpsCollectionsScreen {...props({ view: { name: "load" } })} />);
  await act(() => vi.advanceTimersByTimeAsync(10));
  await act(() => vi.advanceTimersByTimeAsync(10));
  await act(() => vi.advanceTimersByTimeAsync(10));
  expect(screen.getAllByText("날씨 앱의 관리 화면에서 볼 수 있습니다").length).toBeGreaterThan(0);
  const before = count();
  await act(() => vi.advanceTimersByTimeAsync(5_000));
  expect(count()).toBe(before + 1);
  const visible = vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
  act(() => { document.dispatchEvent(new Event("visibilitychange")); });
  await act(() => vi.advanceTimersByTimeAsync(30_000));
  expect(count()).toBe(before + 1);
  visible.mockReturnValue("visible");
  await act(async () => { document.dispatchEvent(new Event("visibilitychange")); });
  expect(count()).toBe(before + 2);
  unmount();
  await vi.advanceTimersByTimeAsync(30_000);
  expect(count()).toBe(before + 2);
});

it("설명 화면은 링크를 새 창으로 열고, 추천대로 바꾸기는 그 값으로 연다", async () => {
  render(<OpsCollectionsScreen {...props({ view: { name: "detail", schedule: "ferry" } })} />);
  const link = await screen.findByRole("link", { name: /기관의 설명 페이지/ });
  expect([link.getAttribute("target"), link.getAttribute("rel")]).toEqual(["_blank", "noopener noreferrer"]);
  expect(screen.getByText("신청 필요 없음")).toBeTruthy();
  expect(screen.getAllByText("확인 필요")).toHaveLength(2);
  fireEvent.click(screen.getByRole("button", { name: "추천대로 바꾸기" }));
  const dialog = await screen.findByRole("dialog");
  expect((within(dialog).getByLabelText("첫 회차") as HTMLSelectElement).value).toBe("2");
});
