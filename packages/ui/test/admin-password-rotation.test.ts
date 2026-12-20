// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
import { pbkdf2Sync, randomUUID } from "node:crypto";
import { mkdtempSync, rmSync, unlinkSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import { afterEach, expect, it } from "vitest";
import { createPasswordRotation, initializePasswordStore } from "../src/admin-password-rotation.js";

const actor = "operator";
const current = randomUUID();
const next = randomUUID();
const salt = Buffer.from(randomUUID());
const bootstrapHash = [
  "pbkdf2_sha256",
  100000,
  salt.toString("base64url"),
  pbkdf2Sync(current, salt, 100000, 32, "sha256").toString("base64url"),
].join("$");

let dir: string;
afterEach(() => rmSync(dir, { recursive: true, force: true }));
function setup() {
  dir = mkdtempSync(process.cwd() + "/.rotation-");
  const path = dir + "/db";
  initializePasswordStore(path, actor);
  const options = { path, actor, bootstrapHash };
  const api = createPasswordRotation(options);
  function post(password = current, replacement = next, version = 0) {
    return api.handle(
      new Request("https://example.org", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          current_password: password,
          new_password: replacement,
          expected_version: version,
        }),
      }),
      true,
      true,
    );
  }
  return { path, api, post, options };
}

it("동시 쓰기는 하나만 커밋하고 재개방 후에도 초기 해시를 거부한다", async () => {
  const { api, post, path, options } = setup();
  const results = await Promise.all([post(), post()]);
  expect(results.map((r) => r.status).sort()).toEqual([200, 409]);
  expect((await post()).status).toBe(409);
  expect(await api.verify(current)).toBe(false);
  expect(await createPasswordRotation({ ...options, bootstrapHash: undefined }).verify(next)).toBe(true);
  expect(() => initializePasswordStore(path, actor)).toThrow();
  const db = new DatabaseSync(path);
  const rows = db.prepare("SELECT * FROM audit").all();
  db.close();
  expect(rows.map((r) => r.outcome).sort()).toEqual(["changed", "conflict", "conflict"]);
  for (const value of [current, next, bootstrapHash, "pbkdf2"])
    expect(JSON.stringify(rows)).not.toContain(value);
  unlinkSync(path);
  await expect(api.verify(current)).rejects.toThrow();
  expect((await post()).status).toBe(503);
});

it("감사 갱신 실패 시 해시 변경도 롤백한다", async () => {
  const { api, path, post } = setup();
  const db = new DatabaseSync(path);
  db.exec("CREATE TRIGGER stop BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT,'private'); END");
  db.close();
  const result = await post();
  expect(result.status).toBe(503);
  expect(await result.json()).toEqual({ error: "UNAVAILABLE" });
  expect(await api.verify(current)).toBe(true);
});

it("정책 위반과 잘못된 본문을 거부하며 병렬 추측을 제한해도 로그인은 유지한다", async () => {
  const { api, post } = setup();
  for (const value of [
    current,
    "short",
    " ".repeat(14),
    next + "\0",
    next + "\r",
    next + "\n",
    "🔒".repeat(11),
  ]) {
    expect(await (await post(current, value)).json()).toEqual({ error: "PASSWORD_POLICY" });
  }
  expect((await post(current, "x".repeat(17000))).status).toBe(400);
  const results = await Promise.all(Array.from({ length: 6 }, () => post("wrong")));
  expect(results.map((r) => r.status).sort()).toEqual([403, 403, 403, 403, 403, 429]);
  expect(await api.verify(current)).toBe(true);
});
