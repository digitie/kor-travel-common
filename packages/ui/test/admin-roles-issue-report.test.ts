// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { parseAdminRoles, reportAdminRolesIssue, type AdminRolesIssueEvent } from "../src/admin-identity.js";
import { createAdminRolesIssueReporter } from "../src/admin-roles-issue-report.js";

const STATE_KEY = Symbol.for("@kor-travel/ui/admin-roles-issue-report");
const event = (...issues: string[]): AdminRolesIssueEvent => ({ status: "malformed", issues: issues as never, dropped: 1 });

let beacon: ReturnType<typeof vi.fn>;
let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  delete (globalThis as Record<symbol, unknown>)[STATE_KEY];
  beacon = vi.fn(() => true);
  fetchMock = vi.fn(() => Promise.resolve(new Response(null, { status: 204 })));
  Object.defineProperty(navigator, "sendBeacon", { value: beacon, configurable: true, writable: true });
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

async function blobText(blob: Blob): Promise<string> {
  return await new Promise((resolve) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.readAsText(blob);
  });
}

describe("createAdminRolesIssueReporter", () => {
  it("같은 origin 경로는 beacon으로 application/json 본문을 보낸다", async () => {
    createAdminRolesIssueReporter({ endpoint: "/api/metrics/admin-roles-issues" })(event("unknown-role", "missing", "unknown-role"));
    expect(beacon).toHaveBeenCalledTimes(1);
    const [url, blob] = beacon.mock.calls[0] as [string, Blob];
    expect(url).toBe(`${window.location.origin}/api/metrics/admin-roles-issues`);
    expect(blob.type).toBe("application/json");
    expect(JSON.parse(await blobText(blob))).toEqual({ issues: ["missing", "unknown-role"] });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("다른 origin은 text/plain 본문으로 보낸다(CORS 사전 요청 없음)", async () => {
    createAdminRolesIssueReporter({ endpoint: "https://api.example.test/auth/me/roles-issues" })(event("missing"));
    const [url, blob] = beacon.mock.calls[0] as [string, Blob];
    expect(url).toBe("https://api.example.test/auth/me/roles-issues");
    expect(blob.type.toLowerCase()).toBe("text/plain;charset=utf-8"); // Blob이 소문자로 정규화한다
    expect(JSON.parse(await blobText(blob))).toEqual({ issues: ["missing"] });
  });

  it("beacon이 거절하면 fetch로 보내고 credentials는 URL 비교로 정한다", () => {
    beacon.mockReturnValue(false);
    createAdminRolesIssueReporter({ endpoint: "/same" })(event("missing"));
    createAdminRolesIssueReporter({ endpoint: "https://api.example.test/cross" })(event("missing"));
    const same = fetchMock.mock.calls[0] as [string, RequestInit];
    const cross = fetchMock.mock.calls[1] as [string, RequestInit];
    expect(same[1]).toMatchObject({ method: "POST", keepalive: true, credentials: "same-origin", headers: { "content-type": "application/json" } });
    expect(cross[1]).toMatchObject({ method: "POST", keepalive: true, credentials: "include", headers: { "content-type": "text/plain;charset=UTF-8" } });
    expect(JSON.parse(String(same[1].body))).toEqual({ issues: ["missing"] });
  });

  it("beacon이 예외를 던지면 fetch로 넘어가고 던지지 않는다", () => {
    beacon.mockImplementation(() => { throw new Error("blocked"); });
    expect(() => createAdminRolesIssueReporter({ endpoint: "/x" })(event("too-many"))).not.toThrow();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("beacon도 fetch도 없거나 던져도 화면 동작을 바꾸지 않는다", async () => {
    Object.defineProperty(navigator, "sendBeacon", { value: undefined, configurable: true, writable: true });
    fetchMock.mockImplementation(() => { throw new Error("sync"); });
    expect(() => createAdminRolesIssueReporter({ endpoint: "/a" })(event("missing"))).not.toThrow();
    fetchMock.mockImplementation(() => Promise.reject(new Error("network")));
    expect(() => createAdminRolesIssueReporter({ endpoint: "/b" })(event("missing"))).not.toThrow();
    await Promise.resolve();
  });

  it("같은 문서에서 같은 묶음은 한 번만 보낸다(보고기 여러 개·반복 호출 포함)", () => {
    const first = createAdminRolesIssueReporter({ endpoint: "/r" });
    const second = createAdminRolesIssueReporter({ endpoint: "/r" });
    first(event("missing"));
    first(event("missing"));
    second(event("missing"));
    expect(beacon).toHaveBeenCalledTimes(1);
    first(event("missing", "not-array"));
    expect(beacon).toHaveBeenCalledTimes(2);
    createAdminRolesIssueReporter({ endpoint: "/other" })(event("missing"));
    expect(beacon).toHaveBeenCalledTimes(3);
  });

  it("한 보고기를 onIssue로 반복해서 불러도 한 번만 나간다", () => {
    const report = createAdminRolesIssueReporter({ endpoint: "/r" });
    const parsed = parseAdminRoles(["nope"]);
    reportAdminRolesIssue(parsed, report);
    reportAdminRolesIssue(parsed, report);
    reportAdminRolesIssue(parseAdminRoles(undefined), report);
    expect(beacon).toHaveBeenCalledTimes(2);
  });

  it("보낸 뒤에는 서버가 거절해도 다시 보내지 않는다", async () => {
    beacon.mockReturnValue(false);
    fetchMock.mockImplementation(() => Promise.resolve(new Response(null, { status: 403 })));
    const report = createAdminRolesIssueReporter({ endpoint: "/r" });
    report(event("missing"));
    await Promise.resolve();
    report(event("missing"));
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("어휘 밖 값은 거르고 알려진 값이 없으면 아무것도 보내지 않는다", () => {
    const report = createAdminRolesIssueReporter({ endpoint: "/r" });
    report(event());
    report(event("Missing", "constructor", "__proto__"));
    report({ status: "malformed", issues: "missing" as never, dropped: 0 });
    report(undefined as never);
    expect(beacon).not.toHaveBeenCalled();
    report(event("future-kind", "missing"));
    expect(beacon).toHaveBeenCalledTimes(1);
  });

  it("본문에는 issues만 싣는다(상태·개수·URL 없음)", async () => {
    createAdminRolesIssueReporter({ endpoint: "/r" })({ status: "malformed", issues: ["missing"], dropped: 99 });
    const blob = (beacon.mock.calls[0] as [string, Blob])[1];
    expect(Object.keys(JSON.parse(await blobText(blob)))).toEqual(["issues"]);
  });

  it("endpoint는 경로 또는 http(s) URL만 받는다", () => {
    expect(() => createAdminRolesIssueReporter({ endpoint: "//bad/?key=synthetic-marker" }))
      .toThrow(/^((?!synthetic-marker).)*endpoint((?!synthetic-marker).)*$/);
    for (const bad of ["", " /a", "api/x", "//evil.example/x", "/a#b", "/a\\b", "javascript:alert(1)", "ftp://x/y", "https://u" + ":p@x/y", "https://x/y#z", "data:text/plain,1"]) {
      expect(() => createAdminRolesIssueReporter({ endpoint: bad }), bad).toThrow(/endpoint/);
    }
    for (const good of ["/a", "/a/b?x=1", "http://localhost:3000/r", "https://api.example.test/r"]) {
      expect(() => createAdminRolesIssueReporter({ endpoint: good }), good).not.toThrow();
    }
  });

  it("endpoint는 탭·CR·LF 등 ASCII 제어·공백 문자를 어디에도 두지 않는다", () => {
    for (const bad of ["/a\tb", "/\t/evil.example/x", "/a\nb", "/a\rb", "/a b", "https://api.example.test/\tr",
      "https://api.example.test/r\u0000", "/a\u007fb", "/a\u000bb", "/a\u000cb", "\t/a"]) {
      expect(() => createAdminRolesIssueReporter({ endpoint: bad }), JSON.stringify(bad)).toThrow(/endpoint/);
    }
    expect(() => createAdminRolesIssueReporter({ endpoint: "/한글/경로" })).not.toThrow();
  });

  it("상태는 globalThis에 있어 모듈이 두 번 적재돼도 한 번만 보낸다", async () => {
    createAdminRolesIssueReporter({ endpoint: "/r" })(event("missing"));
    vi.resetModules();
    const again = await import("../src/admin-roles-issue-report.js");
    again.createAdminRolesIssueReporter({ endpoint: "/r" })(event("missing"));
    expect(beacon).toHaveBeenCalledTimes(1);
  });
});
