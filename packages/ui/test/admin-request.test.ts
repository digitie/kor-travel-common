// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
import { describe, expect, it } from "vitest";
import {
  clientIpBucket,
  isHttpsRequest,
  isSameOriginRequest,
  isStateChangingMethod,
  normalizeClientIp,
  normalizeOrigin,
  parseOriginList,
  parseTrustedProxyHops,
  readBoundedJsonObject,
  readBoundedText,
  requestOrigin,
  trustedClientIp,
  trustedProxyHopsSetting,
} from "../src/admin-request.js";

function req(headers: Record<string, string>, url = "http://ui.example.test:3000/api/auth/login") {
  return new Request(url, { method: "POST", headers });
}

describe("신뢰 프록시 단 수", () => {
  it.each([
    [undefined, 0], ["", 0], ["0", 0], ["2", 2], ["true", 1], ["ON", 1], ["yes", 1],
    ["false", 0], ["-1", 0], ["1.5", 0], ["17", 0], ["abc", 0],
  ])("%s → %s", (raw, hops) => {
    expect(parseTrustedProxyHops(raw)).toBe(hops);
  });

  it("새 이름이 비었을 때만 옛 이름을 읽는다", () => {
    expect([[undefined, "true"], [" ", "true"], ["0", "true"], ["2", "true"], ["abc", "true"], [undefined, undefined]]
      .map(([current, legacy]) => parseTrustedProxyHops(trustedProxyHopsSetting(current, legacy)))).toEqual([1, 1, 0, 2, 0, 0]);
  });
});

describe("클라이언트 IP", () => {
  it("프록시를 신뢰하지 않으면 헤더를 쓰지 않는다", () => {
    expect(trustedClientIp(req({ "x-forwarded-for": "203.0.113.9" }), { trustedProxyHops: 0 })).toBeNull();
  });

  it("오른쪽에서 N번째 값을 써서 왼쪽 위조를 무시한다", () => {
    const request = req({ "x-forwarded-for": "6.6.6.6, 203.0.113.9, 198.51.100.2" });
    expect(trustedClientIp(request, { trustedProxyHops: 1 })).toBe("198.51.100.2");
    expect(trustedClientIp(request, { trustedProxyHops: 2 })).toBe("203.0.113.9");
    expect(trustedClientIp(request, { trustedProxyHops: 4 })).toBeNull();
  });

  it("XFF가 없을 때만 지정한 단일 헤더를 읽고 형식이 이상하면 버린다", () => {
    expect(trustedClientIp(req({ "x-real-ip": "2001:db8::1" }), { trustedProxyHops: 1, realIpHeader: "x-real-ip" })).toBe("2001:db8::1");
    expect(trustedClientIp(req({ "x-real-ip": "2001:db8::1" }), { trustedProxyHops: 1 })).toBeNull();
    expect(trustedClientIp(req({ "x-forwarded-for": "a b" }), { trustedProxyHops: 1 })).toBeNull();
    expect(trustedClientIp(req({ "x-forwarded-for": "1".repeat(65) }), { trustedProxyHops: 1 })).toBeNull();
  });
});

describe("주소 표기", () => {
  // Python `kortravelcommon.web.client_ip.parse_ip`의 시험과 같은 표다.
  it.each([
    ["203.0.113.9", "203.0.113.9"],
    [" 203.0.113.9:51234 ", "203.0.113.9"],
    ["2001:DB8:0:0:0:0:0:1", "2001:db8::1"],
    ["[2001:db8::1]", "2001:db8::1"],
    ["[2001:db8::1]:51234", "2001:db8::1"],
    ["2001:db8::2%eth0", "2001:db8::2"],
    ["::ffff:203.0.113.9", "203.0.113.9"],
    ["[::FFFF:cb00:7109]:80", "203.0.113.9"],
    ["::", "::"],
    ["::1", "::1"],
    ["1::", "1::"],
    ["1:2:3:4:5:6:7:8", "1:2:3:4:5:6:7:8"],
    [undefined, null], ["", null], ["unknown", null], ["256.1.1.1", null], ["1.2.3", null], ["01.2.3.4", null],
    ["1.2.3.4.", null], ["1.2.3.4%eth0", null], ["[1.2.3.4]", null], ["[::1", null], ["[::1]x", null], ["1:2:3:4:5:6:7:8:9", null],
    ["2001:db8::1/64", null], ["::1]/@example.test[", null],
  ])("%s → %s", (raw, expected) => {
    expect(normalizeClientIp(raw)).toBe(expected);
  });

  it("IPv4는 주소마다, IPv6는 한 회선을 한 묶음으로 본다", () => {
    const line = clientIpBucket("2001:db8:1:2::1");
    expect(line).toBe("2001:db8:1:2::/64");
    expect(clientIpBucket("[2001:db8:1:2:ffff:ffff:ffff:ffff]:443")).toBe(line);
    expect(clientIpBucket("2001:db8:1:3::1")).not.toBe(line);
    expect(clientIpBucket("::ffff:203.0.113.9")).toBe("203.0.113.9");
    expect(clientIpBucket("unknown")).toBeNull();
  });
});

describe("Origin", () => {
  it("정규화는 경로·자격 증명·비표준 호스트를 거절한다", () => {
    expect(normalizeOrigin("HTTPS://Admin.Example.org/")).toBe("https://admin.example.org");
    expect(normalizeOrigin("http://198.51.100.5:12705")).toBe("http://198.51.100.5:12705");
    for (const bad of ["https://a.example/x", "https://u@a.example", "ftp://a.example", "https://a.example:0", "null", "https://-a.example"]) {
      expect(normalizeOrigin(bad)).toBeNull();
    }
    expect(parseOriginList(" https://a.example , bogus, https://a.example/")).toEqual(["https://a.example"]);
  });

  it("요청 origin은 신뢰할 때만 전달 헤더를 쓴다", () => {
    const request = req({ host: "ui.example.test:3000", "x-forwarded-proto": "https", "x-forwarded-host": "admin.example.org" });
    expect(requestOrigin(request)).toBe("http://ui.example.test:3000");
    expect(requestOrigin(request, { trustForwardedHeaders: true })).toBe("https://admin.example.org");
  });

  it("상태 변경 요청은 같은 origin이나 공개 origin만 허용한다", () => {
    const base = { host: "ui.example.test:3000" };
    expect(isSameOriginRequest(req({ ...base, origin: "http://ui.example.test:3000" }))).toBe(true);
    expect(isSameOriginRequest(req({ ...base, origin: "https://evil.example" }))).toBe(false);
    expect(isSameOriginRequest(req({ ...base, origin: "https://admin.example.org" }), { publicOrigins: ["https://admin.example.org"] })).toBe(true);
    expect(isSameOriginRequest(req({ ...base, origin: "http://ui.example.test:3000" }), { matchRequestOrigin: false })).toBe(false);
  });

  it("Origin이 없으면 기본 거절이고, cross-site 표시는 항상 거절한다", () => {
    expect(isSameOriginRequest(req({ host: "ui.example.test:3000" }))).toBe(false);
    expect(isSameOriginRequest(req({ host: "ui.example.test:3000" }), { allowMissingOrigin: true })).toBe(true);
    expect(isSameOriginRequest(req({ host: "ui.example.test:3000", origin: "http://ui.example.test:3000", "sec-fetch-site": "cross-site" }))).toBe(false);
    expect(isSameOriginRequest(req({ host: "ui.example.test:3000", origin: "null" }))).toBe(false);
  });

  it("상태 변경 method", () => {
    expect(["post", "PUT", "patch", "DELETE"].every(isStateChangingMethod)).toBe(true);
    expect(["GET", "HEAD", "OPTIONS"].some(isStateChangingMethod)).toBe(false);
  });
});

describe("HTTPS 판정", () => {
  it("전달 헤더는 신뢰할 때만, 모르면 기본값", () => {
    const request = req({ "x-forwarded-proto": "https" });
    expect(isHttpsRequest(request)).toBe(false);
    expect(isHttpsRequest(request, { trustForwardedHeaders: true })).toBe(true);
    expect(isHttpsRequest(req({}, "https://admin.example.org/"))).toBe(true);
    expect(isHttpsRequest(null, { forceSecure: true })).toBe(true);
    expect(isHttpsRequest(req({ "x-forwarded-proto": "http" }), { forceSecure: true, trustForwardedHeaders: true })).toBe(true);
    expect(isHttpsRequest(req({}, "http://ui.example.test:3000/"))).toBe(false);
  });
});

describe("본문 상한", () => {
  it("선언 길이·실제 바이트가 상한을 넘으면 null", async () => {
    expect(await readBoundedText(new Request("http://x/", { method: "POST", body: "가".repeat(10) }), 30)).toBe("가".repeat(10));
    expect(await readBoundedText(new Request("http://x/", { method: "POST", body: "가".repeat(11) }), 30)).toBeNull();
    const stream = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(new Uint8Array(20));
        controller.enqueue(new Uint8Array(20));
        controller.close();
      },
    });
    expect(await readBoundedText({ headers: new Headers(), body: stream }, 30)).toBeNull();
    expect(await readBoundedText({ headers: new Headers({ "content-length": "99" }), body: null }, 30)).toBeNull();
  });

  it("JSON 객체만 받는다", async () => {
    const post = (body: string) => new Request("http://x/", { method: "POST", body });
    expect(await readBoundedJsonObject(post('{"username":"a"}'), 100)).toEqual({ ok: true, value: { username: "a" } });
    expect(await readBoundedJsonObject(post("[1]"), 100)).toEqual({ ok: false, reason: "invalid" });
    expect(await readBoundedJsonObject(post("{"), 100)).toEqual({ ok: false, reason: "invalid" });
    expect(await readBoundedJsonObject(post('{"a":"' + "x".repeat(200) + '"}'), 100)).toEqual({ ok: false, reason: "too-large" });
  });
});
