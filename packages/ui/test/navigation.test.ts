// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { describe, expect, it } from "vitest";
import { createLoginPathSanitizer, parseLocalUrl, sanitizeLocalPath, getActiveMenuItemId } from "../src/navigation.js";
import { getLoginErrorMessage } from "../src/login-messages.js";

describe("안전한 경로", () => {
  it.each([undefined, null, "", "https://outside.invalid", "//outside.invalid", "/\\outside.invalid", "/%2foutside.invalid", "/%5coutside.invalid", "/%252foutside.invalid", "/\n/outside.invalid", "/%00bad", "/a/..//outside.invalid"])("위험한 경로 %s", value => {
    expect(sanitizeLocalPath(value)).toBe("/");
  });
  it("쿼리 인코딩은 보존하고 경로와 해시의 위험한 경계는 거부한다", () => {
    expect(parseLocalUrl("/search?q=day%20trip")?.searchParams.get("q")).toBe("day trip");
    expect(parseLocalUrl("/%252fhost?ok")).toBeUndefined();
    expect(sanitizeLocalPath("/search?q=day%20trip")).toBe("/search?q=day%20trip");
    expect(sanitizeLocalPath("/search#%2f")).toBe("/");
    expect(sanitizeLocalPath("/search?q=%0D%0A")).toBe("/");
  });
  it.each(["/admin", "/jobs?page=2#recent", "/search?q=%EA%B8%B0%EC%B0%A8"])("로컬 경로 %s", value => {
    expect(sanitizeLocalPath(value)).toBe(value);
  });
  it("경로 경계·루트·exact·동률·query를 구분한다", () => {
    const items = [{ id: "home", href: "/" }, { id: "jobs", href: "/jobs" }, { id: "deep", href: "/jobs/1", exact: true }];
    expect(getActiveMenuItemId(items, "/jobs/12")).toBe("jobs");
    expect(getActiveMenuItemId(items, "/jobs/1")).toBe("deep");
    expect(getActiveMenuItemId(items, "/jobs/1/sub")).toBe("jobs");
    expect(getActiveMenuItemId(items, "/jobsite")).toBeUndefined();
    expect(getActiveMenuItemId(items, "/?a=b")).toBe("home");
    expect(getActiveMenuItemId([...items, { id: "last", href: "/jobs" }], "/jobs/")).toBe("jobs");
  });
});

it("로그인 상태 코드를 한국어 문구로 매핑한다", () => {
  expect(getLoginErrorMessage(503)).toContain("서비스");
  expect(getLoginErrorMessage(429)).toContain("시도가 너무 많습니다");
  expect(getLoginErrorMessage(403)).toContain("허용되지 않은 요청");
  expect(getLoginErrorMessage(401)).toContain("비밀번호");
});

describe("로그인 복귀 경로", () => {
  const bounded = createLoginPathSanitizer({ trim: true, maxLength: 500 });
  const decoded = createLoginPathSanitizer({ decode: true, fallback: "/home" });

  it.each([
    "/jobs?q=day%20trip&path=a%2Fb#recent",
    "/jobs?next=%2Fadmin%3Ftag%3Da%26b&ratio=50%25",
    "/jobs?q=%EA%B8%B0%EC%B0%A8%20%23%2B&tag=a&tag=b",
    "/jobs?file=a%5Cb&nested=%252F",
  ])("로그인과 메뉴 판정에서 쿼리를 다시 디코딩하지 않는다 %s", path => {
    expect(sanitizeLocalPath(path)).toBe(path);
    expect(bounded(path)).toBe(path);
    expect(decoded(path)).toBe(path);
    expect(getActiveMenuItemId([{ id: "jobs", href: "/jobs" }], path)).toBe("jobs");
  });

  it.each(["/%2fhost", "/%255chost", "/a/..//host", "/%09/host"])(
    "정상 쿼리가 위험한 경로를 허용하지 않는다 %s", path => {
      const value = path + "?q=day%20trip";
      expect(bounded(value)).toBe("/");
      expect(decoded(value)).toBe("/home");
    },
  );

  it("길이와 입력 타입을 검사하고 유효한 루트와 대체 경로를 구별한다", () => {
    const path = "/" + "a".repeat(499);
    expect(bounded(" " + path + " ")).toBe(path);
    expect(bounded(path + "x", "/home")).toBe("/home");
    expect(bounded(["/a"], "//outside.invalid")).toBe("/");
    expect(decoded("/", "/home")).toBe("/");
    expect(decoded(null, "")).toBe("");
    expect(decoded("%2Fjobs%3Fpage%3D2")).toBe("/jobs?page=2");
  });

  it.each(["/%", "/a/..//outside.invalid", "/%2509/host", "/%255c/host", "%2f%2fhost"])(
    "디코딩 후에도 경계를 넘을 수 없다 %s", path => expect(decoded(path)).toBe("/home"),
  );
});
