# T-329 로그 검색과 상세 조회

- 상태: IN_PROGRESS
- 우선순위: P3
- 선행: T-328
- Gate: 격리 설치, 긴 줄·결측·가림·키보드·모바일 회귀 및 Geo 채택

승인한 로그·요청 타임라인 시안을 운영 개요와 같은 제품별 색상으로 구현한다. 단일 앱에서 쓰며 프로젝트 선택기는 두지 않는다.

## 공용 화면과 소비자 계약

- 구조화된 로그에 전체·시스템·실행·감사·요청, 기간·최소 수준, 메시지·로거·이벤트·요청 및 실행 ID 검색, 커서 이동을 제공한다. 기존 LogExplorer의 실시간·일시정지·검색 계약은 유지한다.
- 선택한 행과 타임라인·로그 상세는 동기화한다. KST 절대 시각과 첫 이벤트부터 경과, 가려진 상세와 식별자 복사, 부분 조회·빈 결과·오류를 구분한다. 요청 ID가 없으면 로그 상세만 표시한다.
- 모바일은 전체 화면 상세, 키보드 닫기, 포커스 복귀와 긴 문자열 줄바꿈을 보장한다.
- Geo는 ops:logs 권한과 실제 저장된 기록만 사용한다. 적재 작업 로그와 운영 이력은 별도 화면을 그대로 유지한다.

## 소비자 적용

- UI 0.2.21부터 전역 스타일에 `@kor-travel/ui/ops-log-console.css`를 가져오고 `@kor-travel/ui/ops`의 `OpsLogConsole`을 로그 권한이 있는 화면에 연결한다. 셸의 h1 아래에 본문 h2가 온다. 공통 메뉴 키는 logs다.
- `loadLogs(query, signal)`은 원천(all 포함)과 기간(minutes), 선택적인 최소 수준·검색·커서, page_size를 받아 `OpsEnvelope<OpsConsoleLogs>`를 반환한다. 원천별 counts와 page.total은 실제 집계가 있을 때만 준다. 이전·다음은 커서를 사용한다.
- `loadTimeline(requestId, signal)`은 `OpsEnvelope<OpsConsoleTimeline>`을 반환한다. 부분 실패는 meta.sources에 표시한다. HTTP 기록이 하나로 확정될 때만 http를 넣는다. 두 함수는 안정된 참조로 전달하고 사용자·권한이 바뀌면 컴포넌트를 새로 마운트한다. 불필요한 상세는 서버에서 제외한다.
- 요청 ID는 initialRequestId 또는 검색창에 UUID v4·v7 또는 ULID를 넣고 Enter로 연다. 별도 실시간 구독이 필요한 기존 소비자는 LogExplorer를 그대로 사용할 수 있다.
