# 보류한 공용 기능 여섯 가지 재평가

## 2026-12-30 · 1.x 소비 코드 기준

[T-508](../tasks/T-508-deferred-items-reevaluation.md)의 [독립 검토 두 건](../reviews/adversarial/2026-12-30-common-371.md)을 반영한 판정이다. [T-213](../tasks/T-213-ui-v0-2-0-release.md)·[T-310](../tasks/T-310-py-v0-1-0-release.md)·[T-444](../tasks/T-444-geo-baseui-ui-v02.md)는 1.x 발행·채택으로 대체됐다. 현재 여덟 저장소에서 쓰는 계약을 기준으로 삼았다. 초기 조사에 있었던 Airport는 이번 체크아웃에 없다.

| 후보 | 판정 | 현재 근거 |
|---|---|---|
| 공용 API 클라이언트 | 계속 보류 | OpenAPI에서 TS를 생성하는 저장소 2곳도 오류 생성자가 다르다. |
| 별도 페이지 코덱 | 계속 보류 | 7곳이 기존 `CursorCodec`을 쓴다. 일반 목록에는 서로 다른 정렬 키와 응답 규칙이 남았다. |
| Geo 표 엔진 추가 이관 | 폐기 | 8곳 모두 공용 표를 쓰며 Geo에 독립된 표 엔진이 남지 않았다. |
| 확인 창을 단일 호출 방식으로 통일 | 계속 보류 | 8곳이 공용 확인 창을 쓰지만 열림 상태와 처리 중 취소를 관리하는 주체가 다르다. |
| 토스트 엔진 강제 통일 | 계속 보류 | 선택형 Toast와 Sonner를 함께 쓰는 저장소가 2곳이다. |
| 전면 shadcn 레지스트리 | 계속 보류 | 정적 검사에서 우회 패치를 찾지 못했다. 과거 우회 횟수는 확인하지 못했다. |

신규 채택안이 없어 작업 번호나 ADR을 새로 제안하지 않는다. 아래 재검토 조건은 [설계 브리프](design-brief.md)의 D-10·D-28에 명시된 패치 2회 기준 외에는 이번 검토의 제안이다.

### 앱별 근거

표의 SHA는 각 소비자의 `HEAD`다. 작업 중인 이관본은 집계에서 제외했다. 오류는 대표 요청 경로 한 곳의 예외를, 페이지는 운영 로그 외의 예를 적었다. `CursorCodec` 열은 생성식을 포함한 Python 파일 수다.

| 저장소와 커밋 | 대표 오류와 필드 | 페이지 예 | `CursorCodec` |
|---|---|---|---:|
| Map `9eb41158a569b8c3a7ce393f4baba376cf00c802` | 관리자 `src/api/client.ts:21`의 `ApiClientError`에 path·problem·retryAfterSeconds | `infra/feature_repo.py`의 검색 순위·점수와 영역 검색의 feature ID | 1 |
| Pinvi `e4fed877ca85bcaba84547988fbbb674a0b66b3c` | `packages/api-client/src/client.ts:42`의 `ApiError`에 code·details·retryAfterSeconds·요청 번호 | `api/v1/trips.py:351`의 offset과 updated_at·여행 UUID | 1 |
| Geo `67ce6aaa81a8bc569babed2933d4a8c785ecf759` | `kor-travel-geo-ui/lib/api.ts:9`의 `ApiError(status, message, requestId)` | `core/dataset_version.py:175`의 시각·버전 토큰 | 1 |
| Forest `160c2dba24c443943d3f9aeb2ff874d064b5ba33` | 공개 웹 `lib/api.ts:31`의 `ApiError(status, requestId?)` | `backend/app/service_exports.py:288`의 십진 정수 ID | 1 |
| Weather `ec39671a49c08d1f40c71cf13e1ef7d974f2653b` | 관리자 `lib/api.ts:273`의 `ApiError`에 status·code·requestId | `routers/weather.py:772`의 offset, `routers/service_exports.py`의 스냅샷별 다음 페이지 | 1 |
| Transport `e366a4b736af2773410500407e137e283806fee9` | `frontend/src/lib/api.ts:22`의 `ApiError(message, status, requestId?)` | `backend/app/service_exports.py:250,607`의 세대·ID 또는 십진 정수 ID | 1 |
| Concierge `b2689b4bf9625784d10ea05ed63c961fa927dd05` | `frontend/src/lib/api.ts:495`의 `ApiRequestError`에 status·body | `services/list_pagination.py:83`의 최초 조회 상한 ID와 정렬 키 묶음 | 3 |
| Docker Manager `eba57c66b32ccad5e4e228f43bd21ca0aae4a632` | `frontend/src/lib/api.ts:6`의 `ApiError`에 code·serverMessage | `api/admin.py:81` 로그인 감사 조회의 limit | 0 |

아래 숫자는 TS·TSX에서 해당 모듈 경로를 직접 언급한 파일 수다. 타입 가져오기도 포함한다. 선언한 의존성만으로는 사용으로 세지 않았다. `window.confirm(` 직접 호출은 8곳 모두 0건이다.

| 저장소 | 공용 표 | 공용 확인 창 파일 수와 사용 방식 | `@kor-travel/toast` | Sonner |
|---|---:|---|---:|---:|
| Map | 19 | 1 · `createConfirmDialog` | 0 | 2 |
| Pinvi | 8 | 1 · `ControlledConfirm` | 0 | 0 |
| Geo | 1 | 1 · `TriggerConfirm` | 1 | 0 |
| Forest | 2 | 1 · `createConfirmDialog` | 1 | 2 |
| Weather | 4 | 1 · `createConfirmDialog` | 0 | 2 |
| Transport | 14 | 1 · `createConfirmDialog` | 1 | 3 |
| Concierge | 2 | 1 · `TriggerConfirm` | 2 | 0 |
| Docker Manager | 3 | 4 · `usePanelConfirm`과 타입 참조 | 1 | 0 |

### 판단 근거와 재검토 조건

1. **API 클라이언트** · [공통성 조사 §2.3](../survey/commonality-matrix.md)와 D-01은 오류 해석 차이 때문에 패키지 결정을 미뤘다. Map의 관리자·사용자와 Geo의 `scripts/gen-types.mjs`가 `openapi-typescript`를 쓴다. 두 앱에서 생성자까지 같은 쌍은 0개다. [오류 문구](../../packages/ui/src/human-error.ts)의 `errorFactsFromBody`와 [요청 번호](../../packages/ui/src/request-id.ts)의 `publicRequestId`는 이미 별도로 쓸 수 있다. 타입을 생성하는 두 앱 이상에서 인증 실패, 재시도, 요청 번호와 응답 해석까지 같은 코드가 반복되면 패키지 추가 ADR을 검토한다.
2. **페이지 코덱** · [백엔드 조사 §3 C6](../survey/cross/backend.md)와 D-15의 쟁점은 정렬 키와 전체 건수 정책이다. [기존 코덱](../../packages/py/kor-travel-common/src/kortravelcommon/ops/cursor.py)은 종류와 질의 지문을 받는다. Concierge는 일반 목록에도 적용했다. Forest와 Transport의 `_decode_cursor` 두 함수는 ASCII 십진수와 int4 상한을 똑같이 검사한다. 공통점은 이 짧은 입력 검사까지다. 두 앱 이상이 같은 페이지 응답·정렬·이전 커서 호환을 요구하고 기존 코덱으로 처리할 수 없을 때 다시 본다. 공개 응답 변경에는 별도 계약 검토가 필요하다.
3. **표** · [UI 조사 §3.3·§7](../survey/cross/ui-components.md)의 Geo 13파일·표 모드 26회는 초기 수치다. [ADR-017](../adr/017-shadcn-radix-shared-components.md) 이후 `kor-travel-geo-ui/components/ui/VirtualTable.tsx:79–112` 한 파일이 검색·건수·정렬 열을 변환해 공용 표로 넘긴다. 현재 JSX 소비 12파일에서 `as="table"` 15회, Geo의 TanStack Virtual 직접 가져오기 0파일이다. [공용 표](../../packages/ui/src/virtual-table.tsx)는 `DataTable`도 같은 구현으로 내보내며 로딩·빈 목록·오류·데이터와 `rowHeader`를 지원한다. 엔진 추가 이관은 재개 조건 없음. 검색 도구의 공용화는 별도 문제다.
4. **확인 창** · [UI 조사 §4.3](../survey/cross/ui-components.md)과 [UX 조사 C7·C18](../survey/cross/ux-patterns.md)의 네 API는 [공용 모듈](../../packages/ui/src/confirm-dialog.tsx) 안에서 공존한다. 팩터리와 패널 훅은 동사 라벨을 검사한다. 앱이 버튼을 그리는 Pinvi·Geo·Concierge의 JSX 18·9·7곳은 모두 `confirmLabel`을 지정했다. Pinvi `apps/web/components/trips/TripActions.tsx:232`의 `확인`은 안내만 닫고, 유료 작업은 `보강 시작`으로 구분한다. 별도 상태 관리 없이 처리 중 취소·초점 복귀·트리거를 같은 방식으로 표현할 수 있고 두 앱 이상이 같은 우회 구현을 만들면 다시 본다.
5. **토스트** · [UX 조사 C8](../survey/cross/ux-patterns.md)과 D-13의 행동 계약은 [UI 계약 UC-3.7](../standards/ui-contract.md)로 이어진다. [선택형 Toast](../../packages/toast/index.js)를 직접 쓰는 5곳과 Sonner를 쓰는 4곳 중 Forest·Transport가 겹친다. Map의 `components/copy-button.tsx`는 `createCopyButton(toast)`로 피드백을 주입하고, Concierge는 `ReviewUndoSnackbar.tsx`에서 실행 취소를 제공한다. 엔진 통일이 필요하다는 근거는 찾지 못했다. 주입으로 해결되지 않는 같은 초점·대기열 문제가 두 앱 이상에서 재현되면 재검토한다.
6. **전면 레지스트리** · D-10·D-28과 [ADR-007](../adr/007-react-ui-package-delivery.md)의 우회 패치 2회 기준은 충족 근거가 없다. [T-211](../tasks/T-211-ui-registry-channel-drift.md)은 도구를 만들지 않고 종료됐다. [ADR-019](../adr/019-frontend-policy-guard-model.md)의 의존성 검사는 설치본 수정 이력을 세지 않는다. 독립적인 우회 패치 두 건의 커밋·이유가 확보되면 배포 방식 ADR을 다시 검토한다.

### 같은 날 작업 중인 API 변경

[T-536](../tasks/T-536-shared-contracts.md)에서 Map과 Pinvi가 공유하는 범위는 공개 장소 보강본의 데이터 계약이다. [PinviPublicData와 항목별 출처 검사](../../packages/py/kor-travel-common/src/kortravelcommon/public_enrichment.py), [공개 링크 정규화](../../packages/py/kor-travel-common/src/kortravelcommon/public_links.py), [조사 일정 검증](../../packages/py/kor-travel-common/src/kortravelcommon/opening_hours.py)을 두 앱에 연결했다. 공개본은 `partial` 명시를 요구하고 검색은 생략을 허용한다. 이 변경은 앱의 HTTP 클라이언트나 페이지 응답 형식을 통합하지 않는다. Map의 세 OpenAPI 프로필을 기존 파일과 대조했으며 차이가 없었다. 소비 앱의 고정 커밋 집계에는 이 작업을 넣지 않았다.

### 수집 로그

- Common `b6682f94bd9e14b1cb9d6d489b9ba1e57650daa5`와 위 여덟 SHA를 WSL Ubuntu-26.04에서 조사했다. `git rev-parse HEAD`, `git ls-tree -r --name-only HEAD`, `git cat-file --batch`로 커밋의 파일을 읽고 `git grep -nE`로 사용 위치를 대조했다. 경로가 `test`·`tests`·`__tests__`·`e2e`·`vendor`·`fixtures`·`migrations`인 디렉터리와 `test_*`·`*.test.*`·`*.spec.*`·`*.stories.*`·`*.d.ts`를 제외했다.
- TS·TSX에서 `class (ApiError|ApiRequestError|ApiClientError) extends Error`는 각 1파일이다. UI 표는 `@kor-travel/ui/virtual-table`, `@kor-travel/ui/confirm-dialog`, `@kor-travel/toast`, `from "sonner"`와 작은따옴표 표기를 셌다. JSX 라벨은 TypeScript 구문 트리에서 `ConfirmDialog`·`ConfirmActionDialog`·`ConfirmActionButton`의 시작 태그를 조사했다. Python은 `CursorCodec(` 호출 파일을 세고 가져오기와 구현을 대조했다. 별칭과 간접 호출은 누락될 수 있다.
- `python3 -B -X utf8 tools/ui_drift.py --pins consumers.pins.json`은 NOT_RUN(도구 없음, 종료 코드 2). 여덟 앱의 매니페스트·잠금 파일·패치 파일에서 `patch-package`, `patchedDependencies`, `patch:@kor-travel`, `@kor-travel/.*\.patch`를 찾은 결과 0파일이다. Manager의 추적 패치 4개는 Compose용이다. 설치 후 수동 변경과 과거에 제거한 패치 수는 알 수 없다.
- 작업 트리 시험은 `packages/ui`에서 `vitest run --maxWorkers=1`로 `common-followup-ui`·`admin-patterns`·`virtual-table`·`notifications`·`human-error`·`request-id`·`pagination-bar` 7파일 79건, `packages/toast`에서 `node --test test/toast.test.mjs` 4건, Python에서 `pytest -q tests/ops/test_ops_log_query.py tests/ops/test_ops_primitives.py` 116건 통과.
- [표 브라우저 시험](../../packages/ui/smoke/virtual-table-browser.spec.ts)과 [대화상자 브라우저 시험](../../packages/ui/smoke/dialog-browser.spec.ts)은 각각 가상·일반 표와 긴 확인 창의 동작을 다룬다. 브라우저·소비 앱 전체 e2e는 NOT_RUN(이번 검증은 정적 조사와 관련 단위 시험에 한정). UI·백엔드 독립 리뷰와 판정 확정이 남았다.
