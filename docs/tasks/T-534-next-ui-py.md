# T-534 UI 1.15와 Python 1.17

- 상태: DONE
- 우선순위: P2
- Gate: 공용 시험, 전체 브라우저 시험, 독립 리뷰 두 건
- 선행: 없음
- 외부 선행: UI 1.14.0과 Python 1.16.0의 앱 채택

## 목표

1.14.0과 1.16.0을 채택하면서 나온 할 일을 모아 UI·tokens·toast 1.15.0과 Python 1.17.0으로 낸다. 채택을 막는 문제가 오면 그것부터 고친다.

## 고정 결정

- 이미 만든 1.14.0과 1.16.0 묶음은 다시 만들지 않는다. 고칠 것은 이 버전에 넣는다.

## 구현 범위

### 요청 번호

- [x] `settings.tsx`: `SecretSettingsForm`과 `SettingsBoundary`의 `errorMessage`를 `ErrorText`로 그린다. 지금은 요청 번호가 문구 끝에 글로만 붙어 단추로 복사할 수 없다.
- [x] `settings.tsx`의 `ListError`(로그인 기록과 공개 API 키 목록의 오류): 앱이 글자를 넘기면 `ErrorText`로 그린다. 앱이 직접 만든 화면(ReactNode)을 넘기면 지금처럼 그대로 둔다.
- `request-id-note.tsx`의 복사 결과를 알리는 자리는 [T-535](T-535-next-ui.md)로 옮겼다.
- [x] `backup-restore.tsx`의 복원 창: 실행을 거절당하면 코드만 보이고 오류 문구를 버린다. 계획을 읽지 못했을 때도 정해 둔 문구만 보인다. 두 곳 모두 받은 문구를 `ErrorText`로 그려 요청 번호까지 보인다.
- [x] `settings-management.tsx`: 연결 검사가 받은 오류를 버리고 "점검 실패"만 보인다. 요청 번호가 있으면 함께 보인다. 앱이 던진 오류의 문구만 `ErrorText`로 그리고, 응답 모양이 틀린 오류는 "점검 실패"로 둔다.
- [x] `ops-request-timeline.tsx`: `RequestTimeline`은 실패했는지만 받아서 요청 번호를 보일 수 없다. 받은 오류를 넘겨 `ErrorText`로 그린다.
- [x] 앱이 넘긴 오류 문구를 글로만 그리는 나머지 공용 부품도 `ErrorText`로 그린다. 앱은 고칠 것이 없다.
  - `admin-shell.tsx`의 `AdminLogoutButton`
  - `ops-explorer-parts.tsx`의 `OpsListError`
  - `virtual-table.tsx`의 목록 오류
  - `ops-run-detail.tsx`의 정체 판정 오류(`stall.error`)
  - `dagster-operations.tsx`의 `SnapshotError`
  - `backup-restore.tsx`의 `BackupHistoryTable` 오류(글자일 때만)
- [x] 공용 부품이 직접 요청하고 응답의 요청 번호를 버리는 곳에서 번호를 함께 보인다: `address-refresh.tsx`의 조회와 예약, `settings-accounts.tsx`의 계정 변경.

### 동작 이력

- [x] 좁은 칸에서 "결과 확인 처리" 단추를 동작 이름과 시각 아래에 44px로 놓아 옆으로 밀지 않고 누르게 한다([T-533](T-533-next-ui-py.md)에서 넘어옴).
- [x] 채택할 때 이 단추를 줄마다 하나만 있다고 보는 앱 시험을 고친다. CSS를 읽지 않는 시험(jsdom)에는 둘 있다.

### 손가락으로 누르는 크기

- [x] 터치 화면에서 44px보다 작게 눌리는 곳을 고친다. 1.14.0의 시험 화면과 앱 화면에서 폭 390px과 1100px으로 쟀고, 까닭은 모두 공용 CSS에 있다.
  - 관리 지도의 출처 단추: 두 폭 모두 24x24px. 넓히는 규칙이 `.kt-map-shell` 안에만 있다.
  - 공개 지도의 출처 단추(1100px): 접으면 44x30px, 펼치면 34x30px. 위는 "내 위치로" 단추가 덮고, 펼치면 오른쪽이 화면 밖으로 나간다.
  - 공개 지도의 종류 칩(1100px, 두 줄): 윗줄 높이 42px. 아랫줄 칩의 넓힌 자리가 덮는다.
  - `StatStrip`의 링크: 폭이 글자만큼이다(두 글자 20px). `size="sm"` 카드의 첫 줄은 높이도 42px이다.

### 상세 시트

- [x] `detail-sheet.tsx`와 `sheet-swipe.ts`: 머리글 안의 단추를 누르다 손가락이 세로로 8px쯤 움직이면 끌기로 보고 누르기를 버린다. 15px보다 적게 움직이면 누른 것으로 본다.
- [x] 닫기에 글자를 함께 적는 모양을 `DetailSheetClose`와 `MapDetailOverlay`에 둔다. 채택할 때 유가, 숲·산, PinVi 추천 상세가 같은 것을 쓴다.
- [x] `DetailSheet`의 `finalFocus`가 `useDialogFocusReturn`처럼 함수도 받는다.

### 지도에서 겹치는 자리

- [x] 지도 요약(`map-controls.css`의 `.kt-map-stage-summary`)이 폭을 다 쓰면 지도 종류 단추(`map-engine.css`)를 덮어 누를 수 없다. 요약과 단추가 함께 있어도 넓은 폭과 휴대폰 폭에서 모두 눌리게 한다. 고친 뒤 앱이 따로 둔 규칙을 지우게 알린다.
- [x] 눕힌 휴대폰에서 지도 출처 줄이 오른쪽 노치 자리로 들어간다(`map-shell.css`, 844x390, 좌우 노치 47px). 안전영역을 더하는 규칙이 축척이 있는 지도에만 걸린다. 축척이 없는 지도에서도 출처 글과 단추가 안전영역 안에 있게 한다.

### 수집 신선도 표

- [x] `ops-dataset-freshness.tsx`의 `DatasetFreshness`: 차원 열이 늘 "상태"보다 앞에 있어 좁은 화면에서 "상태"가 밀려 잘린다. 상태 뒤에 둘 차원의 key를 받는 선택 속성을 더한다. 넘기지 않으면 지금과 같다.

### 1.15.1

1.15.0 후보를 앱에 넣으며 찾은 것이다. UI·tokens·toast만 올리고 Python은 1.17.0 그대로다. 1.15.0은 발행하지 않는다.

- [x] `DetailSheetClose`의 `labeled`와 `MapDetailOverlay`의 `labeledClose`: 머리글이 좁으면 글자를 숨기고 X만 남긴다. 화면 읽기 이름과 44px은 그대로다. 기준은 머리글의 폭(container query)이다.
- [x] `map-shell.css`: 글자를 키운 좁은 화면에서 긴 이름이 본문을 밀어내지 않게 한다. 접으면 세 줄, 펼치면 시트의 절반까지 보이고 나머지는 이름만 스크롤한다.
- [x] `ops-log-console.tsx`, `ops-log-inspector.tsx`: 로그나 요청 기록을 읽지 못하면 요청 번호를 함께 보인다.

### 나중에 볼 것

지도와 상세 시트, 동작 이력에서 미룬 것은 [T-535](T-535-next-ui.md)로 옮겼다.

### 글자 크기

- [x] `address-refresh.tsx`와 `opening-hours-editor.tsx`: 글자색과 함께 적은 `text-kt-sm`을 `cn`이 글자색과 같은 갈래로 보고 지운다. `text-[length:var(--text-kt-sm)]`로 적어 정한 크기로 나오게 한다. 앞뒤 캡처를 먼저 보인다.
- [x] `ops-log-console.css`: 12px보다 작게 남은 글자(10px, 11px, 11.5px)를 12px로 올린다.

### 수집 화면의 API 명세

- [x] 수집 화면의 다섯 경로(`/v1/ops/collections*`)가 돌려주는 503과 주기 미리보기의 409를 OpenAPI에 적는다. 코드가 던지는 상태를 모아 명세와 견주는 시험을 둔다.

### `/version`의 커밋 필드

- [x] 여덟 앱의 `/version`이 공통 규약([openapi](../standards/openapi.md) M5)대로 맨 위의 `commit`으로 소스 커밋을 알리게 한다. 이름을 바꾸지 않고 `commit`을 더하며, 지금 있는 필드는 그대로 둔다. 명세의 예외는 늘지 않는다.
  - Map: 지금은 `data.commit`이다. 맨 위에 `commit`을 더한다.
  - weather: 지금은 `git_commit`이다. `commit`을 더한다.
  - geo: 맨 위에 `commit`을 더했다([geo #743](https://github.com/digitie/kor-travel-geo/pull/743)). 배포한 뒤 응답만 확인한다.
  - transport, concierge, PinVi, forest, Manager: 이미 `commit`이다. 바꿀 것이 없다.

## 범위 밖

- 앱의 코드와 배포(위의 `/version`은 각 앱의 다음 PR에서 고친다)
- T-533에 남은 배포 뒤 측정

## 예상 변경 파일

- `packages/ui/src/`: `settings.tsx`, `settings-management.tsx`, `request-id-note.tsx`, `ops-request-timeline.tsx`, `ops-dataset-freshness.tsx`, `ops-explorer-parts.tsx`, `ops-run-detail.tsx`, `admin-shell.tsx`, `virtual-table.tsx`, `dagster-operations.tsx`, `settings-accounts.tsx`, `backup-restore.tsx`, `ops-action-history.tsx`, `address-refresh.tsx`, `opening-hours-editor.tsx`
- `packages/ui/`: `ops-log-console.css`, `map-controls.css`, `map-engine.css`, `map-shell.css`
- `packages/py/kor-travel-common/src/kortravelcommon/ops/`: 수집 화면의 라우터와 그 시험

## 수용 기준

- [x] 위에 적은 공용 부품에 요청 번호가 붙은 문구를 넘기면 번호를 단추로 복사할 수 있고, 시험이 부품마다 확인한다.
- [x] 복원 창에서 거절과 조회 실패의 문구와 요청 번호가 보인다.
- [x] 연결 검사와 요청 타임라인이 실패했을 때 요청 번호가 보인다.
- [x] 320px, 360px, 390px 폭에서 글자 100%, 150%, 200%와 긴 이름, "뒤로" 단추가 겹쳐도 이름, 닫기, 본문이 함께 보인다(1.15.1).
- [x] 지도 요약과 지도 종류 단추가 함께 있을 때 단추가 넓은 폭과 휴대폰 폭에서 모두 눌린다.
- [x] 좌우 노치를 흉내 낸 844x390px에서 축척이 있는 지도와 없는 지도 모두 출처 줄이 안전영역 안에 있다.
- [x] 수치 차원을 상태 뒤에 두면 390px에서 신선도 표의 "상태"가 옆으로 밀지 않아도 보인다. 속성을 넘기지 않은 표의 열 순서는 그대로다.
- [x] 320px과 390px에서 동작 이력의 단추가 옆으로 밀지 않아도 보이고 눌린다.
- [x] 상세 시트의 닫기 단추가 손가락이 세로로 12px 움직여도 눌리고, 길게 끌면 눌리지 않고 높이가 바뀐다. Chromium 시험으로 확인했다. 아이폰 실기기는 `NOT_RUN`이다.
- [x] 위에 적은 곳에서 실제로 눌리는 범위를 재는 시험이 44x44px 이상으로 통과한다.
- [x] 수집 화면이 실제로 돌려주는 상태 코드가 모두 OpenAPI에 있고, 시험이 둘을 견준다.
- [x] 여덟 앱의 `/version`에서 맨 위의 `commit`을 같은 방법으로 읽을 수 있고, 전에 있던 필드도 남아 있다.

## 검증 명령

```bash
npm test --workspace packages/ui
python -B -X utf8 tools/validate_plan.py
```

## evidence

- 구현: [#360](https://github.com/digitie/kor-travel-common/pull/360), 후보: [UI 1.15.0](../evidence/releases/ops-console-ui-1.15.0-catalog.md)과 [Python 1.17.0](../evidence/releases/py-1.17.0.md)
- 1.15.1: [#363](https://github.com/digitie/kor-travel-common/pull/363), 후보: [UI 1.15.1](../evidence/releases/ops-console-ui-1.15.1-catalog.md), [리뷰](../reviews/adversarial/2026-12-26-ui-1151-363.md)
- 앱의 채택 시험을 마쳤다. [여덟 앱의 PR과 검사 결과](../evidence/releases/ops-console-ui-1.15.1-catalog.md#발행-전-시험)를 확인했다.
- 2026-12-26에 여덟 앱 배포 뒤 [UI 1.15.1](../evidence/releases/ops-console-ui-1.15.1-catalog.md#발행)과 [Python 1.17.0](../evidence/releases/py-1.17.0.md#발행)을 발행했다. 공개 파일 다섯 개와 제작본이 일치한다. 남은 수용 기준은 별도로 추적한다.
- 여덟 앱에서 `/version` 응답의 최상위 `commit`이 배포 커밋 전체와 일치하고 기존 필드가 유지되는 것을 확인했다.

### 2026-12-30 소비자 UI 재점검

- 소비자 시험에서 동작 이력의 “결과 확인 처리” 단추를 줄마다 하나로 세는 jsdom 검사는 찾지 못했다. Map `e2e/ops-pipeline.spec.ts`는 Playwright의 역할과 이름으로 화면에 보이는 단추를 찾는다. PinVi `AdminRunEvents.test.tsx`는 이 단추를 세지 않는다.
- Map `curation-candidates-client.tsx`의 감사 전이 오류를 공용 `ErrorText`로 표시한다. `e2e/curation-candidates.spec.ts`도 오류 문장, 요청 번호와 복사 단추를 구분해 찾는다. `TransitionTimeline`을 분리해 시험한 결과 요청 번호가 있는 경우와 없는 경우 모두 다시 시도가 동작했다. 앱 전체 Playwright 시험은 미실행이다.
- 유가 `transport-map.tsx`, forest `details.tsx`, PinVi `FeatureMapView.tsx`에서 글자 있는 닫기를 쓴다. 유가의 단추 폭 규칙은 `[data-labeled]`를 제외한다. transport의 지도 요약에는 바탕지도 단추를 피하려고 더한 여백이 없고, 오류일 때 여백을 없애는 규칙은 남아 있다. weather의 숫자 차원 `delayed_locations`는 넓은 화면에만 나온다.

## rollback

PR을 되돌린다.
