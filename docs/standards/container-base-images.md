# kor-travel-common 컨테이너 베이스 이미지 권장안

이 문서는 [규칙 문서 색인](README.md)에 속한 표준 문서로, 7개 소비 저장소의 **운영 컨테이너 이미지가 어떤 베이스에서 출발하고 어떻게 빌드하면 좋은지**를 정한다. 정본 지위: **권장안(SHOULD 이하, 강제 없음)**. 조사 원자료(저장소별 Dockerfile 판독·geo API slim 판정·위험·검증 항목)는 [T-510](../tasks/T-510-container-base-image-uniformity.md)이 갖고, 이 문서는 그 결론을 앱 팀이 바로 쓸 수 있는 형태로 정리한다. 확정 task: T-510. 마지막 갱신: 2026-12-18.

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
| `python-runtime` | `python:3.12-slim-trixie@sha256:<multi-arch index digest>` | Python 이미지의 builder·runtime **둘 다** | slim + 다단계로 full 이미지를 대신한다. trixie는 GDAL 3.10(geo `gdal>=3.8` 충족) |
| `node-runtime` | `node:26.13.1-trixie-slim@sha256:<multi-arch index digest>` | Node 이미지 전 단계 | Python과 같은 Debian 릴리스·glibc. native npm 모듈 호환 위험이 가장 낮다 |
| `nginx` | `nginx:<안정 줄>-alpine@sha256:<multi-arch index digest>` | gateway | Debian 패키지 모듈이 필요한 곳(PinVi geoip2)만 같은 줄의 Debian tag(§10 예외 기록) |
| `uv` | `ghcr.io/astral-sh/uv:0.11.21@sha256:ff07b86a…` | 복사 전용 단계 | PinVi·transport가 이미 쓰는 digest. tag만 쓰지 않는다 |

- Python **3.12**를 유지한다. 공유 Dagster host가 serve하는 code server 줄, PinVi·Manager 해시 잠금, geo GDAL 바인딩 ABI가 함께 움직이므로 3.13 상향은 **전 저장소가 한 번에** 하는 별도 작업이다.
- Node **26.13.1**은 이미 전 저장소가 같다(ADR-018). 이 권장은 배포판만 하나로 모은다.
- nginx는 현재 1.27(지난 mainline 줄)이다. 권장은 "안정 줄 하나"이며 구체 줄은 처음 옮기는 앱이 채택 때 고르고 §4.3 기록 표에 남긴다.
- digest 값 자체는 이 문서에 고정하지 않는다(§4).

## 4. digest 고정 방법과 갱신 절차

### 4.1 핀 형식

- `FROM <image>:<tag>@sha256:<digest>` — tag와 digest를 함께 적는다(CI-35). tag 없는 digest(`python@sha256:…`)는 어떤 줄을 의도했는지 읽을 수 없어 권장하지 않는다.
- tag에 **배포판을 적는다**: `3.12-slim-trixie`, `26.13.1-trixie-slim`. 기본 tag(`3.12-slim`)는 다음 Debian 릴리스(forky) 때 뜻이 바뀐다. digest가 이미 고정하지만, 갱신 때 사람이 고르는 tag도 고정해 두면 실수로 배포판을 건너뛰지 않는다.
- 한 Dockerfile의 builder·runtime 단계는 **같은 digest**를 쓴다(geo dagster `tests/test_image_constraints.py`가 선례). 같은 저장소의 여러 이미지도 같은 digest를 쓰면 레이어를 공유한다.
- ARG로 베이스를 넘기는 경우에도 기본값에 전체 `tag@digest`를 둔다.

### 4.2 digest 고르는 법

1. **multi-arch index(manifest list) digest**를 고른다. 단일 platform manifest digest를 적으면 다른 arch 빌드가 실패하거나 엉뚱한 arch를 받는다.

   ```bash
   docker buildx imagetools inspect python:3.12-slim-trixie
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

- **slim**: full 이미지(`python:3.12-trixie`)는 컴파일러·헤더·각종 개발 패키지를 담아 크고, 그 위에 빌드 도구를 더 설치하면 런타임에 남는다. slim + builder 단계에서 필요한 것만 설치하는 편이 작고 공격면이 좁다.
- **trixie**: geo의 GDAL 하한 `gdal>=3.8`을 배포판 GDAL이 정한다. trixie는 3.10.3(geo ADR-070 D7·arm64 빌드로 확인), bookworm은 3.6 계열이라 하한을 못 넘는다. 이미 Python 이미지 대부분이 trixie다.
- **alpine을 권하지 않는 이유**: musl에서는 manylinux wheel을 쓰지 못해 QEMU에서 소스 빌드가 늘고, GDAL·psycopg 등 native 의존의 호환 위험이 크다.

### 5.2 Node: `trixie-slim`

- Python과 같은 Debian 릴리스라 apt 이름·CVE 추적·curl 설치 스크립트가 하나로 준다.
- glibc라 native npm 모듈(sharp·lightningcss·SWC) 호환 위험이 가장 낮다.
- 대가: alpine 쪽 5개 이미지(geo UI·transport 셋·weather web)의 이전과 약간 큰 이미지. bookworm-slim 쪽 3개(Map·PinVi·concierge)는 배포판만 한 단계 올린다.
- `node:26.13.1-trixie-slim` tag의 존재와 arm64 포함은 처음 채택하는 앱이 §4.2로 확인한다. 아직 없으면 그 앱은 기존 배포판을 유지하고 §10으로 기록한다.

### 5.3 nginx: 안정 줄 + alpine

- gateway는 설정·인증서만 다루므로 musl의 단점이 거의 없고 이미지가 작다.
- PinVi `infra/nginx`는 Debian 패키지 `libnginx-mod-http-geoip2` 때문에 Debian 계열이 필요하다 — 같은 nginx 줄의 Debian tag를 쓰는 예외로 둔다.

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

### 6.4 검증

- 이미지 안에서 native 확장 모듈의 `ldd` "not found" 0건, 주요 CLI 버전, `id -u` ≠ 0을 빌드 단계나 시험으로 확인한다.
- 전후 `docker image ls` 크기를 PR에 남긴다.

## 7. QEMU(arm64) 빌드 가이드

### 7.1 JS 빌드는 `$BUILDPLATFORM`에서

`next build` 결과(`.next/standalone`의 JS)는 arch와 무관하다. 빌드 단계는 `FROM --platform=$BUILDPLATFORM`으로 호스트 CPU에서 돌리고, 런타임 node_modules(native 모듈)만 대상 arch로 설치한다.

```dockerfile
FROM --platform=$BUILDPLATFORM node:26.13.1-trixie-slim@sha256:<index> AS builder
# npm ci + next build (호스트 CPU)

FROM node:26.13.1-trixie-slim@sha256:<index> AS target-dependencies
# 대상 arch로 런타임 의존만 설치

FROM node:26.13.1-trixie-slim@sha256:<index> AS runner
# builder의 .next/standalone·static + target-dependencies의 node_modules 복사
```

선례: transport frontend·admin의 `target-dependencies` + BUILDPLATFORM `builder`, transport backend의 fuel MCP UI 단계.

### 7.2 Python 의존은 wheel로

- `--only-binary=:all:`를 기본으로 하고 소스 빌드가 필요한 패키지만 목록으로 예외를 둔다. 남기려는 패키지의 aarch64 wheel이 핀 버전에 있는지 `pip download --only-binary=:all: --platform manylinux_2_28_aarch64 <pkg>==<ver>`로 확인한다.
- 컴파일이 불가피한 패키지(PyPI `GDAL`은 sdist만 있다)는 arch·Python digest·라이브러리 버전별로 한 번만 빌드해 cache mount의 wheelhouse나 §7.7 사전 빌드 베이스에 둔다.
- **쓰지 않는 컴파일 의존부터 지운다** — 가장 큰 절감이다(§8 transport GDAL, geo `[loaders]`).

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
- builder 생성·binfmt·GC 설정의 절차 정본은 Manager 운반 문서(`docs/prod-deployment.md` §2)에 둔다(§9 순서 1).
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

조사 기준: 각 저장소 `origin/main`(2026-12-18, 커밋은 T-510 §고정 사실). 코드 읽기 조사이며 이미지를 받거나 빌드하지 않았다. 자세한 판독은 T-510 §조사.

### 8.1 현황표

| 저장소 · 이미지 | 현재 베이스 | 핀 | 단계 | 사용자 | arch |
|---|---|---|---|---|---|
| geo · API | `python:3.12-trixie`(**full**) | tag만 | 단일 | root | amd64·arm64 |
| geo · dagster | `python:3.12-slim@f77ac9e4…` | digest | builder→runtime | `appuser` | amd64·arm64 |
| geo · UI | `node:26.13.1-alpine@6bd9ab43…` | digest | 3단계(전부 대상 arch) | `node` | amd64·arm64 |
| transport · backend | `python:3.12-slim@5e2bdb1b…` | digest | 단일(+BUILDPLATFORM UI) | root | amd64·arm64 |
| transport · frontend·admin | `node:26.13.1-alpine@6bd9ab43…` | digest | BUILDPLATFORM builder(선례) | `node` | amd64·arm64 |
| transport · gateway 둘 | `nginx:1.27-alpine` | digest 하나·tag만 하나 | — | — | amd64·arm64 |
| weather · python | `python:3.12-slim@f77ac9e4…` | digest | 단일 | root | amd64·arm64 |
| weather · web | `node:26.13.1-alpine@6bd9ab43…` | digest | 전부 대상 arch | `node` | amd64·arm64 |
| weather · gateway | `nginx:1.27-alpine` | tag만 | — | — | amd64·arm64 |
| weather · uv 단계 | `ghcr.io/astral-sh/uv:0.11.21` | tag만 | 복사 전용 | — | — |
| Map · api·dagster | `python@sha256:57cd7c3a…` | tag 없는 digest | builder→runtime | `appuser` | amd64 |
| Map · frontend | `node:26.13.1-bookworm-slim@5df79989…` | digest | — | `node` | amd64 |
| PinVi · api·etl | `python:3.12-slim@7a8b4750…` | digest | 단일 | root | amd64 |
| PinVi · web | `node:26.13.1-bookworm-slim@5df79989…` | digest | — | `node` | amd64 |
| PinVi · nginx | `nginx:1.27-bookworm@6784fb08…` | digest | — | — | amd64 |
| concierge · python(api·mcp·dagster) | `python:3.12-slim` | tag만 | runtime→target | dagster만 uid 10001, api root | amd64 |
| concierge · frontend | `node:26.13.1-bookworm-slim@5df79989…` | digest | — | `node` | amd64 |
| Manager · dagster-host | `python:3.12-slim@7a8b4750…` | digest | 단일(해시 잠금 wheel) | `dagster`(uid 10001) | amd64·arm64 |
| Manager · compose gateway | `nginx:1.27-alpine@65645c7b…` | digest | — | — | — |

### 8.2 저장소별 개선 항목

각 저장소의 `[향후]` draft PR이 아래 항목을 함께 다룬다. "확인"은 그 저장소가 결정한다.

**kor-travel-geo**
- API: full `python:3.12-trixie` 단일 단계·root·빌드 도구가 런타임에 남음 → `3.12-slim-trixie` builder→runtime. GDAL 바인딩 컴파일은 builder에만, runtime은 `libgdal36`(또는 `gdal-bin`)·`7zip`·`curl`·PGDG `postgresql-client-18`·`zstd`. non-root 전환 시 `/app/data` 권한 계획(dagster `appuser` 패턴 + Manager compose 마운트 소유권).
- `[loaders]`의 `geopandas`·`shapely`·`fiona`·`pyogrio`는 import 0건 → 제거 확인. fiona·pyogrio는 자체 libgdal을 묶어 GDAL이 두 벌 들어가고 QEMU에서 느린 설치를 부른다(geo API arm64 빌드 약 40분).
- trixie 유지(GDAL ≥ 3.8). QEMU OOM 이력 — `parallel=1` 유지, 사전 빌드 wheel 후보.
- dagster: digest를 권장 값으로. UI: trixie-slim + BUILDPLATFORM `next build`.

**kor-travel-transport**
- backend: `libgdal-dev g++` + GDAL 바인딩 컴파일이 있는데 `backend` 코드·`uv.lock`에 `osgeo`/`gdal` 사용이 없다 → 확인 후 제거(arm64 빌드에서 가장 무거운 단계).
- backend: root → non-root. Playwright Chromium(`--with-deps`, 실험 수집기)이 운영 이미지에 상주 → 필요 여부 확인, 필요하면 별도 target.
- backend digest를 권장 값으로 맞추고 builder 분리. frontend·admin은 trixie-slim(BUILDPLATFORM 구조는 이미 선례). gateway 둘 digest 병기.

**kor-travel-weather**
- python: 이미 slim `f77ac9e4` — 권장 digest로 교체(uv cache id의 digest 앞자리도 함께). root → non-root 검토.
- uv 이미지 tag만 → digest 병기. web: alpine → trixie-slim + BUILDPLATFORM `next build`. gateway digest 병기.

**kor-travel-map**
- api·dagster: tag 없는 `python@sha256:57cd7c3a…`(application baseline provenance — tag 재해석 금지가 이유) → `python:3.12-slim-trixie@sha256:…` 형식. 베이스 교체는 새 baseline 후보 절차(베이스 reference·id label, Manager `map_application_candidate`)로.
- frontend: bookworm-slim → trixie-slim, BUILDPLATFORM `next build`.

**pinvi**
- api·etl: slim `7a8b4750` → 권장 digest. root → non-root 검토.
- web: bookworm-slim → trixie-slim. nginx: `1.27-bookworm`은 `libnginx-mod-http-geoip2` 때문 — Debian 유지 사유를 기록하고 줄만 권장 줄로.

**kor-travel-concierge**
- python: `python:3.12-slim` tag만 → `3.12-slim-trixie@sha256:…`. `ffmpeg`(대표 프레임)는 필요. api target root → non-root 검토.
- frontend: bookworm-slim → trixie-slim.

**kor-travel-docker-manager**
- dagster-host: slim `7a8b4750`(해시 잠금·multi-arch) → 권장 digest(내용 해시 tag가 바뀌어 공유 plane 재생성).
- compose gateway nginx 줄·digest 정리. builder 하나·binfmt·GC 절차를 운반 문서에.

## 9. 도입 순서

| 순서 | 저장소 | 할 일 | 크기 |
|---|---|---|---|
| 1 | kor-travel-docker-manager | builder 하나·binfmt·GC 절차 문서, dagster-host 권장 digest | S~M |
| 2 | kor-travel-weather | python digest·uv digest·web 배포판·gateway digest | S |
| 3 | kor-travel-geo(dagster) | digest 교체 | S |
| 4 | kor-travel-geo(API) | full → slim 다단계·non-root·런타임 축소 | M~L |
| 5 | kor-travel-geo(UI) | 배포판·BUILDPLATFORM | S |
| 6 | kor-travel-transport | backend digest·builder 분리·GDAL 제거 확인·Playwright 분리 검토, web 배포판, gateway digest | M |
| 7 | pinvi | api·etl digest, web 배포판, nginx 줄 | S~M |
| 8 | kor-travel-concierge | tag → digest, frontend 배포판 | S |
| 9 | kor-travel-map | tag 없는 digest → 권장 형식(baseline 절차), frontend 배포판 | M |

근거: QEMU 비용은 odroid(arm64) 이미지에서만 생기므로 odroid 쪽(1~6)을 먼저, n150 전용(7~9)을 뒤에 둔다. weather·geo dagster는 이미 같은 `f77ac9e4`라 옮기는 비용이 가장 작다. geo API는 같은 저장소 dagster로 GDAL wheel 경로를 확인한 뒤 한다. 순서는 권장이며 저장소 사정에 따라 바꿔도 된다.

**측정 항목(각 PR 증거)**: 두 arch 빌드 성공(`docker image inspect` arch), 전후 이미지 크기, 같은 builder에서 cold 1회·warm 1회 빌드 시간, (odroid 쪽 전부 옮긴 뒤) arm64 전체 빌드 총 시간과 builder 디스크 사용량.

## 10. 예외 사유 기록 방법

권장과 다르게 남기는 것은 허용된다. 다음 중 한 곳에 **이유 한 줄**을 적는다.

1. Dockerfile의 해당 `FROM` 바로 위 주석 — 오래 유지되는 예외(권장).

   ```dockerfile
   # base-image 권장 예외: libnginx-mod-http-geoip2가 Debian 패키지라 alpine 불가(common container-base-images §10)
   FROM nginx:1.27-bookworm@sha256:<index>
   ```

2. PR 본문 — 일시적 보류(예: "trixie-slim tag에 arm64가 아직 없음, 다음 갱신 때 재확인").

common 쪽 예외 레지스트리·만료일은 두지 않는다(강제가 아니므로). 같은 예외가 여러 저장소에 생기면 이 문서 §3을 고치는 common PR로 올린다.

## 11. FAQ

**Q. 지금 Dockerfile을 바로 고쳐야 하나?**
아니다. 다음에 그 Dockerfile을 손볼 때, 또는 각 저장소의 `[향후]` draft PR에서 옮긴다.

**Q. CI가 실패하나?**
아니다. common은 `FROM`을 검사하지 않는다. CI-35(tag+digest 병기)는 원래대로이며 이 문서와 무관하다.

**Q. digest 값을 common이 정해 주나?**
아니다. 채택하는 앱이 §4.2로 고르고 T-510 §최근 채택 digest에 남긴다. 다음 앱이 같은 값을 쓰면 캐시를 공유한다.

**Q. 왜 alpine이 아니라 trixie-slim인가?**
Python과 같은 Debian·glibc라 native 모듈 호환 위험과 apt·CVE 추적이 하나로 준다(§5.2). gateway nginx는 alpine을 권장한다(§5.3).

**Q. Python 3.13으로 같이 올리나?**
아니다. 공유 Dagster host·해시 잠금·GDAL ABI가 함께 움직여 전 저장소 동시 상향이 필요한 별도 작업이다.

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
