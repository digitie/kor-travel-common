# T-527 겹침 예상을 실제에 가깝게 하기

- 상태: IN_PROGRESS
- 우선순위: P2
- Gate: 소유자의 문구 확인, 공용 시험, 독립 리뷰 두 건
- 선행: 없음
- 외부 선행: 없음

## 목표

수집 화면의 겹침 경고가 놓치는 경우와 지나치게 알리는 경우를 줄이고, 얼마나 자주인지 알린다. 근거와 계산은 [overlap-forecast](../architecture/overlap-forecast.md)에 있다.

## 고정 결정

- 겹침은 알리기만 하고 저장을 막지 않는다.
- 비율은 숫자로 보이지 않고 "사흘에 한 번쯤"처럼 말로 보인다.
- 기록이 10번보다 적으면 빈도를 말하지 않는다.
- 같은 기록과 같은 주기에는 언제나 같은 답이 나온다.

## 구현 범위

- `overlap_forecast`: 지난 기록에서 고른 시간으로 7일을 40번 계산
- `schedule_apply`: 최근 성공 20번의 시간, 같은 tag에 제한이 여럿일 때의 셈
- `ops.collection_console`: 목록은 뒤에서 계산한 답, 바꾸기 창은 고른 주기로 계산. 새 경고 `DELAYS_OTHERS`와 `OVERLAP_LATER`
- 화면: 목록의 빈도, 바꾸기 창의 제목과 "기록이 모자람"

## 범위 밖

- 저장을 막는 것
- 감지기와 손으로 시작한 실행의 예상
- op 단위 pool, 실행이 시작되는 동안의 시간

## 예상 변경 파일

- `packages/py/kor-travel-common/src/kortravelcommon/`의 `overlap_forecast.py`, `schedule_overlap.py`, `schedule_apply.py`, `ops/collection_console.py`, `ops/models.py`
- `packages/ui/src/ops-collection*`

## 수용 기준

- [x] 실제로 자주 닿은 12개에는 빈도가 나오고, 닿지 않은 29개에는 "사흘에 한 번쯤" 이상이 없다.
- [x] 한 시각에 몰아 넣으면 겹침이나 줄 서기 경고가 반드시 있다. 자정 앞뒤도 같다.
- [x] 같은 tag에 제한이 여럿일 때의 셈을 실제 Dagster의 계산과 견주는 시험이 있다.
- [ ] 운영과 같은 서버에서 바꾸기 창이 걸리는 시간을 재어 적는다.

## 검증 명령

```bash
pytest tests/test_overlap_forecast.py tests/test_schedule_overlap.py tests/test_schedule_apply.py
pytest tests/ops/test_collection_console_pg.py -m "pg or not pg"
```

## evidence

- 2026-12-24: 실제 사흘과 12일의 기록으로 전의 방식과 견줬다. 표는 [설계](../architecture/overlap-forecast.md#왜-바꿨나)에 있다. 운영 서버에서 걸리는 시간은 NOT_RUN(앱 채택 때 잰다).

## rollback

PR을 되돌린다. 저장되는 값과 DB 변경이 없다.

## 2026-12-30 후속 근거

[소비 앱 검증](../evidence/releases/common-117-consumers.md)에서 임시 PostgreSQL 18과 모의 Dagster로 목록과 시간표, 미리보기를 대조했다. 운영 서버 성능과 실사용 기록은 이 값으로 판정하지 않는다.

## 2026-12-30 추가 확인 (PR #377)

로컬 Map 화면에서 사전 계산 이후 창을 열어 비교가 표시될 때까지 84회 모두 2초 이내였다. 390px와 1440px에서 각각 15회씩 주기를 바꿨다. 부하가 없을 때는 30회 모두 2초 이내였다. 같은 CPU에 부하를 줬을 때 겹침 계산까지 390px 2회, 1440px 7회가 2초를 초과했다. 최대 2,621ms였다. 창을 여는 시간과 편집 이후 최종 계산을 구분한다. 운영과 동급인 서버에서의 검증은 남아 있다.
