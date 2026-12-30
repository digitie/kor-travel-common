# T-528 감지기로 도는 수집을 수집 화면에 보이기 — 완료 (2026-12-30, PR #377)

- 상태: DONE
- 우선순위: P2
- Gate: 소유자의 화면 확인, 공용 시험, 독립 리뷰 두 건
- 선행: 없음
- 외부 선행: 앱 채택

## 목표

Dagster 일정(cron) 없이 감지기(sensor)가 실행하는 수집도 공용 수집 화면에 보인다. 설계는 [sensor-collections](../architecture/sensor-collections.md)에 있다.

## 고정 결정

- 대상별 간격의 정본은 앱의 DB이고 공용 화면은 보기만 한다.
- 대상의 이름과 주소를 받지 않는다.
- 시간표와 겹침 계산에 넣지 않는다.

## 구현 범위

- `SensorCollection`과 `CollectionCatalog.sensors`, CI 검사
- 앱이 넘기는 읽기 함수 `CollectionConsole(targets=…)`와 `CollectionTargets`
- 목록, 상세, 부하, 지금 도는 실행. 주기 바꾸기와 미리 보기의 거절
- 화면의 "대상마다 다름"과 대상 요약

## 범위 밖

- 공용 화면에서 대상별 간격 바꾸기
- 감지기의 확인 간격 바꾸기

## 예상 변경 파일

- `packages/py/kor-travel-common/src/kortravelcommon/`의 `collection_spec.py`, `collection_links.py`, `schedule_apply.py`, `ops/collection_console.py`, `ops/models.py`
- `packages/ui/src/ops-collection*`

## 수용 기준

- [x] 감지기 수집이 목록과 상세에 최근 실행, 부하와 함께 나온다.
- [x] 주기를 바꾸는 단추가 없고 서버도 저장과 미리 보기를 거절한다.
- [x] 일정만 쓰는 앱은 응답의 일정이 그대로이고 Dagster 요청이 늘지 않는다.
- [x] 없는 감지기나 job을 적으면 CI 명령이 실패한다.
- [x] Concierge가 채택하고 390px와 1440px에서 확인한다.

## 검증 명령

```bash
pytest tests/test_collection_spec.py
pytest tests/ops/test_collection_console_pg.py -m "pg or not pg"
```

## evidence

- 2026-12-24: PostgreSQL 18에서 목록, 상세, 거절, 읽기 함수의 실패를 시험했다. 실제 앱의 채택은 NOT_RUN(앱 PR에서 한다).

## rollback

PR을 되돌린다. DB 변경이 없다. 앱은 `sensors`와 `targets`를 빼면 전과 같다.

## 추가 확인 (2026-12-30)

Concierge b2689b4b 기반의 로컬 화면에서 390px와 1440px 모두 감지기 일정의 마지막 성공과 메모리·CPU 표시를 확인했다. 실제 운영 서버 연결은 이 시험에서 제외했다.

## 2026-12-30 화면 검토와 확인

2026년 12월 30일 소유자가 감지기 수집 화면을 승인했다. Concierge, Weather, Transport의 관리 화면에서 390px와 1440px로 목록·상세·부하를 확인한 18개 표본이다. 최근 성공과 메모리·CPU, 실패 시 표시를 고정 데이터로 확인했다. 가로 넘침은 0건이다. 승인 범위는 화면이며 실제 운영 실행 상태를 의미하지 않는다.

## 종료 (2026-12-30)

두 독립 검토자가 [동일한 후보](https://github.com/digitie/kor-travel-common/commit/f745bf927a872527cd76d35722805c9ed1be1fbc)의 기능 기준 다섯 가지를 모두 확인했다. 소유자의 화면 확인을 마쳤다. 차단 지적은 없었다. 감지기만 있는 작업에서 완료 이력이 있어도 실시간 행의 평소 소요 시간이 비어 보일 수 있다. 상세에서 가변 간격의 설정 위치를 안내하는 문구와 함께 후속 개선으로 기록한다.
