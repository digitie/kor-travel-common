# 고아 Dagster run 정산 — 단일 닫기

결정 2026-12-18(공용화 2차 후속, transport·weather 1단계 gap). 구현은 `kortravelcommon.dagster_recovery.close_orphan_run`.

## 문제

run worker가 사라진 STARTED run(컨테이너 재시작 등)을 닫는 곳이 둘이다.

| 정산기 | 위치 | 주기 | 대상 |
|---|---|---|---|
| heartbeat reaper(`dagster_heartbeat.reap_orphan_runs`) | code server 프로세스 | 프로세스마다 첫 healthy 뒤 한 번(실패 시 5분 뒤) | 이 location의 STARTED 중 PID 1 시작 전에 시작한 run |
| `native_incarnation_recovery_sensor` | Dagster daemon(sensor) | 60초 | 이 scope(project·location·repository origin)의 STARTED 중 이전 컨테이너 init에 속한 run |

두 정산기가 같은 run을 거의 동시에 보면 둘 다 `report_run_failed`를 불러 실패 이벤트(`RUN_FAILURE`)가 두 번 쌓인다. 경보·실패 서명 집계가 두 번 센다. Dagster 공개 API에는 상태 compare-and-set이 없다(`report_run_failed`는 무조건 이벤트를 쓴다).

## 결정

**둘 다 유지하고, 닫기는 공용 함수 하나가 한 번만 한다.**

`close_orphan_run(instance, run_id, *, start_time, still_orphan, message, failure_data=None)`:

1. Dagster run storage 연결(`instance.run_storage.connect()`, dagster-postgres는 AUTOCOMMIT·NullPool)에서 run별 PostgreSQL advisory lock을 **기다리지 않고** 잡는다. 키는 int4 두 개 `(ORPHAN_CLOSE_LOCK_CLASS = 0x6B746F72 'ktor', crc32(run_id))`라 앱의 bigint 키 공간과 겹치지 않는다. CRC32가 겹친 두 run은 서로를 잠깐 막을 뿐(건너뛰고 다음 주기에 다시 본다) 잘못 닫지 않는다.
2. 못 잡으면 건너뛴다 — 다른 정산기가 지금 이 run을 닫고 있다.
3. 잡았으면 run을 다시 읽어 시작 시각이 목록에서 본 값과 같고 `still_orphan(record)`(상태 STARTED + 호출자의 귀속 판정)가 참일 때만 `report_run_failed`를 부른다. 이미 끝난 run(먼저 닫힘·정상 종료)은 건드리지 않는다.
4. 잠금을 푼다.

잠금 안에서 "다시 읽기 → 아직 STARTED면 닫기"를 하므로 두 정산기 사이에서는 compare-and-set과 같다. run storage가 PostgreSQL이 아니면(SQLite·메모리 — 개발·시험) 잠금 없이 다시 읽기만 한다.

## 왜 한쪽만 남기지 않는가

- reaper는 sensor가 꺼져 있어도(sensor는 기본 STOPPED, 소비자 검증 뒤 켠다) code server 재시작 직후 바로 정리한다.
- sensor는 code server가 아니라 daemon이 재시작된 경우와 clock 검증이 필요한 native 실행을 맡는다.
- 설정으로 한쪽을 끄게 하면 잘못된 조합(둘 다 꺼짐·둘 다 켜짐)을 막을 장치가 없다. 공용 닫기 함수는 어느 조합에서도 실패 이벤트가 한 번이다.

## 한계

- 잠금은 두 정산기 **사이**만 막는다. 운영자의 수동 terminal 쓰기·다른 도구의 `report_run_failed`는 잠금을 쓰지 않는다(다시 읽기로 대부분 건너뛰지만 원자적이지 않다).
- run storage가 PostgreSQL이 아닌 배포에서 두 정산기가 함께 돌면 다시 읽기만 남는다(창이 밀리초로 줄지만 0은 아니다). 운영은 PostgreSQL이다.
- `instance.run_storage.connect()`는 Dagster SQL storage의 공개 메서드지만 문서화된 사용자 API는 아니다. 실제 `PostgresRunStorage`(dagster-postgres)에서 연결·dialect·잠금 해제를 `tests/ops/test_orphan_close_pg.py`(PostgreSQL CI job)가, 정산기 연결을 `tests/test_dagster_orphan_close.py`가 본다. Dagster 갱신 때 두 시험으로 확인한다.
- 잠금이 조용히 빠지는 경우: `storage:` 대신 옛 개별 storage 설정으로 `connect()`가 없는 run storage(LegacyRunStorage 등)를 쓰거나, run storage 연결이 transaction pooling pgbouncer를 거치면(session advisory lock이 연결과 함께 유지되지 않는다) 다시 읽기만 남는다. 첫 번째 경우는 한 번 경고 로그를 남긴다.
- 잠금을 못 잡은 run(다른 정산기가 닫는 중)은 그쪽이 닫지 않을 수도 있다(판정이 다르거나 실패). heartbeat reaper는 그런 run이 하나라도 있으면 예외로 끝나 5분 뒤 다시 본다(이미 닫힌 run은 그때 건너뛴다). sensor는 60초 주기로 다시 본다.

## 앱이 할 일

없다. Python 1.8.0으로 올리면 두 정산기가 함께 쓰인다. 앱이 자기 정산 코드를 따로 갖고 있으면(Manager 사본 등) `close_orphan_run`으로 바꾼다.
