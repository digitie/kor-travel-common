# Common #286 적용과 운영 검증

Python 1.9.2 · UI, 토큰, 토스트 1.7.3

구역이 둘 이상일 때만 이동 버튼을 제공한다. 메뉴와 주소, 화면별 권한은 앱에서 유지한다. 전후 화면은 합성 데이터로 구성한 격리 예시이며 실서비스의 배포 전후 캡처가 아니다.

## 프로젝트별 진행

집계 기준 2026-12-21 20:05:47 KST

앱 7개 중 병합 7개 · 배포와 UI 모두 통과 7개 · 부분 확인 0개

앱별 배포 대상 8건 중 배포 통과 8건 · PC 통과 8건 · 모바일 통과 8건

Manager #738 두 대상 중 배포 통과 2/2 · PC 통과 2/2 · 모바일 통과 2/2 · 전체 통과 2/2

Manager는 #738 인수 당시의 결과를 집계한다. 후속 변경은 별도로 표시하며 위 집계에 더하지 않는다. 모든 대상에서 배포와 PC·모바일 UI를 통과해야 앱 검증이 완료된다. 미확인은 해당 병합본의 판정 자료가 없다는 뜻이다.

|프로젝트|변경|단계|
|---|---|---|
|[Common #286](https://github.com/digitie/kor-travel-common/pull/286)|설정 세션, 지도·차트와 로그, Dagster 진단, 계측, 소비자 가이드 검사|병합|
|[Common #288](https://github.com/digitie/kor-travel-common/pull/288)|관리자 설정 구역과 초점 복구, 작은 화면의 공개 키 목록|병합|
|[Common #289](https://github.com/digitie/kor-travel-common/pull/289)|모바일 설정 구역 이동 버튼 높이 보완 · 1.9.2 발행 후|병합|
|[Common #287](https://github.com/digitie/kor-travel-common/pull/287)|UI·토큰·토스트 1.7.3 및 Python 1.9.2 배포 파일 대조|발행 검증|
|[Geo #714](https://github.com/digitie/kor-travel-geo/pull/714)|설정과 로그, 권한 확인과 계측|병합 · 배포·UI 검증 완료 / 배포 통과 · PC 통과 · 모바일 통과|
|[Weather #400](https://github.com/digitie/kor-travel-weather/pull/400)|설정과 시각 선택, 동기화 진단|병합 · 배포·UI 검증 완료 / 배포 통과 · PC 통과 · 모바일 통과|
|[Transport #434](https://github.com/digitie/kor-travel-transport/pull/434)|설정, 지도와 수집 진단, 배편 원천 오류 분류|병합 · 배포·UI 검증 완료 / 배포 통과 · PC 통과 · 모바일 통과|
|[Concierge #354](https://github.com/digitie/kor-travel-concierge/pull/354)|설정, 로그 가림과 인증 계약|병합 · 배포·UI 검증 완료 / 배포 통과 · PC 통과 · 모바일 통과|
|[Map #1695](https://github.com/digitie/kor-travel-map/pull/1695)|설정, 지도 확대 안내와 작업 상태|병합 · 배포·UI 검증 완료 / 배포 통과 · PC 통과 · 모바일 통과|
|[Pinvi #928](https://github.com/digitie/pinvi/pull/928)|관리 설정 7개 화면과 여행·탐색 지도|병합 · 배포·UI 검증 완료 / 배포 통과 · PC 통과 · 모바일 통과|
|[Manager #738](https://github.com/digitie/kor-travel-docker-manager/pull/738)|설정, 차트, 전환 직전 조건과 운영 진단|병합 · 배포·UI 검증 완료 · 전체 통과 2/2 / 대상 1 배포 통과 · PC 통과 · 모바일 통과 / 대상 2 배포 통과 · PC 통과 · 모바일 통과|
|[Manager #747](https://github.com/digitie/kor-travel-docker-manager/pull/747)|후속 변경 · 중앙 수집과 경보 규칙|병합 · 운영 검증 완료 · 대상 통과 2/2 / 대상 1 배포 통과 · PC 통과 · 모바일 통과 / 대상 2 배포 통과 · PC 통과 · 모바일 통과 / 중앙 최종 검증 통과|

## 공통 적용과 수정 이력

첫 조사에서 공통 설정 배치를 사용한 프로젝트는 5개였다. Pinvi와 Manager는 응답 구조가 다르다는 이유로 조사 대상에서 빠졌다. 두 앱에 공통 구역을 연결한 뒤 7개 앱을 재검토했다.

권한이 바뀌어 선택한 구역이 사라지면 남은 구역으로 초점을 복구한다. 재조회 버튼만 사라질 때에는 해당 영역에 머물고 화면 밖의 초점은 옮기지 않는다.

공개 키 목록은 좁은 화면에서 열 이름과 값을 세로로 표시한다. 원래 표의 접근성 정보와 폐기 권한을 유지한다.

## 검증 근거

Common 설정 작업에서 두 검토자가 초점 복구 문제를 재현했다. 수정 뒤 두 검토자가 재검토했다. UI 시험 1,522건과 React Doctor를 통과했다.

업무별 설정 조회, 로그와 역할 처리, 차트의 선별 시험 151건을 통과했다. Pinvi 관리자 설정 관련 시험 54건과 Manager 화면 시험 115건을 통과했다.

공용화 조사에서는 가이드와 코드의 중복 관찰을 포함해 4,052개 항목을 점검했다. 이 숫자는 적용률을 의미하지 않는다. 화면별 설정 시험은 일반 사용자나 다른 역할에 새 권한을 부여하지 않는다.

오류 상세를 펼칠 때의 가림 처리, 작은 화면에서의 메뉴 위치, 관리자 로그 확인 절차를 추가로 대조했다. 운영 요청과 복구 동작 자체는 앱에 남겼다.

Common #288 병합본에서 Pinvi 관리자 7개 경로와 Manager 설정 모달을 다시 검증했다. 작은 화면에서 키 표의 가로 넘침이 사라졌다. 폐기 확인을 취소하면 초점이 기존 버튼으로 돌아왔다.

7개 앱 9개 경로에서 React Doctor를 실행했다. Map과 Concierge의 설정 분기를 분리하고 Weather 지도 컴포넌트의 반환 구조를 정리했다. 재검사에서 경고가 없었다.

Transport의 주차장 실시간 수집은 일시 전송 오류만 제한적으로 재시도한다. 소유권 확인과 기존 데이터 보존을 포함한 모의 시험 72건을 통과했다. 실서비스 재수집 성공 여부는 별도로 확인한다.

Concierge 모바일 CI에서 발견한 설정 이동 버튼 높이 문제를 #354에서 수정했다. 별도 Common #289는 1.9.2 발행 이후의 공용 수정이다. 320·390·767px에서 44px, 768·1280px에서 40px를 확인했고 단위 시험 51건이 통과했다.

Pinvi 관리 설정의 페이지 제목과 구역 제목을 따로 확인하도록 E2E 검사를 보완했다. Transport는 배편 응답의 마지막 행이 불완전할 때 수집 완료로 오인하지 않도록 검사했다.

## 1.9.2 적용 이후의 검증

Common #289의 6개 CI 검사가 통과했다. 기존 1.9.2 패키지와 카탈로그는 유지했다. Pinvi #928에서는 지도 모형에 이동 중지를 추가하고 확대 전에 호출되는지 검사한다. Transport #434의 권한 변경 시험은 실제 공용 설정 제목을 찾도록 수정했다.

Concierge 새 이미지의 격리 환경에서 Dagster 센서 정의 3개가 기준 목록과 일치함을 확인했다. Weather #400의 브라우저 설치 단계에서 발생한 외부 패키지 저장소 오류는 실패 작업만 재실행해 해결했다.

## 전환 중 관찰 기록

Manager #738의 첫 호스트 전환 기록에 따르면 기존 배포 기록과 DB를 유지하고 일정별 실행 상태를 모두 복원했다. Docker 마운트 목록은 순서가 달라질 수 있어 전체 항목을 정렬해 비교했다.

기존 중앙 수집 대상의 정상 응답을 확인했다. 외부 응답 검사 중 Concierge에서 일시적 시간 초과가 발생했고 재검사에서 검사 대상 화면 파일이 모두 내부 응답과 일치했다. 이 기록은 신규 계측 연결이나 두 호스트의 UI 검증을 입증하지 않는다. 위 진행 표에는 병합본별로 별도 확인한 결과만 반영한다.

## 전후 화면

Manager PC의 인증과 감사 구역은 변경 전 한 화면에 함께 보여 같은 캡처를 사용했다. Map과 Weather의 비밀번호 영역은 권한 확인 중인 상태다. 이 화면에서는 배치만 비교하며 권한 확인 완료나 저장 성공은 판정하지 않는다.

### Common #288 · 설정 구역 이동 · 1440px · Geo 스타일을 사용한 격리 화면. 합성 자료.

![변경 전](screens/common-settings138-1440-before.png)

![변경 후](screens/common-settings138-1440-after.png)

### Common #288 · 설정 구역 이동 · 390px · Geo 스타일을 사용한 격리 화면. 합성 자료.

![변경 전](screens/common-settings138-390-before.png)

![변경 후](screens/common-settings138-390-after.png)

### Concierge 관리자 설정 · 1280px · 격리 화면 · 합성 자료

![변경 전](screens/concierge-setting-1280-before.png)

![변경 후](screens/concierge-setting-1280-after.png)

### Concierge 관리자 설정 · 390px · 격리 화면 · 합성 자료

![변경 전](screens/concierge-setting-390-before.png)

![변경 후](screens/concierge-setting-390-after.png)

### Geo 관리자 설정 · 1280px · 격리 화면 · 합성 자료

![변경 전](screens/geo-setting-1280-before.png)

![변경 후](screens/geo-setting-1280-after.png)

### Geo 관리자 설정 · 390px · 격리 화면 · 합성 자료

![변경 전](screens/geo-setting-390-before.png)

![변경 후](screens/geo-setting-390-after.png)

### Manager · 인증과 키 · PC · 격리 화면 · 합성 자료

![변경 전](screens/manager-setting-desktop-before.png)

![변경 후](screens/manager-setting-desktop-after.png)

### Manager · 감사 기록 · PC · 격리 화면 · 합성 자료

![변경 전](screens/manager-setting-desktop-audit-before.png)

![변경 후](screens/manager-setting-desktop-audit-after.png)

### Manager · 인증과 키 · 모바일 · 격리 화면 · 합성 자료

![변경 전](screens/manager-setting-mobile-before.png)

![변경 후](screens/manager-setting-mobile-after.png)

### Manager · 감사 기록 · 모바일 · 격리 화면 · 합성 자료

![변경 전](screens/manager-setting-mobile-audit-before.png)

![변경 후](screens/manager-setting-mobile-audit-after.png)

### Manager · 고정된 배포 버전 · 합성 503 오류 · 격리 화면

![변경 전](screens/manager-setting-pins-before.png)

![변경 후](screens/manager-setting-pins-after.png)

### Manager · 현재 실행 상태 · 합성 503 오류 · 격리 화면

![변경 전](screens/manager-setting-status-before.png)

![변경 후](screens/manager-setting-status-after.png)

### Map 관리자 설정 · 1280px · 격리 화면 · 합성 자료

![변경 전](screens/map-setting-1280-before.png)

![변경 후](screens/map-setting-1280-after.png)

### Map 관리자 설정 · 390px · 격리 화면 · 합성 자료

![변경 전](screens/map-setting-390-before.png)

![변경 후](screens/map-setting-390-after.png)

### Concierge · 오류 메시지의 인증값 가림 · 격리 Chromium 합성 자료

![변경 전](screens/patch286-concierge-430-before.png)

![변경 후](screens/patch286-concierge-430-after.png)

### Manager · 360px 성능 창 가로 넘침 해소 · 격리 Chromium 합성 자료

![변경 전](screens/patch286-manager-360-before.png)

![변경 후](screens/patch286-manager-360-after.png)

### Manager · 키보드와 버튼으로 시점 선택 · 격리 Chromium 합성 자료

![변경 전](screens/patch286-manager-860-before.png)

![변경 후](screens/patch286-manager-860-after.png)

### Weather · 기온과 미제공 시점 구분 · 격리 Chromium 합성 자료

![변경 전](screens/patch286-weather-390-before.png)

![변경 후](screens/patch286-weather-390-after.png)

### Pinvi 관리자 · 관리자 활동 · 1440px 격리 화면 · 합성 자료

![변경 전](screens/pinvi-setting-audit-1440-before.png)

![변경 후](screens/pinvi-setting-audit-1440-after.png)

### Pinvi 관리자 · 관리자 활동 · 390px 격리 화면 · 합성 자료

![변경 전](screens/pinvi-setting-audit-390-before.png)

![변경 후](screens/pinvi-setting-audit-390-after.png)

### Pinvi 관리자 · 위치 접근 기록 · 1440px 격리 화면 · 합성 자료

![변경 전](screens/pinvi-setting-audit-location-1440-before.png)

![변경 후](screens/pinvi-setting-audit-location-1440-after.png)

### Pinvi 관리자 · 위치 접근 기록 · 390px 격리 화면 · 합성 자료

![변경 전](screens/pinvi-setting-audit-location-390-before.png)

![변경 후](screens/pinvi-setting-audit-location-390-after.png)

### Pinvi 관리자 · 백업 · 1440px 격리 화면 · 합성 자료

![변경 전](screens/pinvi-setting-backup-1440-before.png)

![변경 후](screens/pinvi-setting-backup-1440-after.png)

### Pinvi 관리자 · 백업 · 390px 격리 화면 · 합성 자료

![변경 전](screens/pinvi-setting-backup-390-before.png)

![변경 후](screens/pinvi-setting-backup-390-after.png)

### Pinvi 관리자 · 파일 관리 · 1440px 격리 화면 · 합성 자료

![변경 전](screens/pinvi-setting-files-1440-before.png)

![변경 후](screens/pinvi-setting-files-1440-after.png)

### Pinvi 관리자 · 파일 관리 · 390px 격리 화면 · 합성 자료

![변경 전](screens/pinvi-setting-files-390-before.png)

![변경 후](screens/pinvi-setting-files-390-after.png)

### Pinvi 관리자 · MCP 토큰 · 1440px 격리 화면 · 합성 자료

![변경 전](screens/pinvi-setting-mcp-tokens-1440-before.png)

![변경 후](screens/pinvi-setting-mcp-tokens-1440-after.png)

### Pinvi 관리자 · MCP 토큰 · 390px 격리 화면 · 합성 자료

![변경 전](screens/pinvi-setting-mcp-tokens-390-before.png)

![변경 후](screens/pinvi-setting-mcp-tokens-390-after.png)

### Pinvi 관리자 · 보존 정책 · 1440px 격리 화면 · 합성 자료

![변경 전](screens/pinvi-setting-retention-1440-before.png)

![변경 후](screens/pinvi-setting-retention-1440-after.png)

### Pinvi 관리자 · 보존 정책 · 390px 격리 화면 · 합성 자료

![변경 전](screens/pinvi-setting-retention-390-before.png)

![변경 후](screens/pinvi-setting-retention-390-after.png)

### Pinvi 관리자 · 시스템 점검 · 1440px 격리 화면 · 합성 자료

![변경 전](screens/pinvi-setting-system-1440-before.png)

![변경 후](screens/pinvi-setting-system-1440-after.png)

### Pinvi 관리자 · 시스템 점검 · 390px 격리 화면 · 합성 자료

![변경 전](screens/pinvi-setting-system-390-before.png)

![변경 후](screens/pinvi-setting-system-390-after.png)

### Transport 관리자 설정 · 1280px · 격리 화면 · 합성 자료

![변경 전](screens/transport-setting-1280-before.png)

![변경 후](screens/transport-setting-1280-after.png)

### Transport 관리자 설정 · 390px · 격리 화면 · 합성 자료

![변경 전](screens/transport-setting-390-before.png)

![변경 후](screens/transport-setting-390-after.png)

### Weather 관리자 설정 · 1280px · 격리 화면 · 합성 자료

![변경 전](screens/weather-setting-1280-before.png)

![변경 후](screens/weather-setting-1280-after.png)

### Weather 관리자 설정 · 390px · 격리 화면 · 합성 자료

![변경 전](screens/weather-setting-390-before.png)

![변경 후](screens/weather-setting-390-after.png)

### Geo 오류 상세 가림 · 430px · 격리 화면 · 합성 자료

![변경 전](screens/geo-error-430-before.png)

![변경 후](screens/geo-error-430-after.png)

### Manager 오류 상세 가림 · 430px · 격리 화면 · 합성 자료

![변경 전](screens/manager-error-430-before.png)

![변경 후](screens/manager-error-430-after.png)

### Map 오류 상세 가림 · 430px · 격리 화면 · 합성 자료

![변경 전](screens/map-error-430-before.png)

![변경 후](screens/map-error-430-after.png)

### Transport 오류 상세 가림 · 430px · 격리 화면 · 합성 자료

![변경 전](screens/transport-error-430-before.png)

![변경 후](screens/transport-error-430-after.png)

### Concierge 오류 상세 가림 · 430px · 격리 화면 · 합성 자료

![변경 전](screens/concierge-error-430-before.png)

![변경 후](screens/concierge-error-430-after.png)

### Weather 오류 상세 가림 · 430px · 격리 화면 · 합성 자료

![변경 전](screens/weather-error-430-before.png)

![변경 후](screens/weather-error-430-after.png)

### Common #289 설정 구역 이동 · 320px · 버튼 40px → 44px · 격리 화면 · 합성 자료

![변경 전](screens/common-touch-320-before.png)

![변경 후](screens/common-touch-320-after.png)

### Common #289 설정 구역 이동 · 390px · 버튼 40px → 44px · 격리 화면 · 합성 자료

![변경 전](screens/common-touch-390-before.png)

![변경 후](screens/common-touch-390-after.png)

### Common #289 설정 구역 이동 · 1280px · 버튼 40px 유지 · 격리 화면 · 합성 자료

![변경 전](screens/common-touch-1280-before.png)

![변경 후](screens/common-touch-1280-after.png)
