# T-510 전 프로젝트 컨테이너 베이스 이미지 통일 권장안 — 조사·권장·도입 순서 — 완료 (2026-12-30, PR #377)

- 상태: DONE
- 우선순위: P3
- Gate: 문서 검증. 앱별 PR은 각 저장소 gate + amd64·arm64 이미지 빌드·기동 증거
- 선행: 없음
- 외부 선행: 없음(권장안). 앱별 이미지 제작·기동과 Manager의 arm64 운반 검증은 각 저장소에서 추적한다.

> **지위: 권장안(2026-12-18 소유자 결정).** 정책 변경이 아니다 — common은 앱 Dockerfile을 검사하거나 막지 않고, 검사기·`enforce` 승격·`versions.json` 강제 축을 두지 않는다. 앱 팀용 요약은 [컨테이너 베이스 이미지 권장안](../standards/container-base-images.md)이다. ADR은 필요 없다 — 나중에 이 권장을 필수로 바꾸기로 할 때만 ADR을 쓴다.

## 2026-12-30 Python 베이스 재확인

[권장안 §8.1](../standards/container-base-images.md#81-현황표)의 8개 소비 저장소에서 3.14 핀을 확인했다. [T-519](T-519-python-314.md)는 앱 이전과 Common의 최소 지원 3.12를 구분한다. 아래 2026-12-18 조사와 P-1의 초기 제안은 당시 기록이다. 새 이미지의 권장값은 [권장안 §3](../standards/container-base-images.md#3-권장-베이스)을 따른다.

## 2026-12-21 재확인

§최근 채택 digest에 7개 저장소에서 확인한 핀을 기록했다. 아래 초기 조사 중 Transport GDAL 제거 가설은 기각했다. 베이스 변경 후 실제 제작과 운영 판정은 서비스별 기록을 따른다.

## 2026-12-20 채택

저장소별 채택 PR과 확인 커밋은 [권장안 §8](../standards/container-base-images.md#8-앱별-현황과-개선-항목)에 연결했다. 실제 제작·배포 확인은 별도다. 아래 표는 초기 조사 기준이다.

> 조사는 각 저장소 `origin/main`을 코드로만 읽었다(이미지를 받거나 빌드하지 않음 — NOT_RUN(코드 읽기 조사)). digest가 가리키는 Python patch·Debian 릴리스처럼 코드에 적히지 않은 값은 **미확인**으로 표시했다.

## 목표

odroid(arm64)용 이미지는 2026-11-24 소유자 결정(운영 박스 빌드 금지, Manager ADR-67)부터 개발 PC(WSL)에서 QEMU 에뮬레이션으로 빌드한다. 빌드가 느리고, 앱마다 베이스가 달라 **같은 buildx builder 안에서도 캐시·레이어를 나눠 쓰지 못한다**(2026-12-18 관측: transport backend `python:3.12-slim@5e2bdb1b…`, geo dagster `python:3.12-slim@f77ac9e4…`, geo API `python:3.12-trixie`(full), transport frontend·admin과 geo UI가 같은 `node:26.13.1-alpine@6bd9ab43…`).

이 task는 다음을 정한다.

1. 7개 저장소의 모든 운영 이미지 베이스를 한 표로 고정한다(§조사).
2. geo API가 full `python:3.12-trixie`에서 slim으로 갈 수 있는지 판정한다(§geo API slim 판정).
3. 소수의 권장 베이스를 common 문서 한 곳([권장안](../standards/container-base-images.md))에 적는다(§제안). 앱 Dockerfile을 검사·강제하지 않는다.
4. QEMU 빌드를 빠르게 하는 빌드 단계 규칙과 **arm64 빌드 전체가 buildx builder 하나를 쓰는** 캐시 공유 목표를 적는다.
5. 앱별 작업량(S/M/L)·위험과 도입 순서를 고정한다.

## 고정 사실(조사 기준 커밋, 2026-12-18)

| 저장소 | 조사한 `origin/main` |
|---|---|
| kor-travel-map | `b3368302a` |
| pinvi | `80718c94` |
| kor-travel-geo | `dc034937` |
| kor-travel-transport | `1b66a859` |
| kor-travel-weather | `aa71e392` |
| kor-travel-concierge | `9a3c5ab` |
| kor-travel-docker-manager | `98327187` |
| kor-travel-common(이 문서의 기준) | `ef50e97` |

- **현행 common 정책**: `versions.json` `axes.python-image`는 `recommended: 3.12-slim`, `checked: false`, 비고 "Dockerfile 파싱은 도구 범위 밖"이다. `axes.node.image`는 `node:26.13.1-bookworm-slim`이며 [versions](../standards/versions.md) §2는 "Node Dockerfile은 정확 Node tag와 SHA256 digest를 핀한다. **배포판·libc는 앱별로 보존하며 중앙 레지스트리는 공통 digest 값을 강제하지 않는다**"고 적는다. 이 task는 권장안이라 그 문장을 **바꾸지 않는다** — 강제하지 않고 기본 선택지만 알린다. 나중에 권장을 필수로 바꾸면 그때 ADR로 이 문장을 고친다(§제안 P-0).
- [ci-deploy](../standards/ci-deploy.md) §7 CI-35는 `<image>:<tag>@sha256:<digest>` 병기를 요구한다. 형식만 규정하고 값은 앱이 고른다.
- Node Dockerfile의 FROM(tag+digest)은 이미 `tools/check_node_toolchain.mjs`(재사용 workflow 입력 `node-dockerfiles`)가 정적으로 읽는다 — Python·nginx·uv 베이스는 읽는 도구가 없다.
- 운영 박스 빌드 금지·레지스트리 없음: 이미지는 개발 PC에서 빌드해 tar로 옮기고 `docker load`한다(Manager `docs/prod-deployment.md` §2·ADR-67, dagster-host는 `scripts/dagster_host_image.py build --platform linux/arm64`). QEMU는 `tonistiigi/binfmt:qemu-v9.2.2 --install arm64`를 WSL 재시작마다 다시 건다. 자동 갱신 도구는 Renovate 없음, `templates/dependabot.yml`만 있다(ADR-005·ADR-008).
- arm64가 필요한 이미지는 odroid에서 도는 것뿐이다: geo(API·dagster·UI), transport(backend·frontend·admin·gateway), weather(python·web·gateway), Manager dagster-host(두 호스트). Map·PinVi·concierge는 n150(amd64)만이다(Map `docker-images.yml`은 `linux/amd64` 단일 platform으로 고정, `docs/deploy.md`에 arm64 병행 서술은 남아 있다).

## 조사 — 저장소별 이미지 베이스

표기: **D**=digest 핀(CI-35 충족), **T**=tag만, **–**=해당 없음. "OS"는 tag나 Dockerfile 주석에서 읽은 값이고, tag에 배포판이 없는 digest는 주석 근거로 추정한 값(*)이다.

### Python 이미지

| 저장소 · 이미지 | 베이스 | 핀 | Python / OS | 단계 | 설치하는 시스템 패키지(이유) | 사용자 | arch | 버전 핀·검사 |
|---|---|---|---|---|---|---|---|---|
| geo · API `docker/api.Dockerfile` | `python:3.12-trixie`(**full**) | **T** | 3.12 / trixie | 단일 | `build-essential`·`libgdal-dev`(GDAL Python 바인딩 컴파일), `gdal-bin`, `7zip`(7z 원천 검증 `infra/source_member_scan.py`), `curl`(healthcheck·PGDG 키), `git`(git+ common 의존), `gnupg`, PGDG `postgresql-client-18`·`zstd`(앱 내 백업·복원) — 빌드 도구가 런타임에 남는다 | **root** | amd64·arm64 | `gdal==$(gdal-config --version)` + lib/binding 일치 검사, pip cache `id=geo-gdal-py312`, `constraints-shared-python.txt` |
| geo · dagster `kor-travel-geo-dagster/docker/dagster.Dockerfile` | `python:3.12-slim@sha256:f77ac9e4…` | **D** | 3.12.14 / trixie(주석: 2026-09-29 `3.12-slim` 해석값) | builder→runtime | builder: `build-essential curl git gdal-bin libgdal-dev`(GDAL wheel 빌드, `parallel=1`로 OOM 회피). runtime: `gdal-bin`(libgdal 공유 라이브러리), `7zip`, PGDG `postgresql-client-18`·`zstd`(백업·복원 op), `curl gnupg`는 purge | `appuser` | amd64·arm64 | builder·runtime 같은 digest 강제(`tests/test_image_constraints.py`), `constraints-dagster.txt` |
| transport · backend `backend/Dockerfile` | `python:3.12-slim@sha256:5e2bdb1b…` | **D** | 3.12 / trixie*(주석 "trixie=17") | 단일(+BUILDPLATFORM Node UI 단계) | `ca-certificates curl`, PGDG `postgresql-client-18`(pg_dump), `git`, **`libgdal-dev g++` + GDAL 바인딩 컴파일**, `playwright install --with-deps chromium`(Opinet 실험 수집기) — 컴파일러가 런타임에 남는다 | **root** | amd64·arm64 | `uv export --locked` → `pip --no-deps`, uv `0.11.21@ff07b86a…`, pip cache `id=transport-pip-py312`(ABI·glibc·GDAL별 하위 경로) |
| weather · python `deploy/Dockerfile.python` | `python:3.12-slim@sha256:f77ac9e4…` | **D** | 3.12.14 / trixie | 단일(API·code server 겸용, `INSTALL_DAGSTER`) | `git ca-certificates curl`(healthcheck) | root(USER 없음) | amd64·arm64(`deploy/README.md`가 digest의 manifest list에 arm64가 있는지 확인을 요구) | `uv sync --locked`, cache `id=weather-uv-py312-f77ac9e44ae9-uv01121-${TARGETARCH}`, uv 이미지는 `0.11.21` **T** |
| concierge · `Dockerfile.python`(api·mcp·dagster target) | `python:3.12-slim` | **T** | 3.12 / 미확인 | runtime→dagster·api target | `ffmpeg`(대표 프레임), `ca-certificates curl`(healthcheck), `git` | dagster target만 `concierge`(uid 10001), api는 root | amd64 | `application-constraints.txt` + `--build-constraint`, lock 없음 |
| PinVi · api `apps/api/Dockerfile` | `python:3.12-slim@sha256:7a8b4750…` | **D** | 3.12 / trixie*(주석 "trixie=17") | 단일 | PGDG `postgresql-client-18`, `libpq5`, `git`, `curl`(healthcheck) | root | amd64(+`docker-images.yml` tag push는 amd64·arm64) | `uv export --locked`·`build-constraints.txt`·pip `==26.3`, uv `0.11.21@ff07b86a…` |
| PinVi · etl `apps/etl/Dockerfile` | `python:3.12-slim@sha256:7a8b4750…` | **D** | 3.12 / trixie* | 단일 | `curl git libpq5` | root | amd64 | 같은 방식 |
| Map · api `docker/api.Dockerfile` | `python@sha256:57cd7c3a…`(**tag 없는 digest**) | **D**(tag 없음, CI-35 형식 불일치) | 3.12 / trixie*(2026-08-25 `python:3.12-slim`을 digest로 교체한 커밋 `62059e818`) | builder→runtime | builder: `build-essential curl git`. runtime: `ca-certificates curl` | `appuser` | amd64 | `constraints-dagster.txt`, 베이스 reference·id를 OCI label로 기록(application 300 baseline provenance — tag 재해석 금지가 이유) |
| Map · dagster `docker/dagster.Dockerfile` | 같은 digest | **D** | 같음 | builder→runtime | builder: `build-essential curl git`. runtime: `ca-certificates` | `appuser` | amd64 | 같음 |
| Manager · dagster-host `docker/dagster-host/Dockerfile` | `python:3.12-slim@sha256:7a8b4750…` | **D** | 3.12 / trixie* | 단일 | 없음(`--require-hashes --only-binary=:all:` 잠금본, vendored common wheel) | `dagster`(uid 10001) | amd64·arm64(`scripts/dagster_host_image.py`) | 해시 잠금 `requirements.txt`, 내용 해시 tag `kor-travel-dagster-host:f44779a4…` |

**Python 요약**: 전부 CPython **3.12** 한 줄이다(공유 Dagster host가 serve하는 code server 줄을 맞춘다는 weather 주석). 그러나 베이스는 **다섯 갈래**다 — `f77ac9e4`(geo dagster·weather), `7a8b4750`(PinVi 둘·Manager), `5e2bdb1b`(transport), `57cd7c3a`(Map 둘, tag 없음), tag만(geo API full trixie, concierge slim). PGDG `postgresql-client-18` 설치 블록은 geo 둘·transport·PinVi api 네 곳에 **거의 같은 문장으로** 복제돼 있다.

### Node·nginx·도구 이미지

| 저장소 · 이미지 | 베이스 | 핀 | 비고 |
|---|---|---|---|
| geo · UI `kor-travel-geo-ui/Dockerfile` | `node:26.13.1-alpine@sha256:6bd9ab43…` | D | deps·builder·runner 전부 대상 arch(QEMU에서 `next build`), `node` 사용자, Next `experimental.cpus=2`(QEMU OOM 대응, geo `docs/reviews/2026-10-15-local-arm64-build-budget.md`) |
| transport · frontend·admin `frontend/Dockerfile`·`packages/kor-travel-transport-admin/frontend/Dockerfile` | 같은 alpine digest | D | **선례**: 대상 arch `target-dependencies`(런타임 node_modules) + `--platform=$BUILDPLATFORM` `dependencies`·`builder`(next build는 호스트 CPU), `node` 사용자 |
| transport · backend의 fuel MCP UI 단계 | 같은 alpine digest, `--platform=$BUILDPLATFORM` | D | 결과 HTML만 Python 이미지로 복사 |
| weather · web `deploy/Dockerfile.web` | 같은 alpine digest | D | 전 단계 대상 arch, `node` 사용자 |
| Map · frontend `docker/frontend.Dockerfile` | `node:26.13.1-bookworm-slim@sha256:5df79989…` | D | `node` 사용자, curl은 정적 설치 스크립트 |
| PinVi · web `apps/web/Dockerfile` | 같은 bookworm-slim digest | D | `node` 사용자 |
| concierge · frontend `frontend/Dockerfile` | 같은 bookworm-slim digest | D | `node` 사용자 |
| Map · `docker/c7-playwright.Dockerfile`(시험 전용) | bookworm-slim digest + `mcr.microsoft.com/playwright:v1.65.0-noble@…` | D | 운영 이미지 아님 — 범위 밖 |
| transport · `backend/Dockerfile.dagster-gateway`, Manager compose `kor-travel-dagster-gateway` | `nginx:1.27-alpine@sha256:65645c7b…` | D | `openssl` 추가 |
| transport · `deploy/transport-fuel/Dockerfile.gateway`, weather · `deploy/Dockerfile.dagster-gateway` | `nginx:1.27-alpine` | **T** | 같은 이미지인데 digest 없음 |
| PinVi · `infra/nginx/Dockerfile` | `nginx:1.27-bookworm@sha256:6784fb08…` | D | Debian 패키지 `libnginx-mod-http-geoip2` 때문에 Debian 계열 |
| uv(복사 전용 단계) | `ghcr.io/astral-sh/uv:0.11.21` | PinVi·transport D(`ff07b86a…`), weather **T** | 런타임에 남지 않음 |

**Node 요약**: Node 버전은 전부 **26.13.1**로 이미 같다(ADR-018). 배포판만 둘로 갈린다 — alpine(musl): geo UI·transport 셋·weather / bookworm-slim(glibc): Map·PinVi·concierge. Python 쪽은 trixie인데 Node glibc 쪽은 bookworm이라 **Debian 릴리스도 둘**이다. nginx는 1.27(mainline 지난 줄)에 alpine·bookworm 두 갈래, digest 유무도 섞였다.

## geo API slim 판정

**판정: 가능하다(권고). 단 slim도 반드시 trixie여야 하고, builder→runtime 2단계로 바꾸는 M~L 작업이다.**

근거와 필요 조건:

1. **선례가 같은 저장소 안에 있다.** geo dagster 이미지는 이미 `python:3.12-slim`(trixie, `f77ac9e4`) 위에서 같은 `[loaders]` 경로(shp·navi·sppn 로더의 `osgeo`)를 운영 중이다. API가 쓰는 GDAL 기능은 dagster와 같은 main 라이브러리 코드다.
2. **GDAL 버전 하한 `gdal>=3.8`은 배포판으로 정해진다.** trixie의 GDAL은 3.10.3이다(geo ADR-070 D7·`2026-10-15-local-arm64-build-budget.md`가 arm64 빌드에서 확인). bookworm은 3.6 계열이라 하한을 못 넘는다 — 그래서 tag를 `3.12-slim`이 아니라 **`3.12-slim-trixie`처럼 배포판을 명시**해야 다음 Debian(forky)으로 기본값이 넘어갈 때 조용히 바뀌지 않는다(digest 핀이 이미 막지만 갱신 때 사람이 고르는 tag도 고정한다).
3. **PyPI `GDAL` 패키지는 wheel을 내지 않는다(sdist만).** amd64·arm64 모두 `libgdal-dev` 헤더로 컴파일해야 하고, 바인딩 버전은 시스템 libgdal과 같아야 한다(현행 `gdal==$(gdal-config --version)` + 일치 검사 유지). 컴파일은 **builder 단계에만** 두고, runtime에는 공유 라이브러리(`libgdal36` — trixie의 GDAL 3.10 패키지 이름, 착수 때 `apt-cache policy`로 확인)만 둔다. geo `src`·dagster·`scripts`에는 GDAL CLI(`ogr2ogr`·`gdalinfo` 등) 호출이 없다(`scripts/capture_deployment_envelope.py`의 `gdalinfo --version` 진단만) — CLI가 꼭 필요 없으면 `gdal-bin` 대신 `libgdal36`만 넣어 더 줄일 수 있다(확인 항목 V-4).
4. **`[loaders]`의 나머지 넷(`geopandas`·`shapely`·`fiona`·`pyogrio`)은 geo 코드 어디서도 import하지 않는다**(`origin/main` 전체 grep 0건; `osgeo`만 `loaders/shp/polygons_loader.py`·`loaders/sppn_makarea_loader.py`에서 씀). fiona·pyogrio의 manylinux wheel은 **자기 libgdal을 따로 묶어** 이미지에 GDAL이 두 벌 들어간다. extra에서 빼면 이미지가 줄고 QEMU 설치 시간도 준다 — 단 geo 저장소의 결정이라 이 task는 후보로만 적는다(확인 항목 V-5). 남긴다면 x86_64·aarch64 manylinux wheel이 핀 버전에 있는지 `pip download --only-binary=:all: --platform manylinux_2_28_aarch64`로 확인한다.
5. **런타임 apt 목록(slim-trixie)**: `ca-certificates`, `curl`(healthcheck exec), `libgdal36`(또는 `gdal-bin`), `7zip`, PGDG `postgresql-client-18`, `zstd`. **builder 전용**: `build-essential`, `libgdal-dev`, `git`(git+ common 의존), `gnupg`(PGDG 키 — runtime에서는 키 파일만 복사하거나 설치 뒤 purge, dagster 선례).

위험:

| ID | 위험 | 대응 |
|---|---|---|
| G-1 | API는 지금 **root**·editable(`pip install -e`) 단일 단계다. non-root·`--prefix` 설치로 바꾸면 `/app/data`(백업·원천·materialize 마운트) 쓰기 권한이 달라진다 | dagster의 `appuser` + `chown` 패턴을 따르고, Manager compose 마운트의 호스트 쪽 소유권을 같은 PR 쌍에서 맞춘다 |
| G-2 | full 이미지에만 있던 런타임 공유 라이브러리(예: libgdal의 선택 드라이버가 끌어오는 것)를 slim에서 빠뜨린다 | `libgdal36`의 의존을 apt가 끌어오므로 빠질 일은 드물지만, `ldd`로 `_gdal*.so`·`_ogr*.so`의 `not found` 0건을 빌드 단계에서 검사한다 |
| G-3 | QEMU arm64에서 GDAL 바인딩 컴파일이 OOM(2026-10-15 CPU2·2GiB, 659초 실패) | `parallel=1` 유지 + §제안 P-4의 사전 빌드 wheel로 앱 빌드에서 컴파일 자체를 없앤다 |
| G-4 | API와 dagster가 다른 Python digest면 GDAL wheel cache(`geo-gdal-py312`)의 ABI 하위 경로가 갈린다 | 두 이미지를 같은 권장 digest로 묶는다(이 task의 목적 자체) |
| G-5 | 크기·빌드 시간 개선을 측정 없이 주장 | 전후 `docker image ls` 크기와 amd64·arm64 빌드 시간을 같은 builder·cold/warm 두 번씩 evidence로 남긴다 |

검증(착수 때, geo PR 몫):

- V-1 두 arch 빌드: `docker buildx build --platform linux/amd64,linux/arm64 -f docker/api.Dockerfile .`(같은 builder, cold·warm 각 1회 시간 기록).
- V-2 이미지 안 확인: `python -c "from osgeo import gdal, ogr; print(gdal.__version__)"` = `gdal-config --version`(기존 일치 검사), `pg_dump --version` 18.x, `7z` 존재, `id -u` ≠ 0, `ldd` not found 0건.
- V-3 기능: geo 시험 묶음을 이미지 안에서 실행(로더 fixture shp·navi·sppn 포함), API 기동 뒤 `/v1/healthz`·`/v1/readyz`, 원천 rebuild dry-run 1회.
- V-4 `gdal-bin` 제거 가능 여부: 런타임 경로의 GDAL CLI 호출 grep 0건 확인 후 `libgdal36`만으로 V-3 재실행.
- V-5 `[loaders]` 미사용 넷 제거 가능 여부: import grep 0건 + 시험 통과(geo 저장소 결정).
- V-6 odroid 배포는 Manager 절차대로 tar 운반 → canary 기동 → 기존 이미지로 되돌리기 리허설 1회.

## 제안

### P-0 지위 — 권장안, ADR 없음

이 task는 [versions](../standards/versions.md) §2의 "배포판·libc는 앱별로 보존, 중앙은 digest를 강제하지 않는다"를 **바꾸지 않는다.** 권장 베이스는 [컨테이너 베이스 이미지 권장안](../standards/container-base-images.md)에 적고, 앱은 다음에 Dockerfile을 손볼 때 따른다. 검사기·`enforce` 승격·`versions.json` 강제 축은 만들지 않는다. **ADR은 나중에 권장을 필수(MUST)로 바꾸기로 할 때만** 쓴다(그때 versions §2와 ci-deploy §7을 함께 고친다).

### P-1 권장 베이스 집합(작게)

> 2026-12-18 초기 제안이다. 실제 채택 이력은 [최근 채택 digest](#최근-채택-digest)에 있다.

| 키 | 권장 | 쓰는 곳 | 비고 |
|---|---|---|---|
| `python-runtime` | `python:3.12-slim-trixie@sha256:<multi-arch index digest>` | 모든 Python 이미지(builder·runtime 둘 다) | 3.13은 **전 저장소가 한 번에** 올릴 때만(공유 Dagster host·code server 줄, PinVi·Manager 해시 잠금, geo GDAL wheel ABI가 함께 움직인다) — 별도 task |
| `node-runtime` | `node:26.13.1-trixie-slim@sha256:<index digest>`(권장, 아래 O-1) | 모든 Node 이미지 | 아래 O-1 |
| `nginx` | `nginx:<안정 줄>-alpine@sha256:<index digest>` + Pinvi 선택 edge는 `debian:trixie-slim@…`에서 nginx와 GeoIP2 모듈을 같은 Debian 패키지 저장소에서 설치([권장안](../standards/container-base-images.md) §5.3) — O-3 | gateway 넷·Manager compose gateway | 1.27은 지난 mainline 줄 |
| `uv` | `ghcr.io/astral-sh/uv:0.11.21@sha256:ff07b86a…` | 복사 전용 단계 | weather의 tag만 핀을 digest로 |

규칙:

- **digest는 multi-arch index(manifest list) digest**여야 한다. 단일 platform manifest digest를 핀하면 다른 arch 빌드가 실패하거나 엉뚱한 arch를 받는다. Map의 `python@sha256:57cd7c3a…`가 index인지 amd64 manifest인지는 **미확인**이다(Map은 amd64 단일 빌드라 지금은 드러나지 않는다).
- tag에 배포판을 적는다(`-slim-trixie`, `-trixie-slim`). 기본 tag(`3.12-slim`)는 다음 Debian 릴리스 때 뜻이 바뀐다.
- 시험 전용 이미지(Playwright), DB 이미지(postgis·postgres·valkey), RustFS는 범위 밖이다(DB는 versions의 별도 트랙).

**O-1 Node 배포판 — 권장 `trixie-slim`(glibc)**: Python과 같은 Debian 릴리스라 apt 이름·CVE 추적·curl 설치 스크립트가 하나로 줄고, glibc라 native npm 모듈(sharp·lightningcss·SWC) 호환 위험이 가장 낮다. 대가는 alpine 쪽 5개 이미지(geo UI·transport 셋·weather)의 이전과 약간 큰 이미지다. 반대로 alpine을 고르면 bookworm-slim 쪽 3개(Map·PinVi·concierge)가 musl로 옮긴다. 어느 쪽이든 **둘 중 하나로** 줄이는 것이 목적이다. `node:26.13.1-trixie-slim` tag의 존재와 arm64 포함은 착수 때 registry로 확인한다.

### P-2 한 곳에 적고, 강제하지 않는다

- 권장 베이스는 [권장안](../standards/container-base-images.md) §3 한 곳에 적는다. `versions.json`의 `axes.python-image`(`checked: false`)·`axes.node.image`는 그대로 두며 이 task가 고치지 않는다(바꾸려면 별도 common PR).
- **검사기·재사용 workflow 입력·`enforce` 승격은 만들지 않는다.** 앱이 권장과 다르게 남기면 Dockerfile 주석이나 PR 본문에 이유 한 줄이면 된다.
- digest 값은 채택하는 앱이 채택 때 `docker buildx imagetools inspect`로 index digest·arm64 포함을 확인해 고른다. 같은 시기에 옮기는 앱끼리 같은 값을 쓰면 캐시를 공유하므로, 처음 채택한 앱이 고른 값을 이 문서 §최근 채택 digest에 한 줄 남겨 다음 앱이 따라간다.
- Renovate·dependabot docker 생태계 도입은 T-507 재평가로 넘긴다.

### 최근 채택 digest

앱이 권장 베이스로 옮길 때 고른 index digest를 한 줄 남긴다(절차는 [권장안](../standards/container-base-images.md) §4.3). 다음 앱은 이 값을 우선 써서 builder 캐시를 공유한다.

| 키 | tag | index digest | 확인 날짜 | 저장소 PR |
|---|---|---|---|---|
| python-runtime | `python:3.14-slim-trixie` | `sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0` | 2026-12-30 | [8개 앱의 전환 PR과 확인 커밋](../standards/container-base-images.md#81-현황표) |
| node-runtime | `node:26.15.1-trixie-slim` | `sha256:a74d637856659a6f5bb7e8e815a0c9c0be1901711ae0d0279c1e8a53e8d0c27e` | 2026-12-22 | common #308(다음 앱 PR이 쓸 값) |
| uv | `ghcr.io/astral-sh/uv:0.14.0` | `sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f` | 2026-12-22 | common #308(다음 앱 PR이 쓸 값) |
| debian | `debian:trixie-slim` | `sha256:353279db7fe205451ab3aaf24621c31ce51c344b72fc8a1e9e8003dc03833747` | 2026-12-21 | Pinvi #923 선택 edge |
| uv | `ghcr.io/astral-sh/uv:0.11.21` | `sha256:ff07b86af50d4d9391d9daf4ff89ce427bc544f9aae87057e69a1cc0aa369946` | 2026-12-21 | Weather #394·Transport #427(유지)·Pinvi #923(유지) |
| nginx | `nginx:1.30-alpine` | `sha256:83cc137be6094da4a311e2882a048eb15d463ff06250f4c05dd611d27468bdce` | 2026-12-21 | Manager #732·Weather #394·Transport #427 |
| node-runtime | `node:26.13.1-trixie-slim` | `sha256:abe7e5a82b61a8ef67b315b85497c9e65173387ccf2f4a029248184b8e020be5` | 2026-12-21 | §8의 앱 6곳 |
| python-runtime | `python:3.12-slim-trixie` | `sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14` | 2026-12-21 | §8의 저장소 7곳 |

12월 21~22일에 기록한 핀은 당시 `docker buildx imagetools inspect "$REF" --raw`로 읽고 원문 SHA-256과 Linux amd64·arm64 자식 manifest의 존재를 확인했다. [저장소별 근거와 배포 검증](../standards/container-base-images.md) §8에 확인 커밋과 PR을 연결했다. 플랫폼 목록은 이미지 빌드·기동 성공을 증명하지 않는다.

#### Python 3.14의 Docker Hub 원문 대조

2026-12-30 10:47:27~10:47:47 KST에 Ubuntu-26.04 WSL2에서 공개 `docker.io/library/python`의 위 3.14 **고정 index**를 읽었다. `docker buildx imagetools inspect --raw`로 받은 바이트를 JSON 변환 전에 `sha256sum`으로 대조했다. OCI index는 10,373바이트였고 SHA-256이 위 핀과 일치했다. 플랫폼별로 index에서 선택한 digest를 다시 조회해 각 OCI image manifest의 원문 해시와 길이가 index의 `digest`와 `size`에 모두 일치함을 확인했다.

| index의 플랫폼 | 자식 manifest digest | 원문 바이트 |
|---|---|---|
| `linux/amd64` | `sha256:8548aabd3961a19911cca28aabb3791b9301a018a99af27e5105b49db1b15b12` | 1,746 |
| `linux/arm64/v8` | `sha256:078a9749779e596fb8de1df43eec3501f730393f537766141fddf557b376d179` | 1,748 |

두 플랫폼 항목의 `org.opencontainers.image.version` 주석은 `3.14.11-slim-trixie`였다. 재확인할 때는 확인할 index 또는 자식 digest 전체(`sha256:` 포함)를 `DIGEST`에 넣고 다음 명령을 실행한다.

```bash
docker buildx imagetools inspect --raw "docker.io/library/python@${DIGEST}" > manifest.raw
sha256sum manifest.raw
wc -c < manifest.raw
```

레이어와 이미지 설정 본문은 받지 않았다. 이 측정으로 수용 기준 3의 베이스 플랫폼 구성만 확인했다. 앱별 최종 이미지의 빌드·기동과 `docker image inspect` 결과, 기준 4의 캐시 측정, 기준 5의 Geo 실행·복구는 별도 증거가 필요하다.

### P-3 공용 사전 빌드 베이스(선택)

권장 digest를 맞추면 **베이스 레이어**는 공유되지만, 그 위의 `apt-get` 레이어는 RUN 문장이 저장소마다 달라 공유되지 않는다. 같은 문장이 반복되는 부분만 공용 이미지로 뺀다.

| 이미지(가칭) | 내용 | 쓰는 곳 |
|---|---|---|
| `kor-travel-python-base:<내용 해시>` | 권장 Python + `ca-certificates curl` + PGDG 키·`postgresql-client-18`·`zstd` + 시스템 사용자 `appuser` + `kortravelcommon.build_bytecode --stdlib` 결과 | geo 둘·transport·PinVi api(PG client 필요), 나머지는 권장 Python 직접 |
| `kor-travel-geo-runtime-base:<내용 해시>` | 위 + `libgdal36`·`7zip` + 같은 digest·GDAL 버전으로 미리 빌드한 `GDAL` wheel(`/opt/wheels`) | geo API·dagster(transport가 GDAL을 계속 쓴다면 함께) |

- 레지스트리가 없으므로(Manager ADR-58·67) 공용 베이스는 **개발 PC의 builder 안에만** 있으면 된다: 앱 빌드는 `--build-context base=docker-image://…` 또는 `oci-layout://` named context로 받고, 운영 박스에는 앱 이미지 tar가 그 레이어를 포함해 간다(`docker load`는 이미 있는 레이어를 다시 쓰지 않는다).
- 내용 해시 tag와 provenance label(Manager dagster-host 선례)을 붙이고, 공용 베이스의 정의는 common이 갖되 빌드는 Manager 스크립트가 한다(운영 박스 빌드 금지와 같은 경로).
- 도입 여부는 O-2 — P-1·P-2만으로도 캐시 공유의 대부분이 생기므로 측정(§수용 기준 5) 뒤 정한다.

### P-4 QEMU 빌드 규칙

1. **JS 빌드는 `--platform=$BUILDPLATFORM`에서**: `next build` 결과(`.next/standalone`의 JS)는 arch와 무관하다. 런타임 node_modules(native 모듈)만 대상 arch로 설치한다 — transport frontend·admin의 `target-dependencies` + BUILDPLATFORM `builder` 구조가 선례다. geo UI·weather web·Map·PinVi·concierge는 지금 대상 arch에서 `next build`를 돌린다.
2. **Python 의존은 wheel로**: `--only-binary=:all:`를 기본으로 하고 소스 빌드가 필요한 패키지는 목록으로 예외를 둔다. 컴파일이 불가피한 GDAL 바인딩은 arch·Python digest·GDAL 버전별로 **한 번만** 빌드해 P-3 베이스나 builder cache의 wheelhouse에 둔다.
3. **cache mount**: pip·uv cache를 `--mount=type=cache`로 걸고 `id`에 용도·Python digest 앞자리·도구 버전·`${TARGETARCH}`를 넣는다(weather `weather-uv-py312-f77ac9e44ae9-uv01121-${TARGETARCH}` 선례). 저장소 간 공유하려면 id 이름 규칙을 common이 정한다(예: `kt-pip-<digest12>-<arch>`, `kt-npm-v2`는 이미 geo·transport·weather 공통 `kor-travel-web-npm-v2`).
4. **apt 레이어는 의존 설치보다 앞, 소스 COPY보다 앞**에 두고(대부분 이미 그렇다), 빌드 도구는 builder 단계에만 둔다 — 지금 geo API·transport backend는 컴파일러가 런타임 이미지에 남는다.
5. **동시성 상한**: QEMU에서 호스트 CPU 수를 읽는 도구(Next `experimental.cpus`, setuptools `build_ext parallel`)는 builder의 CPU·메모리 예산에 맞춰 명시한다(geo 2026-10-15 OOM 기록).
6. **builder 하나**: 모든 arm64(및 amd64) 빌드는 개발 PC의 **buildx builder 하나**(`docker-container` driver, 이름 예 `kt-multiarch`)를 쓴다. BuildKit GC 상한(`keepstorage`)을 정하고, 저장소별 builder를 새로 만들지 않는다. builder 생성·binfmt 설치·GC 설정은 Manager 문서의 운반 절차 한 곳에 둔다. 레지스트리가 없으므로 외부 cache export는 `type=local`(개발 PC 디렉터리)만 선택적으로 쓴다.

### P-5 정리 후보(조사 중 발견, 각 저장소 결정)

- **transport backend의 GDAL 유지**. VadaHub의 SHP 처리에서 osgeo를 지연 import한다. #427의 다단계 빌드와 #428의 ARM64 실행 보완을 보존한다.
- **transport backend의 Playwright Chromium**(`--with-deps`): 실험 수집기용으로 운영 이미지에 상주한다. arm64 지원·크기를 확인하고, 필요하면 수집기 전용 target으로 분리한다.
- **geo `[loaders]`의 미사용 넷**: §geo API slim 판정 4.
- **concierge·weather·transport gateway의 tag만 핀**: CI-35 위반 — 권장 베이스 전환 때 함께 고친다.

## 도입 순서와 작업량

| 순서 | 대상 | 일 | 크기 | 위험 |
|---|---|---|---|---|
| 0 | common | [권장안](../standards/container-base-images.md) 문서(이 PR) | S | 없음 — 강제·검사 없음 |
| 1 | kor-travel-docker-manager | builder 하나·binfmt·GC 절차 문서, dagster-host를 권장 Python digest로(내용 해시 tag가 바뀌어 공유 plane 재생성 필요) | S~M | dagster-host 교체는 plane 재기동 — 운반 순서(ADR-67) 그대로 |
| 2 | weather | python digest 교체(현재 `f77ac9e4`), uv 이미지 digest 핀, web(O-1 결과에 따라) BUILDPLATFORM 빌드, gateway digest | S | uv cache id의 digest 앞자리도 바뀐다 |
| 3 | geo dagster | digest 교체, (O-2면) geo-runtime-base 사용 | S | builder·runtime 같은 digest 시험(`test_image_constraints.py`) 갱신 |
| 4 | **geo API** | full trixie → 권장 slim, builder→runtime 2단계, non-root, 런타임 apt 축소(§geo API slim 판정) | **M~L** | G-1~G-5 |
| 5 | geo UI | (O-1) 배포판 이전, BUILDPLATFORM `next build` | S | native 모듈 대상 arch 설치 확인 |
| 6 | transport | backend digest 교체·builder 분리·GDAL 유지(P-5)·Playwright 분리 검토, frontend·admin(O-1), gateway 둘 digest | **M** | 이미지 안 회귀 시험이 Dockerfile 문자열을 대조한다(`test_app_pip_cache_contract.py` 등) — 같은 PR에서 갱신 |
| 7 | PinVi | api·etl digest 교체(`7a8b4750` → 권장), web(O-1), nginx(O-3) | S~M | 이미지 provenance 검증 스크립트·release export 절차 |
| 8 | concierge | tag만 → 권장 digest, frontend(O-1) | S | ffmpeg 패키지 크기 — 그대로 |
| 9 | Map | tag 없는 digest → 권장(형식은 매니페스트 예외 또는 tag 병기로), frontend(O-1) | **M** | application baseline provenance(베이스 reference·id label, Manager `map_application_candidate`)가 베이스를 고정값으로 대조한다 — 베이스 교체는 새 baseline 후보 절차 |

순서 근거: odroid(arm64) 이미지가 QEMU 비용의 전부이므로 odroid 쪽(1~6)을 먼저 하고, n150 전용(7~9)은 뒤에 둔다. 2·3은 이미 같은 `f77ac9e4`라 새 권장 베이스으로 옮기는 비용이 가장 작다. geo API는 가장 큰 이득(빌드 도구·full 이미지 제거)이자 가장 큰 변경이라 같은 저장소의 dagster를 먼저 옮겨 GDAL wheel 경로를 검증한 뒤에 한다.

## 열린 선택(권장값과 함께)

권장안이라 소유자 결정을 기다리지 않는다. 아래는 권장값이며 앱 PR이 다른 값을 고르면 이유를 적는다.

| ID | 질문 | 권장 |
|---|---|---|
| O-1 | Node 권장 배포판: `trixie-slim`(glibc) vs `alpine`(musl) | `trixie-slim` — Python과 같은 Debian, native 모듈 위험 최소 |
| O-2 | 공용 사전 빌드 베이스(P-3) 도입 | 선택. 권장 베이스 전환 뒤 빌드 시간 측정 후 결정. geo-runtime-base는 GDAL 컴파일 제거 효과가 커서 우선 후보 |
| O-3 | nginx 줄과 배포판(PinVi geoip2 예외 포함) | 안정 줄 하나 + alpine, PinVi만 Debian 예외 |
| O-4 | Python 3.13 상향 시점 | 이 task와 분리. 베이스 통일을 먼저 끝낸 뒤 전 저장소 동시 상향 |

## 구현 범위(이 PR)

이 문서, [tasks](../tasks.md) 요약 행, 앱 팀용 [권장안](../standards/container-base-images.md)과 [standards 색인](../standards/README.md) 행만 추가한다. 코드·`versions.json`·ADR·기존 표준 문서의 규칙은 바꾸지 않는다.

앱별 적용은 각 저장소의 `[향후]` draft PR에서 진행한다(map·pinvi·geo·weather·transport·concierge·docker-manager).

## 범위 밖

- 앱 저장소 Dockerfile 수정(각 저장소 PR 몫 — common은 앱 저장소를 고치지 않는다).
- DB·캐시·오브젝트 스토어 이미지(postgis·postgres·valkey·RustFS), 시험 전용 이미지(Playwright).
- 레지스트리 도입(Manager ADR-58 재검토 조건 — 호스트 셋 이상).
- 베이스 강제(검사기·`enforce`·versions §2 변경) — 필요해지면 ADR로 별도 결정.
- Python 3.13 상향(O-4).

## 예상 변경 파일(착수 때)

- common: 이 PR 뒤에는 §최근 채택 digest 한 줄 정도. 강제로 바꾸기로 하면 그때 ADR·`versions.json`·versions §2·검사기(별도 task).
- 앱: 위 §조사 표의 Dockerfile과 그 Dockerfile 문자열을 대조하는 각 저장소 시험, Manager 운반 문서.

## 수용 기준

이 task(common, 권장안):

1. [권장안](../standards/container-base-images.md)이 권장 베이스·핀 고르는 법·QEMU 팁·선택 사전 빌드 베이스를 적고 색인에 올라 있다.
2. 강제 장치(검사기·`enforce`·versions 강제 축)를 만들지 않는다.

앱 저장소 적용(각 `[향후]` PR의 기준, 참고):

3. 바꾼 이미지가 권장 베이스(index digest, amd64·arm64 포함 확인)로 빌드되고 `docker image inspect` arch가 evidence에 있다.
4. **캐시 공유 측정**: 같은 builder에서 arm64 빌드(cold 1회·warm 1회) 시간과 builder 디스크 사용량을 전환 전후로 기록한다. 개선이 없으면 P-3 도입 근거로 쓰지 않는다.
5. geo API가 slim으로 V-1~V-3·V-6를 통과한다.

## 검증 명령

이 PR(문서만):

```bash
python tools/validate_plan.py
python tools/validate_document_links.py
```

앱 적용 때(참고, 실행 증거 아님): `docker buildx imagetools inspect <image>@<digest>`(index·platform 확인), 앱별 `docker buildx build --platform linux/amd64,linux/arm64 --builder kt-multiarch …`, §geo API slim 판정 V-1~V-6.

## Evidence

- 2026-12-18 초기 조사: 코드 읽기 조사만(§고정 사실의 커밋). 이미지 pull·빌드·registry 조회 NOT_RUN(코드 읽기 조사). digest가 가리키는 Python patch·Debian 릴리스 중 주석에 없는 값(`7a8b4750`·`5e2bdb1b`·`57cd7c3a`)은 미확인.
- 앱 적용 뒤: 수용 기준 3~5의 증거는 각 앱 PR에 둔다.

## Rollback

- common: 문서만이므로 되돌림은 PR revert다.
- 앱: 베이스 교체는 Dockerfile 한 줄(또는 단계 구조) 변경이라 앱 PR revert + 이전 이미지 tar 재적재로 되돌린다. geo API 2단계 전환은 이전 이미지를 운영 박스에 남겨 두고(`docker image ls`로 확인) canary 실패 시 compose 이미지 변수를 되돌린다.
- 앱 PR 중단 조건: 권장 digest가 arm64를 포함하지 않음, geo API V-2(GDAL 일치·`ldd`) 실패, Map baseline provenance 절차 미완 — 이 중 하나면 해당 단계로 넘어가지 않는다.

## 종료 (2026-12-30)

[이미지 권장안](../standards/container-base-images.md)에 Python 3.14의 현재 고정값과 운용 범위를 보완했다. 8개 앱의 Dockerfile과 Docker Hub의 고정 index, linux/amd64와 linux/arm64의 자식 manifest를 대조했다. Common 패키지의 최소 지원은 3.12다. 강제 검사 축은 추가하지 않았다. 기존 versions.json의 python-image는 3.12 시점의 검사하지 않는 참고값이다.

Transport의 백엔드가 더 이상 없는 두 입력 파일을 요구한 문제도 [#491](https://github.com/digitie/kor-travel-transport/pull/491)의 `3e9504f0`에서 고쳤다. 컨테이너 계약 시험 15건이 통과했고, WSL ext4 로컬 Docker에서 linux/arm64를 대상으로 fuel-mcp-ui-export 빌드를 마쳤다. 앱별 전체 이미지의 아키텍처, 캐시 전후 실측, GDAL과 배포 확인은 각 앱 적용의 기준이다. 이 작업에서는 Common 권장안의 수용 기준 1·2를 확인했다.
