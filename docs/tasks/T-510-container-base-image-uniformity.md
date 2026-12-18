# T-510 전 프로젝트 컨테이너 베이스 이미지 통일 — 조사·제안·도입 순서([향후])

- 상태: READY
- 우선순위: P3
- Gate: 문서 검증, 착수 시 ADR 2인 리뷰·common 검사기 단위 시험, 앱별 PR의 amd64·arm64 이미지 빌드·기동 증거
- 선행: 없음
- 외부 선행: 소유자 결정 O-1~O-4(아래 §결정 요청), 각 앱 저장소의 Dockerfile PR, kor-travel-docker-manager의 arm64 빌드·운반 절차 PR

> **이 문서는 할 일을 기록만 한다.** 구현은 없다. 조사는 각 저장소 `origin/main`을 코드로만 읽었다(이미지를 받거나 빌드하지 않음 — NOT_RUN(코드 읽기 조사)). digest가 가리키는 Python patch·Debian 릴리스처럼 코드에 적히지 않은 값은 **미확인**으로 표시했다.

## 목표

odroid(arm64)용 이미지는 2026-11-24 소유자 결정(운영 박스 빌드 금지, Manager ADR-67)부터 개발 PC(WSL)에서 QEMU 에뮬레이션으로 빌드한다. 빌드가 느리고, 앱마다 베이스가 달라 **같은 buildx builder 안에서도 캐시·레이어를 나눠 쓰지 못한다**(2026-12-18 관측: transport backend `python:3.12-slim@5e2bdb1b…`, geo dagster `python:3.12-slim@f77ac9e4…`, geo API `python:3.12-trixie`(full), transport frontend·admin과 geo UI가 같은 `node:26.13.1-alpine@6bd9ab43…`).

이 task는 다음을 정한다.

1. 7개 저장소의 모든 운영 이미지 베이스를 한 표로 고정한다(§조사).
2. geo API가 full `python:3.12-trixie`에서 slim으로 갈 수 있는지 판정한다(§geo API slim 판정).
3. 소수의 정본 베이스를 common 한 곳(버전 정책)에 핀하고, 앱 Dockerfile이 그것을 쓰는지 검사하는 방안을 제안한다(§제안).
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

- **현행 common 정책**: `versions.json` `axes.python-image`는 `recommended: 3.12-slim`, `checked: false`, 비고 "Dockerfile 파싱은 도구 범위 밖"이다. `axes.node.image`는 `node:26.13.1-bookworm-slim`이며 [versions](../standards/versions.md) §2는 "Node Dockerfile은 정확 Node tag와 SHA256 digest를 핀한다. **배포판·libc는 앱별로 보존하며 중앙 레지스트리는 공통 digest 값을 강제하지 않는다**"고 적는다. 이 task의 제안은 그 문장을 뒤집으므로 **ADR이 필요하다**(§제안 P-0).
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
| G-4 | API와 dagster가 다른 Python digest면 GDAL wheel cache(`geo-gdal-py312`)의 ABI 하위 경로가 갈린다 | 두 이미지를 같은 정본 digest로 묶는다(이 task의 목적 자체) |
| G-5 | 크기·빌드 시간 개선을 측정 없이 주장 | 전후 `docker image ls` 크기와 amd64·arm64 빌드 시간을 같은 builder·cold/warm 두 번씩 evidence로 남긴다 |

검증(착수 때, geo PR 몫):

- V-1 두 arch 빌드: `docker buildx build --platform linux/amd64,linux/arm64 -f docker/api.Dockerfile .`(같은 builder, cold·warm 각 1회 시간 기록).
- V-2 이미지 안 확인: `python -c "from osgeo import gdal, ogr; print(gdal.__version__)"` = `gdal-config --version`(기존 일치 검사), `pg_dump --version` 18.x, `7z` 존재, `id -u` ≠ 0, `ldd` not found 0건.
- V-3 기능: geo 시험 묶음을 이미지 안에서 실행(로더 fixture shp·navi·sppn 포함), API 기동 뒤 `/v1/healthz`·`/v1/readyz`, 원천 rebuild dry-run 1회.
- V-4 `gdal-bin` 제거 가능 여부: 런타임 경로의 GDAL CLI 호출 grep 0건 확인 후 `libgdal36`만으로 V-3 재실행.
- V-5 `[loaders]` 미사용 넷 제거 가능 여부: import grep 0건 + 시험 통과(geo 저장소 결정).
- V-6 odroid 배포는 Manager 절차대로 tar 운반 → canary 기동 → 기존 이미지로 되돌리기 리허설 1회.

## 제안

### P-0 결정 문서(ADR)

[versions](../standards/versions.md) §2의 "배포판·libc는 앱별로 보존, 중앙은 digest를 강제하지 않는다"를 **"운영 이미지 베이스는 common 정본 집합 중 하나여야 한다"**로 바꾸는 ADR을 쓴다(번호는 작성 시점 `docs/adr/README.md`의 다음 번호). [ci-deploy](../standards/ci-deploy.md) CI-35는 형식 규칙으로 남기고, 값 규칙을 versions 쪽에 둔다.

### P-1 정본 베이스 집합(작게)

| 키 | 정본(제안) | 쓰는 곳 | 비고 |
|---|---|---|---|
| `python-runtime` | `python:3.12-slim-trixie@sha256:<multi-arch index digest>` | 모든 Python 이미지(builder·runtime 둘 다) | 3.13은 **전 저장소가 한 번에** 올릴 때만(공유 Dagster host·code server 줄, PinVi·Manager 해시 잠금, geo GDAL wheel ABI가 함께 움직인다) — 별도 task |
| `node-runtime` | `node:26.13.1-trixie-slim@sha256:<index digest>` **또는** `node:26.13.1-alpine@sha256:<index digest>` — O-1 | 모든 Node 이미지 | 아래 O-1 |
| `nginx` | `nginx:<안정 줄>-alpine@sha256:<index digest>` + PinVi만 예외 `nginx:<같은 줄>-trixie@…`(geoip2 모듈) — O-3 | gateway 넷·Manager compose gateway | 1.27은 지난 mainline 줄 |
| `uv` | `ghcr.io/astral-sh/uv:0.11.21@sha256:ff07b86a…` | 복사 전용 단계 | weather의 tag만 핀을 digest로 |

규칙:

- **digest는 multi-arch index(manifest list) digest**여야 한다. 단일 platform manifest digest를 핀하면 다른 arch 빌드가 실패하거나 엉뚱한 arch를 받는다. Map의 `python@sha256:57cd7c3a…`가 index인지 amd64 manifest인지는 **미확인**이다(Map은 amd64 단일 빌드라 지금은 드러나지 않는다).
- tag에 배포판을 적는다(`-slim-trixie`, `-trixie-slim`). 기본 tag(`3.12-slim`)는 다음 Debian 릴리스 때 뜻이 바뀐다.
- 시험 전용 이미지(Playwright), DB 이미지(postgis·postgres·valkey), RustFS는 범위 밖이다(DB는 versions의 별도 트랙).

**O-1 Node 배포판 — 권고 `trixie-slim`(glibc)**: Python과 같은 Debian 릴리스라 apt 이름·CVE 추적·curl 설치 스크립트가 하나로 줄고, glibc라 native npm 모듈(sharp·lightningcss·SWC) 호환 위험이 가장 낮다. 대가는 alpine 쪽 5개 이미지(geo UI·transport 셋·weather)의 이전과 약간 큰 이미지다. 반대로 alpine을 고르면 bookworm-slim 쪽 3개(Map·PinVi·concierge)가 musl로 옮긴다. 어느 쪽이든 **둘 중 하나로** 줄이는 것이 목적이다. `node:26.13.1-trixie-slim` tag의 존재와 arm64 포함은 착수 때 registry로 확인한다.

### P-2 한 곳에 핀하고 검사한다

- `versions.json`에 `baseImages` 절(또는 `axes`의 `ecosystem: image` 항목 확장)을 둔다: 키마다 `image`(tag), `digest`, `platforms`(`linux/amd64`, `linux/arm64`), `updated`, `source`. 현행 `python-image` 축(`checked: false`)과 `node.image`는 이 절로 옮기고 지운다(정본 하나).
- 검사기 `tools/check_base_images.py`(가칭): 앱 Dockerfile의 모든 `FROM`을 정적으로 읽어 (a) 외부 이미지면 정본 집합의 `image@digest`와 **글자 그대로** 일치, (b) 단계 별칭·`scratch`·`--platform=$BUILDPLATFORM`은 허용, (c) ARG 기본값은 `check_node_toolchain.mjs`와 같은 범위만 해석하고 못 읽으면 실패, (d) 매니페스트 예외(Map의 tag 없는 digest form 같은)는 사유와 만료일이 있어야 한다. Node FROM 해석은 기존 `check_node_toolchain.mjs`와 겹치므로 **파서 하나를 공유**하거나 Node 축 검사를 그쪽에 남기고 새 검사기는 Node 외 베이스만 본다 — 착수 때 하나로 정한다.
- 재사용 workflow 입력 `dockerfiles`(JSON 배열)로 소비자 CI에서 돌리고, ADR-008 단계(report → 소비자별 green → `enforce: fail`, T-502와 같은 승격 절차)를 따른다.
- 갱신 주기: 정본 digest는 **월 1회(또는 보안 공지 때) common PR 하나로 올리고**, 앱은 그 PR이 알려 주는 새 값을 같은 주에 반영한다. 갱신 PR은 registry에서 index digest·arm64 포함을 확인한 증거를 남긴다(`docker buildx imagetools inspect`). Renovate·dependabot docker 생태계 도입은 T-507 재평가로 넘긴다.

### P-3 공용 사전 빌드 베이스(선택)

정본 digest를 맞추면 **베이스 레이어**는 공유되지만, 그 위의 `apt-get` 레이어는 RUN 문장이 저장소마다 달라 공유되지 않는다. 같은 문장이 반복되는 부분만 공용 이미지로 뺀다.

| 이미지(가칭) | 내용 | 쓰는 곳 |
|---|---|---|
| `kor-travel-python-base:<내용 해시>` | 정본 Python + `ca-certificates curl` + PGDG 키·`postgresql-client-18`·`zstd` + 시스템 사용자 `appuser` + `kortravelcommon.build_bytecode --stdlib` 결과 | geo 둘·transport·PinVi api(PG client 필요), 나머지는 정본 Python 직접 |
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

- **transport backend의 GDAL**: `libgdal-dev g++` 설치 + `GDAL==$(gdal-config --version)` 컴파일이 있는데, `origin/main`의 `backend` 코드·`uv.lock`에 `osgeo`/`gdal` 사용이 **없다**(2026-10-24 #129 VadaHub 통합 때 추가). 실제로 안 쓰면 빼는 것만으로 transport arm64 빌드에서 가장 무거운 컴파일 단계가 사라진다 — transport가 확인한다.
- **transport backend의 Playwright Chromium**(`--with-deps`): 실험 수집기용으로 운영 이미지에 상주한다. arm64 지원·크기를 확인하고, 필요하면 수집기 전용 target으로 분리한다.
- **geo `[loaders]`의 미사용 넷**: §geo API slim 판정 4.
- **concierge·weather·transport gateway의 tag만 핀**: CI-35 위반 — 정본 전환 때 함께 고친다.

## 도입 순서와 작업량

| 순서 | 대상 | 일 | 크기 | 위험 |
|---|---|---|---|---|
| 0 | common | ADR(P-0), `versions.json` 정본 절, 검사기·재사용 workflow 입력(report 모드), cache id·builder 규칙 문서 | M | 정본 절 이동이 `check_versions.py`·`check_node_toolchain.mjs` 기존 시험과 충돌 — 같은 PR에서 이전 |
| 1 | kor-travel-docker-manager | builder 하나·binfmt·GC 절차 문서, dagster-host를 정본 Python digest로(내용 해시 tag가 바뀌어 공유 plane 재생성 필요) | S~M | dagster-host 교체는 plane 재기동 — 운반 순서(ADR-67) 그대로 |
| 2 | weather | python digest 교체(현재 `f77ac9e4`), uv 이미지 digest 핀, web(O-1 결과에 따라) BUILDPLATFORM 빌드, gateway digest | S | uv cache id의 digest 앞자리도 바뀐다 |
| 3 | geo dagster | digest 교체, (O-2면) geo-runtime-base 사용 | S | builder·runtime 같은 digest 시험(`test_image_constraints.py`) 갱신 |
| 4 | **geo API** | full trixie → 정본 slim, builder→runtime 2단계, non-root, 런타임 apt 축소(§geo API slim 판정) | **M~L** | G-1~G-5 |
| 5 | geo UI | (O-1) 배포판 이전, BUILDPLATFORM `next build` | S | native 모듈 대상 arch 설치 확인 |
| 6 | transport | backend digest 교체·builder 분리·GDAL 제거 확인(P-5)·Playwright 분리 검토, frontend·admin(O-1), gateway 둘 digest | **M** | 이미지 안 회귀 시험이 Dockerfile 문자열을 대조한다(`test_app_pip_cache_contract.py` 등) — 같은 PR에서 갱신 |
| 7 | PinVi | api·etl digest 교체(`7a8b4750` → 정본), web(O-1), nginx(O-3) | S~M | 이미지 provenance 검증 스크립트·release export 절차 |
| 8 | concierge | tag만 → 정본 digest, frontend(O-1) | S | ffmpeg 패키지 크기 — 그대로 |
| 9 | Map | tag 없는 digest → 정본(형식은 매니페스트 예외 또는 tag 병기로), frontend(O-1) | **M** | application baseline provenance(베이스 reference·id label, Manager `map_application_candidate`)가 베이스를 고정값으로 대조한다 — 베이스 교체는 새 baseline 후보 절차 |
| 10 | common | 소비자별 green 2회 뒤 검사기 `enforce: fail` 승격(T-502 절차) | S | — |

순서 근거: odroid(arm64) 이미지가 QEMU 비용의 전부이므로 odroid 쪽(1~6)을 먼저 하고, n150 전용(7~9)은 뒤에 둔다. 2·3은 이미 같은 `f77ac9e4`라 새 정본으로 옮기는 비용이 가장 작다. geo API는 가장 큰 이득(빌드 도구·full 이미지 제거)이자 가장 큰 변경이라 같은 저장소의 dagster를 먼저 옮겨 GDAL wheel 경로를 검증한 뒤에 한다.

## 결정 요청

| ID | 질문 | 권고 |
|---|---|---|
| O-1 | Node 정본 배포판: `trixie-slim`(glibc) vs `alpine`(musl) | `trixie-slim` — Python과 같은 Debian, native 모듈 위험 최소 |
| O-2 | 공용 사전 빌드 베이스(P-3) 도입 | P-1·P-2 뒤 빌드 시간 측정 후 결정. geo-runtime-base는 GDAL 컴파일 제거 효과가 커서 우선 후보 |
| O-3 | nginx 줄과 배포판(PinVi geoip2 예외 포함) | 안정 줄 하나 + alpine, PinVi만 Debian 예외 |
| O-4 | Python 3.13 상향 시점 | 이 task와 분리. 베이스 통일을 먼저 끝낸 뒤 전 저장소 동시 상향 |

## 구현 범위(이 PR)

이 문서와 [tasks](../tasks.md) 요약 행만 추가한다. 코드·`versions.json`·표준 문서·ADR은 바꾸지 않는다.

## 범위 밖

- 앱 저장소 Dockerfile 수정(각 저장소 PR 몫 — common은 앱 저장소를 고치지 않는다).
- DB·캐시·오브젝트 스토어 이미지(postgis·postgres·valkey·RustFS), 시험 전용 이미지(Playwright).
- 레지스트리 도입(Manager ADR-58 재검토 조건 — 호스트 셋 이상).
- Python 3.13 상향(O-4).

## 예상 변경 파일(착수 때)

- common: `docs/adr/<다음 번호>-container-base-images.md`, `versions.json`, `docs/standards/versions.md` §2, `docs/standards/ci-deploy.md` §7, `tools/check_base_images.py`(가칭)와 시험·fixture, 재사용 workflow 입력, `docs/architecture/consumers.md` 채택 절.
- 앱: 위 §조사 표의 Dockerfile과 그 Dockerfile 문자열을 대조하는 각 저장소 시험, Manager 운반 문서.

## 수용 기준

1. ADR이 정본 집합·갱신 주기·예외 규칙을 정하고 2인 리뷰를 통과한다.
2. `versions.json`에 정본 베이스가 **한 곳**에만 있고(기존 `python-image`·`node.image` 중복 제거), 각 digest가 index digest이며 `linux/amd64`·`linux/arm64`를 포함한다는 registry 확인 증거가 있다.
3. 검사기가 §조사 표의 모든 운영 Dockerfile을 읽어 정본 일치·불일치·예외를 보고하고, fixture 시험이 단계 별칭·`scratch`·BUILDPLATFORM·ARG·tag 없는 digest·단일 platform digest를 다룬다.
4. odroid 대상 이미지 전부(geo 셋·transport 넷·weather 셋·dagster-host)가 정본 베이스로 빌드되고, 이미지별 `docker image inspect` arch·베이스 label이 evidence에 있다.
5. **캐시 공유 측정**: 같은 builder에서 arm64 전체 빌드(cold 1회·warm 1회)의 총 시간과 builder 디스크 사용량을 전환 전후로 기록한다. 개선이 없으면 P-3 도입 근거로 쓰지 않는다.
6. geo API가 slim 정본으로 V-1~V-3·V-6를 통과한다.

## 검증 명령

이 PR(문서만):

```bash
python tools/validate_plan.py
python tools/validate_document_links.py
```

착수 때(참고, 실행 증거 아님): `docker buildx imagetools inspect <image>@<digest>`(index·platform 확인), 검사기 단위 시험, 앱별 `docker buildx build --platform linux/amd64,linux/arm64 --builder kt-multiarch …`, §geo API slim 판정 V-1~V-6.

## Evidence

- 이 판: 코드 읽기 조사만(§고정 사실의 커밋). 이미지 pull·빌드·registry 조회 NOT_RUN(코드 읽기 조사). digest가 가리키는 Python patch·Debian 릴리스 중 주석에 없는 값(`7a8b4750`·`5e2bdb1b`·`57cd7c3a`)은 미확인.
- 착수 뒤: 위 수용 기준 2·4·5·6의 증거를 `docs/evidence/t510/`에 둔다.

## Rollback

- common: 정본 절·검사기는 report 모드로 시작하므로 되돌림은 PR revert다. `enforce: fail` 승격 뒤 문제가 생기면 매니페스트 예외로 해당 앱만 report로 내린다.
- 앱: 베이스 교체는 Dockerfile 한 줄(또는 단계 구조) 변경이라 앱 PR revert + 이전 이미지 tar 재적재로 되돌린다. geo API 2단계 전환은 이전 이미지를 운영 박스에 남겨 두고(`docker image ls`로 확인) canary 실패 시 compose 이미지 변수를 되돌린다.
- 차단 조건: 정본 digest가 arm64를 포함하지 않음, geo API V-2(GDAL 일치·`ldd`) 실패, Map baseline provenance 절차 미완 — 이 중 하나면 해당 단계로 넘어가지 않는다.
