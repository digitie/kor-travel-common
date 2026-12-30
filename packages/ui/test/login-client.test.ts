// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
import { createHash } from "node:crypto";
import { expect, expectTypeOf, it, vi } from "vitest";
import { createMapAuthClient, createWebProof, defaultRemember, rememberPayload, signInAndroidGoogle } from "../src/login-client";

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

it.each(["fuel", "ev", "parking", "forest"] as const)("%s 웹 요청은 같은 출처에서만 쿠키를 사용한다", async client => {
  const send = vi.fn<typeof fetch>()
    .mockResolvedValueOnce(Response.json({ authorize_url: url }))
    .mockResolvedValueOnce(Response.json(session))
    .mockResolvedValueOnce(Response.json(session))
    .mockResolvedValueOnce(new Response(null, { status: 204 }));
  const auth = createMapAuthClient(client, { fetch: send });
  expectTypeOf(auth).not.toHaveProperty("nativeStart");
  expectTypeOf(auth).not.toHaveProperty("nativeExchange");
  expect(auth).not.toHaveProperty("nativeStart");
  expect(auth).not.toHaveProperty("nativeExchange");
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

const clientId = "fixture.apps.example.test";
const nonce = "N".repeat(43);
const sample = "fixture";
const bad = "bad token";

it.each([false, true])("Android 네이티브 로그인은 요청을 분리하고 유지 선택 %s를 보존한다", async remember => {
  const start = { client_id: clientId, nonce };
  const result = { authenticated: true, remember_me: remember, token: sample };
  const send = vi.fn<typeof fetch>()
    .mockResolvedValueOnce(Response.json({ ...start, extra: true }))
    .mockResolvedValueOnce(Response.json({ ...result, extra: true }));
  const auth = createMapAuthClient("fuel-android", { origin, fetch: send });
  const idToken = "a".repeat(1800);
  const bridge = { signIn: vi.fn().mockResolvedValue(idToken), clear: vi.fn() };
  const challenge = await auth.nativeStart(remember);
  expect(challenge).toEqual(start);
  const id = await signInAndroidGoogle({ clientId: challenge.client_id, nonce: challenge.nonce, bridge });
  expect(bridge.signIn).toHaveBeenCalledWith(clientId, nonce);
  expect(bridge.clear).not.toHaveBeenCalled();
  expect(await auth.nativeExchange(id, challenge.nonce)).toEqual(result);
  expect(send.mock.calls.map(([path]) => path)).toEqual([
    origin + "/map-auth/fuel-android/native-start", origin + "/map-auth/fuel-android/native-exchange",
  ]);
  expect(send.mock.calls.map(([, init]) => JSON.parse(String(init?.body)))).toEqual([
    { remember_me: remember }, { id_token: idToken, nonce },
  ]);
  for (const [, init] of send.mock.calls) {
    expect(init).toMatchObject({ method: "POST", credentials: "omit", redirect: "error" });
    expect(init?.headers).toEqual({ "Content-Type": "application/json", "Cache-Control": "no-store" });
  }
});

it("Android 브리지가 없을 때만 모듈 부재를 알리고 빈 응답은 실패로 처리한다", async () => {
  await expect(signInAndroidGoogle({ clientId, nonce, bridge: null })).rejects.toMatchObject({ code: "UNAVAILABLE" });
  const bridge = { signIn: vi.fn().mockResolvedValue("  "), clear: vi.fn() };
  await expect(signInAndroidGoogle({ clientId, nonce, bridge })).rejects.toMatchObject({ code: "FAILED" });
});

it.each([
  ["UNAVAILABLE", "UNAVAILABLE"], ["CANCELLED", "CANCELLED"], ["FAILED", "FAILED"],
  ["NETWORK_ERROR", "FAILED"], [undefined, "FAILED"],
])("네이티브 오류 %s는 코드만 변환하고 원문을 버린다", async (code, expected) => {
  const cause = Object.assign(new Error("private fixture"), { code });
  const bridge = { signIn: vi.fn().mockRejectedValue(cause), clear: vi.fn() };
  const login = signInAndroidGoogle({ clientId, nonce, bridge });
  await expect(login).rejects.toMatchObject({ code: expected });
  await expect(login).rejects.not.toThrow("private fixture");
  await expect(login).rejects.not.toHaveProperty("cause");
});

it.each([400, 401, 404, 429, 500, 503])("HTTP %i에서 native-start의 404만 미지원이다", async status => {
  const auth = createMapAuthClient("fuel-android", { origin, fetch: async () => new Response(null, { status }) });
  await expect(auth.nativeStart(true)).rejects.toMatchObject({ code: status === 404 ? "UNAVAILABLE" : "FAILED" });
  await expect(auth.nativeExchange("fixture", nonce)).rejects.toMatchObject({ code: "FAILED" });
});

it("전송 실패와 잘못된 서버 응답은 네이티브 미지원으로 취급하지 않는다", async () => {
  const send = vi.fn<typeof fetch>()
    .mockRejectedValueOnce({ code: "UNAVAILABLE", message: "private fixture" })
    .mockResolvedValueOnce(Response.json({ client_id: "", nonce }))
    .mockResolvedValueOnce(Response.json({ client_id: clientId, nonce: 1 }))
    .mockResolvedValueOnce(new Response("invalid JSON"))
    .mockResolvedValueOnce(Response.json(session))
    .mockResolvedValueOnce(Response.json({ ...session, token: bad }))
    .mockResolvedValueOnce(Response.json({ authenticated: true, token: sample }));
  const auth = createMapAuthClient("fuel-android", { origin, fetch: send });
  for (let i = 0; i < 4; i++) await expect(auth.nativeStart(false)).rejects.toMatchObject({ code: "FAILED" });
  for (let i = 0; i < 3; i++) await expect(auth.nativeExchange("fixture", nonce)).rejects.toMatchObject({ code: "FAILED" });
  await expect(auth.nativeExchange("a".repeat(8193), nonce)).rejects.toMatchObject({ code: "FAILED" });
  await expect(auth.nativeExchange("", nonce)).rejects.toMatchObject({ code: "FAILED" });
  await expect(auth.nativeExchange("fixture", "")).rejects.toMatchObject({ code: "FAILED" });
  expect(send).toHaveBeenCalledTimes(7);
});
