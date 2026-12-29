// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { Toast } from "../index.js";
import { Toast as RadixToast } from "radix-ui";

test("공개 Toast namespace와 모든 primitive는 Radix 원본과 동일하다", () => {
  assert.strictEqual(Toast, RadixToast);
  for (const name of ["Provider", "Root", "Title", "Description", "Close", "Viewport", "Action"])
    assert.strictEqual(Toast[name], RadixToast[name]);
});

const rootFile = name => new URL("../../../" + name, import.meta.url);
const json = url => JSON.parse(readFileSync(url, "utf8"));

test("Toast 내장 정책은 패키지와 자기 peer만 담는다", () => {
  const pkg = json(new URL("../package.json", import.meta.url));
  assert.deepEqual(json(new URL("../dependency-policy.json", import.meta.url)), {
    name: pkg.name, version: pkg.version, peers: pkg.peerDependencies, meta: {}
  });
});

test("Toast 배포물에 제3자 고지 파일을 포함한다", () => {
  const manifest = json(new URL("../package.json", import.meta.url));
  const filename = "THIRD_PARTY_NOTICES.md";
  assert.ok(manifest.files.includes(filename));
  assert.match(readFileSync(new URL("../" + filename, import.meta.url), "utf8"), /Radix UI.*MIT/);
});

test("공통 패키지 metadata 버전은 versions.json 정확 축과 같다", () => {
  const axes = json(rootFile("versions.json")).axes;
  for (const [dir, name] of [["toast", "@kor-travel/toast"], ["ui", "@kor-travel/ui"], ["tokens", "@kor-travel/tokens"]]) {
    const manifest = json(rootFile("packages/" + dir + "/package.json"));
    assert.equal(manifest.name, name);
    assert.equal(manifest.version, axes[name].recommended, name + " metadata 버전과 정본 축 불일치");
  }
  // UI는 tokens를 정확 peer로 요구한다.
  assert.equal(json(rootFile("packages/ui/package.json")).peerDependencies["@kor-travel/tokens"],
    axes["@kor-travel/tokens"].recommended);
});
