// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { test } from "node:test";
import { strict as assert } from "node:assert";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { checkAdminSources } from "../packages/ui/consumer-checks.mjs";

const admin = `
  import { useForm as form } from "react-hook-form";
  import { createStore } from "zustand/vanilla";
  import { LoginForm as Login, type LoginSubmission } from "@kor-travel/ui/login-form";
  import { VirtualTable } from "@kor-travel/ui/virtual-table";
  form();
  createStore();
  const view = <><Login/><VirtualTable/></>;
`;

function fixture(t) {
  const root = mkdtempSync(join(tmpdir(), "common-admin-"));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const font = join(root, "layout.css");
  writeFileSync(font, '@import "@kor-travel/tokens/font.css";');
  return { roots: [root], font };
}

test("관리 UI 소비 범위와 프로젝트 선택 규칙을 유지한다", t => {
  const options = fixture(t);
  const [root] = options.roots;
  writeFileSync(join(root, "skip.test.tsx"), "<table/>");
  assert.equal(checkAdminSources(options).length, 4);
  writeFileSync(join(root, "admin.tsx"), admin);
  assert.deepEqual(checkAdminSources(options), []);
  writeFileSync(join(root, "bad.tsx"), `
    import x from /* 경계 */ "@floating-ui/dom";
    import y from "@tanstack/react-table";
    const view = <table/>;
  `);
  assert.equal(checkAdminSources(options).length, 2);
  assert.equal(checkAdminSources({ ...options, disallowFloating: true, requireShell: true }).length, 4);
});

test("주석과 문자열의 가짜 import는 필수 소비를 충족하지 않는다", t => {
  const options = fixture(t);
  const file = join(options.roots[0], "admin.tsx");
  const fake = admin + 'import { AdminShell } from "@kor-travel/ui/admin-shell";';
  for (const code of ["/* " + fake + " */", "const example = `" + fake + "`;"]) {
    writeFileSync(file, code);
    assert.equal(checkAdminSources({ ...options, requireShell: true }).length, 5);
  }
});

test("타입 전용 import, 빈 바인딩, 다른 모듈의 동명 함수는 소비로 세지 않는다", t => {
  const options = fixture(t);
  writeFileSync(join(options.roots[0], "admin.ts"), `
    import { useForm } from "./other";
    import { type useForm as Hook } from "react-hook-form";
    import type { StoreApi } from "zustand";
    import "@kor-travel/ui";
    import {} from "@kor-travel/ui/virtual-table";
    import { AdminShell } from "@kor-travel/ui/admin-shell-extra";
    useForm();
  `);
  assert.equal(checkAdminSources({ ...options, requireShell: true }).length, 5);
});

test("주석·문자열의 금지 예제는 무시하고 실제 모듈 참조와 JSX만 검사한다", t => {
  const options = { ...fixture(t), requireShell: true, disallowFloating: true };
  const [root] = options.roots;
  writeFileSync(join(root, "admin.tsx"), admin.replace("/login-form", "") + `
    import { AdminShell } from "@kor-travel/ui/admin-shell";
    // import x from "@base-ui/react";
    const example = 'import y from "@tanstack/react-table"; <table>';
    const view2 = <AdminShell><Table/><Layout.table/></AdminShell>;
  `);
  assert.deepEqual(checkAdminSources(options), []);
  const file = join(root, "bad.tsx");
  writeFileSync(file, `
    export { Dialog } from /* 경계 */ "@base-ui/react/dialog";
    const load = () => import("@tanstack/react-virtual");
    const view = <table id="x"></table>;
  `);
  assert.deepEqual(checkAdminSources(options).sort(), [
    file + ": Base UI 직접 구현 금지",
    file + ": 공통 table 계약 사용 필요",
    file + ": 공통 VirtualTable 사용 필요",
  ].sort());
});

test("폰트는 CSS와 레이아웃 모두 실제 import만 인정한다", t => {
  const options = fixture(t);
  const [root] = options.roots;
  writeFileSync(join(root, "admin.tsx"), admin);
  writeFileSync(options.font, `
    /* @import "@kor-travel/tokens/font.css"; */
    a::after { content: '@import "@kor-travel/tokens/font.css";'; }
  `);
  assert.deepEqual(checkAdminSources(options), ["공통 Pretendard CSS 사용 필요"]);
  writeFileSync(options.font, '@import url("@kor-travel/tokens/font.css") screen;');
  assert.deepEqual(checkAdminSources(options), []);
  const font = join(root, "layout.tsx");
  writeFileSync(font, '// import "@kor-travel/tokens/font.css";\nconst sample = "@kor-travel/tokens/font.css";');
  assert.deepEqual(checkAdminSources({ ...options, font }), ["공통 Pretendard CSS 사용 필요"]);
  writeFileSync(font, 'import { type Font } from "@kor-travel/tokens/font.css";');
  assert.deepEqual(checkAdminSources({ ...options, font }), ["공통 Pretendard CSS 사용 필요"]);
  writeFileSync(font, 'import "@kor-travel/tokens/font.css";');
  assert.deepEqual(checkAdminSources({ ...options, font }), []);
});

test("같은 패키지의 다른 심벌과 별칭은 필수 컴포넌트를 대신하지 않는다", t => {
  const options = { ...fixture(t), requireShell: true };
  writeFileSync(join(options.roots[0], "admin.tsx"), `
    import { AdminShell as Shell, AppMenu } from "@kor-travel/ui";
    import { AdminPageTitle as AdminShell } from "@kor-travel/ui/admin-shell";
    import { helper as LoginForm } from "@kor-travel/ui/login-form";
    import { helper as VirtualTable } from "@kor-travel/ui/virtual-table";
    import { useForm } from "react-hook-form";
    import { createStore } from "zustand";
  `);
  assert.equal(checkAdminSources(options).length, 3);
});

test("관리자 로그인 페이지의 값 가져오기만 공용 폼으로 인정한다", t => {
  const options = fixture(t);
  const file = join(options.roots[0], "admin.tsx");
  for (const path of ["@kor-travel/ui/login-form", "@kor-travel/ui"]) {
    const login = admin.replace("LoginForm", "AdminLoginPage").replace("@kor-travel/ui/login-form", path);
    writeFileSync(file, login);
    assert.deepEqual(checkAdminSources(options), []);
    for (const invalid of [
      login.replace("AdminLoginPage as", "type AdminLoginPage as"),
      login.replace("AdminLoginPage as", "FakeLogin as"),
      login.replace(path + '"', "@other/ui" + '"'),
    ]) {
      writeFileSync(file, invalid);
      assert.deepEqual(checkAdminSources(options), ["필수 공통 소비 또는 폼/상태 사용 누락: @kor-travel/ui/login-form"]);
    }
  }
});

const railChecker = fileURLToPath(new URL("../tools/check_admin_rail.mjs", import.meta.url));
const shellImport = 'import { AdminShell as Shell } from "@kor-travel/ui/admin-shell";';

function checkRail(t, samples, modules = {}) {
  const [root] = fixture(t).roots;
  for (const [name, content] of Object.entries({ ...samples, ...modules })) {
    writeFileSync(join(root, name), content);
  }
  const result = spawnSync(process.execPath, [railChecker, "geo", ...Object.keys(samples)],
    { cwd: root, encoding: "utf8" });
  assert.ifError(result.error);
  return result;
}

test("관리 셸은 별칭, 상대 경로, 경로 매핑으로 가져온 실제 상수와 기본 색조를 확인한다", t => {
  const result = checkRail(t, {
    "literal.tsx": '<AdminShell railService="geo" />',
    "local.tsx": `${shellImport}
      const service = ("geo" as const) satisfies string;
      const tone = "brand";
      const view = <Shell railService={service} railTone={tone} />;`,
    "paths.tsx": `${shellImport}
      import { SERVICE as id } from "@/profile";
      const view = <Shell railService={id} />;`,
    "object.tsx": `import * as UI from "@kor-travel/ui";
      import { BRAND } from "./profile";
      const view = <UI.AdminShell railService={BRAND.railService} railTone="brand" />;`,
    "shadow.tsx": `${shellImport}
      import { AdminPageTitle as AdminShell } from "@kor-travel/ui/admin-shell";
      function other(Shell) { return <Shell railService="map" />; }
      const view = <><AdminShell/><Shell railService="geo" /></>;`,
  }, {
    "tsconfig.json": '{"compilerOptions":{"paths":{"@/*":["./*"]}}}',
    "profile.ts": 'export const SERVICE = "geo"; export const BRAND = { railService: SERVICE } as const;',
  });
  assert.equal(result.status, 0, result.stderr);
});

test("관리 셸은 타입 단언, 동적 값, 다른 서비스와 덮어쓰기를 거부한다", t => {
  const invalid = [
    '<Shell />',
    '<Shell railService="map" />',
    '<Shell railService="geo" railTone="surface" />',
    '<Shell railService={"map" as "geo"} />',
    '<Shell railService={load() as "geo"} />',
    'const id: "geo" = load(); <Shell railService={id} />',
    'let id = "geo"; <Shell railService={id} />',
    'const id = "geo"; function f(id: "geo") { return <Shell railService={id} />; }',
    'const id = id; <Shell railService={id} />',
    'declare const id = "geo"; <Shell railService={id} />',
    'const view = <Shell railService={id} />; const id = "geo";',
    'const Alias = Shell; <><Shell railService="geo" /><Alias railService={input} /></>',
    'import { id } from "./wrong"; <Shell railService={id} />',
    'import { id } from "./unknown"; <Shell railService={id} />',
    'import type { id } from "./right"; <Shell railService={id} />',
    'const v = { railService: load() } as const; <Shell railService={v.railService} />',
    'const v = { railService: "geo", ...other } as const; <Shell railService={v.railService} />',
    'const v = { railService: "geo" } as const; (v as any).railService = "map"; <Shell railService={v.railService} />',
    'const v = { railService: "geo" } as const; Object.assign(v, other); <Shell railService={v.railService} />',
    'const v = { railService: "geo" } as const; const leak = {v}; leak.v.railService = "map"; <Shell railService={v.railService} />',
    'const tone = input as "brand"; <Shell railService="geo" railTone={tone} />',
    '<Shell railService={input} railService="geo" />',
    '<Shell railService="geo" {...props} />',
    '<Shell {...props} railService="geo" />',
    '<><Shell railService="geo" /><Shell /></>',
    '<><Shell /><Other railService="geo" /></>',
  ];
  const samples = Object.fromEntries(invalid.map((code, i) => [`bad-${i}.tsx`, shellImport + "\n" + code]));
  const result = checkRail(t, samples, {
    "wrong.ts": 'export const id = "map" as "geo";',
    "right.ts": 'export const id = "geo";',
  });
  assert.equal(result.status, 1, result.stderr);
  for (const name of Object.keys(samples)) {
    assert.ok(result.stderr.includes(name + ":2 "), name + "\n" + result.stderr);
  }
});

test("동명 태그나 다른 컴포넌트의 속성만으로 공용 셸 검사를 충족하지 않는다", t => {
  const samples = {
    "other.tsx": 'import { AdminShell } from "other"; <AdminShell railService="geo" />',
    "wrong.tsx": 'import { Other as AdminShell } from "@kor-travel/ui"; <AdminShell railService="geo" />',
    "type.tsx": 'import type { AdminShell } from "@kor-travel/ui"; <AdminShell railService="geo" />',
    "props.tsx": '<Other railService="geo" />',
    "namespace.tsx": 'import * as UI from "other"; <UI.AdminShell railService="geo" />',
  };
  const result = checkRail(t, samples);
  assert.equal(result.status, 1, result.stderr);
  for (const name of Object.keys(samples)) assert.ok(result.stderr.includes(name + "에서"), result.stderr);
});

const railModules = {
  "barrel.ts": 'export { AdminShell as LocalShell } from "@kor-travel/ui/admin-shell";',
  "all.ts": 'export * from "@kor-travel/ui";',
  "nested.ts": 'export { LocalShell as default } from "./barrel";',
  "other.ts": 'export { AdminShell as LocalShell } from "other";',
};

const railAliases = [
  [shellImport + ' const panels = Object.freeze({ Mobile: Shell }); const M = panels.Mobile;', "M"],
  [shellImport + ' const registry = {Main: Shell, Debug: 1}; const { Debug, ...Other } = registry;', "Other.Main"],
  [shellImport + ' const { Debug: omit, ...Other } = Object.freeze({ Main: Shell, Debug: 1 });', "Other.Main"],
  [shellImport + ' const [M] = [Shell] as const;', "M"],
  [shellImport + ' const [, ...rest] = [Other, Shell] as const; const [M] = rest;', "M"],
  [shellImport + ' const pair = [Other, Shell] as const; const [, M] = pair;', "M"],
  [shellImport + ' const pair = [Other, Shell] as const; const M = pair[1];', "M"],
  ['import * as UI from "@kor-travel/ui"; const { AdminShell: M } = UI;', "M"],
  ['import * as UI from "@kor-travel/ui/admin-shell"; const { AdminShell } = UI;', "AdminShell"],
  ['import * as UI from "@kor-travel/ui"; const NS = UI;', "NS.AdminShell"],
  ['import * as UI from "@kor-travel/ui"; const M = UI["AdminShell"];', "M"],
  ['import { LocalShell as M } from "./barrel";', "M"],
  ['import M from "./nested";', "M"],
  ['import * as UI from "@kor-travel/ui"; const { UI: { AdminShell: M } } = { UI };', "M"],
  ['import * as UI from "@kor-travel/ui"; const M = UI.AdminShell!;', "M"],
  ['import * as NS from "./barrel";', "NS.LocalShell"],
  ['import { AdminShell as M } from "./all";', "M"],
  ['import * as UI from "@kor-travel/ui"; const components = { Main: UI.AdminShell };', "components.Main"],
  ['import { LocalShell } from "./barrel"; const components = { LocalShell }; const { LocalShell: M } = components;', "M"],
];

test("공용 셸의 구조 분해·객체 필드·재내보내기를 단독으로도 인식한다", t => {
  const samples = Object.fromEntries(railAliases.map(([setup, tag], i) =>
    [`alias-${i}.tsx`, `${setup}\nconst view = <${tag} railService="geo" />;`]));
  for (const [i, [setup, tag]] of railAliases.entries()) {
    samples[`valid-pair-${i}.tsx`] = `import { AdminShell as Valid } from "@kor-travel/ui";
      ${setup}
      const view = mobile ? <${tag} railService="geo" /> : <Valid railService="geo" />;`;
  }
  samples["unrelated.tsx"] = `${shellImport}
    import { LocalShell } from "./other";
    import * as Other from "other";
    const { AdminShell: Fake } = Other;
    const view = <><Shell railService="geo" /><Fake /><LocalShell railService="map" /></>;`;
  const result = checkRail(t, samples, railModules);
  assert.equal(result.status, 0, result.stderr);
});

test("같은 파일의 정상 셸이 다른 분기의 서비스·색조·누락 오류를 가리지 않는다", t => {
  const samples = {};
  for (const [i, [setup, tag]] of railAliases.entries()) {
    const invalid = ['railService="map"', 'railService="geo" railTone="surface"', ""];
    for (const [j, props] of invalid.entries()) {
      samples[`mixed-${i}-${j}.tsx`] = `import { AdminShell as Valid } from "@kor-travel/ui";\n${setup}
        const view = mobile ? <${tag} ${props} /> : <Valid railService="geo" />;`;
    }
  }
  const result = checkRail(t, samples, railModules);
  assert.equal(result.status, 1, result.stderr);
  const missing = Object.keys(samples).filter(name => !result.stderr.includes(name + ":3 "));
  assert.deepEqual(missing, []);
});

test("같은 하위 객체를 가리키는 모든 참조에서 쓰기와 외부 전달을 차단한다", t => {
  const sample = mutation => `${shellImport}
    const root: { profile: { railService: "geo" | "map" } } = { profile: { railService: "geo" } };
    const shown = root.profile;
    const edited = root.profile;
    ${mutation}
    const view = <Shell railService={shown.railService} />;`;
  const valid = checkRail(t, { "read.tsx": sample("const comparison = edited.railService;") });
  assert.equal(valid.status, 0, valid.stderr);
  const mutations = [
    'edited.railService = "map";',
    'Object.assign(edited, { railService: "map" });',
    'mutate(edited);',
    'const alias = edited; alias.railService = "map";',
    'const alias = root.profile as any; alias.railService = "map";',
    'root.profile.railService = "map";',
  ];
  const samples = Object.fromEntries(mutations.map((code, i) => [`write-${i}.tsx`, sample(code)]));
  const result = checkRail(t, samples);
  assert.equal(result.status, 1, result.stderr);
  for (const name of Object.keys(samples)) assert.ok(result.stderr.includes(name + ":6 "), name);
});

test("동적으로 선택하거나 감싼 셸 후보는 다른 정상 셸과 섞여도 별도로 진단한다", t => {
  const setups = [
    'const M = enabled ? Shell : Other;',
    'let M = Shell;',
    'import * as UI from "@kor-travel/ui"; let { AdminShell: M } = UI;',
    'const { M = Shell } = settings;',
    'const M = wrap(Shell);',
    'import * as UI from "@kor-travel/ui"; const M = UI[key];',
    'const registry = {Main: Shell}; const M = registry[key];',
    'const registry = {Main: Shell, ...overrides}; const M = registry.Main;',
    'const registry = {...{Main: Shell}}; const M = registry.Main;',
  ];
  const samples = Object.fromEntries(setups.map((setup, i) => [`choice-${i}.tsx`,
    `${shellImport}\n${setup}\nconst view = <><Shell railService="geo" /><M railService="geo" /></>;`]));
  const result = checkRail(t, samples);
  assert.equal(result.status, 1, result.stderr);
  for (const name of Object.keys(samples)) assert.ok(result.stderr.includes(name + ":3 동적으로"), result.stderr);
});

test("타입 전용 재내보내기나 타입 단언만으로 셸의 출처를 인정하지 않는다", t => {
  const samples = {
    "typed.tsx": 'import { M } from "./type-only"; <M railService="geo" />',
    "shadow-freeze.tsx": `${shellImport} function page(Object) {
      const panels = Object.freeze({ Mobile: Shell });
      const M = panels.Mobile;
      return <M railService="geo" />;
    }`,
    "assertion.tsx": `${shellImport} const M = Other as typeof Shell; <M railService="geo" />`,
  };
  const result = checkRail(t, samples, {
    "type-only.ts": 'export type { AdminShell as M } from "@kor-travel/ui";',
  });
  assert.equal(result.status, 1, result.stderr);
  for (const name of Object.keys(samples)) assert.ok(result.stderr.includes(name + "에서"), result.stderr);
});

test("논리 선택식의 양쪽에 있는 공용 셸 후보는 정상 분기와 별도로 진단한다", t => {
  const samples = {};
  const choices = ["override ?? Shell", "override || Shell", "enabled && Shell",
    "Shell ?? override", "Shell || override", "Shell && override", "(override ?? fallback) || Shell"];
  for (const [i, choice] of choices.entries()) {
    const props = ['railService="map"', 'railService="geo" railTone="surface"', "", 'railService="geo"'];
    for (const [j, attr] of props.entries()) {
      samples[`logical-${i}-${j}.tsx`] = `${shellImport}
        function Page({ mobile, override, enabled, fallback }) {
          const Mobile = ${choice};
          return mobile ? <Mobile ${attr} /> : <Shell railService="geo" />;
        }`;
    }
  }
  const result = checkRail(t, samples);
  const missing = Object.keys(samples).filter(name => !result.stderr.includes(name + ":4 동적으로"));
  assert.deepEqual(missing, []);
  assert.equal(result.status, 1, result.stderr);
});

test("타사 태그와 나머지 객체에서 이미 꺼낸 키는 셸 후보에 포함하지 않는다", t => {
  const result = checkRail(t, {
    "unrelated.tsx": `${shellImport}
      import { AdminShell } from "other";
      const { Main: removed, ...rest } = { Main: Shell, Alt: AdminShell };
      const A = rest[key];
      const B = override ?? AdminShell;
      const [C] = [AdminShell, Shell] as const;
      const Panels = Object.freeze({ Mobile: AdminShell });
      const view = <><A/><B/><C/><Panels.Mobile/><Shell railService="geo" /></>;`,
  });
  assert.equal(result.status, 0, result.stderr);
});
