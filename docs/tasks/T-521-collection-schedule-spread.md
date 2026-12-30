# T-521 정기 수집·정리 작업의 간격과 시각 조정 — 완료 (2026-12-30, PR #384)

- 상태: DONE
- 우선순위: P2
- Gate: 문서 검증, 앱별 일정 시험
- 선행: 없음

## 목표

앱마다 따로 정한 수집·정리 시각을 한 표에 모으고, 원천이 바뀌는 주기에 맞게 간격을 고치고, 같은 서버에서 겹치는 작업을 떼어 놓는다. 조사와 추천은 [2026-12-23 보고서](../reports/2026-12-23-collection-schedule.md)에 있다.

## 고정 결정

소유자가 정한 것이다. 2026-12-23의 답은 [보고서 §7](../reports/2026-12-23-collection-schedule.md#7-소유자가-따로-정한-것).

- Map의 숲·산 일정 12개는 이관이 끝날 때까지 꺼 둔다. forest는 월 1회다. 산사태 예보는 Map이 받고, 5~10월은 1시간, 나머지는 4시간마다다. forest가 넘겨받아도 같다(2026-12-23).
- 지하철 편의시설은 6개월에 한 번(`20 4 2-8 1,7 *`), 선박 정보는 05:30에 하루 두 척이다.
- 백업은 Map과 geo가 월 1회, forest가 수동, PinVi가 매일이다. 새 앱에 매일 백업을 넣지 않는다.
- 전국 유가는 00·08·16시에 시작한다. 적용 뒤 다시 잰다.
- Map의 정합성 작업 때문에 배포하지 않는 시간은 그대로 두고 한 달 뒤 다시 정한다. 시각은 여기에 적지 않는다.
- 도시철도 시간표는 역·요일마다 7일에 한 번, 노선도는 3개월에 한 번 받는다(2026-12-23).
- weather의 export 미리 만들기는 멈춘다(2026-12-23).

## 구현 범위

- [x] 일정, 소요 시간, 원천 갱신 주기 조사와 추천안
- [x] 간격과 중지에 대한 소유자 결정(2026-12-23)
- [x] 추천 시각의 소유자 승인: Map 12개, transport 4개, OpenWeatherMap 예보, 로그 정리 타이머(2026-12-23)
- [x] transport: 도시철도 시간표 7일 주기. 날마다 고르게 나눠 받고 다음 열차를 계산하는 기준도 함께 바꾼다.
- [x] transport: 도시철도 노선도 3개월에 한 번(`50 21 12-16 1,4,7,10 *`). 다시 받는 기준과 오래됐다고 표시하는 기준을 함께 바꾼다.
- [x] Map: 산사태 예보 5~10월 1시간. 일정 하나에 cron 두 개를 둔다([Map #1728](https://github.com/digitie/kor-travel-map/pull/1728)). forest는 넘겨받을 때 같은 간격으로 켠다.
- [x] weather: export 미리 만들기 일정을 끄고 코드를 정리한다.
- [x] Map: 월간·주간 일정 12개의 시각, 국가유산 행사 주 1회. Dagster 정의와 API의 기본 cron 표를 함께 고친다. 1월 4일에 시작하는 인허가 적재가 끝난 뒤, 1월 18일 전에 배포한다(Map #1728).
- [x] transport: 여객선 시간표, 해운, 주차 운영 정보의 시각. 노선도까지 네 개를 운영에 먼저 적용한다.
- [x] transport: 네 개의 시각을 다음 common 릴리스 때 저장소 코드에 맞춘다.
- [x] weather: OpenWeatherMap 예보의 시각. forecast 간격 상수와 그 설명을 함께 고친다.
- 장기 관측으로 분리 — python-kma-api: 초단기실황 제공 지연값을 가이드의 10분과 대조하고 :20에 이번 시각 자료가 오는지 7일 확인한 뒤 고친다.
- [x] manager: 실행 로그 정리 타이머 09:50
- 장기 관측으로 분리 — 2027년 1월 하순에 Map 정합성 작업의 소요 시간을 다시 재고, 배포하지 않는 시간을 줄일지 묻는다.
- [x] geo, PinVi, concierge: 바꿀 것 없음. 보고서와 다른 일정이 생기면 표를 고친다.
- 장기 관측으로 분리 — 적용 7일 뒤 다시 재서 보고서와 비교

## 범위 밖

수집 코드의 속도 개선, 동시 실행 상한 변경, 백업 간격 변경, 꺼 둔 일정을 켜는 일, 유가 08시 회차의 이동.

## 예상 변경 파일

- common: 이 문서와 보고서, `docs/evidence/schedule-2026-12/collections.csv`
- Map: `packages/kor-travel-map-dagster/src/kortravelmap/dagster/schedules.py`, `mois_source_sync.py`, `packages/kor-travel-map-api/src/kortravelmap/api/dagster_graphql.py`와 시험
- transport: `backend/app/dagster/definitions.py`와 시험
- forest: `backend/app/services/source_features.py`와 시험
- weather: `packages/kor-travel-weather-dagster/src/kortravelweather_dagster/definitions.py`와 시험
- manager: `deploy/systemd/ktdm-dagster-compute-log-retention@.timer`

## 수용 기준

- [x] 바꾼 일정마다 cron과 시간대를 시험으로 고정한다. 멈춘 export 일정 말고는 이름과 개수가 바뀌지 않는다.
- 장기 관측으로 분리 — 도시철도 시간표의 하루 실행 시간이 7일 동안 고르다. 가장 긴 날이 90분을 넘지 않는다.
- [x] 도시철도 노선도는 분기마다 모든 노선을 한 번씩 받고, 다음 분기까지 오래된 자료로 표시되지 않는다.
- [x] 산사태 예보는 5월과 10월, 4월과 11월의 경계에서 실행 시각을 시험하고, 겨울 간격에 지연 경보가 울리지 않는다.
- [x] 배포 전후의 켜짐·꺼짐 상태가 일정마다 같다. Map의 숲·산 일정은 그대로 꺼져 있다.
- [x] 외부 날씨는 하루 8회, 3시간 간격을 지킨다.
- 장기 관측으로 분리 — 적용 뒤 7일 동안 바꾼 작업이 예정한 횟수만큼 성공한다.
- 장기 관측으로 분리 — 가장 많이 겹치던 시간대의 평균 동시 실행이 적용 전보다 낮다.
- 장기 관측으로 분리 — 다음 달 2~9일에 Map 월간 작업의 대기가 10분을 넘지 않고, 백업과 겹치는 월간 작업이 없다.
- 장기 관측으로 분리 — 하루 호출 수가 원천 한도를 넘지 않는다.

## 검증 명령

```bash
python -B -X utf8 tools/validate_document_links.py
python -B -X utf8 tools/validate_plan.py
git diff --check
```

앱은 각 저장소의 일정 정의 시험을 돌린다.

## evidence

- 조사: [2026-12-23 보고서](../reports/2026-12-23-collection-schedule.md)
- 수집 일정 98개의 현재값, 추천값, 근거, 공식 주소: [collections.csv](../evidence/schedule-2026-12/collections.csv)
- 추천 후의 겹침: 모의 계산만 있다. 실측은 `NOT_RUN(적용 전)`

## rollback

앱마다 cron을 옛 값으로 되돌리는 PR을 내고 다시 배포한다. 일정 이름과 저장 상태를 바꾸지 않으므로 다른 절차는 없다. `reset`은 쓰지 않는다([보고서 §6](../reports/2026-12-23-collection-schedule.md#6-적용)).

## 2026-12-30 운영 관측 분리

사용자 요청에 따라 적용 후 7일 관측은 이번 패치의 발행 조건에서 분리한다. 실제 일정 전환 시각을 기록한 뒤 완전한 7일과 다음 달 2~9일의 관측을 이 항목에서 추적한다. 이전 7일의 실행 기록을 적용 후 결과로 사용하지 않는다.

## 2026-12-30 구현과 운영 상태 대조

- [Transport #491 기준](https://github.com/digitie/kor-travel-transport/blob/78a39086/backend/app/services/collection_catalog.py) 도시철도는 매시간 대상만 나눠 받으며 노선도 창은 1·4·7·10월 12~16일 21시 50분이다. [12월 25일 변경](https://github.com/digitie/kor-travel-transport/blob/78a39086/docs/journal.d/feature-ev-status-continuity.md)에 따라 유가 아침 수집이 06시 40분으로 옮겨졌다. 여객선도 02시 15분부터 네 시간 간격으로 바뀌었다. 12월 23일 표와 다르다는 이유로 이전 02시 45분으로 덮어쓰지 않는다. 운영 저장값은 별도 대조 대상이다.
- [Weather 변경](https://github.com/digitie/kor-travel-weather/blob/b76b303/docs/journal.d/claude-schedule-cleanup.md)에서 export 사전 구성 일정과 해당 작업을 제거했다. API 기동 때의 캐시 예열과 구분한다. OpenWeatherMap 예보는 00시 57분부터 세 시간 간격이다. [일정 시험](https://github.com/digitie/kor-travel-weather/blob/b76b303/packages/kor-travel-weather-dagster/tests/test_definitions.py)에서 여덟 시각을 확인한다.
- [Manager 타이머](https://github.com/digitie/kor-travel-docker-manager/blob/635126d/deploy/systemd/ktdm-dagster-compute-log-retention%40.timer)는 한국 시간 09시 50분에 무작위 지연을 더한다. 호스트 반영 여부와 구분한다.
- 적용 전 12월 23~29일의 98개 일정 표본은 5,174건 중 5,041건 성공이다. 도시철도 일별 실행시간 합계는 최대 17,777초이고 외부 예보는 56건 중 55건이 생성됐다. 두 값 모두 전환 후 재측정해야 한다.

## 2026-12-30 최종 대조

도시철도 시간표는 168시간 분산과 7일 경과 조건을, 노선도는 2027년 네 분기와 2028년 1월의 25개 실행 기회를 검사했다. Map 월간·주간 기본값 12건, Forest 산사태 복수 일정과 Manager 계절 전환, Weather의 예보 간격을 확인했다. Weather의 설명이 이전 간격을 가리켜 현재 관측 30분 뒤, 단기예보 78분 전으로 수정했다. 일정 관련 고유 시험 165건이 통과했다. SQLite에서 제외한 잠금 시험 두 건은 PostgreSQL 18에서 실행했다.

7일 성공률, 다음 달 대기 시간과 KMA 제공 시각은 장기 관측으로 분리한다. 제공 지연값은 실측 없이 줄이지 않았다. 예상 호출량이나 모의 시계 결과를 실제 운영 성공률로 해석하지 않는다.

18:56 KST에 운영 설정을 대조했다. n150과 Odroid의 일정 103개 중 94개가 켜져 있고 9개가 꺼져 있다. 배포 전과 이름, 시각, 시간대, 상태가 모두 같다. 운영 DB 7곳에 저장한 대체 일정은 없다. 센서는 Transport의 통합 후 44개이며 나머지 차이는 없다.

- Weather OpenWeatherMap 예보는 00:57부터 3시간 간격, 현재 관측은 00:27부터 같은 간격이다. Open-Meteo 두 개는 중지 상태를 지켰다.
- Forest 산사태 예보는 5~10월 매시 20분, 나머지 달에는 01:20부터 네 시간 간격이다. Map 국가유산 행사 일정은 이름에 monthly가 남아 있지만 실제 주기는 수요일 04:05다.
- Transport 여객선 시간표는 02:15부터 네 시간 간격이고 해운 기준정보는 04:12, 주차 운영 정보는 6~9일 19:20이다. Odroid의 Transport 로그 정리 타이머는 09:50 KST에 최대 20분 무작위 지연을 더한다.

장기 실측은 이번 승인 범위에서 분리했다. 일주일 성공률, 도시철도 일별 상한, 하루 실제 호출량, 평균 동시 실행 수, 1월 월간 대기, KMA 자료 도착 시각과 1월 하순 재측정은 값이 확보되기 전에 완료로 표시하지 않는다.
