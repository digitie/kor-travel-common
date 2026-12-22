# T-513 소비자 적용 후속과 차기 패치 검증

- 상태: IN_PROGRESS
- 우선순위: P1
- Gate: 고정 입력 회귀 시험, 소비자별 확인, 독립 리뷰 두 건, CI
- 선행: 없음

## 이어받은 작업

[기존 16건의 공용화](../standards/consumer-decision-guide.md) 중 공용 코드 7건과 판단 가이드 6건은 #283에 병합했다. #284 제작본은 UI·tokens·toast 1.7.2 및 Python 1.9.1이다. 개별 적용 세 건과 공용화 이후의 실제 연결을 소비자 PR에서 확인한다. 이미 배포된 패키지를 다시 릴리스 대상으로 세지 않는다.

- [T-509](T-509-prometheus-alerts-map-transport-concierge.md) 앱별 수집 경로와 규칙을 실제 중앙 수집 및 평가와 구분해 기록한다.
- [T-510](T-510-container-base-image-uniformity.md) #285 이후 앱별 빌드와 동작 증거를 확인한다. 베이스 권고와 강제 검사를 구분한다.
- [T-511](T-511-admin-rail-tone-identity-contrast.md) 관리 메뉴별 색상 및 명암 대비 근거를 대조한다.
- [T-512](T-512-admin-settings-unification.md) 설정·점검·파일 관리의 실제 진입점, 권한, 미설정 응답을 확인한다.

## 차기 패치 후보

- 7개 앱의 채택 선언과 설정 검사에서 워크플로 문법에 따라 검사가 중단되는 사례를 재현하고, 다른 검사와 파싱 실패 차단을 유지한다.
- Map #1695의 분리 설치된 Playwright 타입에서 모바일 로그 상세 검증 결과를 재사용하는 시험을 추가한다. 기존 헬퍼 API의 호출자 호환성을 지킨다.
- 관리 화면 중계 함수의 경로 검증을 앱과 같은 기준으로 정리한다. Map과 Geo가 쓰는 ID 형식을 먼저 확인한다.
- UI·tokens·toast 1.7.3과 Python Common 1.9.2의 패치 후보를 함께 검증한다. 외부 API 라이브러리는 범위에서 제외한다.

## 완료 기준

수정 전 실패와 수정 후 성공, 앱별 미연결 근거, 남은 운영 검증을 구분한다. 후보와 발행본을 구분하고 저장소별 배포 상태를 과장하지 않는다.

## 소비자 연결과 검사

| 저장소 | 이번 적용 PR | 점검 항목 |
|---|---|---|
| Geo | [#714](https://github.com/digitie/kor-travel-geo/pull/714) | 로그·세션 변경, 역할 오류 집계, API 경보 |
| Map | [#1695](https://github.com/digitie/kor-travel-map/pull/1695) | 관리자 권한 재확인, 지도 표식 탐색, DB 풀 누락 |
| Pinvi | [#928](https://github.com/digitie/pinvi/pull/928) | 한글 검색, 여행 지도, 알림 원장, API 계약 |
| Transport | [#434](https://github.com/digitie/kor-travel-transport/pull/434) | 공용 요청 계측, 수집 예산과 진단, 키보드 탐색 |
| Weather | [#400](https://github.com/digitie/kor-travel-weather/pull/400) | 회수 미점검과 정체 판정, 지도 탐색, 신선도 |
| Concierge | [#354](https://github.com/digitie/kor-travel-concierge/pull/354) | 관리자 전용 API 계약, 큐 정체와 관측 누락 |
| Docker Manager | [#738](https://github.com/digitie/kor-travel-docker-manager/pull/738) | 조건부 전환, 입력 오류 보호와 중앙 수집 설정 검사 |

### 검사 재현

소비자 루트에서 고정한 Common의 `tools/consumer_adoption.py`를 Python 3.11 이상으로 실행한다. `--base`는 비교할 Git 커밋, `--repo`와 `--app`은 소비자 이름과 주 웹 앱 경로다. `--lock 종류 경로 범위`를 선언 순서대로 반복한다. 매니페스트에서 범위를 자동으로 복사하면 의도하지 않은 검사 누락을 발견할 수 없다.

`--palette 경로 모드 본문색 보조색 배경색`에는 CSS 변수의 앞 두 하이픈을 제외한 이름을 적는다. 모드는 light, both, theme 중 하나다. 직접 선언한 색만 지원한다. 브라우저의 실제 배경, 반투명, 고대비나 포커스는 별도 검증한다. `--ux 경로`를 앱별로 반복한다. 이전 UX 위반은 보고하고 변경 중 새로 도입한 위반은 차단한다.

문서에서 접힌 일지의 상대 경로와 Next.js 경로 그룹을 확인한다. 가림 검사는 새로 생긴 민감한 값을 출력하지 않는다. 의존성의 Python report는 예외 승인이 아니다. 워크플로 전체 점검에는 별도 `tools/check_versions.py --manifest`를 사용한다.

이 명령은 웹의 직접 의존성 UI와 tokens를 선언·lock·해석된 설치 버전까지 확인한다. 모바일의 `--tokens-only apps/mobile`과 시험 전용 `--tools-only tests`는 워크플로에서 명시한 범위에만 적용한다. 이 명령을 사용하는 앱은 고정한 Common의 정확한 버전에 맞춘다. 전체 버전 정책의 권장 버전을 다른 저장소의 강제 하한으로 변경하지 않는다.

## #288 관리자 설정의 공용 배치

관리자 설정을 감사할 때 화면 전체, 구역별 구성과 세션 처리를 따로 확인한다. 입력이나 응답 형식이 달라도 공용 구역을 사용할 수 있다. Pinvi의 여러 관리 경로와 Manager의 설정 모달도 대상에 포함한다. 사용자 화면과 권한 정책은 유지한다. [구역 계약](../../packages/ui/README.md)을 참고한다. 이 변경은 UI 1.7.3과 Python 1.9.2 통합 릴리스에 포함한다.

## 모바일 설정 구역 이동 버튼의 터치 크기

Concierge #354의 320px·390px 회귀 시험에서 구역 이동 버튼 네 개의 높이가 40px로 측정됐다. 앱의 44px 하한을 공용 버튼의 유틸리티가 덮었다. 좁은 화면에서는 최소 44px, 데스크톱에서는 기존 높이를 유지한다. 줄바꿈과 초점 이동도 함께 검증한다. UI 1.7.3의 발행 파일과 태그는 유지한다. 소비자의 임시 하한은 공용 수정본 채택과 동시에 제거한다.

## #290 소비자 적용 근거

[적용 결과와 전후 화면](../evidence/common-286/README.md)에서 7개 소비자 PR의 병합, 배포, PC·모바일 화면 확인 결과를 따로 집계한다. Manager는 두 대상이 모두 통과해야 앱 검증을 완료한 것으로 본다. 합성 화면은 배치와 화면 상태를 설명하는 예시다. 운영 권한이나 수집 결과는 별도 검증이 필요하다.

[배포 파일 5개의 제작 기록](../evidence/releases/ops-console-ui-1.7.3-catalog.md)은 UI·토큰·토스트 1.7.3과 Python 1.9.2에 해당한다. #289의 좁은 화면 버튼 수정은 이 버전 발행 이후에 병합했다.
