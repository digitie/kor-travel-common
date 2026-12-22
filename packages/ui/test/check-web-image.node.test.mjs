// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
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
    inspect(parse(["--root", root, "--server", "app/server.js", ...args]), { managerDir: root, ...actual }).problems;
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

test("검사하는 폴더 위에 node_modules가 있으면 실패한다", (t) => {
  const { root } = image(t, { "node_modules/typescript/package.json": "{}" });
  const run = (cwd) => spawnSync(process.execPath, ["-", "--public-web", "--server", cwd === root ? "app/server.js" : "server.js"], {
    cwd, input: readFileSync(script), encoding: "utf8",
  });
  const narrow = run(join(root, "app"));
  assert.equal(narrow.status, 1, narrow.stderr);
  assert.match(narrow.stderr, /너무 좁다/);
  const whole = run(root);
  assert.match(whole.stderr, /node_modules\/typescript/);
  assert.doesNotMatch(whole.stderr, /너무 좁다/);
  assert.equal(run("/").status, 2);
});

test("비밀번호 모듈은 이미지의 WORKDIR이 아니라 Manager가 쓰는 폴더에서 확인한다", (t) => {
  const elsewhere = mkdtempSync(join(tmpdir(), "manager-"));
  t.after(() => rmSync(elsewhere, { recursive: true, force: true }));
  assert.match(image(t)([], { ...runtime, managerDir: elsewhere }).join(), /비밀번호 모듈을 쓸 수 없다/);
});

test("임시 폴더에 쓰지 못한 것을 빠진 모듈로 알리지 않는다", (t) => {
  const check = image(t);
  const before = process.env.TMPDIR;
  process.env.TMPDIR = join(check.root, "missing");
  try {
    const problems = check();
    assert.equal(problems.length, 1);
    assert.match(problems[0], /--tmpfs \/tmp/);
  } finally {
    if (before === undefined) delete process.env.TMPDIR;
    else process.env.TMPDIR = before;
  }
});

test("링크로 들어온 패키지와 확장자가 다른 네이티브 파일을 찾는다", (t) => {
  const check = image(t, { "node_modules/x/lib.so.1": elf(0x3e), "node_modules/x/bin/tool": elf(0x3e), "vendor/ts/package.json": "{}" });
  const outside = mkdtempSync(join(tmpdir(), "outside-"));
  t.after(() => rmSync(outside, { recursive: true, force: true }));
  mkdirSync(join(outside, "eslint"));
  writeFileSync(join(outside, "eslint/package.json"), "{}");
  mkdirSync(join(check.root, "node_modules/y/node_modules"), { recursive: true });
  symlinkSync(join(outside, "eslint"), join(check.root, "node_modules/eslint"));
  symlinkSync("../../../vendor/ts", join(check.root, "node_modules/y/node_modules/typescript"));
  symlinkSync("..", join(check.root, "node_modules/loop"));
  const problems = check();
  assert.equal(problems.length, 4, problems.join("\n"));
  for (const name of ["x/lib.so.1", "x/bin/tool", "eslint", "y/node_modules/typescript"]) {
    assert.ok(problems.some((line) => line.endsWith(`: node_modules/${name}`)), name);
  }
});

test("깨진 링크가 있어도 나머지를 끝까지 확인한다", (t) => {
  const check = image(t, { "node_modules/typescript/package.json": "{}" });
  symlinkSync("missing.node", join(check.root, "node_modules/broken.node"));
  const problems = check().join("\n");
  assert.match(problems, /읽을 수 없다\(ENOENT\): node_modules\/broken\.node/);
  assert.match(problems, /빌드에만 쓰는 패키지가 있다: node_modules\/typescript/);
});

test("표준 입력으로 실행하고 종료 코드를 구분한다", (t) => {
  const root = mkdtempSync(join(tmpdir(), "web-image-"));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const run = (...args) => spawnSync(process.execPath, ["-", ...args], { input: readFileSync(script), encoding: "utf8" });
  const failed = run("--root", root, "--public-web");
  assert.equal(failed.status, 1, failed.stderr);
  assert.match(failed.stderr, /서버 파일이 없다/);
  // 관리 화면 이미지에 --public-web을 잘못 줘도 CI 기록에서 보이게 한다.
  assert.match(failed.stdout, /비밀번호 모듈은 확인하지 않음/);
  assert.doesNotMatch(run("--root", root).stdout, /확인하지 않음/);
  assert.equal(run("--unknown", "x").status, 2);
  assert.equal(run("--server").status, 2);
});
