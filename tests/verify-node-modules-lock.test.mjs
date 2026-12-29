// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, renameSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

const script = fileURLToPath(new URL("../tools/verify-node-modules-lock.mjs", import.meta.url));
const workspace = "packages/app";
const link = "node_modules/@team/app";
const leaf = "node_modules/@playwright/test";
const nested = "node_modules/package/node_modules/item";

function fixture(t) {
  const root = mkdtempSync(join(tmpdir(), "kt-install-"));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const path = name => join(root, name);
  const put = (name, version = "1.0.0") => {
    mkdirSync(path(name), { recursive: true });
    writeFileSync(path(name + "/package.json"), JSON.stringify({ version }));
  };
  const redirect = target => {
    rmSync(path(link), { force: true });
    symlinkSync(path(target), path(link), process.platform === "win32" ? "junction" : "dir");
  };
  const packages = {
    "": { name: "fixture" },
    [link]: { link: true, resolved: workspace },
    "node_modules/optional": { optional: true, version: "1.0.0" },
    "node_modules/dev-optional": { devOptional: true, version: "1.0.0" },
  };
  for (const name of [workspace, leaf, "node_modules/package", nested, workspace + "/node_modules/local"]) {
    packages[name] = { version: "1.0.0" };
    put(name);
  }
  mkdirSync(path("node_modules/@team"));
  redirect(workspace);
  writeFileSync(path("package-lock.json"), JSON.stringify({ lockfileVersion: 3, packages }));
  writeFileSync(path("node_modules/.install-key"), "test");
  const verify = () => spawnSync(process.execPath, [script, root], { encoding: "utf8", timeout: 20000 });
  const fails = message => {
    const result = verify();
    assert.equal(result.status, 1, result.stderr);
    assert.ok(result.stderr.includes(message), result.stderr);
  };
  return { verify, fails, put, path, redirect, packages };
}

test("정상 설치에서 optional과 devOptional 누락과 설치 표식을 허용한다", t => {
  const { verify } = fixture(t);
  const result = verify();
  assert.equal(result.status, 0, result.stderr);
});

test("설치된 optional과 중첩 버전, workspace의 필수 패키지를 검사한다", t => {
  const { fails, put, path } = fixture(t);
  put("node_modules/optional", "2.0.0");
  put(nested, "2.0.0");
  rmSync(path(workspace + "/node_modules/local"), { recursive: true });
  fails("version node_modules/optional");
  fails("version " + nested);
  fails("missing " + workspace + "/node_modules/local");
});

test("잘못된 대상, 끊긴 링크, 일반 디렉터리는 workspace 링크가 아니다", t => {
  const { fails, put, path, redirect } = fixture(t);
  put("packages/other");
  redirect("packages/other");
  fails("wrong link " + link);
  rmSync(path("packages/other"), { recursive: true });
  fails("broken link " + link);
  rmSync(path(link));
  put(link);
  fails("not a link " + link);
});

for (const prefix of ["", leaf + "/", "node_modules/package/", workspace + "/"]) {
  test("목록 밖의 scoped 패키지를 거부한다 — " + (prefix || "루트"), t => {
    const { fails, put } = fixture(t);
    const extra = prefix + "node_modules/@other/extra";
    put(extra);
    fails("extraneous " + extra);
  });
}

test("읽지 못한 manifest와 packages가 없는 lock으로는 설치를 재사용하지 않는다", t => {
  const { path, fails } = fixture(t);
  writeFileSync(path(leaf + "/package.json"), "{");
  fails("unreadable " + leaf);
  writeFileSync(path("package-lock.json"), "{}");
  fails("package-lock.json");
});

test("루트 볼륨이 링크일 때도 연결된 트리의 추가 패키지를 검사한다", t => {
  const { path, verify, put, fails } = fixture(t);
  renameSync(path("node_modules"), path("volume"));
  symlinkSync(path("volume"), path("node_modules"), process.platform === "win32" ? "junction" : "dir");
  const result = verify();
  assert.equal(result.status, 0, result.stderr);
  put("volume/extra");
  fails("extraneous node_modules/extra");
});

test("workspace 개발 의존성과 그 하위 패키지는 devOptional이어도 필수다", t => {
  const { packages, put, path, fails, verify } = fixture(t);
  packages[workspace].devDependencies = { "@playwright/test": "1.0.0" };
  packages[leaf].dependencies = { playwright: "1.0.0" };
  packages[leaf].devOptional = true;
  packages["node_modules/playwright"] = {
    devOptional: true, version: "1.0.0", dependencies: { "playwright-core": "1.0.0" }
  };
  packages["node_modules/playwright-core"] = { devOptional: true, version: "1.0.0" };
  writeFileSync(path("package-lock.json"), JSON.stringify({ lockfileVersion: 3, packages }));
  rmSync(path(leaf), { recursive: true });
  for (const key of [leaf, "node_modules/playwright", "node_modules/playwright-core"]) {
    fails("missing " + key);
    put(key);
  }
  assert.equal(verify().status, 0);
});

test("workspace 상위 폴더가 루트의 패키지를 가리면 실패한다", t => {
  const { put, fails } = fixture(t);
  put("packages/node_modules/@playwright/test");
  fails("extraneous packages/node_modules/@playwright/test");
});
