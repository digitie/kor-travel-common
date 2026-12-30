// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// consumer_smoke.py가 승인한 후보를 실제 소비 앱의 잠금·override로 설치한다.
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, readFileSync, realpathSync } from "node:fs";
import { createRequire } from "node:module";
import { join, relative, resolve, sep } from "node:path";

const [checkout, source, name, candidate] = process.argv.slice(2);
const root = realpathSync(checkout);
const app = resolve(root, source);
if ((app !== root && !app.startsWith(root + sep)) || realpathSync(app) !== app ||
    !/^@[a-z0-9][a-z0-9._-]*\/[a-z0-9][a-z0-9._-]*$/.test(name)) {
  throw new Error("소비자 경로나 패키지 이름이 잘못됐습니다.");
}
const read = file => JSON.parse(readFileSync(file, "utf8"));
const rootLock = join(root, "package-lock.json");
const relativeApp = relative(root, app).split(sep).join("/");
const member = app !== root && existsSync(rootLock) &&
  Object.values(read(rootLock).packages ?? {}).some(p => p.link && p.resolved === relativeApp);
const cwd = member ? root : app;
if (!existsSync(join(cwd, "package-lock.json"))) throw new Error("npm 잠금 파일이 없습니다.");
const workspace = cwd === app ? [] : ["--workspace", "./" + relative(root, app)];
const flags = ["--ignore-scripts", "--engine-strict", "--no-audit", "--no-fund"];
const npm = (...args) => execFileSync("npm", [...args, ...flags], { cwd, stdio: "inherit" });
npm("ci");
npm("install", "--no-save", ...workspace, resolve(candidate));

// 중첩 설치가 루트 패키지를 가리는 경우에도 앱에서 먼저 찾는 사본을 검증한다.
const req = createRequire(join(app, "package.json"));
const found = req.resolve.paths(name).map(p => join(p, name)).find(existsSync);
if (!found || !found.startsWith(cwd + sep) || realpathSync(found) !== found) {
  throw new Error("소비 앱에서 후보 패키지를 찾지 못했습니다.");
}
const installed = read(join(cwd, "node_modules", ".package-lock.json")).packages;
const key = relative(cwd, found).split(sep).join("/");
const integrity = "sha512-" + createHash("sha512").update(readFileSync(candidate)).digest("base64");
if (installed[key]?.integrity !== integrity || read(join(found, "package.json")).name !== name) {
  throw new Error("소비 앱이 읽는 패키지와 검증한 후보가 다릅니다.");
}
