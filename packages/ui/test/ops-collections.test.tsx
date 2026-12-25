// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { OpsCollection, OpsCollectionDetail, OpsCollectionPreview, OpsCollectionTargets, OpsCollectionTimeline, OpsTimelineRow } from "../src/ops-contract";
import { choiceFromCron, cronFromChoice, crowdedBands, formatSpan, formatWhen, overlappingRows, timelineBins } from "../src/ops-collection-model";
import { CollectionTimeline } from "../src/ops-collection-timeline";
import { OpsCollectionsScreen, type OpsCollectionsScreenProps } from "../src/ops-collections";

vi.mock("../src/echarts-line-chart", () => {
  const Chart = () => <div data-testid="chart" />;
  return { EChartsLineChart: Object.assign(Chart, { Grid: Chart, XAxis: Chart, YAxis: Chart, Tooltip: Chart, Line: Chart, Dot: Chart }) };
});

const NOW = Date.parse("2026-12-22T11:38:00+09:00");
const at = (time: string) => `2026-12-22T${time}:00+09:00`;
const view = (cron: string, text: string, notes: string[] = []) => ({ cron, text, notes });
const row = (part: Partial<OpsTimelineRow>): OpsTimelineRow => ({
  app: "교통", own: true, schedule: "ferry", label: "여객선", seasonal: false, cadence: null,
  typical_seconds: 600, long_seconds: 1200, next_run_at: null, runs: [{ start: at("08:45"), may_skip: false }], ...part,
});
const timeline = (rows: OpsTimelineRow[], now = at("11:38")): OpsCollectionTimeline => ({
  start: at("00:00"), end: "2026-12-23T00:00:00+09:00", now, crowd_limit: 2, recent_max: null, missing: [], rows,
  counts: [{ start: at("08:50"), end: at("09:01"), count: 2 }],
});
const item = (part: Partial<OpsCollection> = {}): OpsCollection => ({
  schedule: "ferry", label: "여객선 시간표", kind: "data", kind_label: "시간표", provides: "항로", applied: true, problem: null, revision: 3,
  current: view("45 */4 * * *", "0시부터 4시간마다, 45분"), default: view("45 */4 * * *", "0시부터 4시간마다, 45분"),
  recommended: { ...view("45 2-23/4 * * *", "2시부터 4시간마다, 45분"), reason: "겹치지 않습니다.", decided_by_owner: false },
  matches_recommended: false, enabled: true, seasonal: false, cadence: null, next_run_at: at("12:45"), next_run_may_skip: false,
  crowded_runs: 2, crowd: { at: ["08:45", "16:45"], together: 6, others: ["유가", "단기예보", "대기질"] }, recent_together: 5, last_run: { run_id: "r", started_at: at("08:45"), seconds: 1440, status: "SUCCESS" }, last_load: null,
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

const answers = { preview: (cron: string) => preview(cron), items: [item(), locked], detail: item(), docs: "https://www.example.go.kr/a", extra: {} as Partial<OpsCollectionDetail> };
const read = vi.fn(async (_signal: AbortSignal, path: string, params?: Record<string, string>) => {
  const data = path === "/collections" ? { items: answers.items }
    : path === "/collections/timeline" ? timeline([row({})])
      : path === "/collections/live" ? { server: { cpu_count: 4, cpu_pct: 50, io_wait_pct: null, mem_total_bytes: 8e9, mem_used_bytes: 7e9 }, db: null, runs: [
        { run_id: "o", app: "날씨", own: false, label: "대기질", schedule: null, started_at: at("11:35"), typical_seconds: 60, long_seconds: 90, load: null }] }
        : path.endsWith("/preview") ? answers.preview(params?.cron ?? "")
          : { collection: answers.detail, about: { source: null, source_update: "하루 한 번", terms: null, apply: { state: "not_required", url: null }, docs: { state: "url", url: answers.docs }, quota: { state: "known", daily_limit: 1000, daily_share: 300 }, to_confirm: [] },
            calls_yesterday: null, changes: [], loads: [], usual: [], recommended_crowded_runs: 1, ...answers.extra };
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
afterEach(() => { cleanup(); vi.useRealTimers(); vi.restoreAllMocks(); read.mockClear(); run.mockReset(); checkStatus.mockReset(); Object.assign(answers, { preview: (cron: string) => preview(cron), items: [item(), locked], detail: item(), docs: "https://www.example.go.kr/a", extra: {} }); });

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
  expect(crowdedBands(bins, null)).toEqual([]);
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

it("화면에 보인 번호와 주기, 사유로 저장하고 저장 뒤 목록을 다시 읽는다", async () => {
  run.mockResolvedValue({ result: "accepted", effect: { applied: false } });
  const dialog = await openEditor();
  change(dialog, "시작 분", "10");
  change(dialog, "바꾸는 이유", " 첫 배 전에 받기 ");
  fireEvent.click(await saveButton(dialog));
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(run).toHaveBeenCalledTimes(1);
  expect(run.mock.calls[0]![0]).toMatchObject({
    action: "schedule.set_cron", target: { kind: "schedule", id: "ferry" }, reason: "첫 배 전에 받기", params: { cron: "10 */4 * * *", expected_revision: 3, expected_cron: "45 */4 * * *" },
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

it("그 사이 바뀌었으면 알리고, 새로 읽은 번호와 주기로만 다시 저장한다", async () => {
  let revision = 7;
  const before = { ...preview("0 5 * * *").before, view: view("0 5 * * *", "매일 5시") };
  answers.preview = (cron) => preview(cron, { revision, before });
  run.mockImplementationOnce(async () => { revision = 8; return { result: "blocked", reason_code: "REVISION_CONFLICT" }; }).mockResolvedValueOnce({ result: "accepted", effect: {} });
  const dialog = await openEditor();
  change(dialog, "시작 분", "10");
  change(dialog, "바꾸는 이유", "첫 배 전에 받기");
  fireEvent.click(await saveButton(dialog));
  expect(await within(dialog).findByText(/그 사이 다른 변경/)).toBeTruthy();
  fireEvent.click(await saveButton(dialog));
  await waitFor(() => expect(run).toHaveBeenCalledTimes(2));
  // 창을 연 뒤 미리 보기가 새 번호(7)를 돌려줘도, 화면에 보인 적 없는 값으로는 저장하지 않는다.
  expect(run.mock.calls[0]![0].params).toMatchObject({ expected_revision: 3, expected_cron: "45 */4 * * *" });
  expect(within(dialog).getByText("지금 매일 5시")).toBeTruthy();
  expect(run.mock.calls[1]![0].params).toMatchObject({ expected_revision: 8, expected_cron: "0 5 * * *" });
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

const clear = (disabled: string | null = null) => ({ action: "schedule.clear_cron", disabled_reason: disabled, tier: 1 }) as unknown as OpsCollection["allowed_actions"][number];

it("창을 열면 초점이 제목으로 가고, 뒤의 화면은 막고, 닫으면 누른 단추로 돌아온다", async () => {
  render(<OpsCollectionsScreen {...props()} />);
  const opener = (await screen.findAllByRole("button", { name: "여객선 시간표 주기 바꾸기" }))[0]!;
  opener.focus();
  fireEvent.click(opener);
  const dialog = await screen.findByRole("dialog");
  await waitFor(() => expect(document.activeElement).toBe(within(dialog).getByRole("heading", { name: "여객선 시간표 주기 바꾸기" })));
  // 뒤의 단추는 보조 기술과 초점에서 빠지고, 누를 수도 없다.
  expect(screen.queryAllByRole("button", { name: "여객선 시간표 주기 바꾸기" })).toHaveLength(0);
  expect(document.body.style.pointerEvents).toBe("none");
  fireEvent.click(within(dialog).getByRole("button", { name: "취소" }));
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  await waitFor(() => expect(document.activeElement).toBe(opener));
});

it("다른 수집의 창으로 바뀌면 고르던 값을 버리고 새로 시작한다", async () => {
  answers.items = [item(), item({ schedule: "air", label: "대기질", revision: 5, current: view("5 * * * *", "1시간마다, 5분") })];
  const dialog = await openEditor();
  change(dialog, "시작 분", "10");
  change(dialog, "바꾸는 이유", "첫 배 전에 받기");
  // 화면은 막지만, 막지 못하는 경로로 대상이 바뀌어도 앞 수집의 값이 남으면 안 된다.
  fireEvent.click(screen.getAllByRole("button", { name: "대기질 주기 바꾸기", hidden: true })[0]!);
  const next = await screen.findByRole("dialog", { name: "대기질 주기 바꾸기" });
  expect((within(next).getByLabelText("시작 분") as HTMLSelectElement).value).toBe("5");
  expect((within(next).getByLabelText("간격") as HTMLSelectElement).value).toBe("h1");
  expect((within(next).getByLabelText("바꾸는 이유") as HTMLInputElement).value).toBe("");
});

it.each(["http://www.example.go.kr/a", "/docs", "//www.example.go.kr/a", "javascript:alert(1)"])("https가 아닌 주소 %s에는 링크를 걸지 않는다", async (url) => {
  answers.docs = url;
  render(<OpsCollectionsScreen {...props({ view: { name: "detail", schedule: "ferry" } })} />);
  await screen.findByText("신청 필요 없음");
  expect(screen.queryByRole("link", { name: /기관의 설명 페이지/ })).toBeNull();
});

it("저장한 값을 쓸 수 없어 기본값으로 돌 때도 되돌려 지울 수 있다", async () => {
  run.mockResolvedValue({ result: "accepted", effect: { applied: true } });
  const broken = item({ problem: "저장한 주기를 쓸 수 없어 기본값으로 돌고 있습니다." });
  answers.items = [{ ...broken, allowed_actions: [...broken.allowed_actions, clear()] }];
  const dialog = await openEditor();
  change(dialog, "바꾸는 이유", "잘못된 값 지우기");
  fireEvent.click(await saveButton(dialog));
  await waitFor(() => expect(run).toHaveBeenCalledTimes(1));
  expect(run.mock.calls[0]![0]).toMatchObject({ action: "schedule.clear_cron", params: { expected_revision: 3 } });
  expect(run.mock.calls[0]![0].params).not.toHaveProperty("cron");
});

it("되돌리기를 막은 수집은 단추를 누를 수 없다", async () => {
  const changed = item({ current: view("0 */6 * * *", "6시간마다") });
  answers.items = [{ ...changed, allowed_actions: [...changed.allowed_actions, clear("COLLECTION_POLICY_OFF")] }];
  const dialog = await openEditor();
  expect((within(dialog).getByRole("button", { name: "기본값으로 되돌리기" }) as HTMLButtonElement).disabled).toBe(true);
});

it("직접 쓰는 cron은 다섯 칸이 차고 손을 멈춘 뒤 한 번만 묻는다", async () => {
  const dialog = await openEditor();
  change(dialog, "간격", "raw");
  vi.useFakeTimers();
  const asked = () => read.mock.calls.filter(([, path]) => path.endsWith("/preview")).length;
  await act(() => vi.advanceTimersByTimeAsync(2_000));
  const before = asked();
  for (const cron of ["0", "0 5", "0 5 *", "0 5 * *", "0 5 * * 1", "0 5 * * 1,", "0 5 * * 1,3"]) {
    change(dialog, "cron", cron);
    await act(() => vi.advanceTimersByTimeAsync(200));
  }
  expect(asked()).toBe(before);
  await act(() => vi.advanceTimersByTimeAsync(1_000));
  expect(asked()).toBe(before + 1);
});

it("다시 확인하는 동안 0.4초 뒤부터 글로 알리고 끝나면 지운다", async () => {
  const dialog = await openEditor();
  const again = () => dialog.querySelector('[data-slot="preview-again"]')!;
  expect(await within(dialog).findAllByText(/미리 45/)).not.toHaveLength(0);
  expect(again()).toHaveAttribute("role", "status");
  expect(again()).toBeEmptyDOMElement();
  vi.useFakeTimers();
  let finish = () => {};
  read.mockImplementationOnce((_signal, _path, params) => new Promise((resolve) => { finish = () => resolve({ data: preview(params!.cron!), meta: {} }); }));
  change(dialog, "시작 분", "50");
  await act(() => vi.advanceTimersByTimeAsync(390));
  expect(again()).toBeEmptyDOMElement();
  await act(() => vi.advanceTimersByTimeAsync(20));
  expect(again()).toHaveTextContent("다시 확인하고 있습니다…");
  // 앞 결과는 흐리게 남고, 글은 흐려지지 않는다.
  expect(again().closest(".opacity-60")).toBeNull();
  expect(within(dialog).getAllByText(/미리 45/)[0]!.closest(".opacity-60")).not.toBeNull();
  await act(async () => finish());
  expect(again()).toBeEmptyDOMElement();
  expect(within(dialog).getAllByText(/미리 50/)).not.toHaveLength(0);
  // 빨리 끝나면 나오지 않는다.
  change(dialog, "시작 분", "55");
  await act(() => vi.advanceTimersByTimeAsync(350));
  expect(again()).toBeEmptyDOMElement();
  await act(() => vi.advanceTimersByTimeAsync(500));
  expect(again()).toBeEmptyDOMElement();
});

it("바꾸기 창에 앱이 준 class를 더한다", async () => {
  render(<OpsCollectionsScreen {...props({ dialogClassName: "app-dialog" })} />);
  fireEvent.click((await screen.findAllByRole("button", { name: "여객선 시간표 주기 바꾸기" }))[0]!);
  expect(await screen.findByRole("dialog")).toHaveClass("app-dialog", "max-sm:h-dvh");
  cleanup();
  render(<OpsCollectionsScreen {...props({ dialogClassName: "app-dialog", view: { name: "detail", schedule: "ferry" } })} />);
  fireEvent.click(await screen.findByRole("button", { name: /추천대로 바꾸기/ }));
  expect(await screen.findByRole("dialog")).toHaveClass("app-dialog");
});

it("다음 실행을 모르면 까닭을 보이고, 까닭이 없으면 전처럼 줄표다", async () => {
  const none = { next_run_at: null } as const;
  answers.items = [item({ ...none, next_run_missing: "not_registered" }), item({ ...none, schedule: "b", label: "나", next_run_missing: "unread" }),
    item({ ...none, schedule: "c", label: "다" }), item({ ...none, schedule: "d", label: "라", enabled: false, next_run_missing: null })];
  render(<OpsCollectionsScreen {...props()} />);
  const [, ...rows] = within(await screen.findByRole("table", { name: "수집" })).getAllByRole("row");
  const shown = rows.map((row) => row.textContent!);
  expect(shown[0]).toContain("등록되지 않음");
  expect(shown[1]).toContain("읽지 못함");
  expect(shown[2]).toContain("—");
  expect(shown[3]).toContain("꺼 둠");
});

it("겹침 칸은 언제, 무엇과, 몇 개인지와 최근 실제로 함께 돈 수를 보인다", async () => {
  answers.items = [item(), item({ schedule: "air", label: "대기질", crowded_runs: 0, crowd: null, recent_together: 3 }), item({ schedule: "x", label: "모름", crowded_runs: null, crowd: null, recent_together: null })];
  render(<OpsCollectionsScreen {...props()} />);
  const [, first, second, third] = within(await screen.findByRole("table", { name: "수집" })).getAllByRole("row");
  expect(first!.textContent).toContain("하루 2번08:45, 16:45, 최대 6개함께: 유가, 단기예보 외 1개최근 3일 실제 최대 5개");
  expect(second!.textContent).toContain("없음최근 3일 실제 최대 3개");
  expect(third!.textContent).not.toContain("실제 최대");
});

it("겹침을 아직 세고 있으면 계산 중으로 적고, 다 셀 때까지 자주 다시 읽는다", async () => {
  vi.useFakeTimers();
  const asked = (path: string) => read.mock.calls.filter(([, one]) => one === path).length;
  const settle = async () => { for (let i = 0; i < 3; i += 1) await act(() => vi.advanceTimersByTimeAsync(10)); };
  const cell = () => within(screen.getByRole("table", { name: "수집" })).getAllByRole("cell").at(-2)!.textContent;
  const counting = item({ crowded_runs: null, crowd: null, overlap_pending: true, recent_together: null });
  answers.items = [counting];
  const list = render(<OpsCollectionsScreen {...props()} />);
  await settle();
  expect(cell()).toBe("계산 중");
  expect(list.container.textContent).toContain("겹침은 계산하고 있습니다.");
  expect(list.container.textContent).not.toMatch(/많이 겹치는 수집 0개|계산할 수 없습니다/);
  const before = asked("/collections");
  answers.items = [item()];
  await act(() => vi.advanceTimersByTimeAsync(5_000));
  expect(asked("/collections")).toBe(before + 1);
  expect(cell()).toContain("하루 2번");
  expect(list.container.textContent).toContain("많이 겹치는 수집 1개");
  await act(() => vi.advanceTimersByTimeAsync(30_000));
  expect(asked("/collections")).toBe(before + 1);
  // 최근 실제로 함께 돈 수만 아직 세고 있어도 비워 두지 않고 다시 읽는다.
  answers.items = [item({ recent_together: null, recent_together_pending: true })];
  await act(() => vi.advanceTimersByTimeAsync(30_000));
  expect(cell()).toContain("최근 3일 실제 계산 중");
  answers.items = [item()];
  await act(() => vi.advanceTimersByTimeAsync(5_000));
  expect(cell()).toContain("최근 3일 실제 최대 5개");
  // 계산하지 못한 때는 계산 중이라고 하지 않는다.
  answers.items = [{ ...counting, overlap_pending: false }];
  await act(() => vi.advanceTimersByTimeAsync(60_000));
  expect(cell()).toBe("—");
  expect(list.container.textContent).toContain("겹침은 지금 계산할 수 없습니다.");
  list.unmount();

  answers.detail = counting;
  const detail = render(<OpsCollectionsScreen {...props({ view: { name: "detail", schedule: "ferry" } })} />);
  await settle();
  expect(detail.container.textContent).toContain("계산 중");
  answers.detail = item();
  await act(() => vi.advanceTimersByTimeAsync(5_000));
  expect(detail.container.textContent).not.toContain("계산 중");
  const done = asked("/collections/ferry");
  await act(() => vi.advanceTimersByTimeAsync(30_000));
  expect(asked("/collections/ferry")).toBe(done);
});

const sensor = (part: Partial<OpsCollectionTargets> = {}, rest: Partial<OpsCollection> = {}): OpsCollection => {
  const varies = view("", "대상마다 다름", ["6시간~7일마다"]);
  return item({
    schedule: "video", label: "영상 채널", kind_label: "소개 자료", current: varies, default: varies, recommended: { ...varies, reason: "", decided_by_owner: false },
    matches_recommended: true, next_run_at: null, crowded_runs: null, crowd: null, often: null, recent_together: 3, last_run: null,
    edit: { editable: [], locked_reason: null, min_interval_seconds: null, max_interval_seconds: null }, allowed_actions: [],
    targets: { count: 24, due: 0, min_interval_seconds: 21600, max_interval_seconds: 604800, next_check_at: at("12:10"), ...part }, ...rest,
  });
};

it("감지기 수집은 시각 대신 간격 범위, 대상 수, 가장 빠른 다음 확인을 보이고 바꾸기 단추가 없다", async () => {
  answers.items = [item(), sensor()];
  render(<OpsCollectionsScreen {...props()} />);
  const row = within(await screen.findByRole("table", { name: "수집" })).getAllByRole("row")[2]!;
  expect(row.textContent).toBe("영상 채널소개 자료대상마다 다름6시간~7일마다, 대상 24개오늘 12:10 (가장 빠른 대상)기록 없음기록 없음계산하지 않음최근 3일 실제 최대 3개");
  expect(screen.queryByRole("button", { name: "영상 채널 주기 바꾸기" })).toBeNull();
  expect(screen.getByText("추천과 다른 수집 1개, 많이 겹치는 수집 1개, 정해진 시각이 없는 수집 1개")).toBeTruthy();
  expect(await screen.findByText("정해진 시각이 없어 시간표와 겹침 계산에 넣지 않은 수집: 영상 채널")).toBeTruthy();
});

it.each([
  ["간격이 같고 때가 된 대상이 있음", sensor({ min_interval_seconds: 86400, max_interval_seconds: 86400, due: 2 }), "1일마다확인하는 때는 대상마다 다름, 대상 24개곧 확인 (기다리는 대상 2개)"],
  ["대상 없음", sensor({ count: 0, min_interval_seconds: null, max_interval_seconds: null, next_check_at: null }), "대상 없음—"],
  ["대상을 읽지 못함", sensor({ count: null, due: null, min_interval_seconds: null, max_interval_seconds: null, next_check_at: null }), "대상을 읽지 못했습니다—"],
  ["확인 시각만 모름", sensor({ next_check_at: null }), "대상마다 다름6시간~7일마다, 대상 24개확인 시각 모름"],
  ["대상이 없는 까닭", sensor({ count: 0, min_interval_seconds: null, max_interval_seconds: null, next_check_at: null, none_reason: "인증키를 넣지 않음" }), "인증키를 넣지 않음—"],
  ["간격이 하나로 정해짐", sensor({ count: null, due: null, min_interval_seconds: null, max_interval_seconds: null, next_check_at: null, interval_seconds: 600 }), "10분마다정해진 시각 없음"],
  ["간격이 분으로 떨어지지 않음", sensor({ count: null, due: null, min_interval_seconds: null, max_interval_seconds: null, next_check_at: null, interval_seconds: 90 }), "1분 30초마다정해진 시각 없음"],
  ["간격이 정해졌고 대상을 셈", sensor({ interval_seconds: 600 }), "10분마다대상 24개오늘 12:10 (가장 빠른 대상)"],
  ["감지기를 끔", sensor({ due: 2 }, { enabled: false }), "대상마다 다름6시간~7일마다, 대상 24개꺼 둠"],
])("감지기 수집 목록: %s", async (_name, collection, text) => {
  answers.items = [collection];
  render(<OpsCollectionsScreen {...props()} />);
  const row = within(await screen.findByRole("table", { name: "수집" })).getAllByRole("row")[1]!;
  expect(row.textContent).toContain(`소개 자료${text}기록 없음`);
  // 시각이 정해진 수집이 없으면 추천과 겹침은 셀 것이 없다.
  expect(screen.getByText("정해진 시각이 없는 수집 1개")).toBeTruthy();
});

it("감지기 수집의 설명에는 추천, 바꾸기, 바꾼 기록이 없다", async () => {
  answers.detail = sensor({ due: 2 });
  render(<OpsCollectionsScreen {...props({ view: { name: "detail", schedule: "video" } })} />);
  expect(await screen.findByText("가장 빠른 다음 확인")).toBeTruthy();
  expect(screen.getByText("기다리는 대상 2개")).toBeTruthy();
  expect(screen.getByText("24개")).toBeTruthy();
  expect(screen.getByText(/하루 시간표와 겹침 계산에는 들어가지 않습니다/)).toBeTruthy();
  for (const text of ["추천", "기본값", "바꾼 기록"]) expect(screen.queryByText(text)).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
});

it("간격이 하나로 정해진 수집의 설명은 세지 않은 대상을 보이지 않는다", async () => {
  answers.detail = sensor({ count: null, due: null, min_interval_seconds: null, max_interval_seconds: null, next_check_at: null, interval_seconds: 600 });
  render(<OpsCollectionsScreen {...props({ view: { name: "detail", schedule: "video" } })} />);
  expect(await screen.findByText("10분마다")).toBeTruthy();
  expect(screen.getByText(/코드나 설정에 정해 둔 간격으로 확인합니다/)).toBeTruthy();
  for (const text of ["대상", "대상을 읽지 못했습니다"]) expect(screen.queryByText(text)).toBeNull();
});

it("대상이 없는 까닭은 설명의 대상 칸에 적는다", async () => {
  answers.detail = sensor({ count: 0, due: 0, min_interval_seconds: null, max_interval_seconds: null, next_check_at: null, interval_seconds: 600, none_reason: "설정에서 꺼 둠" });
  render(<OpsCollectionsScreen {...props({ view: { name: "detail", schedule: "video" } })} />);
  expect((await screen.findByText("설정에서 꺼 둠")).parentElement!.textContent).toBe("대상0개설정에서 꺼 둠");
  expect(screen.getByText("10분마다")).toBeTruthy();
  expect(screen.queryByText(/간격으로 확인합니다|때가 된 대상부터/)).toBeNull();
});

const load = { run_id: "old", started_at: at("04:45"), seconds: 600, cpu_seconds: 30, peak_rss_bytes: 400e6, read_bytes: 0, write_bytes: 0, db_active_seconds: 0, db_lock_seconds: 0, db_read_bytes: 0, db_wal_bytes: 0, unusual: [] };

it.each([
  ["짧은 실행", { last_run_unmeasured: "too_short" }, "너무 짧아 재지 않음"],
  ["긴 실행에 기록 없음", { last_run_unmeasured: "missed" }, "재지 못함"],
  ["아직 모름", {}, "기록 없음"],
  ["앞 실행만 잼", { last_load: load, last_run_unmeasured: "missed" }, "400MB최근 실행은 재지 못함"],
] as const)("부하 기록이 없는 까닭: %s", async (_name, part, text) => {
  answers.items = [item(part as Partial<OpsCollection>)];
  render(<OpsCollectionsScreen {...props()} />);
  const row = within(await screen.findByRole("table", { name: "수집" })).getAllByRole("row")[1]!;
  expect(within(row).getAllByRole("cell")[4]!.textContent!.replace(/\s(?=MB)/, "")).toBe(text);
});

it.each([["too_short", /너무 짧아 재지 않았습니다/], ["missed", /측정이 멈췄는지 확인/]] as const)("부하 화면도 까닭을 적는다: %s", async (why, text) => {
  answers.detail = item({ last_run_unmeasured: why });
  render(<OpsCollectionsScreen {...props({ view: { name: "load" } })} />);
  expect(await screen.findByText(text)).toBeTruthy();
});

const often = (text: string | null, runs = 20) => ({ text, runs, needed: 10 });

it("겹침 칸은 얼마나 자주인지 보이고, 기록이 모자란 수집은 세지 않는다", async () => {
  answers.items = [
    item({ often: often("사흘에 한 번쯤") }), item({ schedule: "new", label: "새 수집", often: often(null, 4) }),
    // 거의 겹치지 않으면 문구도 회차도 없다. 기록이 모자란 것과 다르다.
    item({ schedule: "rare", label: "드묾", crowded_runs: 0, crowd: null, often: often(null) }),
  ];
  render(<OpsCollectionsScreen {...props()} />);
  const [, known, unknown, rare] = within(await screen.findByRole("table", { name: "수집" })).getAllByRole("row");
  expect(known!.textContent).toContain("사흘에 한 번쯤08:45, 16:45, 최대 6개");
  expect(unknown!.textContent).toContain("기록이 모자람08:45, 16:45, 최대 6개");
  expect(rare!.textContent).toContain("없음최근 3일 실제 최대 5개");
  expect(screen.getByText("추천과 다른 수집 3개, 많이 겹치는 수집 1개")).toBeTruthy();
});

const overlapPreview = (text: string | null, runs: number, codes = ["OVERLAP"]) => (cron: string) => {
  const base = preview(cron);
  return preview(cron, {
    before: { ...base.before, crowded: [], often: often(null) }, after: { ...base.after!, crowded: ["08:10"], often: often(text, runs) },
    warnings: codes.map((code) => ({ code, message: `${code} 안내` })),
  });
};
const shownRow = (dialog: HTMLElement, name: string) => within(within(dialog).getByRole("list", { name: "바꾸기 전과 뒤" })).getByText(name).closest("li")!.textContent;

it("바꾸기 창의 겹침 제목은 얼마나 자주인지로 시작한다", async () => {
  answers.preview = overlapPreview("사흘에 한 번쯤", 20);
  const dialog = await openEditor();
  change(dialog, "시작 분", "10");
  change(dialog, "바꾸는 이유", "첫 배 전에 받기");
  await saveButton(dialog, "겹쳐도 저장");
  expect(within(dialog).getByText("사흘에 한 번쯤 다른 수집과 많이 겹칩니다")).toBeTruthy();
  expect(shownRow(dialog, "많이 겹침")).toBe("많이 겹침지금없음바꾼 뒤사흘에 한 번쯤08:10");
});

it("기록이 모자라 모르는 겹침은 경고하지 않고, 메모리 경고는 남긴다", async () => {
  answers.preview = overlapPreview(null, 4);
  let dialog = await openEditor();
  change(dialog, "시작 분", "10");
  change(dialog, "바꾸는 이유", "첫 배 전에 받기");
  await saveButton(dialog);
  expect(within(dialog).getByText("얼마나 자주 겹칠지 아직 모릅니다")).toBeTruthy();
  expect(within(dialog).queryByText(/많이 겹칩니다/)).toBeNull();
  expect(shownRow(dialog, "많이 겹침")).toBe("많이 겹침지금없음바꾼 뒤기록이 모자라 모름08:10");
  cleanup();
  answers.preview = overlapPreview(null, 4, ["OVERLAP", "MEMORY_SHORT"]);
  dialog = await openEditor();
  change(dialog, "시작 분", "10");
  change(dialog, "바꾸는 이유", "첫 배 전에 받기");
  await saveButton(dialog, "겹쳐도 저장");
  expect(within(dialog).getByText("얼마나 자주 겹칠지 아직 모릅니다")).toBeTruthy();
  expect(within(dialog).getByText("메모리가 모자랄 수 있습니다")).toBeTruthy();
});

it.each([
  // 그린 날은 한국 시간 12월 22일이다. 지금을 UTC로 받아도 한국 날짜로 견준다.
  ["2026-12-21T15:00:00Z", "crowded", null], ["2026-12-22T14:59:59Z", null, null],
  ["2026-12-21T14:59:59Z", "crowded", "많이 겹치는 날의 예로 12월 22일 하루를 보입니다."],
  ["2026-12-21T14:59:59Z", "not_today", "오늘은 돌지 않아 12월 22일 하루를 보입니다."],
  ["2026-12-21T14:59:59Z", null, "12월 22일 하루를 보입니다."],
] as const)("다른 날을 그리면 그 까닭만 적는다 (%s, %s)", async (now, reason, text) => {
  answers.preview = (cron) => preview(cron, { timeline: timeline([row({})], now), day_reason: reason });
  const dialog = await openEditor();
  change(dialog, "시작 분", "10");
  change(dialog, "바꾸는 이유", "첫 배 전에 받기");
  await saveButton(dialog);
  expect(within(dialog).queryByText(/하루를 보입니다/)?.textContent ?? null).toBe(text);
});

it("새 값이 없는 옛 응답에서는 전과 같은 말로 보인다", async () => {
  const old = item();
  expect(old).not.toHaveProperty("targets");
  answers.preview = (cron) => { const base = preview(cron); return preview(cron, { after: { ...base.after!, crowded: ["08:10"] }, warnings: [{ code: "OVERLAP", message: "겹칩니다." }] }); };
  const dialog = await openEditor();
  change(dialog, "시작 분", "10");
  change(dialog, "바꾸는 이유", "첫 배 전에 받기");
  await saveButton(dialog, "겹쳐도 저장");
  expect(within(dialog).getByText("다른 수집과 많이 겹칩니다")).toBeTruthy();
  expect(shownRow(dialog, "많이 겹치는 회차")).toBe("많이 겹치는 회차지금없음바꾼 뒤08:10");
  fireEvent.click(within(dialog).getByRole("button", { name: "취소" }));
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(screen.getByText("추천과 다른 수집 1개, 많이 겹치는 수집 2개")).toBeTruthy();
  expect(screen.queryByText(/대상마다/)).toBeNull();
});

it("동시 실행 기준을 읽지 못하면 그렇다고 알리고 경고하지 않는다", () => {
  const { container } = render(<CollectionTimeline data={{ ...timeline([row({})]), crowd_limit: null, recent_max: 5 }} />);
  expect(screen.getByText(/동시 실행 기준을 읽지 못했습니다/)).toBeTruthy();
  expect(screen.getByText(/최근 3일 실제 최대 5개/)).toBeTruthy();
  expect(container.querySelector(".bg-kt-warning, .bg-kt-warning-tint")).toBeNull();
});

it("좁은 화면에서는 수집별 시간표를 접어 두고 목록을 먼저 보인다", async () => {
  render(<OpsCollectionsScreen {...props()} />);
  const button = await screen.findByRole("button", { name: "수집별 시간표 보기 (1개)" });
  const list = document.getElementById(button.getAttribute("aria-controls")!)!;
  expect(button).toHaveClass("md:hidden");
  expect([button.getAttribute("aria-expanded"), list.classList.contains("max-md:hidden")]).toEqual(["false", true]);
  fireEvent.click(button);
  expect([button.getAttribute("aria-expanded"), list.classList.contains("max-md:hidden")]).toEqual(["true", false]);
});

it("좁은 화면의 잠금 이유는 이름과 다른 줄에 있다", async () => {
  render(<OpsCollectionsScreen {...props()} />);
  const card = within(await screen.findByRole("list", { name: "수집" })).getAllByRole("listitem")[1]!;
  const reason = within(card).getByText("소유자가 정한 주기");
  expect(reason.parentElement).toBe(card);
  expect(within(card).getByRole("link", { name: "산사태 예보" }).closest("div")!.contains(reason)).toBe(false);
});

it("설명 화면에는 수집 이름과 목록으로 돌아가는 링크가 있다", async () => {
  render(<OpsCollectionsScreen {...props({ view: { name: "detail", schedule: "ferry" } })} />);
  expect(await screen.findByRole("heading", { level: 2, name: "여객선 시간표" })).toBeTruthy();
  expect(screen.getByRole("link", { name: "수집 목록으로" }).getAttribute("href")).toBe("/l");
});

it("다시 읽다가 실패해도 보이던 목록과 상세를 지우지 않고 계속 읽는다", async () => {
  vi.useFakeTimers();
  const settle = async () => { for (let i = 0; i < 3; i += 1) await act(() => vi.advanceTimersByTimeAsync(10)); };
  const counting = item({ crowded_runs: null, crowd: null, overlap_pending: true });
  const real = read.getMockImplementation()!;
  const NOTE = "새로 읽지 못해 앞에서 읽은 내용을 보입니다.";
  for (const [view, path] of [[{ name: "list" }, "/collections"], [{ name: "detail", schedule: "ferry" }, "/collections/ferry"]] as const) {
    let down = false;
    read.mockImplementation(async (signal, asked, params) => {
      if (down && asked === path) throw new Error("끊김");
      return real(signal, asked, params);
    });
    Object.assign(answers, { items: [counting], detail: counting });
    const { container, unmount } = render(<OpsCollectionsScreen {...props({ view })} />);
    await settle();
    expect(container.textContent).toContain("계산 중");
    const button = within(container).getAllByRole("button", { name: /바꾸기/ })[0]!;
    button.focus();
    down = true;
    await act(() => vi.advanceTimersByTimeAsync(5_000));
    expect(container.textContent).toContain(NOTE);
    expect(container.textContent).toContain("계산 중");
    expect(document.activeElement).toBe(button);
    down = false;
    Object.assign(answers, { items: [item()], detail: item() });
    await act(() => vi.advanceTimersByTimeAsync(5_000));
    expect(container.textContent).not.toContain(NOTE);
    expect(container.textContent).not.toContain("계산 중");
    unmount();
  }
  // 읽는 중에 연 창은 그 읽기가 실패해도 남는다.
  Object.assign(answers, { detail: counting });
  let fail = () => {};
  let hold = false;
  read.mockImplementation((signal, asked, params) => hold && asked === "/collections/ferry"
    ? new Promise((_, reject) => { fail = () => reject(new Error("끊김")); }) : real(signal, asked, params));
  const { container } = render(<OpsCollectionsScreen {...props({ view: { name: "detail", schedule: "ferry" } })} />);
  await settle();
  hold = true;
  await act(() => vi.advanceTimersByTimeAsync(5_000));
  fireEvent.click(within(container).getAllByRole("button", { name: /바꾸기/ })[0]!);
  await act(async () => fail());
  expect(screen.getByRole("dialog")).toBeTruthy();
  read.mockImplementation(real);
});

it("저장한 뒤 상세를 다시 읽지 못하면 읽을 때까지 다시 시도한다", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const real = read.getMockImplementation()!;
  run.mockResolvedValue({ result: "accepted", effect: null });
  const { container } = render(<OpsCollectionsScreen {...props({ view: { name: "detail", schedule: "ferry" } })} />);
  fireEvent.click((await within(container).findAllByRole("button", { name: /바꾸기/ }))[0]!);
  const dialog = await screen.findByRole("dialog");
  change(dialog, "시작 분", "10");
  change(dialog, "바꾸는 이유", "시각 옮김");
  const save = await saveButton(dialog);
  let down = true;
  read.mockImplementation(async (signal, asked, params) => {
    if (down && asked === "/collections/ferry") throw new Error("끊김");
    return real(signal, asked, params);
  });
  fireEvent.click(save);
  await waitFor(() => expect(container.textContent).toContain("새로 읽지 못해"));
  expect(container.textContent).toContain("주기를 바꿨습니다.");
  down = false;
  answers.detail = item({ current: view("10 */4 * * *", "4시간마다 10분") });
  await act(() => vi.advanceTimersByTimeAsync(60_000));
  expect(container.textContent).toContain("4시간마다 10분");
  expect(container.textContent).not.toContain("새로 읽지 못해");
  // 다시 읽었으면 멈춘다.
  const done = read.mock.calls.length;
  await act(() => vi.advanceTimersByTimeAsync(120_000));
  expect(read.mock.calls.length).toBe(done);
  read.mockImplementation(real);
});

it("하루 시간표도 다시 읽다가 실패하면 앞의 내용을 남기고 1분 뒤 다시 읽는다", async () => {
  vi.useFakeTimers();
  const real = read.getMockImplementation()!;
  let down = false;
  read.mockImplementation(async (signal, asked, params) => {
    if (down && asked === "/collections/timeline") throw new Error("끊김");
    return real(signal, asked, params);
  });
  const { container } = render(<OpsCollectionsScreen {...props()} />);
  for (let i = 0; i < 3; i += 1) await act(() => vi.advanceTimersByTimeAsync(10));
  const rows = () => container.querySelectorAll("[data-slot=collection-timeline-row]").length;
  const before = rows();
  expect(before).toBeGreaterThan(0);
  down = true;
  await act(() => vi.advanceTimersByTimeAsync(60_000));
  expect(rows()).toBe(before);
  expect(container.textContent).toContain("새로 읽지 못해 앞에서 읽은 내용을 보입니다.");
  expect(container.textContent).not.toContain("시간표를 읽지 못했습니다.");
  down = false;
  await act(() => vi.advanceTimersByTimeAsync(60_000));
  expect(container.textContent).not.toContain("새로 읽지 못해");
  read.mockImplementation(real);
});

const looped = (part: Partial<NonNullable<OpsCollection["loop"]>> = {}, rest: Partial<OpsCollection> = {}) => item({
  schedule: "parking", label: "공항 주차장", current: view("", "5분마다"), recommended: { ...view("", "5분마다"), reason: "", decided_by_owner: false }, matches_recommended: true,
  next_run_at: at("11:40"), last_run: null, crowded_runs: null, crowd: null, recent_together: null, allowed_actions: [],
  edit: { editable: [], locked_reason: "코드나 설정에 정해 둔 간격", min_interval_seconds: null, max_interval_seconds: null },
  loop: { interval_seconds: 300, last: { started_at: at("11:35"), seconds: 2, result: "failure", note: "원천이 응답하지 않음" }, calls_today: 120, calls_limit: 288, ...part }, ...rest,
});

it("앱 안에서 도는 수집은 간격과 마지막 실행만 보이고 바꾸지 않는다", async () => {
  Object.assign(answers, { items: [looped()] });
  render(<OpsCollectionsScreen {...props()} />);
  const list = await screen.findByRole("list", { name: "수집" });
  expect(within(list).getByText("5분마다")).toBeTruthy();
  expect(within(list).getByText("실패")).toBeTruthy();
  expect(within(list).getByText("원천이 응답하지 않음")).toBeTruthy();
  expect(within(list).getByText("오늘 11:40")).toBeTruthy();
  expect(within(list).getByText("재지 않음")).toBeTruthy();
  expect(within(list).getByText("계산하지 않음")).toBeTruthy();
  expect(screen.queryByText(/추천/)).toBeNull();
  expect(screen.queryByRole("button", { name: /주기 바꾸기/ })).toBeNull();
});

it("앱 안에서 도는 수집의 기록을 읽지 못하면 꺼졌다고 하지 않는다", async () => {
  Object.assign(answers, { items: [looped({ last: null, calls_today: null, calls_limit: null }, { enabled: null, next_run_at: null, problem: "실행 기록을 읽지 못했습니다." })] });
  render(<OpsCollectionsScreen {...props()} />);
  const list = await screen.findByRole("list", { name: "수집" });
  expect(within(list).getAllByText("읽지 못함")).toHaveLength(2);
  expect(within(list).getByText("실행 기록을 읽지 못했습니다.")).toBeTruthy();
  expect(within(list).queryByText("꺼 둠")).toBeNull();
});

it("앱 안에서 도는 수집의 상세는 호출과 최근 실행을 보이고, 옛 응답에 기록이 없어도 열린다", async () => {
  Object.assign(answers, { detail: looped() });
  render(<OpsCollectionsScreen {...props({ view: { name: "detail", schedule: "parking" } })} />);
  expect(await screen.findByText("120번")).toBeTruthy();
  expect(screen.getByText("288번")).toBeTruthy();
  expect(screen.getByText("켜짐")).toBeTruthy();
  expect(screen.getByText("아직 돈 적이 없습니다.")).toBeTruthy();
  for (const name of ["바꾼 기록", "호출과 부하", "겹침", "평소 최대 메모리"]) expect(screen.queryByText(name)).toBeNull();
});

it("부하 화면에서는 앱 안에서 도는 수집을 고를 수 없다", async () => {
  Object.assign(answers, { items: [item(), looped()] });
  render(<OpsCollectionsScreen {...props({ view: { name: "load" } })} />);
  const select = await screen.findByLabelText("수집");
  expect(within(select).getAllByRole("option").map((one) => one.textContent)).toEqual(["여객선 시간표"]);
});

it("시간표는 앱 안에서 도는 수집을 한 줄로 보이고 함께 도는 수에 세지 않는다", () => {
  const data = timeline([row({}), row({ own: false, app: "날씨", schedule: "air", label: "대기질" })]);
  const { container, rerender } = render(<CollectionTimeline data={{ ...data, loops: [
    { schedule: "parking", label: "공항 주차장", interval_seconds: 300, enabled: true }, { schedule: "off", label: "혼잡도", interval_seconds: 600, enabled: false }] }} />);
  expect([...container.querySelectorAll("li")].map((one) => one.textContent)).toEqual([expect.stringContaining("여객선"), "공항 주차장5분마다", "혼잡도꺼 둠 (10분마다)", expect.stringContaining("대기질")]);
  expect(screen.getByText(/함께 도는 수집 수, 최대 2개/)).toBeTruthy();
  rerender(<CollectionTimeline data={data} />);
  expect(container.querySelectorAll("li")).toHaveLength(2);
});

it("새 실행이 있는데 도는 것으로 남은 지난 실행은 중단됨으로 보인다", async () => {
  Object.assign(answers, { detail: looped(), extra: { loop_runs: [
    { started_at: at("11:35"), seconds: null, result: "running", note: null }, { started_at: at("11:30"), seconds: null, result: "running", note: null }, { started_at: at("11:25"), seconds: 2, result: "success", note: null }] } });
  render(<OpsCollectionsScreen {...props({ view: { name: "detail", schedule: "parking" } })} />);
  const rows = within(await screen.findByRole("table", { name: "최근 실행" })).getAllByRole("row").slice(1).map((one) => one.textContent);
  expect(rows[0]).toContain("진행 중");
  expect(rows[1]).toContain("중단됨");
  expect(rows[1]).toContain("도는 중에 앱이 꺼졌을 수 있습니다.");
  expect(rows[2]).toContain("성공");
});

const counting = (overlap: "pending" | "failed") => (cron: string) => preview(cron, { overlap, timeline: null, timeline_before: null });
const askedPreviews = () => read.mock.calls.filter(([, path]) => path.endsWith("/preview")).length;

it.each([["pending", "겹침은 아직 계산하고 있습니다", "계산 중", "겹침 계산 전", "아직 계산하기 전입니다"], ["failed", "겹침을 계산하지 못했습니다", "세지 못함", "겹침 계산 실패", "계산하지 못했습니다"]] as const)(
  "겹침을 모르는 채(%s)로도 저장하고, 모른다고 적어 보낸다", async (state, title, cell, note, saved) => {
    answers.preview = counting(state);
    run.mockImplementation(async (request: { params: Record<string, unknown> }) => ({ result: "accepted", effect: { applied: true, overlap: request.params.overlap } }));
    const dialog = await openEditor();
    change(dialog, "시작 분", "10");
    change(dialog, "바꾸는 이유", "첫 배 전에 받기");
    const save = await saveButton(dialog);
    expect(within(dialog).getByText(title)).toBeTruthy();
    expect(shownRow(dialog, "많이 겹침")).toBe(`많이 겹침지금${cell}바꾼 뒤${cell}`);
    expect(document.getElementById(save.getAttribute("aria-describedby")!)!.textContent).toContain(note);
    fireEvent.click(save);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(run.mock.calls[0]![0].params).toEqual({ cron: "10 */4 * * *", expected_revision: 3, expected_cron: "45 */4 * * *", overlap: state });
    expect(screen.getByText(new RegExp(saved))).toBeTruthy();
  });

it.each(["pending", "done"] as const)("기본값으로 되돌릴 때도 겹침을 모를 때만 적어 보낸다 (%s)", async (state) => {
  run.mockResolvedValue({ result: "accepted", effect: { applied: true } });
  answers.preview = state === "done" ? (cron) => preview(cron, { overlap: state }) : counting(state);
  answers.items = [item({ allowed_actions: [...item().allowed_actions, clear()] })];
  const dialog = await openEditor();
  change(dialog, "바꾸는 이유", "기본값으로 돌리기");
  fireEvent.click(await saveButton(dialog));
  await waitFor(() => expect(run).toHaveBeenCalledTimes(1));
  expect(run.mock.calls[0]![0].action).toBe("schedule.clear_cron");
  expect(run.mock.calls[0]![0].params).toEqual({ expected_revision: 3, expected_cron: "45 */4 * * *", ...(state === "done" ? {} : { overlap: state }) });
});

it("겹침을 다 셀 때까지 다시 묻고, 잠시 읽지 못해도 보이던 값과 저장을 남긴다", async () => {
  answers.preview = counting("pending");
  const dialog = await openEditor();
  change(dialog, "시작 분", "10");
  change(dialog, "바꾸는 이유", "첫 배 전에 받기");
  await saveButton(dialog);
  read.mockImplementationOnce(async () => { throw new Error("offline"); });
  expect(await within(dialog).findByText("잠시 읽지 못했습니다. 이어서 다시 확인합니다.", {}, { timeout: 3000 })).toBeTruthy();
  expect(within(dialog).getByText("겹침은 아직 계산하고 있습니다")).toBeTruthy();
  expect((within(dialog).getByRole("button", { name: "저장" }) as HTMLButtonElement).disabled).toBe(false);
  answers.preview = (cron) => preview(cron, { overlap: "done" });
  expect(await within(dialog).findByText("다른 수집과 많이 겹치지 않습니다", {}, { timeout: 3000 })).toBeTruthy();
  expect(within(dialog).queryByText(/기록에/)).toBeNull();
  const asked = askedPreviews();
  await new Promise((resolve) => setTimeout(resolve, 1300));
  expect(askedPreviews()).toBe(asked);
}, 10_000);

it("답을 받고 0.3초 뒤에 다시 묻되, 답이 늦거나 실패하면 몰아서 묻지 않는다", async () => {
  answers.preview = counting("pending");
  const real = read.getMockImplementation()!;
  let mode: "slow" | "down" = "slow";
  read.mockImplementation(async (signal, path, params) => {
    if (path.endsWith("/preview")) {
      if (mode === "down") throw new Error("offline");
      await new Promise((resolve) => setTimeout(resolve, 700));
    }
    return real(signal, path, params);
  });
  const dialog = await openEditor();
  vi.useFakeTimers();
  const during = async (ms: number) => { const before = askedPreviews(); for (let i = 0; i < ms / 50; i += 1) await act(() => vi.advanceTimersByTimeAsync(50)); return askedPreviews() - before; };
  change(dialog, "시작 분", "10");
  await during(1_000);
  // 서버가 0.7초 기다렸다가 답하면 1초에 한 번쯤이다.
  const slow = await during(10_000);
  expect(slow).toBeGreaterThanOrEqual(9);
  expect(slow).toBeLessThanOrEqual(10);
  mode = "down";
  await during(2_000);
  expect(within(dialog).getByText("잠시 읽지 못했습니다. 이어서 다시 확인합니다.")).toBeTruthy();
  expect(await during(10_000)).toBeLessThanOrEqual(10);
  mode = "slow";
  answers.preview = (cron) => preview(cron, { overlap: "done" });
  await during(3_000);
  expect(await during(5_000)).toBe(0);
  read.mockImplementation(real);
});

it("앞 요청이 끝나고 0.3초가 지난 뒤에만 다시 묻는다", async () => {
  answers.preview = counting("pending");
  const real = read.getMockImplementation()!;
  const visibility = vi.spyOn(document, "visibilityState", "get").mockReturnValue("visible");
  const look = async (state: DocumentVisibilityState) => { visibility.mockReturnValue(state); await act(async () => { document.dispatchEvent(new Event("visibilitychange")); }); };
  let open = 0, most = 0, down = false, ended = 0;
  const rests: number[] = [];
  const dialog = await openEditor();
  vi.useFakeTimers();
  read.mockImplementation(async (signal, path, params) => {
    if (!path.endsWith("/preview")) return real(signal, path, params);
    if (ended) rests.push(Date.now() - ended);
    most = Math.max(most, open += 1);
    try {
      await new Promise((resolve) => setTimeout(resolve, 2_000));
      if (down) throw new Error("offline");
      return await real(signal, path, params);
    } finally { open -= 1; ended = Date.now(); }
  });
  const during = async (ms: number) => { for (let i = 0; i < ms / 50; i += 1) await act(() => vi.advanceTimersByTimeAsync(50)); };
  try {
    change(dialog, "시작 분", "10");
    await during(10_000);
    expect(rests.length).toBeGreaterThanOrEqual(3);
    // 요청이 떠 있는 동안과 쉬는 동안에 탭을 여러 번 숨겼다 다시 본다.
    for (let turn = 0; turn < 12; turn += 1) { await look("hidden"); await during(250); await look("visible"); await during(450); }
    // 숨긴 동안에 답이 오면 다시 볼 때까지 묻지 않는다.
    await look("hidden");
    await during(3_000);
    const asked = rests.length;
    await during(5_000);
    expect(rests.length).toBe(asked);
    await look("visible");
    await during(3_000);
    expect(rests.length).toBeGreaterThan(asked);
    // 실패한 뒤에는 더 쉬고, 답이 돌아와도 몰아서 묻지 않는다.
    down = true;
    await during(9_000);
    down = false;
    await look("hidden"); await look("visible");
    await during(9_000);
    expect(most).toBe(1);
    expect(Math.min(...rests)).toBeGreaterThanOrEqual(300);
  } finally {
    read.mockImplementation(real);
    visibility.mockRestore();
  }
});

it("계산하지 못하면 멈추고, 다시 확인을 누르면 다시 묻는다", async () => {
  answers.preview = counting("failed");
  const dialog = await openEditor();
  change(dialog, "시작 분", "10");
  await within(dialog).findByText("겹침을 계산하지 못했습니다");
  const asked = askedPreviews();
  await new Promise((resolve) => setTimeout(resolve, 1300));
  expect(askedPreviews()).toBe(asked);
  answers.preview = counting("pending");
  fireEvent.click(within(dialog).getByRole("button", { name: "다시 확인" }));
  expect(await within(dialog).findByText("겹침은 아직 계산하고 있습니다")).toBeTruthy();
});

it.each([
  ["함께 도는 수의 기준을 모르면", { timeline: { ...timeline([row({})]), crowd_limit: null } }], ["넣지 못한 일정이 있으면", { timeline: { ...timeline([row({})]), missing: ["대기질"] } }],
  ["다른 수집이 늦어지면", { warnings: [{ code: "DELAYS_OTHERS", message: "늦어집니다." }] }],
])("%s 겹치지 않는다고 하지 않는다", async (_name, part) => {
  answers.preview = (cron) => preview(cron, part as Partial<OpsCollectionPreview>);
  const dialog = await openEditor();
  change(dialog, "시작 분", "10");
  change(dialog, "바꾸는 이유", "첫 배 전에 받기");
  await saveButton(dialog);
  expect(within(dialog).queryByText("다른 수집과 많이 겹치지 않습니다")).toBeNull();
});

it("겹침을 모르는 채 바꾼 기록에는 그렇다고 적는다", async () => {
  const one = { at: at("11:00"), actor: "관리자", before: "가", after: "나", applied: true, reason: "이유" };
  answers.extra = { changes: [{ ...one, overlap: "pending" }, { ...one, at: at("10:00"), overlap: "failed" }, { ...one, at: at("09:00"), overlap: null }] };
  render(<OpsCollectionsScreen {...props({ view: { name: "detail", schedule: "ferry" } })} />);
  const rows = within(await screen.findByRole("table", { name: "바꾼 기록" })).getAllByRole("row").slice(1).map((one) => within(one).getAllByRole("cell")[3]!.textContent);
  expect(rows).toEqual(["나겹침 계산 전", "나겹침 계산 실패", "나"]);
});

it("동시 실행 제한만 읽지 못한 실패는 시간표와 메모리 경고를 보이고 겹침 자리만 비운다", async () => {
  answers.preview = (cron) => preview(cron, { overlap: "failed", timeline: { ...timeline([row({})]), crowd_limit: null }, warnings: [{ code: "MEMORY_SHORT", message: "모자랍니다." }] });
  const dialog = await openEditor();
  change(dialog, "시작 분", "10");
  expect(await within(dialog).findByText("모자랍니다.")).toBeTruthy();
  expect(shownRow(dialog, "많이 겹침")).toBe("많이 겹침지금세지 못함바꾼 뒤세지 못함");
  expect(dialog.querySelector("[data-slot=collection-timeline-row]")).not.toBeNull();
});

it("막힌 주기는 겹침을 없다고 적지 않는다", async () => {
  answers.preview = (cron) => preview(cron, { overlap: "done", timeline: null, blockers: [{ code: "INTERVAL_OUT_OF_RANGE", message: "너무 짧습니다." }] });
  const dialog = await openEditor();
  change(dialog, "시작 분", "10");
  await within(dialog).findByText("저장할 수 없습니다");
  expect(within(dialog).queryByText(/많이 겹/)).toBeNull();
  expect(within(dialog).queryByText("없음")).toBeNull();
});

it("추천의 겹침을 세는 동안 상세를 다시 읽고, 다 세면 숫자를 보인다", async () => {
  vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
  answers.extra = { recommended_pending: true, recommended_crowded_runs: null };
  render(<OpsCollectionsScreen {...props({ view: { name: "detail", schedule: "ferry" } })} />);
  expect(await screen.findByText("겹침은 계산 중")).toBeTruthy();
  answers.extra = { recommended_pending: false, recommended_crowded_runs: 0 };
  await act(() => vi.advanceTimersByTimeAsync(5000));
  expect(await screen.findByText("많이 겹치는 회차 하루 2번 → 0번")).toBeTruthy();
});

it("아직 읽는 중인 최근 실행을 기록 없음으로 적지 않는다", async () => {
  const empty = { last_run: null, last_load: null, last_run_unmeasured: null, next_run_at: null };
  answers.items = [item({ ...empty, overlap_pending: true, crowded_runs: null, crowd: null })];
  render(<OpsCollectionsScreen {...props()} />);
  const table = await screen.findByRole("table", { name: "수집" });
  expect(within(table).getAllByText("읽는 중")).toHaveLength(3);
  expect(within(table).queryByText("기록 없음")).toBeNull();
});

it("창 하나의 미리 보기는 같은 창 번호를, 다시 연 창은 새 번호를 보낸다. https가 아니어도 만든다", async () => {
  vi.stubGlobal("crypto", { getRandomValues: (bytes: Uint8Array) => { for (let index = 0; index < bytes.length; index++) bytes[index] = Math.floor(Math.random() * 256); return bytes; } });
  try {
    const windows = () => read.mock.calls.filter(([, path]) => path.endsWith("/preview")).map(([, , params]) => params!.window!);
    const first = await openEditor();
    await waitFor(() => expect(windows()).toHaveLength(1));
    change(first, "시작 분", "10");
    await waitFor(() => expect(windows()).toHaveLength(2));
    fireEvent.click(within(first).getByRole("button", { name: "취소" }));
    fireEvent.click((await screen.findAllByRole("button", { name: "여객선 시간표 주기 바꾸기" }))[0]!);
    await waitFor(() => expect(windows()).toHaveLength(3));
    const [one, two, three] = windows();
    expect(one).toMatch(/^[A-Za-z0-9-]{1,36}$/);
    expect(two).toBe(one);
    expect(three).not.toBe(one);
  } finally { vi.unstubAllGlobals(); }
});
