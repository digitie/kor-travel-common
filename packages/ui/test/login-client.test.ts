// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
import { createHash } from "node:crypto";
import { expect, it, vi } from "vitest";
import { createMapAuthClient, createWebProof, defaultRemember, rememberPayload } from "../src/login-client";

const proof = "A".repeat(43);
const url = "https://accounts.google.com/o/oauth2/v2/auth";
const origin = "https://fuel-api.example.test";
const session = { authenticated: true, remember_me: false };

it("서비스별 초기 선택을 보존하고 false를 누락하지 않는다", () => {
  expect(defaultRemember("google")).toBe(true);
  expect(defaultRemember("password")).toBe(false);
  expect(defaultRemember("pinvi-mobile")).toBe(false);
  expect(rememberPayload(false)).toEqual({ remember_me: false });
});

it("웹에서 매번 새 S256 증명을 생성한다", async () => {
  const { verifier, challenge } = await createWebProof();
  expect(verifier).toMatch(/^[A-Za-z0-9_-]{43}$/);
  expect(challenge).toBe(createHash("sha256").update(verifier).digest("base64url"));
  expect((await createWebProof()).verifier).not.toBe(verifier);
});

it.each(["fuel", "ev", "forest"] as const)("%s 웹 요청은 같은 출처에서만 쿠키를 사용한다", async client => {
  const send = vi.fn<typeof fetch>()
    .mockResolvedValueOnce(Response.json({ authorize_url: url }))
    .mockResolvedValueOnce(Response.json(session))
    .mockResolvedValueOnce(Response.json(session))
    .mockResolvedValueOnce(new Response(null, { status: 204 }));
  const auth = createMapAuthClient(client, { fetch: send });
  expect(await auth.start(proof, false)).toBe(url);
  expect(await auth.exchange(proof, proof)).toEqual(session);
  expect(await auth.session()).toEqual(session);
  await auth.logout();
  const calls = send.mock.calls;
  expect(calls.map(([path]) => path)).toEqual(
    ["start", "exchange", "session", "logout"].map(action => "/map-auth/" + client + "/" + action));
  expect(calls.map(([, init]) => init?.method)).toEqual(["POST", "POST", "GET", "POST"]);
  expect(calls.map(([, init]) => init?.body && JSON.parse(String(init.body)))).toEqual([
    { code_challenge: proof, remember_me: false }, { code: proof, code_verifier: proof }, undefined, {},
  ]);
  for (const [, init] of calls) {
    expect(init).toMatchObject({ credentials: "same-origin", mode: "same-origin", redirect: "error", cache: "no-store" });
    expect(init?.headers).not.toHaveProperty("Authorization");
  }
});

it("Android는 쿠키 없이 session과 logout에만 토큰을 보낸다", async () => {
  const value = "fixture";
  const send = vi.fn<typeof fetch>()
    .mockResolvedValueOnce(Response.json({ authorize_url: url }))
    .mockResolvedValueOnce(Response.json({ ...session, token: value }))
    .mockResolvedValueOnce(new Response(null, { status: 401 }))
    .mockResolvedValueOnce(new Response(null, { status: 401 }));
  const auth = createMapAuthClient("fuel-android", { origin, fetch: send });
  await auth.start(proof, false);
  const { token } = await auth.exchange(proof, proof);
  expect(await auth.session(token)).toBeNull();
  await auth.logout(token);
  for (const [index, [path, init]] of send.mock.calls.entries()) {
    expect(String(path).startsWith(origin + "/map-auth/fuel-android/")).toBe(true);
    expect(init).toMatchObject({ credentials: "omit", redirect: "error" });
    expect(new Headers(init?.headers).get("Authorization")).toBe(index < 2 ? null : "Bearer fixture");
  }
  await expect(auth.session("")).rejects.toThrow();
  expect(send).toHaveBeenCalledTimes(4);
  expect(() => createMapAuthClient("fuel-android", { origin: "http://example.test", fetch: send })).toThrow();
});

it.each(["https://accounts.google.com.example.test/", "https://accounts.google.com@other.test/",
  "https://accounts.google.com/#fragment", "http://accounts.google.com/", url + String.fromCharCode(92)])(
  "허용하지 않은 주소 거부 %s", async target => {
    const auth = createMapAuthClient("ev", { fetch: async () => Response.json({ authorize_url: target }) });
    await expect(auth.start(proof, true)).rejects.toThrow();
  });

it("401과 장애를 구분하고 세션 형식과 Android 교환 결과를 검증한다", async () => {
  const send = vi.fn<typeof fetch>()
    .mockResolvedValueOnce(new Response(null, { status: 401 }))
    .mockResolvedValueOnce(new Response(null, { status: 503 }))
    .mockResolvedValueOnce(Response.json({ authenticated: true }))
    .mockResolvedValueOnce(Response.json(session))
    .mockResolvedValueOnce(Response.json(session));
  const auth = createMapAuthClient("forest", { fetch: send });
  await expect(auth.exchange("bad", proof)).rejects.toThrow();
  expect(send).not.toHaveBeenCalled();
  expect(await auth.session()).toBeNull();
  await expect(auth.session()).rejects.toThrow();
  await expect(auth.session()).rejects.toThrow();
  await expect(auth.logout()).rejects.toThrow();
  const native = createMapAuthClient("fuel-android", { origin, fetch: send });
  await expect(native.exchange(proof, proof)).rejects.toThrow();
});
