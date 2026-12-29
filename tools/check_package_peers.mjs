// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// SPDX-License-Identifier: GPL-3.0-or-later
// ADR-019. The pinned central guard separately checks source imports and the full registry.
import { createHash } from "node:crypto";
import { readFileSync, realpathSync } from "node:fs";
import { basename, dirname, isAbsolute, relative, resolve, sep } from "node:path";
import { parseArgs } from "node:util";

const { values } = parseArgs({ options: {
  profile: { type: "string", default: "web" },
  package: { type: "string", default: "package.json" },
  lock: { type: "string", default: "package-lock.json" },
  workspace: { type: "string", default: "" },
  artifacts: { type: "string" },
  source: { type: "string", multiple: true },
} });
const read = (file) => JSON.parse(readFileSync(file, "utf8"));
const policy = read(new URL("./dependency-policy.json", import.meta.url));
const pkg = read(new URL("./package.json", import.meta.url));
const manifest = read(values.package);
const lock = read(values.lock).packages;
const artifacts = values.artifacts && read(values.artifacts).packages;
const sections = ["dependencies", "devDependencies", "optionalDependencies", "peerDependencies"];
if (policy.name !== pkg.name || policy.version !== pkg.version ||
    JSON.stringify(policy.peers) !== JSON.stringify(pkg.peerDependencies ?? {}) ||
    JSON.stringify(policy.meta) !== JSON.stringify(pkg.peerDependenciesMeta ?? {})) {
  throw new Error("패키지 정보와 내장 peer 정책이 다릅니다");
}
if (!["mobile", "web"].includes(values.profile) || !lock?.[values.workspace]) {
  throw new Error("프로필 또는 lock workspace 오류");
}
function installed(name, from) {
  const parts = from.split("/").filter(Boolean);
  for (;;) {
    const key = [...parts, "node_modules", name].join("/");
    if (lock[key]) return { entry: lock[key], parent: parts.join("/") };
    if (!parts.length) return {};
    parts.pop();
  }
}
function check(name, version, from, optional = false) {
  const { entry, parent } = installed(name, from);
  const specs = sections.map(key => manifest[key]?.[name]).filter(v => v !== undefined);
  if (!entry && !specs.length && optional) return;
  if (!entry || entry.version !== version || (entry.name && entry.name !== name) || entry.link) {
    throw new Error(name + ": lock 설치 버전 불일치, 기대 " + version);
  }
  if (specs.length > 1) throw new Error(name + ": 중복 선언");
  if (specs.length) {
    const spec = specs[0];
    if (!sections.some(key => lock[values.workspace][key]?.[name] === spec)) {
      throw new Error(name + ": lock 선언 불일치");
    }
    if (name.startsWith("@kor-travel/")) {
      const filename = name.slice(1).replace("/", "-") + "-" + version + ".tgz";
      const path = resolve(dirname(resolve(values.package)), spec.slice(5));
      const root = dirname(resolve(values.lock));
      const rel = relative(realpathSync(root), realpathSync(path));
      if (!spec.startsWith("file:") || isAbsolute(spec.slice(5)) || basename(path) !== filename ||
          basename(dirname(path)) !== "vendor" || isAbsolute(rel) || rel.startsWith(".." + sep) ||
          entry.resolved !== "file:" + relative(root, path).split(sep).join("/")) {
        throw new Error(name + ": vendor 경로 불일치");
      }
      const sri = "sha512-" + createHash("sha512").update(readFileSync(path)).digest("base64");
      const recorded = artifacts?.[name];
      if (entry.integrity !== sri || (values.artifacts && (recorded?.integrity !== sri ||
          recorded?.version !== version || recorded?.filename !== filename))) {
        throw new Error(name + ": vendor 무결성 불일치");
      }
    } else if (spec !== version) throw new Error(name + ": peer 선언 불일치");
  } else if (name === policy.name) throw new Error(name + ": 직접 의존성 누락");
  return parent;
}
const parent = check(policy.name, policy.version, values.workspace);
for (const [name, version] of Object.entries(policy.peers)) {
  const location = [parent, "node_modules", policy.name].filter(Boolean).join("/");
  if (installed(name, location).entry !== installed(name, parent).entry) {
    throw new Error(name + ": lock peer가 내장 의존성에 가려짐");
  }
  check(name, version, parent, policy.meta[name]?.optional);
  if (parent !== values.workspace) check(name, version, values.workspace, policy.meta[name]?.optional);
}
