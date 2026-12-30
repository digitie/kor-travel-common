# T-314 회수 sensor의 선택형 소비자 cursor와 정체 시계 전달 — 완료 (2026-12-30, PR #372)

- 상태: DONE
- 우선순위: P3
- Gate: Python 단위·wheel 설치·2인 리뷰
- 선행: 없음
- 소유 저장소: kor-travel-common
- 병렬: 언제든. 다른 Python PR과 dev 번호가 겹치면 rebase

출처는 [공통화 재조사·계획(2026-11-17)](../plan/commonization-plan-2026-11-17.md)의 §3.4·§4.9(K-42)이다. 근거 위치(file:line)와 차이 분석은 그 문서가 정본이며 여기서 반복하지 않는다.

## 목표

공통 `reconciliation_sensor`가 sensor cursor를 소유해서 weather와 transport는 keyset 위치를 프로세스 메모리에 두고, weather는 공통의 비공개 cursor 접두 `stall:`을 직접 다시 읽는다. callback이 현재 정체 시계와 자기 하위 cursor를 공식 인자로 받게 한다.

## 고정 결정

- 기존 호출 모양은 그대로 동작한다(추가만).
- 회수 SQL·lease·fencing은 계속 소비자 소유다([dagster-adoption](../runbooks/dagster-adoption.md) §4·§19).
- 새 기능을 **켜지 않은** 호출자의 cursor는 지금과 byte 단위로 같다(`stall:` + 시계 JSON 또는 `null`). 소비자 구획은 켠 호출자에게만 쓴다.
- `StallClock.from_dict`는 엄격한 채로 둔다(필드가 더 있으면 거절). weather가 cursor를 직접 읽는 지금 방식(`sync_recovery.py:119-125`)은 켜지 않는 한 그대로 동작한다. 켜는 호출자는 cursor를 직접 읽는 것을 그만두고 `ReconcileTick.clock`을 써야 한다.
- Map의 회수 sensor는 대상이 아니다(주기·반환형·시계가 달라 factory에 맞지 않는다).
- T-026의 버전 규칙을 따른다.

## 구현 범위

1. `reconciliation_sensor`에 선택 인자를 더한다. 켜면 callback이 `ReconcileTick(clock, consumer_cursor)`를 받고 새 `consumer_cursor`(짧은 문자열, 길이 상한)를 돌려줄 수 있다.
2. 켠 호출자의 cursor 형식을 새로 정한다(접두를 달리해 옛 형식과 구분). 옛 형식 cursor에서 시작해도 첫 tick에 예외 없이 넘어간다.
3. 정체 경보 한 줄을 만드는 `format_stall_alert(event, clock, now)`를 `stall.py`에 둔다.
4. 단위 시험: 켜지 않은 호출자의 byte 동일성, 켠 호출자의 cursor 왕복·길이 상한·옛 cursor에서의 전환, 정체 시계 전달.
5. 가이드 §19 갱신. 켜는 절차(cursor 직접 판독 제거)를 적는다.

## 범위 밖

weather·transport의 채택(그 저장소가 이 API가 나온 뒤 정한다), Map sensor.

## 예상 변경 파일

예정 경로는 존재·실행 증거가 아니다.

```text
packages/py/kor-travel-common/src/kortravelcommon/{dagster,stall}.py
packages/py/kor-travel-common/tests/test_reconciliation_sensor.py
docs/runbooks/dagster-adoption.md, CHANGELOG.md
```

## 수용 기준

- [x] 켜지 않은 호출자: 같은 시계에 대해 cursor 문자열이 `97f8ed9`의 인코더 출력과 byte 단위로 같다(시험).
- [x] 그 cursor에서 weather `8c3b474`의 `_alerted_stall`과 같은 판독(접두 `stall:` 뒤를 `json.loads`해 `StallClock.from_dict`)이 바꾸기 전과 같은 값을 낸다(시험).
- [x] 기존 `test_reconciliation_sensor.py`와 `test_stall_pg_errors.py`가 수정 없이 통과한다.
- [x] 켠 호출자: 소비자 cursor가 tick 사이에 보존되고, 옛 형식 cursor로 시작해도 첫 tick이 예외 없이 끝난다.
- [x] `pyproject.toml` 버전이 올랐다.

## 검증 명령

```bash
cd packages/py/kor-travel-common
uv sync --locked --extra dev --extra dagster && uv run pytest -q tests/test_reconciliation_sensor.py tests/test_stall_pg_errors.py
```

## 최초 기록 (종료 전)

2026-12-30 Ubuntu-26.04 WSL2 ext4, 로컬 Common 소스와 Dagster 1.13.35로 확인했다.

- `python -m pytest -q tests/test_{reconciliation_cursor,reconciliation_sensor,stall_pg_errors,multi_job_retry}.py`에서 78개가 통과했다. 기존 시계·회수 시험은 그대로 두고 [별도 호환 시험](../../packages/py/kor-travel-common/tests/test_reconciliation_cursor.py)을 추가했다. 기존 `stall:` 바이트와 Weather 판독, 첫 전환, 1024자 경계, 시간 초과와 실패 때 위치 보존을 확인했다.
- `ruff check`로 변경한 Python 파일을 검사했다. [채택 절차](../runbooks/dagster-adoption.md#19-회수-sensor의-tick-예산과-정체-경보)에 기존 cursor 직접 판독을 없애는 순서와 반환 규약을 적었다.
- Weather의 기존 회수 센서를 포함해 [T-481a](T-481a-weather-collection-outcome.md)의 54개 시험이 통과했다. 소비자에서 새 옵션은 켜지 않았다.
- `NOT_RUN(과거 커밋 원본 대조)`. 이 작업 트리에 `97f8ed9`·`8c3b474` 객체가 없다. 이번 시험은 수정하지 않은 기존 인코더의 결과를 고정 문자열과 비교하며 Weather의 현재 판독도 확인했다.
- `NOT_RUN(버전 통합·wheel 설치·독립 리뷰 2인)`. 배포 전 통합 검증이 남아 있다.

## rollback·release 차단 조건

- 추가만 하는 변경. `git revert` 1회.
- 옛 cursor를 읽지 못하거나 위 호환 시험이 실패하면 병합하지 않는다.

## 종료 (2026-12-30)

최초 기록 뒤 과거 소스 대조, 버전·설치 확인을 마쳤다. 독립 검토 결과는 [#372](https://github.com/digitie/kor-travel-common/pull/372)에 기록한다. Common 1.18.0 wheel과 기존 인코더 97f8ed9를 361개 입력으로 대조해 UTF-8 바이트 차이가 없었다. 한글, 이모지, 이스케이프, 200자와 201자 경계를 포함한다. 기존 Weather 판독기와 실제 Dagster tick 6쌍은 15초와 25초에 같은 경보를 내고 42초에 돌아왔다. 동일 wheel의 Weather Dagster 시험 560개와 잠금 환경의 회수·태그 시험 54개가 통과했다. 소비자가 선택 기능을 켜는 일은 이 작업 범위 밖이다.
