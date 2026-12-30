# T-533 UI 1.14와 Python 1.16

- 상태: IN_PROGRESS
- 우선순위: P2
- Gate: 공용 시험, 전체 브라우저 시험, 독립 리뷰 두 건
- 선행: 없음
- 외부 선행: UI 1.13.0과 Python 1.15.0의 앱 채택

## 목표

1.13.0과 1.15.0을 채택하면서 나온 할 일을 모아 UI·tokens·toast 1.14.0과 Python 1.16.0으로 낸다. 채택을 막는 문제가 오면 그것부터 고친다.

## 고정 결정

- 겹침 계산을 줄여도 답은 처음부터 센 것과 같아야 한다.

## 구현 범위

### 지도 상세의 머리글이 잘리지 않는다

- [x] `MapDetailOverlay`의 머리글이 내용만큼 커진다. 전에는 글 한두 줄 높이로 묶여, 설명 줄과 단추를 함께 넣으면 제목과 단추가 잘렸다. PC에서도 그랬다.
- [x] 지도가 아주 낮으면 본문 4rem을 남기고 머리글 안에서 스크롤한다. 닫기와 접기는 늘 보인다.
- [x] 채택할 때 weather는 앱 CSS(`app/globals.css`의 `@container weather-inspector`)에서 상세 제목의 `max-height` 제한을 지운다. 남겨 두면 상세 칸이 16rem 이하일 때 제목이 계속 잘린다. 320px 화면과, 390px 화면에서 글자를 200%로 키운 때다.

### 공개 지도의 시트가 바탕지도 안내를 가리지 않는다

- [x] `MapShell`의 목록이나 상세가 아래 시트로 열리는 폭에서 "바탕지도 서비스가 일시 중단되었습니다" 안내가 시트 뒤에 가린다. 안내를 시트와 지도 출처 위로 올리고 내 위치 단추와 8px 띄운다. 시트를 끝까지 펼치면 안내를 숨겨 가려진 단추에 초점이 가지 않게 한다.
- [ ] 채택할 때 transport는 앱 CSS(`components/public-ev.css`)를 "바탕지도 중단 안내" 주석부터 끝까지 지우고 `e2e/public-ev.spec.ts`의 바탕지도 시험으로 확인한다. 유가 화면의 `public-fuel-toolbar.css`는 `MapShell`을 쓰지 않으므로 그대로 둔다. 남겨 두면 앱 값이 공용 값을 이긴다.

### 창이 떠도 메뉴와 상단 바가 제자리에 있다

- [x] `html`에 `overflow-x: clip`이 있는 앱에서 화면을 내리고 창을 열면 sticky인 메뉴와 상단 바가 내린 만큼 밀려난다. 창이 `body`에 거는 `overflow: hidden`이 화면으로 넘어가지 않아서다. `radix.css`가 창이 떠 있는 동안만 `html`의 값을 푼다.
- 앱의 전역 CSS는 세 모양이고 모두 시험한다. `html`에만 둔 Map, `html`과 `body`에 둔 concierge, geo, Manager, transport 공개 화면은 이 규칙으로 고쳐진다. `body`에만 둔 forest, PinVi, transport 관리 화면, weather는 전에도 밀려나지 않는다. 아홉 화면 모두 `radix.css`를 가져오므로 버전만 올리면 된다.

### 동작 이력의 결과가 좁은 칸에서도 보인다

- [x] `ActionHistory`가 결과, 동작, 시각 순서로 보인다. 표가 놓인 칸이 30rem보다 좁으면 시각 열을 없애고 동작 이름 아래에 적는다. 전에는 1440px 화면에서도 옆으로 밀어야 결과가 보였다.
- 좁은 칸의 "결과 확인 처리" 단추는 [T-534](T-534-next-ui-py.md)로 옮겼다.
- [x] 채택할 때 이 표의 칸을 순서로 찾거나 시각을 하나만 있다고 보는 앱 시험을 고친다. CSS를 읽지 않는 시험(jsdom)에는 시각이 줄마다 둘 있다.

### 수집 목록이 겹침 계산을 기다리지 않는다

- [x] 켜진 일정이 바뀌면 미리 센 겹침을 버리고 처음부터 다시 센다. 전에는 그 직후의 첫 목록이 계산을 기다렸다. 이제 목록은 바로 답하고, 아직 세고 있는 칸은 `overlap_pending`과 "계산 중"으로 적는다. "없음"이나 0으로 보이지 않는다. 화면은 다 셀 때까지 5초마다 다시 읽는다.
- [x] 작업마다 걸린 시간도 기다리지 않는다. 여러 묶음 가운데 하나가 실패하면 읽은 묶음은 남기고 나머지만 다시 읽는다.
- [x] API가 뜰 때의 미리 읽기(`console.warm()`)가 실패하면 잠시 쉬고 몇 번 더 읽는다. 전에는 한 번 실패하면 화면을 열 때까지 비어 있었다.
- [x] 기록이 모자란 수집의 겹침도 응답 안에서 세지 않고 뒤에서 함께 센다. 상세 하나를 열 때는 전처럼 바로 센다.
- [x] 일정을 차례로 켜도 뒤의 계산은 한 번에 하나만 돈다. 목록을 만드는 동안에는 뒤의 계산이 비켜 준다.
- [x] 최근 실제로 함께 돈 수도 아직 읽고 있으면 "계산 중"으로 적는다(`recent_together_pending`). 동시 실행 제한만 바뀐 때도 다시 셀 때까지 옛 답을 보이지 않는다.
- [x] 계산하지 못한 때는 "계산 중"이라고 하지 않는다. 같은 일정은 1분 뒤에 다시 센다.
- [x] 목록과 상세를 다시 읽다가 실패해도 보이던 내용과 열어 둔 창을 남긴다.
- [x] 느린 응답의 단계별 시간을 경고로 남긴다. 전에는 보통 수준이라 앱의 로그에 보이지 않았다.
- [ ] 채택한 뒤 일정을 모두 켠 직후의 첫 목록을 잰다. 그래도 느리면 로그의 단계를 보고 정한다.

### 일정이 바뀐 직후의 겹침 계산을 줄인다

- [x] "주기 바꾸기" 창이 겹침 계산이나 느린 Dagster를 기다리지 않는다. 막는 이유와 시각을 먼저 보이고, 겹침은 다 세면 채운다. 여러 사람이 같은 주기를 보면 한 번만 센다.
- [x] 겹침을 보기 전에 저장할 수 있고, 그 사실이 동작 이력에 남는다. 세지 못한 때도 겹치지 않는 것처럼 보이지 않는다.
- [x] 한 시간마다 다시 세던 것을 하루 한 번으로 줄이고, 화면을 쓰는 앱은 밤에 미리 센다. 다시 센 까닭과 걸린 시간을 로그에 남긴다.
- [x] 다시 셀 때 옛 계산을 먼저 놓고, 계산이 쥐는 메모리를 줄인다. 답은 전과 같다.
- [x] 화면의 "계산 중"과 저장 단추는 시안을 보인 뒤에 넣었다.
- [ ] 켜진 일정이 바뀌면 여전히 서버 전체의 한 주를 처음부터 센다. 채택한 뒤 로그의 걸린 시간을 보고, 바뀐 수집만 다시 세는 방법이 필요한지 정한다.

### 평소의 "주기 바꾸기" 창을 느린 서버에서 확인한다

- [ ] 1.15.0을 배포한 뒤 창을 다시 잰다. 같은 일정을 여러 값으로 재고, 다른 작업이 도는 때와 쉬는 때를 나눈다. 2초를 넘으면 어느 단계가 CPU를 쓰는지 보고 더 줄인다([T-531](T-531-ui-1-12-py-1-14.md)에서 넘어옴).

### 화면이 준비되기 전에 적은 값

- [x] 처음부터 글이 든 `Textarea`, `NativeSelect`, 브라우저가 그리는 체크박스와 라디오에서 화면이 준비되기 전에 바꾼 값도 살린다(2026-12-25 정함).
- [x] 공용 `Checkbox`, `Switch`, `Select`는 살릴 값이 없다. 단추라서 스크립트가 오기 전에는 눌러도 바뀌지 않고, 화면도 바뀌지 않은 대로 보인다. 누른 것을 적어 두었다가 나중에 되풀이하면 그사이 다시 누른 것과 어긋날 수 있어 넣지 않는다.
- [x] 개발 모드(StrictMode)에서도 먼저 적은 검색어를 검색한다. 운영 빌드의 동작은 그대로다.

### 시트와 지도 화면

- [x] `sheet-swipe-browser.spec.ts`의 낮은 화면 시험과 `/map` 시험도 시트가 다 올라온 뒤에 자리를 재게 한다. `open()`의 기다림을 함수로 빼서 함께 쓰고, 주석을 "올라오기 전에 재면 WebKit은 다 올라온 자리를 준다"로 고친다.
- [x] `sheet-swipe.ts`: 손을 뗀 뒤 값을 지우는 예약(`requestAnimationFrame`)을 다음 손짓이 취소하게 한다. 지금은 한 프레임 안에 다시 밀면 시트가 잠깐 튈 수 있다. 코드로만 확인했다.

### 채택 검사 도구

- [x] `consumer_adoption.py --token-file`이 이름의 앞이나 뒤에 공백이 있는 파일을 거절한다. `--ux` 폴더가 겹칠 때의 시험도 더했다.
- [x] `policy.toml`의 `[adoption]`에서 `token-file`을 받는다.
- [x] `ux_lint --external-dirs`와 `policy.toml`의 `external`이 받아 온 외부 코드 폴더의 위반을 앱의 것과 따로 센다.
- [x] 매니페스트의 `openapi.exceptions`는 늘 빈 배열로 정했다. 문서와 틀은 레지스트리를 가리키는 문자열을 적으라고 했지만 채택 검사는 비어 있지 않으면 거절했다. 예외는 레지스트리 한 곳에만 적는다.

### 화면 규칙 대조에서 나온 것

- [x] 오류 문구의 요청 번호: 오류 응답에서 요청 ID(본문 `request_id`, 없으면 헤더 `X-Request-ID`)를 꺼내 안내 문구에 붙이는 함수를 공용으로 둔다(UX-G4.2).
- [x] 로그 화면의 "요청 ID"도 "요청 번호"로 적는다. API의 이름은 바꾸지 않는다.
- [x] 브라우저 탭 제목: `AdminShell`이 화면 제목과 같은 "영역 - 페이지"로 `document.title`을 맞춘다. 앱은 페이지마다 제목을 따로 적지 않는다.
- [x] 가운데 정렬인 `Empty`를 지우고(UX-G4.4) 공용 표 `VirtualTable`의 빈 상태도 `EmptyState`로 그린다.
- [x] `ux_lint`에 경고 W1~W6을 더한다([ux-guide](../standards/ux-guide.md) §4). 진행 중에 native `disabled`로 막는 단추도 경고로 찾는다.
- [ ] 앱이 정리되면 W1~W6을 실패로 바꾼다.
- [x] 움직임 줄이기에서도 도는 표시가 멈추지 않는다(UX-G9.3). tokens의 전역 규칙이 `.animate-spin`을 느리게 돌린다.
- [x] 겹친 창이 뜨는 순간 누른 Esc가 아래 창을 닫지 않는다.
- [x] 진행 중에 native `disabled`로 막는 단추를 공용 `Button`의 `loading`으로 바꾼다(UX-G9.2). 다른 작업 때문에 막는 단추는 그대로 두어도 되는지 규칙에 적는다.

### common의 PR 검사

- [x] `frontend.yml`과 `python-package.yml`이 [CI-11](../standards/ci-deploy.md)대로 PR의 head 커밋을 받고, 받은 커밋을 확인해 요약에 남긴다.
- [x] workflow의 권한, 러너, 받는 커밋, action 고정을 시험으로 본다(`tests/test_workflow_rules.py`). 지금 있는 workflow에서 잘못 잡는 것이 없다.

### 배포할 때 일정과 감지기를 멈추고 되살리는 순서

- [x] `tools/dagster_quiesce.py`를 둔다([순서](../runbooks/dagster-quiesce.md)). 배포하며 감지기를 멈춰도, 그때 돌던 확인이 끝나면서 멈춤을 덮어쓸 수 있다. 앱마다 배포 스크립트에서 따로 풀었고, 일정도 덮일 수 있다는 것과 되살린 뒤에도 같다는 것은 빠져 있었다.
- [x] 멈춘 뒤 돌던 실행과 확인이 끝날 때까지 기다리고, 멈춤이 남았는지 두 번 이어서 본다. 실패하면 처음 상태로 되살린다. 되살리기까지 실패하면 꺼진 채 남은 이름을 적고 실패로 끝난다.
- [x] 처음 켜짐 상태를 적어 두었다가 그대로 되살린다. 원래 꺼 둔 일정은 켜지 않고, 일정을 reset하지 않는다. 새 버전이 기본값을 꺼짐으로 내린 것은 켜지 않고 이름을 알린다.
- [ ] transport, forest, weather가 자기 스크립트 대신 쓴다. Map은 그다음에 옮긴다. 실행 결과를 받는 감지기를 맨 뒤에 멈추는 순서는 그때 더한다.

### 약속한 가장 낮은 Python에서 도는지 확인한다

- [x] 배포한 migration 파일의 수정을 막는 검사를 forest에서 옮겼다. `policy.toml`의 `[[deployed]]`로 켠다.
- [x] CI는 Python 3.14로만 돈다. 패키지는 3.12부터 돈다고 적었으므로, 3.13부터 생긴 문법이나 표준 라이브러리 인자를 쓰면 시험이 실패한다(`tests/test_minimum_python.py`). 기준 버전은 `requires-python`에서 읽는다. 검사 도구 `vermin`은 개발용(`dev`)에만 있다.

### 앞 버전에서 넘어온 것

- [ ] 30초보다 짧은 실행을 가르는 경계를 앱의 실제 기록과 견준다([T-531](T-531-ui-1-12-py-1-14.md)).
- [ ] 패키지에 든 의존성 검사가 그 패키지와 상관없는 축까지 고정하지 않게 한다([T-025](T-025-decouple-embedded-policy.md)).

## 범위 밖

- 앱의 코드와 배포

## 예상 변경 파일

- `packages/py/kor-travel-common/src/kortravelcommon/`: `overlap_forecast.py`, `run_records.py`, `ops/collection_console.py`, `ops/models.py`
- `packages/ui/`: `map-controls.css`, `map-shell.css`, `src/ops-action-history.tsx`, `src/ops-collections.tsx`, `src/ops-collection-parts.tsx`, `src/ops-collection-editor.tsx`(창의 모양을 바꿀 때만)

## 수용 기준

- [x] 설명 줄, 제목, 단추를 함께 넣은 상세 머리글이 320, 390, 768, 1440px에서 잘리지 않고 단추가 모두 눌린다.
- [ ] 느린 서버에서 앞의 계산이 준비된 뒤의 창이 2초 이하다.
- [x] 일정을 한꺼번에 켠 직후의 첫 목록이 겹침 계산을 기다리지 않는다. 다 센 답은 처음부터 센 것과 같다.
- [ ] 30초 경계를 실제 기록과 견준 결과를 적는다.
- [x] 일정 하나를 켜거나 끈 직후에도 창의 첫 답이 겹침 계산을 기다리지 않고, 다 채운 답은 처음부터 센 것과 같다.
- [x] 배포 도구를 만들지 정하고 까닭을 적는다. 만들면 도는 확인이 멈춤을 덮어쓰는 경우를 시험한다.

## 검증 명령

```bash
pytest tests/test_overlap_forecast.py tests/ops/test_collection_console_pg.py -m "pg or not pg"
python -B -X utf8 tools/validate_plan.py
```

## evidence

- 구현: [#351](https://github.com/digitie/kor-travel-common/pull/351), 버전 올리기: [#353](https://github.com/digitie/kor-travel-common/pull/353), 후보: [UI 1.14.0](../evidence/releases/ops-console-ui-1.14.0-catalog.md)과 [Python 1.16.0](../evidence/releases/py-1.16.0.md)
- 앱의 채택 시험: [UI 1.14.0 제작 기록](../evidence/releases/ops-console-ui-1.14.0-catalog.md#발행-전-시험)

### 2026-12-30 소비자 UI 재점검

- weather `app/globals.css`의 `@container weather-inspector`에는 제목 높이 제한이 없다. 단추가 첫 줄, 제목이 둘째 줄이다. 실제 CSS를 적용한 Chromium 시험에서 320px과 390px(글자 200%) 모두 긴 제목이 잘리지 않았다. 모바일 시트를 펼쳤을 때의 스크롤 규칙은 그대로 뒀다.
- transport `components/public-ev.css`에는 바탕지도 안내의 위치를 덮어쓰는 규칙이 없다. 유가 전용 `public-fuel-toolbar.css`는 유지했다. Chromium에서 320px·390px의 안내와 내 위치 단추 사이가 8px이고 목록을 펼치면 안내가 숨었다. 실제 앱의 `e2e/public-ev.spec.ts`와 weather의 `e2e/weather-sheet.spec.ts`는 미실행이다. 위 검사는 각 앱 CSS와 화면 일부를 재현한 문서로 실행했다.
- 동작 이력의 시각이 하나이거나 표의 칸 순서가 고정이라고 가정하는 앱 시험은 찾지 못했다. Map의 `ops-parity-screens.spec.ts`와 `ops-pipeline.spec.ts`는 영역과 대상을 확인한다. PinVi `AdminRunEvents.test.tsx`는 실행 이벤트의 순서를 본다.
- weather 특보 발표 시각이 글자 크기를 상속하게 하고, EV 재시도 영역에서 초점 선을 지우던 규칙을 뺐다. PinVi `AiPlaceInfo.tsx`는 동작 줄이기에서도 진행 표시가 느리게 돈다. Chromium에서 시각 글자 12px(200%에서 24px), 키보드 재시도 후 초점 선, 회전 주기 1.6초를 확인했다. `AiPlaceInfo.test.tsx` 21건 통과.
- 소비자 8곳의 프런트엔드 11개 경로에 `tools/ux_lint.py --root <경로> --json`을 실행했다. transport의 외부 차트 폴더를 제외하고 W2 2건, W3 1건, W5 2건, W6 80건이 남았다. W2 두 곳은 라벨이 아니라 Map의 숫자 지역 코드 입력과 PinVi의 통화 코드 입력이다. W3은 유가 마커 원점 대신 카드에 초점 선을 그리는 경우다. W5는 weather와 concierge의 안전영역, W6은 PinVi 69건·Map 7건·concierge 4건이다. 경고를 실패로 바꾸지 않았다.

## rollback

PR을 되돌린다.

## 2026-12-30 후속 근거

[소비 앱 검증](../evidence/releases/common-117-consumers.md)에서 임시 PostgreSQL 18과 모의 Dagster로 목록과 시간표, 미리보기를 대조했다. 운영 서버 성능과 실사용 기록은 이 값으로 판정하지 않는다.

## 2026-12-30 추가 확인 (PR #377)

[편집 후 겹침 계산](T-527-overlap-forecast.md)은 경합을 재현한 30건 중 9건에서 2초를 넘겼다. 가장 오래 걸린 표본의 계산은 경과 2,064ms, 스레드 CPU 992ms였다. 최초 응답과 백그라운드 계산 뒤 화면이 갱신된 시각을 따로 기록했다. 운영 성능으로 환산하지 않는다.
