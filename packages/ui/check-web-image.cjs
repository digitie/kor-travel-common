// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
/**
 * 웹 이미지에 실행에 필요한 파일만 들어 있는지 이미지 안에서 확인한다.
 *
 *   docker run --rm -i --network none --workdir /app --entrypoint node "$IMAGE" - \
 *     --server server.js --require public/maplibre < node_modules/@kor-travel/ui/check-web-image.cjs
 *
 * 표준 입력으로 받아 이미지 안의 Node로 실행하므로 이미지에 파일을 더하지 않는다. Node 내장 모듈만 쓴다.
 * 관리 화면이 없는 공개 웹에는 --public-web을 준다.
 */
const { spawnSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");

const BUILD_ONLY = [
  "eslint", "typescript", "typescript-eslint", "vite", "vitest", "jsdom",
  "playwright", "playwright-core", "@playwright/test", "react-doctor",
];
// 배포 도구(Manager)가 비밀번호 명령을 실행하는 폴더. 이미지의 WORKDIR과 상관없이 늘 같다.
const MANAGER_DIR = "/app";
// 배포 도구(Manager)는 앱 이미지의 node를 이 폴더에서 `--input-type=module -e`로 불러 비밀번호 저장소를 만들고
// 해시를 확인한다. standalone은 화면이 쓰지 않는 파일을 빼므로 같은 방법으로 실제로 돌려 본다.
const PASSWORD_MODULES = `
import { pbkdf2Sync } from "node:crypto";
import { mkdtempSync, rmSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
const { initializePasswordStore } = await import("@kor-travel/ui/admin-password-rotation");
const { verifyAdminPassword } = await import("@kor-travel/ui/admin-password");
process.umask(0o077);
const directory = mkdtempSync(join(tmpdir(), "password-"));
try {
  initializePasswordStore(join(directory, "new.sqlite"), "check");
  if (!statSync(join(directory, "new.sqlite")).size) throw new Error("빈 저장소");
} finally {
  rmSync(directory, { recursive: true, force: true });
}
const salt = Buffer.alloc(16, 1);
const digest = pbkdf2Sync("check", salt, 100000, 32, "sha256").toString("base64url");
const hash = ["pbkdf2_sha256", 100000, salt.toString("base64url"), digest].join("$");
if (!(await verifyAdminPassword("check", hash)) || (await verifyAdminPassword("other", hash))) throw new Error("해시 확인");
`;
const ELF_MACHINE = { 0x3e: "x64", 0xb7: "arm64" };

function parse(argv) {
  const options = { root: process.cwd(), server: "server.js", require: [], forbid: [...BUILD_ONLY], publicWeb: false };
  for (let i = 0; i < argv.length; i += 2) {
    if (argv[i] === "--public-web") {
      options.publicWeb = true;
      i -= 1;
      continue;
    }
    const name = argv[i].replace(/^--/, "");
    const value = argv[i + 1];
    if (!["root", "server", "require", "forbid"].includes(name) || !argv[i].startsWith("--") || !value) {
      throw new Error(`알 수 없거나 값이 없는 인자: ${argv[i]}`);
    }
    if (Array.isArray(options[name])) options[name].push(value);
    else options[name] = value;
  }
  return options;
}

/**
 * 파일과 심볼릭 링크마다 visit(경로, 파일인가)를 부른다. 폴더를 가리키는 링크는 root 밖이라도 따라가되
 * 같은 폴더는 한 번만 본다. 읽지 못한 것은 fail(경로, 오류)로 알리고 나머지를 계속 본다.
 */
function walk(dir, visit, fail, seen = new Set()) {
  let entries;
  try {
    const real = fs.realpathSync(dir);
    if (seen.has(real)) return;
    seen.add(real);
    entries = fs.readdirSync(dir, { withFileTypes: true });
  } catch (error) {
    fail(dir, error);
    return;
  }
  for (const entry of entries) {
    const file = path.join(dir, entry.name);
    try {
      const link = entry.isSymbolicLink();
      const target = link ? fs.statSync(file) : entry;
      if (link || target.isFile()) visit(file, target.isFile());
      if (target.isDirectory()) walk(file, visit, fail, seen);
    } catch (error) {
      fail(file, error);
    }
  }
}

/** ELF 파일의 CPU. ELF가 아니면 null이다. */
function elfArch(file) {
  const head = Buffer.alloc(20);
  const fd = fs.openSync(file, "r");
  try {
    if (fs.readSync(fd, head, 0, 20, 0) < 20 || head.toString("latin1", 0, 4) !== "\x7fELF") return null;
  } finally {
    fs.closeSync(fd);
  }
  const machine = head.readUInt16LE(18);
  return ELF_MACHINE[machine] ?? `0x${machine.toString(16)}`;
}

function inspect(options, { uid, arch, managerDir = MANAGER_DIR }) {
  const problems = [];
  const root = path.resolve(options.root);
  if (root === path.dirname(root)) throw new Error("이미지 전체를 검사할 수 없다. docker run에 --workdir /app을 준다.");
  const server = path.join(root, options.server);
  const app = path.dirname(server);
  const exists = (file) => fs.existsSync(file);
  for (let dir = path.dirname(root); ; dir = path.dirname(dir)) {
    if (exists(path.join(dir, "node_modules"))) {
      problems.push(`검사하는 폴더가 너무 좁다. ${path.join(dir, "node_modules")}를 보지 못한다. docker run에 --workdir /app을 준다.`);
    }
    if (dir === path.dirname(dir)) break;
  }
  if (uid === 0) problems.push("root로 실행한다. 이미지에 USER를 지정한다.");
  if (!exists(server)) problems.push(`서버 파일이 없다: ${options.server}`);
  if (!exists(path.join(app, ".next", "BUILD_ID"))) problems.push("서버 옆에 .next/BUILD_ID가 없다.");
  const statics = path.join(app, ".next", "static");
  if (!exists(statics) || fs.readdirSync(statics).length === 0) problems.push("서버 옆에 .next/static이 없다.");
  for (const file of options.require) {
    if (!exists(path.join(app, file))) problems.push(`필요한 파일이 없다: ${file}`);
  }
  if (!options.publicWeb) {
    const child = spawnSync(process.execPath, ["--input-type=module", "-e", PASSWORD_MODULES], { cwd: managerDir, encoding: "utf8" });
    if (child.status !== 0) {
      const reason = /^\w*Error.*$/m.exec(child.stderr ?? "")?.[0] ?? child.error?.message ?? `종료 코드 ${child.status}`;
      if (/mkdtemp/.test(reason)) problems.push(`임시 폴더에 쓸 수 없다(${reason}). --read-only로 돌리면 --tmpfs /tmp를 함께 준다.`);
      else problems.push(`${managerDir}에서 @kor-travel/ui 비밀번호 모듈을 쓸 수 없다(${reason}). outputFileTracingIncludes에 넣는다. 공개 웹이면 --public-web을 준다.`);
    }
  }
  const forbidden = new Set(options.forbid);
  let bytes = 0;
  const name = (file) => path.relative(root, file).split(path.sep).join("/");
  walk(root, (file, regular) => {
    const relative = name(file);
    if (relative.split("/").includes("node_modules")) bytes += fs.lstatSync(file).size;
    // 다른 이름의 폴더를 가리키는 링크도 있어 링크 이름과 package.json을 모두 본다.
    const found = /(?:^|\/)node_modules\/((?:@[^/]+\/)?[^/@][^/]*)(?:\/package\.json)?$/.exec(relative);
    if (found && forbidden.has(found[1])) problems.push(`빌드에만 쓰는 패키지가 있다: ${relative.replace(/\/package\.json$/, "")}`);
    const actual = regular ? elfArch(file) : null;
    if (actual && actual !== arch) problems.push(`다른 CPU의 네이티브 파일이 있다(${actual}): ${relative}`);
  }, (file, error) => problems.push(`읽을 수 없다(${error.code ?? error.message}): ${name(file) || "."}`));
  return { problems: [...new Set(problems)], bytes, publicWeb: options.publicWeb };
}

function main(argv) {
  let result;
  try {
    result = inspect(parse(argv), { uid: process.getuid?.() ?? -1, arch: process.arch });
  } catch (error) {
    console.error(`웹 이미지 검사 입력 오류: ${error.message}`);
    return 2;
  }
  for (const problem of result.problems) console.error(`- ${problem}`);
  if (result.publicWeb) console.log("비밀번호 모듈은 확인하지 않음(--public-web)");
  console.log(`node_modules ${(result.bytes / 1024 / 1024).toFixed(1)}MB, 문제 ${result.problems.length}건`);
  return result.problems.length ? 1 : 0;
}

if (require.main === module || module.id === "[stdin]") process.exitCode = main(process.argv.slice(2));
module.exports = { inspect, parse };
