# T-536 공개 장소 정보와 화면·운영 도구 공용화

- 상태: IN_PROGRESS
- 우선순위: P1
- Gate: 공용 패키지 검사, 송수신 계약 대조, 소비 앱 회귀 시험
- 선행: 없음

## 목표

Map #1744와 Pinvi #1001에서 공개 보강 경계가 추가됐다. Map #1745, Pinvi #1002까지 반영한 앱을 기준으로, 여덟 소비 앱이 함께 검증할 수 있는 동작만 옮긴다.

## 고정 결정

[공유 범위](../architecture/consumers.md)와 [채택 절차](../runbooks/consumer-adoption.md)를 따른다. 원본 자료, 개인 핀 동의, 판 번호, 관리자 고정, 앱별 신뢰도 기준, 운영 승인과 복구는 소비자가 책임진다.

## 구현 범위와 수용 기준

| 분야 | 공용으로 검증할 동작 | 소비자와 차이 |
|---|---|---|
| 데이터 1–3 | 공개 허용 필드, 항목별 출처, HTTPS 정규화, 부분 운영시간 | Pinvi 송신과 Map 수신이 같은 입력을 허용한다. 내부 메모와 사진 참조는 공개하지 않는다. |
| 데이터 4–6 | 채움률 직렬화, 검색 도구의 출처와 횟수, 분류 접두 | Transport·Forest의 차단 기준, Pinvi·Map의 신뢰도와 분류 선택은 유지한다. |
| 화면 1–3 | 파일 크기, 상세 시트 손짓, 관리자 입력과 글자 확대 | 앱별 바이트 단위와 접근성을 확인한다. 손짓 한 번에 전환 한 번만 일어난다. |
| 화면 4–6 | POI 노출 판정, 구독 복구, 주유소 링크 왕복 | 지도별 대기 시점과 공유 호스트는 유지한다. |
| 운영 1–3 | 활성 실행, Git 변경 경로, 설치 캐시 검증 | 누락·중복 응답과 인용된 경로, 잘못된 링크가 검사를 우회하지 못한다. |
| 운영 4–6 | 수집 목록·분할, 단일 플랫폼 OCI 검증, 중요 파일의 교체 전후 오류 | 분할 순서와 운영 파일별 소유권·세대·동기화 실패 처리를 검증한다. |

## 범위 밖

공통 신뢰도 점수, 전역 URL 필터, 운영 상태 파일의 일괄 변경과 실제 서버 조작은 제외한다.

## 예상 변경 파일

패키지는 `packages/py/kor-travel-common`과 `packages/ui`, 의존성 없는 검사 도구는 `tools`에서 관리한다.
Map, Pinvi, Concierge, Forest, Transport, Weather, Geo, Docker Manager는 `agent/common-adoption-1230`에서 해당 변경만 검토한다. 소비자별 PR과 검증 결과는 아래에 기록한다.

## 검증 명령

- `python3 -B -X utf8 tools/validate_plan.py`
- `npm run build`
- `cd packages/py/kor-travel-common && uv run --frozen pytest`

## evidence

- 기준 커밋은 Common fba3089, Map 9eb4115, Pinvi e4fed877, Transport e366a4b, Forest 160c2db, Weather ec39671, Geo 67ce6aa, Concierge b2689b4, Manager eba57c6이다.
- 후보 패키지와 소비 앱 검증 결과는 아래 통합본 반영 기록에 남겼다.

- [Common #371](https://github.com/digitie/kor-travel-common/pull/371)에서 두 독립 검토를 진행했다. 잘못된 URL 인코딩의 충돌, 필수 개발 도구 누락, 중첩 peer, 대상이 바뀐 뒤 실행되는 이전 시트의 동작을 회귀 시험에 포함했다.
- 소비자에서는 최소 체크아웃에서도 공용 검사가 실행되는지, 통합 전후의 센서 정지 상태가 보존되는지, 중앙 프론트엔드 정책을 집계 검사가 강제하는지 추가로 확인한다.

## rollback

기존 배포 파일을 교체하지 않는다. 소비자 변경을 우선 되돌려 이전 묶음과 도구 참조를 함께 복원한다. 양쪽 공개 계약이 일치하지 않거나 배포 전 차단 검사가 느슨해지면 발행을 중단한다.

## 2026-12-30 후속 근거

[소비 앱 검증](../evidence/releases/common-117-consumers.md)과 [제작본](https://github.com/digitie/kor-travel-common/pull/371)을 대조했다. 소비 앱별 채택 PR을 확인할 때까지 진행 중으로 둔다.

[T-535](T-535-next-ui.md)의 단독 배포를 대신해 1.17.0 후보를 통합한 1.18.0 제작본 검증과 앱별 고정, 음성 안내 확인 여부를 추적한다.

## 2026-12-30 통합본 반영

[8개 소비 앱과 발행 파일](../evidence/releases/common-118-consumers.md)을 실제 병합 커밋과 대조했다. 제작본과 정책 고정 커밋을 나눠 확인했고 GitHub Releases에서 내려받은 네 묶음이 제작본과 일치했다. 실물 iPhone의 손짓과 실제 음성 안내는 브라우저 자동화로 판정하지 않았다.

2026-12-30 사용자 요청으로 iPhone 실기기 확인을 수용 기준에서 제외했다. 실제 음성 안내는 별도 확인 대상으로 남긴다.
