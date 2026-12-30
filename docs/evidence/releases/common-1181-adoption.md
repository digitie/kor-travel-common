# Common 1.18.1·Python 1.19.1 적용 검증

[검증 목록 #380](https://github.com/digitie/kor-travel-common/pull/380)의 21건을 추적한다. T-502, T-506, T-532, T-536, T-227, T-518, T-519, T-482b, T-218, T-226, T-511, T-517, T-530, T-520, T-521은 [완료 원장](../../tasks-done.md)에 반영됐다. 나머지 판정은 [열린 작업](../../tasks.md)과 각 상세 기록에서 확인한다.

## 제작본과 시험

[제작 커밋](https://github.com/digitie/kor-travel-common/commit/dc906a64f1c22832e2639c882a563a2e117faf6c)의 UI·토큰·토스트 세 파일과 Python wheel·소스 배포본을 각각 별도 빌드와 대조했다. 정책은 [#383](https://github.com/digitie/kor-travel-common/pull/383)에서 관리한다.

- 공용 Python은 PostgreSQL 18 환경에서 4,706건이 통과했다.
- 소비 앱의 화면 11개 경로에서 의존성 검사·타입·린트·단위 시험 44개 명령을 확인했다. 단위 시험은 총 6,821건 통과했다. PinVi의 초대 승인 직후 탭 복귀가 누락되는 경합을 재현하고 고친 뒤 웹 검사를 다시 통과했다.
- 로그인과 키 검증은 합성 계정과 격리 DB를 사용했다. Map의 기존 401 응답 본문을 복원했다. 중복 인증은 거절한다. PinVi의 전용 관리 포트 제한 기능은 선택 사항으로 두고 네트워크 경로가 확인되지 않은 공유 웹에서 전달 헤더를 무조건 신뢰하지 않는다.

## 소비 앱

| 프로젝트 | 변경 요청 | 배포 전 점검 |
|---|---|---|
| Manager | [#797](https://github.com/digitie/kor-travel-docker-manager/pull/797) | 관리 웹, 공용 호스트, 주기 감시 |
| PinVi | [#1006](https://github.com/digitie/pinvi/pull/1006) | 지도 상세 초점, 동행 승인 |
| Map | [#1748](https://github.com/digitie/kor-travel-map/pull/1748) | 일정 저장, 공개 키, 지도 원천 |
| Transport | [#493](https://github.com/digitie/kor-travel-transport/pull/493) | 센서 복귀본, 운행일과 정류장, 고속도로 통계 |
| Weather | [#442](https://github.com/digitie/kor-travel-weather/pull/442) | 관리자 동작, 정기 예보 간격 |
| Geo | [#748](https://github.com/digitie/kor-travel-geo/pull/748) | 헬스체크, 역할별 동작 |
| Forest | [#65](https://github.com/digitie/kor-travel-forest/pull/65) | 의존성 차단, 공개 UI |
| Concierge | [#383](https://github.com/digitie/kor-travel-concierge/pull/383) | 계정 권한 응답 전 처리 |

## 범위와 판정

운영 단계에서는 Manager를 먼저 반영하고 각 앱의 CI, 실제 배포 버전과 상태, 주기와 센서의 변경 여부를 확인한다. 배포 전 자료를 운영 결과로 사용하지 않는다. Transport는 복귀용과 통합용을 구분한다. iPhone은 범위에서 제외했다. 7일·다음 달 관찰과 Android 실기기 음성 확인은 후속으로 분리한다.

## 정책 고정과 추가 회귀 시험

[정책 커밋](https://github.com/digitie/kor-travel-common/commit/7835473e45c9df50eedd7a1fabc6caa1a7c7735d)은 #383의 병합본이다. 제작 커밋과 이 정책 커밋이 가리키는 패키지 트리는 같다.

초기 검사에서 발견된 React Doctor 경고 10건을 해결했다. Map의 좌표·노선 표시와 검토 대기 상태, Transport의 교통 지도·시간표·기준정보, PinVi의 날짜 선택·휴지통 페이지 이동이 대상이다. 11개 경로에서 기존 차단 기준으로 통과했다. 세 프로젝트의 의존성 검사·타입·린트·단위 시험을 다시 실행했고 전체 단위 시험 합계는 6,821건으로 같았다. Weather의 배포 진입점 시험도 Ruff와 회귀 사례 두 건을 통과했다.

## 17건별 검증 기준

앞서 종료한 네 건에 이어 이번 릴리스에 포함할 목록이다. 아래의 운영 검증은 판정 기준이며, 통과 여부는 각 작업의 최종 기록을 따른다. 실서비스에서 장애나 로그인 차단을 인위적으로 일으키지 않는다.

| 작업 | 내용 | 코드와 자동 검증 | 운영 또는 최종 확인 |
|---|---|---|---|
| [T-218](../../tasks/T-218-radix-library-unification.md) | 공용 UI와 의존성 | 11개 경로 검사 및 패키지 대조 | 여덟 프로젝트의 배포 버전 |
| [T-226](../../tasks/T-226-map-basemap-outage-notice.md) | 바탕지도 장애와 복구 | 장애·교체·재시도 모의 시험 | 소비 앱의 지도 접근과 정상 응답 |
| [T-227](../../tasks/T-227-back-dismiss-detail-sheet.md) | 뒤로 가기와 상세 창 | 세 엔진 63건과 도구 막대 8건 | PinVi 웹 배포와 동작 확인 |
| [T-319](../../tasks/T-319-dagster-recovery.md) | Dagster 중단 후 복구 | 양쪽 아키텍처 호환성 및 복구 회귀 | 두 호스트의 교체·동일 부하 비교 |
| [T-482b](../../tasks/T-482b-transport-retry-sensor-for-jobs.md) | Transport 재시도 센서 통합 | 분리형 복귀본과 통합형 준비 | 센서 세 개 제거와 한 개 활성 확인 |
| [T-511](../../tasks/T-511-admin-rail-tone-identity-contrast.md) | 관리 메뉴의 서비스별 색 | 여덟 앱의 설정과 대비 확인 | 배포한 셸 접근 확인 |
| [T-512](../../tasks/T-512-admin-settings-unification.md) | 관리자 설정과 권한 | 역할 응답 전 처리 수정 및 회귀 | 앱별 설정 화면과 권한 경계 |
| [T-517](../../tasks/T-517-admin-port-access.md) | 관리자 접속과 실패 제한 | 격리 환경 전달 헤더·제한 검사 | 호스트별 로그인·설정·감사 확인 |
| [T-518](../../tasks/T-518-ci-speed-and-uniformity.md) | CI 대기와 중복 검사 | 동일 소스 시험 목록 및 구간별 시간 대조 | 대기와 실행 분리, 중복 제거 효과 |
| [T-519](../../tasks/T-519-python-314.md) | Python 3.14 | CI와 도구·이미지 기준 대조 | API·코드 서버 14개 3.14.11, 두 Manager 3.14.4 확인 |
| [T-520](../../tasks/T-520-provider-key-store.md) | 공급자 키 저장 | 합성 값으로 교체·복구 확인 | 전후 읽기 오류 지표 비교 |
| [T-521](../../tasks/T-521-collection-schedule-spread.md) | 수집 시각 분산 | 일정 관련 고유 시험 165건 | 실행 상태와 기본 주기 대조 |
| [T-522](../../tasks/T-522-schedule-settings.md) | 관리 화면의 수집 주기 | 정책·동시성·복구 시험 | Manager 감시와 앱별 적용 확인 |
| [T-524](../../tasks/T-524-service-tokens.md) | 서비스 간 인증과 발급 키 | Map 오류 응답 복원·중복 인증 거절 | 운영 호출 호환과 읽기 오류 확인 |
| [T-527](../../tasks/T-527-overlap-forecast.md) | 일정 겹침 예상 | 준비 시간과 편집 시간 분리 측정 | Map·Transport의 실제 계산 시간 |
| [T-530](../../tasks/T-530-admin-login-rail-tone.md) | 관리자 로그인 화면 색 | 승인된 색과 공용 로그인 검사 | 배포 도메인별 표시 |
| [T-533](../../tasks/T-533-next-ui-py.md) | UI·Python 누적 채택 | W1~W6 신규 위반 차단과 대기·복원 시험 | 실행 표본·부하·창 응답 대조 |

## CI 변경

[Common #385](https://github.com/digitie/kor-travel-common/pull/385)는 패키지 설치 검증과 PostgreSQL 검증을 나눴다. 이전 8건의 전체 경과 중앙값은 20분 8.5초, 변경 후 각 실행은 10분 11초, 9분 22초, 10분 5초다. 마지막 실행에서 러너 시간 합은 7.9% 늘었다. [단계별 측정](../../tasks/T-518-ci-speed-and-uniformity.md)에 표본 수, 병목과 목표 미달을 기록했다.

## 운영 확인

- 2026-12-30 15:39 KST에 n150 Manager #797의 관리 화면과 공용 Dagster를 교체했다. 관리 화면은 HTTP 200, 웹 서버와 데몬은 모두 정상이다. 네 코드 위치와 활성 항목 75개, 설정 지문이 교체 전과 같았다. 교체 계획을 다시 조회했을 때 변경 대상이 없었다.
- 15:46 KST까지 교체 후 첫 예약 수집 1건 성공, 실패 0건, 센서 32개의 갱신을 확인했다. CPU와 메모리 비교는 호스트별로 따로 집계한다.
- Manager의 실제 브라우저에서 로그인, 본인 확인, 설정 패널 표시, 로그아웃을 확인했다. 서로 짝이 되는 로그인·로그아웃 감사 행 2건의 세션과 주소 지문은 같았다. 원본 접속 주소 자체를 별도로 대조한 결과와는 구별한다.
- 16:18~16:20 KST에 두 번째 Manager의 API와 관리 웹을 교체했다. HTTP 200, 이전 설정 보존, 로그인·설정 패널·로그아웃, 감사 행 두 건의 세션과 접속 주소 지문 일치를 확인했다. 공용 Dagster의 교체 결과는 별도로 판정한다.
- 여덟 프로젝트의 최종 PR과 제작본에 대한 발행 전 자동 검사에서 병합 커밋, 패키지·정책 고정, 태그 중복 여부를 확인했다. 실제 릴리스는 아직 발행하지 않았다.

### 서비스별 확인

| 앱 | 교체 기준 | 실제 확인 |
|---|---|---|
| Concierge | #383 · b22e09992f | 16:32 KST. API와 MCP의 상태 조회 및 로그인 화면 200, 네 서비스 정상, 재시작 0건. 세션으로 본인과 설정을 조회하고 로그아웃했다. 교체 전후 수집 주기와 센서 상태가 같았다. |
| Map | #1748 · 85173fd856 | 17:06 KST. 세 컨테이너 정상. 관리자 로그인·설정 조회·로그아웃, 비밀번호 저장소 구성 확인. |
| PinVi | #1007 · 76e396c9 | 17:06 KST. 세 컨테이너 정상. 관리자 로그인·보존 설정 조회·로그아웃, 복귀 계획 확인. |
| Forest | #65 · 25642a0bf0 | 16:53 KST. 백엔드와 코드 서버에서 Python 3.14.11과 Common 1.19.1 확인. 일정 15개와 센서 17개 상태가 같았다. 관리 로그인·설정 조회·로그아웃, 공개 지도와 자료 응답을 확인했다. |
| Weather | #442 · 06dfc347d1 | 18:14:04 KST 배포 기록 확정, 18:16:32 최종 검증. API·코드 서버·웹 ARM64 3개 정상, 재시작 0건. 스키마 0072 유지, Python 3.14.11 확인. 관리자 로그인·설정 조회·로그아웃과 감사 기록 대조 통과. |
| Geo | #748 · 056404d12f | 18:32:22 KST 전환, 18:33:07 최종 확인. 세 컨테이너 정상, 재시작 0건. API와 코드 서버의 Python 3.14.11, 관리자 로그인·설정 조회·로그아웃, 감사 주소 일치 및 이전 이미지 복귀 계획을 확인했다. |
| Transport | #494 · 2cd6a9a0af | 19:03:07 KST 게이트웨이까지 교체. 다섯 컨테이너 정상. 로그인, 본인, 설정, 로그아웃과 감사 주소 일치 확인. |

Concierge의 첫 로컬 묶음에서 실제 서비스 계정이 모듈을 불러오지 못해 폐기했다. 파일 권한을 유지하는 방법으로 같은 소스를 다시 묶고 실제 계정으로 확인한 뒤 교체했다.

PinVi는 #1006의 복귀 이미지 지정이 실제 직전 이미지와 달랐다. [#1007](https://github.com/digitie/pinvi/pull/1007)에서 복귀 대상을 맞추고 이전 이미지로 스키마 호환성 5건을 확인했다. 배포용 후속 커밋은 16:42 KST에 CI 통과 후 병합했고, 병합 전후 파일 트리가 같다. 실제 배포 확인과 구분한다.

Forest의 첫 시도는 배포 실행기에 옵션이 누락되어 사전 검사에서 중단했다. 일정을 복원하고 기존 컨테이너 다섯 개가 그대로임을 확인한 뒤, 실행기 수정과 순서 시험을 거쳐 다시 진행했다. 공개 사이트의 관리 경로는 404, 인증 없는 내보내기는 403이었다. Manager에 공개 지도 링크가 표시되는지는 별도 확인 대상이다.

Map과 PinVi는 예약 수집 직전의 적재를 두 번 보류한 뒤 미적재 이미지만 전송했다. 교체한 여섯 서비스의 재시작은 0건이다. 비대상 컨테이너 24개와 일정 34개·센서 14개의 상태를 유지했다. 복귀 계획에서 PinVi의 이전 세 서비스가 모두 확인됐다. 복귀를 실행하지 않았다.

### Weather 배포 창

- 17:56에 단기예보·에어코리아·청정넷·내보내기 유지 작업을 요청에 따라 취소했다. 완료되지 않은 결과를 새 성공으로 세지 않았다. 특보는 자연 종료했다. 대기와 실행 및 별도 작업 프로세스가 모두 0일 때 교체했다.
- 18:14:38에 일정 22개와 센서 4개가 다시 켜졌다. 원래 끈 일정 2개와 센서 1개도 그대로다. 18:15 첫 정기 특보는 8초 만에 성공했다. 18:17:35에 최종 실행 상태와 잠금 해제를 확인했다.

### Geo 배포 창

- 교체 중 상태 확인이 일시 실패했다. 마지막 실패가 끝난 시각은 API 18:24:18, 코드 서버 18:25:19, 로그인 화면 18:27:08이다. 복원 후 원래 실행 3개와 정지 2개를 대조했다.
- 일시 정지 구간에 겹친 18:30 백업은 실행 기록이 없다. 수동으로 중복 실행하지 않았다. 복원 뒤 18:45 첫 정기 점검에서 예약 tick과 실행이 모두 성공했다. 18:45:01에 대기열에 들어가 18:45:50부터 18:45:56까지 실행됐다. 해당 회차에서 데이터베이스 덤프나 백업 파일 검증은 실행되지 않았다.

### Transport 배포 창

- 18:49:05 KST에 실행·작업 프로세스·진행 중인 평가가 모두 0이었다. 18:50:21에 기존 32개 정지를 확인했다. 18:55:00에 #494 API, 코드 서버, 공개 웹 교체가 성공했다.
- 18:56:09에 30개를 복원했다. 통합 재시도 센서 하나가 세 작업을 감시한다. 다른 이름·기본 시각·활성 상태는 모두 같았다. 18:51 실시간 수집은 정지 중 지나갔으며, 다음 정기 수집이 18:58:06에 성공했다.
- 관리자 웹은 18:59:57, 버스 연결 경로가 추가된 관리 게이트웨이는 19:03:07에 교체했다. 19:04:13에 경로 설정 두 파일과 실행본을 대조했다. EV·Fuel·Valkey·마이그레이션 등 비대상 6개 컨테이너 ID는 유지됐다.
- 운영 고속도로 표본 1,000건 중 949건에서 속도를 읽었고, 나머지 51건은 값이 없었다. 오래된 시각과 잘못된 시각은 0건이었다. 좌표가 있는 항목은 항구 390/755, 고속버스 46/459, 시외버스 196/5,863이었다. 조회 건수와 지도에 표시할 수 있는 건수를 구분한다.

### 후속 교체 준비

- [Map #1749](https://github.com/digitie/kor-travel-map/pull/1749)는 수집 부하 측정의 누락을 고쳤다. 병합 트리에서 n150용 이미지 3개를 로컬 Ubuntu-26.04의 ext4에서 만들었다. 관리자·사용자·서비스·전체 API 규격의 지문 4개가 현재 PinVi와 일치했다. 실제 교체는 양쪽 소스와 복귀 대상을 다시 대조한 뒤 진행한다.
- [PinVi #1008](https://github.com/digitie/pinvi/pull/1008)의 일정 메뉴, 날씨 알림, 설치 버전 및 관리 계정 회귀를 검토했다. 최종 후보 bcb3a960에서 앱 561건, API 단위 4,467건과 푸시 통합 11건이 통과했다. API 단위 11건은 생략했다. 웹 관리 계정 22건을 따로 확인했다. 승인된 시안 비교에는 한국어 에뮬레이터의 예시 알림을 사용했다.
- [Manager #799](https://github.com/digitie/kor-travel-docker-manager/pull/799)는 자격 변경과 감사 기록이 엇갈리는 경우를 보완한다. 기존 구현에서 추가 시험 23건 중 17건이 실패했다. 첫 수정에서는 23건이 통과했지만 결과 확인 전에 감사 기록이 정리되는 경우와 파일 반영 직후의 오류가 검토에서 추가로 드러났다.

### 병합 뒤 시험

- Common #385의 [병합본 검사](https://github.com/digitie/kor-travel-common/actions/runs/52714261817)에서 Chromium의 뒤로 가기 한 건이 처음 실패했다. 같은 시험을 로컬에서 10회 통과했고, 실패한 작업만 재실행해 두 번째 검사가 통과했다. 원인 해결로 보지 않는다.
- PinVi #1007에서 Android 빌드 번호만 23으로 올리고 배포본을 만들었다. 모바일 시험 546건과 타입 검사를 통과했다. 패키지 이름과 서명이 빌드 22와 같았다. 실제 휴대전화에서 갱신한 결과와는 구분한다.

### Map 배포 후 확인

- 17시 7분의 PinVi 일정은 직전 두 회차와 같은 조건으로 실행 대상이 없어 건너뛰었다. 일정은 켜져 있다.
- Map의 장소·행사·공지·경로 화면에서 유가 표시, 휴게소·졸음쉼터 전용 필터와 이전 공급자가 빠진 것을 확인했다. 운영 이미지와 정적 파일 25개를 대조했다.
- [일정 편집 측정](../../tasks/T-527-overlap-forecast.md) 10회 모두 2초 이내였다. [부하 기록 대조](../../tasks/T-533-next-ui-py.md)에서 24시간보다 긴 범위로 확인하자 수집은 성공했으나 측정값이 빠진 실행이 있었다.

### 외부 발급 키 화면 대조

[최초 구현](https://github.com/digitie/kor-travel-common/commit/2c45851f)과 Geo #748의 UI 1.18.1을 같은 합성 데이터로 비교했다. 독립된 승인 시안 원본을 찾지 못해 12월 23일 첫 구현을 기준으로 삼았다. 원본과 픽셀까지 같다는 판정은 하지 않았다.

| 항목 | 12월 23일 첫 구현 | UI 1.18.1 |
|---|---|---|
| 320·390px 목록의 동작 버튼 높이 | 28px | 44px |
| 모바일 만료 설정과 날짜 입력란의 상단 간격 | 228px | 64px |
| 1280px 만료 설정과 날짜 입력란의 상단 간격 | 92px | 64px |
| 발급·수정·사용량·폐기 | 통과 | 통과 |

한국어 Chromium에서 Playwright 6건을 모두 통과했다. 54개 장면에서 가로 넘침과 페이지 오류는 없었다. 모바일 목록 바깥의 저장·취소는 32px, 닫기는 28px로 유지했다.

## 앱별 병합 확인

아래는 CI 통과 후 병합된 소스다. 호스트에서 확인한 운영 결과는 별도로 기록한다.

| 앱 | PR | 병합 커밋 |
|---|---|---|
| Manager | [#797](https://github.com/digitie/kor-travel-docker-manager/pull/797) | [`dd3eecc1dd`](https://github.com/digitie/kor-travel-docker-manager/commit/dd3eecc1ddaabc4ad1164c082042a00dc6030cbe) |
| Geo | [#748](https://github.com/digitie/kor-travel-geo/pull/748) | [`056404d12f`](https://github.com/digitie/kor-travel-geo/commit/056404d12fcb37420747a7faebdee53f55c2452e) |
| Concierge | [#383](https://github.com/digitie/kor-travel-concierge/pull/383) | [`b22e09992f`](https://github.com/digitie/kor-travel-concierge/commit/b22e09992fc529f58331e41fec877b96fa51a251) |
| Forest | [#65](https://github.com/digitie/kor-travel-forest/pull/65) | [`25642a0bf0`](https://github.com/digitie/kor-travel-forest/commit/25642a0bf00993bc209846266ba772c0b597eec1) |
| Transport 복귀용 | [#493](https://github.com/digitie/kor-travel-transport/pull/493) | [`0de66250d5`](https://github.com/digitie/kor-travel-transport/commit/0de66250d58ed3e0a07d26d8a90ac9b0355d4dd7) |
| Transport | [#494](https://github.com/digitie/kor-travel-transport/pull/494) | [`2cd6a9a0af`](https://github.com/digitie/kor-travel-transport/commit/2cd6a9a0afb3b3c20fc7399bd5ae5afd87892362) |
| Map | [#1748](https://github.com/digitie/kor-travel-map/pull/1748) | [`85173fd856`](https://github.com/digitie/kor-travel-map/commit/85173fd85694ee3fde4494a11e5aebe6b0f42f58) |
| PinVi | [#1006](https://github.com/digitie/pinvi/pull/1006) | [`5344027aae`](https://github.com/digitie/pinvi/commit/5344027aae2d23d03e7932819102c25939f5866e) |
| PinVi 복귀 지정 | [#1007](https://github.com/digitie/pinvi/pull/1007) | [`76e396c9ea`](https://github.com/digitie/pinvi/commit/76e396c9eae1d97600d241e39639e72671cd441e) |
| Weather | [#442](https://github.com/digitie/kor-travel-weather/pull/442) | [`06dfc347d1`](https://github.com/digitie/kor-travel-weather/commit/06dfc347d127d0ce8148dd297171a627f5dd8444) |
| Manager 지표 인증 후속 | [#798](https://github.com/digitie/kor-travel-docker-manager/pull/798) | [`8865df4fc6`](https://github.com/digitie/kor-travel-docker-manager/commit/8865df4fc608b5a50aa0b646a5a77680f4b64750) |
| Map 부하 측정 후속 | [#1749](https://github.com/digitie/kor-travel-map/pull/1749) | [`3dd3202c7c`](https://github.com/digitie/kor-travel-map/commit/3dd3202c7c90d41d46f79fa773c141f7d8c7fec4) |
| Manager 자격 변경 | [#799](https://github.com/digitie/kor-travel-docker-manager/pull/799) | [`bdbe4b4568`](https://github.com/digitie/kor-travel-docker-manager/commit/bdbe4b4568ef91af222ac7c9918e61cf8f8b3d0f) |
| PinVi 일정과 날씨 푸시 | [#1008](https://github.com/digitie/pinvi/pull/1008) | [`0f7a3ddeb5`](https://github.com/digitie/pinvi/commit/0f7a3ddeb58d737716f059b7b22f3c125402d61b) |
| PinVi 복귀 선언 | [#1009](https://github.com/digitie/pinvi/pull/1009) | [`585010c79b`](https://github.com/digitie/pinvi/commit/585010c79b4a8837834928df93321a7002a8662b) |

후속 PR은 독립 검토 두 건과 CI를 통과한 뒤 병합했다. 각각의 병합 트리가 시험한 트리와 일치한다. 위의 운영 확인 결과는 해당 시점에 반영한 버전만 대상으로 한다.

### 운영 설정과 지표

- 일정 103개 중 실행 94개, 정지 9개다. 실행 여부, 시각, 시간대를 대조했다. 7개 앱 DB의 별도 저장 일정은 모두 0건이다. 센서는 통합 뒤 44개로 나머지 설정 차이가 없었다. 장기 관측 결과와 구분한다.
- 19:13:27 KST 기준 직전 15분 동안 6개 대상의 응답이 정상이었다. 제공자 키 읽기 오류 지표가 있는 4개 앱에서 최댓값은 교체 전후 모두 0이었다. 지표가 없는 앱은 오류 수 집계에서 제외했다.

### 19시대 후속 검증

- [Transport 실측](../../tasks/T-527-overlap-forecast.md)에서 편집 창은 154~205ms에 열렸고 최종 미리보기 8회 중 6회가 2초를 넘었다. 두 폭 모두 저장하지 않았다.
- [Manager #799](https://github.com/digitie/kor-travel-docker-manager/pull/799)는 검토 후 감사 정리·잠금 해제·같은 탭에서 재개한 패널의 재발급 문제를 보완했다. 독립 검토 두 건과 CI를 통과했다. 백엔드 전체 7,253건 통과, 101건 생략, 최종 패널 시험 21건 통과다. 서로 다른 탭과 직접 API 요청 사이의 중복 발급 방지까지 보장하지 않는다.
- [PinVi #1008](https://github.com/digitie/pinvi/pull/1008)은 병합 뒤 5개 워크플로를 통과했다. Android 앱 빌드 24의 서명을 직전 23과 대조했다. 한국어 Android 15 에뮬레이터에서 기존 빌드 15 위에 설치하고 비행기 모드에서 권한창과 메인 화면을 확인했다. [#1009](https://github.com/digitie/pinvi/pull/1009)는 서버 복귀 대상으로 직전 운영본 #1007을 지정한다. 두 병합본의 모바일 소스 트리는 같다.

## 12월 30일 후속 검증

20시 6분 KST 기준 [Manager #799](https://github.com/digitie/kor-travel-docker-manager/pull/799)에서 [Map #1749](https://github.com/digitie/kor-travel-map/pull/1749)와 [PinVi #1009](https://github.com/digitie/pinvi/pull/1009)를 함께 교체했다. 대상 여섯 개는 모두 정상이며 재시작은 없었다. 보호 대상 24개와 기존 정지 여덟 개를 유지했다. 저장소를 되돌리지 않고 직전 버전으로 돌아가는 계획을 두 번 검사했다. 20시 25분 조회한 직전 15분의 여섯 앱 가용성 최솟값은 1이었다. 배포 직후를 넘는 장기 관측 결과는 아니다.

### 후속 버전의 범위

1.19.1의 제작본을 보존하고 [Python 1.19.2](https://github.com/digitie/kor-travel-common/pull/388)를 별도로 만든다. 전체 정지 상태 만료, 편집 대상의 부하 조회, 겹침 계산을 바로잡았다. 설치 파일과 소스 배포본은 각각 병합 전후 바이트가 같다. 최종 패키지에서 PostgreSQL 18 시험 4,711건과 배포 도구 등 842건이 통과했다. 도구 3건은 생략했다. 화면 패키지 세 개는 1.18.1을 유지한다. 첫판과 후속판은 별도 태그와 카탈로그로 구별한다.

[중지 도구](https://github.com/digitie/kor-travel-common/pull/390)는 런타임 패키지 밖에 있다. 중단한 배포를 다시 시작할 때 감지기가 꺼진 채 남는 문제를 별도로 재현했다. Map이 쓰는 최종 적용본은 90건을 통과했다. 관찰 감지기를 먼저 되살린 뒤 상태와 종류를 대조한다.

## 2026-12-30 21시 추가 확인

- T-512에서 승인한 설정 진입점을 [Manager #800](https://github.com/digitie/kor-travel-docker-manager/pull/800), [PinVi #1011](https://github.com/digitie/pinvi/pull/1011)에 반영했다. 두 PR 모두 CI 통과 후 머지했다. 실제 서버에 적용된 이전 버전과 구분한다.
- Python 1.19.2 후보를 고정한 여덟 프로젝트의 PR은 모두 머지됐다. Manager의 두 CPU용 설치 패키지를 로컬에서 다시 읽고 검증했다. 운영 설치 전이다.
- Odroid의 격리 환경에서 47개 일정을 사전 계산한 뒤 일곱 번 변경했다. 첫 응답은 1.009~1.038초지만 최종 완료는 2.908~6.599초였다. 첫 응답으로 2초 기준을 충족했다고 판정하지 않는다. [#392](https://github.com/digitie/kor-travel-common/pull/392)에서 재계산을 개선한다.

## 12월 30일 보강 검증

- [T-527 실행 시간](../../tasks/T-527-overlap-forecast.md) 측정을 마쳤다. Odroid 격리 환경에서 초기 진입 뒤 7회 편집 중앙값은 1,681ms였다. 1회는 2,629ms로 2초를 넘었다. 실서비스 검증은 T-533에 남는다.
- [외부 읽기 키 화면](https://github.com/digitie/kor-travel-common/pull/393)과 [인증 정책](https://github.com/digitie/kor-travel-common/pull/394)이 병합됐다. 여섯 서비스의 관리자 컴포넌트에 합성 자료를 넣어 390px와 1440px에서 비교했다. 표준 화면 200쌍과 예전 키 화면 20쌍에서 요소 배치와 문구가 같았다. 390px에서 폐기와 취소는 모두 140×44px다. 운영 배포와 기존 키 호환성은 별도 확인한다.
- Manager #799 적용 후 두 호스트의 예약 상태를 복원했다. Odroid는 실행이 없는 구간에서도 발행 단계가 다른 표본을 제외했다. 동일 조건 세 쌍의 비교는 아직 끝나지 않았다.

## 12월 31일 공통 릴리스와 순차 전환

[제작본 #395](https://github.com/digitie/kor-travel-common/pull/395)의 소스는 `f7859f38624430f0a101bb69ff90ea9930060ec4`다. [카탈로그 #396](https://github.com/digitie/kor-travel-common/pull/396)에서 정책과 CI를 `14c984dd1f7e0ad8c0b789a1d14fa7ef874840d8`에 고정했다.

- 로컬에서 Python 4,725건과 UI 2,001건이 통과했다. 도구 시험은 851건 중 848건이 통과하고 3건이 건너뛰어졌다.
- 8개 채택 PR을 병합했고 해당 병합본에 대한 main 실행 36개가 성공했다. 배포는 각 호스트에서 실제로 확인한 단계만 기록한다.
- [Transport CI](https://github.com/digitie/kor-travel-transport/actions/runs/52843957035)의 EV 가로 화면 직접 진입 시험에서 최초 HTML 요청이 500을 반환했다. 같은 시각의 격리 서버에 ECONNRESET이 기록됐다. 원래 커밋으로 실패한 묶음을 재실행해 통과했다. 대기 시간이나 클릭 조건은 변경하지 않았다. 연결이 끊긴 원인은 확정하지 않았다.

| 앱 | 채택 PR | 병합본 |
|---|---|---|
| docker-manager | [#802](https://github.com/digitie/kor-travel-docker-manager/pull/802) | `e30541db65` |
| concierge | [#385](https://github.com/digitie/kor-travel-concierge/pull/385) | `140dd405fd` |
| map | [#1751](https://github.com/digitie/kor-travel-map/pull/1751) | `dc10bd2ae3` |
| pinvi | [#1015](https://github.com/digitie/pinvi/pull/1015) | `987277a76a` |
| geo | [#750](https://github.com/digitie/kor-travel-geo/pull/750) | `0a47c21ce1` |
| forest | [#68](https://github.com/digitie/kor-travel-forest/pull/68) | `8c44888cc1` |
| transport | [#497](https://github.com/digitie/kor-travel-transport/pull/497) | `f29e44f102` |
| weather | [#444](https://github.com/digitie/kor-travel-weather/pull/444) | `948585de12` |

### 운영 검증

시각은 모두 2026년 12월 31일 한국 시간이다.

- Manager는 n150에서 06시 29분, Odroid에서 06시 42분에 백엔드와 관리 화면을 검증했다. 두 호스트의 설치 소스와 기존 환경을 대조하고 상태, 첫 화면, 설정 화면에서 HTTP 200을 확인했다. 공용 Dagster 이미지는 유지했다.
- Concierge는 06시 53분에 컨테이너 4개의 상태와 새 리비전을 확인했다. API·MCP·로그인 화면은 200, 익명과 잘못된 인증은 401, 권한 밖 관리자 키 요청은 403이었다. DB 0043, 기존 일정 및 센서 상태는 유지했다.
- Geo v2가 URL에 노출되는 키를 거절한다. [PinVi #1016](https://github.com/digitie/pinvi/pull/1016)에서 POST 요청의 전용 키를 헤더로 옮겼다. Map의 공개·관리자 명세에 각각 26개 GET 경로의 인증 변경이 있어 페어 전환 전에 PinVi의 명세 사본과 검증 지문도 맞춰야 한다.

### 패키지 확인과 후속 검증

- [Python 1.19.3](https://github.com/digitie/kor-travel-common/releases/tag/py-v1.19.3), [UI 1.18.2](https://github.com/digitie/kor-travel-common/releases/tag/ui-v1.18.2), [토스트 1.18.2](https://github.com/digitie/kor-travel-common/releases/tag/toast-v1.18.2), [토큰 1.18.2](https://github.com/digitie/kor-travel-common/releases/tag/tokens-v1.18.2)의 태그와 공개 파일을 발행 후 재검증했다.
- [PinVi #1018](https://github.com/digitie/pinvi/pull/1018)에서 Map과 PinVi의 명세 네 묶음이 일치했다. Manager의 로컬 사전 검사에서 이전 페어와 새 후보가 모두 통과했다. 이 결과는 운영 교체 전 점검이다.
- T-319에서 n150은 동일 부하 세 쌍을 확인했다. Odroid는 06시 51분부터 4분간 측정했다. 비중첩 60초 4건, 5초씩 옮긴 60초 39건, 30초 41건에서 교체 전의 실행 구성이 일치하는 구간이 없었다. 구간끼리 겹치므로 합산하지 않는다. 비교 가능한 표본은 여전히 0쌍이다.
