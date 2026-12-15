// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-weather@e88ec2b3a8c6af4dd3398814941268229d19d0ef packages/kor-travel-weather-admin/frontend/e2e/address-refresh.spec.ts (GPL-3.0-or-later)
// Derived-From: address-refresh.spec.ts, address-refresh-native-retry.spec.ts
// Modified: 2026-12-15 — 로그인·격리 서버 준비를 앱에 두고 상태 순서와 동일 예약 검사를 공유한다.
import { expect, test, type Browser, type Page } from "@playwright/test";

export { createAddressRefreshDelayHandler } from "./address-refresh-delay.js";

interface AddressRefreshFixture {
  base: string;
  login: (page: Page) => Promise<void>;
  resetQueue?: (page: Page) => Promise<void>;
}

const viewports = [{ width: 1365, height: 900 }, { width: 390, height: 844 }];
const proxy = "http://127.0.0.1:24602";

/** 명시적으로 켠 로컬 시험에서도 Playwright가 실제 사용할 주소를 다시 대조한다. */
export function isAddressRefreshLoopback(base: string) {
  const url = new URL(base);
  return ["http:", "https:"].includes(url.protocol) && !url.username && !url.password &&
    ["localhost", "127.0.0.1"].includes(url.hostname);
}

function checkPage(page: Page, origin: string) {
  const current = new URL(page.url());
  expect(isAddressRefreshLoopback(current.href) && current.origin === origin,
    "주소 갱신 화면이 지정한 로컬 출처를 벗어났습니다.").toBe(true);
}

async function guardFixture(page: Page, base: string, baseURL: string | undefined) {
  expect(isAddressRefreshLoopback(base)).toBe(true);
  const origin = new URL(base).origin;
  expect(baseURL && isAddressRefreshLoopback(baseURL) && new URL(baseURL).origin === origin).toBe(true);
  const endpoint = origin + "/api/address-refresh";
  const context = page.context();
  // 로그인 전에 설치한다. 앱별 모의 응답은 page.route에서 이 검사보다 먼저 처리한다.
  await context.routeWebSocket(url => !["127.0.0.1", "localhost"].includes(url.hostname),
    socket => socket.close());
  await context.route("**/*", async route => {
    const request = route.request();
    const url = new URL(request.url());
    const post = request.method() === "POST";
    if (!isAddressRefreshLoopback(url.href) ||
        ((request.isNavigationRequest() || post) && url.origin !== origin) ||
        (post && url.pathname.endsWith("/api/address-refresh") && url.href !== endpoint)) {
      return route.abort("blockedbyclient");
    }
    // 네이티브 리다이렉트는 route를 다시 거치지 않을 수 있다. 외부 Location을 따라가지 않는다.
    const response = await route.fetch({ maxRedirects: 0 });
    const location = response.headers().location;
    if (location && response.status() >= 300 && response.status() < 400) {
      const target = new URL(location, url);
      if (post || !isAddressRefreshLoopback(target.href) || target.origin !== origin) {
        return route.abort("blockedbyclient");
      }
    }
    return route.fulfill({ response });
  });
}

const fixture = {
  total: 1, due: 1, failed: 1, configured: true, auto_enabled: true,
  in_progress: false, manual_cycle: false, refresh_months: 6,
  last_resolved_at: "2026-01-31T00:00:00+00:00",
  items: [{
    target_key: "fixture", name: "실패 시험 위치", status: "error", stale: true,
    provider: "fixture", address: { full: "마지막 정상 주소" },
    resolved_at: "2026-01-31T00:00:00+00:00", next_refresh_at: "2026-07-31T00:00:00+00:00",
    error_code: "kakao_failed",
  }],
};

/** 상태 응답 모의와 로컬 BFF를 통한 예약 검사를 등록한다. 지연 재시도는 별도 명세에서만 실행한다. */
export function registerAddressRefreshTests(
  { base, login: signIn, resetQueue }: AddressRefreshFixture,
  // 호출 위치가 소비자 명세 안에 있어야 파일명으로 지정한 시험도 발견된다.
  register: (title: string, run: (args: { page: Page; browser: Browser }) => Promise<void>) => void,
) {
  const origin = new URL(base).origin;
  const endpoint = origin + "/api/address-refresh";
  test.use({ serviceWorkers: "block" });
  test.beforeEach(async ({ page, baseURL }) => guardFixture(page, base, baseURL));
  test.afterEach(async ({ context }) => {
    // 정적 파일 요청이 진행 중이면 응답을 반환한 뒤 컨텍스트를 닫는다.
    await context.unrouteAll({ behavior: "wait" });
  });
  async function login(page: Page) {
    await signIn(page);
    checkPage(page, origin);
  }

  for (const viewport of viewports) {
    test.describe("주소 갱신 " + viewport.width + "px", () => {
      test.use({ viewport });
      register("실제 로그인·상태 API·파생 주소를 표시하고 화면 전체가 넘치지 않는다", async ({ page }) => {
        await login(page);
        const panel = page.getByRole("region", { name: "주소 갱신", exact: true });
        await expect(panel.getByText("서울특별시 중구 세종대로 110", { exact: true })).toBeVisible();
        await expect(panel.getByRole("button", { name: "전체 주소 수동 갱신" })).toBeEnabled();
        expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1)).toBe(true);
        const results = panel.getByRole("region", { name: "최근 주소 확인 결과", exact: true });
        await results.focus();
        await expect(results).toBeFocused();
        if (viewport.width < 640) {
          await results.press("ArrowRight");
          await expect.poll(() => results.evaluate(element => element.scrollLeft)).toBeGreaterThan(0);
        }
        await page.screenshot({ path: "test-results/address-refresh-" + viewport.width + ".png", fullPage: true });
      });
      register("fixture 기존 실패·취소·완료 실행을 새 예약으로 표시하지 않는다", async ({ page }) => {
        let status = "FAILURE";
        await page.route(endpoint, route => route.fulfill({
          status: route.request().method() === "POST" ? 202 : 200,
          json: route.request().method() === "POST"
            ? { runId: "03147536-8f5c-41ec-a725-be2ca3b024f3", status, replayed: true }
            : fixture,
        }));
        await login(page);
        const panel = page.getByRole("region", { name: "주소 갱신", exact: true });
        const launch = panel.getByRole("button", { name: "전체 주소 수동 갱신", exact: true });
        await launch.click();
        await expect(panel.getByRole("alert")).toContainText("기존 요청의 실행이 실패했습니다.");
        await expect(launch).toBeEnabled();
        status = "CANCELED";
        await launch.click();
        await expect(panel.getByRole("alert")).toContainText("기존 요청의 실행이 취소됐습니다.");
        status = "SUCCESS";
        await launch.click();
        await expect(panel.getByRole("status").filter({ hasText: "이 요청의 실행이 정상 완료되었습니다." })).toBeVisible();
        await expect(panel.getByRole("alert")).toHaveCount(0);
        await expect(panel.getByText(/^실행을 예약했습니다/)).toHaveCount(0);
        await expect(panel.getByRole("link", { name: "실행 기록 보기 ↗" })).toBeVisible();
      });
      register("늦은 상태 조회 성공이 수동 실행 실패를 지우지 않는다", async ({ page }) => {
        let gets = 0;
        let entered!: () => void;
        let release!: () => void;
        const started = new Promise<void>(resolve => { entered = resolve; });
        const gate = new Promise<void>(resolve => { release = resolve; });
        await page.route(endpoint, async route => {
          if (route.request().method() === "POST") {
            await route.fulfill({ status: 202, json: {
              runId: "03147536-8f5c-41ec-a725-be2ca3b024f3", status: "FAILURE", replayed: true,
            } });
            return;
          }
          gets += 1;
          if (gets > 1) { entered(); await gate; }
          await route.fulfill({ json: { ...fixture, total: gets > 1 ? 2 : 1 } });
        });
        await login(page);
        const panel = page.getByRole("region", { name: "주소 갱신", exact: true });
        const launch = panel.getByRole("button", { name: "전체 주소 수동 갱신", exact: true });
        await expect(launch).toBeEnabled();
        await panel.getByRole("button", { name: "상태 새로고침", exact: true }).click();
        try {
          await started;
          await launch.click();
          await expect(panel.getByRole("alert")).toContainText("기존 요청의 실행이 실패했습니다.");
        } finally {
          release();
        }
        await expect(panel.getByText(/전체 2개/)).toBeVisible();
        await expect(panel.getByRole("alert")).toContainText("기존 요청의 실행이 실패했습니다.");
      });
      register("fixture 실패 주소를 최신으로 표시하지 않고 마지막 정상 값을 보존한다", async ({ page }) => {
        await page.route(endpoint, route => route.fulfill({ json: fixture }));
        await login(page);
        const panel = page.getByRole("region", { name: "주소 갱신", exact: true });
        await expect(panel.getByText("마지막 정상 주소", { exact: true })).toBeVisible();
        await expect(panel.getByText(/재확인 필요/)).toBeVisible();
        await expect(panel.getByText(/kakao_failed/)).toBeVisible();
      });
      register("fixture 키 미설정과 빈 목록에서는 실행을 차단한다", async ({ page }) => {
        await page.route(endpoint, route => route.fulfill({
          json: { ...fixture, total: 0, due: 0, failed: 0, configured: false, items: [] },
        }));
        await login(page);
        await expect(page.getByRole("button", { name: "전체 주소 수동 갱신" })).toBeDisabled();
        await expect(page.getByText("VWorld 또는 Kakao 서버 키를 설정해야 실행할 수 있습니다.")).toBeVisible();
      });
      register("fixture 조회 실패 후 상태 새로고침으로 실제 API에 복구한다", async ({ page }) => {
        await page.route(endpoint, route => route.fulfill({ status: 503, json: {} }));
        await login(page);
        await expect(page.getByRole("alert").filter({ hasText: "주소 갱신 상태를 읽지 못했습니다." })).toBeVisible();
        await page.unroute(endpoint);
        await page.getByRole("button", { name: "상태 새로고침", exact: true }).click();
        await expect(page.getByText("서울특별시 중구 세종대로 110", { exact: true })).toBeVisible();
      });
    });
  }

  register("격리 Dagster 예약·같은 요청 재조회·중복 실행 차단·CSRF를 확인한다", async ({ page, browser }) => {
    await resetQueue?.(page);
    const unauth = await browser.newContext();
    try {
      const denied = await unauth.request.get(endpoint, { maxRedirects: 0 });
      expect([401, 307]).toContain(denied.status());
    } finally {
      await unauth.close();
    }
    await login(page);
    const badOrigin = await page.request.post(endpoint, {
      maxRedirects: 0, headers: { origin: "https://elsewhere.invalid" },
      data: { requestId: "03147536-8f5c-41ec-a725-be2ca3b024f3" },
    });
    expect(badOrigin.status()).toBe(403);
    // 클릭 시점의 실제 문서와 브라우저가 보내는 POST를 모두 고정한다.
    await page.route("**/*", route => {
      const req = route.request();
      if (req.method() !== "POST") return route.fallback();
      if (req.url() !== endpoint || new URL(page.url()).origin !== origin) return route.abort("blockedbyclient");
      return route.fallback();
    });
    checkPage(page, origin);
    const [result] = await Promise.all([
      page.waitForResponse(response => response.url() === endpoint && response.request().method() === "POST"),
      page.getByRole("button", { name: "전체 주소 수동 갱신" }).click(),
    ]);
    expect(result.status()).toBe(202);
    const run = await result.json();
    expect(run.status).toBe("QUEUED");
    const requestId = result.request().postDataJSON().requestId;
    await expect(page.getByText(/Daemon이 중지되어 있으면 대기합니다/)).toBeVisible();
    await expect(page.getByRole("link", { name: "실행 기록 보기 ↗" })).toHaveAttribute("href", new RegExp(run.runId));
    const replay = await page.request.post(endpoint, { maxRedirects: 0, headers: { origin }, data: { requestId } });
    expect(replay.status()).toBe(202);
    expect(await replay.json()).toEqual({ runId: run.runId, status: "QUEUED", replayed: true });
    const duplicate = await page.request.post(endpoint, {
      maxRedirects: 0, headers: { origin }, data: { requestId: crypto.randomUUID() },
    });
    expect(duplicate.status()).toBe(409);
  });

  for (const timezoneId of ["UTC", "America/Los_Angeles"]) {
    for (const viewport of viewports) {
      test.describe("주소 갱신 KST " + timezoneId + " " + viewport.width + "px", () => {
        test.use({ timezoneId, viewport });
        register("브라우저 시간대와 무관하게 확인·다음 갱신일을 한국 시각으로 표시한다", async ({ page }) => {
          await page.route(endpoint, route => route.fulfill({
            json: {
              ...fixture, last_resolved_at: "2026-01-31T18:30:00Z",
              items: [{ ...fixture.items[0], resolved_at: "2026-01-31T18:30:00Z",
                next_refresh_at: "2026-07-31T18:30:00Z" }],
            },
          }));
          await login(page);
          const panel = page.getByRole("region", { name: "주소 갱신", exact: true });
          await expect(panel.getByText(/^최근 정상 확인:/)).toContainText("2026. 2. 1. 오전 3:30:00");
          const row = panel.getByRole("row").filter({ hasText: "실패 시험 위치" });
          await expect(row.getByRole("cell").last()).toContainText("2026. 2. 1. 오전 3:30:00");
          await expect(row.getByRole("cell").last()).toContainText("2026. 8. 1. 오전 3:30:00");
        });
      });
    }
  }
}

/** 지연된 첫 예약과 즉시 재시도, 대문자 ID 재조회가 같은 실행 하나를 가리켜야 한다. */
export async function expectAddressRefreshNativeRetry(
  page: Page, baseURL: string | undefined,
  { base, login, resetQueue, previousQuery, location }: AddressRefreshFixture & {
    previousQuery: string;
    location: string;
  },
) {
  await guardFixture(page, base, baseURL);
  const origin = new URL(base).origin;
  const endpoint = origin + "/api/address-refresh";
  await login(page);
  checkPage(page, origin);
  const requestId = crypto.randomUUID();
  await resetQueue?.(page);
  expect((await page.request.post(proxy + "/arm", { maxRedirects: 0, data: { requestId } })).ok()).toBe(true);
  const first = await page.request.post(endpoint, {
    maxRedirects: 0, headers: { origin }, data: { requestId },
  });
  expect(first.status()).toBe(502);
  const state = async () => {
    const response = await page.request.get(proxy + "/state", { maxRedirects: 0 });
    expect(response.ok()).toBe(true);
    return response.json();
  };
  // 단순 502나 이미 종료된 요청을 지연 중 재시도로 인정하지 않는다.
  expect(await state()).toEqual({ armed: false, pending: true, completed: 0, requestId, runId: "" });
  checkPage(page, origin);
  const retry = await page.request.post(endpoint, {
    maxRedirects: 0, headers: { origin }, data: { requestId },
  });
  expect(retry.status()).toBe(202);
  const run = await retry.json();
  expect(run.status).toBe("QUEUED");
  expect(run.runId).toBeTruthy();
  await expect.poll(state).toEqual({ armed: false, pending: false, completed: 1, requestId, runId: run.runId });
  const query = previousQuery.replace("limit: 1", "limit: 2");
  expect(query).not.toBe(previousQuery);
  async function expectSingleRun() {
    const actual = await page.request.post("http://127.0.0.1:24102/graphql", {
      maxRedirects: 0, data: { query, variables: { requestId, location } },
    });
    expect(actual.ok()).toBe(true);
    const result = await actual.json();
    expect(result.errors).toBeUndefined();
    expect(result.data.runsOrError.results).toEqual([{ runId: run.runId, status: "QUEUED" }]);
  }
  await expectSingleRun();
  checkPage(page, origin);
  const replay = await page.request.post(endpoint, {
    maxRedirects: 0, headers: { origin }, data: { requestId: requestId.toUpperCase() },
  });
  expect(replay.status()).toBe(202);
  expect(await replay.json()).toEqual({ runId: run.runId, status: "QUEUED", replayed: true });
  await expectSingleRun();
}
