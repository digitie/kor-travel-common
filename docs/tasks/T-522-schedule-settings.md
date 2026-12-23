# T-522 관리 화면에서 Dagster 수집 주기 바꾸기

- 상태: IN_PROGRESS
- 우선순위: P3
- Gate: 문서 검증, 소유자 승인
- 선행: 없음
- 외부 선행: 진행 중인 앱 배포 완료, 설계에 대한 소유자 승인

## 목표

관리 화면에서 정기 수집의 간격과 시각을 바꾸고 켜고 끄는 공용 기능을 만든다. 지금은 설계 초안만 있고 코드는 없다. 설계의 정본은 [schedule-settings](../architecture/schedule-settings.md)다.

## 고정 결정

- 백업 주기, 지하철 편의시설 6개월, forest 수집 월 1회, 선박 제원 하루 두 척은 화면에서 바꿀 수 없다.
- Map의 숲·산 수집은 forest 이관이 끝날 때까지 켤 수 없다.
- 표는 앱마다 둔다.
- 구현과 운영 적용은 소유자 승인 뒤에 한다.

## 구현 범위

[적용 순서](../architecture/schedule-settings.md#10-적용-순서와-시험)를 따른다. 앱마다 PR 하나로 한다.

## 범위 밖

- 간격과 시각의 추천값(T-521)
- 센서의 확인 간격, Concierge의 수집 대상별 간격
- 화면에서 허용 범위를 넓히는 기능

## 예상 변경 파일

- `packages/py/kor-travel-common/src/kortravelcommon/`: `schedule_settings.py`, `dagster_schedule_settings.py`(새 파일), `ops/actions.py`, `ops/models.py`
- `packages/ui/src/`: `ops-schedule-board.tsx`, 주기 입력 창(새 파일), 생성되는 계약 타입

## 수용 기준

- [ ] 소유자가 [네 가지](../architecture/schedule-settings.md#11-소유자가-정할-것)를 정하고 설계에 적는다.
- [ ] 설계 §2의 사실을 Dagster 1.13.35에서 실행해 확인한다.
- [ ] 공용 시험을 PostgreSQL 18에서 동기와 비동기로 통과한다.
- [ ] 허용 목록에 없는 일정과 갱신 정책으로 꺼 둔 자료는 어느 경로로도 바꾸거나 켤 수 없다.
- [ ] 잘못된 값 하나나 DB 장애로 코드 위치 전체가 멈추지 않는다.
- [ ] Map의 저장된 값이 옮긴 뒤에도 같고, 자체 저장·읽기 코드가 남지 않는다.
- [ ] 주기를 바꾼 직후 지연 경보가 잘못 울리지 않는다.
- [ ] 390px와 1280px 화면에서 저장, 되돌리기, 충돌, 잠김을 확인한다.

## 검증 명령

```bash
python3 -B -X utf8 tools/validate_plan.py
python3 -B -X utf8 tools/validate_document_links.py
git diff --check
```

## evidence

- 2026-12-23: 설계 초안. 공용과 일곱 앱의 main, Dagster 1.13.35 소스를 읽었다. 실행 시험은 NOT_RUN(문서만의 범위).

## rollback

지금은 문서뿐이라 PR을 되돌리면 된다. 구현 뒤에는 앱 PR을 되돌리며, 저장한 값이 있는 DB에서 옛 이미지로 돌아가는 시험을 배포 전에 한다.
