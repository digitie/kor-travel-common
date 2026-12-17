#!/usr/bin/env node
// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-map@b4489a1d7f75d4784286048c20edd6677270133b packages/kor-travel-map-admin/frontend/scripts/copy-maplibre-worker.mjs (GPL-3.0-or-later)
// Derived-From: kor-travel-concierge@69444971f764e96e5f7c7ac2f2c2323694f97f40 frontend/scripts/copy-maplibre-worker.mjs
// Derived-From: kor-travel-weather@b54d0535de4e216c6a418b52be3f19bfeff9f8a5 packages/kor-travel-weather-admin/frontend/scripts/copy-maplibre-worker.mjs
// Modified: 2026-12-17 — 소비 앱 기준으로 maplibre-gl을 찾고 대상 디렉터리를 인자로 받는다.

// maplibre-gl worker를 앱의 `public/maplibre/`로 복사한다(`predev`·`prebuild`).
// maplibre-gl 6은 worker URL을 import.meta.url로 계산한다. Turbopack은 worker를 해시된 단일 asset으로 내보내며
// 형제 `maplibre-gl-shared.mjs`를 빠뜨리고, `next build --webpack`은 import.meta.url을 build 때의 file:// 경로로
// 바꾼다. 어느 쪽이든 worker가 조용히 죽어 GeoJSON·vector source가 tile을 만들지 못한다(raster는 정상이라
// "지도는 나오는데 마커만 사라진다"로 보인다). worker와 형제 파일을 같은 디렉터리에 두고
// `@kor-travel/ui/map-engine`의 `DEFAULT_MAPLIBRE_WORKER_URL`(`/maplibre/maplibre-gl-worker.mjs`)로 가리킨다.
//
// 사용: node node_modules/@kor-travel/ui/copy-maplibre-worker.mjs [--dest public/maplibre]
import { copyFileSync, existsSync, mkdirSync, realpathSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";

// worker가 형제 파일을 상대 import하는 버전이 있으므로 둘을 함께 옮긴다.
export const WORKER_FILES = Object.freeze(["maplibre-gl-worker.mjs", "maplibre-gl-shared.mjs"]);

/** 소비 앱(cwd)에서 해석한 maplibre-gl의 dist 디렉터리. 이 패키지 위치가 아니라 앱 설치본을 쓴다. */
export function maplibreDist(cwd) {
  const require = createRequire(path.join(cwd, "package.json"));
  return path.join(path.dirname(require.resolve("maplibre-gl/package.json")), "dist");
}

/** worker 두 파일을 복사하고 대상 경로를 돌려준다. 원본이 없으면 아무것도 복사하지 않고 throw한다. */
export function copyMaplibreWorker({ cwd = process.cwd(), dest = path.join("public", "maplibre") } = {}) {
  const dist = maplibreDist(cwd);
  const missing = WORKER_FILES.filter((file) => !existsSync(path.join(dist, file)));
  if (missing.length) throw new Error(`maplibre-gl dist에 worker 파일이 없습니다: ${missing.join(", ")}`);
  const target = path.resolve(cwd, dest);
  mkdirSync(target, { recursive: true });
  for (const file of WORKER_FILES) {
    copyFileSync(path.join(dist, file), path.join(target, file));
    // source map이 함께 배포되면 같이 옮겨 브라우저 개발 도구의 404를 막는다.
    if (existsSync(path.join(dist, `${file}.map`))) copyFileSync(path.join(dist, `${file}.map`), path.join(target, `${file}.map`));
  }
  return target;
}

function invokedDirectly() {
  if (!process.argv[1]) return false;
  try {
    return realpathSync(process.argv[1]) === realpathSync(fileURLToPath(import.meta.url));
  } catch {
    return false;
  }
}

if (invokedDirectly()) {
  try {
    const { values } = parseArgs({ options: { dest: { type: "string" } } });
    const target = copyMaplibreWorker(values.dest ? { dest: values.dest } : {});
    console.log(`maplibre worker 복사: ${WORKER_FILES.join(", ")} -> ${target}`);
  } catch (error) {
    console.error(`[copy-maplibre-worker] ${error instanceof Error ? error.message : String(error)}`);
    process.exitCode = 1;
  }
}
