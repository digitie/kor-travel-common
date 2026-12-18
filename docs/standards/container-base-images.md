# kor-travel-common 컨테이너 베이스 이미지 권장안

이 문서는 [규칙 문서 색인](README.md)에 속한 **권장안**이다. 정본 지위: **권장(SHOULD 이하, 강제 없음)** — 앱 운영 이미지가 어떤 베이스에서 출발하면 좋은지와 QEMU(arm64) 빌드를 빠르게 하는 방법을 적는다. 조사·근거·앱별 발견 사항은 [T-510](../tasks/T-510-container-base-image-uniformity.md)이 갖는다. 마지막 갱신: 2026-12-18.

## 1. 지위 — 권장이지 정책이 아니다

- 2026-12-18 소유자 결정: 베이스 이미지 통일은 **권장안**이다. common은 앱 Dockerfile의 `FROM`을 검사하거나 막지 않으며, 검사 도구·`enforce` 단계·`versions.json` 강제 축을 두지 않는다.
- [versions](versions.md) §2의 "배포판·libc는 앱별로 보존하며 중앙 레지스트리는 공통 digest 값을 강제하지 않는다"는 그대로 유효하다. 이 권장안은 그 문장과 충돌하지 않는다(강제가 아니라 기본 선택지를 알려 줄 뿐이다).
- **ADR은 필요 없다.** 나중에 권장을 필수(MUST)로 바꾸거나 검사기로 막기로 하면, 그때 ADR을 쓰고 [versions](versions.md) §2를 함께 고친다.
- 형식 규칙인 [ci-deploy](ci-deploy.md) §7 CI-35(`<image>:<tag>@sha256:<digest>` 병기)는 이 문서와 별개로 원래 지위 그대로다.
- 앱이 권장과 다른 베이스를 쓸 때는 Dockerfile 주석이나 PR 본문에 이유를 한 줄 적으면 충분하다(예: PinVi nginx의 geoip2 모듈, Map의 baseline provenance).

## 2. 권장 베이스 집합

| 키 | 권장 | 쓰는 곳 | 비고 |
|---|---|---|---|
| `python-runtime` | `python:3.12-slim-trixie@sha256:<multi-arch index digest>` | Python 이미지의 builder·runtime 단계 둘 다 | full 이미지(`python:3.12-trixie`) 대신 slim + builder→runtime 2단계. Python 3.13 상향은 전 저장소 동시(별도 작업) |
| `node-runtime` | `node:26.13.1-trixie-slim@sha256:<index digest>` | Node(Next) 이미지 | Python과 같은 Debian 릴리스·glibc — native npm 모듈(sharp·lightningcss·SWC) 위험이 가장 낮다. tag 존재·arm64 포함은 채택 때 registry로 확인 |
| `nginx` | 안정 줄 하나의 `-alpine@sha256:<index digest>` | gateway 이미지 | Debian 패키지 모듈이 필요한 곳(PinVi `libnginx-mod-http-geoip2`)은 같은 줄의 Debian tag를 쓴다 |
| `uv` | `ghcr.io/astral-sh/uv:0.11.21@sha256:ff07b86a…` | 복사 전용 단계 | tag만 쓰지 말고 digest를 병기 |

digest 값 자체는 이 문서에 고정하지 않는다. 채택하는 앱이 채택 시점에 `docker buildx imagetools inspect`로 고른 값을 쓰고, 같은 시기에 옮기는 앱끼리 같은 값을 쓰면 캐시를 공유한다. 앱 사이에 값을 맞추고 싶으면 T-510 문서에 "최근 채택 digest" 한 줄을 남겨 다음 앱이 따라가게 한다.

### 2.1 핀을 고를 때

- **digest는 multi-arch index(manifest list) digest**를 고른다. 단일 platform manifest digest는 다른 arch 빌드에서 실패하거나 엉뚱한 arch를 받는다.
- **tag에 배포판을 적는다**(`-slim-trixie`, `-trixie-slim`). 기본 tag(`3.12-slim`)는 다음 Debian 릴리스 때 뜻이 바뀐다. GDAL처럼 배포판이 버전 하한을 정하는 경우(geo `gdal>=3.8` — trixie 3.10, bookworm 3.6)에 특히 중요하다.
- DB·캐시·오브젝트 스토어 이미지(postgis·postgres·valkey·RustFS)와 시험 전용 이미지(Playwright)는 이 권장안의 범위 밖이다.

## 3. QEMU(arm64) 빌드 팁

odroid용 arm64 이미지는 개발 PC(WSL)에서 QEMU로 빌드한다(Manager ADR-67). 아래는 권장 팁이다.

1. **JS 빌드는 `--platform=$BUILDPLATFORM`에서**: `next build` 결과는 arch와 무관하다. 런타임 node_modules(native 모듈)만 대상 arch로 설치한다. 선례는 transport frontend·admin의 `target-dependencies` + BUILDPLATFORM `builder` 구조다.
2. **Python 의존은 wheel로**: `--only-binary=:all:`를 기본으로 하고 소스 빌드가 필요한 패키지만 예외로 둔다. 컴파일이 불가피한 패키지(GDAL 바인딩)는 arch·Python digest·라이브러리 버전별로 한 번만 빌드해 wheelhouse나 cache에 둔다. 쓰지 않는 컴파일 의존은 먼저 지운다.
3. **cache mount의 `id`에 arch를 넣는다**: pip·uv cache를 `--mount=type=cache`로 걸고 `id`에 용도·Python digest 앞자리·도구 버전·`${TARGETARCH}`를 넣는다(weather `weather-uv-py312-f77ac9e44ae9-uv01121-${TARGETARCH}` 선례). npm cache는 geo·transport·weather 공통 `kor-travel-web-npm-v2`가 선례다.
4. **빌드 도구는 builder 단계에만**: apt 레이어는 의존 설치보다, 의존 설치는 소스 COPY보다 앞에 둔다. 컴파일러·`-dev` 헤더는 runtime 이미지에 남기지 않는다.
5. **동시성 상한을 명시한다**: QEMU에서 호스트 CPU 수를 읽는 도구(Next `experimental.cpus`, setuptools `build_ext parallel`)는 builder의 CPU·메모리 예산에 맞춰 적는다(geo 2026-10-15 QEMU OOM 기록).
6. **buildx builder 하나를 공유한다**: 모든 arm64(및 amd64) 빌드는 개발 PC의 `docker-container` builder 하나(이름 예 `kt-multiarch`)를 쓰고 BuildKit GC 상한(`keepstorage`)을 정한다. 저장소마다 builder를 새로 만들면 베이스·cache를 나눠 쓰지 못한다. binfmt(`tonistiigi/binfmt:qemu-v9.2.2 --install arm64`)는 WSL 재시작마다 다시 건다.

## 4. 공용 사전 빌드 베이스(선택)

권장 digest를 맞추면 베이스 레이어는 공유되지만 그 위 `apt-get` 레이어는 저장소마다 문장이 달라 공유되지 않는다. 반복되는 부분(PGDG `postgresql-client-18`·`zstd`·`appuser`, geo의 `libgdal`·미리 빌드한 GDAL wheel)을 공용 베이스로 빼는 것은 **선택**이다. 레지스트리가 없으므로 개발 PC builder 안에만 두고 앱 빌드는 named build context로 받는다. 도입은 권장 베이스 전환 뒤 빌드 시간을 측정해 정한다. 자세한 후보는 [T-510](../tasks/T-510-container-base-image-uniformity.md) §제안 P-3.

## 5. 앱 팀이 할 일

1. 다음에 Dockerfile을 손볼 때(또는 각 저장소의 `[향후]` draft PR에서) §2 권장 베이스로 옮긴다.
2. 같은 PR에서 T-510 §조사가 그 저장소에 적은 최적화 항목(빌드 도구 분리·미사용 의존 제거·non-root·digest 병기)을 함께 본다.
3. 증거로 전후 이미지 크기와 amd64·arm64 빌드 시간(같은 builder, cold·warm)을 PR에 남긴다.
4. 권장과 다르게 남기는 것이 있으면 이유를 한 줄 적는다.
