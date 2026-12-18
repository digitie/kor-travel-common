// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test } from "@playwright/test";

const sample = (text: string, name: string) => {
  const line = text.split(String.fromCharCode(10)).find((candidate) => candidate.startsWith(`${name} `));
  return line === undefined ? Number.NaN : Number(line.slice(name.length + 1));
};
const counter = (text: string, issue: string) => sample(text, `smoke_ui_admin_roles_issues_total{issue="${issue}"}`);

test("역할 형식 오류 보고 — 서버 처리기가 Origin·세션을 지키고 지표에 센다", async ({ request, baseURL }) => {
  const headers = { origin: baseURL!, cookie: "smoke_session=api-session", "content-type": "text/plain;charset=UTF-8" };
  const scrape = async () => await (await request.get("/api/roles-issues/metrics")).text();
  const before = await scrape();
  expect(counter(before, "missing")).toBe(0);
  expect(counter(before, "too-many")).toBe(0);
  // 다른 사이트의 Origin·Origin 없음은 403, 세션 쿠키가 없으면 401 — 어느 쪽도 세지 않는다.
  expect((await request.post("/api/roles-issues", { headers: { ...headers, origin: "https://evil.example" }, data: '{"issues":["missing"]}' })).status()).toBe(403);
  expect((await request.post("/api/roles-issues", { headers: { cookie: headers.cookie }, data: '{"issues":["missing"]}' })).status()).toBe(403);
  expect((await request.post("/api/roles-issues", { headers: { origin: baseURL! }, data: '{"issues":["missing"]}' })).status()).toBe(401);
  expect(counter(await scrape(), "missing")).toBe(0);
  expect((await request.post("/api/roles-issues", { headers, data: '{"issues":["missing","future-kind"]}' })).status()).toBe(204);
  expect((await request.post("/api/roles-issues", { headers, data: '{"issues":["Bad"]}' })).status()).toBe(400);
  const after = await scrape();
  expect(counter(after, "missing")).toBe(1);
  expect(sample(after, "smoke_ui_admin_roles_issue_reports_dropped_total")).toBe(1);
});

test("역할 형식 오류 보고 — 브라우저 보고기가 beacon으로 보내 같은 origin 지표에 센다", async ({ page, context, baseURL }) => {
  await context.addCookies([{ name: "smoke_session", value: "browser-session", url: baseURL! }]);
  await page.goto("/admin-roles-issues-contracts");
  const scrape = async () => await (await page.request.get("/api/roles-issues/metrics")).text();
  const before = counter(await scrape(), "unknown-role");
  await page.getByRole("button", { name: "알 수 없는 역할 보고" }).click();
  expect(before).toBe(0);
  await expect.poll(async () => counter(await scrape(), "unknown-role")).toBe(1);
  // 같은 문서에서 다시 눌러도 늘지 않는다.
  await page.getByRole("button", { name: "알 수 없는 역할 보고" }).click();
  await page.waitForTimeout(300);
  expect(counter(await scrape(), "unknown-role")).toBe(before + 1);
});
