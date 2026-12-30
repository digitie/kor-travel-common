# T-482b transport-dagster: job별 재시도 sensor 3개를 다중 job sensor 1개로 — 완료 (2026-12-30, PR #384)

- 상태: DONE
- 우선순위: P3
- Gate: 소비자 CI(backend)·배포 뒤 sensor 확인
- 선행: 없음
- 소유 저장소: kor-travel-transport
- 병렬: 묶음 A

출처는 [공통화 재조사·계획(2026-11-17)](../plan/commonization-plan-2026-11-17.md)의 §3.4·§4.6(K-41)이다. 근거 위치(file:line)와 차이 분석은 그 문서가 정본이며 여기서 반복하지 않는다.

## 목표

`backend/app/dagster/definitions.py:1041-1048`의 job별 `infrastructure_retry_sensor` 3개를 `infrastructure_retry_sensor_for_jobs` 하나로 바꾼다.

## 고정 결정

- T-484a와 같다. 대상 job 집합(공항·고속도로·휴게소 기준정보 수집)과 `RecoveryPolicy` 값을 바꾸지 않는다.
- 합친 sensor는 한 tick에 RunRequest를 하나만 낸다. 세 job이 같은 때 인프라 실패하면 재시도가 tick마다 하나씩 나간다.
- 이 저장소는 다른 팀이 유지한다.

## 구현 범위

1. sensor 목록을 `_for_jobs` 하나로 바꾼다. 새 sensor의 기본 상태를 옛 것과 같게 둔다.
2. sensor 수와 대상 job 집합을 단언하는 시험.

## 범위 밖

재시도 정책 값, 회수 sensor.

## 대상 저장소·브랜치·PR·되돌리기

- 저장소 `digitie/kor-travel-transport`. 이 저장소(common)의 작업이 아니다. 그 저장소의 규칙·리뷰·CI를 따른다.
- 브랜치: `docs/…` 또는 `agent/<agent>-<task>` 형식의 작업 브랜치, `origin/main`에서 분기. PR 1개.
- 되돌리기에는 아래 정지 기본값을 가진 분리 후보를 쓴다.
- 그 저장소의 backlog에는 이 task를 가리키는 포인터 한 줄만 두고 수용 기준을 복제하지 않는다.

## 예상 변경 파일

예정 경로는 존재·실행 증거가 아니다.

```text
backend/app/dagster/definitions.py
backend/tests/**
```

## 수용 기준

- [x] 인프라 재시도 sensor가 1개이고 그 sensor의 대상 job이 바꾸기 전 3개와 같다(시험).
- [x] `backend` job이 통과한다.
- [x] 배포 뒤 옛 sensor 세 개가 목록에서 사라졌다.

## 검증 명령

```bash
cd backend && uv sync --locked --extra dev && uv run pytest -q
```

## evidence

2026-12-30 Ubuntu-26.04 WSL2 ext4, Transport 가상환경과 로컬 Common 소스로 확인했다.

- `transport_infra_retry` 한 개가 `realtime_collection_job`, `rest_area_reference_collection_job`, `rest_area_food_collection_job`을 대상으로 한다. 각 작업의 기존 실행 상한과 재시도 정책, 60초 최소 간격을 유지한다. 새 이름으로 교체할 때는 기본값 STOPPED로 등록한 뒤 정지 전 상태를 복원한다.
- `backend`에서 `KOR_TRAVEL_TRANSPORT_TEST_SQLITE_TEMP=1 python -m pytest -q tests/test_{dagster_definitions,job_runtime_priority,dagster_runtime,common_recovery_adoption,rest_area_menu_recommendations}.py`를 실행해 174개가 통과했다. 로컬 Dagster 인스턴스에서 세 작업 실패를 함께 기록한 뒤 tick마다 한 건씩 순서대로 요청하고 이후 추가 요청이 없음을 확인했다.
- `NOT_RUN(전체 backend CI)`, `NOT_RUN(배포)`. 배포 뒤 기존 작업별 센서 3개가 목록에서 사라졌는지 확인해야 한다.

## rollback·release 차단 조건

- Manager와 배포 도구가 양방향 전환을 지원하는지 먼저 확인한다. 세 센서의 원래 상태가 서로 다르면 합치지 않는다.
- 기본값이 RUNNING인 과거 이미지로 직접 돌아가면 새 이름이 교체 중 실행될 수 있어 Manager가 거부한다. 동일한 Common 핀에 분리 센서 세 개를 명시적으로 STOPPED로 등록한 복귀 후보를 함께 준비한다. 배포 도구로 수집을 멈추고 후보로 교체한 다음 기록된 상태를 복원한다.

## 2026-12-30 배포 전 증거

[Transport #491](https://github.com/digitie/kor-travel-transport/pull/491)에서 backend-tests 1~4와 backend, gate가 통과했다. [Manager #795](https://github.com/digitie/kor-travel-docker-manager/pull/795)도 병합했다. 배포 전 저장 상태에는 기존 센서 3개가 켜져 있고 통합 센서는 없었다. 실제 교체 전 이 상태를 다시 읽고, 교체 뒤 같은 활성 상태를 확인해야 한다. 운영 전환은 이번 패키지 버전 고정에 포함하지 않는다.

## 2026-12-30 최종 대조

교체 전 Transport의 개별 재시도 센서 세 개가 모두 RUNNING이었고 통합 센서는 등록되지 않았다. Manager의 이전·복원 계약 34건을 검사했다. 기존 상태가 섞였거나 대상의 기본값이 RUNNING이면 전환을 거부한다.

[Transport #494](https://github.com/digitie/kor-travel-transport/pull/494)의 운영 백엔드와 코드 서버는 2cd6a9a0af다. [#493](https://github.com/digitie/kor-travel-transport/pull/493)은 분리 복귀용으로 등록만 했다. 18:50:21 KST에 기존 32개 정지를 확인하고 새 구성 30개가 정지 상태일 때 전환했다. 18:56:09에 30개가 모두 RUNNING이었고, 18:57:41에 안정 확인을 마쳤다.

- 서로 다른 세 작업을 감시하는 transport_infra_retry만 남고 예전 세 이름은 사라졌다. 주기는 60초다. 18:57:53에 최근 세 번의 평가 결과가 SKIPPED였다. 이는 새로 재시도할 실행이 없었다는 뜻이다. 18:58:15에 복원 검증기가 실제 평가와 대상 세 개를 확인했다.
- 두 호스트의 등록 항목 149개가 147개로 바뀌었다. 바뀐 세 이름을 새 이름 하나로 대응시킨 후 누락·상태 불일치·주기 차이는 모두 0건이다.
- 일시 정지 중 18:51 실시간 수집은 지나갔다. 18:56 정기 실행이 18:56:37에 시작해 18:58:06에 성공했다. 수동 소급 실행은 하지 않았다.
