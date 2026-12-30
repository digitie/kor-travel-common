// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
import { pbkdf2Sync, randomUUID } from "node:crypto";
import { accessSync, chmodSync, mkdtempSync, readdirSync, readFileSync, rmSync, unlinkSync, writeFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import { afterEach, expect, it, vi } from "vitest";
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

vi.mock("node:fs", async (original) => {
  const fs = await original<typeof import("node:fs")>();
  return { ...fs, accessSync: vi.fn(fs.accessSync) };
});
let dir = "";
afterEach(() => {
  if (!dir) return;
  chmodSync(dir, 0o700);
  rmSync(dir, { recursive: true, force: true });
  dir = "";
});
function setup() {
  dir = mkdtempSync(process.cwd() + "/.rotation-");
  const path = dir + "/db";
  initializePasswordStore(path, actor);
  const options = { path, actor, bootstrapHash };
  const api = createPasswordRotation(options);
  function post(current_password = current, new_password = next, version = 0) {
    return api.handle(
      new Request("https://example.org", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          current_password,
          new_password,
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

it("초기 버전은 변경 기록을 조회하지 않고 초기 설정 오류도 그대로 알린다", () => {
  const { api, options } = setup();
  const prepare = vi.spyOn(DatabaseSync.prototype, "prepare");
  try {
    expect(api.changedAt()).toBeNull();
    expect(createPasswordRotation({ ...options, bootstrapHash: undefined }).changedAt).toThrow("관리자 설정 오류");
    expect(prepare.mock.calls.some(([sql]) => /FROM audit/i.test(sql))).toBe(false);
  } finally {
    prepare.mockRestore();
  }
});

it("비밀번호를 마지막으로 저장한 다음 초를 알려 준다", async () => {
  const { api, post, path, options } = setup();
  expect(api.changedAt()).toBeNull();
  expect(createPasswordRotation({ ...options, path: undefined }).changedAt()).toBeNull();
  expect((await post(randomUUID())).status).toBe(403);
  expect(api.changedAt()).toBeNull();
  const before = Math.floor(Date.now() / 1000);
  expect((await post()).status).toBe(200);
  const first = api.changedAt()!;
  expect(first).toBeGreaterThan(before);
  expect(first).toBeLessThanOrEqual(Math.floor(Date.now() / 1000) + 1);
  // 같은 초에 다시 바꿔도 값이 커진다. 앞의 변경으로 받은 세션도 끝난다.
  const db = new DatabaseSync(path);
  db.exec("UPDATE audit SET at=at+60 WHERE outcome='changed'");
  db.close();
  expect((await post(next, current, 1)).status).toBe(200);
  expect(api.changedAt()).toBe(first + 61);
  unlinkSync(path);
  expect(() => api.changedAt()).toThrow();
});

it("형식이 틀린 요청의 기록은 최근 것만 두고 실패와 변경 기록은 지우지 않는다", async () => {
  const { api, path, post } = setup();
  expect((await post(randomUUID())).status).toBe(403);
  expect((await post()).status).toBe(200);
  const db = new DatabaseSync(path);
  db.exec("WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i<1500) INSERT INTO audit(actor,version,outcome) SELECT 'x',1,'invalid' FROM n");
  expect((await api.handle(new Request("https://example.org", { method: "POST" }), true, true)).status).toBe(400);
  const counts = db.prepare("SELECT outcome,count(*) AS n FROM audit GROUP BY outcome ORDER BY outcome").all();
  db.close();
  expect(counts.map((row) => [row.outcome, row.n])).toEqual([["changed", 1], ["denied", 1], ["invalid", 1000]]);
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

type Api = ReturnType<typeof createPasswordRotation>;
const answer = async (response: Response) => [response.status, await response.json()];
const inspect = async (api: Api) => answer(await api.handle(new Request("https://example.org"), true, false));
/** 조회가 저장소를 바꾸지 않았는지 내용과 파일 목록으로 비교한다. */
const contents = () => readdirSync(dir).map((name) => [name, readFileSync(dir + "/" + name).toString("base64")]);

it("켜지 않은 기능은 고장과 구분하고 로그인은 초기 해시로 계속한다", async () => {
  const api = createPasswordRotation({ path: undefined, actor, bootstrapHash });
  expect(await inspect(api)).toEqual([200, { state: "unconfigured" }]);
  const post = (origin: boolean) => api.handle(new Request("https://example.org", { method: "POST" }), true, origin);
  expect(await answer(await post(true))).toEqual([503, { error: "UNCONFIGURED" }]);
  expect((await post(false)).status).toBe(403);
  expect((await api.handle(new Request("https://example.org"), false, false)).status).toBe(401);
  expect(await api.verify(current)).toBe(true);
  // 빈 경로는 끈 것이 아니라 잘못 설정한 것이다. 로그인도 기존처럼 막는다.
  const blank = createPasswordRotation({ path: "", actor, bootstrapHash });
  expect(await inspect(blank)).toEqual([503, { error: "UNAVAILABLE" }]);
  await expect(blank.verify(current)).rejects.toThrow();
});

it("정상 저장소의 조회는 버전만 알리고 저장소를 바꾸지 않는다", async () => {
  const { api, post } = setup();
  const before = contents();
  expect(await inspect(api)).toEqual([200, { version: 0 }]);
  expect(contents()).toEqual(before);
  expect(await answer(await post())).toEqual([200, { version: 1 }]);
  expect(await inspect(api)).toEqual([200, { version: 1 }]);
});

it("읽기 전용 볼륨은 root에게도 읽기 전용으로 알린다", async () => {
  const { api, post } = setup();
  const before = contents();
  // 읽기 전용 볼륨은 root의 쓰기 권한 조회에도 EROFS를 준다. CI는 root라 권한 비트로는 만들 수 없다.
  vi.mocked(accessSync).mockImplementation(() => { throw new Error("EROFS"); });
  try {
    expect(await inspect(api)).toEqual([200, { version: 0, state: "read_only" }]);
    expect(await answer(await post())).toEqual([503, { error: "READ_ONLY" }]);
  } finally {
    vi.mocked(accessSync).mockReset();
  }
  expect(await inspect(api)).toEqual([200, { version: 0 }]);
  expect(contents()).toEqual(before);
});

// root는 권한 비트를 무시한다.
it.skipIf(process.getuid?.() === 0).each([
  ["파일", 0o400, 0o700],
  ["디렉터리", 0o600, 0o500],
])("%s에 쓸 수 없으면 조회에서 알리고 변경은 시도 전에 거절한다", async (_, file, folder) => {
  const { api, path, post } = setup();
  chmodSync(path, file);
  chmodSync(dir, folder);
  const before = contents();
  expect(await inspect(api)).toEqual([200, { version: 0, state: "read_only" }]);
  expect(await answer(await post())).toEqual([503, { error: "READ_ONLY" }]);
  expect(await api.verify(current)).toBe(true);
  expect(contents()).toEqual(before);
});

it.each([
  ["내용이 깨진 파일", (path: string) => writeFileSync(path, "damaged".repeat(200))],
  ["없는 파일", (path: string) => unlinkSync(path)],
  ["감사 표가 없는 파일", (path: string) => {
    const db = new DatabaseSync(path);
    db.exec("DROP TABLE audit");
    db.close();
  }],
])("%s은 조회와 변경 모두 고장으로 답하고 원문을 남기지 않는다", async (_, damage) => {
  const log = [vi.spyOn(console, "error"), vi.spyOn(console, "warn"), vi.spyOn(console, "log")];
  const { api, path, post } = setup();
  damage(path);
  const before = contents();
  expect(await inspect(api)).toEqual([503, { error: "UNAVAILABLE" }]);
  expect(await answer(await post())).toEqual([503, { error: "UNAVAILABLE" }]);
  expect(contents()).toEqual(before);
  for (const spy of log) expect(spy).not.toHaveBeenCalled();
  vi.restoreAllMocks();
});
