// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// SPDX-License-Identifier: GPL-3.0-or-later
import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { MIN_KEY_LENGTH, findBakedValues, run } from "../assert-no-baked-map-key.mjs";

// 실제 키처럼 보이지 않는 시험용 값만 쓴다.
const KEY = "TEST-0000-0000-0000-SAMPLE";
const OTHER = "TEST-1111-1111-1111-SAMPLE";
const script = fileURLToPath(new URL("../assert-no-baked-map-key.mjs", import.meta.url));

function tree(files) {
  const root = mkdtempSync(join(tmpdir(), "kt-baked-key-"));
  for (const [name, content] of Object.entries(files)) {
    mkdirSync(join(root, name, ".."), { recursive: true });
    writeFileSync(join(root, name), content);
  }
  return root;
}

function quiet() {
  const lines = [];
  return { lines, log: (message) => lines.push(message) };
}

test("키가 없으면 0, 있으면 1이고 출력에 값이 없다", () => {
  const root = tree({ "static/a.js": "const a = 1;", "server/b.js": `fetch("/tiles/${KEY}/1/2/3")` });
  try {
    const clean = quiet();
    assert.equal(run(["--env", "MAP_KEY", root], { MAP_KEY: OTHER }, clean.log), 0);
    const dirty = quiet();
    assert.equal(run(["--env", "MAP_KEY", root], { MAP_KEY: ` ${KEY} ` }, dirty.log), 1);
    assert.match(dirty.lines.join("\n"), /b\.js/);
    assert.doesNotMatch(dirty.lines.join("\n"), new RegExp(KEY));
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test("여러 env 이름을 함께 검사한다", () => {
  const root = tree({ "a.js": `x${OTHER}x` });
  try {
    assert.equal(run(["--env", "A", "--env", "B", root], { A: KEY, B: OTHER }, quiet().log), 1);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test("사용 오류는 2다", () => {
  const root = tree({ "a.js": "x" });
  const empty = mkdtempSync(join(tmpdir(), "kt-baked-empty-"));
  try {
    assert.equal(run([root], { MAP_KEY: KEY }, quiet().log), 2, "--env 누락");
    assert.equal(run(["--env", "MAP_KEY", root], { MAP_KEY: "x".repeat(MIN_KEY_LENGTH - 1) }, quiet().log), 2, "짧은 값");
    assert.equal(run(["--env", "MAP_KEY"], { MAP_KEY: KEY }, quiet().log), 2, "디렉터리 누락");
    assert.equal(run(["--env", "MAP_KEY", join(root, "a.js")], { MAP_KEY: KEY }, quiet().log), 2, "파일 경로");
    assert.equal(run(["--env", "MAP_KEY", empty], { MAP_KEY: KEY }, quiet().log), 2, "빈 디렉터리");
    assert.equal(run(["--bogus", root], { MAP_KEY: KEY }, quiet().log), 2, "모르는 인자");
    assert.equal(run(["--env", "MAP_KEY", root], { MAP_KEY: "your_vworld_key_here" }, quiet().log), 2, "자리표시자");
    assert.equal(run(["--env", "MAP_KEY", root], { MAP_KEY: "has space but long enough" }, quiet().log), 2, "형식 오류");
    const leaked = quiet();
    assert.equal(run(["--env", KEY.toLowerCase(), root], { MAP_KEY: KEY }, leaked.log), 2, "이름 대신 값");
    assert.equal(run(["--env", "MAP_KEY", KEY], { MAP_KEY: KEY }, leaked.log), 2, "경로 대신 값");
    assert.doesNotMatch(leaked.lines.join(" "), new RegExp(KEY, "i"));
  } finally {
    rmSync(root, { recursive: true, force: true });
    rmSync(empty, { recursive: true, force: true });
  }
});

test("심볼릭 링크는 따라가지 않는다", (t) => {
  const outside = tree({ "secret.js": KEY });
  const root = tree({ "a.js": "x" });
  try {
    try {
      symlinkSync(outside, join(root, "link"), "dir");
    } catch {
      t.skip("이 환경은 심볼릭 링크를 만들 수 없다");
      return;
    }
    assert.deepEqual(findBakedValues([root], [KEY]), { scanned: 1, hits: [] });
  } finally {
    rmSync(root, { recursive: true, force: true });
    rmSync(outside, { recursive: true, force: true });
  }
});

test("CLI로 직접 실행하면 종료 코드를 돌려준다", () => {
  const root = tree({ "chunk.js": `"${KEY}"` });
  try {
    const result = spawnSync(process.execPath, [script, "--env", "MAP_KEY", root], {
      env: { ...process.env, MAP_KEY: KEY }, encoding: "utf8",
    });
    assert.equal(result.status, 1);
    assert.doesNotMatch(result.stderr + result.stdout, new RegExp(KEY));
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});
