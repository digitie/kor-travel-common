# kor-travel-common 컨테이너 베이스 이미지 권장안

이 문서는 [규칙 문서 색인](README.md)에 속한 표준 문서로, 8개 소비 저장소의 **운영 컨테이너 이미지가 어떤 베이스에서 출발하고 어떻게 빌드하면 좋은지**를 정한다. 정본 지위: **권장안(SHOULD 이하, 강제 없음)**. 조사 원자료(저장소별 Dockerfile 판독·geo API slim 판정·위험·검증 항목)는 [T-510](../tasks/T-510-container-base-image-uniformity.md)이 갖고, 이 문서는 그 결론을 앱 팀이 바로 쓸 수 있는 형태로 정리한다. 확정 task: T-510. 마지막 갱신: 2026-12-21.

> **강제하지 않는다.** common은 앱 Dockerfile의 `FROM`을 검사하거나 막지 않으며, 검사 도구·`enforce` 승격·`versions.json` 강제 축을 두지 않는다. 앱은 다음에 Dockerfile을 손볼 때 이 권장을 기본값으로 삼고, 다르게 남길 때는 이유를 한 줄 적는다(§10).

## 목차

1. [지위와 적용 범위](#1-지위와-적용-범위)
2. [왜 통일을 권장하는가](#2-왜-통일을-권장하는가)
3. [권장 베이스](#3-권장-베이스)
4. [digest 고정 방법과 갱신 절차](#4-digest-고정-방법과-갱신-절차)
5. [배포판·버전 선택 근거](#5-배포판버전-선택-근거)
6. [이미지 구성 원칙 — 다단계·non-root·런타임 최소 패키지](#6-이미지-구성-원칙--다단계non-root런타임-최소-패키지)
7. [QEMU(arm64) 빌드 가이드](#7-qemuarm64-빌드-가이드)
8. [앱별 현황과 개선 항목](#8-앱별-현황과-개선-항목)
9. [도입 순서](#9-도입-순서)
10. [예외 사유 기록 방법](#10-예외-사유-기록-방법)
11. [FAQ](#11-faq)
12. [관련 문서](#12-관련-문서)

## 1. 지위와 적용 범위

### 1.1 지위

- 2026-12-18 소유자 결정으로 베이스 이미지 통일은 **권장안**이다. 이 문서의 모든 항목은 [규칙 수준 어휘](README.md#3-규칙-수준-어휘)의 SHOULD 또는 MAY이며, 위반은 리뷰 의견(P3)일 뿐 CI 실패가 아니다.
- [versions](versions.md) §2의 "배포판·libc는 앱별로 보존하며 중앙 레지스트리는 공통 digest 값을 강제하지 않는다"는 그대로 유효하다. 이 권장안은 강제하지 않고 기본 선택지를 알릴 뿐이라 그 문장과 충돌하지 않는다.
- **ADR은 두지 않는다.** 나중에 권장을 필수(MUST)로 바꾸거나 검사기로 막기로 하면 그때 ADR을 쓰고 versions §2·[ci-deploy](ci-deploy.md) §7을 함께 고친다.
- 형식 규칙인 ci-deploy §7 CI-35(`<image>:<tag>@sha256:<digest>` 병기)는 이 문서와 별개로 원래 지위 그대로다. 이 문서는 **값**을 권장하고, CI-35는 **형식**을 정한다.

### 1.2 적용 범위

| 대상 | 적용 | 비고 |
|---|---|---|
| 앱 운영 이미지(API·Dagster code server·dagster-host·worker·ETL·MCP) | 적용 | Python 베이스 |
| 앱 웹 이미지(Next.js frontend·admin·UI) | 적용 | Node 베이스 |
| gateway·reverse proxy(nginx) | 적용 | nginx 베이스 |
| 복사 전용 도구 단계(`uv`) | 적용 | 런타임에 남지 않음 |
| DB·캐시·오브젝트 스토어(postgis·postgres·valkey·RustFS) | 범위 밖 | DB는 versions의 별도 트랙 |
| 시험 전용 이미지(Playwright 등) | 범위 밖 | 운영 이미지가 아님 |
| 레지스트리 도입 | 범위 밖 | Manager ADR-58 재검토 조건(호스트 셋 이상) |

## 2. 왜 통일을 권장하는가

- **arm64 빌드 비용.** odroid(arm64)용 이미지는 운영 박스 빌드 금지(Manager ADR-67, 2026-11-24) 이후 개발 PC(WSL)에서 QEMU 에뮬레이션으로 빌드한다. 에뮬레이션은 느리고 메모리를 많이 쓴다(geo API arm64 빌드 약 40분, 2026-10-15 QEMU OOM 기록).
- **캐시를 나눠 쓰지 못한다.** 2026-12-18 기준 Python 이미지는 전부 CPython 3.12인데 베이스가 다섯 갈래(`f77ac9e4`·`7a8b4750`·`5e2bdb1b`·tag 없는 `57cd7c3a`·tag만), Node는 전부 26.13.1인데 alpine·bookworm-slim 두 갈래다. 같은 buildx builder 안에서도 베이스 레이어와 그 위 cache가 저장소마다 따로 생긴다.
- **보안·운영 추적.** Debian 릴리스가 trixie(Python)와 bookworm(Node glibc) 둘이고 nginx도 alpine·bookworm·digest 유무가 섞여 CVE 추적과 apt 패키지 이름이 갈린다.
- **복제된 설치 블록.** PGDG `postgresql-client-18` 설치 블록이 geo 둘·transport·PinVi api 네 곳에 거의 같은 문장으로 복제돼 있다.

통일로 기대하는 효과는 측정으로만 주장한다(§9 측정 항목). 개선이 측정되지 않으면 선택 항목(§7.7 사전 빌드 베이스)의 근거로 쓰지 않는다.

## 3. 권장 베이스

| 키 | 권장 이미지 | 쓰는 단계 | 근거 요약 |
|---|---|---|---|
| `python-runtime` | `python:3.14-slim-trixie@sha256:<multi-arch index digest>` | Python 이미지의 builder·runtime **둘 다** | slim + 다단계로 full 이미지를 대신한다. trixie는 GDAL 3.10(geo `gdal>=3.8` 충족) |
| `node-runtime` | `node:26.15.1-trixie-slim@sha256:<multi-arch index digest>` | Node 이미지 전 단계 | Python과 같은 Debian 릴리스·glibc. native npm 모듈 호환 위험이 가장 낮다 |
| `nginx` | `nginx:<안정 줄>-alpine@sha256:<multi-arch index digest>` | gateway | Debian 패키지 모듈이 필요한 곳(PinVi geoip2)만 Debian 패키지 조합(§10 예외 기록) |
| `uv` | `ghcr.io/astral-sh/uv:0.14.0@sha256:63f07325…` | 복사 전용 단계 | 전체 값은 [T-510](../tasks/T-510-container-base-image-uniformity.md)에 있다. tag만 쓰지 않는다 |

- 2026-12-30 현재 8개 소비 저장소의 Python 이미지가 같은 3.14 베이스를 쓴다. [T-510의 채택 기록](../tasks/T-510-container-base-image-uniformity.md#최근-채택-digest)에 전체 index digest와 플랫폼별 확인 결과가 있다. Common Python 패키지의 최소 지원 버전은 3.12다([T-519](../tasks/T-519-python-314.md)).
- `versions.json`의 `axes.python-image`에는 이전 권장값 `3.12-slim`이 남아 있다. 이 항목은 `checked: false`이며 앱의 베이스 버전을 강제하지 않는다.
- Node는 전 저장소가 같은 정확 버전을 쓴다(ADR-018). 값의 정본은 `versions.json`이다.
- nginx 게이트웨이는 1.30-alpine을 채택했다. 안정 줄을 갱신할 때 §4.3의 표도 갱신한다.
- digest 값 자체는 이 문서에 고정하지 않는다(§4).

## 4. digest 고정 방법과 갱신 절차

### 4.1 핀 형식

- `FROM <image>:<tag>@sha256:<digest>` — tag와 digest를 함께 적는다(CI-35). tag 없는 digest(`python@sha256:…`)는 어떤 줄을 의도했는지 읽을 수 없어 권장하지 않는다.
- tag에 **배포판을 적는다**. 예를 들어 `3.14-slim-trixie`와 `26.15.1-trixie-slim`을 쓴다. `3.14-slim`처럼 배포판을 생략하면 나중에 digest를 갱신할 때 의도치 않게 Debian 릴리스까지 바뀔 수 있다.
- 한 Dockerfile의 builder·runtime 단계는 **같은 digest**를 쓴다(geo dagster `tests/test_image_constraints.py`가 선례). 같은 저장소의 여러 이미지도 같은 digest를 쓰면 레이어를 공유한다.
- ARG로 베이스를 넘기는 경우에도 기본값에 전체 `tag@digest`를 둔다.

### 4.2 digest 고르는 법

1. **multi-arch index(manifest list) digest**를 고른다. 단일 platform manifest digest를 적으면 다른 arch 빌드가 실패하거나 엉뚱한 arch를 받는다.

   ```bash
   docker buildx imagetools inspect python:3.14-slim-trixie
   # 맨 위 "Digest:"가 index digest다. Manifests 목록에 linux/amd64와 linux/arm64가 둘 다 있는지 확인한다.
   ```

2. odroid에서 도는 이미지(geo·transport·weather·dagster-host)는 `linux/arm64`가 index에 있어야 한다. n150 전용(Map·PinVi·concierge)도 index digest를 쓴다 — 나중에 arm64가 필요해질 때 다시 고를 필요가 없다.
3. 고른 값과 확인 출력(index digest·platform 목록)을 PR 본문에 남긴다.

### 4.3 갱신 절차와 값 공유

- **언제**: 보안 공지가 있을 때, 또는 Dockerfile을 손볼 때 기존 digest가 오래됐으면(권장 기준 약 한 달). 정기 일괄 갱신을 강제하지 않는다.
- **누가**: 각 앱이 자기 PR에서 올린다. common은 값을 대신 바꾸지 않는다.
- **맞추기**: 같은 시기에 옮기는 앱끼리 같은 digest를 쓰면 builder 캐시를 공유한다. 처음 채택한 앱이 고른 값을 [T-510](../tasks/T-510-container-base-image-uniformity.md) §최근 채택 digest 표에 한 줄(키·tag·digest·확인 날짜·저장소 PR) 남기고, 다음 앱은 그 값을 우선 쓴다. 표 갱신은 common 문서 PR이며 리뷰 면제 범위(사실 기록)다.
- 갱신 PR은 §9 측정 항목 중 최소 "두 arch 빌드 성공"을 증거로 남긴다.
- 자동 갱신 도구(Renovate·dependabot docker 생태계)는 도입하지 않는다(T-507 재평가 몫).

## 5. 배포판·버전 선택 근거

### 5.1 Python: `slim-trixie`

- **slim**: full 이미지(`python:3.14-trixie`)는 컴파일러·헤더·각종 개발 패키지를 담아 크고, 그 위에 빌드 도구를 더 설치하면 런타임에 남는다. slim + builder 단계에서 필요한 것만 설치하는 편이 작고 공격면이 좁다.
- **trixie**: geo의 GDAL 하한 `gdal>=3.8`을 배포판 GDAL이 정한다. trixie는 3.10.3(geo ADR-070 D7·arm64 빌드로 확인), bookworm은 3.6 계열이라 하한을 못 넘는다. 이미 Python 이미지 대부분이 trixie다.
- **alpine을 권하지 않는 이유**: musl에서는 manylinux wheel을 쓰지 못해 QEMU에서 소스 빌드가 늘고, GDAL·psycopg 등 native 의존의 호환 위험이 크다.

### 5.2 Node: `trixie-slim`

- Python과 같은 Debian 릴리스라 apt 이름·CVE 추적·curl 설치 스크립트가 하나로 준다.
- glibc라 native npm 모듈(sharp·lightningcss·SWC) 호환 위험이 가장 낮다.
- 대가: alpine 쪽 5개 이미지(geo UI·transport 셋·weather web)의 이전과 약간 큰 이미지. bookworm-slim 쪽 3개(Map·PinVi·concierge)는 배포판만 한 단계 올린다.
- `node:26.15.1-trixie-slim` 핀은 §4.2로 양쪽 플랫폼을 확인했다. 새 핀에 필요한 플랫폼이 빠졌으면 기존 값을 유지하고 §10으로 기록한다.

### 5.3 nginx: 안정 줄 + alpine

- gateway는 설정·인증서만 다루므로 musl의 단점이 거의 없고 이미지가 작다.
- PinVi `infra/nginx`는 Debian 패키지 `libnginx-mod-http-geoip2` 때문에 Debian 계열이 필요하다 — nginx와 모듈을 같은 Debian 릴리스의 패키지로 설치해 ABI를 맞춘다.

## 6. 이미지 구성 원칙 — 다단계·non-root·런타임 최소 패키지

### 6.1 다단계(builder → runtime)

- 컴파일러(`build-essential`·`g++`), `-dev` 헤더(`libgdal-dev` 등), `git`(git+ 의존 설치용), `gnupg`(apt 키 받기용)는 **builder 단계에만** 둔다.
- 의존은 builder에서 wheel 또는 `--prefix`/venv로 설치하고 runtime에는 결과만 복사한다. editable 설치(`pip install -e`)는 개발용이다.
- 레이어 순서: apt → 의존 설치(lock 파일만 COPY) → 소스 COPY. 소스 변경이 의존 레이어를 무효화하지 않게 한다.

### 6.2 non-root

- runtime은 고정 uid의 시스템 사용자(`appuser` 또는 앱 이름, 예 uid 10001)로 돈다. Map·geo dagster·Manager dagster-host·concierge dagster가 선례다.
- 쓰기가 필요한 마운트(`/app/data` 같은 백업·원천 경로)는 이미지에서 `chown`하고, 호스트 쪽 소유권은 Manager compose 변경과 **같은 PR 쌍**에서 맞춘다.

### 6.3 런타임 최소 패키지

- runtime apt 목록은 실제로 런타임에 부르는 것만: healthcheck용 `curl`, `ca-certificates`, 공유 라이브러리(`libgdal36`·`libpq5` 등), 앱이 실제로 실행하는 CLI(`pg_dump`·`7z`·`zstd`·`ffmpeg`).
- CLI 패키지(`gdal-bin`) 대신 공유 라이브러리 패키지로 충분한지 먼저 본다.
- `apt-get install --no-install-recommends` + 같은 RUN에서 `rm -rf /var/lib/apt/lists/*`. 설치에만 쓴 도구는 같은 RUN에서 purge한다(geo dagster의 `curl gnupg` purge 선례).
- 쓰지 않는 Python 의존(특히 자체 native 라이브러리를 묶는 wheel)은 extra에서 뺀다 — 이미지 크기와 QEMU 설치 시간이 함께 준다.
- 운영 이미지에 실험·시험 도구(브라우저 등)를 상주시키지 않는다. 필요하면 별도 target으로 나눈다.

### 6.4 웹 이미지는 실행에 필요한 파일만 담는다

Next.js 앱은 `output: "standalone"`으로 빌드하고 최종 단계에는 세 폴더만 복사한다. `node_modules` 전체를 복사하면 eslint와 typescript 같은 개발 도구까지 들어가 이미지가 900MB를 넘는다. standalone은 쓰는 파일만 골라 담는다(Map은 `node_modules`가 35MB).

```ts
// next.config.ts
const nextConfig: NextConfig = {
  output: "standalone",
  // npm workspaces면 잠금 파일이 있는 저장소 루트를 준다. 서버 파일은 그 아래 앱 경로에 생긴다.
  outputFileTracingRoot: path.join(__dirname, "../.."),
  // 이미지 최적화를 쓰지 않는 앱만 넣는다. /_next/image가 닫히고 CPU별 sharp도 담기지 않는다.
  images: { unoptimized: true },
  // 배포 도구가 앱 이미지 안에서 비밀번호 저장소를 만들 때 쓴다. 관리 화면이 있는 앱은 꼭 넣는다.
  outputFileTracingIncludes: {
    "/*": ["package.json", "dist/admin-password.js", "dist/admin-password-rotation.js"].map(
      (file) => `node_modules/@kor-travel/ui/${file}`,
    ),
  },
  // 서버 추적(next-server)에는 "/*"가 맞지 않는다. "*"로 쓴다.
  outputFileTracingExcludes: { "*": ["node_modules/sharp/**/*", "node_modules/@img/**/*"] },
};
```

```dockerfile
FROM node:26.15.1-trixie-slim@sha256:<index> AS runner
WORKDIR /app
ENV NODE_ENV=production HOSTNAME=0.0.0.0 PORT=12405
COPY --from=builder --chown=node:node /app/.next/standalone ./
COPY --from=builder --chown=node:node /app/public ./public
COPY --from=builder --chown=node:node /app/.next/static ./.next/static
USER node
CMD ["node", "server.js"]
```

- **npm workspaces면 추적 경로도 위로 올린다.** `node_modules`가 저장소 루트에 있으면 `../../node_modules/@kor-travel/ui/…`처럼 앱 폴더 기준으로 적는다. 이미지의 `/app`에서 이 패키지를 불러올 수 있어야 한다.
- **`public`과 `.next/static`은 따로 복사한다.** standalone에 들어 있지 않다. 빠지면 글꼴, 지도 worker, CSS가 404가 된다.
- **포트와 주소는 `PORT`와 `HOSTNAME`으로 준다.** standalone 서버는 `next start`의 `--port`를 받지 않는다. Docker는 `HOSTNAME`에 컨테이너 ID를 넣으므로 반드시 지정한다.
- **설정은 빌드할 때 굳는다.** `next.config.ts`는 실행할 때 다시 읽지 않는다. 실행 중에 바꿀 값은 route handler나 서버 컴포넌트에서 `process.env`로 읽는다.
- **코드가 문자열 경로로 읽는 파일은 추적되지 않는다.** `outputFileTracingIncludes`에 적는다.
- **native 모듈이 남으면 대상 CPU에서 설치한 것으로 바꾼다.** builder를 `$BUILDPLATFORM`에서 돌리면 builder의 CPU용 파일이 들어온다.

이미지를 만드는 CI에서 아래 검사를 돌린다. eslint, typescript, vite, vitest, playwright 등이 들어 있거나, 다른 CPU의 실행 파일이나 라이브러리가 있거나, root로 실행하거나, 서버·정적 파일이 빠졌으면 실패한다. 관리 화면의 비밀번호 모듈은 배포 도구와 같은 폴더(`/app`)에서 같은 방법으로 불러 저장소를 만들고 해시를 확인한다. 이미지에 파일을 더하지 않고 표준 입력으로 실행한다.

```bash
docker run --rm -i --network none --workdir /app --entrypoint node "$IMAGE" - \
  --server server.js --require public/maplibre \
  < node_modules/@kor-travel/ui/check-web-image.cjs
```

`--workdir /app`은 꼭 준다. 이미지의 `WORKDIR`이 앱 하위 폴더이면 상위 `node_modules`를 보지 못하므로 검사가 실패한다. 서버가 하위 폴더에 있으면 `--server apps/web/server.js`처럼 `/app` 기준으로 적는다. `--read-only`로 돌리면 비밀번호 저장소를 만들어 볼 `--tmpfs /tmp`도 준다.

관리 화면이 없는 공개 웹에는 `--public-web`을 더한다. 출력에 "비밀번호 모듈은 확인하지 않음"이 찍히므로 관리 화면 이미지에 잘못 준 것을 CI 기록에서 알 수 있다. `--forbid <패키지>`로 금지 목록을 더하고 `--require <경로>`로 앱이 꼭 필요로 하는 파일을 더한다. 이 검사는 화면 동작을 보장하지 않는다. 바꾸는 PR에서는 이미지를 띄워 로그인과 주요 화면, 지도를 확인하고 앞뒤 크기를 적는다.

### 6.5 검증

- 이미지 안에서 native 확장 모듈의 `ldd` "not found" 0건, 주요 CLI 버전, `id -u` ≠ 0을 빌드 단계나 시험으로 확인한다.
- 전후 `docker image ls` 크기를 PR에 남긴다.

## 7. QEMU(arm64) 빌드 가이드

### 7.1 JS 빌드는 `$BUILDPLATFORM`에서

`next build` 결과(`.next/standalone`의 JS)는 arch와 무관하다. 빌드 단계는 `FROM --platform=$BUILDPLATFORM`으로 호스트 CPU에서 돌리고, 런타임 node_modules(native 모듈)만 대상 arch로 설치한다.

```dockerfile
FROM --platform=$BUILDPLATFORM node:26.15.1-trixie-slim@sha256:<index> AS builder
# npm ci + next build (호스트 CPU)

FROM node:26.15.1-trixie-slim@sha256:<index> AS target-dependencies
# 대상 arch로 런타임 의존만 설치

FROM node:26.15.1-trixie-slim@sha256:<index> AS runner
# builder의 .next/standalone·static + target-dependencies의 node_modules 복사
```

선례: transport frontend·admin의 `target-dependencies` + BUILDPLATFORM `builder`, transport backend의 fuel MCP UI 단계.

### 7.2 Python 의존은 wheel로

- `--only-binary=:all:`를 기본으로 하고 소스 빌드가 필요한 패키지만 목록으로 예외를 둔다. 남기려는 패키지의 aarch64 wheel이 핀 버전에 있는지 `pip download --only-binary=:all: --platform manylinux_2_28_aarch64 <pkg>==<ver>`로 확인한다.
- 컴파일이 불가피한 패키지(PyPI `GDAL`은 sdist만 있다)는 arch·Python digest·라이브러리 버전별로 한 번만 빌드해 cache mount의 wheelhouse나 §7.7 사전 빌드 베이스에 둔다.
- 컴파일 도구는 builder에 두고 지연 import와 원천 파일 읽기를 시험한 뒤 런타임 의존성을 정리한다(§8 Transport).

### 7.3 cache mount의 `id`

- pip·uv·npm cache를 `--mount=type=cache`로 건다.
- Python cache `id`에는 용도·Python digest 앞자리·도구 버전·`${TARGETARCH}`를 넣는다. 예: weather `weather-uv-py312-f77ac9e44ae9-uv01121-${TARGETARCH}`. arch가 빠지면 amd64·arm64 wheel이 한 cache에 섞인다.
- 저장소 간 공유를 원하면 이름 규칙 `kt-<도구>-<digest12>-<arch>`(예 `kt-pip-<digest12>-arm64`)를 쓴다. npm cache는 이미 geo·transport·weather 공통 `kor-travel-web-npm-v2`다.

### 7.4 동시성 상한

QEMU에서 호스트 CPU 수를 읽는 도구는 builder의 CPU·메모리 예산에 맞춰 명시한다: Next `experimental.cpus`(geo UI `2`), setuptools `build_ext` `parallel=1`(geo GDAL OOM 회피). 2026-10-15 geo 기록: CPU 2·2GiB에서 GDAL 바인딩 컴파일 659초 뒤 OOM.

### 7.5 buildx builder 하나

- 모든 arm64(및 amd64) 빌드는 개발 PC의 **buildx builder 하나**(`docker-container` driver, 이름 예 `kt-multiarch`)를 쓴다. 저장소마다 builder를 새로 만들면 베이스·cache를 나눠 쓰지 못한다.
- BuildKit GC 상한(`keepstorage`)을 정한다. 개발 PC 디스크가 주기적으로 차므로 상한 없이 두지 않는다.
- binfmt는 WSL 재시작마다 다시 건다: `docker run --privileged --rm tonistiigi/binfmt:qemu-v9.2.2 --install arm64`.
- builder 생성·binfmt·GC 설정의 절차 정본은 Manager 운반 문서(`docs/prod-deployment.md` §2)에 둔다.
- 레지스트리가 없으므로 외부 cache export는 `type=local`(개발 PC 디렉터리)만 선택적으로 쓴다.

### 7.6 운반

이미지는 개발 PC에서 빌드해 tar로 옮기고 운영 박스에서 `docker load`한다(Manager ADR-67). `docker load`는 이미 있는 레이어를 다시 쓰지 않으므로 베이스를 맞추면 운반 뒤 디스크 사용도 준다.

### 7.7 공용 사전 빌드 베이스(선택)

권장 digest를 맞추면 베이스 레이어는 공유되지만, 그 위 `apt-get` 레이어는 RUN 문장이 저장소마다 달라 공유되지 않는다. 반복되는 부분을 공용 베이스로 빼는 것은 **선택(MAY)**이다.

| 후보(가칭) | 내용 | 쓰는 곳 |
|---|---|---|
| `kor-travel-python-base:<내용 해시>` | 권장 Python + `ca-certificates curl` + PGDG `postgresql-client-18`·`zstd` + `appuser` | geo 둘·transport·PinVi api |
| `kor-travel-geo-runtime-base:<내용 해시>` | 위 + `libgdal36`·`7zip` + 미리 빌드한 `GDAL` wheel | geo API·dagster |

- 개발 PC builder 안에만 두고, 앱 빌드는 named build context(`--build-context base=docker-image://…` 또는 `oci-layout://`)로 받는다.
- 내용 해시 tag와 provenance label을 붙인다(Manager dagster-host 선례).
- 도입은 권장 베이스 전환 뒤 빌드 시간을 측정해 정한다. geo-runtime-base는 GDAL 컴파일 제거 효과가 커서 우선 후보다.

## 8. 앱별 현황과 개선 항목

### 8.1 현황표

**2026-12-30 Python 베이스 확인.** 아래 8개 PR의 head에서 Dockerfile 11개와 Python `FROM` 17곳을 대조했다. 17곳 모두 `python:3.14-slim-trixie`의 동일한 [index digest](../tasks/T-510-container-base-image-uniformity.md#최근-채택-digest)를 지정한다. 전환 PR과 이번에 확인한 소스를 구분했다.

| 저장소 | 3.14 이미지 전환 PR | 확인한 PR과 head | Python 베이스를 쓰는 파일 |
|---|---|---|---|
| Concierge | [#373](https://github.com/digitie/kor-travel-concierge/pull/373) | [#381](https://github.com/digitie/kor-travel-concierge/pull/381) `4386f1a2312d` | [`Dockerfile.python`](https://github.com/digitie/kor-travel-concierge/blob/4386f1a2312d3dc5e164761f2422313fab4b20d8/Dockerfile.python#L4) |
| Manager | [#785](https://github.com/digitie/kor-travel-docker-manager/pull/785) | [#795](https://github.com/digitie/kor-travel-docker-manager/pull/795) `e133993b1d6d` | [`docker/dagster-host/Dockerfile`](https://github.com/digitie/kor-travel-docker-manager/blob/e133993b1d6d57f80543ae59fb4de509bafd30a8/docker/dagster-host/Dockerfile#L12) |
| Forest | [#55](https://github.com/digitie/kor-travel-forest/pull/55) | [#63](https://github.com/digitie/kor-travel-forest/pull/63) `f4b2fa320836` | [`backend/Dockerfile`](https://github.com/digitie/kor-travel-forest/blob/f4b2fa320836cde5533e06583c48332d6757e343/backend/Dockerfile#L7) |
| Geo | [#734](https://github.com/digitie/kor-travel-geo/pull/734) | [#745](https://github.com/digitie/kor-travel-geo/pull/745) `f5eed3263058` | [`docker/api.Dockerfile`](https://github.com/digitie/kor-travel-geo/blob/f5eed3263058dfa848738e2544976fad705ef902/docker/api.Dockerfile#L1) · [`kor-travel-geo-dagster/docker/dagster.Dockerfile`](https://github.com/digitie/kor-travel-geo/blob/f5eed3263058dfa848738e2544976fad705ef902/kor-travel-geo-dagster/docker/dagster.Dockerfile#L30) |
| Map | [#1731](https://github.com/digitie/kor-travel-map/pull/1731) | [#1746](https://github.com/digitie/kor-travel-map/pull/1746) `681e5b3ffaf3` | [`docker/api.Dockerfile`](https://github.com/digitie/kor-travel-map/blob/681e5b3ffaf3d83c0a004cd94018679b833e5457/docker/api.Dockerfile#L4) · [`docker/dagster.Dockerfile`](https://github.com/digitie/kor-travel-map/blob/681e5b3ffaf3d83c0a004cd94018679b833e5457/docker/dagster.Dockerfile#L1) |
| Pinvi | [#971](https://github.com/digitie/pinvi/pull/971) | [#1003](https://github.com/digitie/pinvi/pull/1003) `807489cf3f47` | [`apps/api/Dockerfile`](https://github.com/digitie/pinvi/blob/807489cf3f471024418ad5b03ced058f77339782/apps/api/Dockerfile#L8) · [`apps/etl/Dockerfile`](https://github.com/digitie/pinvi/blob/807489cf3f471024418ad5b03ced058f77339782/apps/etl/Dockerfile#L9) |
| Transport | [#477](https://github.com/digitie/kor-travel-transport/pull/477) | [#491](https://github.com/digitie/kor-travel-transport/pull/491) `3e9504f0c1d1` | [`backend/Dockerfile`](https://github.com/digitie/kor-travel-transport/blob/3e9504f0c1d12cfb8272b7da3045db30872d742d/backend/Dockerfile#L30) |
| Weather | [#428](https://github.com/digitie/kor-travel-weather/pull/428) | [#440](https://github.com/digitie/kor-travel-weather/pull/440) `8c41e169452e` | [`deploy/Dockerfile.python`](https://github.com/digitie/kor-travel-weather/blob/8c41e169452e785574f868eda0ee2b06c69000a0/deploy/Dockerfile.python#L4) |

Manager의 [#758](https://github.com/digitie/kor-travel-docker-manager/pull/758)은 백엔드 검사와 의존성 선언을 서버의 시스템 Python 3.14에 맞췄다. 위 표의 [#785](https://github.com/digitie/kor-travel-docker-manager/pull/785)는 별도로 빌드하는 공유 Dagster host 이미지의 전환이다. 각 서비스의 실제 제작·기동·배포는 §8.2에 따라 따로 판정한다.

**2026-12-21 채택 기록.** 아래 커밋에서 각 저장소 main의 운영 Dockerfile과 Manager의 gateway 선언을 대조했다. 7개 저장소가 Python 3.12 베이스를 공유했고 Node를 쓰는 6곳도 같은 Node 베이스를 고정했다. [T-510](../tasks/T-510-container-base-image-uniformity.md)에 당시 핀과 초기 조사·도입 순서를 보존한다.

| 저장소와 확인 커밋 | 채택 PR | 확인한 범위 | 다음 변경에서 지킬 점 |
|---|---|---|---|
| Manager `9482b5cdf859` | [#732](https://github.com/digitie/kor-travel-docker-manager/pull/732) | Dagster host Python, compose nginx | 두 호스트의 플랫폼별 이미지 ID와 공유 daemon·webserver의 조합을 확인한다. |
| Weather `daf79149df65` | [#394](https://github.com/digitie/kor-travel-weather/pull/394) | Python·uv·Node·nginx | API·작업 서버·웹을 함께 대조하고 기존 수집 예약 상태를 복구한다. |
| Geo `f55ee82996c2` | [#709](https://github.com/digitie/kor-travel-geo/pull/709) | API와 Dagster의 Python, UI Node | GDAL 바인딩과 공유 라이브러리의 조합, 데이터 경로 쓰기 권한을 확인한다. |
| Transport `5a30851624e7` | [#427](https://github.com/digitie/kor-travel-transport/pull/427) · [#428](https://github.com/digitie/kor-travel-transport/pull/428) | Python·uv·Node·nginx | VadaHub가 SHP를 읽을 때 GDAL을 지연 로드한다. 런타임 바인딩과 libgdal36을 유지한다. ARM64에서 Chromium과 libatomic1, Fuel UI의 COPY 원본도 확인한다. |
| Pinvi `cf2a4f9f8aa7` | [#923](https://github.com/digitie/pinvi/pull/923) | Python·uv·Node, 선택형 Debian edge | nginx와 GeoIP2 모듈의 ABI를 맞춰 같은 Debian에서 설치한다. API·ETL 실행 UID와 웹의 플랫폼별 네이티브 의존성은 별도로 확인한다. |
| Concierge `e49f36d0ceeb` | [#348](https://github.com/digitie/kor-travel-concierge/pull/348) | Python·Node | API·MCP·작업 서버가 공유하는 단계와 최종 실행 사용자를 각각 확인한다. |
| Map `6aaf839ad5b8` | [#1691](https://github.com/digitie/kor-travel-map/pull/1691) | API·Dagster의 Python, 웹 Node | 후보 라벨의 베이스 참조를 Manager가 승인한 기준과 대조한다. 다른 아키텍처로 옮길 때 standalone에 포함된 네이티브 파일을 점검한다. |

### 8.2 저장소별 개선 항목

**판정은 베이스 채택, 제작 성공, 운영 일치로 나눈다.** 위 표는 첫 단계의 근거다. 같은 베이스를 쓰더라도 앱, 소스, 플랫폼에 따라 최종 이미지가 달라진다. 완료된 PR을 옛 초안에 다시 합치기 전에 현재 main에서 적용 커밋과 빠진 시험을 먼저 찾는다.

1. **소스와 입력.** 승인한 병합 커밋과 검토한 트리, Dockerfile 경로·target, 잠금 파일, 빌드 컨텍스트를 기록한다. manifest·lock·COPY·실제 vendor 파일의 버전과 무결성을 대조한다. UI 파일만 바뀌어도 UI를 포함하는 백엔드를 다시 검사한다.
2. **플랫폼.** 로컬 Ubuntu-26.04 WSL2에서 소스·의존성·출력과 로컬 Docker 캐시가 ext4인지 확인한다. builder의 endpoint를 확인하고 N150용은 `linux/amd64`, Odroid용은 `linux/arm64`로 명시해 로컬에서 빌드한다. index의 해당 자식 manifest와 빌드 증거의 베이스를 대조한다. 베이스를 최종 이미지의 ID만으로 추론할 수 없다.
3. **반출 전.** 서비스·대상별 승인 기록에서 예상 플랫폼과 소스, 빌드 결과 식별자를 읽는다. 실제 운반 tar의 manifest가 선택한 config와 레이어를 검증한다. config의 OS·CPU, 소스·내용 라벨과 순서가 있는 RootFS diff IDs를 해당 빌드 증거와 묶어 대조한다. 다른 태그나 이전 빌드가 섞여 결과가 모호하면 중단한다. 이 파일의 SHA-256을 승인 기록에 남긴다. 로컬 태그 조회만으로 tar 내용을 대신할 수 없다.
4. **로드 전후.** 대상 호스트와 승인 플랫폼을 확인한다. 받은 파일의 SHA-256이 승인 기록과 일치할 때만 로드한다. 서비스 전환 전에 대상 엔진의 로드 결과를 대조한다. Manager의 Dagster host는 `scripts/dagster_host_image.py`의 검증 절차로 OS·CPU, 내용 라벨, 순서가 있는 RootFS diff IDs를 확인한다. 엔진 저장 방식에 따라 제작 장비와 대상의 ID 표기가 다를 수 있다. 검증한 결과와 연결된 **대상 로컬 ID**를 보존한다. 설명되지 않는 차이가 있으면 전환하지 않는다.
5. **전환과 복구.** 기존 이미지 ID·설정·예약 상태를 보존한다. 승인된 도구로 전환하고 서비스별로 실행 중인 컨테이너의 `.Image`를 4단계의 대상 로컬 ID와 비교한다. 상태 점검과 실제 요청, 작업 서버 로드, 중단했던 예약 복구까지 기록한다. 일부만 바뀌면 다음 전환을 멈추고 데이터 호환성을 확인한 뒤 승인된 복구 절차를 따른다.

아래 예시는 3~4단계를 통과한 **같은 대상 엔진**에서 마지막 두 검사를 수행한다. `HOST`와 `EXPECTED_PLATFORM`은 각각 확인한 배포 대상과 승인 계획에서, `LOADED_ID`는 검증한 로드 결과에서 가져온다. `CONTAINER`는 전환할 서비스에 대응하는 컨테이너다.

```bash
# 전환 전
case "${HOST:?}/${EXPECTED_PLATFORM:?}" in
  n150/linux/amd64|odroid/linux/arm64) ;;
  *) exit 1 ;;
esac
platform=$(docker image inspect --format '{{.Os}}/{{.Architecture}}' "${LOADED_ID:?}") || exit 1
test "$platform" = "$EXPECTED_PLATFORM" || exit 1

# 승인된 도구로 전환한 후, 실행 중인 서비스마다
actual=$(docker container inspect --format '{{.Image}} {{.State.Running}}' "${CONTAINER:?}") || exit 1
test "$actual" = "$LOADED_ID true" || exit 1
```

베이스 index, 플랫폼 manifest, 엔진의 이미지 ID, tar 해시는 각각 다른 대상을 가리킨다. 같은 종류의 값끼리 비교한다. N150과 Odroid에서 index가 같아도 자식 manifest가 다르면 정상이다. 같은 대상 엔진의 검증된 로컬 ID와 실행 ID가 다르면 태그가 같아도 미일치다. 증거에는 환경 변수나 전체 inspect 출력, 비밀값을 넣지 않는다.

## 9. 도입 순서

공유 호스트와 앱의 호환성을 확인한 뒤 대상별로 제작한다. 한 번에 전환해야 하는 서비스는 묶고, 별개 서비스는 첫 전환의 상태와 예약 복구를 확인한 뒤 다음으로 넘어간다. 시험하지 않은 플랫폼이나 기동 경로는 미검증으로 기록한다.

**측정 항목(각 PR 증거)**: 두 arch 빌드 성공(`docker image inspect` arch), 전후 이미지 크기, 같은 builder에서 cold 1회·warm 1회 빌드 시간, (odroid 쪽 전부 옮긴 뒤) arm64 전체 빌드 총 시간과 builder 디스크 사용량.

## 10. 예외 사유 기록 방법

권장과 다르게 남기는 것은 허용된다. 다음 중 한 곳에 **이유 한 줄**을 적는다.

1. Dockerfile의 해당 `FROM` 바로 위 주석 — 오래 유지되는 예외(권장).

   ```dockerfile
   # base-image 권장 예외: libnginx-mod-http-geoip2가 Debian 패키지라 alpine 불가(common container-base-images §10)
   FROM debian:trixie-slim@sha256:<index>
   # nginx와 GeoIP2 모듈을 같은 배포판에서 설치하고 설정과 모듈 로드를 검증한다.
   ```

2. PR 본문 — 일시적 보류(예: "trixie-slim tag에 arm64가 아직 없음, 다음 갱신 때 재확인").

common 쪽 예외 레지스트리·만료일은 두지 않는다(강제가 아니므로). 같은 예외가 여러 저장소에 생기면 이 문서 §3을 고치는 common PR로 올린다.

## 11. FAQ

**Q. 지금 Dockerfile을 바로 고쳐야 하나?**
아니다. §8에 기록한 채택 범위를 확인하고 다음 갱신 때 차이를 점검한다.

**Q. CI가 실패하나?**
아니다. common은 `FROM`을 검사하지 않는다. CI-35(tag+digest 병기)는 원래대로이며 이 문서와 무관하다.

**Q. digest 값을 common이 정해 주나?**
아니다. 채택하는 앱이 §4.2로 고르고 T-510 §최근 채택 digest에 남긴다. 다음 앱이 같은 값을 쓰면 캐시를 공유한다.

**Q. 왜 alpine이 아니라 trixie-slim인가?**
Python과 같은 Debian·glibc라 native 모듈 호환 위험과 apt·CVE 추적이 하나로 준다(§5.2). gateway nginx는 alpine을 권장한다(§5.3).

**Q. 앱 이미지가 3.14면 Common 패키지도 3.14부터 설치할 수 있나?**

Common 1.19.0의 `requires-python`은 `>=3.12`다. 2026-12-22에 정한 순서대로 3.12 통일을 거쳐 앱과 공유 Dagster host의 컨테이너 정의를 3.14로 올렸다. 패키지 최소 버전을 변경하려면 3.12 소비자의 호환성을 별도로 검토한다.

**Q. n150 전용 앱(Map·PinVi·concierge)도 할 이유가 있나?**
QEMU 이득은 없지만 Debian 릴리스·CVE 추적 통일, tag 없는 digest·tag만 핀 정리, non-root·런타임 축소 이득이 있다. 순서상 뒤에 둔다.

**Q. 나중에 필수로 바꾸려면?**
ADR을 쓰고 versions §2·ci-deploy §7을 고친 뒤 검사 도구를 report 모드부터 도입한다. 이 문서만으로는 강제되지 않는다.

## 12. 관련 문서

- [T-510](../tasks/T-510-container-base-image-uniformity.md) — 조사 원자료·geo API slim 판정·위험 G-1~G-5·검증 V-1~V-6·§최근 채택 digest.
- [versions](versions.md) §2 — Node Dockerfile 핀 규칙(배포판은 앱별, 강제 없음).
- [ci-deploy](ci-deploy.md) §7 — Dockerfile·compose 형식 규칙(CI-35).
- [backend-stack](backend-stack.md) — Python 공통 스택.
- Manager `docs/prod-deployment.md` §2·ADR-67 — 개발 PC 빌드·tar 운반.
