#!/usr/bin/env node
// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// node verify-node-modules-lock.mjs [저장소 루트]
// 러너가 설치를 재사용하기 전과 재설치한 뒤에 실행한다. 설치 키와 실행 파일 검사는 러너가 맡는다.
import { lstatSync, readdirSync, readFileSync, realpathSync, statSync } from "node:fs";
import { join } from "node:path";

const root = process.argv[2] ?? process.cwd();
const problems = [];

function checkPackage(key, meta) {
  const dir = join(root, key);
  const stat = lstatSync(dir, { throwIfNoEntry: false });
  if (!stat) {
    // 플랫폼 조건으로 빠질 수 있지만 실제 설치돼 있으면 같은 검사를 받는다.
    if (!meta.optional && !meta.devOptional) problems.push("missing " + key);
    return;
  }
  if (meta.link) {
    if (!stat.isSymbolicLink()) {
      problems.push("not a link " + key);
      return;
    }
    try {
      const target = realpathSync(join(root, meta.resolved));
      if (realpathSync(dir) !== target) problems.push("wrong link " + key);
    } catch {
      problems.push("broken link " + key);
    }
    return;
  }
  if (!stat.isDirectory()) {
    problems.push("not a directory " + key);
    return;
  }
  try {
    const manifest = JSON.parse(readFileSync(join(dir, "package.json"), "utf8"));
    if (!meta.version || meta.version !== manifest.version) problems.push("version " + key);
  } catch {
    problems.push("unreadable " + key + "/package.json");
  }
}

function checkContainer(container, known) {
  const dir = join(root, container);
  // 러너는 루트 설치 볼륨을 별도 디렉터리로 연결할 수 있다. 패키지 링크는 위에서 따로 검증한다.
  const inspect = container === "node_modules" ? statSync : lstatSync;
  const stat = inspect(dir, { throwIfNoEntry: false });
  if (!stat) return;
  if (!stat.isDirectory()) {
    problems.push("not a directory " + container);
    return;
  }
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    if (entry.name.startsWith(".")) continue; // .bin, npm 내부 파일, 러너의 설치 키
    const path = container + "/" + entry.name;
    if (entry.name.startsWith("@") && entry.isDirectory()) {
      for (const name of readdirSync(join(root, path))) {
        const key = path + "/" + name;
        if (!known.has(key)) problems.push("extraneous " + key);
      }
    } else if (!known.has(path)) {
      problems.push("extraneous " + path);
    }
  }
}

function verify() {
  const { packages } = JSON.parse(readFileSync(join(root, "package-lock.json"), "utf8"));
  if (!packages || !Object.hasOwn(packages, "")) throw new Error("packages");
  const known = new Set();
  const containers = new Set(["node_modules"]);
  for (const [key, meta] of Object.entries(packages)) {
    if (!key) continue;
    // 하위 의존성이 없는 패키지와 workspace 원본도 본다. Node는 이 위치를 먼저 탐색한다.
    if (!meta.link) containers.add(key + "/node_modules");
    const parts = key.split("/");
    const index = parts.lastIndexOf("node_modules");
    if (index === -1) continue;
    containers.add(parts.slice(0, index + 1).join("/"));
    known.add(key);
    checkPackage(key, meta);
  }
  for (const container of containers) checkContainer(container, known);
  return known.size;
}

try {
  const count = verify();
  if (problems.length === 0) {
    console.log("node_modules lock 검사 통과: " + count + "개 항목");
  } else {
    console.error("node_modules가 package-lock.json과 다릅니다(" + problems.length + "건):");
    for (const problem of problems.slice(0, 20)) console.error("  - " + problem);
    process.exitCode = 1;
  }
} catch {
  console.error("package-lock.json 또는 설치 디렉터리를 읽지 못했습니다.");
  process.exitCode = 1;
}
