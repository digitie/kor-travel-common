// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// packages 작업의 Chromium으로 실제 캡처와 비교를 검사한다. 사용자 기준선과 시험 계정은 쓰지 않는다.
import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { mkdir, mkdtemp, readFile, readdir, rm } from "node:fs/promises";
import { createServer } from "node:http";
import { resolve } from "node:path";
import { promisify } from "node:util";

const run = promisify(execFile);
const standard = await readFile("docs/standards/responsive-web.md", "utf8");
const widths = standard.split("\n").find(line => line.startsWith("**RW-3 ")).match(/\d{3,4}/g);
assert.equal(widths.length, 6);
let html = await readFile("tests/fixtures/baseline-page/index.html", "utf8");
const server = createServer((_request, response) => {
  response.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
  response.end(html);
});
await mkdir("test-results", { recursive: true });
const dir = await mkdtemp(resolve("test-results/baseline-"));
const output = dir + "/results";
const snapshots = dir + "/before";
try {
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  const env = { ...process.env, KT_BASELINE_URL: "http://127.0.0.1:" + server.address().port, KT_BASELINE_DIR: snapshots };
  delete env.KT_BASELINE_STORAGE_STATE;
  delete env.KT_BASELINE_ROUTES;
  const check = mode => run(process.execPath, [
    "node_modules/@playwright/test/cli.js", "test", "--config=templates/playwright.baseline.config.ts",
    "--output=" + output, "--max-failures=1",
  ], { env: { ...env, KT_BASELINE_MODE: mode } });
  await check("capture");
  const files = widths.map(width => "root-" + width + ".png");
  assert.deepEqual((await readdir(snapshots)).sort(), files.toSorted());
  for (const [index, file] of files.entries()) {
    const png = await readFile(snapshots + "/" + file);
    assert.equal(png.readUInt32BE(16), Number(widths[index]));
    assert.equal(png.readUInt32BE(20), 1100);
  }
  await check("compare");
  html = html.replace("#23508a", "#aa2211");
  await assert.rejects(check("compare"), { code: 1 });
  assert.ok((await readdir(output, { recursive: true })).some(file => file.endsWith("-diff.png")));
  console.log("RW-3 여섯 폭의 전체 화면을 저장하고 일치와 불일치를 모두 확인했습니다.");
} finally {
  server.close();
  await rm(dir, { recursive: true, force: true });
}
