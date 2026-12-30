# 프론트엔드 공통 라이브러리와 산출물 일치

2026-11-11 사용자 지시를 반영한다. 정확 버전과 프로필의 유일한 정본은 [versions.json](../../versions.json)의 axes·frontendPolicy다. [frontend-dependencies.json](../../frontend-dependencies.json)은 빌드 시 생성하고 CI에서 동일성을 검사한다. 세 패키지의 dependency-policy.json에는 각 패키지가 검사할 항목만 생성한다.

## 1.18.0 이관

2026년 12월 30일에 공지한 [T-025](../tasks/T-025-decouple-embedded-policy.md)의 전환 대상은 UI·tokens·toast다. 초기 계획의 0.x는 이미 발행한 1.x보다 낮아 세 패키지를 1.18.0에 맞춘다. 세 파일 중 앱에서 쓰는 것만 함께 교체한다. 새로 발행하는 경우에도 다음 순서를 적용한다.

1. 제작 커밋으로 만든 tarball의 SHA-256은 [제작 기록](../evidence/releases/ops-console-ui-1.18.0-catalog.md)과, SHA-512 기반의 SRI는 [중앙 카탈로그](../../frontend-artifacts.json)와 대조한다. 사용 중인 패키지의 원장과 lock을 갱신한다.
2. 앱에서 기존 `npm run check:dependencies`를 유지한다. 패키지 안의 검사는 자체 식별자와 직접 peer, 해당 배포물의 무결성을 다룬다.
3. 앱 CI에서는 카탈로그 병합 커밋의 40자 SHA로 중앙 검사를 고정한다. 중앙 검사가 전체 버전과 소스, UI 의존성 정책을 확인한다. 내장 검사만으로 통과시키지 않는다.
4. 문제가 있으면 중앙 검사 핀과 앱에 저장한 파일, 원장, lock을 이전 묶음으로 되돌린다.

기존 일곱 프론트의 package.json에서 유지하는 명령은 다음과 같다. 주석의 각 디렉터리에서 실행한다. Geo, Concierge, Forest의 관리 화면과 Forest 웹에서도 해당 앱이 정의한 같은 npm 명령을 확인했다.

```bash
# pinvi/apps/web
node "$(node -p "require.resolve('@kor-travel/ui/check-dependencies.mjs')")" --lock ../../package-lock.json --workspace apps/web --artifacts common-artifacts.json --source "app/(admin)" --source components/admin && node scripts/check-common-ui.mjs
# pinvi/apps/mobile
node "$(node -p "require.resolve('@kor-travel/tokens/check-dependencies.mjs')")" --profile mobile --lock ../../package-lock.json --workspace apps/mobile --artifacts common-artifacts.json --source app --source components
# map/packages/kor-travel-map-admin/frontend
node ../../../node_modules/@kor-travel/ui/check-dependencies.mjs --lock ../../../package-lock.json --workspace packages/kor-travel-map-admin/frontend --artifacts common-artifacts.json --source src
# weather/packages/kor-travel-weather-admin/frontend
node node_modules/@kor-travel/ui/check-dependencies.mjs --lock package-lock.json --artifacts common-artifacts.json --source app --source components --source lib
# transport/frontend
node node_modules/@kor-travel/ui/check-dependencies.mjs --lock package-lock.json --workspace "" --artifacts common-artifacts.json --source src
# transport/packages/kor-travel-transport-admin/frontend
node node_modules/@kor-travel/ui/check-dependencies.mjs --lock package-lock.json --workspace "" --artifacts common-artifacts.json --source app --source components --source lib --source ../../../frontend/src
# docker-manager/frontend
node node_modules/@kor-travel/ui/check-dependencies.mjs --lock package-lock.json --workspace "" --artifacts common-artifacts.json --source src
```

## 필수 사용과 범위

Geo·Map·Weather·Concierge·Docker Manager·Pinvi 웹/관리자·Transport 웹/관리 UI가 대상이다. Pinvi 모바일은 NativeWind5 RC와 대응 스타일 엔진을 통해 Tailwind4를 적용하며 DOM용 UI는 설치하지 않는다. 앱의 도메인 의존성 목록을 강제로 같게 만들지는 않지만, 공통 사용 가능한 기능은 같은 구현과 버전으로 채택한다.

공통 컴포넌트는 shadcn/ui Radix, 표는 TanStack Table9·Virtual3의 VirtualTable이다. React Hook Form·Zod는 입력 등록과 검증에, Zustand는 실제 화면 상태에 적용한다. 기본 로그인은 인스턴스별 저장소를 사용하고 비밀번호를 전역 상태에 넣지 않는다. 권한·API·인증 저장소는 앱 소유다. Radix가 내부적으로 사용하는 Floating UI는 전이 의존성이며 앱에서 별도 overlay 엔진을 직접 구현하지 않는다.

Radix FocusScope의 초기패널 Shift+Tab과 disabled fieldset 상속 결함은 원본 수정1.3.1+kortravel.fix.2의 단일 배포물로 적용한다. 웹의 직접 file 의존성·root override는 엔진을 같은 bytes로 공급하는 예외이며 앱에서 개별 Radix를 import하는 예외가 아니다. patchedRadixPackages의 각 이름은 공식 scoped 이름·exact 축·artifact 목록과 연결되어야 하고 잘못된 설정은 생성 전에 거부한다. [고정 출처·빌드·라이선스](../../vendor/README.md)를 따른다.

지도는 maplibre-vworld-react GitHub의 정확 커밋에서 core/web/RN을 빌드한다. 이동하는 main 참조와 개발자별 재포장은 배포 참조로 사용하지 않는다. 라이브러리의 재현된 결함은 원 저장소에서 수정·검증한 후 같은 산출물을 소비한다.

### 선택형 공통 차트·애니메이션

Weather·Transport가 함께 사용하는 `echarts`·`motion`도 정확 버전 정본에 포함한다. 두 패키지는 web/mobile 프로필의 필수 목록에 추가하지 않는다. 사용하는 앱의 선언·lock·실제 설치본을 같은 정본으로 검사하며, 사용하지 않는 앱에 설치를 요구하지 않는다. 아래 자동 생성 표가 버전의 정본을 따른다.

2026-11-13 공식 npm registry의 `echarts/latest`·`motion/latest`를 확인했다. 별도 기능에서 들어온 Motion의 이전 패치는 소비자별 PR에서 정렬한다. 중앙 검사 코드와 정책을 적용할 소비 workflow는 같은 최종 Common 병합 SHA를 `uses`와 `common-ref` 양쪽에 고정한다. 소비자 코드·lock·CI 갱신과 실제 이미지·운영 수용은 각각 확인한다.

이미 릴리스한 C11 UI·tokens·외부 라이브러리 산출물은 그대로 유지한다. 선택형 정책 추가를 이유로 같은 공개 버전을 다른 bytes로 재배포하지 않는다. 이번 변경은 중앙 버전 정책·규약이며 공통 컴포넌트 API나 CSS 변경이 아니다.

## 버전 표

다음 표는 versions.json에서 자동 생성하며 JSON 정책과 함께 CI에서 동일성을 검사한다.

<!-- frontend-library-versions:start -->

| 라이브러리 | 정확 버전 |
|---|---|
| @axe-core/playwright | 4.14.1 |
| @hookform/resolvers | 7.0.25 |
| @kor-travel/toast | 1.19.0 |
| @kor-travel/tokens | 1.19.0 |
| @kor-travel/ui | 1.19.0 |
| @next/eslint-plugin-next | 16.5.3 |
| @playwright/test | 1.66.1 |
| @radix-ui/react-focus-scope | 1.3.1+kortravel.fix.2 |
| @tailwindcss/postcss | 4.3.5 |
| @tanstack/react-query | 5.108.9 |
| @tanstack/react-table | 9.3.5 |
| @tanstack/react-virtual | 3.15.4 |
| @testing-library/dom | 10.4.2 |
| @testing-library/jest-dom | 8.0.0 |
| @testing-library/react | 16.3.3 |
| @testing-library/user-event | 14.6.15 |
| @types/node | 26.6.12 |
| @types/react | 19.3.4 |
| @types/react-dom | 19.3.0 |
| @vitejs/plugin-react | 6.4.0 |
| autoprefixer | 10.7.1 |
| class-variance-authority | 0.7.1 |
| clsx | 2.1.1 |
| echarts | 6.1.0 |
| eslint | 10.17.0 |
| eslint-config-next | 16.5.3 |
| eslint-import-resolver-typescript | 4.4.6 |
| eslint-plugin-import-x | 4.20.4 |
| eslint-plugin-jsx-a11y-x | 0.2.1 |
| eslint-plugin-react-dom | 5.30.9 |
| eslint-plugin-react-hooks | 7.1.1 |
| eslint-plugin-react-x | 5.30.9 |
| jsdom | 31.3.0 |
| lightningcss | 1.33.0+nativecss.fix.4 |
| lucide-react | 1.95.0 |
| maplibre-gl | 6.23.1 |
| motion | 15.0.3 |
| nativewind | 5.0.0-rc.1 |
| next | 16.5.3 |
| next-intl | 4.17.4 |
| openapi-typescript | 7.13.0 |
| postcss | 8.5.35 |
| pretendard | 1.3.9 |
| radix-ui | 1.8.1 |
| react | 19.3.1 |
| react-doctor | 0.9.23 |
| react-dom | 19.3.1 |
| react-hook-form | 7.94.0 |
| react-native | 0.88.1 |
| react-native-css | 3.1.0-rc.1 |
| recharts | 3.11.3 |
| shadcn | 4.24.1 |
| sharp | 0.35.6 |
| sonner | 2.0.8 |
| tailwind-merge | 3.7.3 |
| tailwindcss | 4.3.5 |
| tw-animate-css | 1.5.0 |
| typescript | 6.0.3 |
| typescript-eslint | 8.77.0 |
| undici | 8.14.1 |
| vite | 8.4.5 |
| vite-tsconfig-paths | 6.1.1 |
| vitest | 5.1.2 |
| vworld-map-core | 1.2.0 |
| vworld-map-rn | 1.2.0 |
| vworld-map-web | 1.2.0 |
| zod | 4.6.7 |
| zustand | 5.1.1 |

<!-- frontend-library-versions:end -->

TypeScript는 OpenAPI 생성기와 typescript-eslint가 받는 범위 안에서 고르고, Node 타입은 실행하는 Node의 주 버전에 맞춘다. 값은 위의 표에 있다. NativeWind RC는 사용자 승인에 따른 것으로 대응 엔진과 함께 고정한다. stable로 표시하지 않는다.

Pinvi 모바일의 Expo SDK58 패치 버전은 해당 앱의 `apps/mobile/package.json`과 workspace lock이 정본이다. 앱의 `check-mobile-styling.mjs`가 지원하는 Expo 항목의 선언·lock을 대조하고, 나머지 SDK 구성은 명시적인 선언·lock과 CI의 필수 Expo Doctor로 호환성을 검증한다. Expo 계열은 이 문서의 중앙 정확 버전 목록에 포함되지 않으며 웹 앱에 설치를 요구하지 않는다. React Doctor는 별개의 검사이므로 한쪽 성공으로 다른 쪽 실패를 대체하지 않는다. 실기기·EAS·스토어 검증도 이 검사 결과로 대신하지 않는다. SDK 패치만으로 동결된 공통 UI·tokens·VWorld·CSS compiler 산출물을 다시 배포하거나 같은 버전의 bytes를 바꾸지 않는다.

## 선택형 공통 Toast

`@kor-travel/toast`는 웹 알림이 필요한 앱만 설치한다. Radix Toast namespace를 그대로 공개하며 알림 만료·일시정지·포커스·swipe·접근성을 자체 재구현하지 않는다. 기존 C11 UI·tokens 산출물은 그대로 두고 새 선택형 패키지의 버전·SRI만 원장에서 검증한다. 사용하지 않는 앱과 모바일에 추가하지 않는다.

## CSS compiler의 공통 bytes

Lightning CSS는 웹과 모바일 모두 필수인 **빌드/개발 의존성**이다. runtimeRequired에는 넣지 않는다. 승인한 stable SemVer의 build metadata를 포함한 전체 문자열과 단일 vendor SHA512를 대조하며, metadata가 다른 같은 기본 버전도 같은 후보로 취급하지 않는다. 원본 수정과 라이선스/소스 동봉은 [vendor 고지](../../vendor/README.md)를 따른다.

앱 root나 모바일 workspace가 같은 물리 파일을 공유할 수 있다. file:vendor/...뿐 아니라 file:apps/web/vendor/...와 file:../web/vendor/...도 허용한다. 대상은 lock 루트 내부의 vendor 디렉터리와 정규 산출물 파일명이어야 한다. 절대 경로·루트 밖 경로·밖으로 나가는 symlink는 거부하며, 파일·원장·lock·중앙 SHA512 검증은 유지한다. 해당 앱이 실제로 참조하는 개발 그래프의 중첩 Lightning CSS도 같은 버전/bytes여야 한다. 앱에서 도달한 linked workspace의 devDependencies도 빌드 그래프에 포함한다. registry 패키지 자체의 개발 의존성과 연결되지 않은 다른 workspace의 설치본은 현재 앱 설치 그래프에 섞지 않는다.

common root와 실제 Next smoke/example의 설치 정의도 같은 tarball과 root override를 사용한다. 새 패키지 설치 전에 준비 스크립트가 생성 vendor를 복사하며 CI 경로에서도 이를 보존한다. 소비자별 로컬 재빌드/재포장으로 동일 버전의 다른 bytes를 만들지 않는다.

## CSS와 글꼴

웹은 Tailwind4, tokens/theme.css, tokens/radix.css, tokens/font.css를 가져오고 UI dist를 Tailwind source에 포함한다. radix.css는 공통 부품의 Tailwind 어휘를 의미 토큰에 연결하고 공식 shadcn 상태 variant를 포함하는 선택형 bridge다. [공식 eject 절차](https://ui.shadcn.com/docs/changelog/2026-05-shadcn-eject)에 따라 CSS 원문·MIT 고지를 동봉하여 CLI 전체를 실행 의존성으로 넣지 않는다. 앱의 지역 색상은 그 뒤 같은 의미 토큰을 오버라이드한다. Pretendard는 로컬 자산을 제공하며 모바일은 네이티브 font loader로 실제 파일을 로드한다. CSS import만으로 모바일 글꼴이 적용되었다고 보지 않는다.

## 검사와 갱신

웹은 @kor-travel/ui/check-dependencies.mjs, 모바일은 @kor-travel/tokens/check-dependencies.mjs를 check:dependencies 및 CI에서 실행한다. --profile mobile, --package, --lock, --workspace로 대상 frontend를 지정하고 --artifacts common-artifacts.json을 반드시 전달한다. 필수 직접 의존성·정확 선언·workspace lock의 실제 버전·공통 파일과 원장 및 lock SHA512가 다르면 실패한다.

중앙 reusable CI([`frontend-consumer-guard.yml`](../../.github/workflows/frontend-consumer-guard.yml))는 [ADR-019](../adr/019-frontend-policy-guard-model.md)를 따른다. 검사 코드·비교할 정책 데이터(`versions.json`·`frontend-dependencies.json`·`frontend-artifacts.json`)·Node/npm 도구 축을 모두 호출자가 고정한 `common-ref` 커밋에서 읽고 common main은 checkout하지 않는다. 호출 SHA와 `common-ref`는 같은 40자리 값이어야 하며 다른 저장소의 호출에서는 guard가 이를 확인한다. guard 자신의 Node는 그 ref의 `.nvmrc`, npm은 `axes.npm.recommended`로 고른다. 소비자의 선언·tarball 파일명·lock·원장과 Node/npm 선언은 자기 `common-ref`의 정책·정본과 정확히 같아야 하고 다르면 실패한다. 앱이 vendor 파일·원장·lock을 함께 바꿔 자체 검사만 통과하는 차이도 차단한다. 루트뿐 아니라 실제 런타임·빌드와 도달한 linked workspace 개발 그래프의 모든 공통 산출물 복사본을 version/integrity로 검사한다. 무관 workspace와 설치되지 않은 registry 개발 그래프는 제외한다. 로컬 검사에서는 --canonical 경로를 추가해 같은 검증을 실행할 수 있다.

최신 정본과의 차이는 실패가 아니라 주간 지연 보고([`frontend-guard-lag-report.yml`](../../.github/workflows/frontend-guard-lag-report.yml), exit 0)로 본다. 수렴은 소비자가 호출 SHA와 `common-ref`를 함께 올리는 PR로 일어나며, 그 PR에서 새 ref의 정책·산출물·Node/npm에 맞춘다. 옛 판(`55a921b`·`97f8ed9`·`9e16393`)은 바뀌지 않고 계속 main을 읽으므로, 그 판을 호출하는 소비자가 남아 있는 동안 main의 정책 값이나 Node/npm 축을 바꾸는 변경은 그들을 당일 실패시킨다(ADR-019 결정 5).

소스 경로는 --source를 반복 지정하거나 앱의 src/app/components/lib에서 자동 검색한다. 소스가 없으면 실패한다. 개별 table/Table 마크업과 Base UI/Floating UI 직접 구현의 재도입도 검사한다. 동적 마크업까지 증명하는 정적 분석기는 아니므로 공개 API 계약 시험과 코드 리뷰를 함께 유지한다.

갱신은 registry와 peer 확인 → 정본 변경 → 공통 구현·테스트 → 단일 pack·원장 생성 → 소비자 동일 bytes 적용·lock 갱신 → 앱 검증 → 같은 불변 커밋 기준의 독립 리뷰2인 → PR CI·머지 → 새 이미지 빌드·배포·동작 확인 순서다. 릴리스된 같은 버전에 다른 bytes를 덮어쓰지 않는다.

## 현재 수용 상태

공통 C11 구현과 7개 소비 앱의 주 이관 PR은 독립 리뷰·정확 CI 후 머지했다. 배포 수용은 앱마다 별도로 확인한다. 최종 source commit·산출물 해시·앱별 테스트·리뷰·PR·이미지 digest·배포 결과는 Geo의 단일 통합 보고서에서 기록한다.

옛 private mono-root인 maplibre-vworld-react 직접 설치를 모든 프로필에서 금지한다. 기존 source AST 검사도 정본 forbidden 목록의 정확한 package root와 / 하위 경로 import를 거부한다. 지도는 공개 core/web/RN 배포물을 사용하며 node_modules/maplibre-vworld-react/packages/* source alias로 되돌리지 않는다.

정적 모듈 경로 검사는 JS/TS·JSX/TSX·MJS/CJS·MTS/CTS에서 import, 재export, 외부 TS import, 타입 import와 리터럴 import()/require()를 동일하게 대조한다. 금지 이름의 정확 root 또는 root 뒤 / 경로를 거부하고 인접한 다른 패키지 이름은 허용한다. 설명 문자열과 주석을 모듈 로딩으로 오인하지 않는다.
