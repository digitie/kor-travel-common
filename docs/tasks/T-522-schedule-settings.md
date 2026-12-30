# T-522 관리 화면에서 Dagster 수집 주기 바꾸기

- 상태: IN_PROGRESS
- 우선순위: P3
- Gate: 공용 시험, 독립 리뷰 두 건, 앱 채택 승인
- 선행: 없음
- 외부 선행: 앱 채택은 진행 중인 앱 배포 완료와 소유자 승인

## 목표

관리 화면에서 정기 수집의 간격과 시각을 바꾸고, 겹침과 부하를 미리 보고, 수집마다의 설명을 읽는 공용 기능을 만든다. 설계의 정본은 [schedule-settings](../architecture/schedule-settings.md)이고, 앱이 할 일은 [적용 가이드 §23](../runbooks/dagster-adoption.md#23-수집-화면-채택)이다.

## 고정 결정

- 백업 주기, 지하철 편의시설 6개월, 도시철도 시간표 1주일, 도시철도 노선 3개월, 산사태 예보(5~10월 1시간, 나머지 4시간), forest 수집 월 1회, 선박 제원 하루 두 척은 화면과 서버에서 모두 바꿀 수 없다.
- 화면은 소유자가 승인한 시안(2026-12-23)을 따른다. 다른 앱의 수집은 이름, 시작, 걸린 시간만 보인다.
- 겹침은 경고만 하고, 최소 간격과 호출 한도 위반은 서버가 막는다.
- Map의 숲·산 수집은 forest 이관이 끝날 때까지 켤 수 없다.
- 표는 앱마다 둔다.
- 앱 채택과 운영 적용은 소유자 승인 뒤에 한다.

## 구현 범위

[적용 순서](../architecture/schedule-settings.md#12-적용-순서와-시험)를 따른다. 앱마다 PR 하나로 한다.

## 범위 밖

- 간격과 시각의 추천값(T-521)
- 센서의 확인 간격, Concierge의 수집 대상별 간격. 감지기로 도는 수집을 보이는 것은 [T-528](T-528-sensor-collections.md)
- 화면에서 허용 범위를 넓히는 기능

## 예상 변경 파일

- `packages/py/kor-travel-common/src/kortravelcommon/`: `collection_*.py`, `schedule_*.py`, `dagster_schedule_settings.py`, `cron_*.py`, `ops/collection_console.py`, `ops/models.py`, `ops/read_router.py`, `ops/resources.py`
- `packages/ui/src/`: `ops-collection*.ts(x)`, 생성되는 계약 타입
- 앱: [적용 가이드 §23](../runbooks/dagster-adoption.md#23-수집-화면-채택)의 1~6

## 수용 기준

공용:

- [x] 설계 §2의 사실을 Dagster 1.13.35의 실제 code server에서 확인한다.
- [x] 잠긴 수집, 최소 간격과 호출 한도 위반, 꺼 둔 자료는 화면을 거치지 않아도 저장할 수 없다.
- [x] 잘못된 값 하나나 DB 장애로 코드 위치 전체가 멈추지 않는다.
- [x] 수집 설명이 빠지거나 주소 형식이 틀리면 CI 명령이 실패한다.
- [x] 390px와 1440px에서 네 화면의 글자가 넘치거나 겹치지 않는다.
- [ ] 전체 시험이 최종 head에서 통과하고 독립 리뷰 두 건이 승인한다.

앱:

- [ ] Map의 저장된 값이 옮긴 뒤에도 같고, 자체 저장·읽기 코드가 남지 않는다.
- [ ] 주기를 바꾼 직후 지연 경보가 잘못 울리지 않는다.
- [ ] 갱신 정책으로 꺼 둔 자료를 어느 경로로도 켤 수 없다.
- [ ] Manager의 공용 host 감시가 읽어 둔 cron을 쓴다. Map보다 먼저 한다.
- [ ] Map과 Transport가 채택하고, 부하 측정이 수집을 느리게 하지 않는지 운영에서 본다.

## 검증 명령

```bash
python3 -B -X utf8 tools/validate_plan.py
python3 -B -X utf8 tools/validate_document_links.py
git diff --check
```

## evidence

- 2026-12-23: 설계. 공용과 일곱 앱의 main, Dagster 1.13.35 소스를 읽었다.
- 2026-12-23: 화면 시안 네 개(1440px, 390px)를 소유자가 승인했다. 구현한 화면을 같은 크기로 그려 넘침과 겹침이 없는 것을 확인했다. 가짜 값으로 그린 것이고 실제 앱에서는 NOT_RUN이다.
- 2026-12-23: 독립 리뷰 두 건의 지적을 고쳤다. cron 해석을 Dagster와 견주는 시험을 더했고, 주기 바꾸기 창의 초점과 뒤 화면 막기를 실제 Chrome(1440px, 390px)에서 확인했다. 재확인은 기다리는 중이다.
- 2026-12-23: 모듈별 시험을 PostgreSQL 18, 실제 Dagster code server, 실제 Linux 프로세스에서 통과했다. 전체 시험은 최종 head에서 한다.

## rollback

공용은 PR을 되돌리면 된다. 앱은 앱 PR을 되돌리고 새 표는 남겨 둔다. 저장한 값이 있는 DB에서 옛 이미지로 돌아가는 시험을 배포 전에 한다.

## 2026-12-30 후속 근거

[소비 앱 검증](../evidence/releases/common-117-consumers.md)에서 임시 PostgreSQL 18과 모의 Dagster로 목록과 시간표, 미리보기를 대조했다. 운영 서버 성능과 실사용 기록은 이 값으로 판정하지 않는다.

## 2026-12-30 주기 편집 성능 재검증

- [x] Map의 수집 48개로 사전 계산을 마친 뒤 390px와 1440px에서 주기를 연속 편집했다. 기존 경합 조건과 추가 부하에서 모두 [최종 비교 시간](T-527-overlap-forecast.md)을 확인했다. 사유 입력에 따른 저장 가능 여부와 취소도 확인했다. 저장 요청은 보내지 않았다.
- Python 1.19.1 후보의 변경은 공용 겹침 예측과 대기열 계산에 한정했다. 읽기 전용 Map 화면은 UI 1.18.0을 그대로 사용했다. 저장 경로, 정책과 경보 기준은 바꾸지 않았다.
- Ubuntu 26.04 WSL ext4와 격리 PostgreSQL 18.7에서 `test_overlap_forecast`, `test_schedule_overlap`, `test_schedule_apply`, `ops/test_collection_console_pg` 473건 통과. `test_schedule_settings`, `test_collection_load`, `test_collection_spec`, `test_collection_unmeasured`, `test_cron_period` 191건 통과. 두 묶음 모두 실패와 생략은 0건이다.
- 최종 통합본의 전체 시험과 독립 승인 두 건은 별도다. 이 시험으로 앱의 실제 저장값 이관, 변경 직후 경보와 잠금의 모든 경로, Manager 선행 배포, 운영 수집 부하를 판정할 수 없어 IN_PROGRESS를 유지한다.

## 2026-12-30 배포 전 재현

같은 위치의 다른 일정만 반환했을 때 Transport 모의 요청은 04:40으로 바뀌었다고 응답했으나 DB에는 03:40이 남았다. 관리하는 일정의 실제 적용 값과 저장 판을 함께 검증한다. 잠근 일정에 기본값을 명시한 요청도 쓰기 전에 확인한다.

## 2026-12-30 운영과 격리 시험 구분

실제 반영 순서는 [Manager #797](https://github.com/digitie/kor-travel-docker-manager/pull/797) 이후 Map #1748, Transport #494였다. 기존 설정이 0행인 앱 7개에서 보존 전후 건수와 정렬한 행의 해시가 같았다. 빈 표 대조로 비어 있지 않은 값 이관을 입증하지 않는다.

12월 30일 19:49 KST 기준, 배포 뒤 끝나고 60초가 지난 성공 실행을 전날 같은 작업의 가장 가까운 시작 시각과 120초 이내에서 일대일로 연결했다. Transport 실시간 수집 9쌍에서 소요 시간 중앙값은 38.89초에서 52.61초였다. 양쪽 9회 모두 부하 기록이 있었다. Map 정리 작업 3쌍은 9.02초에서 8.86초였다. 양쪽 모두 수집기를 사용해 시간 차이를 수집기의 비용으로 해석할 수 없다.

같은 날 19:53 KST에 DB 누적 통계에서 부하 표 INSERT를 분리했다. 서버가 보유한 SQL 통계의 호출 수 가중 평균은 Map 2,431회 1.406ms, Transport 17,450회 2.127ms였다. 이 통계는 비동기 쓰기 비용이며 수집의 총 지연이나 배포 이후 증분은 아니다.
