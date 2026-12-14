# T-324 운영 콘솔 화면 — 로그·API 호출·요청 타임라인

- 상태: IN_PROGRESS
- 우선순위: P1
- Gate: ui 타입·vitest, py 모델 단위·스냅샷 drift, 2인 리뷰
- 선행: T-320
- 외부 선행: 없음
- 소유 저장소: kor-travel-common
- 병렬: 파이프라인 화면(카탈로그·실행 상세·실패·스케줄) 작업과 병행 가능(파일 분리, barrel·계약 모델만 공유)

[공용 운영 콘솔 설계](../architecture/ops-console.md) §3.1 9·10번 화면("API 호출"·"로그")의 공용 부품이다. §12의 `CallExplorer`·`LogExplorer`·`RequestTimeline`을 [T-320](T-320-ops-console-p0-primitives.md) 프리미티브(레지스트리·배지·`KstTime`·`FilterBar`·`CursorPager`·`JsonModal`·`useOpsLive`) 위에 만든다.

## 고정 결정

- 데이터 조회는 앱이 주입한다(`DagsterOperations` 방식). 부품은 그리기와 지역 상태(필터·cursor·일시정지)만 갖는다.
- 상태 라벨·tone은 `ops-status.ts`만 쓴다(로그 수준 `log_level`, HTTP `http`, 원천·의존성 `source`, quota 소진 `flag`). enum 원문을 렌더하지 않는다. 단, 아래 "후속(열린 위험)" F-1이 닫힐 때까지 호출 결과 "응답 없음"·quota "한도 임박" 문구와 원천·의존성 `reason` 분류 코드("사유 TIMEOUT")는 레지스트리 밖에 있다.
- 로그 message·타임라인 summary는 React text로만 그린다(§10). 행 JSON은 `JsonModal`이 한 번 더 가린다. URL은 표에 싣지 않는다.
- 계약 정본은 `kortravelcommon.ops.models`(추가만)이고 UI 타입은 스냅샷에서 생성한다.
- 실시간 tail은 첫 쪽에서만 맨 위에 더한다(목록은 최신순). 스냅샷을 읽는 중에 온 줄은 모았다가 합치고 `seq ≤ liveCursor`는 버린다(§5.6 빈틈 없음). 앱은 `onSnapshot`의 `liveCursor`·`ledgerId`로 구독한다. 일시정지 중에는 끼우지 않고 대기 건수만 세며 보존 상한(기본 500)을 넘으면 오래된 줄부터 버리고 그 사실과 다시 읽기를 보인다.
- 순수 함수는 `"use client"` 없는 `ops-explorer-model.ts`에 둔다(서버 컴포넌트 사용).
- `call.outbound` 분 집계를 구간 집계에 더하는 규칙은 앱마다 달라 부품이 하지 않는다. 앱이 `refreshKey`로 다시 읽는다.

## 구현 범위

1. py `ops.models`: `OpsLogRecord`·`OpsLogListData`·`OpsTimelineItem`·`OpsTimelineData`·`OpsQuotaUsage`·`OpsOutboundTargetStats`·`OpsOutboundCallsData`·`OpsInboundRequestRecord`·`OpsDependencyStatus`.
2. ui `ops-log-viewer`: `LogExplorer`, `createOpsLogTailFeed`·`logRecordFromLiveEvent`·`logTailFilter`·`matchesLogFilters`.
3. ui `ops-call-tables`: `OutboundTargetTable`·`QuotaBar`(`quotaLevel`, 0.8 경고)·`OutboundCallTable`·`InboundRequestTable`·`CallExplorer`.
4. ui `ops-dependency-health`: `DependencyHealthList`(모르는 값·해석 불가 시각 → 확인 불가, 오래된 `ok` → 오래됨), `mergeDependencyStatus`.
5. ui `ops-request-explorer`: `RequestExplorer`·`isValidRequestId`(M4.1, Python `is_valid_request_id`와 같은 식).
6. ui `ops-request-timeline`: `RequestTimeline`(시각순·앱 배지·종류 라벨·수준·앱별 `meta.sources` 띠·불완전 표시·시계 차이 안내).
7. ui `ops-explorer-model`(순수 함수), `ops-explorer-parts`: `OpsRefLink`(상대 경로·http(s)만 링크)·`OpsSourcesStrip`·`OpsJsonButton`·`useOpsCursorList`·`OpsListError`.

## 후속(열린 위험)

| ID | 내용 | owner | gate·목표 | 근거 |
|---|---|---|---|---|
| F-1 | `ops-status.ts`에 호출 결과(`call` domain: 응답 없음)·quota 임박(`flag` 또는 별도 항목)·`reason` 분류 코드 문구 표(일반 문구 + 코드 대체)를 더하고 부품이 그것을 쓰게 바꾼다 | common 유지자 | 앱 채택 P1 첫 PR 전. 병행 중인 파이프라인 화면 PR(같은 레지스트리 파일) 병합 뒤 | 리뷰 A-P3-08·A-PF-P3-01 |
| F-2 | 실시간 이벤트를 프레임(약 100ms) 단위로 묶어 한 번에 반영(초당 수십 줄에서 전체 재렌더 줄이기) | common 유지자 | 앱 채택 P1에서 초당 수십 줄 관측 시 | 리뷰 B-P3-02(상한 500으로 비용은 유계) |

## 범위 밖

앱 채택(라우트·조회 함수·`useOpsLive` 연결, P1), 백엔드 `GET {ops}/logs`·`/calls/*`·`/timeline/*`·`/dependencies` 라우터, 분 집계 병합, 발행(ui 다음 버전은 T-320a 이후 별도).

## 수용 기준

- [x] 모델 단위 시험(KST 직렬화·수준 5단계·quota 범위·분류 코드)과 스냅샷 drift 시험 통과.
- [x] 부품 vitest: 렌더·레지스트리 tone·일시정지/재개 대기·quota 경계·원천 띠·텍스트 렌더(HTML 주입 없음)·cursor 콜백.
- [x] 2인 적대 리뷰와 disposition(최종 두 PASS, [리뷰](../reviews/adversarial/2026-12-12-ops-console-logs-calls-timeline.md)).

## 검증 명령

```bash
npm run check
cd packages/ui && npx vitest run test/ops-log-viewer.test.tsx test/ops-explorer.test.tsx test/ops-contract.test.ts
cd packages/py/kor-travel-common && uv run pytest -q tests/ops/test_ops_primitives.py
```

## evidence

PR #120 본문과 [journal](../journal.md).

## rollback·release 차단 조건

- 추가만 하는 변경. `git revert` 1회.

## 소비자 적용 후속

- Geo는 기존 API 호출 메뉴와 CallExplorer의 대상별 집계·인바운드 목록을 사용한다. Map과 같은 두 조회 계약을 따르고 앱마다 다른 원천·표본·권한 판정은 앱에 남긴다. 호출 원문과 URL을 노출하지 않는다.
- 관리 화면 틀은 기존 공용 제목·연결 상태·오류 부품을 우선한다. 모바일 상단 바 배치, 재시도·리디렉션과 권한 정책은 각 앱이 관리한다.
- Common 셸과 Geo가 중복 검사하던 검색 위치, 스크롤, 터치 영역, 상세 이동을 브라우저에서 재검증한다. 테스트 전용 코드는 운영 번들에 넣지 않는다.
- Geo, Map, Manager가 각각 관리하는 프런트 산출물은 고정한 Common 카탈로그와 제작본으로 갱신한다. 설치 중인 패키지만 대상으로 하며 기본 동작은 변경 계획 확인이다. 앱에 없는 의존성이나 새 기능은 추가하지 않는다.

### UI 0.2.24 사용법

- 기존 `@kor-travel/ui/ops`의 `CallExplorer`에 `fetchOutbound`와 `fetchInbound`를 넘긴다. 집계와 요청 목록을 표시할 때 `@kor-travel/ui/ops-call-explorer.css`를 선택해 가져오면 좁은 본문에서 열 이름과 값을 세로로 배치한다. 가림·권한은 서버에서 처리한다.
- 실시간 구독이 거절되면 `OpsLiveRejection`에 `error:`로 시작하는 분류 코드를 넘긴다. 재시도나 인증은 앱에서 수행한다.
- Playwright를 이미 사용하는 앱은 시험에서만 `@kor-travel/ui/ops-browser-test`의 `expectLogControls`, `captureLogSearchPosition`, `expectMobileLogDetail`을 가져온다. 페이지 준비와 응답 지연 제어는 앱이 담당한다.
- [프런트 산출물 갱신](../evidence/releases/frontend-artifact-update.md)은 기존 vendor 경로와 정책을 검증하고 변경 계획을 먼저 보여 준다.

### 운영 연결과 배포 자동화 수용 기준

- 기존 호출 조회 함수의 계약을 유지하고 선택형 검증을 제공한다. 기본 JSON에는 허용한 열만 전달한다. 앱별 권한·엔드포인트·표본·추가 필터는 앱이 관리한다.
- 실시간 로그는 구독 거절과 재동기화를 구분하고 다른 필터의 커서로 재개하지 않는다. 호출 표와 JSON 상세의 모바일 회귀를 브라우저에서 검사한다.
- 조회 취소·재시도, 세션 변경 통지, 이벤트 합산 재조회는 각각 독립적으로 쓸 수 있어야 한다. 해제 후 지연 응답은 화면을 바꾸지 않는다.
- main 제작본 출처와 무결성을 대조해 카탈로그와 적용 안내를 생성한다. 명시적으로 선택한 공유 vendor·추가 CI 고정값만 변경하며 미리 보기, 중단과 재실행을 검증한다.

- Geo와 Weather 모두 저장 조회와 실시간 보기를 분리한다. 실시간 첫 목록은 조회 전 읽은 원장 위치가 필요하다. 첫 페이지 복귀용 커서와 섞지 않는다. 원천은 발행하는 것만 구독한다. 구독 거절은 자동 재시도하지 않고, 원장 교체 시 새 목록으로 바꾼다.
- Map의 요청 ID 필터, Transport의 선택형 개별 호출, PinVi의 추가 검색 조건과 공유 vendor를 보존한다. 잘못된 열, 오래된 응답, 다른 탭의 로그아웃과 공유 파일 일부 갱신을 회귀 검사한다.

- [여섯 프로젝트의 0.2.25 채택 상태와 1.0 전환 기준](../evidence/releases/ops-console-1.0-adoption.md)에서 공용 처리와 앱별 차이를 대조한다.

### F-2 수용 기준

실시간 로그가 연속으로 들어오면 여섯 앱이 사용하는 공용 화면에서 표시 갱신을 약 100ms 단위로 합친다. 첫 줄, 일시정지·재개, 세션·필터 교체와 구독 해제, 원장 경계와 기존 보존 한도를 회귀 시험한다. 운영 서버에는 부하를 보내지 않는다.
