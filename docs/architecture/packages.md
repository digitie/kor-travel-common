# 배포 단위와 공개 계약

- 정본 지위: 배포 단위의 이름, 경로, 채널, 공개 계약의 정본이다. export 목록과 정확한 의존성은 각 패키지의 `package.json`과 `pyproject.toml`이 정본이다.
- 마지막 갱신: 2026-12-25. 1.x 패키지에 맞췄다. 처음 설계는 [브리프](../plan/design-brief.md)와 [ADR-015](../adr/015-common-shared-systems-scope.md)에 있다.

## 1. 요약표

| 배포 단위 | 이름 | 경로 | 채널·태그 | 필요한 것 |
|---|---|---|---|---|
| tokens | `@kor-travel/tokens` | `packages/tokens` | GitHub Release `tokens-vX.Y.Z`, tgz와 `SHA256SUMS` | `theme.css`는 Tailwind v4 |
| ui | `@kor-travel/ui` | `packages/ui` | `ui-vX.Y.Z`, tgz와 `SHA256SUMS` | 같은 버전의 tokens, React 19. 차트를 쓰면 echarts와 motion |
| toast | `@kor-travel/toast` | `packages/toast` | `toast-vX.Y.Z`, tgz와 `SHA256SUMS` | React 19. 알림이 필요한 앱만 |
| py | 배포 이름 `kor-travel-common`, import `kortravelcommon` | `packages/py/kor-travel-common` | `py-vX.Y.Z`와 wheel | Python 3.12 이상. 나머지는 extras |
| 규칙 문서 | `docs/standards/*` | `docs/standards` | 버전 없음 | — |
| 템플릿 | `templates/*` | `templates` | 복사한 common 커밋을 앱이 적는다 | — |
| 레지스트리·도구 | `versions.json`, `tools/*`, `.github/workflows/*.yml` | 저장소 루트 | 앱의 CI가 태그나 SHA로 부른다. `@main`은 쓰지 않는다 | — |

npm과 PyPI에는 올리지 않는다. 위 이름은 파일 배포와 import에 쓰는 이름이며 공개 registry의 소유를 뜻하지 않는다([ADR-014](../adr/014-common-implementation-without-registry-publishing.md)). 세 npm 패키지는 같은 버전으로 함께 낸다. 앱은 정확한 파일과 해시로 고정한다. 내는 순서는 [release](../runbooks/release.md)에 있다.

## 2. `@kor-travel/tokens`

### 2.1 구성

| 파일 | 내용 | Tailwind |
|---|---|---|
| `tokens.css` | `--kt-*` 값의 정본. `:root`와 `.dark` | 없어도 됨 |
| `theme.css` | `tokens.css`를 포함하고 `kt-` 유틸리티를 만든다 | v4 |
| `radix.css`, `shadcn.css`, `shadcn-tailwind.css` | shadcn 이름을 의미 토큰에 잇는다 | v4 |
| `base.css`, `base.scoped.css` | 초점, 얇은 선, 움직임 줄이기. `scoped`는 `[data-kt-surface]` 안에서만 | 없어도 됨 |
| `dark-class.css`, `dark-media.css` | 어두운 화면을 켜는 두 방식 가운데 하나 | v4 |
| `font.css` | Pretendard | 없어도 됨 |
| `aliases/*` | 옛 이름을 `--kt-*`에 잇는다 | 없어도 됨 |
| `tokens.json`, `tokens.ts`, `tailwind-preset` | 정본에서 만든 생성물 | preset은 v3 |

쓰는 법은 [스타일 배포](style-delivery.md)에 있다.

### 2.2 공개 계약(SemVer 대상)

1.x에서도 파괴 변경을 minor로 낸다. 소비자가 버전 범위가 아니라 정확한 파일과 integrity를 고정하므로 저절로 올라가지 않는다. 대신 CHANGELOG의 해당 판에 `### Breaking`과 이관 절을 반드시 둔다. patch에는 파괴 변경을 넣지 않는다. rc 대신 발행 전에 앱 하나에서 시험한다([ADR-026](../adr/026-breaking-changes-ship-as-minor-in-1x.md)). 이 규칙은 UI, toast, Python에도 적용한다.

| 항목 | 파괴 | 파괴가 아님 |
|---|---|---|
| 토큰 이름과 뜻 | 이름을 바꾸거나 지움, 뜻을 바꿈. 지우기 전에 한 minor 동안 별칭을 둔다 | 이름 추가 |
| `kt-` 유틸리티 이름, 파일 경로 | 바꾸거나 지움 | 추가 |
| shadcn 별칭의 뜻 | 바꿈 | — |
| 프로필 이름(`admin`, `consumer`)과 admin 값 | 바꿈 | consumer는 이름만 정한다. 값은 앱이 정한다 |
| 기본값과 `.dark` 값 | — | 바꾸면 CHANGELOG에 적고 앞뒤 화면을 견준다 |
| 생성물의 구조 | 바꿈 | 값 갱신 |

## 3. `@kor-travel/ui`

### 3.1 구성

- ESM과 타입, Tailwind 클래스로 배포한다. `'use client'`와 `'use no memo'`를 그대로 둔다.
- 부품마다 따로 가져오는 경로가 있다. 표, 차트, 지도처럼 무거운 것은 루트에서 다시 내보내지 않는다. 경로 목록은 [`package.json`](../../packages/ui/package.json)의 `exports`, 쓰는 법은 [README](../../packages/ui/README.md)가 정본이다.
- 엔진은 shadcn/ui Radix다([ADR-017](../adr/017-shadcn-radix-shared-components.md)). 표는 `virtual-table` 하나다.
- 클래스는 `@kor-travel/ui/utils`의 `cn`으로 합친다.
- 부품의 엔진과 폼 라이브러리는 `dependencies`, tokens와 React는 peer다. 차트에 쓰는 echarts와 motion은 선택 peer다.

### 3.2 공개 계약(SemVer 대상)

| 항목 | 내용 | 파괴 판정 |
|---|---|---|
| 마크업 | `data-slot`, testid, 제목 구조, 화면 읽기 문구. 정본은 [ui-contract](../standards/ui-contract.md) | 바꾸면 minor와 이관 절 |
| prop 기본값 | [ui-contract](../standards/ui-contract.md)에 적은 값 | 기본값 변경 |
| variant와 size 이름 | Button 등의 이름 | 지우거나 뜻을 바꿈 |
| 키보드와 초점 | 창의 Escape, 첫 초점, 초점 되돌리기, 표와 탭의 키보드 이동 | 동작 변경 |
| CSS 연결 | `theme.css` import와 `@source` 한 줄, 화면별 CSS 파일 | 연결 방식 변경 |
| peer 버전 | React와 tokens의 정확한 버전 | 올리면 minor와 이관 절 |
| 운영 API의 타입 | Python의 `ops` 모델에서 만든 타입 | 필드를 지우거나 뜻을 바꿈 |

메뉴 구성, 라우트 권한, 인증 저장소, API 호출은 앱이 갖는다.

### 3.3 검사와 동봉 파일

common CI의 `frontend`가 형 검사, 단위 시험, 배포 파일 검사를 하고 [consumer-smoke](../../.github/workflows/consumer-smoke.yml)가 만든 파일을 앱처럼 설치해 본다. 배포 파일에는 `LICENSE`, `NOTICE`, `THIRD_PARTY_NOTICES.md`, `SHADCN_LICENSE`를 함께 넣는다.

## 4. `kor-travel-common`(Python)

### 4.1 구성

- 기본 설치에는 필수 의존성이 없다. 필요한 것은 extras로 고른다. 목록은 [`pyproject.toml`](../../packages/py/kor-travel-common/pyproject.toml), 모듈을 쓰는 법은 [README](../../packages/py/kor-travel-common/README.md)가 정본이다.
- 최상위 import는 프레임워크를 불러오지 않는다.
- 무엇을 넣고 넣지 않는지는 [backend-stack](../standards/backend-stack.md)과 [ADR-020](../adr/020-python-ui-scope-after-resurvey.md)이 정한다.

| extra | 쓰는 곳 |
|---|---|
| `web` | 로그인, 계정, 권한 같은 웹 계층 |
| `ops` | 운영 화면의 API와 동작 기록 |
| `dagster`, `daemon-pool`, `dagster-webserver`, `cron` | 일정, 실행 제어, Dagster 서버 |
| `http`, `grpc-health`, `prometheus`, `pg`, `yaml`, `secrets` | 작은 도구 |
| `feature`, `opening-hours`, `geo`, `geoip`, `reverse-address` | 장소와 주소 자료 |

### 4.2 공개 계약(SemVer 대상)

| 항목 | 파괴 판정 |
|---|---|
| `kortravelcommon.<module>`의 공개 함수, 클래스, 모델 필드. `_`로 시작하는 이름은 아니다 | 지우거나 서명을 바꿈 |
| 운영 API의 경로, 응답 필드, 오류 코드 | 지우거나 뜻을 바꿈. 필드 추가는 아니다 |
| 공용 표의 스키마 | 앱이 migration을 해야 하면 이관 절에 적는다 |
| 명령(`kor-travel-dagster-webserver`, `kor-travel-dagster-daemon`) | 이름이나 인자를 바꿈 |
| 쿠키, 서명, 저장된 비밀번호의 형식 | 이미 만든 값을 읽지 못하게 됨 |

인증 서버, 앱별 역할과 라우트 정책, 운영 비밀은 앱이 갖는다.

### 4.3 검사와 동봉 파일

common CI의 `python-package`가 시험, 빌드, 설치한 wheel의 import를 확인하고, PostgreSQL을 쓰는 시험을 따로 돌린다([CI 규약 §9](../standards/ci-deploy.md#9-common-자체-ci)). wheel에는 `LICENSE`, `NOTICE`, `THIRD_PARTY_NOTICES.md`를 함께 넣는다.

## 5. 규칙 문서

목록, 검사 도구, 예외를 적는 자리는 [규칙 문서 색인](../standards/README.md)에 있다. 규칙 ID는 다시 매기지 않는다. 없앤 규칙은 번호와 까닭만 남긴다.

## 6. 템플릿과 도구

복사해 쓰는 파일은 [templates](../../templates/README.md), 검사 도구는 [tools](../../tools/README.md), 앱이 부르는 workflow는 [ci-deploy](../standards/ci-deploy.md)에 있다. 복사한 파일은 앱의 것이 되고, workflow는 태그나 SHA로 고정해 부른다.
