// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const script = fileURLToPath(new URL("../check-web-image.cjs", import.meta.url));
const { inspect, parse } = createRequire(import.meta.url)(script);
const PASSWORD_FILES = ["package.json", "dist/admin-password.js", "dist/admin-password-rotation.js"];
const runtime = { uid: 1000, arch: "arm64" };

function image(t, extra = {}) {
  const root = mkdtempSync(join(tmpdir(), "web-image-"));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const files = {
    "app/server.js": "", "app/.next/BUILD_ID": "x", "app/.next/static/a.js": "",
    "app/public/maplibre/worker.js": "", "node_modules/next/package.json": "{}", ...extra,
  };
  // 문서가 이미지에 남기라고 적은 세 파일이면 충분한지 실제 빌드 결과로 확인한다.
  for (const name of PASSWORD_FILES) {
    cpSync(new URL(`../${name}`, import.meta.url), join(root, "node_modules/@kor-travel/ui", name));
  }
  for (const [name, body] of Object.entries(files)) {
    mkdirSync(dirname(join(root, name)), { recursive: true });
    writeFileSync(join(root, name), body);
  }
  const check = (args = [], actual = runtime) =>
    inspect(parse(["--root", root, "--server", "app/server.js", ...args]), actual).problems;
  return Object.assign(check, { root });
}
function elf(machine) {
  const head = Buffer.alloc(64);
  head.write("\x7fELF", "latin1");
  head.writeUInt16LE(machine, 18);
  return head;
}

test("실행에 필요한 파일만 있으면 통과한다", (t) => {
  assert.deepEqual(image(t)(["--require", "public/maplibre"]), []);
});

test("중첩된 빌드 전용 패키지와 앱이 더한 금지 패키지를 찾는다", (t) => {
  const check = image(t, {
    "node_modules/eslint/package.json": "{}",
    "app/node_modules/a/node_modules/typescript/package.json": "{}",
    "node_modules/@playwright/test/package.json": "{}",
    "node_modules/eslint-visitor-keys/package.json": "{}",
    "node_modules/sharp/package.json": "{}",
  });
  assert.equal(check().length, 3);
  assert.equal(check(["--forbid", "sharp"]).length, 4);
});

test("다른 CPU의 네이티브 파일만 거절한다", (t) => {
  const check = image(t, {
    "node_modules/x/a.node": elf(0x3e), "node_modules/x/b.node": elf(0xb7), "node_modules/x/c.node": "text",
  });
  assert.match(check().join(), /\(x64\): node_modules\/x\/a\.node/);
  assert.equal(check().length, 1);
  assert.match(check([], { uid: 1000, arch: "x64" }).join(), /\(arm64\): node_modules\/x\/b\.node/);
});

test("root 실행과 빠진 정적 파일을 알린다", (t) => {
  const check = image(t);
  assert.match(check([], { uid: 0, arch: "arm64" }).join(), /root로 실행/);
  assert.match(check(["--require", "public/fonts"]).join(), /public\/fonts/);
  assert.equal(check(["--server", "missing/server.js"]).length, 3);
});

test("비밀번호 모듈이 빠지면 실패하고 공개 웹은 건너뛴다", (t) => {
  for (const missing of PASSWORD_FILES) {
    const check = image(t);
    const { root } = check;
    rmSync(join(root, "node_modules/@kor-travel/ui", missing));
    assert.match(check().join(), /비밀번호 모듈을 쓸 수 없다\(\w*Error/, missing);
    assert.deepEqual(check(["--public-web", "--require", "public/maplibre"]), []);
  }
});

test("표준 입력으로 실행하고 종료 코드를 구분한다", (t) => {
  const root = mkdtempSync(join(tmpdir(), "web-image-"));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const run = (...args) => spawnSync(process.execPath, ["-", ...args], { input: readFileSync(script), encoding: "utf8" });
  const failed = run("--root", root, "--public-web");
  assert.equal(failed.status, 1, failed.stderr);
  assert.match(failed.stderr, /서버 파일이 없다/);
  assert.equal(run("--unknown", "x").status, 2);
  assert.equal(run("--server").status, 2);
});
