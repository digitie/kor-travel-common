# 프론트엔드 스택 규약

- 정본 지위: 프론트엔드 앱의 구성 파일, 품질 검사, CSS 진입점, 금지 사항의 정본이다. [규칙 문서 색인](README.md)에 속한다.
- 정확한 버전과 필수 라이브러리는 [라이브러리 규약](frontend-libraries.md)과 [versions.json](../../versions.json), 토큰은 [design-tokens](design-tokens.md), 부품의 계약은 [ui-contract](ui-contract.md)가 정본이다. 여기에는 버전 값을 적지 않는다.
- 마지막 갱신: 2026-12-25. 1.x 패키지와 앱의 지금 구성에 맞췄다. 처음 조사는 [버전](../survey/cross/version-matrix.md), [화면 부품](../survey/cross/ui-components.md), [토큰](../survey/cross/design-tokens.md) 문서에 있다.

## 1. 표준 스택

**FS-1 (MUST)** 프론트엔드 앱은 아래 축을 쓴다.

| 축 | 표준 | 비고 |
|---|---|---|
| Node / npm | 정확한 버전 하나와 `package-lock.json` v3 | [ADR-018](../adr/018-exact-node-npm-build-toolchain.md): engines, packageManager, selector, 실행하는 CLI가 같아야 한다 |
| 프레임워크 | Next.js App Router + React 19 | |
| 언어 | TypeScript | typescript-eslint와 OpenAPI 생성기가 받는 범위 안에서 올린다 |
| 스타일 | Tailwind CSS v4 + `@tailwindcss/postcss` | §4 |
| 부품 | `@kor-travel/ui`(shadcn/ui + Radix) | [ADR-017](../adr/017-shadcn-radix-shared-components.md) |
| 표·가상화 | `@kor-travel/ui/virtual-table` | 앱이 표를 따로 만들지 않는다 |
| 데이터·폼·상태 | `@tanstack/react-query`, `react-hook-form` + `@hookform/resolvers` + `zod`, `zustand` | 쓰는 앱만 |
| 지도 | `vworld-map-core`·`vworld-map-web` + `maplibre-gl` | 옛 `maplibre-vworld-react` 직접 설치는 금지한다 |
| 검사 | ESLint flat config + typescript-eslint | §3.4 |
| 시험 | Vitest + Testing Library + jsdom, Playwright | §8 |
| 타입 생성 | `openapi-typescript` | [openapi](openapi.md) |

PinVi 모바일은 NativeWind와 그에 맞는 CSS 엔진을 쓴다. DOM용 UI는 설치하지 않는다.

## 2. 저장소 배치

**FS-2 (SHOULD)** 프론트엔드 루트에 다음 파일을 둔다. common은 조각을 따로 배포하지 않는다. §3의 값을 그대로 적는다.

| 파일 | 역할 |
|---|---|
| `package.json` | 표준 이름의 scripts(§6), `engines`, `packageManager` |
| `components.json` | shadcn CLI를 쓰는 앱만(§3.1) |
| `postcss.config.mjs` | §3.2 |
| `tsconfig.json` | §3.3 |
| `eslint.config.mjs` | §3.4 |
| `vitest.config.ts`, `playwright.config.ts` | §8 |
| `app/globals.css` 또는 `src/app/globals.css` | Tailwind 진입점(§4) |

## 3. 구성 파일

### 3.1 `components.json`

**FS-3 (SHOULD)** 부품은 `@kor-travel/ui`에서 가져온다. shadcn CLI로 앱만의 부품을 더하는 앱은 `style: "radix-nova"`, `baseColor: "neutral"`, `cssVariables: true`를 쓰고 `tailwind.config`는 빈 문자열로 둔다. `base-nova`를 적은 앱은 CLI로 새 부품을 받기 전에 바꾼다. 그대로 받으면 Base UI 코드가 들어온다.

### 3.2 `postcss.config.mjs`

**FS-4 (MUST)** 플러그인은 `@tailwindcss/postcss` 하나다. `autoprefixer`는 두지 않는다. Next 안의 `postcss`는 `overrides`로 공통 버전에 맞춘다.

### 3.3 `tsconfig.json`

**FS-5 (MUST)** `strict: true`, `moduleResolution: "bundler"`, `isolatedModules: true`를 쓴다. `target`은 `ES2022`를 권한다. `jsx`는 Next가 정하는 값을 따른다.

새 앱은 `noUncheckedIndexedAccess`, `noImplicitOverride`, `noFallthroughCasesInSwitch`도 켠다(SHOULD). `@kor-travel/ui`는 `noUncheckedIndexedAccess`를 켜고 검사한다. 시험과 설정 파일을 앱의 `tsconfig.json`에서 뺐으면 따로 검사하는 `tsconfig`를 두고 `type-check`에서 함께 돌린다.

### 3.4 `eslint.config.mjs`

**FS-6 (MUST)** flat config만 쓴다. `eslint-config-next` 묶음 대신 플러그인을 직접 고른다.

| 플러그인 | 수준 |
|---|---|
| `@next/eslint-plugin-next`, `typescript-eslint`, `eslint-plugin-react-hooks`, `eslint-plugin-jsx-a11y-x` | MUST |
| `eslint-plugin-import-x`, `eslint-plugin-react-x`, `eslint-plugin-react-dom` | SHOULD |

- `lint`는 경고도 실패로 본다(`--max-warnings 0`).
- 검사를 끄는 주석에는 까닭을 적는다.
- `.next`, `node_modules`, 생성한 타입 파일은 뺀다.
- 금지한 클래스는 `tools/ux_lint.py`가 판정한다. ESLint 규칙은 편집 중에 미리 보는 보조다.

공용 ESLint 조각은 만들지 않는다. 앱마다 플러그인 조합과 예외가 달라 공용 파일로 묶어도 줄어드는 것이 적다(2026-12-25).

## 4. Tailwind v4와 CSS 진입점

**FS-7 (MUST)** 진입 CSS는 다음 순서를 따른다. 경로는 CSS 파일의 자리에 맞춘다.

```css
@import "tailwindcss";
@import "tw-animate-css";
@import "@kor-travel/tokens/font.css";       /* Pretendard를 쓰는 앱 */
@import "@kor-travel/tokens/theme.css";
@import "@kor-travel/tokens/radix.css";
@import "./palette.css";                      /* 앱의 색 */
@import "@kor-travel/ui/map-controls.css";    /* 쓰는 화면의 CSS만 */
@source "../node_modules/@kor-travel/ui/dist";
```

| 규칙 | 내용 |
|---|---|
| FS-7.1 `@source` | `@kor-travel/ui/dist`를 꼭 넣는다. 빠지면 공통 부품의 클래스가 만들어지지 않는다. 자동 탐지를 끈 앱(`source(none)`)은 자기 폴더도 모두 적는다 |
| FS-7.2 `@config` | 새로 쓰지 않는다. 남아 있는 앱은 같은 이름의 유틸리티를 `@config`와 `@theme` 두 곳에 두지 않는다 |
| FS-7.3 `@theme inline`과 `@theme` | `var()`를 참조하는 색, 둥글기, 간격은 `@theme inline`, 글자 크기는 `@theme`에 둔다(TK-5). 앱이 `theme.css`의 이름을 다시 정의하지 않는다 |
| FS-7.4 `dark` variant | `.dark` 선택자와 `prefers-color-scheme` 가운데 하나만 선언한다 |
| FS-7.5 `@utility` | 앱이 만드는 유틸리티에는 앱의 접두를 붙인다. `kt-`는 common만 쓴다 |
| FS-7.6 preflight | 켠다 |
| FS-7.7 앱 고유 CSS | 공통 부품으로 바꾸지 않는 CSS는 `@layer components`나 CSS module에 두고 토큰만 참조한다 |
| FS-7.8 전역 요소 규칙 | `button`, `button:hover`, `input` 같은 요소 선택자와 `.button`, `.danger` 같은 범용 클래스를 layer 밖에 두지 않는다. layer 밖의 규칙은 모든 유틸리티를 이겨 공통 `Button`의 테두리와 초점 표시 위에 겹친다. 요소 기본값은 `@layer base`에 `font: inherit` 정도만 두고 hover, active, focus, disabled, border는 넣지 않는다. 초점 표시는 공통 `Button`이 UX-G9.1대로 그리므로 앱에서 `outline-solid`, `focus-visible:ring-0`이나 다른 outline 클래스를 더하지 않는다 |

CSS 파일마다의 뜻은 [스타일 배포](../architecture/style-delivery.md)에 있다.

## 5. `kt-` 이름과 `cn`

**FS-8 (MUST)** `@kor-travel/ui` 안의 클래스는 토큰에 묶인 이름만 쓴다. `kt-` 유틸리티와, `radix.css`가 의미 토큰에 이어 주는 shadcn 이름(`bg-background`, `text-muted-foreground` 등), Tailwind의 배치 유틸리티다. 색 값, 팔레트 이름(`bg-red-500`), 앱의 이름은 쓰지 않는다. 앱은 자기 별칭을 더할 수 있다.

**FS-9 (MUST)** 클래스를 합칠 때는 `@kor-travel/ui/utils`의 `cn`을 쓴다. 앱이 자기 Tailwind 그룹을 등록해야 하면 같은 파일의 `createClassMerger`에 `extendTailwindMerge`로 만든 함수를 넘긴다. npm의 `cn` 패키지는 쓰지 않는다.

## 6. 품질 검사

**FS-10 (MUST)** 앱의 `package.json`은 다음 이름을 쓰고 CI도 같은 이름을 부른다.

| script | 하는 일 | 수준 |
|---|---|---|
| `lint` | `eslint . --max-warnings 0` | MUST |
| `type-check` | `next typegen && tsc --noEmit`과 시험·설정 파일의 검사 | MUST |
| `test` | `vitest run` | MUST |
| `build` | `next build` | MUST |
| `test:e2e` | `playwright test` | SHOULD |
| `check:dependencies` | [공통 의존성 검사](frontend-libraries.md#검사와-갱신) | MUST |
| `gen:types` / `gen:types:check` | 타입 생성과 커밋한 파일의 대조 | 타입을 생성하는 앱은 MUST |

- 시험이 하나도 돌지 않았거나 건너뛴 것을 통과로 세지 않는다.
- 버전, 대비, UX 검사는 [`tools/`](../../tools/README.md)의 도구를 CI에서 부른다. 부르는 법은 [ci-deploy](ci-deploy.md)에 있다.

## 7. 글꼴

**FS-11 (SHOULD)** 본문 글꼴은 Pretendard다. `@kor-travel/tokens/font.css`나 `pretendard` 패키지의 CSS를 불러온다. 불러오지 않는 글꼴을 글꼴 목록의 맨 앞에 두지 않는다. 모바일 앱은 네이티브 방식으로 글꼴 파일을 불러온다.

## 8. 시험

**FS-12 (MUST)** 단위 시험은 Vitest, Testing Library, jsdom으로 쓴다.

| 항목 | 규칙 |
|---|---|
| 브라우저 시험 | API를 흉내 낸 시험과 실제 서버에 붙는 시험을 설정 파일로 나눈다. 실제 서버 시험은 병합의 필수 조건으로 두지 않는다 |
| 공통 부품을 찾는 법 | 역할과 이름으로 찾는다. 안 되면 [ui-contract](ui-contract.md)에 적힌 `data-slot`을 쓴다 |
| 폭 | 검사할 폭은 [responsive-web](responsive-web.md)을 따른다 |
| 시간대 | 날짜가 보이는 시험은 시간대를 고정한다 |

## 9. 지시문과 React Compiler

**FS-13 (MUST)** 브라우저에서 도는 파일은 `'use client'`로 시작한다. React Compiler를 끄는 `'use no memo'`는 까닭을 적은 파일에만 둔다. 공통 패키지는 두 지시문을 그대로 배포하고 빌드에서 확인한다. `eslint-plugin-react-hooks`의 Compiler 규칙은 끄지 않는다.

## 10. 금지 사항

**FS-14 (MUST)** 다음은 하지 않는다.

1. `@main`, 브랜치, `latest`로 패키지를 설치하지 않는다.
2. `shadcn`, `postcss`, `@tailwindcss/postcss`를 `dependencies`에 두지 않는다. `devDependencies`에 둔다.
3. npm `cn` 패키지, `autoprefixer`, `.eslintrc*`를 쓰지 않는다. 새 앱에 `tailwind.config.*`를 만들지 않는다.
4. `@kor-travel/ui` 안에서 앱의 이름이나 색 값을 쓰지 않는다.
5. 앱에서 Base UI, Floating UI, 개별 Radix 패키지를 직접 import하지 않는다. 표 마크업을 새로 만들지 않는다.
6. `overflow-x: hidden`으로 넘침을 가리지 않는다. 임의의 breakpoint, `text-[Npx]`, `z-[N]`을 쓰지 않는다([ux-guide](ux-guide.md), [responsive-web](responsive-web.md)).
7. 생성한 파일을 손으로 고치지 않는다.
8. 실행하지 않은 검사를 통과로 적지 않는다. `NOT_RUN(사유)`로 적는다.
