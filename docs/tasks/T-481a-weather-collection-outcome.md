# T-481a weather-dagster: 로컬 수집 결과 tag 함수를 공통 구현으로 교체 — 완료 (2026-12-30, PR #377)

- 상태: DONE
- 우선순위: P3
- Gate: 소비자 CI(python)
- 선행: T-313
- 소유 저장소: kor-travel-weather
- 병렬: 묶음 B(T-482a와 독립)

출처는 [공통화 재조사·계획(2026-11-17)](../plan/commonization-plan-2026-11-17.md)의 §3.4·§4.5(K-40)이다. 근거 위치(file:line)와 차이 분석은 그 문서가 정본이며 여기서 반복하지 않는다.

## 목표

수집 결과 태그 저장과 상향 판정을 공통 함수에 위임한다. [T-313 종료 결정](T-313-collection-outcome-tag.md#종료-2026-12-25)에 따라 실제 함수는 `kortravelcommon.dagster_runtime.escalate_run_tag`다.

## 고정 결정

- Weather가 태그 이름과 순위를 정한다. 공통 함수가 같은 실행 안에서 더 높은 순위의 값만 기록한다. 관리자 프론트는 바뀌지 않는다.
- 핀을 올리면 그 사이 common에 병합된 다른 변경도 함께 들어온다. 새 핀에 T-314가 들어 있어도 이 PR에서 그 기능을 켜지 않는다. 켜지 않으면 cursor가 지금과 byte 단위로 같아 `sync_recovery.py`의 판독이 그대로 동작한다.
- 이 저장소는 다른 팀이 유지한다.

## 구현 범위

1. `kor-travel-common` 핀을 T-313이 들어간 커밋으로 올린다(루트와 dagster 패키지 `pyproject.toml`, `uv.lock`).
2. 로컬 저장 로직의 중복을 없애고 Weather가 공통 함수에 넘기는 태그·순위·경고 코드를 검증한다.

## 범위 밖

수집 로직, 새 outcome 값, 관리자 UI.

## 대상 저장소·브랜치·PR·되돌리기

- 저장소 `digitie/kor-travel-weather`. 이 저장소(common)의 작업이 아니다. 그 저장소의 규칙·리뷰·CI를 따른다.
- 브랜치: `docs/…` 또는 `agent/<agent>-<task>` 형식의 작업 브랜치, `origin/main`에서 분기. PR 1개.
- 되돌리기: `git revert <merge-sha>` 1회.
- 그 저장소의 backlog에는 이 task를 가리키는 포인터 한 줄만 두고 수용 기준을 복제하지 않는다.

## 예상 변경 파일

예정 경로는 존재·실행 증거가 아니다.

```text
pyproject.toml, packages/kor-travel-weather-dagster/pyproject.toml, uv.lock
packages/kor-travel-weather-dagster/src/kortravelweather_dagster/definitions.py
packages/kor-travel-weather-dagster/tests/**
```

## 수용 기준

- [x] 저장소에 `_record_collection_outcome` 정의가 0개다(grep).
- [x] `python` job이 통과하고 Dagster 패키지 시험 수가 로컬 함수 시험을 뺀 만큼만 준다.
- [x] 핀 커밋이 세 `pyproject.toml` 자리와 `uv.lock`에서 같다.
- [x] 회수 sensor 시험(`sync_recovery` 관련)이 새 핀에서 통과한다.

## 검증 명령

```bash
uv sync --locked && uv run pytest -q packages/kor-travel-weather-dagster
```

## evidence

2026-12-30 Ubuntu-26.04 WSL2 ext4에서 현재 구현을 [T-313 종료 결정](T-313-collection-outcome-tag.md#종료-2026-12-25)과 대조했다.

- 공통 구현의 실제 이름은 `kortravelcommon.dagster_runtime.escalate_run_tag`다. [Transport 채택](T-482a-transport-collection-outcome.md)과 같이 앱이 태그 이름과 순위를 넘긴다. Weather의 `collection_outcome.py`가 이미 이 함수를 쓰며 `definitions.py`는 해당 어댑터를 가져온다. Weather에 `def _record_collection_outcome` 정의는 없다.
- `test_collection_outcome.py`에 공통 함수로 넘기는 태그·순위·경고 코드와 경고 상태만 기록하는 규칙을 검증하는 시험을 추가했다. 회수 센서는 기존 cursor를 사용한다.
- Weather 가상환경에 Dagster가 없어 Common 가상환경의 Dagster 1.13.35를 검색 경로 뒤에 추가했다. 로컬 Common 소스로 `python -m pytest -q packages/kor-travel-weather-dagster/tests/test_{collection_outcome,collection_outcome_tags,sync_recovery_sensor,recovery_adoption}.py`를 실행해 54개가 통과했다.
- `NOT_RUN(통합 핀·잠금 파일 대조, 전체 python CI)`.

## rollback·release 차단 조건

- `git revert` 1회(핀 포함).

## 2026-12-30 검증 범위

결과 태그 공용 함수 위임을 확인했다. 개발본의 루트 두 곳, Dagster 패키지 한 곳과 uv.lock은 같은 커밋이다. 잠금 환경과 1.18.0 wheel에서 회수 및 태그 관련 54건이 각각 통과했다. Dagster 전체 560건은 wheel에서 통과했다. Weather 전체 3,999건은 수집 목록을 대조한 수다. 앱의 최종 Python CI를 확인한 뒤 판정한다.

## 종료 (2026-12-30)

[weather #440](https://github.com/digitie/kor-travel-weather/pull/440)의 `b76b303506277274a0b7dc4734746bee66159704`에서 어댑터 계약과 공통 태그 순위 검사를 반영했다. 세 선언과 잠금 파일의 제작 커밋을 대조했다. 격리 PostgreSQL과 Python 1.19.0 wheel에서 Dagster 560건이 모두 통과했고 수집된 시험 ID와 순서는 이관 전후 동일하다. 기존 복제 함수는 이미 없어 시험을 삭제하지 않았다. 분할된 Python CI와 최종 gate가 통과했다.
