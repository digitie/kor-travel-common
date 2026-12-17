// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// SPDX-License-Identifier: GPL-3.0-or-later
import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { WORKER_FILES, copyMaplibreWorker } from "../copy-maplibre-worker.mjs";

function app({ withShared = true } = {}) {
  const root = mkdtempSync(join(tmpdir(), "kt-worker-"));
  const pkg = join(root, "node_modules", "maplibre-gl");
  mkdirSync(join(pkg, "dist"), { recursive: true });
  writeFileSync(join(root, "package.json"), "{}");
  writeFileSync(join(pkg, "package.json"), JSON.stringify({ name: "maplibre-gl", version: "0.0.0-test" }));
  writeFileSync(join(pkg, "dist", "maplibre-gl-worker.mjs"), "worker");
  if (withShared) writeFileSync(join(pkg, "dist", "maplibre-gl-shared.mjs"), "shared");
  writeFileSync(join(pkg, "dist", "maplibre-gl-worker.mjs.map"), "{}");
  return root;
}

test("앱 설치본의 worker와 형제 파일을 함께 복사한다", () => {
  const root = app();
  try {
    const target = copyMaplibreWorker({ cwd: root });
    assert.equal(target, join(root, "public", "maplibre"));
    for (const file of WORKER_FILES) assert.ok(readFileSync(join(target, file), "utf8").length > 0);
    assert.equal(readFileSync(join(target, "maplibre-gl-worker.mjs.map"), "utf8"), "{}");
    const custom = copyMaplibreWorker({ cwd: root, dest: "static/map" });
    assert.equal(custom, join(root, "static", "map"));
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test("형제 파일이 없으면 아무것도 복사하지 않고 실패한다", () => {
  const root = app({ withShared: false });
  try {
    assert.throws(() => copyMaplibreWorker({ cwd: root }), /maplibre-gl-shared\.mjs/);
    assert.throws(() => readFileSync(join(root, "public", "maplibre", "maplibre-gl-worker.mjs")));
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});
