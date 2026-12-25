# kor-travel-common Python 백엔드 스택 규약

- 정본 지위: Python 백엔드(FastAPI, SQLAlchemy, alembic, Dagster)와 공통 패키지 `kor-travel-common`(import `kortravelcommon`)의 구조 규칙이다. [규칙 문서 색인](README.md)에 속한다.
- 응답 형식과 경로는 [openapi](openapi.md), 버전 값은 [versions](versions.md)와 `versions.json`, 모듈을 쓰는 법은 [패키지 README](../../packages/py/kor-travel-common/README.md)가 정본이다.
- 마지막 갱신: 2026-12-25. [ADR-020](../adr/020-python-ui-scope-after-resurvey.md)과 1.x 패키지에 맞췄다. 처음 계획은 [브리프](../plan/design-brief.md)와 [조사](../survey/cross/backend.md)에 있다.

## 1. 기준

- 여러 앱이 같은 뜻으로 쓰는 코드만 공통 패키지에 둔다. 도메인에 묶인 것(§10)은 두지 않는다.
- 의존은 앱에서 common으로만 향한다. 공통 패키지는 앱 모듈, 지도 엔진, 인증 서버를 import하지 않는다. provider 라이브러리는 [ADR-015](../adr/015-common-shared-systems-scope.md)의 범위에서 `reverse-address` extra만 쓴다.
- 앱의 환경 변수 이름, 지표 이름, 응답 형식, 경로는 배포 계약이다. 공통 모듈은 이름을 인자로 받고, 계약을 바꾸는 기능은 앱이 켤 때만 동작한다.

## 3. 런타임과 의존성

| ID | 규칙 |
|---|---|
| BE-1 | 공통 패키지와 앱은 모두 Python 3.12를 쓴다(`requires-python = ">=3.12"`, ruff `target-version = "py312"`). CI와 이미지도 3.12 하나만 쓰고 버전 반복은 두지 않는다. 형식 별칭은 `type` 문 대신 일반 대입으로 둔다(`type`은 실행할 때 값이 달라져 `get_args`와 OpenAPI에 영향을 준다). 이미지는 `python:3.12-slim-trixie` digest를 고정한다. **3.14로 옮기는 중이다**([T-519](../tasks/T-519-python-314.md)). common의 CI는 먼저 3.14로 돌고, 공통 패키지의 `requires-python`은 앱이 모두 옮길 때까지 `>=3.12`로 둔다. 옮긴 앱은 CI, 이미지, `requires-python`, ruff와 mypy 기준을 3.14 하나로 맞춘다. **예외는 Manager뿐이다.** 서버의 시스템 Python 3.14로 만든 가상 환경에서 돌므로 개발과 CI도 3.14로 한다(소유자 승인, 2026-12-22) |
| BE-2 | 앱은 의존성을 정확한 버전으로 잠그고, CI와 이미지가 같은 잠금 파일을 쓴다. 방법은 `uv.lock`(`uv sync --locked` 또는 그 export)이나 모든 전이 의존성을 적은 constraints·requirements 파일이다. 잠금 없이 하한만으로 설치하지 않는다. 새 앱은 `uv.lock`을 쓴다 |
| BE-3 | 공통 패키지는 FastAPI 범위만 선언하고 Starlette 상한은 두지 않는다. 앱이 자기 잠금 파일에서 정한다 |
| BE-4 | provider 라이브러리(`python-*-api`)는 40자 커밋 또는 불변 태그로만 고정한다. `@main`은 쓰지 않는다. 어느 커밋을 쓸지는 앱이 정하고 `versions.json`의 `providers`는 보고만 한다 |
| BE-5 | 앱의 하한은 `versions.json`의 floor 이상으로 둔다. `blocked[]`의 버전은 선언에서도 막는다 |

### 3.1 선택 psycopg 3 driver

psycopg 3를 사용하는 소비자는 [versions.json](../../versions.json)의 `axes.psycopg.exact`로 core/binary를 맞추고 [선택 pin 검사](versions.md#81-선택-psycopg-3-정확-pin-ci-검사)를 CI에서 호출한다. 실제 dependency에 binary extra를 선언하고 lock 또는 별도 constraints의 core/binary도 일치시킨다. constraints는 설치 요청이 아니며, asyncpg·psycopg2 소비자에 psycopg 3를 새로 추가하지 않는다. pool 패키지는 별도 버전 축이므로 core patch와 기계적으로 맞추지 않는다.

소스 guard 통과와 실제 구현 증거를 분리한다. 소비자의 실제 설치/native 환경에서 `importlib.metadata.version("psycopg")`, `importlib.metadata.version("psycopg-binary")`를 정본과 대조하고 `psycopg.pq.__impl__`이 의도한 `binary`인지 기록한다. extra의 플랫폼 조건과 wheel 제공 여부는 설치 결과로 확인하며 이 checker는 패키지를 설치하거나 import하지 않는다. 선택 patch의 공식 변경 근거는 [psycopg release notes](https://www.psycopg.org/psycopg3/docs/news.html)이며 이 문서에 별도 최신 버전 값을 복제하지 않는다.

## 4. 품질 검사

ruff와 mypy의 공용 설정 파일은 배포하지 않는다(ADR-020). 앱이 자기 `pyproject.toml`에 둔다.

| ID | 규칙 |
|---|---|
| BE-7 | 검사를 새로 들이는 앱은 기존 위반만 `per-file-ignores`로 남기고 새 파일에는 예외를 두지 않는다 |
| BE-9 | 공통 패키지의 기본 설치는 표준 라이브러리만 쓴다. FastAPI, SQLAlchemy, Dagster는 해당 extra를 고른 앱에서만 import된다. CI가 기본 설치에서 import를 확인한다 |

`ruff format`은 공용 규칙이 아니다. 앱이 정한다.

## 5. 런타임

| ID | 규칙 |
|---|---|
| BE-13 | 요청 ID는 `kortravelcommon.ops`의 미들웨어를 쓴다. 바깥에서 온 값을 믿을지는 앱이 `trust_incoming`으로 정한다. 형식은 [openapi](openapi.md) M4를 따른다. 로그 형식은 앱이 정한다 |
| BE-15 | 컨테이너 생존 확인은 셸 없이 `curl`을 바로 부르거나 `kortravelcommon.http_health`를 쓴다([runbook](../runbooks/http-health-probe.md)). health 경로와 응답 본문은 앱의 OpenAPI 계약이다 |
| BE-17 | 보안 헤더, 접속자 주소, CORS의 값은 앱이 정한다. 접속자 주소를 읽을 때는 `kortravelcommon.web.client_ip`를 쓰고, 믿을 프록시를 설정하지 않으면 전달 헤더를 믿지 않는다 |
| BE-18 | 공개 API 키의 생성, 해시, 비교는 공용 모듈을 쓴다. 저장 형식과 키를 받는 자리는 앱이 정한다([채택 안내](../runbooks/api-callers.md)) |
| BE-22 | 로그인이 화면 서버(Next.js)에 있는 앱은 비밀번호 해시, 세션, CSRF, 역할 확인에 공용 모듈을 쓴다. 비밀번호 해시, 세션, CSRF 모듈은 TypeScript에만 있어 로그인이 Python 서버에 있는 앱에는 적용하지 않는다. Python의 역할 확인은 `kortravelcommon.admin_roles`를 쓴다. 계정과 세션의 저장소, 비밀, 라우트별 권한은 앱이 가진다([관리자 표준](admin-console.md)) |

## 6. DB와 alembic

| ID | 규칙 |
|---|---|
| BE-24 | 적용된 revision 파일은 고치지 않는다. CI에서 `alembic upgrade head`를 실제 DB로 돌린다. revision 이름과 `env.py`는 앱이 정하고, 이름 길이와 체인은 [`alembic_lint.py`](../runbooks/repo-tooling.md)로, 배포한 파일의 수정은 [`deployed_migrations.py`](../runbooks/repo-tooling.md#9-배포한-migration--toolsdeployed_migrationspy)로 검사한다 |
| BE-25 | PostgreSQL과 PostGIS의 major는 이 표준에서 정하지 않는다. DB 이름과 인스턴스의 경계는 Manager의 포트 문서가 정본이다 |

## 7. 시험

| ID | 규칙 |
|---|---|
| BE-27 | 0건이나 건너뛴 시험을 통과로 세지 않는다. 돌리지 못한 것은 `NOT_RUN(사유)`로 남긴다. `filterwarnings = error`를 권한다 |
| BE-28 | 공통 패키지는 기본 설치, extra별 설치, 실제 PostgreSQL을 나눠 시험한다. 실제 DB 시험은 `pg` 표시를 단다 |

## 8. 공통 패키지의 extra

빌드 백엔드는 hatchling, 경로는 `packages/py/kor-travel-common`이다. 정확한 의존성은 [pyproject.toml](../../packages/py/kor-travel-common/pyproject.toml)이 정본이다.

| extra | 쓰는 곳 |
|---|---|
| (기본) | 표준 라이브러리만 쓰는 모듈 |
| `web` | FastAPI 앱의 관리자 인증, 호출 한도, 접속자 주소, 오류 응답 |
| `ops` | 운영 콘솔의 저장소와 API |
| `dagster`, `cron` | Dagster 코드 위치, Dagster 없는 API의 cron 계산 |
| `daemon-pool`, `dagster-webserver` | 공용 Dagster의 daemon과 webserver |
| `pg`, `http`, `secrets`, `prometheus`, `yaml`, `grpc-health` | DB, HTTP, 암호화, 지표, 설정, gRPC 점검 |
| `feature`, `opening-hours`, `geo`, `geoip`, `reverse-address` | 장소 형식, 운영 시간, 좌표, 접속 국가, 주소 갱신 |

## 9. 배포와 소비

| ID | 규칙 |
|---|---|
| BE-29 | 앱은 `kor-travel-common[extra] @ git+https://github.com/digitie/kor-travel-common.git@<커밋>#subdirectory=packages/py/kor-travel-common`처럼 정확한 커밋으로 고정하거나 Release의 wheel을 해시와 함께 고정한다 |
| BE-30 | 태그 `py-vX.Y.Z`는 바꾸지 않고 같은 버전을 다시 내지 않는다. 버전을 올리는 규칙과 절차는 [release](../runbooks/release.md)를 따른다 |
| BE-31 | 배포물에 `LICENSE`, `NOTICE`, `THIRD_PARTY_NOTICES.md`를 넣고 `license = "GPL-3.0-or-later"`를 선언한다([licensing](licensing.md) §6) |
| BE-32 | npm과 PyPI에는 올리지 않는다([ADR-014](../adr/014-common-implementation-without-registry-publishing.md)) |

## 10. 공통화 금지 목록

다음은 common에 넣지 않는다(`be` §4). 소비자 한 곳에 있다는 이유만으로 공통화하지 않는다.

| 영역 | 이유(사실 근거) |
|---|---|
| geo: 주소 DTO·geocoder·GDAL loaders·GeoIP Korea-only 게이트·admission control·source registry·backup artifact·VWorld 호환 오류 형식 | GDAL 시스템 결합, ADR-037 정책, 외부 계약 |
| map: route policy matrix·`SurfaceScopedCORSMiddleware`·ServiceToken scope/digest·cache-target 프로토콜·alembic 300 baseline·ADR-090 런타임 권한 경계·provider fetcher/retry 예산 | 도메인 결합, 400행 `env.py` |
| pinvi: 앱별 JWT/refresh/OAuth/RBAC(404 은닉) 정책·rate-limit·geofence·cache-target sync·M05 계약 JSON·백업 셸 스크립트·서비스 영역 좌표 경계 | 감사·마이그레이션 이력 보유. |
| ktdm: docker/compose 오케스트레이션·runtime pin registry·`docker exec pg_dump`·SQLite 메트릭 DB·HMAC 서명 세션 쿠키·월간 로그 롤링 | 운영 도구 자체 |
| concierge: LLM 클라이언트·YouTube ETL·APScheduler 워커·MCP 서버·int ID keyset cursor | 도메인 |
| weather: sync provider 어댑터·Dagster 전용 multiprocess 메트릭 청소·자격증명 암호화 | 도메인 |
| airport: 주차 도메인·sqlite/PG 이중 방언·lifespan 스케줄러 | 도메인 |
| 서비스 간 클라이언트(pinvi `clients/kor_travel_*.py`, geo·map Dagster 클라이언트) | 선행 보고서 §7.2 facade 금지, map ADR-006 |
| 한국 좌표 경계 상수 | 세 앱의 값이 다르고 각각 근거 문서가 있다(geo 123–132/32–39 개구간, map 124–132/33–39.5, pinvi 124–132/33–43 + 39.5) |
| 앱별 비밀번호·세션 저장소·CSRF secret·세션 폐기 정책 | BE-22. 공용 모듈은 저장소와 비밀을 인자로 받는다 |
| 기존 공유 라이브러리 재래핑(`python-*-api` 13종, `maplibre-vworld-*`, `python-kraddr-base`) | D-01·D-23; 라이선스 B2 |
| 백업 오케스트레이터 | 5개 구현이 각자 도메인 결합; 산출물 규약(파일명·sha256·manifest)만 문서(C21 보류) |

## 11. 예외

버전 값의 예외는 `versions.json`의 `exceptions[]`에, 이 문서와 openapi 규칙의 예외는 [openapi-exceptions.yaml](openapi-exceptions.yaml)에 적는다.

## 12. 철회한 규칙

번호를 다시 쓰지 않는다. 까닭은 ADR-020에 있다.

| ID | 처음 뜻 | 지금 |
|---|---|---|
| BE-6, BE-8, BE-10, BE-11 | ruff·mypy·pre-commit 공용 설정과 품질 workflow | 철회. 앱이 가진다 |
| BE-12 | 설정 클래스 베이스 | 철회. 앱이 가진다 |
| BE-14 | HTTP 지표 | 철회. 지표 이름과 라벨은 앱의 대시보드 계약이다 |
| BE-16 | 예외 베이스와 오류 응답 | 철회. 새 앱은 `kortravelcommon.web.problems`를 골라 쓸 수 있다 |
| BE-19 | 시각 함수 | 보류. 앱 안의 중복을 먼저 정리한다 |
| BE-20 | HTTP 클라이언트와 재시도 | 철회. 호출하는 자리에서 정한다 |
| BE-21 | Dagster Definitions 조립 | 철회. 복구 sensor와 일정 모듈은 공용이다 |
| BE-23 | DB 엔진 팩토리 | 철회. 드라이버와 시간 제한은 앱이 가진다 |
| BE-26 | 시험용 DB 준비 | 철회. 앱마다 준비 방식이 다르다 |

## 13. 열린 결정

| # | 항목 | 지금 |
|---|---|---|
| O-12 | 지표 접두가 다른 Map과 PinVi | 기한을 둔 예외 |
| O-14 | 429 오류 코드 이름 | [openapi](openapi.md) §8 |
