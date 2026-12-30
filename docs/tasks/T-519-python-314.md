# T-519 전 프로젝트 Python 3.14 이전 — 완료 (2026-12-30, PR #384)

- 상태: DONE
- 우선순위: P2
- Gate: 앱별 CI와 로컬 전체 시험, 실제 이미지 확인
- 선행: 없음

## 배경

소유자는 모든 프로젝트를 3.12로 통일한 뒤 3.14로 옮기기로 했다(2026-12-22). 3.12 통일은 #308과 weather #424로 끝났다. Manager 백엔드는 서버의 시스템 Python 3.14를 사용했고, [#758](https://github.com/digitie/kor-travel-docker-manager/pull/758)에서 CI와 의존성 선언을 이에 맞췄다. 아래는 이전 전에 정적 검색과 일부 시험으로 찾은 목록이고, 앱 전체 시험을 3.14로 돌린 결과는 아니다. 외부 패키지는 고정한 버전 230여 개가 모두 3.14 휠이 있거나 순수 Python이다(2026-12-22 PyPI 기준).

## 바꿀 곳

1. 이미지와 버전 표기: 앱마다 Dockerfile, CI, `pyproject.toml`과 이를 확인하는 시험을 함께 바꾼다. 경로에 버전이 박힌 곳을 빠뜨리지 않는다.
   - geo: `docker/api.Dockerfile`, `kor-travel-geo-dagster/docker/dagster.Dockerfile`, `tests/unit/test_gdal_cache_boundary.py`
   - transport: `backend/Dockerfile`
   - Map: `docker/api.Dockerfile`, `docker/dagster.Dockerfile`, `tests/unit/test_docker_dagster_runtime.py`
   - weather: `deploy/Dockerfile.python`, `tests/test_image_health_bytecode.py`
   - PinVi, forest, concierge: 앱별 Dockerfile과 베이스 이미지 시험
2. GDAL: 직접 빌드하는 geo와 transport만 해당한다. trixie의 Python 3.14.11에서 GDAL 3.10.3을 빌드해 CP949 shapefile을 쓰고 읽었다. numpy 연동은 확인하지 않았다.
3. OpenAPI: 3.13부터 422 기본 문구가 "Unprocessable Content"로 바뀐다. geo, PinVi, transport, forest, concierge는 스냅샷을 다시 만든다. Map은 버전과 무관하게 고정했다.
4. 24시 읽기: 3.14의 `fromisoformat`은 `24:00:00`을 다음 날 0시로 읽는다. 외부 값을 읽는 곳과 값을 검증하는 곳을 확인한다.
   - weather `src/kortravelweather/providers/base.py`, transport `backend/app/services/transport_collection.py`
   - PinVi `source_introduction.py`, `resend.py`, `backup_service.py`
   - concierge `backend/ktc/mcp_server/tools.py`, `backend/ktc/etl/ingest_service.py`
   - Map `infra/backup.py`, `curation_provenance.py`, `providers/wikipedia.py`, `providers/visitkorea_attractions.py`
   - Manager는 거부하는 공용 함수를 넣었다(#758).
5. 폐기 예정과 경고: concierge `backend/ktc/etl/pipeline.py`의 `utcnow`, geo `tests/integration/conftest.py`의 asyncio 정책(Windows 전용), common `process_guard.py`의 `os.fork`, Map `tests/unit/test_dagster_code_location_is_one_name.py`의 dagster_graphql 경고.
6. annotation 지연 평가: Map `tests/unit/test_pipeline_cancellation_reservation.py`가 `__annotations__`를 직접 읽는다.
7. 권한 오류와 "없음": 3.14의 `Path.exists()`, `is_file()`, `is_dir()`은 상위 폴더에 들어갈 권한이 없으면 오류 대신 False를 돌려준다. 앱마다 "없으면 지나간다"거나 "없으면 지운다"는 확인을 찾아 `stat()`과 `FileNotFoundError` 처리로 바꾼다.
   - Map은 이전 전에 `infra/backup.py`의 `list_backup_artifacts`와 `list_db_backups`를 고친다. 빈 목록이 되면 `infra/file_registry_scan.py`가 등록된 백업을 모두 `missing`으로 바꾼다.
   - Manager(#758)와 common(#311)은 고쳤다. 다른 앱은 아직 찾아보지 않았다.
8. common 시험(고침, 2026-12-24): `test_build_bytecode.py`의 두 시험이 bytecode 이름 `LOAD_ASSERTION_ERROR`에 기대어 3.14에서 실패했다. 같은 소스를 직접 컴파일한 결과와 비교하게 바꿨다. common의 CI도 3.14로 올렸다. 앱이 모두 옮길 때까지 공통 패키지의 `requires-python`은 `>=3.12`, ruff 기준은 `py312`로 둔다. CI가 3.12로는 더 돌지 않으므로 그동안 새 패키지를 내면 3.12에서도 따로 시험한다.

정적 검색에서 영향이 없던 것: multiprocessing(모두 `spawn` 명시), tarfile(모두 `filter` 명시), 제거된 표준 모듈, `asyncio.get_event_loop`.

## 수용 기준

- [x] 앱마다 CI, 이미지, `requires-python`, ruff와 mypy 기준이 3.14 하나다.
- [x] 앱마다 전체 시험 수가 3.12 때와 같거나, 다른 이유가 적혀 있다.
- [x] 3.13 이하에서 고정된 필수 검사 이름이 남지 않는다.

## 2026-12-30 후속 근거

[소비 앱 검증](../evidence/releases/common-117-consumers.md)에서 Python 3.12 설치 시험과 3.14 소스 시험을 구분했다. 최소 지원 버전을 변경하지 않았다.

## 2026-12-30 추가 확인 (PR #377)

이전 확인에서 [Common #328](https://github.com/digitie/kor-travel-common/pull/328), Map #1731, Pinvi #971, Manager [#758](https://github.com/digitie/kor-travel-docker-manager/pull/758), Geo #734, Transport #477, Weather #428, Concierge #373, Forest #55가 병합됐고 해당 head의 CI가 모두 성공했다. 당시 조회한 필수 검사에 3.13 이하 이름은 없었다. Concierge는 양쪽 1,518건으로 같았고 Manager는 기존 3.11 대비 시험 48건 추가를 설명했다.

- **앱 실행 환경.** Manager의 공유 Dagster host 이미지를 3.14로 올린 PR은 [#785](https://github.com/digitie/kor-travel-docker-manager/pull/785)다. [8개 앱의 PR별 확인 커밋](../standards/container-base-images.md#81-현황표)에서 Python을 사용하는 Dockerfile 11개가 모두 같은 3.14 베이스를 지정한다. [T-510의 원문 대조](T-510-container-base-image-uniformity.md#최근-채택-digest)에서 이 index와 Linux amd64·arm64 자식 manifest를 확인했다.
- **공용 패키지 호환성.** [Common 1.19.0의 배포 선언](../../packages/py/kor-travel-common/pyproject.toml)은 `requires-python = ">=3.12"`와 Ruff `target-version = "py312"`를 유지한다. Common의 CI와 앱 이미지가 3.14여도 패키지의 최소 지원 버전은 3.12다.
- **남은 확인.** 나머지 앱의 전체 시험 수 차이와 이유, 실제 제작 이미지의 Python 버전과 기동 결과, 앱별 Ruff·mypy 유효 설정은 별도로 확인한다.

## 2026-12-30 이전 전후 CI와 도구 설정 대조

**진행 중.** 병합된 이전 PR의 base SHA에 걸린 push와 최종 head의 PR 실행을 다시 조회했다. 표의 수량은 통과와 생략을 더한 값 또는 집계 job의 실행 수다. 조각에서 선택하지 않은 시험과 하위 시험은 다시 더하지 않았다. 열마다 같은 범위를 견줬다.

| 앱·이전 PR | 이전 실행 | 3.14 실행 | 범위와 차이 근거 |
|---|---|---|---|
| [Map #1731](https://github.com/digitie/kor-travel-map/pull/1731/files) | [835f53c6](https://github.com/digitie/kor-travel-map/actions/runs/51458006624) | [3815fd90](https://github.com/digitie/kor-travel-map/actions/runs/51521269345) | 단위 5,144 → 5,172, Dagster 1,376 동일, API 2,056 → 2,070, 통합 2,158 → 2,168. 날짜·백업·계정 시험이 늘었다. 통합은 운영 조회 3건과 수집 실행 권한 7건이 추가됐다. |
| [Forest #55](https://github.com/digitie/kor-travel-forest/pull/55/files) | [9670aa88](https://github.com/digitie/kor-travel-forest/actions/runs/51464504432/job/159039301530) | [dbea7665](https://github.com/digitie/kor-travel-forest/actions/runs/51503885706/job/159170797827) | 백엔드 1,768 → 1,776. 계정 5건과 백업 복구·배포 저장소·숲길 각 1건 추가. |
| [Transport #477](https://github.com/digitie/kor-travel-transport/pull/477/files) | [4640a41c](https://github.com/digitie/kor-travel-transport/actions/runs/51445837423/job/158985812765) | [f8cb4933](https://github.com/digitie/kor-travel-transport/actions/runs/51506271037/job/159182693189) | 백엔드 5,033 → 5,071. 배편 수집·외부 시각·관리자 계정과 역할 등 시험 함수 15개 순증. |
| [Weather #428](https://github.com/digitie/kor-travel-weather/pull/428/files) | [0c2fd4c9](https://github.com/digitie/kor-travel-weather/actions/runs/51452857715) | [0c09b390](https://github.com/digitie/kor-travel-weather/actions/runs/51511770804) | 3조각 3,704 → 3,747. Python 3.14 동작·계정·운영 접근 시험이 늘었다. 양쪽의 하위 시험 29건은 제외했다. |
| [Geo #734](https://github.com/digitie/kor-travel-geo/pull/734/files) | [bb4ff369](https://github.com/digitie/kor-travel-geo/actions/runs/51445835216) | [87c6c261](https://github.com/digitie/kor-travel-geo/actions/runs/51507483030) | 백엔드 3,175 → 3,226, PostGIS 495 → 498, Dagster 자체 242 동일. 계정·배치·공개 키 등 추가. Dagster job의 주 패키지 재실행은 합산하지 않았다. |
| [Pinvi #971](https://github.com/digitie/pinvi/pull/971/files) | [5ace05dd](https://github.com/digitie/pinvi/actions/runs/51467555554), [ETL](https://github.com/digitie/pinvi/actions/runs/51445907374/job/158974857458) | [8fdf8d2a](https://github.com/digitie/pinvi/actions/runs/51527261801) | API 비통합 3,927 → 3,946, 통합 1,393 → 1,395, ETL 168 → 175. ISO 시각·지역 API·알림 등 추가. ETL 비교 실행의 `apps/etl` 트리 `ffc62875`는 base와 같다. |
| Concierge #373 | [896ccb1a](https://github.com/digitie/kor-travel-concierge/actions/runs/51445834457) | [7933acf6](https://github.com/digitie/kor-travel-concierge/actions/runs/51510424036) | 두 CI 성공. 수량은 [이전 PR의 로컬 대조](https://github.com/digitie/kor-travel-concierge/pull/373)에서 각 1,517 통과·1 생략. |
| Manager #758 | [31959533](https://github.com/digitie/kor-travel-docker-manager/actions/runs/51122577558) | [367faff9](https://github.com/digitie/kor-travel-docker-manager/actions/runs/51123645775) | 기존 CI는 3.11이다. [이전 PR](https://github.com/digitie/kor-travel-docker-manager/pull/758)에서 5,964 → 6,012와 추가 48건을 설명했다. 두 실행 성공은 재확인했으나 job 로그는 조회 시 404였다. |

해당 PR들은 버전과 시험 코드를 함께 바꿨다. 함수 수와 매개변수까지 펼친 실행 수를 구분한다. Transport·Weather·Geo·Map·Pinvi에서 추가 시험을 확인했지만 전체 증감의 각 ID를 설명한 것은 아니다. 이전 버전과 동일 소스를 두 번 실행했다는 뜻도 아니다.

### 적용 상태

- [T-518의 8개 최종 PR](T-518-ci-speed-and-uniformity.md#2026-12-30-병합된-소비-앱의-실제-ci)에서 설정 파일과 대표 Python 파일을 커밋별로 추출했다. Ruff 0.17.8의 `check --show-settings`로 Geo·Map·Weather의 각 패키지, Pinvi API·ETL, Manager 백엔드에서 3.14를 확인했다. mypy 2.5.0의 옵션 해석에서 Geo·Map·Weather·Pinvi API는 설정 파일로 3.14를 선택했다. 나머지의 해석기 기본값은 명시적 설정으로 세지 않았다.
- Manager의 CI가 검사하는 루트 `scripts`에는 백엔드의 Ruff 설정이 닿지 않았다. 루트 Ruff와 백엔드 mypy의 버전을 명시한 별도 수정안에서 두 경로의 3.14 설정을 확인했다. CI와 같은 `ruff check --ignore EXE001 backend/src backend/tests scripts`가 통과했다. Forest·Transport·Concierge의 해당 CI에는 Ruff·mypy 실행이 없고 세 앱의 대표 파일에서 Ruff 대상 버전도 명시되지 않았다.
- 12월 30일 GitHub의 main 규칙과 보호 상태를 읽었다. Map·Geo·Weather·Pinvi·Transport의 필수 검사는 gate, Forest는 이전 이름 7개였다. 3.13 이하를 명시한 이름은 0개다. Common·Manager·Concierge는 보호되지 않아 필수 검사 전환으로 집계하지 않았다.
- [Map #1746의 이미지 제작](https://github.com/digitie/kor-travel-map/actions/runs/52657074584/job/162956144672)에서 3.14 베이스와 성공을 확인했다. 제작 성공과 기동 검증은 별개다. 8개 앱의 최종 이미지에서 실행 버전과 기동을 확인하고, 전체 로컬 시험과 증감 설명이 남은 범위를 보완한 뒤 완료한다. 공용 라이브러리의 3.12 최소 지원은 유지한다.

## 2026-12-30 최종 대조

여덟 앱에서 CI 27곳과 Python Dockerfile의 직접 베이스를 확인했다. 패키지는 requires-python, requirements 방식은 실행 환경과 도구 설정으로 3.14를 지정한다. Forest·Transport·Concierge, Pinvi ETL과 Manager의 명시가 빠진 경로를 보완하고 Ruff와 mypy가 해석한 설정도 확인했다. 기존 3.12 실행과 다른 커밋의 전체 개수는 동일성 근거로 쓰지 않았다. 시험의 추가와 분할은 [CI 검증](T-518-ci-speed-and-uniformity.md)의 동일 소스 수집 결과로 확인했다.

12월 30일 18:51~18:54 KST에 실제 실행 파일을 확인했다. n150의 Map, PinVi, Concierge, Forest와 Odroid의 Weather, Geo, Transport에서 API 및 코드 서버 14개가 모두 Python 3.14.11이다. 두 Manager의 서비스 가상 환경은 3.14.4다. 공용 라이브러리의 이전 버전 지원과 앱의 실행 버전은 구분한다.

3.12 시절과 현재는 대상 소스와 시험 목록이 다르다. Manager는 전환 전부터 시스템 3.14를 썼다. Geo와 Concierge의 권한·셸 회귀, Map의 인증 응답과 부하 표본, Transport의 재시도 센서 및 시간표, Weather의 배포 진입점, Forest의 설정·인증, PinVi의 로그인·초대 복귀에 검사가 추가·변경됐다. 이전 개수와 같다는 주장은 하지 않는다. 분할의 영향은 동일 소스 시험 ID와 등장 횟수를 대조했다. Forest 1,845건, Transport 5,192건, PinVi API 통합 1,516건, Weather 4,006건에서 중복과 누락이 없었다.
