// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// SPDX-License-Identifier: GPL-3.0-or-later
import { readFileSync, writeFileSync } from "node:fs";

export function syncPackagePolicy(dir, verify = false) {
  const pkg = JSON.parse(readFileSync(new URL("package.json", dir), "utf8"));
  const policy = { name: pkg.name, version: pkg.version,
    peers: pkg.peerDependencies ?? {}, meta: pkg.peerDependenciesMeta ?? {} };
  const source = readFileSync(new URL("./check_package_peers.mjs", import.meta.url), "utf8");
  for (const [name, expected] of [["check-dependencies.mjs", source],
    ["dependency-policy.json", JSON.stringify(policy, null, 2) + "\n"]]) {
    const path = new URL(name, dir);
    if (verify) {
      if (readFileSync(path, "utf8") !== expected) throw new Error(path.pathname + " 값 불일치");
    } else writeFileSync(path, expected);
  }
}
