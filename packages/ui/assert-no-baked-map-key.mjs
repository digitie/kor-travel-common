#!/usr/bin/env node
// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-concierge@69444971f764e96e5f7c7ac2f2c2323694f97f40 frontend/scripts/assert-no-baked-map-key.mjs (GPL-3.0-or-later)
// Modified: 2026-12-17 — 환경 변수 이름을 인자로 받고 여러 키·심볼릭 링크·프로그램 호출을 지원한다.

// build 산출물(.next 등)에 브라우저 지도 키가 박히지 않았는지 본다. 키는 UI 서버가 실행 시 env에서 읽어
// 요청마다 내려 줘야 한다. 정적 prerender로 바뀌거나 키를 NEXT_PUBLIC 경로로 되돌리면 build 값이 파일에 남는다.
//
// 사용: KTC_VWORLD_BROWSER_KEY=<build 때 준 값> \
//   node node_modules/@kor-travel/ui/assert-no-baked-map-key.mjs --env KTC_VWORLD_BROWSER_KEY .next
// 종료 코드 0 = 없음, 1 = 박힘(파일 경로만 출력), 2 = 사용 오류. 키 값과 파일 내용은 출력하지 않는다.
import { lstatSync, readdirSync, readFileSync, realpathSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";

/** 흔한 짧은 문자열과 우연히 겹쳐 오탐하지 않도록 검사 값은 길어야 한다. */
export const MIN_KEY_LENGTH = 16;
const ENV_NAME = /^[A-Z_][A-Z0-9_]*$/;
// `@kor-travel/ui/vworld-key`의 parseVWorldBrowserKey와 같은 규칙이다. 앱이 키 없음으로 판정하는 값(자리표시자·
// 형식 오류)을 주면 앱은 빈 문자열을 번들에 넣으므로 검사가 아무것도 찾지 못하고 통과해 버린다.
const KEY_PATTERN = /^[A-Za-z0-9_-]{1,256}$/;
const PLACEHOLDER_PATTERN = /^(?:your_[a-z0-9_]*_here|change[-_]?me|replace[-_]?me|placeholder)$/i;

/**
 * 디렉터리 아래 일반 파일에서 needle 바이트열을 찾는다. 심볼릭 링크는 따라가지 않는다(순환·범위 밖 방지).
 * 반환: 검사한 파일 수와 needle이 들어 있는 파일 경로 목록.
 */
export function findBakedValues(roots, needles) {
  const patterns = needles.map((value) => Buffer.from(value, "utf8"));
  const hits = [];
  let scanned = 0;
  const walk = (target) => {
    const stat = lstatSync(target, { throwIfNoEntry: false });
    if (!stat || stat.isSymbolicLink()) return;
    if (stat.isDirectory()) {
      for (const entry of readdirSync(target).sort()) walk(path.join(target, entry));
    } else if (stat.isFile()) {
      scanned += 1;
      const content = readFileSync(target);
      if (patterns.some((pattern) => content.includes(pattern))) hits.push(target);
    }
  };
  for (const root of roots) walk(root);
  return { scanned, hits };
}

/** CLI 본체. 시험에서 직접 호출할 수 있도록 출력·종료 코드를 돌려준다. */
export function run(argv, env, log = (message) => console.error(`[assert-no-baked-map-key] ${message}`)) {
  let parsed;
  try {
    parsed = parseArgs({
      args: argv,
      allowPositionals: true,
      options: { env: { type: "string", multiple: true, default: [] } },
    });
  } catch (error) {
    log(`인자 오류: ${error instanceof Error ? error.message : String(error)}`);
    return 2;
  }
  const names = parsed.values.env;
  const roots = parsed.positionals;
  if (names.length === 0) {
    log("검사할 키의 환경 변수 이름을 --env NAME으로 지정하세요.");
    return 2;
  }
  const needles = [];
  for (const name of names) {
    // 이름 자리에 값을 잘못 넣어도 출력에 남기지 않는다.
    if (!ENV_NAME.test(name)) {
      log("--env에는 환경 변수 이름(대문자·숫자·'_')만 지정하세요.");
      return 2;
    }
    const value = (env[name] ?? "").trim();
    if (value.length < MIN_KEY_LENGTH || !KEY_PATTERN.test(value) || PLACEHOLDER_PATTERN.test(value)) {
      log(`${name}에 앱이 유효한 키로 받아들이는 형식의 검사 값(${MIN_KEY_LENGTH}자 이상, 영숫자·'-'·'_', 자리표시자 아님)을 두세요.`);
      return 2;
    }
    needles.push(value);
  }
  if (roots.length === 0) {
    log("검사할 디렉터리를 지정하세요.");
    return 2;
  }
  const missing = roots.filter((root) => !lstatSync(root, { throwIfNoEntry: false })?.isDirectory());
  if (missing.length) {
    // 경로 자리에 값을 잘못 넣었을 수 있어 개수만 알린다.
    log(`디렉터리가 아닌 경로가 ${missing.length}개 있습니다.`);
    return 2;
  }
  let result;
  try {
    result = findBakedValues(roots, needles);
  } catch (error) {
    // 읽기 실패는 "박힘"이 아니라 검사 불가다.
    log(`산출물을 읽지 못했습니다: ${error instanceof Error && "code" in error ? String(error.code) : "unknown"}`);
    return 2;
  }
  const { scanned, hits } = result;
  if (hits.length) {
    log(`지도 키가 build 산출물 ${hits.length}개 파일에 박혔습니다(파일 ${scanned}개 검사):\n${hits.map((hit) => `  ${hit}`).join("\n")}`);
    return 1;
  }
  if (scanned === 0) {
    // 빈 디렉터리 통과는 검사를 안 한 것과 같다. build가 실패했거나 경로가 틀렸다.
    log(`검사할 파일이 없습니다: ${roots.join(", ")}`);
    return 2;
  }
  console.log(`[assert-no-baked-map-key] 지도 키 없음 — 파일 ${scanned}개 검사(${roots.join(", ")}).`);
  return 0;
}

function invokedDirectly() {
  if (!process.argv[1]) return false;
  try {
    return realpathSync(process.argv[1]) === realpathSync(fileURLToPath(import.meta.url));
  } catch {
    return false;
  }
}

if (invokedDirectly()) process.exitCode = run(process.argv.slice(2), process.env);
