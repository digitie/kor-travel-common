# T-519 전 프로젝트 Python 3.14 이전

- 상태: IN_PROGRESS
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

- [ ] 앱마다 CI, 이미지, `requires-python`, ruff와 mypy 기준이 3.14 하나다.
- [ ] 앱마다 전체 시험 수가 3.12 때와 같거나, 다른 이유가 적혀 있다.
- [ ] 3.13 이하에서 고정된 필수 검사 이름이 남지 않는다.

## 2026-12-30 후속 근거

[소비 앱 검증](../evidence/releases/common-117-consumers.md)에서 Python 3.12 설치 시험과 3.14 소스 시험을 구분했다. 최소 지원 버전을 변경하지 않았다.

## 2026-12-30 추가 확인 (PR #377)

이전 확인에서 [Common #328](https://github.com/digitie/kor-travel-common/pull/328), Map #1731, Pinvi #971, Manager [#758](https://github.com/digitie/kor-travel-docker-manager/pull/758), Geo #734, Transport #477, Weather #428, Concierge #373, Forest #55가 병합됐고 해당 head의 CI가 모두 성공했다. 당시 조회한 필수 검사에 3.13 이하 이름은 없었다. Concierge는 양쪽 1,518건으로 같았고 Manager는 기존 3.11 대비 시험 48건 추가를 설명했다.

- **앱 실행 환경.** Manager의 공유 Dagster host 이미지를 3.14로 올린 PR은 [#785](https://github.com/digitie/kor-travel-docker-manager/pull/785)다. [8개 앱의 PR별 확인 커밋](../standards/container-base-images.md#81-현황표)에서 Python을 사용하는 Dockerfile 11개가 모두 같은 3.14 베이스를 지정한다. [T-510의 원문 대조](T-510-container-base-image-uniformity.md#최근-채택-digest)에서 이 index와 Linux amd64·arm64 자식 manifest를 확인했다.
- **공용 패키지 호환성.** [Common 1.19.0의 배포 선언](../../packages/py/kor-travel-common/pyproject.toml)은 `requires-python = ">=3.12"`와 Ruff `target-version = "py312"`를 유지한다. Common의 CI와 앱 이미지가 3.14여도 패키지의 최소 지원 버전은 3.12다.
- **남은 확인.** 나머지 앱의 전체 시험 수 차이와 이유, 실제 제작 이미지의 Python 버전과 기동 결과, 앱별 Ruff·mypy 유효 설정은 별도로 확인한다.
