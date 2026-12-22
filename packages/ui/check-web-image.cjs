// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
/**
 * 웹 이미지에 실행에 필요한 파일만 들어 있는지 이미지 안에서 확인한다.
 *
 *   docker run --rm -i --network none --entrypoint node "$IMAGE" - \
 *     --server server.js --require public/maplibre < node_modules/@kor-travel/ui/check-web-image.cjs
 *
 * 표준 입력으로 받아 이미지 안의 Node로 실행하므로 이미지에 파일을 더하지 않는다. Node 내장 모듈만 쓴다.
 */
const fs = require("node:fs");
const path = require("node:path");

const BUILD_ONLY = [
  "eslint", "typescript", "typescript-eslint", "vite", "vitest", "jsdom",
  "playwright", "playwright-core", "@playwright/test", "react-doctor",
];
const ELF_MACHINE = { 0x3e: "x64", 0xb7: "arm64" };

function parse(argv) {
  const options = { root: process.cwd(), server: "server.js", require: [], forbid: [...BUILD_ONLY] };
  for (let i = 0; i < argv.length; i += 2) {
    const name = argv[i].replace(/^--/, "");
    const value = argv[i + 1];
    if (!Object.hasOwn(options, name) || !argv[i].startsWith("--") || !value) {
      throw new Error(`알 수 없거나 값이 없는 인자: ${argv[i]}`);
    }
    if (Array.isArray(options[name])) options[name].push(value);
    else options[name] = value;
  }
  return options;
}

/** 파일마다 visit(경로, Dirent)를 부른다. 심볼릭 링크는 따라가지 않는다. */
function walk(dir, visit) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const file = path.join(dir, entry.name);
    if (entry.isDirectory()) walk(file, visit);
    else visit(file);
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

function inspect(options, { uid, arch }) {
  const problems = [];
  const root = path.resolve(options.root);
  const server = path.join(root, options.server);
  const app = path.dirname(server);
  const exists = (file) => fs.existsSync(file);
  if (uid === 0) problems.push("root로 실행한다. 이미지에 USER를 지정한다.");
  if (!exists(server)) problems.push(`서버 파일이 없다: ${options.server}`);
  if (!exists(path.join(app, ".next", "BUILD_ID"))) problems.push("서버 옆에 .next/BUILD_ID가 없다.");
  const statics = path.join(app, ".next", "static");
  if (!exists(statics) || fs.readdirSync(statics).length === 0) problems.push("서버 옆에 .next/static이 없다.");
  for (const file of options.require) {
    if (!exists(path.join(app, file))) problems.push(`필요한 파일이 없다: ${file}`);
  }
  const forbidden = new Set(options.forbid);
  let bytes = 0;
  walk(root, (file) => {
    const relative = path.relative(root, file).split(path.sep).join("/");
    if (relative.split("/").includes("node_modules")) bytes += fs.lstatSync(file).size;
    const found = /(?:^|\/)node_modules\/((?:@[^/]+\/)?[^/]+)\/package\.json$/.exec(relative);
    if (found && forbidden.has(found[1])) problems.push(`빌드에만 쓰는 패키지가 있다: ${relative.slice(0, -13)}`);
    if (file.endsWith(".node")) {
      const actual = elfArch(file);
      if (actual && actual !== arch) problems.push(`다른 CPU의 네이티브 파일이 있다(${actual}): ${relative}`);
    }
  });
  return { problems, bytes };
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
  console.log(`node_modules ${(result.bytes / 1024 / 1024).toFixed(1)}MB, 문제 ${result.problems.length}건`);
  return result.problems.length ? 1 : 0;
}

if (require.main === module || module.id === "[stdin]") process.exitCode = main(process.argv.slice(2));
module.exports = { inspect, parse };
