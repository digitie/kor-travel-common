## UI · tokens · toast 1.19.0 · Python 1.20.0 후보

- Android에서는 Credential Manager로 계정을 선택하고 서버가 Google 서명, 대상 앱, 만료, 일회용 nonce와 검증된 이메일을 확인한다. 기존 웹 OAuth는 유지한다.
- 개발 도구의 minimatch를 11.0.31로 갱신했다(#379).
- Google 로그인과 로그인 유지 선택을 웹과 Android가 함께 사용한다. 기존 화면은 새 경로를 가져올 때까지 그대로 동작한다.
- Python의 선택 기능 `service-login`은 Transport에서 Fuel·EV·Parking Radar 계정을 공유하고 앱별 세션을 분리한다. Forest는 자체 DB를 사용한다. PinVi는 기존 세션을 유지하면서 Google 인증 모듈을 쓴다.
- 각 서비스의 DB와 Google 콜백을 준비한 뒤 API와 게이트웨이, 클라이언트 순으로 연결한다. 기존 설치에 자동으로 경로나 DB를 추가하지 않는다.

## UI · tokens · toast 1.18.2 · Python 1.19.3 후보

- 외부 키 발급 화면의 사용처, 허용 사이트와 폐기 버튼을 맞췄다. 관리자 권한을 잃으면 발급 원문을 버리고 이전 요청의 결과를 다시 표시하지 않는다.
- 여섯 앱의 외부 읽기 인증은 명시한 경로에서만 앱별 헤더와 브라우저 키를 구분한다. [전환 절차](docs/runbooks/api-callers.md)에 내부 인증 우선순위와 Geo 본문 조회 예외를 기록했다.
- 겹침 예상에서 같은 우선순위로 자리를 기다리는 수집은 변경이 영향을 주는 구간만 다시 계산한다. 운영 장비의 처리 시간은 부하에 따라 달라진다.

## Python 1.19.2 후보

- 수집을 재개한 뒤 관리 화면에서 정지된 일정만 계속 보이는 문제와 편집 시 부하 조회 범위를 다룬다. [일정 편집 검증](docs/tasks/T-527-overlap-forecast.md)에서 전체 목록이 준비되는 시간과 편집 결과가 확정되는 시간을 따로 잰다.
- 이미 여덟 앱에서 대조한 1.19.1 후보의 해시를 유지한다. 화면 세 패키지는 1.18.1 그대로이며 이 수정으로 응답 필드나 DB 스키마가 바뀌지 않는다.

## UI · tokens · toast 1.18.1 · Python 1.19.1 후보

[화면 패키지 검증](docs/evidence/releases/ops-console-ui-1.18.1-catalog.md)과 [Python 빌드 기록](docs/evidence/releases/py-1.19.1.md)을 확인한다. 소비자 반영과 운영 검증 뒤에 발행한다.

- 일정 편집 때 반복되는 겹침 계산을 줄였다. [48개 일정 측정 결과](docs/tasks/T-527-overlap-forecast.md)에는 기본 조건과 추가 부하를 구분했다.
- 상세 창을 닫자마자 뒤로 이동할 때 남는 창과 첫 배경 클릭 누락을 고쳤다. 로그인에 실패할 때 계정 유무에 따른 처리 차이를 줄였다.
- 제공자 키 캐시가 30초 안에 다음 값을 읽을 수 있도록 조회 시간 5초를 확보했다. 계속 읽는 프로세스의 DB 조회는 평균 분당 2회에서 2.4회로 늘어난다.
- 중앙 CI 검사에서 분할 조건과 실행 시간 집계를 보강했다. 설치 패키지의 브라우저 시험을 두 작업자로 나눈다.
- Forest의 Python 의존성 위반을 경고에서 실패로 올린다. 앱에서 새 정책 커밋을 채택하는 날부터 적용한다. [승격 근거](docs/tasks/T-502-gate-promotion-enforce-fail.md#승격-기록)
- 관리 메뉴의 별칭과 분기별 설정을 검사한다. [버전 재평가](docs/reviews/adversarial/2026-12-30-version-audit.md) 후 여섯 도구의 권장값과 호환 하한을 고정된 시험값과 대조한다. 권장값 자체는 유지한다.

## UI · tokens · toast 1.18.0 · Python 1.19.0

직전 정식 버전은 화면 1.15.1, Python 1.17.0이다. 중간 후보를 통합해 [네 묶음을 발행했다](docs/evidence/releases/common-118-consumers.md).

- 저장된 첫 실패 시각을 달력으로 표시할 수 없는 경우에도 정체 경보를 전송한다. 첫 실패 시각과 경과 시간은 unknown으로 표시한다.

- [외부 API 키 변경](docs/evidence/external-key-propagation.md)을 2.5초 주기로 확인한다. 정상 DB에서 폐기 반영이 5초를 넘던 문제를 고쳤다. 유휴 상태의 프로세스당 목록 조회 횟수는 약 두 배다.
- 연한 위험 단추를 가리키거나 누르면 테두리로 상태를 알린다. 바탕이 진해져 글자를 읽기 어렵던 문제를 고쳤다.
- 공개 장소 안내의 출처·링크·영업시간을 송신·수신 양쪽에서 같은 규칙으로 검사한다. 사진과 개인 메모는 공개 데이터에 포함하지 않는다.
- 검색 요청의 도구 호출 제한과 출처 반환을 선택할 수 있다. 검색 과정에서 참고한 주소와 답변이 직접 인용한 주소를 구분한다.
- 지도에서 짧은 스와이프가 두 번 처리되는 경우를 막고, 장소를 바꿀 때 원래 버튼으로 초점을 돌려준다. 관리자 입력과 실패 내역 재조회를 공용으로 제공한다.
- 각 패키지의 내장 검사는 자체 식별자와 peer만 검사한다. 전체 의존성과 소스 사용 검사는 계속 고정한 Common 커밋의 CI에서 수행한다.
- 배포 전 검증과 변경 경로 수집, 테스트 분할과 설치 재사용에 공통 도구를 쓴다. 적용 범위는 [T-536](docs/tasks/T-536-shared-contracts.md)에 기록한다.

### 1.18.0 이관

[앱별 검사 명령과 이관 순서](docs/standards/frontend-libraries.md)를 따른다. 세 패키지 중 해당 앱이 쓰는 패키지의 버전과 잠금 파일을 함께 갱신한다. 정책 검사기는 카탈로그 병합 커밋에 고정한다.

## UI · tokens · toast 1.16.0

1.15.1에서 미룬 것과, 1.15.1을 앱에 넣으며 찾은 것을 모은다([T-535](docs/tasks/T-535-next-ui.md)). 아직 발행하지 않은 후보다([제작 기록](docs/evidence/releases/ops-console-ui-1.16.0-catalog.md)). Python은 1.17.0 그대로다. 보통 글자 크기에서 입력 부품의 높이는 달라지지 않는다.

- **글자만 크게 키워도 입력 부품과 배지의 글자가 잘리지 않는다.** `NativeSelect`, `Select`, `Input`, `Button`, 탭, `FilterCombobox`의 칩, `Badge`, 지도 필터의 높이가 글자와 함께 늘어난다. 앱이 `className`으로 높이를 정한 부품은 앱이 정한 높이를 따른다.
- **로그 목록의 칸이 글자를 키워도 겹치지 않는다.** 넓은 화면에서는 시각, 수준, 요청 번호 칸이 글자를 따라 넓어지고, 휴대폰에서는 한 줄에 들어가지 않는 요청 번호가 다음 줄로 내려간다.
- **바탕지도 단추가 글자를 키운 좁은 화면에서도 지도 안에 있다.** 자리가 모자라면 지도 이름의 뒤를 줄인다. 단추가 넓어져도 지도 요약이 덮지 않는다.
- 상세를 연 관리 지도에서 요약은 40%까지만 차지하고 그 안에서 스크롤한다. 긴 요약이 상세를 한 줄로 밀지 않는다. 스크롤할 수 있을 때만 Tab으로 요약에 들어갈 수 있다.
- **낮은 화면의 상세에서 이름과 닫기가 위에 남는다.** 높이 20rem 이하의 좁은 화면에서 본문을 내려도 닫을 수 있다. 접은 이름은 세 줄까지, 펼친 이름은 화면 높이의 40%까지 보이고 넘으면 이름 안에서 스크롤한다. 같은 일을 하려고 앱에 둔 규칙은 지운다.
- **Safari에서도 스크롤되는 이름과 상세 본문에 Tab으로 간다.** 넘칠 때만 갈 수 있고, 넘치지 않으면 Tab 순서는 전과 같다. 이때 본문은 "상세 내용"이라는 이름을 갖는다.
- 스크롤한 이름은 맨 위를 잡아 내려도 스크롤된다. 전에는 시트가 먼저 움직였다.
- 로그 화면의 빈 칸에서 오류 문구, 요청 번호, "다시 조회"가 모두 가운데에 놓인다.
- **요청 번호를 복사해도 화면 읽기 프로그램이 오류 전체를 다시 읽지 않게 한다.** 복사 결과를 알리는 자리(`role="status"`)를 오류 안내 밖에 둔다. 오류 안내 안에서 이 자리를 찾는 시험은 화면 전체에서 찾게 고친다.
- 동작 이력에서 확인을 제출한 뒤 칸의 폭이 바뀌면 같은 행의 보이는 단추로 초점이 이동한다. 다른 패널이나 동작 ID가 같은 다른 요청자의 행에 진행 표시와 결과가 섞이지 않는다.

## UI · tokens · toast 1.15.1

아래 1.15.0을 고친 버전이다([T-534](docs/tasks/T-534-next-ui-py.md#1151)). Python은 1.17.0 그대로다. 2026-12-26에 [발행](docs/evidence/releases/ops-console-ui-1.15.1-catalog.md#발행)했다. 여덟 앱 모두 이 버전을 채택했다.

- **글자를 적은 닫기가 좁은 머리글에서 X만 남는다.** 1.15.0에서는 글자를 크게 키운 휴대폰에서 이름이 좁게 밀려 본문이 가려질 수 있었다. 화면이 아니라 머리글의 폭을 보고 바꾼다. 화면 읽기 이름 "닫기"와 누르는 자리 44px은 그대로다. `labeled`와 `labeledClose` 모두 같다.
- **글자를 키운 좁은 화면에서도 상세의 본문이 남는다.** 글자를 크게 키운 휴대폰에서 `MapShell`의 접힌 상세는 이름을 세 줄까지만 보인다. 펼치면 다 보이고, 이름이 시트의 절반을 넘으면 이름만 따로 스크롤한다. 스크롤한 이름은 맨 위로 돌아온 뒤에 시트를 민다. 넓은 화면의 옆 패널은 전과 같다. 보통 글자 크기에서는 앱이 머리글에 여백을 더 둔 320px 화면에만 적용된다(여백을 뺀 머리글의 폭이 11.85rem 이하).
- **로그 화면이 로그나 요청 기록을 읽지 못하면 요청 번호를 함께 보인다.** 앱의 함수가 던진 오류에서 번호만 꺼내고 서버의 원문은 전처럼 숨긴다. 앱에서 고칠 것은 없다.

## UI · tokens · toast 1.15.0 · Python 1.17.0

1.14.0과 1.16.0을 앱에 넣으며 찾은 것을 모은다([T-534](docs/tasks/T-534-next-ui-py.md)). UI·tokens·toast 1.15.0은 발행하지 않고 1.15.1로 낸다. Python 1.17.0은 아직 발행하지 않은 후보다([UI](docs/evidence/releases/ops-console-ui-1.15.0-catalog.md), [Python](docs/evidence/releases/py-1.17.0.md)).

- **좁은 칸의 동작 이력에서 옆으로 밀지 않고 결과를 확인 처리한다.** 표가 놓인 칸이 30rem보다 좁으면 "결과 확인 처리" 단추를 동작 이름과 시각 아래에 44px로 놓는다. DOM에는 이 단추가 줄마다 두 번 있고 하나는 늘 `display: none`이다. CSS를 읽지 않는 시험(jsdom)에서 이 단추를 하나만 있다고 보면 고친다.
- **상세 시트의 머리글에 있는 단추가 손가락이 조금 흔들려도 눌린다.** 전에는 세로로 8px만 움직여도 끌기로 보아 닫기를 놓쳤다. `DetailSheet`와 `useSheetSwipe` 모두 단추에서는 15px부터 끌기로 본다. 이 문제로 닫기를 머리글 밖에 두거나 `ignore`를 준 앱은 되돌려도 된다.
- **상세의 닫기에 글자를 함께 적을 수 있다.** `DetailSheetClose`의 `labeled`와 `MapDetailOverlay`의 `labeledClose`가 X 옆에 "닫기"를 적은 같은 모양의 단추를 그린다. 넘기지 않으면 전과 같다. 앱이 따로 그린 글자 단추와 그 CSS는 지운다.
- `DetailSheet`의 `finalFocus`가 함수도 받는다. 주소로 바로 연 상세처럼 연 요소가 없을 때 닫는 순간에 돌아갈 곳을 고른다.
- **오류 안내마다 요청 번호를 단추로 복사한다.** 설정, 로그아웃, 운영 목록, 표, 정체 판정, Dagster 화면, 백업 이력이 `withRequestId`로 붙인 번호를 나눠 그린다. 번호를 붙여 넘기던 앱은 고칠 것이 없다. 문구 끝의 "(요청 번호 …)"를 찾는 시험만 고친다.
- **복원 창과 연결 검사가 앱의 오류 문구를 보인다.** 복원을 거절당하면 `RestoreRejectedError`에 넘긴 문구가 코드 아래에 보인다. 서버의 원문을 그대로 넘기던 앱은 화면에 보일 글로 바꾼다. 계획 조회(`loadPlan`)와 연결 검사(`run`)는 `withRequestId`로 번호를 붙인 문구만 보이고, 번호가 없는 오류는 전처럼 원문을 감춘다.
- 호출 화면, `LogExplorer`, 요청 타임라인과 로그아웃은 앱의 함수가 던진 오류에서 요청 번호만 꺼내 보인다. 오류의 `requestId`나 `withRequestId`로 붙인 번호를 읽는다. `RequestTimeline`은 `error`로 문구를 받는다. 주소 갱신과 계정 화면은 응답에서 번호를 직접 읽는다.
- **지도 요약이 바탕지도 고르기 단추를 덮지 않는다.** `MapStage`에 `BasemapPicker`가 있으면 넓은 화면에서는 요약의 오른쪽을 비우고, 640px 이하에서는 요약을 단추 아래에 둔다. 같은 일을 하려고 `.kt-map-stage-summary`에 따로 둔 앱의 규칙은 지운다. 그대로 두면 여백이 두 번 들어간다. 지도를 못 그릴 때 단추를 `display: none`으로 숨기는 앱은 그 규칙을 남기고, 요약의 여백(`margin-inline-end`, `margin-block-start`)도 함께 0으로 돌린다.
- **눕힌 휴대폰에서 지도 출처와 "내 위치로" 단추가 노치와 손잡이 자리를 비운다.** 전에는 축척을 켠 `MapShell`에서만 비웠다.
- **지도 출처, 종류 칩, `StatStrip` 링크가 터치 화면에서 44px로 눌린다.** 관리 지도는 `map-engine.css`를 불러오면 된다. 터치 화면에서 펼친 출처의 글과 단추 사이가 10px 벌어지고, 넓은 터치 화면에서는 두 줄이 된 칩의 줄 사이가 2px, "내 위치로" 단추가 4px 움직인다.
- `DatasetFreshness`가 `dimensionsAfterState`를 받는다. 넘긴 key의 차원 열은 "상태" 뒤에 놓여, 숫자 차원이 많은 표에서도 휴대폰에서 상태가 먼저 보인다. 넘기지 않으면 전과 같다.
- 로그 화면(`ops-log-console.css`)의 글자가 12px보다 작아지지 않는다.
- `AddressRefreshPanel`과 `OpeningHoursEditor`의 본문 글자가 정한 크기(15px)로 나온다. 전에는 크기가 지워져 바깥 글자 크기(대개 16px)를 따랐다.
- **수집 화면의 OpenAPI에 빠진 상태 코드를 더했다.** `/collections`의 다섯 경로에 503(DB나 Dagster가 답하지 않음)을, 주기 미리보기에 409를 적는다. 서버의 답은 전과 같다. OpenAPI 사본과 TypeScript 타입을 저장소에 둔 앱은 둘을 다시 만든다.

## 앱의 검사 단계 (2026-12-26)

패키지는 바뀌지 않았다. forest의 의존성 검사를 `report`에서 `warn`으로 올렸다. 앱이 common 커밋을 올릴 때부터 쓰인다. 채택 검사의 로그에 지금 단계가 `mode=`로 나온다([절차](docs/runbooks/gate-promotion.md)).

## UI · tokens · toast 1.14.0 · Python 1.16.0

1.13.1과 1.15.0을 앱에 넣으며 찾은 것을 모았다([T-533](docs/tasks/T-533-next-ui-py.md)). 화면과 Python을 한 번에 올린다. 한쪽만 올리면 주기 바꾸기 창과 수집 목록이 계산 중인 답을 바르게 보이지 않는다. 앱의 채택 PR에서 시험하고 발행한다(제작 기록: [UI](docs/evidence/releases/ops-console-ui-1.14.0-catalog.md), [Python](docs/evidence/releases/py-1.16.0.md)).

- **수집 목록이 겹침 계산을 기다리지 않는다.** 일정을 켜거나 바꾼 직후에도 바로 보이고, 아직 세고 있는 칸은 "계산 중"으로 적는다. 화면은 다 셀 때까지 5초마다 다시 읽는다. 최근 실제로 함께 돈 수도 같다. 응답에 `overlap_pending`과 `recent_together_pending`이 새로 생겼다. **OpenAPI 사본과 TypeScript 타입을 저장소에 둔 앱은 둘을 다시 만든다.** 목록의 겹침을 확인하는 시험은 두 값이 거짓이 될 때까지 다시 읽는다. 다 센 답은 전과 같다.
- **주기 바꾸기 창이 겹침 계산을 기다리지 않는다.** 저장을 막는 이유와 시각을 먼저 답하고, 겹침은 다 세면 채운다. 응답의 `overlap`이 `done`, `pending`, `failed` 가운데 하나다. 공용 화면은 스스로 다시 묻는다. 창의 API를 직접 부르는 앱과 시험은 `pending`이 아닐 때까지 다시 묻는다. **UI와 Python을 함께 올린다.** 옛 UI는 `overlap`을 읽지 않아 아직 세지 않은 겹침이 "없음"으로 보이고, 옛 Python은 새 창이 보내는 `window`를 422로 거절한다. 상세에는 `recommended_pending`이, 수집 변경 이력에는 `overlap`이 새로 생겼다.
- **새 실행 기록은 다음 날부터 겹침에 든다.** 전에는 한 시간마다 다시 셌다. 화면을 쓰는 앱은 밤에 미리 센다. 다시 센 까닭과 걸린 시간을 경고로 남긴다([설계](docs/architecture/overlap-forecast.md#새-기록은-언제-겹침에-드나)).
- 겹침 계산이 쥐는 메모리를 줄였다. DB가 5초 안에 답하지 않으면 수집 목록과 창은 503 `DATABASE_TIMEOUT`으로 답한다.
- `policy.toml`의 `[adoption]`에 `token-file`을 적을 수 있다.
- `policy.toml`에 `[[deployed]]`를 적으면 운영에 배포한 migration 파일이 바뀌거나 지워진 PR을 막는다. 배포한 뒤 `tools/deployed_migrations.py record`로 해시를 적는다([절차](docs/runbooks/repo-tooling.md#9-배포한-migration--toolsdeployed_migrationspy)).
- `ux_lint`가 경고 W1~W6을 `warnings`에 따로 적는다. 12px 미만 글자, 라벨의 대문자와 벌린 자간, 대신할 표시가 없는 `outline: none`, 멈추는 스피너, `viewport-fit=cover` 없이 쓰는 안전영역, 진행 중에 native `disabled`로 막는 단추다([ux-guide](docs/standards/ux-guide.md) §4). 실패로 세지 않는다.
- `ux_lint --external-dirs`와 `policy.toml`의 `[adoption]` `external`로 받아 온 외부 코드 폴더를 선언하면 그 위반을 따로 센다.
- 매니페스트의 `openapi.exceptions`는 빈 배열로 둔다. 예외는 common의 레지스트리에만 적는다. 앱이 고칠 것은 없다.
- **동작 이력에서 결과가 먼저 보인다.** `ActionHistory`의 열이 결과, 동작, 시각 순서가 됐다. 표가 놓인 칸이 30rem보다 좁으면 시각 열을 없애고 동작 이름 아래에 적는다. DOM에는 시각이 줄마다 두 번 있고 하나는 늘 `display: none`이다. 열 번호나 시각의 글자로 칸을 찾는 앱 시험은 고쳐야 한다.
- **화면을 내린 채 창을 열어도 메뉴와 상단 바가 사라지지 않는다.** `html`에 `overflow-x: clip`을 둔 앱에서 창이 뜨면 sticky인 메뉴가 내린 만큼 밀려났다. `@kor-travel/tokens/radix.css`가 창이 떠 있는 동안만 그 값을 푼다. 앱에서 고칠 것은 없다.
- **처리 중인 단추를 공용으로 막는다.** `AlertDialogAction`, `SelectTrigger`, `NativeSelect`, `Switch`, `Checkbox`도 `loading`을 받는다. 공용 부품이 아닌 단추와 폼은 `@kor-travel/ui/pending`의 `pendingProps`와 `pendingFormProps`를 쓴다. `useSingleRun`은 화면이 바뀌기 전의 두 번째 실행까지 막는다. `Button asChild loading`이 자식의 `onClick`을 실행하던 것을 고쳤다.
- **오류에 요청 번호를 붙인다.** `@kor-travel/ui/request-id`가 응답에서 번호를 꺼내고 `request-id-note`가 복사 단추와 함께 그린다. `InlineError`의 `requestIdLabel`은 없앴다. `errorFactsFromBody`는 본문의 `request_id`도 읽는다.
- **화면의 "요청 ID"가 모두 "요청 번호"가 됐다.** 오류 안내에서 복사한 번호를 로그 화면에서 같은 이름으로 찾는다. 앱 시험에서 "요청 ID"를 찾는 곳을 고친다. API의 `request_id`와 `X-Request-ID`는 그대로다. 동작 결과를 확인하는 자리의 값은 요청 번호가 아니라서 "동작 ID"로 바로잡았다.
- **`AdminShell`이 탭 제목을 "영역 - 페이지"로 맞춘다.** 앱의 metadata보다 우선한다. 앱이 직접 정하려면 `documentTitle={false}`를 준다. 앱에서 `document.title`을 맞추던 코드는 지운다.
- **겹친 창이 뜨는 순간 누른 Esc가 아래 창을 닫지 않는다.** 쓰던 내용이 사라질 수 있었다.
- **움직임 줄이기를 켜도 도는 표시가 멈추지 않는다.** tokens의 `base.css`가 `.animate-spin`을 느리게 돌린다. 이 파일을 쓰지 않는 앱은 자기 규칙에 같은 예외를 둔다.
- **`@kor-travel/ui/empty`를 지웠다.** `Empty`와 `EmptyHeader` 같은 조각 대신 `@kor-travel/ui/empty-filter`의 `EmptyState`에 `title`, `description`, `action`을 준다. `VirtualTable`의 빈 상태도 같은 모양이라 설명이 12px이 되고 위아래 여백이 줄었다. `data-slot`은 `empty`에서 `empty-state`로 바뀌었다.
- **화면이 준비되기 전에 고른 값도 지워지지 않는다.** `NativeSelect`, 처음부터 글이 든 `Textarea`, `Input`의 체크박스와 라디오, 실행·로그·바탕지도의 고르는 칸이 대상이다. 앱이 직접 그린 `<select>`와 체크박스에는 `useTypedBeforeReady`를 붙인다. 여러 칸을 한 상태에 모아 두면 `setForm(form => …)`처럼 앞 상태에서 만들어야 모두 남는다.
- 개발 모드(StrictMode)에서도 화면이 준비되기 전에 적은 검색어를 검색한다(`useImeSearch`). 운영 빌드는 그대로다.
- 시트를 빠르게 두 번 밀 때 자리가 튀지 않는다.
- 창과 안내의 제목과 설명이 한국어 낱말 중간에서 줄을 바꾸지 않는다.
- **메뉴를 펼친 1024px 화면에서도 계정의 "관리" 단추가 보인다.** 계정 목록이 창의 폭 대신 놓인 칸의 폭으로 표와 카드 모양을 고른다.
- 터치 화면에서 로그의 필터 초기화와 관리 지도의 종류 단추가 가로세로 44px 이상으로 눌린다. 공개 지도 틀(`MapShell`)의 종류 칩과 지도 출처 단추는 1024px보다 좁은 화면에서 44px이다. 그보다 넓으면 두 줄이 된 칩의 윗줄은 높이가 42px, 출처 단추는 30px이다. `StatStrip`의 링크는 높이만 44px이고 폭은 글자만큼이다. 관리 지도의 출처 단추는 24px 그대로다.
- **지도 상세의 머리글이 잘리지 않는다.** `MapDetailOverlay`의 `header`가 내용만큼 커진다. 앱 CSS에서 제목의 높이를 따로 제한했으면 지운다.
- **공개 지도의 시트가 바탕지도 중단 안내를 가리지 않는다.** `MapShell`에서 안내를 시트와 지도 출처 위로 올렸다. 시트를 끝까지 펼치거나 낮은 휴대폰에서 상세를 열면 숨긴다. 앱에서 안내의 자리를 정했으면 지운다.
- **마커 색 번호 `P-01`~`P-16`의 정본이 생겼다.** PinVi의 색과 그 위의 글자색이고, 값은 tokens의 `--kt-marker-*`, 화면이 읽는 곳은 `@kor-travel/ui/map-markers`의 `MARKER_PALETTE`다. 저장한 색 번호는 바뀌지 않는다. Map, forest, transport는 마커의 색이 달라지므로 시안을 확인받은 뒤에 채택한다([T-505](docs/tasks/T-505-shared-library-marker-palette-request.md)).
- 선 그래프의 축 글자가 10px에서 12px이 됐다. 오른쪽 끝 눈금이 잘리지 않고, 수집 상세의 실행 시각은 날짜와 시각을 두 줄로 적는다.
- 지도의 축척 글자(10px)와 지도 화면 틀의 출처 글자(11px)도 12px이 됐다. 축척은 `map-engine.css`가 정한다. 앱에서 그 크기를 정했으면 지운다.
- `MapShell`에 축척을 켜면 축척, 지도 출처, 내 위치 단추가 겹치지 않게 놓인다. 홈 표시줄이 있는 휴대폰을 눕혀도 바탕지도 중단 안내가 축척을 가리지 않는다. 축척을 끈 지도는 그대로다.
- 주기 바꾸기 창이 답을 기다리는 동안 탭을 숨겼다 다시 보아도 요청이 겹치지 않는다. 앞 요청이 끝나고 0.3초를 쉰 뒤에만 다시 묻는다.
- 작업마다 최근 실행을 읽다가 중간에 실패해도 읽은 것은 남기고 나머지만 다시 읽는다. `console.warm()`은 실패하면 잠시 쉬고 몇 번 더 읽는다.
- 수집 목록, 하루 시간표, 상세를 다시 읽다가 실패해도 보이던 내용을 지우지 않는다. 앞에서 읽은 내용이라고 알리고 계속 다시 읽는다.
- **고속도로 돌발의 마커 색이 `P-13`에서 `P-01`(빨강)로 바뀐다.** `kortravelcommon.feature.markers`의 `HIGHWAY_INCIDENT`다. Feature ID와 아이콘은 그대로다. 앱 시험이나 화면에 옛 색 번호를 따로 적어 두었으면 함께 고친다.
- 동시 실행 제한이 바뀌면 다시 셀 때까지 옛 제한으로 센 겹침을 보이지 않는다.
- 1초가 넘게 걸린 수집 화면 응답의 단계별 시간을 경고로 남긴다.

## 버전 기준과 OpenAPI 예외 (2026-12-25)

패키지는 바뀌지 않았다. 앱은 지금 고정한 커밋을 그대로 써도 된다.

- `versions.json`의 예외 3건(map의 `@playwright/test`와 `starlette`, transport의 `typescript`)을 지웠다. 앱이 이미 기준 안의 버전을 쓴다.
- OpenAPI 예외 47건을 앱의 코드와 대조해 17건을 지우고 30건을 남겼다. 등록되지 않은 차이 14건을 더했다([대조 결과](docs/reports/2026-12-25-openapi-exceptions-and-gates.md)).
- `check_versions`가 해시 잠금 파일과, 앱의 정책 파일이 적은 constraints를 잠금으로 인정하고, `.nvmrc`의 정확한 버전과 `gate`의 `skippable`을 읽는다.
- `ux_lint`가 앱의 확인 창에서 받은 `confirm`, 설명 글의 낱말 `transition`, radius 토큰에서 px를 뺀 값을 위반으로 세지 않는다.

## UI · tokens · toast 1.13.1

아래 1.13.0을 고친 버전이다. Python은 1.15.0 그대로다. 앱에서 고칠 것은 없다. 앱의 채택 PR에서 시험하고 발행한다([제작 기록](docs/evidence/releases/ops-console-ui-1.13.1-catalog.md)).

- 시트를 미는 도중 내용이 바뀌거나 화면을 돌리면, 손을 뗀 뒤에도 뒤로 가기와 Escape로 닫히지 않던 것을 고쳤다. 시트가 밀린 자리에 멈추던 것도 함께 고쳤다.
- 아주 낮은 화면(폭 600px 미만, 높이 320px 이하)에서 지도 출처가 목록에서 떨어져 뜨던 것을 고쳤다.

## UI · tokens · toast 1.13.0 · Python 1.15.0

1.12.1과 1.14.1을 앱에 넣으며 찾은 것을 모았다([T-532](docs/tasks/T-532-ui-1-13-py-1-15.md)). UI·tokens·toast 1.13.0은 발행하지 않고 1.13.1로 낸다. Python 1.15.0은 발행한다([제작 기록](docs/evidence/releases/ops-console-ui-1.13.0-catalog.md)).

- **수집 목록과 하루 시간표가 Dagster를 덜 읽는다.** 작업마다 최근 실행을 묻는 조회는 처음 한 번만 하고, 그 뒤에는 바뀐 실행만 읽어 더한다. 보이는 값은 같다. API가 뜰 때 `console.warm()`을 부르면 첫 화면도 기다리지 않는다([절차](docs/runbooks/dagster-adoption.md#5-api를-붙인다)). 1초가 넘게 걸린 응답은 단계별 시간을 로그에 남긴다.
- **주기 바꾸기 창이 뒤에서 하는 계산을 기다리지 않는다.** 겹침을 새로 세는 동안에도 앞의 답이 있으면 바로 답하고, 처음 세는 동안에는 따로 또 세지 않고 그 답을 쓴다. 하루의 첫 창은 그날의 계산을 기다린다. 답과 문구는 같다.
- **주기 바꾸기 창의 겹침 계산이 더 빨라졌다.** 다른 수집의 시작을 바꾸지 않는 회차는 다시 계산하지 않는다. 하루의 첫 창과 일정을 바꾼 직후의 첫 창은 한 주를 처음 계산하느라 빨라지지 않고 조금 늦을 수 있다. 답은 처음부터 계산한 것과 같다([설계](docs/architecture/overlap-forecast.md#달라지는-동안만-계산하기)).
- **결과를 적지 못하고 끊긴 동작에도 누가 했는지 남는다.** `ActionAccess.actor_name`을 요청을 받을 때 저장한다. 이때 `ops_action`의 `effect` 열도 적으므로, INSERT 권한을 열마다 준 앱은 `effect`를 더한다. 동작 이력은 처리할 시간이 지난 동작을 "처리 중"이 아니라 결과를 모르는 동작으로 보인다. `GET /actions`에 `actor_name`이 새로 생겼다. 목록을 직접 만드는 앱은 `ops.action_handler.action_record_model(record)`을 쓴다. DB 변경은 없다.
- 수집 목록이 다음 실행을 모르는 까닭을 나눈다(`next_run_missing`). Dagster에 없는 일정은 `not_registered`, 지금 읽지 못한 때는 `unread`다.
- **로그의 DB 오류 문장에서 값을 가린다.** SQLAlchemy의 `[parameters: …]`와 PostgreSQL의 `Key (열)=(값)`, `Failing row contains (…)`이 대상이다. 열과 제약의 이름은 남는다. 값이 문장에 섞여 다른 실패로 나뉘던 DB 오류는 하나로 묶일 수 있다.
- cron 설명이 날마다 도는 식을 어떻게 적어도 "매일"로 보이고, 2월 29일만 도는 식은 "윤년의 2월 29일"로 보인다.
- 비동기 앱이 주소 갱신의 대상 수를 `DatabaseAddressSource.targets_async(engine)`으로 바로 읽는다.
- **외부 작업을 기다리며 멈춘 실행(`SUSPENDED`)을 끝나지 않은 실행으로 센다.** 중복 실행 확인, 취소, 재실행 확인에 들어간다. 운영 계약의 `RunStatus`에 값이 하나 늘었다. 받아 온 상태를 가르는 새 상수는 `dagster_diagnostics.UNFINISHED_RUN_STATUSES`다. `ACTIVE_RUN_STATUSES`에는 이 값이 없으므로 조회 조건에 그대로 쓴다. 이 상태가 없는 Dagster(1.13.24)는 조건에 이 값이 있으면 조회 전체를 거절한다.
- **아래에서 올라온 시트를 손가락으로 밀어 펼치고 닫는다.** 새 훅 `useSheetSwipe`(`@kor-travel/ui/sheet-swipe`)를 쓴다([사용법](packages/ui/README.md#시트를-손가락으로-밀기)). 같은 일을 하는 단추는 앱이 둔다. 채택할 때 아이폰에서 한 번 확인한다.
- **공개 지도 화면의 틀을 더했다.** `@kor-travel/ui/map-shell`과 `map-shell.css`에 검색, 칩, 목록 시트, 옆 패널, 목록 줄, 정보 표, 표식과 묶음의 모양이 있다([사용법](packages/ui/README.md#공개-지도-화면의-틀)). 색은 앱이 변수로 정한다.
- **공개 화면이 함께 쓰는 훅과 함수를 더했다**([사용법](packages/ui/README.md#지도에-함께-쓰는-작은-함수)). 화면과 문구 없이 결과만 준다.
  - `useClusterZoom`(`cluster-zoom`): 묶음을 확대한 뒤 보이는 지점과 묶음의 수를 읽어 준다.
  - `useChartColors`(`chart-colors`), `useChartTimeKeys`(`chart-time-selector`), `useMediaQuery`(`use-media-query`).
  - `requestUserPosition`(`user-position`), `directionsLinks`·`mapSearchLinks`·`kakaoPlaceLink`(`map-directions`), `shareText`·`copyText`(`share-text`).
- `Popover`에 `backDismiss`를 주면 뒤로 가기로 맨 위의 풍선만 닫는다. 주지 않으면 전과 같다. 열린 채 켜고 끌 수 있다.
- **`Popover`를 닫으면 초점이 연 자리로 돌아간다.** 트리거 없이 열거나 빈 자리를 눌러 닫아도 같다. 다른 입력 칸을 눌렀으면 그 칸에 머문다. `Popover` 안에서 연 상세나 창을 닫으면 그 `Popover`를 연 단추로 돌아간다. `PopoverContent`에 `id`를 주어도 같다.
- `useDialogFocusReturn`에 `trigger` 옵션을 더했다. 누른 단추가 초점을 받지 않는 브라우저에서도 그 단추로 돌아간다.
- 화면이 다음 실행을 모를 때 "등록되지 않음"이나 "읽지 못함"을 보인다. 서버가 `next_run_missing`을 줄 때만이다.
- 동작 기록의 요청자를 `actor_name`으로 보인다. 없으면 전처럼 `actor`를 보인다.
- 실행 상태 `SUSPENDED`를 "외부 작업 대기"로 보이고, 막힌 이유 `POLICY_DISABLED`와 `TARGETED_POLICY_DISABLED`의 문구를 더했다.
- 운영 개요의 링크, `OpsRefLink`, `OpsLink`가 768px보다 좁은 화면에서는 마우스로도 44px다.
- **앱의 API 프로세스 안에서 도는 수집도 수집 목록과 상세, 시간표에 보인다.** `LoopCollection`으로 적고 `CollectionConsole(loops=…)`에 상태를 읽는 함수를 준다([채택](docs/runbooks/dagster-adoption.md#앱의-프로세스-안에서-도는-수집)). 목록에는 간격, 다음 실행, 최근 실행의 결과와 까닭을, 상세에는 오늘 쓴 호출, 앱이 정한 하루 상한, 최근 실행 30개를 보인다. 시간표에는 하루를 잇는 한 줄로 그리고 겹침에는 세지 않는다. 화면에서 바꾸지는 못한다. 끝을 적지 못한 지난 실행은 "중단됨"으로 보인다. 수집 응답에 `loop`, `loop_runs`, `loops`가 늘어난다. OpenAPI를 커밋한 앱은 다시 만든다.
- **화면이 준비되기 전에 적은 글자가 지워지지 않는다.** `Input`, `Textarea`, 지도 검색, 실행 검색, 로그 검색이 대상이다. 앱이 직접 그린 입력 칸에는 새 훅 `useTypedBeforeReady(ref, value, onChange)`(`@kor-travel/ui/typed-before-ready`)를 쓴다. 비밀번호 칸은 값을 옮기지 않는다.
- 비밀번호와 키를 받는 폼을 `method="post"`로 바꿨다.
- 폭 480px 미만에서 "바탕지도 중단" 안내가 지도를 덜 가리게 높이를 줄인다. 글자를 200%로 키워도 닫기 단추가 잘리지 않고, 초점 테두리도 잘리지 않는다.
- 좁은 터치 화면에서 상단 바의 오른쪽 끝에 도움말이나 복사 단추가 오면 페이지가 가로로 2px 넘치던 것을 고쳤다.
- 작업 목록과 작업 상세의 "범위" 칩, 데이터셋 상세의 범위 값이 띄어쓰기 없이 길어도 칸 안에서 줄을 바꾼다.
- 320px에 글자 200%일 때 터치 화면의 수집 카드에서 이름이 잘릴 수 있던 것을 고쳤다.
- `StatStrip`이 칸 사이의 선을 칸의 `::before`로 그린다. 앱이 칸의 `padding-left`를 지워도 글이 잘리지 않는다. 앱이 칸에 넣은 `border-left`는 지운다. 남기면 선이 두 겹이 된다. 열 수를 정하지 않은 곳은 열이 하나 늘어나는 폭이 약 15px 앞당겨진다.
- `tools/check_action_scope.py`는 동작 기록을 SQL로 직접 읽으면서 계정 조건을 빠뜨린 곳을 찾는다.
- `tools/consumer_adoption.py`에 `--token-file`을 더했다. 앱이 색 정의 파일로 따로 선언한 파일에만 새 색을 적을 수 있다. 선언하지 않은 앱의 결과는 전과 같다([쓰는 법](docs/tasks/T-513-consumer-followups.md#검사-재현)).

### standards

- [backend-stack](docs/standards/backend-stack.md)을 [ADR-020](docs/adr/020-python-ui-scope-after-resurvey.md)과 1.x 패키지에 맞춰 다시 썼다. 철회한 규칙은 번호만 남긴다. 의존성을 잠그는 방법은 `uv.lock`과, 전이 의존성까지 적은 constraints·requirements 파일을 모두 받는다.
- [frontend-stack](docs/standards/frontend-stack.md)과 [packages](docs/architecture/packages.md)를 지금 앱의 구성과 1.x 패키지에 맞춰 다시 썼다. ESLint 조각은 만들지 않기로 하고 빈 `templates/eslint`를 지웠다.
- [ci-deploy](docs/standards/ci-deploy.md)와 [openapi](docs/standards/openapi.md)에서 만들지 않기로 한 공용 workflow를 지웠다.
- [ui-contract](docs/standards/ui-contract.md), [ux-guide](docs/standards/ux-guide.md), [responsive-web](docs/standards/responsive-web.md), [openapi](docs/standards/openapi.md), [ci-deploy](docs/standards/ci-deploy.md), [map-controls](docs/standards/map-controls.md)를 지금 코드에 맞췄다. 초안 표시와 앱별 옛 상태를 지웠고, 뺀 규칙의 번호는 다시 쓰지 않는다. 새 규칙은 없다.

**Breaking:** 공용 상태 이름 "결과 확인 필요"를 "결과 미확정"으로 바꾼다. 이 글을 찾는 앱의 시험을 고친다. 확정 단추의 이름 "결과 확인 처리"는 그대로다.

**되돌리기:** 앱의 채택 PR을 되돌리거나 직전 이미지로 바꾼다. DB를 되돌릴 일은 없다.

## UI · tokens · toast 1.12.1 · Python 1.14.1

1.12.0과 1.14.0 후보를 앱에 넣어 보며 찾은 것을 정식 릴리스 전에 고쳤다([T-531](docs/tasks/T-531-ui-1-12-py-1-14.md)). 앱 여덟 개의 채택 PR에서 시험하고 발행한다([제작 기록](docs/evidence/releases/ops-console-ui-1.12.1-catalog.md)). 1.12.0에서 더 바뀌는 API, DB, 환경변수, 의존성은 없다.

- **주기 바꾸기 창의 겹침 계산이 빨라졌다.** 주기를 바꿔서 달라지는 동안만 다시 계산한다. 전체를 다시 계산한 것과 답이 똑같고 문구도 그대로다([설계](docs/architecture/overlap-forecast.md#걸리는-시간)).
- 수집 목록은 실행 기록이 몇 개 늘어난 것만으로는 겹침을 다시 계산하지 않는다. 주기나 켜짐이 바뀌거나 날이 바뀌면 바로, 기록만 바뀌면 한 시간에 한 번 계산한다.
- 주기를 바꿔 겹침을 다시 확인하는 동안 "다시 확인하고 있습니다…"가 보인다. 전에는 앞 결과가 흐려지기만 했다. 0.4초 안에 끝나면 나오지 않는다.
- 겹침을 계산하는 동안 다른 요청에 자주 차례를 넘긴다.
- **손가락으로 누르는 화면(`pointer: coarse`)에서는 폭과 상관없이 44px이다.** `Button`, `Input`, `NativeSelect`, `SelectTrigger`, 탭, 표의 정렬 단추와 링크가 커진다. 체크박스, 스위치, 복사와 도움말 단추는 모양은 그대로 두고 누르는 자리만 넓힌다. 표의 줄이 12~24px쯤 높아지고, 한 칸에 단추가 쌓인 실패 목록은 더 높아진다. 마우스를 쓰는 화면은 768px 이상에서 그대로다. 그보다 좁으면 비밀번호 입력 칸, 설정 화면의 "다시 확인", 오류 정보와 상세를 펼치는 단추가 44px이다. 앱이 크기를 넘기는 방법은 [반응형 표준](docs/standards/responsive-web.md)의 RW-4에 있다.
- 여러 값을 고르는 필터(`MultiFilterCombobox`)의 칩이 터치 화면에서 36px이고 간격이 8px이다. 칩이 여러 줄이어도 ×가 옆이나 아래 칩을 지우지 않는다.
- **첫 비밀번호 화면이 로그인 화면과 같은 바탕을 쓸 수 있다.** `AdminFirstPasswordPage`가 `surfaceClassName`을 받는다. 넘기지 않으면 두 화면의 기본 바탕이 같다. `AdminLoginPage`에 이 값을 넘기는 앱은 같은 값을 여기에도 넘긴다.
- **숫자 요약(`StatStrip`)이 여러 줄로 나뉘어도 여백과 선이 맞는다.** 전에는 둘째 줄의 첫 칸에 왼쪽 선과 여백이 남아 첫 줄과 어긋났다. 이제 줄 맨 앞은 늘 바깥 글과 같은 자리에서 시작하고, 선은 옆 칸이 있는 곳에만 보인다. `framed`를 켜면 모든 줄이 테두리에서 16px 안쪽이다. 선의 색은 `classes.divider`로 바꾼다. `classes.grid`나 `classes.item`을 넘기는 앱은 전과 같다. 터치 화면에서는 이름 링크의 누르는 높이가 44px이다. 이 부품의 첫 칸이나 홀수 칸의 여백을 앱 CSS로 지우던 곳은 글이 잘리므로 채택할 때 그 규칙을 **반드시** 지운다. 링크의 초점 테두리가 잘리던 것도 고쳤다.

**채택할 때:** 터치 화면의 390px과 1100px 이상에서 표와 도구 줄을 한 번씩 본다. 단추가 줄을 바꾸거나 표가 넘치지 않는지, 글 사이에 둔 `variant="link"` 단추가 줄 사이를 벌리지 않는지 확인한다([채택 안내](docs/architecture/consumers.md) §20).

**되돌리기:** 1.12.0 절과 같다.

## UI · tokens · toast 1.12.0 · Python 1.14.0

로그인 색, 메뉴, 수집과 운영 화면의 고칠 점을 앱이 한 번에 채택하도록 묶었다([T-531](docs/tasks/T-531-ui-1-12-py-1-14.md)). 발행하지 않는다. 앱은 1.11.1과 1.13.1에서 1.12.1과 1.14.1로 바로 올리고 이 절의 내용도 함께 본다([제작 기록](docs/evidence/releases/ops-console-ui-1.12.0-catalog.md)). 파괴 변경, DB 변경, 새 환경변수, 새 의존성은 없다. OpenAPI를 커밋한 앱은 다시 만든다. 응답에 `last_run_unmeasured`, `targets.interval_seconds`, `targets.none_reason`이 늘어난다.

- **관리자 로그인이 메뉴와 같은 색을 쓴다.** `AdminLoginPage`에 `AdminShell`과 같은 `railService`를 넘기면 메뉴 자리와 로그인 단추가 그 앱의 메뉴 색이 된다. 임시 비밀번호를 바꾸는 `AdminFirstPasswordPage`도 `brand`와 `railService`를 받는다. 넘기지 않으면 화면이 그대로다([T-530](docs/tasks/T-530-admin-login-rail-tone.md), [채택](docs/architecture/consumers.md#20-관리자-로그인-색과-첫-메뉴-홈-채택ui-1120-후보)).
- **이름이 정해진 메뉴 항목에 기본 아이콘이 생겼다.** 앱이 넘긴 아이콘을 먼저 쓴다. 아이콘을 넘기지 않던 항목에는 새로 보인다. 두지 않으려면 `null`을 넘긴다. "수집 일정"의 아이콘은 `opsMenuGroups`의 `icons.collections`로 바꾼다. 채택할 때 앱이 정한 아이콘을 지우면 앱끼리 같아진다.
- `adminHomeItem()`과 `ADMIN_HOME_MENU_LABEL`을 더했다. 관리 화면의 첫 메뉴 이름은 모든 앱에서 "홈"이다. 기존 이름을 쓰는 앱은 채택할 때 바꾼다.
- **부하 기록이 없는 까닭을 보인다.** 마지막 실행이 30초보다 짧으면 "너무 짧아 재지 않음", 그보다 길게 돌고 성공했는데 기록이 없으면 "재지 못함"이다. 뒤의 것이 이어지면 측정이 멈췄는지 확인한다. 재기 시작하기 전의 실행과 막 끝난 실행에는 적지 않는다.
- 프로세스가 끝나는 순간에만 재서 메모리가 0으로 남은 실행은 부하 기록과 평소 값에서 뺀다.
- 부하 화면이 CPU 시간에 실행을 준비한 시간도 들어 있다고 알린다.
- **간격이 하나로 정해진 감지기 수집을 적을 수 있다.** `SensorCollection(interval=…)`을 적으면 "대상마다 다름" 대신 "10분마다"로 보이고, 대상을 읽는 함수는 없어도 된다([설계](docs/architecture/sensor-collections.md#간격이-하나로-정해진-감지기)).
- **대상이 없는 까닭을 보일 수 있다.** `CollectionTargets(none_reason=…)`을 주면 "대상 없음" 대신 보인다. 인증키를 넣지 않았거나 꺼 둔 수집에 쓴다. 운영자도 보므로 키의 이름과 값은 적지 않는다.
- 수집 목록의 요약과 하루 시간표의 안내가 "대상마다 다른" 대신 "정해진 시각이 없는" 수집이라고 적는다. 이 글자를 찾는 시험이 있으면 고친다.
- 수집 표가 좁은 PC 폭에서 낱말 가운데를 꺾지 않는다. 1280px보다 좁은 화면에서는 표 대신 카드로 보여 "바꾸기"가 늘 화면 안에 있다. 이 폭에서 수집 표를 찾는 시험이 있으면 목록으로 바꾼다. 실패 목록은 옆 메뉴를 펼친 1280px에서도 넘치지 않고, 높이를 고정한 job 목록은 "최근 20회" 막대가 옆 칸을 덮지 않는다.
- 호출 표의 "상세" 링크가 JSON 단추와 높이가 같고, 휴대전화와 터치 화면에서 누르는 영역이 44px이다. JSON 단추와 수집 목록의 "바꾸기"도 같다. 앱의 CSS가 이 링크의 높이를 정하고 있으면 그 값이 이긴다. `ops-call-explorer.css`를 불러오는 앱의 넓은 터치 화면에서는 이 높이가 32px로 남는다. 1.12.1에서 고쳤다.
- 자정 무렵 시간표의 "지금" 선이 오른쪽을 넘던 것을 고쳤다.

**되돌리기:** 앱의 채택 PR 전체를 되돌리거나 직전 이미지로 바꾼다. DB를 되돌릴 일은 없다.

## UI · tokens · toast 1.11.1 · Python 1.13.1

1.11.0과 1.13.0 후보를 앱에 넣어 보며 찾은 것을 정식 릴리스 전에 고쳤다([T-526](docs/tasks/T-526-ui-1-11-py-1-13.md)). 앱 일곱 개의 채택 PR에서 시험하고 발행한다([제작 기록](docs/evidence/releases/ops-console-ui-1.11.1-catalog.md)). 1.11.0과 1.13.0은 발행하지 않는다. 앱은 1.10.0과 1.12.0에서 이 버전으로 바로 올리고, 아래 1.11.0과 1.13.0의 내용도 함께 본다. **파괴 변경은 [그 절의 Breaking](#breaking)에 있다.** 패키지는 제작 커밋 `153f356090ccaa007522b6a9bad5e9a7db41123d`에, 정책과 gate는 `efa7d358a5e47fcb07ef0084a467116482d49d75`에 고정한다. DB 변경, 새 환경변수, 새 의존성은 없다.

- **주소 갱신의 대상 수를 공용으로 센다.** `DatabaseAddressSource.targets()`가 대상 수, 때가 된 수, 다음 확인 때를 감지기와 같은 규칙으로 돌려준다. 수동 전체 갱신이 도는 동안에는 남은 위치를 센다. `has_work`처럼 `automatic`을 받는다. 앱에 같은 쿼리가 있으면 지운다([채택](docs/reverse-address-refresh.md)).
- **공용 주소 갱신 job이 부하 표시를 직접 남긴다.** `address_engine`으로 만든 연결의 DB 사용도 그 실행에 센다. 앱이 이 job을 위해 부르던 `mark_current_run`은 지운다.
- **결과 미상 동작의 확정도 계정 조건을 따른다.** `ActionAccess.all_actors`가 거짓이면 자기 동작만 확정한다. 다른 계정의 결과 미상 때문에 막힌 409 `TARGET_UNRESOLVED`에는 `blocking_actor`와 `blocking_action_id`가 없고, 화면은 관리자가 처리해야 한다고 알린다. 공용 라우터를 쓰지 않는 앱은 `ActionAccess.can_audit()`로 같은 조건을 확인한다.
- `LogQueryEngine.read_history`가 `bindings`를 받는다. 앱의 SQL에 `ACTION_VISIBLE_SQL`을 그대로 붙일 수 있다.
- `build_inputs`가 읽을 수 없는 파일을 없는 파일로 보지 않고 멈춘다. Python 3.14의 `Path.exists()`는 권한 오류에도 거짓을 돌려준다. 이 파일을 사본으로 쓰는 앱은 다시 복사하고 `kor-travel-common.vendored.json`의 커밋과 해시를 함께 바꾼다.
- **좁은 화면에서 공용 표의 한글이 글자마다 꺾이지 않는다.** 실패, 스케줄, 데이터셋, 작업, 동작 이력, 실행 이벤트, 로그, 주소 갱신 표가 낱말 사이에서 줄을 바꾸고, 긴 글을 담는 칸에는 최소 폭이 있다. 칸보다 긴 낱말만 낱말 안에서 꺾는다. 넘치는 표는 표 안에서 옆으로 움직인다. 높이를 고정한 `VirtualTable`이 줄의 첫 칸에 든 긴 글의 위쪽을 가리던 것도 고쳤다. 앱의 표도 `VirtualTable`의 `wrapCells`나 열의 `meta.wrap`을 쓰면 같다.
- 768px보다 좁으면 공용 목록과 표 안의 단추와 입력 칸, 쪽 이동의 높이가 44px 이상이다. 전에는 이 규칙이 앱의 CSS에만 있었다.
- 주기 바꾸기 창이 오늘 아닌 날을 그리면 까닭을 맞게 적는다. 오늘 도는 수집에도 "오늘은 돌지 않아"로 적던 것을 고쳤다. 미리 보기 응답에 `day_reason`이 늘어난다. OpenAPI를 커밋한 앱은 다시 만든다.
- 주기 바꾸기 창의 경고가 좁은 화면에서 낱말 가운데서 줄을 바꾸지 않는다.

**되돌리기:** 앱의 채택 PR 전체를 되돌리거나 직전 이미지로 바꾼다. 이 버전에만 있는 함수를 부르는 앱은 핀만 내리면 멈춘다. DB를 되돌릴 일은 없고, 1.10.0과 1.12.0은 그대로 쓸 수 있다.

## UI · tokens · toast 1.11.0 · Python 1.13.0

수집 화면이 얼마나 자주 겹치는지 알리고, 감지기로 도는 수집도 보인다. 앱들이 1.10.0과 1.12.0을 채택하면서 나온 고칠 점을 함께 넣었다([T-526](docs/tasks/T-526-ui-1-11-py-1-13.md)). DB 변경, 새 환경변수, 새 의존성이 없다. 세 npm 패키지는 함께 올린다. 이 버전은 발행하지 않으며 1.11.1과 1.13.1에 모두 들어 있다([제작 기록](docs/evidence/releases/ops-console-ui-1.11.0-catalog.md)).

### Breaking

버전만 올려도 바뀌는 것이다.

- **실시간 `action` 이벤트는 `ops:audit` 권한이 있어야 온다.** 구독은 전처럼 되고 이벤트만 오지 않는다. `action`을 구독하는 화면이 있는 앱은 관리자의 ticket과 주체의 scope에 `ops:audit`를 더한다. 운영자에게는 주지 않는다. 기능 응답(`capabilities`)의 `topics`에서도 이 권한이 없으면 `action`이 빠진다.
- 로그인 확인이 겹치면 바로 거절하지 않고 앞선 확인을 짧게 기다린다. 기다려도 차례가 오지 않으면 429와 `BUSY`를 돌려준다. 전에는 `RATE_LIMITED`였다. 이 값을 직접 읽는 앱은 두 값을 함께 다룬다. `createLoginGuard`의 `waitMs: 0`이면 기다리지 않는다.
- `describe_cron`이 달과 요일의 영어 이름(`JAN`, `MON`)을 우리말로 풀어 쓴다. 전에는 달 이름이 있으면 오류가 났다.
- 기록을 가리는 규칙이 주소의 경로에 붙은 매개변수도 이름으로 판단한다.
- 수집 화면의 경고 문구가 바뀐다. 이 글자를 찾는 시험을 고친다. OpenAPI에 `often`과 `targets`가 늘어난다. OpenAPI를 커밋한 앱은 다시 만들고 그것으로 만든 타입도 갱신한다.

### 수집 화면

- 많이 겹치는 수집에 "거의 매일", "사흘에 한 번쯤" 같은 빈도가 보인다. 지난 실행에서 걸린 시간을 골라 7일을 여러 번 계산한다. 같은 기록과 주기에는 같은 답이 나온다([근거](docs/architecture/overlap-forecast.md)).
- 성공한 기록이 10번보다 적은 수집은 "기록이 모자람"으로 보이고 위쪽의 "많이 겹치는 수집" 수에 넣지 않는다.
- 주기를 바꿀 때 다른 수집이 3분 넘게 늦어지는 날이 늘어나는지, 31일 안에 드물게 도는 수집과 겹치는 날이 있는지도 알린다.
- 겹침은 한 번에 하나만 계산한다. 주기 바꾸기 창에서 값을 빠르게 바꾸면 앞의 요청은 409 `SUPERSEDED`로 끝난다. 화면에는 보이지 않는다. 이 API를 직접 부르는 앱은 마지막 요청의 답만 쓴다.
- 일정 없이 감지기로 도는 수집을 `SensorCollection`과 `CollectionConsole(targets=…)`로 적으면 목록, 상세, 부하에 나온다. 보기만 한다([채택](docs/runbooks/dagster-adoption.md#감지기로-도는-수집)).
- Dagster가 느려도 마지막으로 읽은 목록을 먼저 보인다. 저장한 직후에는 새 값을 기다린다.
- 한 tag에 전체 제한과 값마다의 제한이 함께 있을 때 줄 서는 계산을 Dagster와 맞춘다. 전에는 둘 가운데 하나를 놓칠 수 있었다.
- `work_job`에 그 일정 자신의 job을 적어도 겹침 계산에서 빠지지 않는다.
- 주기 바꾸기 창은 640px보다 좁으면 전과 뒤를 위아래로 놓는다. 390px에 글자 200%일 때 목록이 넘치던 것도 고쳤다.

### 작업 기록

- `ActionAccess.all_actors`를 거짓으로 주면 동작 기록 조회가 자기 것만 돌려준다. 관리자가 아니면 거짓으로 준다. 기본값은 참이라 주지 않으면 전과 같다.
- 동작 기록을 직접 조회하는 앱은 SQL에 `ACTION_VISIBLE_SQL`을 붙이고 `audit_actor`에 `ActionAccess.audit_actor`를 넘긴다. 앱의 같은 조건은 지운다. `ActionStore.list_for_target`에는 `actor`로 넘긴다.

### 도구

- `ux_lint`의 P8이 `const confirm = useConfirm()`으로 묶은 공용 확인 창을 브라우저 `confirm()`으로 세지 않는다. `window.confirm`과 묶지 않은 `confirm(`은 전처럼 센다.

## UI · tokens · toast 1.10.0 · Python 1.12.0

관리 화면에 수집 주기와 부하를 보는 화면, 외부 API 키의 암호화 저장, 공용 로그인, 여러 관리자 계정을 더한다. 우리 API를 부르는 키의 확인과 외부 키 관리 화면도 더한다. 앱 일곱 개의 채택 PR에서 시험하고 발행한다([제작 기록](docs/evidence/releases/ops-console-ui-1.10.0-catalog.md)). 패키지는 제작 커밋 `921bb02bf8ca8affde867f4aa4f0e4ead1f6c512`에, 정책과 gate는 `a2cb7f65fe8bec251cd8af3b0dd67daa044c970c`에 고정한다.

### 이관: 앱이 바꿀 것

버전만 올려도 바뀌는 것은 아래 Breaking뿐이다. 이 표는 기능을 채택할 때 할 일이며, 기능마다 따로 채택할 수 있다.

| 기능 | 새 표 | 환경변수 | 의존성 | 안내 |
|---|---|---|---|---|
| 수집 화면 | `dagster_schedule_settings`, `collection_run_load`, `collection_run_load_watch` | 없음 | 화면에 `echarts` 6.1.0과 `motion` 15.0.3 peer. Dagster가 없는 API 이미지에서 주기를 바꾸면 `cron` extra(Map, Weather) | [Dagster 채택 §23](docs/runbooks/dagster-adoption.md#23-수집-화면-채택) |
| 외부 API 키 저장 | 키 표 하나(이름은 앱이 정함) | 암호화 키 `<접두>CREDENTIAL_ENCRYPTION_KEY`. 이미 쓰는 앱은 이름과 값을 그대로 둔다 | `secrets` extra와 `pg` 또는 `ops` | [외부 API 키 저장 채택](docs/runbooks/provider-keys-adoption.md) |
| 관리자 로그인 | 없음 | 프록시 단 수 설정의 이름을 [T-517의 이름](docs/tasks/T-517-admin-port-access.md#범위)으로 바꾼다. 채택 PR에서 값은 바꾸지 않는다 | 없음 | [공용 로그인으로 옮기기](docs/architecture/admin-server-session.md#공용-로그인으로-옮기기). **Forest와 Transport는 `proxy.ts`의 화면 진입 검사를 `createAdminPageGate`로 바꾼다** |
| 여러 관리자 계정 | 앱 DB에는 없음. 비밀번호 저장소에 표를 자동으로 더한다 | 새 것은 없음. **처음 비밀번호는 해시여야 한다. 원문으로 둔 환경은 로그인이 503이므로 먼저 해시로 바꾼다.** `<접두>UI_PASSWORD_DB`를 켠 앱만 계정을 더할 수 있다 | 없음 | [관리자 계정 §10](docs/architecture/admin-accounts.md#10-공용-코드) |
| 서버끼리의 키 | 없음 | 지금 이름과 값은 그대로. **32자보다 짧은 키는 채택 전에 바꾼다.** 키를 바꿀 때만 `<이름>_NEXT`를 채운다 | `web` extra | [앱마다 바꿀 곳](docs/runbooks/api-callers.md#앱마다-바꿀-곳) |
| 외부에 발급하는 키 | 키 표에 열 다섯 개, `<키 표>_counters`, `<키 표>_usage` | 없음 | `web`과 `pg` 또는 `ops` | [외부 키 채택](docs/runbooks/api-callers.md#채택) |
| 수집 시각 | 없음 | 없음 | 없음 | [T-521의 앱별 할 일](docs/tasks/T-521-collection-schedule-spread.md) |

공용 기준의 의존성 정확 버전은 1.9.0·1.11.0과 같다. 세 npm 패키지는 함께 올린다.

앱마다 다른 점은 다음과 같다.

- **Map:** `dagster_schedule_overrides`를 새 모양으로 바꾸고 저장된 cron을 옮긴다. 저장된 값은 새 기본값보다 우선하므로 먼저 조회한다. 키 표의 `name` 열을 `key`로 바꾼다. 두 migration 모두 옛 이미지와 새 이미지를 함께 띄울 수 없다. 키 설정 화면은 출처를 `description`에 넣고 있어 새 출처 칸과 두 번 보이므로 `description`에서 뺀다. API에 `cron` extra를 더한다. 용도별 권한은 공용 함수로, 공개 API 키는 공용 저장소로 옮긴다.
- **Geo:** 키 표의 `name` 열을 `key`로 바꾼다. 수집 화면은 보기만 한다. 로그인 기록을 세어 제한하므로 UI 버전을 올리는 PR에서 `createAuthAuditRecorder`에 `failureLimit: false`를 준다. 기록의 주소를 묶을 때는 `clientIpBucket`을 쓴다. 공개 API 키를 공용 저장소로 옮긴다. VWorld 호환 `?key=`는 그대로다.
- **forest, Transport:** 외부 API 키의 표는 그대로 두고 자체 저장·읽기 코드를 지운다. 서버끼리의 키는 공용 함수로 확인하고 `_NEXT` 설정을 더한다. Transport는 페이지 표시의 서명도 두 키로 확인한다.
- **Weather:** 키를 동기 저장소와 공용 모양의 표로 옮긴다. 새로 저장하는 키는 1024자까지다. API에 `cron` extra를 더한다. 서버끼리의 키는 공용 함수로 확인하고 `_NEXT` 설정을 더한다.
- **Concierge:** 외부 API 키만 새 표로 옮기고 저장 요청을 나눈다. 수집 화면은 보기만 한다. 외부에 발급한 키를 공용 저장소로 옮긴다. 공개 읽기가 아닌 사용 중인 키가 있으면 migration이 멈춘다.
- **PinVi:** 수집 화면은 보기만 한다. 관리자 계정을 일반 사용자와 나누면서 공용 로그인을 쓴다. 우리 API를 부르는 키는 바꿀 것이 없고 받는 앱과 함께 배포하지 않아도 된다.
- **Manager:** 로그인 규칙만 맞춘다.

### Breaking

버전만 올려도 바뀌는 것이다. 앱이 공용 이름을 지우거나 바꿀 것은 없다.

- `createAuthAuditRecorder`가 실패와 거절 기록을 접속자와 사유마다 1분 단위로 제한하고, 긴 값을 자르고 제어 문자를 지운다. 남기지 않은 것이 있으면 `records_dropped.<건수>` 한 줄을 남긴다. 이미 쓰는 앱에도 적용된다. **기록을 세어 로그인을 제한하는 앱(Geo)은 버전을 올리는 PR에서 `failureLimit: false`를 준다.**
- `trustedClientIp`가 주소의 표기를 하나로 맞춘다. 포트, 대괄호, zone을 떼고 `::ffff:` 주소는 IPv4로 바꾸며, 주소로 읽을 수 없으면 null이다. Python의 `web.client_ip`도 같은 규칙이다.
- `createLoginGuard`는 검증 함수가 예외를 던지면 `misconfigured` 대신 `unavailable`을 돌려주고 실패로 세지 않는다. 틀린 비밀번호를 예외로 알리는 앱은 `"invalid"`를 돌려주게 고친다.
- 읽기 전용(`canEdit={false}`)인 `SecretSettingsForm`도 항목의 `description`을 보인다. 전에는 보이지 않았다. 관리자가 아닌 사람에게 보이면 안 되는 내용이 있는지 확인한다.
- `cron_period`와 `sync_freshness`가 Dagster와 다르게 읽던 cron(`7-7`, `23/1`, `*/`)을 해석할 수 없는 값으로 본다. 지금 일곱 앱의 일정에는 없다. 가장 긴 간격은 두 해 전체에서 구한다. 여름에만 도는 일정은 전에는 1시간으로 나왔고 이제 쉬는 겨울까지 센다. **이런 일정을 `ScheduledDataset.from_cron`에 그대로 넘기면 `ValueError`가 난다.** 관찰 창(`window_seconds`)을 늘리면 도는 달에 멈춘 것을 모른다. 창은 그대로 두고 `cron_season`의 간격으로 `ScheduledDataset`을 만들며, 쉬는 달에는 목록에서 뺀다([지연 판정](docs/architecture/schedule-settings.md#지연-판정과-경보)).
- 공용 부품의 테두리가 색을 직접 정한다(`border-border`). 전역 테두리 색이 없는 앱에서 창 하단, 표, 카드, 안내의 줄이 글자색으로 나오던 것이다. 전역 색이 `--border`와 같은 앱은 바뀌지 않는다. **전역 색을 다르게 정한 앱은 공용 부품의 줄 색이 달라지는지 확인한다.** 성공, 정보, 경고, 오류 안내의 테두리는 모든 앱에서 회색 대신 그 종류의 색이다.
- 768px 미만에서 `AdminSectionCard`의 동작 버튼과 링크는 44px 이상이다. 오류 상세, 백업 이력의 정렬, 상태 패널, 실행 띠, 권한 고르기, 호출 표도 같다. 전에는 28px나 24px를 고정해 앱의 44px 규칙을 덮었다. 768px부터는 그대로다.
- 화면과 오류 문구의 "암호화 key"가 "암호화 키"로 바뀐다. 이 글자를 찾는 시험을 고친다.
- 요청 ID 미들웨어가 요청을 받을 때 `actor_var`를 비우고, 끝나면 되돌린다. 연결을 재사용할 때 앞 요청의 이름이 다음 요청의 기록에 남지 않는다. **`RequestIdMiddleware`보다 바깥에서 `actor_var`를 정하는 앱은 안쪽으로 옮긴다.** `RequestIdMiddleware`는 `RequestLogMiddleware`보다 바깥에 둔다.
- 운영 콘솔의 OpenAPI에 서버의 CPU 개수(`cpu_count`)가 늘어난다. 새 수집 경로는 그 기능을 채택한 앱에만 생긴다. OpenAPI를 커밋한 앱은 다시 만들고 그것으로 만든 타입도 갱신한다.

### 수집 주기와 부하

- `@kor-travel/ui/ops-collections`의 `OpsCollectionsScreen`이 수집 목록, 하루 시간표, 상세와 주기 바꾸기, 부하 화면을 그린다.
- 바꾼 주기는 `schedule_settings`의 표에 저장하고 `schedule_apply`가 그 앱의 코드 위치만 다시 읽어 반영한다. "기본값으로 되돌리기"가 있다. code server가 `dagster code-server start`로 떠야 한다.
- 소유자가 정한 주기, 최소 간격, 하루 호출 한도, 꺼 둔 자료는 서버가 저장을 거절한다. Dagster가 거절하거나 우리 계산과 다르게 읽는 cron도 저장하지 않는다. 다른 수집과 겹치거나 메모리가 모자랄 것 같으면 경고한다.
- `collection_spec`이 수집마다의 설명과 추천 시각을 일정 정의 옆에 두게 한다. `python -m kortravelcommon.collection_spec <모듈>:CATALOG`를 CI에 넣으면 빠진 칸을 잡는다.
- 겹침은 Dagster의 동시 실행 제한대로 줄을 세워 계산하고, 1분 넘게 기준에 닿을 때만 경고한다. 주기를 바꿀 때는 7일을 본다. 경고에는 언제, 무엇과, 몇 개인지와 최근 사흘에 실제로 가장 많이 함께 돈 수를 적는다. cron에 조건이 맞을 때만 도는 시각이 섞인 일정은 `CollectionSpec.regular_cron`에 정기 시각을 적는다. 때만 확인하고 실제 일은 다른 job이 하는 일정은 `work_job`에 그 job을 적으면 최근 실행과 부하를 그 job으로 보인다. 앱이 하루에 여러 시와 분을 고른 cron도 말로 보인다.
- **`dagster_ops.GraphQL`은 응답 본문 전체를 돌려주는 함수로 하나로 맞춘다.** `ScheduleApplier`와 `CollectionConsole`도 `data` 안쪽이 아니라 본문 전체를 받는다. 안쪽만 넘기면 `GraphQLShapeError`, 일부라도 실패한 응답은 `GraphQLResponseError`다.
- `opsMenuGroups({ collections })`에 수집 화면의 경로를 넘기면 "스케줄·센서" 다음에 "수집 일정"으로 보인다. 넘기지 않은 앱은 그대로다.
- `ops` extra에 PyYAML이 들어간다. Dagster의 묶음별 제한을 읽는 데 쓴다.
- `ActionAccess.actor_name`을 주면 바꾼 기록에 해시 대신 계정 이름이 보인다.
- `collection_load`가 실행마다 CPU, 메모리, 디스크, DB 사용을 잰다.
- 새 `cron_season(cron, 지금)`이 지금 달의 실행 간격을 준다. 여름 1시간, 겨울 4시간인 일정은 7월에 1시간, 1월에 4시간이다. 쉬는 달에는 `None`이다. 늦었는지와 멈췄는지는 이것으로 보고, 한 해 전체의 간격은 `cron_period`로 본다. 몇 달에 한 번 도는 일정은 `cron_fires`로 지난 회차를 구해 본다([지연 판정](docs/architecture/schedule-settings.md#지연-판정과-경보)).
- `OpsCollectionsScreen`, `ExternalKeysScreen`, `AdminAccountsSection`이 스스로 여는 창에 앱의 class를 더하려면 `dialogClassName`을 준다.

### 외부 API 키 저장

- `kortravelcommon.provider_keys`가 표 선언, 동기·비동기 저장소, 30초 갱신, 관리 API 모델, 명령(`status`, `rotate`, `rotate --check`, `clear`), 지표를 맡는다. 저장한 값을 풀 수 없으면 환경 설정으로 대신하지 않고 그 키를 쓰는 작업만 멈춘다.
- `kortravelcommon.testing.provider_keys`의 계약 시험을 앱이 자기 DB와 감사 함수로 돌린다.
- `SecretSettingsForm`에 출처와 저장한 때, "저장한 값 지우기", 상태 글자를 더한다.

### 우리 API를 부르는 키

- `service_tokens`와 `web.service_tokens`가 서버끼리의 키를 확인한다. 지금 키와 다음 키를 함께 받아 멈추지 않고 바꾸며, 용도별 권한을 나눈다. 키가 없거나 쓸 수 없는 값이면 막는다. 어느 키로 들어왔는지 값 없이 센다.
- `external_keys`가 외부에 발급하는 키의 표, 발급, 바꾸기, 폐기, 사용량을 맡고 `web.external_keys`가 요청을 확인한다. 권한, 만료, 1분과 하루 한도, 허용한 사이트가 있다. 요청은 DB를 기다리지 않고, 폐기와 바꾼 값은 5초 안에 닿는다. 이미 발급한 키는 그대로 된다. 키 값을 만드는 `public_api_keys`는 바뀌지 않는다.
- 두 방식 모두 `Caller`를 돌려주고 요청 기록에 남는다. 외부 키는 내부 권한을 가질 수 없고, `testing.api_callers`가 앱의 내부 경로마다 처리기가 실행되지 않는지 확인한다. 우리 앱끼리 쓰는 외부 키는 한도와 만료 없이 발급한다.
- `web.access_log`의 `install_access_log_redaction`을 앱을 만드는 함수에서 부르면 접근 로그와 오류 로그의 주소에 붙은 키 값을 가린다. 위치나 검색어처럼 앱이 더 가릴 값은 `Redactor(extra_query_params=...)`로 정한다.
- `@kor-travel/ui/public-api-keys`의 `ExternalKeysScreen`이 외부 키의 목록, 발급, 바꾸기, 폐기, 사용량을 그린다. 기존 `PublicApiKeyPanel`은 그대로 있다.

### 관리자 로그인

- 새 `@kor-travel/ui/admin-auth`가 로그인, 로그아웃, 비밀번호 변경, 화면 진입 검사의 순서와 응답을 맡는다. 관리자 계정이 하나인 앱과 여럿인 앱이 모두 쓴다. 쿠키와 저장된 비밀번호의 형식은 그대로다. 규칙은 [관리자 표준 §4](docs/standards/admin-console.md#4-로그인)에 있다.
- `admin-login-limit`에 `createAdminLoginLimit`을 더한다. 접속 주소를 알면 주소마다, 모르면 모두 함께 센다. IPv6는 `/64`를 한 접속자로 본다. 같은 묶음을 `admin-request`의 `clientIpBucket`으로 얻는다.
- `admin-auth-audit`에 `format: "record"`(`AuthEventRecord` 모양), `auditUsername`, `OTHER_USERNAME`을 더한다.
- `admin-password`에 `hashAdminPassword`를 더한다. 설정값이 해시나 원문인 앱은 `admin-auth`의 `verifyConfiguredPassword`를 쓴다. 원문은 따옴표와 공백까지 그대로 비교한다. `pbkdf2_`, `$2b$`, `$argon2id$` 같은 해시 머리말로 시작하는데 읽을 수 없는 값이나 빈 설정은 `PasswordMisconfiguredError`를 던진다. **원문 비밀번호가 이런 글자로 시작하는 앱은 옮기기 전에 해시로 바꾼다.**
- 비밀번호를 바꾸면 다른 기기의 세션을 끝낼 수 있다. `createAdminSession`의 `validFrom`에 `createPasswordRotation`의 `changedAt`을 준다. 지금 기기는 새 세션을 받는다. 바꾼 그 초에 받은 세션과 옛 비밀번호로 로그인하던 도중의 세션도 끝난다. 주지 않으면 켜지지 않으며, 개발 서버에서 경고가 나온다.
- `admin-request`에 `trustedProxyHopsSetting`을 더한다. 새 설정 이름이 비었을 때만 옛 이름을 읽는다.
- 로그인 기록 표가 사유를 한국어로 보인다. 모르는 사유는 코드를 그대로 보인다. 앱은 API가 준 코드를 그대로 넘긴다. 이름만 필요하면 `settings`의 `authAuditReasonLabel`을 쓴다.
- 화면 진입 검사가 로그인 상태를 확인하지 못하면 브라우저에 안내 화면을 준다. API에는 전과 같이 JSON으로 답한다.
- `settings`에 `useAdminSettingsSession`을 더한다. 앱마다 있던 설정 화면 세션 훅을 대신한다. `useAdminRoles`의 결과를 그대로 받고, 역할이 아직 `pending`이면 불러오는 중으로 본다.

### 여러 관리자 계정

- 새 `@kor-travel/ui/admin-accounts`가 계정, 권한, 임시 비밀번호, 계정 관리 API를 맡고, `@kor-travel/ui/settings-accounts`가 계정 화면과 첫 비밀번호 화면을 그린다. 설계와 연결 방법은 [관리자 계정 여러 개](docs/architecture/admin-accounts.md)에 있다. 계정을 더하거나 권한을 바꾼 기록에는 전과 뒤의 권한도 남는다.
- 지금의 관리자가 같은 아이디와 비밀번호로 첫 계정이 된다. 남아 있는 세션도 유지된다. 이전 버전으로 되돌리면 첫 계정으로만 로그인된다.
- 앱이 할 일: 세션에 `accounts.session`을 더하고 `expectedSubject`를 뺀다. BFF가 보내는 작업자 이름을 설정값에서 세션의 계정 이름으로 바꾼다. `/password` 화면과 `/api/auth/accounts` route를 더한다. 설정 화면의 비밀번호 구역을 계정 구역으로 바꾼다. **Map은** 미들웨어를 Node에서 도는 `proxy.ts`로 먼저 옮긴다. **자체 API로 실패를 세는 앱(Geo, Weather)은** `stores`의 새 범위 `network`(주소 전체)를 받는다. 이 범위는 횟수가 더 크다. 버킷마다 횟수를 고정한 API(Weather)는 넘겨받은 횟수를 쓰게 먼저 고친다. 고치지 않으면 한 주소의 모든 계정이 작은 횟수를 함께 쓰고, 로그인해도 지워지지 않는다. 배포 점검은 계정 목록의 `state`가 `ready`가 아니면 실패로 본다.
- `admin-session`에 `passwordChangeRequired`와 상태 `password_change`를 더한다. 임시 비밀번호를 바꾸지 않은 계정의 상태이며, `valid`만 받는 검사는 그대로 막는다. 이 옵션을 주지 않으면 나오지 않는다. 상태를 `switch`로 모두 다루는 앱은 타입 오류가 날 수 있다.
- `admin-login-limit`에 `perAccount`, `createLoginGuard`의 `clearOnSuccess`, `attempt`의 세 번째 인자(입력한 아이디)를 더한다. 계정이 하나인 앱의 제한은 그대로다.
- `admin-password-rotation`에서 `openPasswordStore`와 `passwordStoreWritable`을 내보낸다. 형식이 틀린 요청의 기록은 최근 것만 둔다. 틀린 비밀번호와 변경 기록은 지우지 않는다.
- `useAdminSettingsSession`이 `account`를 함께 준다. 창에 돌아와 다시 확인하는 동안에도 유지된다.
- `admin-auth`에 `onLogin`, `passwordPath`, `loginPath`를 더한다. 계정은 실패 제한을 통과한 뒤에 찾는다. `createAdminPasswordHandler`의 권한 확인은 `canChangePassword`다.

### 수집 시각 문서

- 앱 일곱 개의 정기 작업 시각을 조사하고 [추천안](docs/reports/2026-12-23-collection-schedule.md)을 정리했다.

### Dagster와 외부 호출

- **`bounded_request`는 본문을 다 받았으면 연결 정리가 50ms를 넘거나 실패해도 응답을 돌려준다.** 전에는 바쁜 서버에서 다 받은 응답도 `BoundedResponseError`("응답 정리를 완료하지 못했습니다.")가 되고 풀의 자리도 비지 않았다. 이제 정리가 늦은 연결만 버리고 자리를 비운다. 크기를 넘겨 거절한 요청도 자리를 비운다. 실패하거나 취소된 요청의 결과, 크기와 시간 제한은 그대로다. 앱이 바꿀 것은 없다.

### 저장소 검사

- PR의 짧은 정책 검사를 job 하나에서 모두 돌리는 재사용 workflow `policy-check.yml`과, 필수 검사를 하나로 모으는 composite action `gate`를 더한다. push 전에 `tools/policy.py`로 같은 검사를 돌릴 수 있다. 옮기는 방법은 [CI policy와 gate](docs/runbooks/ci-gate.md)에, 규칙은 [CI 규약 §4.2](docs/standards/ci-deploy.md)에 있다.

## UI · tokens · toast 1.9.0 · Python 1.11.0

- 공용 기준을 최신으로 올린다. ESLint 10.17.0과 typescript-eslint 8.77.0이 `minimatch` 11.0.21을 받아 알려진 취약점이 린트 도구에서 사라진다. 전체 값은 `versions.json`에 있다.
- Python을 3.12로 통일한다. 공통 패키지, 도구, 재사용 workflow가 모두 3.12를 쓴다. Manager만 서버의 시스템 Python인 3.14를 쓴다.
- 웹 이미지 검사 `check-web-image.cjs`를 UI 패키지에 더한다. 이미지의 `/app`에 eslint나 typescript 같은 빌드 도구, 다른 CPU용 파일이 있거나 정적 파일이 빠졌으면 실패한다. 만드는 법은 [기반 이미지 §6.4](docs/standards/container-base-images.md)에 있다.
- `secrets`의 암호화 키는 표준 base64와 URL용 base64를 모두 받는다. cryptography 51은 표준 base64의 `+`와 `/`를 거절하므로 바꿔서 넘긴다. 저장된 암호문은 그대로 읽힌다.
- `secrets` extra는 cryptography 51까지, `grpc-health`는 protobuf 7까지 받는다.
- `db_backup.list_backups`는 백업 폴더를 읽거나 확인할 수 없으면 3.12와 3.14 모두 `BackupError("ARTIFACT_UNREADABLE")`를 낸다. 3.14에서는 `Path.is_dir()`이 권한 오류를 숨겨 빈 목록이 됐다. 3.12에서도 오류 종류가 바뀌므로 아래 Breaking을 본다.
- `mcp` 2.x 차단을 지운다. 버전 검사기는 uv 0.14가 쓰는 lock revision 5를 읽는다.
- `radix-ui`는 1.8.1로 둔다. 이유와 다음 할 일은 [T-507](docs/tasks/T-507-reevaluate-publishing-and-baselines.md#다음-기준-갱신에서-볼-버전)에 있다.

### Breaking

- Python 패키지는 3.12 이상에서만 설치된다.
- `daemon-pool`과 `dagster-webserver` extra는 Dagster 1.13.35(dagster-postgres 0.29.35, SQLAlchemy 2.0.59)만 받는다. `grpc-health`는 1.13.24, 1.13.25, 1.13.35를 받는다.
- 엄격한 YAML 로더는 한 매핑에 병합 키 `<<`가 두 번 있으면 거절한다. PyYAML 6.0.5는 앞의 것을 말없이 버린다. 같은 매핑을 거듭 병합하는 것(`<<: [*a, *a]`)은 이제 통과한다. 병합한 매핑끼리 같은 키가 겹치면 전처럼 거절한다.
- UI의 peer가 새 정확 버전으로 바뀐다. major가 오르는 것은 선택 peer인 `motion` 15뿐이다. 공용 기준에서는 TypeScript 6, `@testing-library/jest-dom` 8, `@types/node` 26도 major가 오른다.
- 재사용 workflow의 Python이 3.12, Node가 26.15.1, npm이 12.2.3이 된다.
- `db_backup.list_backups`가 내는 오류 종류가 3.12에서도 바뀐다. 역할을 지정했을 때 root를 확인할 수 없으면 전에는 `PermissionError`(`OSError`)였고 이제는 `BackupError`다. 지정한 root나 역할이 순환 링크이면 전에는 빈 목록이었고 이제는 같은 오류다.

### 이관

- 앱의 `requires-python`과 CI를 3.12로 맞춘 뒤 새 SHA를 고정한다. Node와 npm 핀(`.nvmrc`, `packageManager`, `engines`, Dockerfile)도 함께 올린다.
- 앱의 정확 버전도 같은 PR에서 새 기준으로 올린다. 대상은 `uv.lock`이고, Manager와 concierge는 constraints 파일이다. 올리지 않으면 엄격한 버전 검사(`--strict-python-application`)가 실패한다.
- 공유 Dagster host를 먼저 1.13.35로 올려 두 서버에 배포한 뒤 앱 code server를 올린다. run 상태를 목록으로 다루는 앱은 새 값 `SUSPENDED`를 받을 수 있게 한다.
- 앱이 `Fernet`을 직접 쓰면 키 형식을 먼저 확인한다. 공용 `secrets`를 쓰면 바꿀 것이 없다.
- TypeScript 6은 `tsconfig`에 `types`를 적지 않으면 Node 타입을 자동으로 넣지 않는다. `"types": ["node"]`를 적고 `baseUrl`은 지운다.
- jsdom 31.1부터 `matchMedia`가 창 폭 1024px로 답해 `OpsLogConsole`이 좁은 화면으로 그려진다. 넓은 화면을 보는 단위 시험은 `matchMedia`를 직접 정한다.
- `openapi-typescript` 7.13은 peer가 TypeScript 5라 앱의 `overrides`로 맞춘다.
- 새 FastAPI는 파일을 올리는 요청의 OpenAPI에 `format: binary`를 붙인다. 저장소에 OpenAPI를 커밋한 앱은 의존성을 올린 뒤 다시 만들고, 그것으로 만든 타입도 갱신한다. 경로와 값은 바뀌지 않는다.
- uv 0.14로 `uv.lock`을 다시 만든다. 옛 common 커밋의 검사기는 새 형식을 거부하므로 common 고정과 같은 PR에서 바꾼다.
- `list_backups`를 부르며 `OSError`만 잡는 앱은 `BackupError`도 잡는다.
  - Map은 common을 올리는 PR에서 `src/kortravelmap/infra/backup.py`의 `list_db_backups`를 함께 고친다. 앞의 `is_dir()` 확인도 지워 엔진이 판단하게 한다.
  - Manager는 `_common_backup`의 `db_backup.py`와 `db_restore_swap.py` 사본을 같은 commit으로 함께 올린다. `list_engine_backups`는 `BackupError`이면 그 메시지를 쓰고, `legacy-candidates` API는 이 오류를 응답으로 바꾼다. 사본 시험은 Manager가 쓰는 Python 3.14에서 돌린다.

## UI · tokens · toast 1.8.1

- `BackDismissRoot`가 없거나 늦게 연결된 앱에서도 뒤로 가기가 앱의 상태로 여닫는 창을 닫는다. **열림을 주소로 정하는 창은 여전히 루트가 있어야 닫힌다.** 1.8.0은 Chromium에서 라우터가 `popstate`를 먼저 받으면 창을 닫지 못했고, 창을 닫으면서 시작한 `router.push`가 취소되기도 했다. 폭 1099px 이하의 운영 콘솔 로그 상세도 해당한다.
- 루트가 없을 때 남는 차이는 [사용법](packages/ui/README.md#뒤로-가기로-창-닫기)에 적었다. 루트를 둔 앱의 창 닫기와 기록 정리는 1.8.0과 같다. 다만 첫 화면의 hydration이 실패하면 Chromium에서 닫힌 창의 기록이 다음 이동까지 남는다.
- 개발 모드에서 루트 없이 창을 열면 콘솔에 한 번 알린다.
- 돌아갈 페이지가 없는 새 탭에서 남은 기록을 지나 뒤로 가면 1초 동안 앱의 화면 이동이 미뤄지던 문제를 고친다. Navigation API가 있는 브라우저에 적용된다.
- 창을 닫은 직후 jsdom 시험 환경이 끝나면 `history is not defined`가 나던 문제를 고친다.
- forest 관리 메뉴 색을 숲 초록(`#2d5a08`)으로 바꾼다. 다른 서비스의 색은 그대로다. toast는 정책 파일만 바뀐다.

1.8.0에서 올릴 때는 UI·tokens·toast 세 패키지를 함께 바꾼다. `BackDismissRoot`를 이미 둔 앱은 코드를 고칠 것이 없다. 1.8.0을 건너뛰고 1.7.4에서 올리는 앱은 [1.7.4에서 이관](#174에서-이관)을 따른다.

## UI · tokens · toast 1.8.0

태그와 Release 없이 1.8.1로 건너뛰었다([이유](docs/evidence/releases/ops-console-ui-1.8.0-catalog.md#발행하지-않은-이유)).

- 뒤로 가기를 누르면 마지막에 연 창 하나만 닫을 수 있다. `Dialog`, `AlertDialog`, `ControlledConfirm`, `ConfirmDialogProvider`, `usePanelConfirm`에는 `backDismiss`를, 직접 만든 패널에는 `useBackDismiss`를 쓴다. 켜지 않은 창의 동작은 그대로다.
- 지도 상세 틀 `DetailSheet`를 추가한다. 좁은 화면은 아래에서 요약·전체 높이로, 넓은 화면은 왼쪽 고정 폭으로 열리며 지도를 막지 않는다. 앱의 패널이 왼쪽에 있으면 그 옆에서 시작하게 할 수 있고, 접고 펴도 내용의 스크롤과 초점이 그대로다.
- 관리 메뉴 색과 `AdminRailService`에 `forest`를 추가한다. 다른 서비스의 색은 바뀌지 않는다.
- 소비자 등록부에 `kor-travel-forest`를 추가한다. 검사는 보고만 한다.

### Breaking

- 관리자 비밀번호 변경을 켜지 않은 앱은 준비 상태 조회에 503 대신 200과 `state: "unconfigured"`로 답한다. 저장소에 쓸 수 없으면 `version`과 함께 `state: "read_only"`를 준다. 변경 요청의 오류 코드에 `UNCONFIGURED`와 `READ_ONLY`가 생긴다. 로그인과 정상 응답은 그대로다.
- 설정 화면의 비밀번호 변경 자리에 나오는 문구가 바뀐다. 미설정이면 "이 앱에서는 비밀번호 변경이 꺼져 있습니다. 전에 켰다면 저장소 설정을 확인해 주세요."를, 읽기 전용이면 "비밀번호 저장소가 읽기 전용이라 변경할 수 없습니다. 로그인은 그대로 사용할 수 있습니다. 저장소의 쓰기 권한을 확인해 주세요."를 보인다. 고장은 전과 같은 문구다.
- 운영 콘솔 로그 상세의 방문 기록 표시가 `history.state.opsLogSheet`에서 `history.state.ktBack`으로 바뀐다. 이 화면이 열리면 `history.pushState`·`replaceState`를 감싸고, 창을 닫은 뒤 약 20ms에 `history.go`로 기록을 치우며, 창을 닫는 `popstate`를 앱의 처리기에 전달하지 않는다. 기록을 치우는 동안 부른 `pushState`와 그 뒤의 `replaceState`는 치운 다음 순서대로 실행된다. `backDismiss`나 `useBackDismiss`를 쓰는 화면도 같다.

### 1.7.4에서 이관

- 로그 화면(`OpsLogWorkspace`, `OpsLogConsole`), `backDismiss`, `useBackDismiss`, `DetailSheet` 가운데 하나라도 쓰면 최상위 `app/layout.tsx`의 `<body>` 바로 아래에 `<BackDismissRoot />`를 한 번 둔다. 라우터보다 먼저 `popstate`를 받아야 창을 닫는 이동이 화면 이동으로 처리되지 않는다. Suspense, `loading.tsx`가 감싸는 자리, 일부 메뉴의 `layout.tsx`에 두면 늦게 연결된다. **1.8.0은 루트가 없으면 Chromium에서 뒤로 가기로 창이 닫히지 않으므로 반드시 둔다.** 1.8.1은 앱의 상태로 여닫는 창이면 루트 없이도 닫히지만, 주소로 여닫는 창에는 반드시 두어야 하고 그 밖의 [차이](packages/ui/README.md#뒤로-가기로-창-닫기)가 있다.
- 비밀번호 변경: 미설정 조회를 503으로 기대하는 경로 시험을 200과 `state`로 바꾼다. 기능을 켠 앱의 배포 뒤 점검은 상태 코드가 아니라 본문에 `version`이 있고 `state`가 없는지로 한다. 경로 설정이 빠진 고장도 `unconfigured`로 보인다. [앱별 목록](docs/tasks/T-512-admin-settings-unification.md#비밀번호-변경의-준비-상태-구분)
- 로그 상세 시험: `Boolean(history.state?.opsLogSheet)`는 이제 늘 `false`라 아무것도 확인하지 못한다. `(history.state?.ktBack?.above ?? 0) === 0`을 기다리게 바꾸고, `history.back`을 가로채던 시험은 `history.go`를 가로챈다. [앱별 목록](docs/tasks/T-227-back-dismiss-detail-sheet.md#180으로-올릴-때-고칠-곳)
- 설정 화면 시험이 "비밀번호 변경을 사용할 수 없습니다"를 찾으면 미설정과 읽기 전용의 새 문구로 나눈다.
- `router.push`나 `history.pushState` 직후에 주소를 바로 읽는 코드는 이동이 끝난 뒤 읽게 바꾼다. 창을 닫으면서 옮길 때만 늦어지며 보통 수십 ms다.
- `Dialog`, `AlertDialog`, 확인 창을 쓰는 앱은 뒤로 가기 코드가 함께 들어가 묶음이 조금 커진다(gzip 약 1.5KB). `backDismiss`를 켜지 않아도 같다.
- Navigation API로 이탈을 막는 화면이 있으면 [사용법의 한계](packages/ui/README.md#뒤로-가기로-창-닫기)를 먼저 확인한다.

## UI · tokens · toast 1.7.4

- Next.js 보안 수정판을 기준으로 삼는다. `next`, `eslint-config-next`, `@next/eslint-plugin-next`는 16.5.3, Next가 요구하는 `sharp`는 0.35.6이다. `next` 하한은 16.5.2이며 취약한 16.0.0~16.5.1은 `blocked`로 막는다. 만료 전인 Map의 Next 예외는 이미 해소돼 지웠다.
- 패키지에 들어 있는 의존성 정책이 바뀌어 세 패키지의 버전을 올린다. UI에는 #289의 설정 구역 이동 버튼 높이도 포함된다. toast와 tokens의 코드는 그대로다.
- Python 공통 정확 버전에서 `filelock`을 4.3.3으로 올린다. common 개발 lock의 `certifi`는 기존 기준 2026.10.23, `cross-spawn`은 7.1.2, 예제의 `source-map-js`는 1.3.0으로 맞춘다. Python wheel은 발행한 1.10.0과 같다. sdist는 함께 담기는 `uv.lock`만 달라지며, 발행한 1.10.0은 다시 만들지 않는다.
- 앱은 정기 Dependabot PR을 받지 않는다. common에서 기준을 올린 뒤 앱마다 PR 하나로 반영한다. npm·Python 보안 수정만 자동 PR로 받고 기반 이미지와 Actions는 매달 확인한다. 템플릿의 `ignore`에서 보안 PR까지 막던 `versions` 조건 다섯 개를 `update-types`로 바꿨다.

## Python 1.10.0

- Weather 관측 지점과 Transport 시설·돌발 정보에 같은 마커 필드와 ID 규칙을 적용한다.

- Map의 Feature 식별자와 참조 검증, 장소 분류 149개와 표시 규칙을 제공한다. 기존 별칭과 UUID를 그대로 유지한다.
- 좌표와 분류는 표준 라이브러리만으로 사용할 수 있다. 종류별 상세와 방문 정보 등 Pydantic 모델은 `kor-travel-common[feature]`로 설치한다.

## UI · tokens · toast 1.7.3 · Python 1.9.2 후보

- 지도 묶음 확대 결과를 최신 요청에 맞게 안내하고 가로 목록에서 선택 항목이 가려진 방향을 계산한다.
- 시각이 겹치는 차트 행을 구별한다. 관리자 설정 재인증 시 이전 작업을 폐기하고 정적 로그 표시와 복사에 같은 가림을 적용할 수 있다.
- 분리 설치된 Playwright에서 모바일 로그 상세 검증이 호출자 타입을 보존한다.
- Dagster의 미점검·부분 점검·점검 완료를 구별하고 평가 이력과 실행 상태를 판독한다.
- 지표 응답과 수집 그룹, 인증, 노출 시험에 공용 함수를 추가한다. 기존 메트릭 이름과 앱별 실패 처리는 유지한다.
- 앱의 문서 링크와 가림, 채택 선언과 색 대비, UX 변경분을 한 명령으로 검사한다.

## UI · tokens · toast 1.7.2 · Python 1.9.1 후보

- 한글 조합이 끝나면 검색하고, 키보드로 차트 시점을 선택하거나 지도 마커를 건너뛸 수 있다.
- 수집 건수 급감과 페이지 반복을 판정하고, 추가 연결 없이 DB 풀 상태를 읽고, Geo 자료 버전을 비교하는 함수를 제공한다.
- 수집 품질, 실행 감시와 지도 접근성에 관한 지침 6건에 앱별 적용 조건을 명시한다.

## UI · tokens · toast 1.7.1

- 관리자 설정에서 비밀번호 변경, 연결 점검, 로그인 기록을 같은 구역으로 구성할 수 있다. 기존 개별 컴포넌트도 유지한다.
- 설정 조회는 세션과 요청 조건이 바뀌면 이전 결과를 숨기고 진행 중인 요청을 취소한다. 조회 오류와 접근 거부를 구분한다.
- 세 패키지는 같은 의존성 정책을 사용한다. Python은 발행한 1.9.0을 유지한다.

## UI · tokens · toast 1.7.0 · Python 1.9.0

### 관리 화면과 자료 처리

- 서비스별 관리자 메뉴 색상, 보안·감사 그룹과 상태 요약을 추가했다. 지도 마커는 원래 색을 유지한다.
- API 점검과 비밀번호 교체, MCP 토큰의 일회 표시와 만료를 공용화했다. 관리자 비밀번호의 영속 저장소 설정은 앱별로 확인한다.
- 복원된 DB를 서비스에 연 뒤 확인에 실패한 경우와 쓰기 서비스가 재시작되지 않은 경우에는 수동 복구가 필요하다.

- Python #278에서 [공간 파일 입출력](packages/py/kor-travel-common/README.md#공간-파일-이관)을 추가한다. GPX·SHP는 선택 extra `geo`를 사용한다.
- UI에서 지도 종류 선택과 타일 장애 안내를 분리했다. 선택한 바탕지도를 바꿔도 업무 레이어와 카메라는 유지한다.
- 백업은 공개 직전 어댑터 잔여물을 검사하고 manifest와 SHA256SUMS 파일을 각각 32 MiB로 제한한다. 정리 시 보존할 검증본이 없다면 보존 후보 중 하나의 파일 검증이 통과할 때까지 이전 백업을 지우지 않는다. 검증된 ID를 넘기지 않으면 디스크 읽기가 추가된다.

#265(URL 비밀번호 가림), #267(결과 캐시 적재 SQL 귀속), #266·#270(백업 엔진 v2 — #270이 v1 호환을 버려 manifest v2·directory가 유일한 형식), #268(T-225 역할 형식 오류 보고기), #269(T-509 Prometheus 경보 공용 도구)를 담은 minor다. 백업 엔진의 저장 형식·기본 출력이 바뀌므로 patch가 아니라 minor로 올린다. tokens·toast는 UI 버전이 든 같은 의존성 정책 파일을 담으므로 함께 1.7.0으로 올렸다. 값 변경은 없다.

### 백업 엔진 v2 — manifest v2·directory 형식(#266·#270)

1.8.0·1.8.1에서 저장 형식과 복원 절차가 바뀐다는 이유로 보류한 백업 엔진 v2다. **manifest v2·directory가 유일한 형식이자 기본값이다** — 소유자 결정(2026-12-18): 개발 중이고 지금까지 만든 백업이 없어 v1 호환·읽기 우선 롤아웃을 두지 않는다. custom 한 파일은 `dump_format="custom"`으로 고르는 명시 선택이다(출력 hook이 없는 `docker exec` 어댑터용). [설계 §12](docs/architecture/backup-restore.md#12-manifest-v2와-directory-형식python-190-후보) · [채택](docs/architecture/consumers.md#17-백업-엔진-v2--manifest-v2directory-형식-채택python-190--ui-170-후보)

### 백업 엔진(`kortravelcommon.db_backup`·`db_restore_swap`)

- **manifest v2**: `schema_version: 2`와 작성 엔진 `engine_version`, 읽는 엔진이 모르면 `MANIFEST_UNSUPPORTED`로 보는 기능 요구 `requires: []`, 덤프 파일마다 경로·크기·sha256을 담은 `files[]`, `dump.path`·`dump.jobs`·`dump.file_count`·`dump.table_count`. `dump.sha256`은 내용 digest(custom은 파일 sha256, directory는 `files`를 sha256sum 형식으로 이은 sha256)다. 읽을 때 `file_count`·크기 합·digest의 자기 일관성을 검사한다. 판 2만 읽고 그 밖(옛 1·3 이상·0·bool 등)은 `MANIFEST_UNSUPPORTED`(목록 `unreadable`, 보존 정리가 지우지 않음 — fail-closed). `dump.table_count`는 필수다.
- **directory 형식(기본)**: `create_backup(jobs=N)`이 `pg_dump --format=directory --jobs N`을 쓰고 v2 manifest를 만든다(`jobs` 기본 4). `dump_format="custom"`은 v2 manifest에 `db.dump` 한 파일을 담는다(`jobs`는 1로 기록). 새 `PgTools.dump_directory_to`(directory에만 필요, 없으면 `FORMAT_UNSUPPORTED`), 선택 `prepare_output(partial)`(덤프 전)·`adopt_output(path)`(덤프 뒤·실패 시 partial 삭제 전, 컨테이너 uid가 쓴 출력의 소유자 넘기기), 어댑터가 `needs_output_hooks = True`를 선언하면 두 메서드가 필수(`OUTPUT_HOOK_MISSING`)이고 이름이 비슷한 오타 메서드만 있어도 같은 오류. 어댑터 예외는 `OUTPUT_HOOK_FAILED`. `LocalPgTools.list_toc`는 디렉터리를 경로로 읽는다.
- **원자적 쓰기**: 덤프 파일마다 fsync·`db.dir` fsync, manifest·SHA256SUMS 쓰기 뒤 partial fsync, 역할 잠금 세션이 살아 있는지 확인한 뒤 rename 한 번으로 공개한다. 덤프 출력 권한을 `ArtifactModes`로 맞춘다(소유자가 아니면 `ARTIFACT_MODE`). 공개 직전 같은 이름이 있으면 덮지 않는다. `create_backup`이 돌려주는 `Manifest`에 `manifest_sha256`·`sums_sha256`(파일 bytes의 sha256, JSON에는 없음)가 붙는다 — 감사 로그용이며 manifest는 인증되지 않는다.
- **검증**: SHA256SUMS가 `db.dir/…` 상대 경로를 담는다(`sha256sum -c` 호환). 디스크 파일 집합·SHA256SUMS·manifest `files`를 서로 대조하고, 덤프 경로 아래 목록 밖 파일(SHA256SUMS에 함께 올린 것 포함)·두 단계 하위·symlink를 막는다. 신뢰 검사가 `db.dir` 안 파일까지 본다. 파일 수는 `MAX_DUMP_FILES`(50,000) 이하여야 한다(`TOO_MANY_FILES`). 정규식이 끝의 줄바꿈을 받지 않는다(`\Z`). 권한·UTF-8이 아닌 파일 이름·모양이 틀린 `source`/`owners` 값은 호출 전체가 아니라 그 artifact만 `unreadable`(`ARTIFACT_UNREADABLE`·`MANIFEST_INVALID`)로 만든다.
- **복원 확인**: 교체 `validating`과 drill이 덤프 TOC의 테이블이 복원본에 모두 있는지 본다 — 빠지면 `RESTORE_INCOMPLETE`(blocking, 서비스 DB 그대로). v2는 파싱한 테이블 수가 `dump.table_count`와 달라도 같은 코드다(TOC 파서가 못 읽을 때 조용히 통과하지 않음). `table_count`는 manifest 필수 키라 확인이 제한되는 경고 경로는 없다.
- **복원 계획 token**: `[dump.sha256, 현재 oid, staging, previous, backup_id, PLAN_TOKEN_VERSION, manifest.json sha256, 정렬한 non-blocking 코드, target.jobs]`. `run_restore_swap`은 token을 검증한 계획의 manifest 객체로 실행한다(다시 읽지 않음). 판 상수 이름 `ENGINE_VERSION`→`PLAN_TOKEN_VERSION`(`db_restore_swap`, 값 `"2"`), manifest의 작성 엔진 판 `BACKUP_ENGINE_VERSION`(`"2"`)과 구분한다.
- **보존 정리**: custom·directory를 한 묶음으로 세고, 크기는 `db.dir` 안까지 센다. 지울 artifact는 `.<id>.deleting`으로 rename한 뒤 지우고 남은 흔적은 다음 정리가 지운다. 한 artifact의 rename·삭제 실패가 정리를 멈추지 않고 `delete_failed`로 보고된다(`freed_bytes`는 실제로 사라진 것만). 지우는 정리는 `tools=`(`PgTools`)로 advisory 역할 잠금도 쥔다. 오래된 `.partial`은 트리 전체 최신 mtime으로 판정하고 기준은 `max(stale_partial_after, 도구 timeout + 1시간)`이다.
- **구현 리뷰 반영**: ① `create_backup`이 덤프 hook(`prepare_output`·`adopt_output`) 뒤 partial 디렉터리 자체의 권한을 `modes.dir_mode`로 다시 맞춘 뒤 manifest를 쓴다(어댑터가 mode를 넓혀도 group/other 쓰기 가능한 artifact가 공개되지 않음, 맞추지 못하면 `ARTIFACT_MODE`). ② `toc_tables`는 공백이 연속하거나 탭이 있는 줄(앞뒤 공백 식별자 `"trail "`)도 이름이 모호하므로 공백 이름처럼 건너뛴다(`table_count`와 복원 확인이 같은 함수라 어긋나지 않음). ③ manifest `duration_ms`는 `type(x) is int`·0 이상만 받고(float·`Infinity`·bool 거절), `json.loads`의 깊은 중첩(`RecursionError`)·거대한 정수(`OverflowError`)도 `MANIFEST_INVALID`로 바뀌어 `list_backups`·`verify_backup`·`gc_backups`가 raw 예외를 내지 않고 그 artifact는 `unreadable`로 보존된다(깨진 artifact 하나가 `create_backup`을 막지 않음). ④ `GcResult.stale_partials`는 오래된 `.partial`과 삭제 중이던 `.deleting` 흔적을 모두 담는다(필드 이름은 그대로, 문서만 명확히).
- 계획 JSON에 `manifest_version`·`dump_format`·`dump_file_count`·`restore_jobs`, 이력 행에 `schema_version`·`dump_format`·`file_count`·`sha256_kind`(선택 필드).
- 새 export: `SCHEMA_VERSION`(이제 2)·`SUPPORTED_SCHEMA_VERSIONS`·`BACKUP_ENGINE_VERSION`·`MAX_DUMP_FILES`·`DUMP_NAME`·`DUMP_DIR_NAME`·`DUMP_FORMATS`·`artifact_files`·`content_digest`·`dump_bytes`·`dump_path`·`toc_tables`·`missing_tables`. `Manifest`에 `schema_version`·`files`·`engine_version`·`requires`·`manifest_sha256`·`sums_sha256` 필드와 `dump_format`·`dump_relpath`·`payload_files` 속성.

### 관리자 사이드바 프로필(#275·#276)

`AdminShell`에 `railService`와 `AdminRailService` 타입을 추가했다. 서비스 지정 시 rail·drawer가 같은 어두운 팔레트와 중립 메뉴 글자를 쓴다. 지정하지 않은 셸의 기본 색조와 브랜드 파생식은 유지한다. 브랜드 rail 안의 위험 버튼은 전용 전경·상태 색을 쓰며 메뉴 아이콘에 `data-slot="app-menu-icon"`을 추가했다. [서비스별 이관과 검사](docs/standards/admin-console.md#ac-7-이관)

### UI(`@kor-travel/ui/backup-restore`·`backup-restore-model`)

- `BackupHistoryTable` 표준 열 `dump_format`(머리글 `형식`, `directory · 파일 N개`, 모르면 빈 칸 표기). 기본 열에는 넣지 않는다.
- `RestorePlanView`가 계획에 형식이 있으면 "덤프" 줄(`directory · 파일 12개 · 병렬 복원 4 · manifest v2`)을 보인다.
- 새 export `backupFormatLabel`·`restorePlanDumpLabel`·`BackupDumpFormat`·`BackupSha256Kind`. `BackupRecord`·`RestorePlan`·`BackupHistoryRow`에 선택 필드(`sha256_kind` 포함).

### Prometheus 경보 공용 도구(추가형)

[T-509](docs/tasks/T-509-prometheus-alerts-map-transport-concierge.md)의 common 몫이다. 모두 추가형이라 채택 전 앱은 영향이 없다. 계약은 [prometheus-alerting](docs/standards/prometheus-alerting.md)(PA-n), 앱별 인계는 T-509.

- 도구 `tools/prometheus_rules_lint.py`와 재사용 workflow `prometheus-rules-check.yml`: 앱 `deploy/prometheus/alerts.yml`을 표준 라이브러리만으로 정적 검사(PRL001~012 — severity·annotation·duration·`$labels` 생존·닫힌 `by` 라벨·job·계산 gauge 짝·pre-init 선언·시험 존재·Dagster run 실패 규칙 금지)하고 운영 Manager 이미지(`prom/prometheus:v2.53.1`)로 `promtool check rules`·`test rules`를 실행한다. 모르는 YAML 구문은 읽지 않고 실패한다.
- 구현 리뷰 반영: 빈 파일·최상위 목록 규칙 파일은 충돌 없이 PRL001로 보고한다. PRL008은 `"`·`'`·백틱 job 선택자를 모두 읽고 부정(`job!=`·`job!~`)을 막으며 `up`은 양(positive) `job=`·`job=~`로 job을 골라야 한다. PRL006은 `ignoring(...)` 라벨을 살아남는 라벨로 세지 않고 `absent(...)`는 인자의 동등 matcher 라벨만 남긴다. PRL011은 시험 파일을 YAML 부분집합으로 읽어(읽지 못하면 실패) 규칙마다 `exp_alerts`가 한 개 이상인 시험이 있어야 하며 `exp_alerts: []`만으로는 시험으로 보지 않는다. workflow는 입력 검증 단계를 checkout 앞으로 옮기고 `promtool` 컨테이너에 `--network none`을 준다.
- Python `kortravelcommon.testing.prometheus`(extra `yaml`): `assert_rules_metrics_exposed`(규칙이 고르는 지표·라벨·`le="1.0"` 리터럴이 실제 `/metrics` 노출에 있는지), `assert_counter_preinitialized`, `run_promtool_check`·`run_promtool_test`(`PROMTOOL_IMAGE`, docker·이미지가 없으면 `SkipTest`).
- Python `kortravelcommon.sync_freshness_metrics`(extra `prometheus`): weather의 `sync_freshness_exposition`·`sync_failing_exposition`·`ktw_metrics_errors_total`을 `prefix` 인자로 일반화했다. 기본 출력은 weather 원본 코드를 실행한 oracle과 바이트 동일하다. 선택 `include_timestamp`가 절대 시각 gauge를 더한다.
- Python `prometheus_http.initialize_closed_labels`(닫힌 라벨 child를 시작 시 0으로 — 첫 사건에도 `increase()` 경보가 울리게)·`status_class`(weather와 같은 정의).
- Python `web.metrics_auth.bearer_metrics_dependency`(extra `web`): 지표 전용 Bearer, 상수 시간 비교, 32자 미만·비ASCII·미설정은 404로 fail-closed.
- 소비 방법은 [consumers §19](docs/architecture/consumers.md#19-prometheus-경보-도구-채택python-190-후보).

### 가림 — scheme 앞에 글자가 붙은 URL 비밀번호

- Python `secret_scrub.redact_url_password`(`SecretScrubber.text`·`scrub_text`·`scrub_structure`도 같다): scheme 앞에 글자가 붙은 URL의 비밀번호를 남기던 것을 고쳤다 — compose 기본값 `${DB_URL:-postgres://u:<pw>@h}`, 붙여 쓴 인자 `psql -dpostgresql://u:<pw>@h/db`, `1postgres://u:<pw>@h`, 32자를 넘는 scheme 꼴 줄 `connection-string-for-primary-db-postgres://u:<pw>@h`(Manager #726 회귀 입력). 일치를 scheme 머리 대신 `://`에서 시작하고 바로 앞 한 글자만 scheme 글자(`[A-Za-z0-9+.-]`)인지 본다. **출력 모양은 그대로**다 — 비밀번호 구간만 `<redacted>`(또는 `replacement`)로 바꾸고 scheme·사용자·host·경로·따옴표는 남긴다. 비밀번호 없는 URL·`scheme://host`·`user@host`는 바뀌지 않고, 다시 가려도 같다. 시작점마다 읽는 구간이 겹치지 않아 선형이다(64 KiB 최악 입력 10종 수 ms). `://` 앞에 scheme 글자가 없는 꼴(`"://u:<pw>@h"`)은 예전처럼 가리지 않는다.
- 운영 콘솔 가림(Python `ops.redaction`·UI `redactText`, 공용 `redaction.json`)은 이 입력들을 이미 `scheme://redacted@host`로 가리므로 규칙·생성 파일은 바꾸지 않았다. 같은 입력과 비밀번호 없는 URL·전자우편 꼴·재가림을 공용 벡터(`tests/ops/redaction_vectors.json`)에 더해 Python·TS가 같은 결과임을 고정했다.
- Manager는 이 버전의 `secret_scrub` 사본으로 갱신하면 `_LEGACY_URL_USERINFO` 보조 규칙을 지울 수 있다([채택](docs/architecture/consumers.md#15-url-비밀번호-가림-보강-채택python-182-후보)).

### 결과 캐시 적재의 SQL을 적재를 맡은 요청에

- Python `web.result_cache.ResultCache`: 합쳐진 적재는 빈 문맥 task에서 돌아 그 SQL 수·시간이 어느 요청 계수에도 잡히지 않았다 — 캐시 miss를 일으킨 요청의 느린 요청 표본이 `sql_count=0`이었다(Geo #705가 `result_cache_load` 표시로 우회). 이제 적재를 시작한 요청이 관측 중이면 적재가 자기 전용 계수로 세고, 끝나면(성공·예외 모두) 문장·SQL 시간·pool·앱 계수를 **한 요청에만** 더한다 — 적재를 시작한 요청, 그 요청이 먼저 떠났으면 끝을 본 첫 대기 요청. 합쳐진 나머지 요청은 SQL 없이 기다린 시간만 받는다. 모두 떠나 적재가 취소되면 마지막으로 떠난 요청이 그때까지 센 만큼을 받는다. 적재는 예전처럼 빈 문맥이다(읽기 마감·앱 `ContextVar`를 물려받지 않는다). 관측 중이 아닌 호출(요청 밖·미들웨어 없음)은 예전과 같이 아무것도 세지 않는다.
- `RequestTiming`에 `cache_loads`·`cache_load_seconds`(넘겨받은 적재 수·벽시계)와 `cache_waits`·`cache_wait_seconds`(다른 요청 몫 적재를 기다린 수·시간) 필드와 `absorb(other)`를 더했다. `ServerTimingMiddleware`의 느린 요청 로그 줄은 이 값이 0이 아닐 때만 끝에 `cache_loads=`·`cache_load_ms=`·`cache_waits=`·`cache_wait_ms=`를 붙인다. `Server-Timing` 헤더는 그대로다.
- 새 모듈 `web.timing_context`: 계수 문맥(`RequestTiming`·`current_timing`·`count`·`observe_engine`·`observe_native_statement`)을 Starlette 없이 import한다. `web.timing`은 같은 객체를 다시 내보내므로 기존 import는 그대로다. 다른 분리 적재(직접 만든 single-flight)용 공개 함수 `detached_context()`·`credit_load(load, seconds)`·`record_load_wait(seconds)`도 여기 있다. core 설치 시험이 `web.timing_context`·`web.result_cache` import 뒤 `starlette`·`fastapi`·`sqlalchemy`가 올라오지 않음을 확인한다.
- **보이는 차이**: 캐시 miss를 일으킨 요청의 표본 `sql_count`·`sql_ms`·`pool_*`·앱 계수가 0에서 적재 값으로 바뀐다(합쳐진 요청은 0 그대로). 이 값으로 SQL 총량을 내는 대시보드는 이제 적재 SQL이 한 번 더해진다(예전엔 빠졌다). Geo는 `result_cache_load` 우회를 지울 수 있다([채택](docs/architecture/consumers.md#16-결과-캐시-적재-sql-귀속-채택python-182-후보)).
- Breaking 없음(공개 export 제거·이름 변경·필수 인자 추가 없음).

### 역할 형식 오류 보고기 공용화

[T-225](docs/tasks/T-225-ui-admin-roles-issue-reporter.md): `useAdminRoles`의 `onIssue`([AC-17](docs/standards/admin-console.md))를 운영 지표로 보내는 보고기를 geo(#707)·PinVi(#919)의 복제본에서 올렸다. 추가만 있다(새 하위 경로·새 모듈·새 상수, 기존 API 변화 없음).

- ui 새 하위 경로 `@kor-travel/ui/admin-roles-issues`(닫힌 어휘 `ADMIN_ROLES_ISSUES`·`AdminRolesIssue`·`isAdminRolesIssue`, React 없음 — `admin-identity`가 같은 상수·타입을 다시 내보낸다)와 `@kor-travel/ui/admin-roles-issue-report`(브라우저 `createAdminRolesIssueReporter({ endpoint })`: beacon 우선·fetch 대체, 같은 origin은 `application/json`·다른 origin은 `text/plain`(CORS 사전 요청 없음), credentials는 URL 비교로 결정, 문서당 같은 묶음 1회, 거절은 재시도하지 않음).
- ui `@kor-travel/ui/admin-metrics`에 서버 처리기 `createAdminRolesIssueMetrics({ prefix, isAllowedOrigin, getSessionKey, recordRequest? })`와 `parseAdminRolesIssueReport`를 더했다. **Origin·세션 검사는 필수 옵션**이다. 검사 순서는 Origin(403) → 세션 키(401) → 본문 512바이트(400) → 형식(400) → 모르는 값은 항목만 dropped → (세션, 종류) 1시간 중복 제거 → 창 상한(세션 5·프로세스 30) → 센다. 단조 시계, `node:crypto` 없음(Edge 안전), 같은 prefix는 `globalThis`에서 카운터·상한 표를 공유한다.
- python `kortravelcommon.admin_roles.ADMIN_ROLES_ISSUES`(UI 어휘와 같음 — 양쪽 시험이 서로의 원문을 읽어 고정)와 새 모듈 `kortravelcommon.web.admin_roles_issues`(extra `web`, Prometheus 없음: `make_admin_roles_issue_router(path, operation_id, subject_guard, allowed_origins, on_report, on_dropped, render_error, …)`·`AdminRolesIssueLimiter`·`parse_admin_roles_issue_report`)·`web.admin_roles_issues_metrics`(extra `prometheus`: `admin_roles_issue_counters(prefix, registry=None)`, (registry, prefix)별 멱등·닫힌 5값 0 초기화). Origin은 허용 목록만 보고(`origins.normalize_origin` 양쪽 정규화, `Sec-Fetch-Site` 거절 없음) 라우트 처리기 앞에서 검사하므로 `subject_guard`의 인증·DB 조회는 허용되지 않은 Origin에서 실행되지 않는다. 본문은 원문 stream 512바이트, Pydantic 모델 없음, 요청 값은 로그에 남기지 않는다.
- **서버 응답 코드가 복제본과 다르다**: 어휘에 없지만 형식이 맞는 `issues` 항목은 400이 아니라 그 항목만 버리고(dropped) 204다(버전 skew 허용 — 목록을 늘릴 때는 서버를 먼저 배포). 같은 (주체, 종류)는 1시간에 한 번만 센다 — 지표 이름·라벨·경보 식은 그대로지만 값의 뜻이 "문서 수"에서 "(주체, 종류)의 시간당 첫 관측 수"가 된다.
- 소비자 교체 전에 알아 둘 것: PinVi는 `subject_guard`로 "서버에 `user` 밖의 역할이 있는 웹 세션"만 통과시켜야 한다(공개 가입 사용자가 경보를 울리지 못하게). weather·Manager는 신뢰 채널이 정해질 때까지 대상이 아니다. [채택](docs/architecture/consumers.md#18-역할-형식-오류-보고기-채택ui-170python-190-후보) · [사용법](docs/architecture/admin-parts.md) · [Python](docs/runbooks/web-layer-adoption.md#4-관리-셸-역할-형식-오류-보고)
- 구현 리뷰 반영: `createAdminRolesIssueReporter`의 `endpoint`는 탭·CR·LF 등 ASCII 제어·공백 문자(`/[\u0000- \u007f]/`)를 어디에도 둘 수 없다 — URL 파서가 이 문자를 조용히 지워 `/\t/evil` 같은 값이 `//evil`로 바뀌는 우회를 막는다(throw).

### Breaking

- **기본 출력이 v2·directory가 됐다**: `create_backup`의 `dump_format` 기본은 `"directory"`이고 `manifest_version` 인자는 없다(판이 하나다). `docker exec` 어댑터처럼 출력 hook을 못 주는 호출자는 `dump_format="custom"`을 **명시**해야 한다(안 하면 `FORMAT_UNSUPPORTED`·`OUTPUT_HOOK_MISSING`).
- **v1 호환을 버렸다**: v1 writer·reader·`table_count` 없는 manifest를 지웠고(manifest 키 `dump.filename`은 `dump.path`로 바뀌었다) `RESTORE_CHECK_LIMITED`·`RESTORE_CHECK_SKIPPED` 경고도 없다. `schema_version != 2`(옛 1 포함)는 `MANIFEST_UNSUPPORTED`로 `unreadable`이고 보존 정리가 지우지 않는다. `SCHEMA_VERSION`은 2, `SUPPORTED_SCHEMA_VERSIONS`는 `(2,)`다. v2의 `dump.sha256`은 형식에 따라 뜻이 다르므로 `BackupRecord.to_json()`에 `sha256_kind`가 생겼다. 모르는 `requires` 값이 있는 manifest는 `MANIFEST_UNSUPPORTED`다.
- `db_restore_swap.ENGINE_VERSION`은 `PLAN_TOKEN_VERSION`으로 이름이 바뀌었다. 복원 계획 token 구성이 바뀌어 이전 엔진이 낸 `plan_digest`로는 실행할 수 없다(`PLAN_CHANGED`).
- `gc_backups`는 지울 때(`dry_run=False`) `tools=`가 필요하다(`TOOL_MISSING`). `GcResult`·`to_json()`에 `delete_failed`가 더해졌다.
- `PgTools`를 직접 구현한 어댑터는 directory 형식을 쓰려면 `dump_directory_to`를 더해야 한다(custom만 쓰면 필요 없음). `LocalPgTools` 하위 클래스는 그대로다. `restore_copy_bytes`·`list_toc`·`restore_from`은 directory에서 디렉터리를 받는다.
- **`check_vendored_copies` 묶음 규칙**: 매니페스트가 `db_backup.py`·`db_restore_swap.py` 중 **한쪽만** 적거나 두 사본을 **서로 다른 디렉터리**에 두거나 사본의 **파일 이름을 바꾸면**(`from .db_backup import …`가 깨진다) 이제 실패한다(exit 1). 소비자 매니페스트가 한 묶음·한 디렉터리·원래 이름을 지키는지 확인한다.
- **`check_trust`가 `TOO_MANY_FILES`를 던질 수 있다**: directory 덤프의 파일 수가 `MAX_DUMP_FILES`를 넘으면 `check_trust`가 `BackupError("TOO_MANY_FILES")`를 낸다(`verify_backup`·`list_backups`는 이를 finding·`unreadable`로 바꾼다). `check_trust`를 직접 부르는 호출자는 `BackupError`를 받아야 한다.
- **UI 예약 필드**: `BackupHistoryRow`가 `schema_version`·`dump_format`·`file_count`·`sha256_kind`를 예약한다 — 같은 이름을 다른 형으로 쓰는 앱 행 타입은 `T extends BackupHistoryRow` 제약에서 컴파일 오류가 난다. `BACKUP_STANDARD_COLUMNS`에 `dump_format`이 더해져 앱 `extraColumns`의 id `dump_format`은 표준 열과 겹쳐 쓰이지 않고 개발·시험에서 `console.error`(console 오류를 실패로 보는 시험 설정에서는 실패)가 난다.
- **T-225 보고기 서버 응답이 복제본과 다르다**(새 API라 1.8.1 대비 깨짐은 아니고, geo·PinVi 복제본을 교체하는 앱에 해당): 어휘에 없지만 형식이 맞는 `issues` 항목은 400이 아니라 그 항목만 버리고(dropped) 204이며, 같은 (주체, 종류)는 1시간에 한 번만 센다 — 지표 이름·라벨·경보 식은 같지만 값의 뜻이 "문서 수"에서 "(주체, 종류)의 시간당 첫 관측 수"가 된다. 새 서버 처리기는 Origin·세션 검사가 필수 옵션이다.
- **보이는 차이**(API 제거·이름 변경은 아니다): 결과 캐시 miss를 일으킨 요청의 느린 요청 표본 `sql_count`·`sql_ms`·`pool_*`·앱 계수가 0에서 적재 값으로 바뀐다(#267). `secret_scrub`은 scheme 앞에 글자가 붙은 URL의 비밀번호도 가린다(#265, 출력 모양은 그대로). Prometheus 경보 도구(#269)는 모두 추가형이다.

### 문서 — 컨테이너 베이스 이미지 권장안(T-510)

- 새 표준 문서 [container-base-images](docs/standards/container-base-images.md): 권장 베이스(Python `3.12-slim-trixie`·Node `26.13.1-trixie-slim`·nginx 안정 줄 alpine·uv digest), digest 고정·갱신 절차, 다단계·non-root·런타임 최소 패키지 원칙, QEMU(arm64) 빌드 가이드, 앱별 현황·개선 항목·도입 순서. **권장안이며 강제하지 않는다**(검사기·`enforce` 없음, versions §2 그대로).

## UI · tokens · toast 1.6.1 · Python 1.8.1 후보

#256(P3 후속·가림 오탐·메뉴 이름·cryptography 범위·identity 역할 fail-closed), #261(백업 이력 표 열), #260(실패 원인 라벨·수집 정지 판정)을 담은 patch다. tokens·toast는 UI 버전이 든 같은 의존성 정책 파일을 담으므로 함께 1.6.1로 올렸다. 값 변경은 없다.

### P3 후속(#252에서 미룬 것)

- Python `ops.models`: 300자 상한 문구 필드(`OpsCatalogJob.description`·`OpsJobAsset.description`·`OpsDependencyStatus.detail`·`OpsFailureChainException.message`·`OpsTickSummary.error_message`·`OpsWorkItemError.message`)를 새 `ShortText` 형으로 묶었다. 모델이 먼저 가리고(`redact_text`) 300자를 넘으면 글자 묶음(결합 부호·ZWJ 이모지·국기·한글 조합형)이나 가림 표식(`[REDACTED]`·`[REDACTED:pii]`) 가운데를 끊지 않는 경계에서 잘라 끝에 `…`를 붙인다. 자른 결과는 다시 가려 바뀌지 않을 때까지 되풀이하므로 재검증해도 값이 같다. 64 KiB를 넘는 원문은 마지막 공백에서 끊어(공백이 없으면 값 전체를 `[REDACTED]`) 경계에 걸친 비밀 조각을 남기지 않는다. 예전에는 앱이 자르지 않은 긴 Dagster 설명이 검증 오류였다. **출력이 바뀐다** — 짧은 값도 가림 규칙을 거친다. 명시적 할당(`session: …`·`token: …`·URL의 `code=` 등 query 값)과 공인 IPv4·전자우편(`[REDACTED:pii]`)은 설명 안에서도 가린다. 앱이 이미 가려 넣던 `detail`·`message`·`error_message`는 대체로 그대로이고, 코드 정의 설명을 가리지 않고 넣던 앱은 표시가 달라질 수 있다. 계약 스냅샷(`maxLength: 300`)과 UI 타입은 그대로다. 함수 `normalize_short_text`도 공개한다.
- ui `createBffHandler`: upstream 리디렉션을 502 `ADMIN_PROXY_UPSTREAM_REDIRECT`로 거절하면 `onUpstream` 관측에 `rejected: "redirect"`가 붙고 `status`는 실제로 보낸 502다(upstream 3xx 원값은 `upstreamStatus`). 예전에는 정상 3xx 응답으로 집계됐다. 타입은 호환되지만(선택 필드 추가) 거절된 리디렉션의 `status` 값이 3xx에서 502로 바뀐다 — `status`로 5xx를 세는 지표는 `rejected`가 있는 관측을 upstream 실패와 따로 센다.
- ui `CursorPager`(page 모드): 키보드로 "다음"을 눌러 마지막 쪽에 닿아 버튼이 비활성되면 초점이 `body`로 떨어지던 것을 고쳤다. 초점이 있는 버튼은 끝에 닿아도 native `disabled` 대신 `aria-disabled`로 잠가 초점이 그 자리에 남고(누름은 무시), 초점이 떠나면 예전처럼 `disabled`가 된다. "처음"도 같다. 초점이 없는 끝 버튼은 예전과 같다.

### 백업 이력 표 — 앱 목록 대체

- ui `BackupHistoryTable`(`@kor-travel/ui/backup-restore`): 각 앱의 지역 백업 목록 표를 지우고 옮길 수 있게 열을 고른다. 새 prop은 모두 선택이다 — `columns`(표준 열·앱 열 순서), 표준 선택 열 `name`(`display_name`, 없으면 `backup_id`)·`profile`·`retention`·`expires_at`·`inventory`(검증됨·불일치·미검증 배지와 `present/total`·`누락 n`), 앱 전용 열 `extraColumns`(`id`·`header`·`cell`·`sortValue`·`firstSortDirection`·`align`·`width`·`className` — 예: Geo 백업 시점 토큰), `headerLabels`(`actions`를 주면 보이는 머리글)·`stateLabels`·`retentionLabels`·`profileLabels`·`inventoryLabels`·`placeholder`·`formatDate`·`loadingText`, 행 선택 `onRowClick`(행 누름·Enter·Space — 동작 칸·portal·칸 안 버튼 누름과 글자 고르기는 제외)·`isRowActive`(`aria-current`)·`getRowLabel`, 선택자 `getRowTestId`·`sortButtonTestId`·`containerTestId`, 표 이름 `caption`, 역할별 경과 시간 목록 `freshnessDisplay="all"`(알림 영역에는 경고할 역할만). extra 열 머리글이 글자가 아니면 `headerLabel`로 이름을 준다. `sortBackupRows`는 셋째 인자 `{ extraColumns, stateLabels }`를 받는다. 새 export `BACKUP_STANDARD_COLUMNS`·`BACKUP_STATE_LABELS`·`BACKUP_RETENTION_LABELS`·`BACKUP_INVENTORY_LABELS`, 형 `BackupExtraColumn`·`BackupStandardColumnId`·`BackupStandardSortKey`·`BackupHeaderLabels`·`BackupStateLabel`·`BackupBadgeTone`·`BackupInventoryLabels`·`BackupSortOptions`. [설계 §8.1](docs/architecture/backup-restore.md#81-앱-목록을-대체하는-열-구성ui-161-후보) · [앱별 열 대응](docs/architecture/consumers.md#13-백업-이력-표로-앱-목록-대체ui-161-후보)
- ui `backup-restore-model`: `BackupHistoryRow`의 `state`·`retention`이 엔진 값 밖의 문자열도 받고(Geo `creating`·`failed`·`deleted`·`expired`), 선택 필드 `display_name`·`profile`·`expires_at`·`inventory`(`BackupInventorySummary`)가 생겼다. 엔진이 만들지 않는 앱 공급 값이라 manifest v1과 Python `BackupRecord.to_json()`은 그대로다(manifest v2는 보류). 새 `BACKUP_UNUSABLE_STATES` — `latestCreatedAt`(신선도)은 `unreadable`에 더해 `creating`·`failed`·`deleted`·`expired`도 최신 백업으로 치지 않는다.
- **보이는 차이**(새 prop 없이): `sortable` 표의 상태 머리글이 정렬 버튼이 된다(`aria-sort="none"`에서 시작, 보이는 이름 순). 본문 칸마다 `data-column`, 동작 칸에 `data-slot="backup-history-actions"`가 붙는다(DOM 스냅숏이 바뀐다). 모르는 상태 문자열이 `constructor` 같은 프로토타입 이름이어도 값 그대로 보인다(예전에는 객체 속성을 읽었다). 역할이 빈 문자열이면 `—`. `latestCreatedAt`이 `creating`·`failed`·`deleted`·`expired` 행을 건너뛰므로 그런 상태만 있는 역할은 `백업 없음`이 된다(엔진 행에는 이런 상태가 없다). 기본 열·순서·문구는 그대로다.
- **형 호환**: 컴파일이 깨질 수 있는 경우 — `BackupHistoryRow["state"]`·`BackupSortKey`가 넓어져 `BackupRecord["state"]`에 대입하거나 `never`로 끝나는 망라 `switch`를 쓰는 앱 코드, 그리고 앱 행 형식이 새 선택 필드 이름(`display_name`·`profile`·`retention`·`expires_at`·`inventory`)을 다른 형으로 이미 쓰고 있으면 `T extends BackupHistoryRow`를 만족하지 않는다(필드 이름을 바꾸거나 행을 옮겨 담는다). 기본 `T = BackupRecord`는 그대로 만족한다.

### 가림 오탐 수정

- 가림 규칙(Python `ops.redaction`·UI `redactText` 공용 `redaction.json`): 인증 scheme 뒤 산문 낱말을 비밀로 가리던 오탐을 고쳤다. 흔한 영어 낱말인 `Basic`·`Token` 뒤 값은 자격 증명 꼴일 때만 가린다(따옴표 값, 16자 이상, 숫자·`_~+/=` 포함, 또는 소문자 뒤 대문자 — 새 규칙 `auth_scheme_word`). `Bearer`·`KakaoAK`는 예전처럼 짧은 값도 가리되 `token`·`auth`·`missing` 같은 산문 낱말은 남긴다. 이제 `"Token refresh job"`·`"token bucket"`·`"Basic profile loader"`·`"missing bearer token"`·한국어 문장 속 같은 낱말은 그대로이고, `Token abc123`·`Basic dXNlcjpwYXNz`·`Bearer abc`·`Authorization: Token …`·따옴표 값 할당·`token: abc`는 계속 가린다. 공용 시험 벡터에 산문 음성·양성 쌍을 더했다.

### 관리자 메뉴 이름

- ui `opsMenuGroups`(`@kor-travel/ui/ops`): 앱 전용 링크 그룹(id `ops-extensions`)의 기본 표시 이름을 설계 용어 "앱 확장 칸"에서 `운영 도구`(`OPS_EXTENSIONS_GROUP_LABEL`)로 바꿨다. 앱은 새 선택 인자 `extensionsLabel`로 자기 이름을 정한다(비었거나 공백뿐이면 기본값, 앞뒤 공백은 걷는다). `buildAdminMenu`는 그룹 이름이 겹치면(도메인 그룹 포함, 앞뒤 공백 무시) 개발·시험(`NODE_ENV !== "production"`)에서 예외를 던진다 — 같은 이름의 목록 두 개는 화면 낭독기에서 구분되지 않는다. 운영 빌드에서는 이름표 실수로 관리 셸을 멈추지 않도록 던지지 않고, `console.error`를 한 번 남긴 뒤 뒤에 오는 그룹 이름에 그룹 id를 덧붙여(`지도 데이터 (ops-extensions)`) 그린다. 그룹 id·순서·링크가 없으면 그룹을 만들지 않는 동작은 그대로다. **보이는 문구가 바뀐다** — 라벨 `앱 확장 칸`을 기대하는 앱 시험·e2e는 고치거나 id로 찾는다. 수집 파이프라인·모니터링·시스템 이름은 그대로다. [채택](docs/architecture/consumers.md#11-앱-전용-메뉴-그룹-이름ui-161-2단계)

### 의존 범위 — cryptography

- Python extra `secrets`: `cryptography` 범위를 `>=44,<48`에서 `>=44,<51`로 넓혔다. 공유 application 정책(`versions.json`)이 50.0.2로 고정해 앱이 `kor-travel-common[secrets]`를 설치하지 못했다(Concierge는 cryptography를 직접 선언해 우회). 개발 lock도 50.0.2로 올렸다. 저장소 시험 `tests/test_common_extras_policy.py`가 본 의존과 모든 extra의 범위가 정책 exact 버전을 품는지 검사한다 — daemon 전용 `daemon-pool`의 SQLAlchemy 2.0.54 고정만 근거와 함께 예외로 둔다.

### 관리자 identity 역할 fail-closed

- ui: identity 응답(`/v1/admin/me` 등)에 `roles`가 없거나 틀리면 관리자 셸 전체가 런타임에 깨지던 것을 고쳤다([AC-17](docs/standards/admin-console.md)). 새 `parseAdminRoles`·`parseAdminIdentity`·`hasAdminRole`·`readAdminIdentityResponse`·`reportAdminRolesIssue`(`./admin-identity`)와 `useAdminRoles`·`AdminRolesNotice`(새 진입점 `./admin-roles-notice`)를 더했다. 형식 오류(없음·`null`·배열 아님·문자열 아닌 값·모르는 역할뿐·64개 초과)는 빈 역할 집합(최소 권한)이고 관리자로 보지 않는다. 모르는 역할 문자열은 버리고 아는 역할만 준다. `AdminRolesNotice`가 `권한 정보를 받지 못했습니다…` 안내와 `다시 시도`를 보이고, `console.warn`(한 번)과 `onIssue` 훅으로 알린다(응답 내용은 남기지 않는다). 401·403은 그대로다. `hasAdminRole`은 파서가 만든 결과 또는 형식 검사를 통과한 배열만 믿는다(응답 본문을 그대로 넘기면 권한 없음). `adminIdentityRoles`·`AdminIdentity`(`rolesStatus` 추가, `권한 확인 불가`)·`opsMenuGroups`·`OpsNavigation`·`useOpsRoleSession`·`opsCapabilitiesKey`는 배열이 아닌 값에 던지지 않는다. **표시가 바뀐다** — `adminIdentityRoles`는 같은 규칙을 써서 앞뒤 공백이 있거나 역할 이름 형식이 아닌 값을 표시하지 않는다(1.6.0은 공백을 지워 표시했다). `adminIdentityRoles(["constructor"])`가 프로토타입 함수를 라벨로 읽던 것과 빈 라벨이 기본 라벨을 가리던 것도 고쳤다. 앱 채택은 [소비자 §11](docs/architecture/consumers.md#12-identity-응답-형식-오류-fail-closed-채택ui-161-후보).

### 실패 원인 라벨·수집 정지 판정

- Python 새 모듈 `failure_cause`: 예외(사슬 포함)에서 **닫힌 어휘**의 원인 라벨을 만든다 — `timeout`·`network`·`rate_limited`·`quota`·`auth`·`invalid_request`·`http_4xx`·`http_5xx`·`upstream_error`·`upstream_empty`·`schema_drift`·`parse`·`config`·`db_transient`·`db_error`·`canceled`·`unknown`, 상태 gauge용 `none`·`partial`·`unclassified`. 예외 메시지·클래스 이름·lib 속성 값은 라벨에 들어가지 않으므로 Prometheus label 기수가 최대 36으로 닫힌다. 판정은 `provider_errors`(한도·형식 변경·HTTP 상태·`failure_kind`)·`pg_errors`(SQLSTATE)와 같은 신호를 쓰고, 무엇이 터져도 `unknown`이다. 취소가 가장 먼저이고, 한도 소진·형식 변경은 앱 선언보다 먼저라 부모 클래스 선언이 형식 변경을 가리지 않는다. 한 번의 판정은 예외를 최대 256개만 본다. 앱은 `CauseLabeler.extend`로 라벨(`[a-z0-9_]{1,32}`, 최대 16개)과 예외 형식·`failure_kind`·SQLSTATE 선언, 규칙 함수, 옛 저장 태그 해석(`legacy_prefix`)을 더한다(검증 실패는 ValueError). 저장 태그 `with_prefix`(`[라벨] 메시지`, 상태 라벨 불가)·`prefix_of`·`failing_cause`가 Weather의 `[서명] 메시지` 방식을 대신한다. `ops.signature`의 해시 서명(dedup 키)은 그대로다.
- Python 새 모듈 `sync_freshness`: 정규 수집의 정지 임계(`StallPolicy` — 기본 최대 tick 간격 × 3, 최소 90분 — 와 `ScheduledDataset`·`from_cron`), 나이 기준 시각 `stalled_since`, 건너뛰는 중 이유 `skipping_reason`(등록 밖 이유는 `other`), 임계가 관측 창보다 짧은지 보는 `validate_stall_window`, 운영 콘솔 상태 `freshness_state`(공용 `FreshnessState` 일곱 값, 연속 실패·다음 예정 시각 선택 입력). Weather 원래 코드를 oracle로 둔 무작위 비교 시험에서 같은 입력에 같은 출력이다.
- 새 기능만 더했다(기존 API 변화 없음). Weather는 `sync_failure.py`·`sync_freshness.py`를 지울 수 있다 — 이때 `ktw_sync_failing`의 cause 값이 `ForestParseError:envelope`꼴에서 `parse`꼴로 바뀌므로 경보 규칙 `cause=~".*SchemaDriftError.*"`를 `cause="schema_drift"`로 같은 배포에서 바꾸고, 배포 전 행은 `legacy_prefix`로 읽어 경보가 끊기지 않게 한다. [설계·어휘·앱별 대응](docs/architecture/failure-cause-labels.md), [채택](docs/architecture/consumers.md#14-실패-원인-라벨수집-정지-판정-채택python-181-후보)

### Breaking

없음. 공개 export 제거·이름 변경과 필수 인자 추가는 없다. 다만 위에 **굵게** 적은 출력·표시·형 변화(`ShortText` 가림·자르기, 메뉴 기본 이름 `운영 도구`, `adminIdentityRoles` 표시 규칙, BFF 리디렉션 관측 `status`, `BackupHistoryTable` 상태 머리글 정렬·`BackupHistoryRow` 형 확장)는 채택 PR에서 시험 기대값과 타입을 확인한다.

## UI · tokens · toast 1.6.0 후보

- 관리 UI 서버 전용 모듈을 추가했다. `admin-session`(HMAC 세션 쿠키·폐기 저장소 계약), `admin-login-limit`(로그인 실패 제한·시도 가드), `admin-auth-audit`(대기 상한이 있는 감사 기록), `admin-request`(신뢰 프록시 IP·Origin/CSRF·본문 상한), `admin-bff`(BFF 프록시)다. 폐기·실패 제한 저장소와 내부 API 경로는 앱이 지정한다. Map·Geo·Weather·Concierge의 기존 세션 쿠키 형식을 유지하므로 같은 비밀·audience·version으로 이관하면 다시 로그인하지 않아도 된다(Transport는 형식이 달라 한 번 재로그인). [사용법과 앱별 이관](docs/architecture/admin-server-session.md)
- 오류 안내(`human-error`·`inline-error`), 관리 부품(`refresh-button`·`wizard-steps`·`issue-list`·`typed-confirm-field`), Next UI 지표(`admin-metrics`·`web-vitals-beacon`), 관리자 표시 포맷(`admin-format`·`admin-lists`) 하위 경로를 추가했다. 오류 코드 사전과 지표 경로 허용 목록은 앱이 주입한다. 새 런타임 의존은 없다. [사용과 채택 메모](docs/architecture/admin-parts.md)
- VWorld 지도 연결부를 공유한다. `@kor-travel/ui/vworld-key`는 실행 시 키 판정과 키 없는 배경, `@kor-travel/ui/map-engine`은 키 공급·엔진 적재·WebGL 확인·로딩/실패 표시·카메라 목표·크기 동기화를 제공한다. 지도 엔진은 앱이 주입하며 common은 엔진에 의존하지 않는다. [사용과 앱 이관](docs/architecture/vworld-map-engine.md)
- 앱 이관 2차 후속 gap(새 prop·variant는 모두 선택이다). 새 prop 없이도 보이는 차이: `formatBytes` 두 곳이 천 단위 쉼표를 넣고 반올림으로 다음 단위에 닿으면 올린다(`8000.0 TB` → `8,000.0 TB`, `999,999 B` → `1.0 MB`), `OpsScreenFallback` 오류 칸이 grid로 바뀌고 오류 문구·다시 시도 버튼이 한 단계 안쪽 div에 들어갔다(`[data-slot=*-error] > span` 선택자는 깨진다), job 상세 소요 막대가 24px 폭으로 넓어지고 가로 스크롤된다, `Badge`에 `data-size`, `OpsMeter`에 `data-width`, `CursorPager`에 `data-mode`가 붙는다. `CursorPager`는 읽는 중(`loading`)에 `disabled` 대신 `aria-disabled`로 잠근다.
  - `badgeVariants`·`Badge`: 상태 variant `success`·`warning`·`info`·`neutral`과 `destructive-tint`(불투명 tint 토큰), `size`(`sm` 기본 20px·`md` 24px)와 `data-size`, `tone="info"`.
  - 운영 UI: `CursorPager` `mode="append"`(더 보기)·`loading`·`loadedCount`·`total`, `FilterBar` 필드 `id`·`testId`와 `hideReset`·`resetTestId`, `OpsScreenFallback` `title`·`detail`(접힌 자세히, 다시 가림), `OpsMeter` `width`·`className`, 정적 로그 목록 `OpsStaticLog`(전체 복사·가림·줄 상한), 상태 레지스트리 앱 domain(`app:<이름>`).
  - `formatBytes(bytes, { base: 1024 })`(KiB)와 천 단위 쉼표(`8,000.0 TB`). 백업 쪽 `formatBytes`도 `{ base: 1000 }`을 받는다.
  - `ResourceBoard`: Prometheus가 불가여도 Docker 컨테이너 목록·메타데이터를 보인다(지표는 "최근 표본 없음"). `opsResourcesSchema`가 `container_id`·`image`·`service`·`status_text`를 버리지 않는다.
  - Dagster 카탈로그 job 설명·시작 방식(`OpsCatalogJob.description`·`triggers` — 열린 문자열 목록), job 상세 asset 설명(`OpsJobAsset.description`, 300자 상한). 계약 스냅샷과 Python 모델에 선택 필드로 더했고 UI는 설명을 `redactText`로 다시 가린다.
  - `createOpsActionAdapter`가 `resolve`(`POST {ops}/actions/{id}/resolve`)와 `history`(`GET {ops}/actions?target_kind=&target_id=`)를 준다 — `ActionHistory`에 그대로 연결한다.
  - job 상세 소요 시간 막대 링크의 누르는 영역을 24px 이상으로 넓혔다(WCAG 2.5.8).
  - `BackupHistoryTable`: 백업 ID 열(`showBackupId`)·머리글 정렬(`sortable`·`defaultSort`)·전체 목록 신선도(`freshnessItems`)·`sizeBase`·`formatSize`·`revisionLabel`, 행 형식 `BackupHistoryRow`(v1 manifest 전제 제거).
  - `createHttpAuthAuditSink` `requestIdIn`(`body` 기본·`header`·`omit`) — 본문 모르는 키를 거부하는 수집 DTO(Geo)용.
  - `usePanelConfirm`: 연 패널에 묶인 확인(동시 요청 거부, `enabled` 거짓·unmount 때 대기 중 확인 취소).
  - `createBffHandler`: 경로별 `timeoutMs` 함수·`dispatchInit`(`dispatcher`·`keepalive`·`priority`만; dispatcher가 리디렉션·중계를 하지 않게 하는 것은 앱 책임이고, 보이는 리디렉션·다른 origin 응답을 502로 막는 검사는 최선 노력), upstream 관측 `onUpstream`, 대상 거절 상태 `targetRejectedStatus`(403·404). 고정 `timeoutMs`가 0·음수·NaN·2^31 이상이면 생성 때 던진다(이전에는 0이 즉시 504).
- 지도 표시 불가 오버레이(`@kor-travel/ui/map-engine`): `MapStatusOverlay`(로딩 `status`·`slowAfterMs` 지연 안내·실패 `alert`, 키 없음·WebGL 미지원·시작 실패·스타일 실패·시간 초과·모르는 코드 문구, 다시 시도와 초점 잇기)와 `vworld-map-web` 1.1.0 `errorFallback`에 바로 넘기는 `mapStatusFallback`·`createMapStatusFallback`(코드별 문구·`onFailure` 기록), 코드 목록 `MAP_STATUS_ERROR_CODES`·`isMapStatusErrorCode`·`isRetryableMapStatusCode`. 엔진 의존은 더하지 않았고 원본 오류·URL·키는 그리지 않는다. 스타일은 `map-engine.css`(`map-status-*`). [사용](docs/architecture/vworld-map-engine.md#지도를-표시할-수-없을-때--errorfallbackvworld-map-web-110-이상) · [채택](docs/architecture/consumers.md#10-지도-표시-불가-오버레이-채택ui-160-2단계)
- build 보조 스크립트 `copy-maplibre-worker.mjs`와 산출물 지도 키 검사 `assert-no-baked-map-key.mjs`를 패키지에 포함한다. 기존 하위 경로와 CSS는 바뀌지 않는다.
- 비밀값 읽기 실패 상태(`@kor-travel/ui/settings`)와 가림 규칙(`redactText`) 변경은 Python과 같은 규칙이라 아래 "함께 들어가는 변경" 절에 적었다.
- 의존성 정책(`dependency-policy.json`·`frontend-dependencies.json`)의 지도 라이브러리 정확 버전을 `vworld-map-web`·`vworld-map-core`·`vworld-map-rn` 1.1.0으로 올렸다(maplibre-vworld-react `34b6b8be140d0256253eb7a631480c52b4ac6de2`, 원장 `frontend-artifacts.json`). 지도 표시 불가 오버레이가 맞춘 판이다. 앱은 vendor 지도 tarball을 1.1.0으로 함께 바꾼다.
- tokens·toast는 같은 의존성 정책 파일을 담으므로 함께 1.6.0으로 올렸다. 값 변경은 없다.

### Breaking

없음. 공개 export·하위 경로·CSS 경로를 지우거나 이름을 바꾸지 않았고 새 prop은 모두 선택이다. 다만 다음 출력·마크업은 바뀌므로 채택 PR에서 시험 기대값과 선택자를 확인한다.

- `redactText` 출력: 따옴표 값은 따옴표를 남기고 안만 가린다, UUID 속 숫자 묶음을 전화번호로 가리지 않는다, 16진 글자에 붙은 번호는 남긴다.
- `formatBytes` 천 단위 쉼표·단위 올림, `OpsScreenFallback` 오류 칸 구조(`[data-slot=*-error] > span` 선택자), `CursorPager`가 읽는 중 `aria-disabled`로 잠근다.

## Python 1.8.0 후보

### Python·도구 — 공용화 2차 후속 gap(앱 이관에서 나온 것)

- `yaml_strict.load_strict`가 파일 객체(text·binary)를 받는다. 예전에는 TAB 검사가 스트림을 끝까지 읽어 파서가 빈 문서(`None`)를 돌려줬다.
- 가림(`ops.redaction` 규칙 JSON·Python, UI `redactText`는 같은 규칙으로 UI 다음 판에 함께 나간다): query 값 안 TAB 뒤 꼬리(`?key=AB<TAB>…&n=1`, 꼬리 바로 뒤에 `&이름=`이 올 때만 — TAB 구분 로그 열은 남긴다), 따옴표 값은 따옴표를 남기고 안만 가린다(JSON 비밀 키의 값이 `"[REDACTED]"` — 예전에는 따옴표까지 지워 JSON 줄이 깨졌다; `\'` escape·JSON-in-JSON·빈 따옴표 뒤 값 포함), 따옴표 없는 값이 JSON escape의 `\`를 삼키지 않는다, `token` 뒤 공백·`=` 할당(스킴 규칙이 `=`를 값으로 먹어 비밀이 새던 문제), 맨 `key=`·`sig=`(줄 머리·공백·`,[({:"'` 뒤의 따옴표 값 또는 16자 이상 불투명 토큰), Telegram bot token id 6~12자리·`bot` 접두 30자 이상, percent-encoding된 중첩 query 이름(`%3Ftoken%3D…`·`%253F…`·`%3B`, 정본 키 목록 전부), IPv4 대역 표기(`x.y.z.0/nn`)는 다시 가리지 않는다. **출력이 바뀐다** — 따옴표 값 기대값을 고정한 앱 시험은 갱신한다. 규칙 JSON에 `post_text` 패턴(나눠 가린 뒤 전체 텍스트에 한 번 더)이 생겼다.
- `pg_advisory`: 모든 잠금 함수에 `shared=True`(공유 advisory lock, Geo `cross_process_lock(shared=True)` 대체). `release_session_advisory_lock`은 잡을 때와 같은 `shared`를 받는다.
- `ops.cursor.CursorCodec(..., max_lengths={종류: 상한})`와 `max_length(kind)`. 기본 2048·`ops.logs` 5120은 그대로이고, 상한을 정한 종류만 `encode`가 넘치면 `ValueError`. 상한은 64~8192.
- DB 일시 장애 SQLSTATE 표를 `pg_errors` 하나로 모았다(`CONNECTION_LOSS_SQLSTATES`·`RETRYABLE_CONTENTION_SQLSTATES`·`is_transient_sqlstate`). `web.db_errors` 값은 그대로이고, `provider_errors.pg_verdict`는 `53300`(접속 수 초과)을 TRANSIENT로, `08P01`을 판정 없음(None)으로 바꿨다.
- 고아 Dagster run 단일 닫기: code server heartbeat의 `reap_orphan_runs`와 `native_incarnation_recovery_sensor`가 `dagster_recovery.close_orphan_run`(결과까지 보려면 `close_orphan_run_outcome`) 하나로 닫는다 — run별 PostgreSQL advisory lock(기다리지 않음) + 다시 읽기로 같은 run에 실패 이벤트가 두 번 쌓이지 않는다. 다른 정산기가 잠금을 쥔 run이 있으면 reaper는 예외로 끝나 5분 뒤 다시 본다. [결정 기록](docs/architecture/dagster-orphan-runs.md)
- Telegram: `TelegramAlerter`·`TelegramOutboxSender`에 `api_base`(자체 Bot API 서버·relay, 검사 `telegram_api_base` — 평문 http는 loopback·사설 IP·점 없는 서비스 이름만 — 점 있는 공인 host의 http(`http://telegram.test` 같은 시험 base 포함)는 이제 거절된다; 잘못된 값은 생성자에서 `ValueError`, `telegram_request`·`telegram_send_message`에서는 오류 코드 `TELEGRAM_BAD_API_BASE`), 원장 없이 보내는 `TelegramAlerter.send_text`(UTF-16 4096 단위로 자름). httpx 요청 로그의 토큰 가림이 host와 무관하게 `/bot<id>:<토큰>`을 가린다.
- `kortravelcommon.secret_scrub`(표준 라이브러리만, Manager 원천 PV-256): 환경·`.env`에 실제로 있는 비밀 값과 변형(SQL `''`·JSON escape·percent-encoding 대·소문자), 겹친 비밀의 합친 구간, URL userinfo 비밀번호(빈 사용자 이름 포함)를 가린다. 구조는 문자열 키·bytes·set도 본다. `.env` 읽기는 앱이 한다.
- 도구: `redaction-check.yml` `changed-only`의 merge-base 비교 경로(정책 그대로면 바뀐 파일만, 정책이 바뀌면 전체, scope에 바뀐 파일이 없으면 통과)를 workflow 본문 그대로 실행하는 시험을 더했다. task 원장 템플릿 `templates/task-ledger/transport.toml`·`weather.toml`(굵게·backtick ID). 조각 도구 채택 시 필수 검사 이름 확인 절차를 [채택 절차](docs/runbooks/repo-tooling.md#2-문서-조각--toolsfragmentspy)에 적었다.

- `ops.store.store_patch_downgrade_sql(cfg)`: 1.7.0 `store_patch_sql` 단계(운영자 확정 열·제약·`ops_action_target_idx`·감사 보호 함수)를 되돌려 dev10~1.6 모양으로 돌린다 — 앱 migration downgrade용, 앱을 내린 뒤 실행한다. dev10 열(`resolved_by`·`resolved_request_id`)은 남긴다 — 이전 revision이 dev10~1.6 모양일 때만 정확한 역연산이고, dev8·dev9에서 한 번에 1.7.0으로 올린 앱은 dev10 열·정비 UPDATE 권한을 직접 걷어낸다. 운영자 확정 행(`resolved_by = 'operator'`)이 있으면 감사 기록을 잃으므로 `object_not_in_prerequisite_state`(55000)로 거절한다. 첫 문장이 `ops_action`을 잠그므로 한 트랜잭션에서 실행한다.

### Python — 웹 계층(extra `web`·`geoip`)

- Python `web` extra를 추가했다. RFC 7807 problem의 `code`·`Retry-After`, 응답 시작 전 일시 DB 오류의 503 변환, handler 전체 상한과 요청 읽기 마감(문장 상한·pool 대기 축소)을 공유한다. [채택 가이드](docs/runbooks/web-layer-adoption.md)
- `web`에 공개 API 동시성 입장 제한, 여러 worker가 나누는 고정 창 요청 수 제한, 기본 보안 헤더, 신뢰 proxy 뒤 client IP와 대한민국 IP 게이트(새 extra `geoip`)를 더했다.
- `web`에 내용 기반 ETag와 본문 읽기 전 304, worker thread 직렬화·gzip, `Server-Timing`과 느린 요청 로그, release로 키를 나누는 결과 캐시, 기동 warmup과 `/ready` 상태를 더했다.

### Python — 실패 판정·재시도·회로·잠금·입장 제한·감시

- provider·외부 HTTP 실패 판정(`provider_errors`): Map·PinVi·Concierge가 따로 두던 일시 오류·일일 한도·원천 형식 변경 판정을 앱이 provider 목록을 주입하는 정책 하나로 합친다. DB 오류는 `pg_verdict`가 SQLSTATE로 판정한다. 표준 라이브러리만으로 import된다(httpx는 있으면 쓴다).
- `dagster_retry.fail_fast_on_terminal`·`terminal_failure`: 한도 소진·형식 변경을 `Failure(allow_retries=False)`로 바꿔 asset 재시도 정책을 건너뛴다.
- 회로 차단기(`circuit.TransportCircuit`, PinVi 원천)와 HTTP 라이브러리와 무관한 유한 재시도(`retrying.call_with_retries`·`acall_with_retries`)를 추가한다.
- `ops.calllog`의 `target`에 요청을 받는 함수를 줄 수 있다. `host_target(...)`은 요청 host로 대상 이름을 정한다(한 client로 여러 원천을 부르는 Concierge). 기존 문자열 인자는 그대로다.
- [앱별 이관 기준](docs/evidence/ops-followup/provider-errors.md)
- PostgreSQL advisory lock과 CLI mutex(`pg_advisory`): Map·Geo·Concierge의 helper를 합친다. 문자열 키는 Map과, namespace 키는 Geo와 같은 정수를 만든다. 획득·본문이 실패·취소되거나 해제가 실패하면 연결을 폐기해(Map `connection_advisory_lock` 규칙) lock을 쥔 연결이 pool로 돌아가지 않게 한다. session은 연결에 묶인 것만 받는다.
- 나가는 호출 입장 제한(`outbound_rate`): Concierge Gemini 제한기를 키별 DB 행의 RPM·TPM·RPD 판정으로 일반화한다(`rate_state_ddl`, `PgRateLimiter`, 순수 판정 `admit`).
- Linux 자식 프로세스 감시자(`process_guard`): Concierge 감시자를 옮겨 메모리·시간 상한과 부모 사망 시 process group 회수를 공유한다. 자식 환경 변수 이름은 `KT_PROCESS_GUARD_PID`다.
- [앱별 이관 기준](docs/evidence/ops-followup/lock-rate-guard.md)

### Python — Dagster 운영 패턴·진단·수집 품질 게이트

- Dagster 운영 패턴을 공유한다. 배포 pause 등으로 빠진 정규 tick만 다시 실행하는 보충 schedule, 살아 있는 앞 실행과 겹친 실행을 실패 대신 기록된 건너뜀으로 끝내는 경계, 짧은 작업 몫의 실행 슬롯을 남기는 tag, 프로세스 간 provider 동시성·메모리 예약, code location·소유 tag로 실행 조회를 좁히는 filter를 추가한다. [적용 가이드 §21](docs/runbooks/dagster-adoption.md#21-놓친-tick-보충겹침-skip예약-슬롯프로세스-슬롯run-조회-범위)
- Dagster 진단 도구를 공유한다. 증명된 만료 compute log만 지우는 보존 sweep, 진척 신호 없이 멈춘 asyncio 블록의 task 스택 경고, 배포 세대가 run을 실제로 완주하는지 재는 게이트와 일하지 않는 탐침 job, 공용 plane의 location별 tick 정지 판정을 추가한다. [적용 가이드 §22](docs/runbooks/dagster-adoption.md#22-compute-log-보존asyncio-정체-진단run-완주-게이트tick-정지-판정)
- 수집 품질 게이트를 공유한다. 배치 필드 채움률을 직전 기준선과 비교해 전부 비거나 급감한 필드를 알리고, 원천 응답의 모든 행에서 사라진 필드를 형식 변경으로 판정해 비밀값 없이 기록하며, 지역 힌트와 확정 주소의 시도 불일치를 잡는다. [사용법](packages/py/kor-travel-common/README.md#수집-품질-게이트)

### Breaking

없음. 공개 함수·클래스를 지우거나 시그니처를 바꾸지 않았고 새 의존은 선택 extra(`secrets`)뿐이다. 다만 다음 동작은 바뀌므로 채택 PR에서 확인한다.

- 가림 출력(`ops.redaction`): 위 UI와 같은 변화.
- `provider_errors.pg_verdict`: `53300`은 TRANSIENT, `08P01`은 판정 없음(None).
- Telegram `api_base` 검사: 점 있는 공인 host의 평문 http를 거절한다.

## UI 1.6.0 · Python 1.8.0에 함께 들어가는 변경

### 저장소 공용 도구

- 저장소 공용 도구: 문서 조각 검사·접기(`tools/fragments.py`)와 common 모듈 사본 대조(`tools/check_vendored_copies.py`)를 추가하고, 운영 정보 가림까지 세 가지를 재사용 workflow로 제공한다. 일곱 소비자의 설정 템플릿과 [채택 절차](docs/runbooks/repo-tooling.md)를 함께 둔다.
- task 원장 검사·archive 분리(`tools/task_ledger.py`), alembic 규약 검사(`tools/alembic_lint.py`), 소스 변경의 조각 요구 훅(`tools/check_journal_update.py`)을 추가하고 앞의 둘을 재사용 workflow로 제공한다.

### Python — provider 비밀값 암호화(extra `secrets`)

- `kortravelcommon.secrets`를 추가했다. 관리 화면에서 쓴 provider 비밀값을 Fernet으로 암호화해 저장한다([AC-16](docs/standards/admin-console.md#3-provider-비밀값-저장)). key 변수는 `<앱 접두>CREDENTIAL_ENCRYPTION_KEY`(`credential_key_env_name`)이고 값은 쉼표로 구분한 key 목록이다 — 첫 key로 암호화하고 모든 key로 복호화한다(`MultiFernet`). `SecretCipher.from_env(prefix, required=…)`(프로세스 환경)·`SecretCipher.from_value(value, required=…)`(설정 모델 값)는 key가 없으면 `required=False`일 때 `None`, `True`일 때 `SecretKeyMissing`이고, 빈 항목·중복·형식이 틀린 key는 언제나 `SecretKeyInvalid`다. key 교체는 네 단계다(새 key를 뒤에 더해 배포 → 앞으로 옮겨 배포 → `rotate` → 옛 key 제거). `encrypt`·`decrypt`·`rotate`, 복호화 실패는 `SecretDecryptError`(공통 기반 `SecretCipherError`). 오류 메시지·`repr`에는 평문·암호문·key가 없다.
- 설정 API 계약 상수 `SECRET_KEY_MISSING`(problem `code`)·`SECRET_KEY_MISSING_STATUS`(503)와 FastAPI용 `secret_key_missing_problem()`을 둔다. key가 없으면 쓰기만 503이고 읽기·상태는 응답한다.
- `cryptography`는 새 선택 extra `secrets`로만 설치한다(core 의존 없음, import 시 읽지 않음). `admin_roles.env_prefix`(접두 검사)를 공개했다. Weather 원천(PV-255).
- 저장한 값을 읽을 수 없는 상태(transport #422 채택에서 나온 빈틈): `settings.SecretStatus`에 선택 필드 `error`(`"SECRET_KEY_MISSING"`·`"SECRET_DECRYPT_FAILED"`), 상수 `secrets.SECRET_DECRYPT_FAILED`, 상태를 만드는 `SecretStatus.unreadable(error, *, hint=None)`(문자열 또는 `SecretKeyMissing`·`SecretDecryptError`; 값·암호문은 싣지 않고 따로 저장한 짧은 힌트만 — `length`(기본 4)보다 긴 힌트는 원문으로 보고 `ValueError`)을 더했다. `error`가 없으면 `to_dict()`는 예전과 같은 `{configured, hint}`다. 상태 응답은 500도 env 대체도 아닌 이 상태다([AC-16](docs/standards/admin-console.md#3-provider-비밀값-저장)).
- UI `@kor-travel/ui/settings`: `SecretStatus.error`·`SecretStatusError`·`SECRET_STATUS_ERRORS`, 응답 검사 `secretStatusSchema`(zod, `error` 없는 이전 응답 통과), `secretStatusState`·`secretStatusErrorMessage`. `SecretStatusBadge`는 `읽을 수 없음`(`data-state=error`), `SecretField`·`SecretSettingsForm`은 그 필드를 읽기 전용으로 두고 이유(key 미설정·지금 key로 복호화 불가)를 보이며 저장에 넣지 않는다.

### Python · UI — 전화번호 가림이 UUID를 깨던 문제

- `redaction.json`의 `phone_kr_mobile`·`phone_kr_landline`이 앞뒤가 16진 글자(0-9·A-F·a-f)가 아닐 때만 맞는다(`+82` 꼴은 앞이 숫자일 때만 제외). 예전에는 UUID 속 숫자 묶음(`…d068-5354-4051…`, `00000a02-1234-4123-…`)을 전화번호로 읽어 Dagster run_id·요청 ID 일부를 `[REDACTED:pii]`로 바꿨다(운영 동작 `effect`의 run_id 일부). 이제 UUID(대·소문자, 하이픈 유무)는 그대로 남는다. 한글·밑줄·기호·공백·JSON escape(`\n010-…`)·16진이 아닌 영문자(`Tel010-…`·`HP010…`·`…5678x`) 옆 전화번호는 예전처럼 가린다. 16진 글자에 붙은 번호(`ab02-123-4567`·`…5678ef`·URL 인코딩 `tel%3A010…`·`…5678ext`)는 식별자로 보고 남긴다 — 예전에는 가렸던 꼴이다. 전화번호 말고 숫자 패턴(주민등록번호·카드·사업자 번호)은 공용 규칙에 없다.
- Python과 UI(`redactText`)를 함께 올린다. UUID가 가려진 결과를 시험으로 고정한 앱은 기대값을 갱신한다.

### Python · UI — 가림 후속(리뷰)

- 가림 후속(리뷰): 세션 규칙은 상태 단어(`closed`·`rollback`·`expired`·`none` 등)를 값으로 보지 않는다. OAuth `state`는 OAuth 경로이거나 같은 query·fragment에 `code`·`id_token`·`access_token`·`error`·`session_state`가 있을 때만 가린다(`/api/redirect?state=FAILED`·`#state=running`은 보존). URL 밖 맨 `&code=`는 값이 1~10자리 숫자(행정 코드)면 남긴다 — 인가 코드·`key`·`sig`는 폼 본문에서도 가린다. Python·UI를 함께 올린다.

## UI · tokens · toast 1.5.0 후보

- `@kor-travel/ui/settings`: 관리 화면 설정 구역(`SettingsSection`), 쓰기 전용 비밀값(`SecretStatusBadge`·`SecretField`·`SecretSettingsForm`), 로그인 기록(`AuthEventTable`), 공개 API 키 발급·폐기(`PublicApiKeyPanel`, 기본 문구 `랜덤 생성`)를 추가했다. 저장과 전송은 앱 어댑터가 맡는다.
- `@kor-travel/ui/admin-identity`·`./admin-menu`: rail 하단 계정·권한 표시(`AdminIdentity`, `adminIdentityRoles`, `ADMIN_ROLE_LABELS`)와 표준 그룹 순서·시스템 항목 이름(`buildAdminMenu`)을 추가했다.
- `AdminShell railTone`: `brand`를 켜면 rail·drawer가 각 앱 브랜드 색상에서 만든 어두운 면이 되고(값 조정은 `--kt-rail-*`), 그 범위에서 `kt-` 표면·글자·테두리·포커스 토큰과 shadcn alias를 다시 계산한다. 기본값은 1.4.0과 같은 `surface`라 화면은 바뀌지 않는다. 각 앱은 rail 안 앱 고유 토큰을 옮긴 뒤 켠다. 다음 minor에서 기본값을 `brand`로 바꿀 때는 파괴 항목으로 다룬다.
- tokens·toast는 같은 의존성 정책 파일을 담으므로 함께 1.5.0으로 올렸다. 값 변경은 없다.
- [설계와 이관](docs/architecture/shared-admin-settings.md) · [메뉴·역할 규칙](docs/standards/admin-console.md) · [UI 계약 §4.9](docs/standards/ui-contract.md)

### Breaking

없음. 새 export와 선택 prop만 더했다.

## Python 1.7.0 후보

- `kortravelcommon.settings`: `SecretStatus`·`secret_hint`·`redact_secrets`(운영 콘솔 가림 규칙 기반, `[REDACTED]`)·`AuthEventRecord`를 추가했다.
- `kortravelcommon.admin_roles`([ADR-024](docs/adr/024-admin-baseline-roles-menu-and-settings-sections.md)): 기준 역할 `viewer`·`operator`·`admin`과 위계(`has_role`·`expand_roles`), 역할 환경 변수(`roles_env_name`·`parse_session_roles`, 없으면 `admin`), OpenAPI M8.1 헤더 이름(`roles_header_name`·`actor_header_name`)과 헤더 해석(`parse_roles_header`, 없으면 fail-closed), 표시 라벨(`role_labels`)을 추가했다.

## UI 1.5.0 · Python 1.7.0에 함께 들어가는 main 변경

### py

- 운영 콘솔 화면 동등성(Map·PinVi 옛 운영 화면 대비, [공백 대조표와 이관 할 일](docs/architecture/ops-console-parity.md)): 동작 매개변수 명세(`OpsActionParam`, 서버 검사 `ops.action_params`)·동작 대상 재정의, 표준 동작 추가(`sensor.reset`·`schedule.set_cron`·`schedule.clear_cron`·`request.create`·`request.cancel`·`request.dispatch`·`dataset.policy_update`)와 앱 확장 동작(`x.<app>.<name>`, `build_action_router(extra_tiers=)`), `request.create`·`dataset.refresh` dry-run을 router가 실제로 받도록 고쳤다(지금까지 늘 `DRY_RUN_UNSUPPORTED`).
- router가 매개변수 명세를 직접 검사한다(`param_specs`). 같은 대상에 충돌하는 결과 미상 동작이 있으면 새 실제 동작을 409 `TARGET_UNRESOLVED`로 막을 수 있다(`unresolved_conflicts`, opt-in, 스케줄 규칙 `UNRESOLVED_SAME_SCHEDULE`). 권한 숨김 앱은 `denied_status=404`.
- 대상별 감사 이력 `GET {ops}/actions?target_kind=&target_id=`(`history_cursor`)과 결과 미상 운영자 확정 `POST {ops}/actions/{id}/resolve`(본문 `actor`로 다른 운영자의 요청도 확정)를 더했다. dry-run 감사 행은 tier 0으로 남는다. **`ops_action`에 열·색인·제약이 늘어 앱은 배포 전 `store_patch_sql(cfg)` migration을 실행해야 한다.**
- `DagsterActions`가 `schedule.reset`·`sensor.reset`·`location.reload`·`job.launch`(앱이 허용한 job만, `launchIdempotentRun` 제출 키로 중복 방지)를 실행한다. 실행기는 `ops.context.action_id_var`로 동작 키를 받는다.
- 계약 모델: 작업 단위 `OpsWorkItem*`, 데이터셋 상세·정책 문서 `OpsDatasetDetail`·`OpsPolicyDocument`, 앱 상태 패널 `OpsStatusPanel*`, 감사 이력 `OpsActionHistory`, 스케줄 cron override 필드, 카탈로그 등록부 비교·Dagster 버전, 의존성 표시 이름·지연, 컨테이너 이미지·서비스. 모두 additive.
- 공용 읽기 router `build_ops_read_router(OpsReaders(...))` — 설계 §4.1 읽기 경로의 envelope·cursor 오류·권한을 맞추고 조회 몸체는 앱 reader가 쥔다.

### ui

- 확인 대화가 서버 매개변수 명세대로 입력 칸을 그리고(`OpsParamsFields`, 조건부 표시·연쇄 선택지·cron·목록), 서버 `target`이 행 대상보다 우선한다. 결과 확정 뒤 내용(`renderOutcome`)을 붙일 수 있다.
- 동작 상태 저장소를 `sessionStorage`에 지속할 수 있다(`createOpsActionStateStore({ storage, namespace, owner })`, 로그아웃 때 `clearOpsActionStorage`) — 결과 미상 요청이 새로고침 뒤에도 같은 키·본문으로만 다시 간다. 입력 명세가 있는 동작의 미리보기는 실행 대화 안에서 같은 입력으로 하고, 결과 미상이면 버튼 옆에서 운영자 확인 처리(`OpsActionHandlers.resolve`)를 연다.
- 새 화면 부품: `ActionHistory`(감사 이력·운영자 확정), `WorkItemList`·`WorkItemDetail`, `DatasetDetail`·`PolicyEditor`(revision 충돌 시 초안 유지·rebase), `OpsStatusPanels`. `ScheduleBoard`(cron override·tick 오류·행 선택), `DatasetFreshness`(차원 열·다음 실행·이슈·검색·상태 필터·요약·행 선택), `DagsterCatalog`(등록부 비교·Dagster 버전), `DependencyHealthList`(이름·지연), `ResourceBoard`(컨테이너 이미지·서비스)를 넓혔다. 상태 레지스트리에 `work_item`·`panel` domain, freshness `never_run`·`disabled`. **`OpsFreshnessState`·Python `FreshnessState`에 값 두 개가 늘어 앱의 전수 `switch`는 타입 검사에서 걸린다 — 채택 PR에서 두 값을 처리한다.**

### Python · UI — DB 백업·복원과 outbox

- Python `db_backup`·`db_restore_swap`: DB 하나 단위의 백업(manifest v1·SHA256SUMS)·검증(quick·toc·drill)·보존 정리와 복원 hot-swap(staging 복원 → DB 수준 속성 이월 → 쓰기 정지 → 한 transaction rename → 확인 → 자동 되돌림·latch 해소)을 추가한다. 표준 라이브러리만 써서 Manager가 SHA 고정 사본으로 쓸 수 있다. [설계](docs/architecture/backup-restore.md). 기존 API는 바뀌지 않는다.
- Python `ops.outbox`: 범용 메시지 outbox(적재·채널·수신자 전송 한도·공정성·건별 lease·멈춤 때 예약 반환·재시도·보존 정리)와 Telegram 전송기를 추가한다. 운영 경보 전송량과 채널 예산을 나눌 수 있다. [설계](docs/architecture/ops-outbox.md). 새 표는 `outbox_upgrade_sql(cfg)`로 만든다. 기존 API는 바뀌지 않는다.
- UI `backup-restore`·`backup-restore-model`: DB 백업 이력 표(신선도 경고), 복원 계획 보기, 복원 hot-swap 대화(사유·정확 문구, 실행 중 닫기 잠금, 2초 진행 조회, 조회 실패 시 "확인 불가")와 단계 목록을 추가한다. Python `db_backup`·`db_restore_swap` JSON과 같은 형식이다. [설계 §8](docs/architecture/backup-restore.md#8-관리-ui-계약). 기존 export는 바뀌지 않는다.

### frontend guard — npm 캐시

- 재사용 `frontend-consumer-guard.yml`이 중앙 검사 환경(`common/package-lock.json`)의 npm 내려받기를 `actions/setup-node` 캐시로 저장한다. 입력·출력·실패 조건은 같다. 호출 저장소의 Actions cache를 쓰고 post-job 캐시 단계가 생기며, 이 판 이후의 `common-ref`로 올린 소비자부터 적용된다.

### Python · UI — 운영 가림 규칙 보강

- `redaction.json`에 PinVi·Geo가 따로 두던 규칙과 리뷰에서 찾은 누출 꼴을 옮겼다.
  - `(Proxy-)Authorization:` 값 전체(알려진 스킴 단어 `Bearer`·`Digest`·`NTLM`·`Negotiate`·`AWS4-HMAC-SHA256`·`ApiKey`·`SharedKey` 등은 남기고 자격 증명은 줄 끝 또는 닫는 따옴표까지). `missing`·`required`·`invalid` 같은 상태 단어와 `null`·객체는 그대로 둔다. 스킴 값의 따옴표·전각 공백(`Bearer 'x'`·`Bearer\u2003x`)·`Basic:`도 가린다.
  - `(Set-)Cookie:` 값 전체, 이름이 `session`·`sessionid`·`session_id`·`sessid`·`.sid`로 끝나는 쿠키·할당(`ASP.NET_SessionId`·`connect.sid`·`laravel_session`·`"jsessionid":"…"`), 경로·query 덩어리 안의 `;sid=`·`;key=`(맨 텍스트 `a=1;key=nightly`는 제외).
  - Telegram bot token은 실제 모양만(8~10자리 id + 35자, 맨 꼴은 `AA`로 시작하거나 `bot` 접두, `%3A`·`%253A` 포함).
  - OAuth `state`: `callback`·`authorize`·`oauth2/code`·`oauth2/…/auth`·`(oauth|sso|auth|login)/redirect` 경로의 query·fragment, 또는 같은 query·fragment에 `code`·`id_token`·`access_token`·`error`·`session_state`가 있을 때(`&amp;state=` 포함).
  - query 이름 정확 일치에 `sig`·`licensekey`·`clientkey`·`consumerkey`·`subscriptionkey`·`masterkey`·`signingkey`·`encryptionkey`를 더했다. 이름은 영숫자만 비교한다(`key%20`·`key[]`).
  - `secret_assignment`: escape된 JSON(`{\"password\": \"x\"}`), `passphrase`·`crtfckey`·`confmkey`·`subscription-key`·`license-key`·`client-key`.
- scheme 없는 맨 query(`?key=…`·`a?key=…`)와 `what?/v1/x?key=…`, 비밀이 아닌 매개변수 값 안의 중첩 query(`next=https://y/q?key=…`·`a=1?key=…`, 깊이 8 넘으면 값 전체)와 `;` 구분 매개변수(`a=1;code=…`), URL 밖·HTML/JSON escape 구분자 뒤 매개변수(`q=a b&key=…`·`&amp;code=`·`\u0026key=`)를 가린다. 맨 query는 이름 규칙만 쓴다.
- 상대 URL 값은 `)]}`에서 끊지 않는다(꼬리 누출 방지). 이미 가린 `[REDACTED]`는 다시 가리지 않는다.
- 이름 끝말 규칙(`*key`)은 공용에 두지 않는다 — `target_key`·`job_key`·`sortKey`·`Idempotency-Key` 같은 비밀 아닌 식별자를 보호한다. 필요한 앱은 Python `Redactor(extra_query_suffixes=…)`로 더한다(UI에는 없다).
- 가림 출력이 넓어진다. Python과 UI(`redactText`)는 같은 규칙으로 함께 올려야 한다. 가림 결과 문자열을 시험으로 고정한 앱은 기대값을 갱신한다.

### Python — 작은 프리미티브 승격

- 작은 프리미티브를 승격한다: 중복 키를 거부하는 YAML 로더(`yaml_strict`, extra `yaml`), 상태 파일 원자적 쓰기(`secure_state_file`), cron 주기 유도(`cron_period`), PostgreSQL 일별 파티션 보존과 시간 GUC(`pg_partitions`·`pg_guc`, extra `pg`), 감사 hash 사슬(`hash_chain`), 개인정보 가림(`pii_masking`). 기존 API는 바뀌지 않는다. [앱별 이관 기준](docs/evidence/ops-followup/py-primitives.md)

## 프런트엔드 1.4.0 후보

- 공용 운영시간 편집기를 추가했다. 요일별 영업과 휴무, 24시간, 휴게 시간, 익일 마감, 일부만 확인한 일정을 PC와 모바일에서 편집한다.
- 날짜별 예외와 출처는 보존한다. 겹친 구간과 저장할 수 없는 값이 있으면 오류를 알린다.

## Python 1.6.0 후보

- 웹 검색 추천마다 공식 목록의 이름과 일치하는지 표시한다. 목록에서 확인되지 않은 항목도 별도로 전달할 수 있다.

## Python 1.5.1 후보

- 검색 후보에 큰따옴표나 역슬래시 등이 있으면 요청 내부 식별자로 대응시켜 JSON 스키마 거부를 방지한다. 응답은 입력 후보의 이름으로 되돌린다.

## Python 1.5.0 후보

- 연관된 두 후보 목록을 한 번에 검색할 수 있다. 목록별로 허용한 이름만 반환하고 검색 횟수 상한을 공유한다. 단일 목록 API는 유지한다.

## Python 1.4.0 후보

- 기존 AI 조사 본문 계약을 유지하고 국내 웹 검색으로 후보 이름만 고르는 [선택 API](docs/evidence/ops-followup/search-choices.md)를 추가한다. 프런트엔드 패키지는 변경하지 않는다.

## UI · tokens · toast 1.3.1 후보

- 요청 타임라인에서 긴 경로와 앱 이름을 줄바꿈하고 사용 가능한 폭에 따라 시각·배지·요약을 배치한다.
- 세 프런트엔드 패키지가 같은 의존성 정책을 제공하도록 버전을 맞춘다. Python은 1.3.0을 유지한다.
- [제작 준비와 확인 범위](docs/evidence/releases/frontend-1.3.1-preparation.md)

## UI · tokens · toast · Python 1.3.0

- 영업시간에 현지 시간대와 예외일을 적용한다. 다음 날 06시 전에 끝나는 영업은 주간표에서 전날에 귀속하고 현재 영업 상태는 별도로 계산한다.
- AI 조사 본문과 함께 선택적으로 운영시간을 반환한다. 미제공 또는 형식 오류가 조사 본문을 가리지 않는다.
- 관리자 섹션 카드, 실패 목록 탐색, 대화상자 초점 복귀, 지도 묶음·겹친 장소 선택·타일 오류와 운영시간 안내를 공유한다.
- 허용 출처 정규화, 공개 키 발급·요약과 서버 관리자 검증을 추가한다. 앱이 기존 정책과 저장소를 유지한다.
- [적용 범위와 표시 기준](docs/evidence/ops-followup/hours-ui.md)

## UI · tokens · toast · Python 1.2.0

- 사용자별 기능 노출, Dagster 실행의 위치·저장소·ID 검증, 배포 전 활성 실행 판정을 공유한다. 저장 로그 조회와 실시간 구독 권한은 각각 확인한다.
- 로그 페이지의 커서 진행과 필터 처리, 실패 조작의 입력 검증, 원장부터 시작하는 보존 작업을 통합한다. 기존 요청과 감사 기록의 식별값은 유지한다.
- 이미지 제작 사본과 Dockerfile 입력 검사, 신규 설치용 운영 SQL 고정본 생성을 공유한다. 기존 마이그레이션은 유지한다.
- 관리자 로그인 화면과 요청·복구 흐름, 서비스명과 로그아웃을 공유한다. 로그인 실패 시 입력과 키보드 초점을 관리하고, 로그아웃 실패 시 다시 시도할 수 있다.
- 지도 마커의 크기·클러스터 합계·확대와 키보드 포커스를 정렬한다. Weather·Transport의 주소 갱신과 상태 표시, 검색 필드도 공용 컴포넌트로 제공한다.
- Dagster 실행 소유권 검증을 통과하지 못하면 해당 실행만 보류하고, 같은 주기의 정상 실행은 기록한다.
- AI 검색의 공급자 요청, 응답과 출처 검증, 모델 설정과 결과 표시를 공유한다. Concierge의 기존 엔진을 기본값으로 유지한다. Transport·Map·Pinvi의 AI 기능은 추후 도입한다.
- 세 프런트 패키지를 함께 1.2.0으로 고정한다. [적용 범위와 이관 기준](docs/evidence/ops-followup/release-1.2.0.md)

## UI · tokens · toast 1.1.0

- 관리자 상태 표시, 선 차트, 로그아웃 대기, 관리자 셸 및 주소 변경 브라우저 검사를 공용화했다. Python은 1.0.0을 유지했다. [제작본](docs/evidence/releases/ops-console-ui-1.1.0-catalog.md)

## UI · tokens · toast · Python 1.0.0

- 호출 목록과 상세에 전달하는 공개 열, 실시간 로그 재개, 조회 취소와 세션 종료, Dagster 화면의 이벤트 합산을 공용화한다. 기존 컴포넌트의 진입점은 유지한다.
- UI의 토큰 피어를 1.0.0에 맞춘다. Python은 dev16 API와 DB 구조를 유지한다. 운영 계약의 기존 번호는 패키지 버전과 별개다.
- [제작본 검증과 갱신 절차](docs/evidence/releases/frontend-artifact-update.md)에 공유 앱과 CI 정책을 함께 갱신하는 방법을 안내한다.
- #179–190에서 입력·검색·페이지 이동·차트 수명, 로그인 복귀·세션 갱신과 오류 복구를 공용화했다. Python의 상태 조회, 검증 오류, 계측, Dagster 작업 등록과 실패 알림 처리도 같은 기준을 사용한다.
- 운영 메뉴에는 서버가 허용한 기능을 표시한다. 실시간 로그는 첫 줄 이후 잇따라 받은 내용을 100ms 단위로 표시하며, 권한이 줄어들면 기존 상세와 복사 내용을 폐기한다.

- #191·192에서 공개 오류 문구, 요청 경로 가림, 호출 표·JSON·타임라인 브라우저 검증, 연속 이벤트 갱신과 마지막 활동 시각, 릴리스 안내문과 별도 CI 고정값 갱신을 보강했다.
- #193은 관측 행과 표본 검색, JSON 보기·복사에서 요청 ID를 보존한다. 메시지와 중첩 값은 계속 가린다. 이미 가려진 과거 이벤트는 원본 저장 로그에서 다시 조회한다.
- #194는 서버가 실시간 연결의 정상 종료를 지원한다고 알리면 클라이언트가 종료를 요청하고 서버가 Close 1000을 보낸다. 구버전 서버에서는 클라이언트가 연결을 닫는다. 기존 hello를 엄격히 검증하는 소비자는 새 선택 필드 `disconnect_supported`를 허용하도록 모델도 함께 갱신한다.
- #195는 브라우저가 이미 WebSocket 종료를 시작했거나 완료했으면 1.5초 타이머에서 close 호출을 생략한다. 서버가 응답하지 않아 연결이 열려 있으면 기존 정리를 수행한다.

### Breaking

- UI의 토큰 피어에 맞춰 UI·토큰·토스트를 함께 갱신한다. 공유 vendor를 쓰면 웹과 모바일의 lock과 원장도 함께 교체한다.
- 조작의 재조회·복구에도 권한과 소유자 검사가 적용된다. 이전에 발급받은 조작 ID만으로는 권한 회수 후 상태를 조회할 수 없다. Map과 Pinvi의 시스템 로그에는 전용 로그 권한이 필요하다.

### 운영 콘솔 이관

[앱별 검증 기록](docs/evidence/releases/ops-console-1.0-verification.md)에 따라 관리자의 역할과 로그 권한을 먼저 확인한다. Map을 Pinvi보다 먼저 전환한다. 기존 이력과 발송 주체를 유지하고 공유 Dagster 호스트는 Manager의 별도 전환 절차를 따른다.

## ui 0.2.25 · tokens 0.1.26 · toast 0.1.25 후보

- [Common #173](https://github.com/digitie/kor-travel-common/pull/173)의 개별 아웃바운드 호출 목록에서 최초 조회 실패와 빈 결과를 구분한다. 세 패키지의 의존성 정책을 함께 맞춘다. 기존 집계와 인바운드 탭의 공개 계약은 유지한다.
- [공유 vendor 갱신 안내](docs/evidence/releases/frontend-artifact-update.md)에 웹과 모바일이 토큰을 공유하는 경우의 점검 절차를 기록했다.

## Python 0.1.0.dev16 후보

- [로그 첫 페이지 재조회](docs/evidence/releases/ops-console-log-replay.md)에서 늦게 저장된 요청이 기존 첫 행보다 위에 끼어들지 않도록 서명 커서에 정렬 상단을 기록한다.

## ui 0.2.23 · tokens 0.1.24 · toast 0.1.23 · Python 0.1.0.dev15 후보

- [로그와 요청 타임라인](docs/tasks/T-329-ops-log-console.md)에 선택형 조회 엔진, 응답 검사와 세션 경계를 추가했다. 기존 조회 함수와 화면도 그대로 쓸 수 있다.

## ui 0.2.19 · tokens 0.1.20 · toast 0.1.19 후보 — 운영 콘솔 개요

- 레일·서랍의 공용 그룹과 경로·쿼리 선택, 미확인 배지, 운영 개요 화면을 추가했다. 로그 화면 표기는 로그·요청 타임라인으로 통일한다.

## ui 0.2.18 · tokens 0.1.19 · toast 0.1.18 후보 — 운영 콘솔 메뉴

- `@kor-travel/ui/ops`에서 `OpsNavigation`, `OPS_NAV_ITEMS`, `opsNavLabel`을 제공한다. 앱은 경로와 권한을 넘기고 확장 링크를 뒤에 붙인다.
- 토큰과 알림 패키지의 의존성 정책을 동기화했다.

## ui 0.2.17 · tokens 0.1.18 · toast 0.1.17 후보 — 원천 상태 안내

- 좁은 화면에서 글자를 확대해도 원천 이름, 상태와 확인 시각을 여러 줄에 표시한다. 토큰과 알림 패키지의 의존성 정책도 동기화했다.

## ui 0.2.16 · tokens 0.1.17 · toast 0.1.16 후보 — 자원 화면의 용량 표기

- 작은 화면에서도 메모리와 디스크의 숫자와 단위가 함께 표시되도록 했다. 토큰과 알림 패키지는 공통 의존성 정책을 동기화했다.

## py 0.1.0.dev14 사전 릴리스 ([발행 기록](docs/evidence/releases/py-0.1.0.dev14.md)) — PSI 미지원 호스트 구분

- 서버가 PSI 미지원으로 지정한 호스트는 해당 지표만 확인 불가로 두고 나머지 표본의 상태를 판정한다.

## py 0.1.0.dev13 · ui 0.2.15 · tokens 0.1.16 · toast 0.1.15 후보 — 자원 화면

- [T-326](docs/tasks/T-326-ops-resource-board.md)의 `OpsResources`, `read_prometheus`, `ResourceBoard`를 추가했다.
- 수집기의 누적 대기 시간으로 계산한 2분 변화율과 커널의 10초 평균을 구분한다. 빠진 값은 확인 불가로 표시한다.
- 앱은 관리자 인증을 확인한 뒤 전용 HTTP 클라이언트와 설정의 질의 경로, 허용할 컨테이너 이름만 전달한다.

## py 0.1.0.dev12 사전 릴리스 ([발행 기록](docs/evidence/releases/py-0.1.0.dev12.md)) — 실패 집계 이벤트 순서

- 같은 서명의 발생과 전송 완료가 겹쳐도 뒤에 오는 이벤트에서 누적 건수와 최종 전송 상태가 이전 값으로 돌아가지 않도록 수정했다. 잠긴 서명의 만료 처리는 다음 주기로 넘긴다. 추가 마이그레이션은 없다.

## py 0.1.0.dev11 사전 릴리스 ([발행 기록](docs/evidence/releases/py-0.1.0.dev11.md)) — 운영 콘솔 실패 알림

- 실행 요약·실패 서명·발생·Telegram 전달 표와 브리지 실패 단서 열을 [T-325](docs/tasks/T-325-ops-failure-store.md)의 생성기로 설치한다. 기존 브리지는 새 옵션을 켜기 전까지 기존 원장을 사용한다.
- 종료 상세 조회 실패 시 기본 이벤트 단서를 사용한다. Telegram 대기열은 최대 다섯 번 시도하고 최종 결과를 원장에 기록한다.
- 운영 기록 큐의 종료 시간 제한을 작업자와 마지막 저장에 함께 적용한다. DB 지연으로 남은 기록은 버린 수에 반영한다.

## ui 0.2.14 · tokens 0.1.15 · toast 0.1.14 — 관리 메뉴 접근성 — 카탈로그 동결 전

- 모바일 메뉴를 닫는 즉시 데스크톱으로 넓혀도 본문과 좌측 메뉴를 사용할 수 있도록 닫기 애니메이션을 제거했다.

## ui 0.2.13 · tokens 0.1.14 · toast 0.1.13 — 운영 콘솔 상태 문구 보강 — #135 카탈로그 동결

- 운영 콘솔에서 조작 비활성 사유와 운영 콘솔 조작 트리거, 기본 정체 기준을 한글로 표시한다.

## py 0.1.0.dev10 · ui 0.2.12 · tokens 0.1.13 · toast 0.1.12 — 운영 콘솔 후속: 정상 취소·재조회 확정·purge 가드·파이프라인 계약 정본화·화면 잔여 — py 2026-12-13 발행, ui 0.2.12 catalog 2026-12-13 동결(f874eaf)

태그 `py-v0.1.0.dev10`(소스 `f874eaff1dcfaf83de19c7a1f7668450ad0258bf`, PR129 병합). 자산 digest는 [릴리스 기록](docs/evidence/releases/py-0.1.0.dev10.md)에 있다. 같은 소스로 ui 0.2.12·tokens 0.1.13·toast 0.1.12 catalog를 동결했다([기록](docs/evidence/releases/ops-console-ui-0.2.12-catalog.md)). 소비자 핀은 둘이다. py는 `git+https://github.com/digitie/kor-travel-common@f874eaff1dcfaf83de19c7a1f7668450ad0258bf#subdirectory=packages/py/kor-travel-common`(또는 Release wheel)이고, frontend guard `common-ref`는 이 기록 PR의 병합 커밋이다. **배포 전에 `store_patch_sql(cfg)`를 적용한다.**

dev9 뒤 운영 콘솔 채택(Map·PinVi P1, 인계 가이드 §3.2)에서 모은 잔여를 담았다.

### 추가(py)

- `dagster_ops.RunAction.CANCEL`: 정상 취소(`terminateRun(SAFE_TERMINATE)`, tier 2). 대기·실행 중이고 `canTerminate`일 때 쓸 수 있다.
- `dagster_ops.run_allowed_actions(status, run_id=…, can_terminate=…, has_app_state=…)`: `OpsAllowedAction` 모양의 세 항목을 돌려준다.
  - 항목은 `run.cancel`·`run.force_terminate`·`run.reexecute`다.
  - 각 항목에 tier·`disabled_reason`·`confirm_phrase`가 붙는다. 사유 코드는 `NOT_RUNNING`(끝난 run)·`NOT_TERMINABLE`(진행 중이지만 정상 종료 불가)·`NOT_FAILED`·`APP_STATE`다.
  - 이름 대응은 `OPS_RUN_ACTION_NAMES`에 있다.
- `ActionStore.resolve_unknown(actor, action_id, result=…, http_status=…)`: 다시 실행하지 않고, 대상을 다시 조회해 알아낸 결과로 `unknown`을 확정한다.
  - 시도 수와 토큰은 그대로이고 `resolved_by = 'requery'`·`resolved_request_id`를 남긴다.
  - 원장 이벤트에 `data.resolution = "requery"`를 싣는다.
  - 확정한 뒤에는 늦게 온 옛 시도의 결과와 recover를 받지 않는다.
- `ops_action` 열 `resolved_by`·`resolved_request_id`를 더했다.
- `store.store_patch_sql(cfg)`: dev8·dev9로 만든 스키마에 새 열·권한·감사 trigger를 맞춘다. 여러 번 실행해도 결과가 같다.
- 파이프라인 화면 계약을 Python 정본(`ops.models`)으로 옮겼다. ui `ops-contract-pipeline.ts`의 임시 모양을 이름 그대로 옮긴 것이다.
  - 옮긴 모델: `OpsDagsterCatalog`·`OpsRunDetail`·`OpsStallEstimate`·`OpsRunEvent`·`OpsFailureList`·`OpsScheduleList`·`OpsDatasetList`·`OpsJobDetail`·`OpsRunListItem`·`OpsOverviewData`와 그 하위 모델.
  - 실패 사슬의 예외 고리 키는 `class`다. Python 필드는 `class_`(alias)이고 `serialize_by_alias`가 켜져 있다.
  - `OpsScheduleItem.repository`를 더했다.
  - 개요의 `dependencies`는 `OpsDependencyStatus`다.
- 가림:
  - scheme 없는 경로+query(`GET /v1/x?key=…`)의 매개변수를 가린다(`relative_url_pattern`). 시작점이 경로 머리뿐이라 64 KiB 입력도 선형 시간에 끝난다(상한을 두지 않아 긴 경로·긴 토큰의 꼬리가 새지 않는다).
  - 키 부분 문자열에 `authkey`·`certkey`·`accesskey`·`appkey`를 더했다.
  - 위 둘은 `secret_assignment`에도 들어간다. json·Python·TS·공용 벡터에 함께 반영했다.

### 변경(py)

- `run.force_terminate`(`RunAction.FORCE_CANCEL`)는 끝나지 않은 모든 run에 쓸 수 있다. 이전에는 `QUEUED`·`STARTED`이고 `canTerminate`일 때만이었다.
  - 이제 정상 취소가 멈춘 run(`CANCELING`)과 launcher가 종료를 거절하는 좀비 `STARTED`도 정리할 수 있다.
  - 화면은 정상 취소(tier 2)를 먼저 보이고, 강제 종료는 tier 3(사유와 확인 문구)이다.
- `purge_older_than(…, "<schema>.ops_action", …)`:
  - 보존 기간을 넘기고 lease도 끝난 `in_progress`는 먼저 `unknown`으로 확정한 뒤, 완료 행만 지운다. 한 행 때문에 purge 전체가 실패하지 않는다.
  - 확정은 짧은 transaction 묶음으로 나눈다. purge가 확정한 행은 원장 이벤트를 내지 않는다(보존 기간이 지난 행이다).
  - 아직 lease 안인 행은 남긴다.
- 감사 보호 trigger:
  - 정비 역할에 상태 열 UPDATE 권한을 준다. trigger는 정비 역할에게 "lease가 끝난 `in_progress` → `unknown`(202)" 전이만 허락한다. 결과를 위조하거나 살아 있는 시도를 확정할 수 없다.
  - 재조회 확정 표시(`resolved_*`)는 `unknown`을 확정하는 전이에서만 붙는다.
  - 정비 역할과 runtime 역할이 겹치면 `store_patch_sql`도 거절한다.
- 호출 기록(`instrument()`·`CallLogTransport`·`AsyncCallLogTransport`):
  - 응답 본문이 끝난 시점에 확정하므로 다운로드 시간과 실제 바이트가 기록에 들어간다.
  - 일부만 읽고 닫거나 읽다 끊기면 `result_code = "BODY_INCOMPLETE"`로 남긴다. 200이 성공으로 남지 않는다.
  - 한 조각도 읽지 않고 닫으면(HEAD·204, 뒤 hook의 `raise_for_status`) 헤더 시점 기록과 같다.
  - 반복을 멈춘 경우(`GeneratorExit`)는 오류로 남기지 않는다.
  - transport·`bounded_request(sink=)`는 `CancelledError`(`wait_for` 타임아웃·run 종료)도 `result_code = "CANCELLED"`로 남긴다.
- 가림 출력이 넓어졌다: 상대 경로 query와 새 키(`AWSAccessKeyId=` 등)가 이제 가려진다.
- `pydantic` 하한을 2.11로 올렸다. `OpsFailureChainException.message`는 300자, `OpsRunEvent.message`는 2048자가 상한이다.

### 추가(ui, `@kor-travel/ui/ops`)

- `FailureSignatureDetail`: 실패 서명 상세 화면이다.
  - 원인·발생·영향 job·대표 message(텍스트로만)·확인/음소거·경보 전달·동작을 보인다.
  - 목록과 같은 동작 부품과 초안 저장소를 쓴다.
- `RunEventLog.stepKey`·`onStepKeyChange`: 서버 step 필터를 고르는 칸이다.
- `RunDetail`·`JobDetail`·`FailureSignatureDetail`의 `headingLevel`(기본 **2**): 구역 제목은 `OpsHeadingBaseContext`로 한 단계 아래가 된다. `OpsSection`의 `headingLevel`은 2~6을 받는다. `opsHeadingTag`.
- `useOpsLive`·`OpsLiveClient`의 `transport: "polling"`: WS 없이 `poll`만 쓴다.
  - 원장 구독만 받고 WS 재시도는 하지 않는다.
  - 새로 준비된 구독은 다음 주기를 기다리지 않고 바로 읽는다.
- `opsScheduleScope(item)`: 스케줄·센서의 조작 상태 범위다.
  - 범위는 (`repository`, 코드 위치)다.
  - 셋 다 없으면 null이고, 동작은 `SCOPE_UNKNOWN`으로 막는다.
- 비활성 사유 문구 `NOT_RUNNING`·`NOT_TERMINABLE`·`NOT_FAILED`·`APP_STATE`·`SCOPE_UNKNOWN`.
- `RunStrip` 링크의 누르는 영역을 24×24px 이상으로 했다(보이는 칸 크기는 그대로, 띠 폭은 넓어진다).

#### Breaking

- **앱을 올리기 전에 `store_patch_sql(cfg)`를 실행한다**(dev8·dev9로 만든 스키마). dev10 `ActionStore`는 새 열을 읽기 때문에, 패치 없이는 모든 동작이 "column does not exist"로 실패하고 `ops_action` purge도 실패한다.
- `RunDetail`·`JobDetail` 제목이 h1에서 **h2**가 됐다(구역 제목은 h3). 앱 페이지가 h1을 갖지 않으면 `headingLevel={1}`을 준다.
- 실행 중 run의 기본 동작이 정상 취소(tier 2)다. Geo처럼 `force-cancel`(확인 1단계)로 끄던 앱은 정상 취소를 먼저 보이고, 강제 종료는 tier 3로 둔다.
- 호출 기록 시점이 응답 헤더에서 본문 끝으로 옮겨졌다. `send(stream=True)`로 받고 닫지 않은 응답은 기록되지 않는다.
- `useOpsLive`·`OpsLiveClient`의 옵션이 `transport`로 나뉜 판별 합집합이 됐다. WS는 `url`·`getTicket`이, polling은 `poll`이 필수다.
- 가림 출력을 고정한 앱 시험은 위의 넓어진 가림에 맞춰 갱신한다.
- (dev9·ui 0.2.11에서 이미 바뀌었는데 그 절에 빠진 기록) ui 내부 상태 타입 `OpsActionOutcome`(T-323)의 이름이 `OpsActionAttemptOutcome`으로 바뀌었다. 계약 `OpsActionOutcome`과 이름이 겹쳐서다.
- `OpsDependencyHealth`는 `OpsDependencyStatus`의 alias다. `checked_at`은 필수다.

### 이관

- **배포 전에** dev8·dev9로 운영 저장 표를 만든 앱은 migration에 `store_patch_sql(cfg)`를 더한다. 정비 역할은 `maintenance_roles`에 넣고, runtime 역할과 겹치면 거절된다.
- py·ui 핀을 dev10·ui 0.2.12로 올린다.
- run 상세 동작 목록은 `run_allowed_actions`로 만든다. "결과 확인" 동작은 `resolve_unknown`으로 처리한다.
- 서버의 스케줄·센서 항목에 `repository`·`code_location`을 채운다.
- 응답에 싣는 자유 텍스트(`OpsRunEvent.message`·`OpsFailureChainException.message`·`OpsFailureSignature.sample_message`)는 앱이 가려서 넣고, `ops:logs` scope가 없으면 뺀다(§10.1).
- 앱이 정의하던 파이프라인 응답 모델은 지우고 `ops.models`의 `Ops*`를 response_model로 쓴다.
- 앱 페이지 제목과 화면 heading 수준을 맞춘다(채택 체크리스트 §13.1 16~21).

## py 0.1.0.dev9 · ui 0.2.11 · tokens 0.1.12 · toast 0.1.11 — 호출 로그 예외 격리·URL host 가림(PinVi #873)·원장 재생성 감지·1012 재연결 — py 2026-12-12 발행, ui 0.2.11 catalog 2026-12-12 동결(16f3c42)

태그 `py-v0.1.0.dev9`(소스 `16f3c426e2dacef901b9181ea3673dc2085b801b`, PR123 병합 — PR120·PR122 포함). 자산 digest는 [릴리스 기록](docs/evidence/releases/py-0.1.0.dev9.md)에 있다. 같은 소스로 ui 0.2.11·tokens 0.1.12·toast 0.1.11 catalog를 동결했다([기록](docs/evidence/releases/ops-console-ui-0.2.11-catalog.md)). 소비자 핀: py `git+https://github.com/digitie/kor-travel-common@16f3c426e2dacef901b9181ea3673dc2085b801b#subdirectory=packages/py/kor-travel-common`(또는 Release wheel), frontend guard `common-ref` = 이 기록 PR의 병합 커밋.

PinVi P1 채택(#873)에서 발견: 가림이 URL의 IP host를 `[REDACTED:pii]`로 바꿔 URL이 깨졌고, 호출 기록을 만들다 난 예외가 httpx hook 안에서 **실제 아웃바운드 호출을 실패시켰다**. 내부 서비스를 IP로 부르는 모든 앱(Map·Geo·Concierge·PinVi)이 영향 대상이다.

### 변경

- `kortravelcommon.ops.calllog.record_call()`: 기록 생성(가림 포함)·`operation_of`·제출의 모든 예외를 잡아 세고(`calllog.record_error_count()` — 싱크의 `dropped`(큐 넘침)와 따로 센다) 버린다. `instrument()` hook·`CallLogTransport`/`AsyncCallLogTransport`·`bounded_request(sink=)`가 모두 이 한 함수를 거친다 — 호출 로그 때문에 업무 호출이 실패하거나 다른 예외로 바뀌지 않는다.
- 가림(`redaction.json` + Python + TS 생성 사본, 공용 벡터): URL은 구조를 유지해 다시 파싱된다. userinfo는 `redacted@`(`url_userinfo_placeholder`), 공인 IPv4 host는 `redacted.invalid`(`url_host_placeholder`)로 바꾸고 괄호 텍스트를 넣지 않는다. 사설·loopback·link-local·CGNAT(`infra_ipv4_cidrs`, Tailscale `100.64/10` 포함) IPv4는 기반 시설 주소라 URL host에서도 자유 텍스트에서도 개인정보로 가리지 않는다. 그 밖의 host도 `redacted.invalid`가 된다: IPv4-mapped IPv6의 공인 IPv4, 공인 IPv6(loopback·link-local·ULA 밖), 0으로 시작하는 octet·10진/16진 정수 같은 비정규 숫자 host, 개인정보·앱 추가 패턴에 걸리는 host 이름. 비밀번호에 인코딩 안 된 `?`·`#`·`@`가 있어도 userinfo로 가리고, host 바로 뒤에 붙은 한글·괄호·쉼표는 host가 아닌 텍스트로 본다. 값이 URL인 할당(`token=https://…`, 따옴표로 감싼 URL 값 포함)은 URL을 나누기 전에 가린다(`pre_url`). 경로·query의 값·개인정보 가림은 그대로다. host 끝의 `.`(문장 마침표)은 떼고 판정하고, IPv6 zone id(`%25eth0`)는 판정에서 뺀다. host 이름 자체(`nip.io`처럼 IP를 담은 이름 포함)는 가리지 않는다.
- `LiveHub`: 서빙 중인 원장의 `ledger_id`가 바뀌거나 같은 `ledger_id`로 복원돼 seq가 되감기면(DB 복원·원장 재생성) tailer가 약 10초 안에 감지해 high-water를 새 원장 기준으로 다시 잡고 모든 연결을 `bye{1012, "ledger_reset", reconnect_after_ms}` 뒤 1012로 닫는다(Geo가 두던 별도 감시 task가 필요 없다). 감지는 원장 구독이 있을 때 도는 tailer 주기 확인(`gap_check_every`, 기본 10회)에 붙는다. 한계: 감지가 주기 확인이라, 같은 `ledger_id` 복원 뒤 한 주기(약 10초) 안에 옛 high-water를 넘을 만큼 새로 쓰이면 되감김을 보지 못하고 그 사이 seq의 행은 실시간으로 나가지 않는다(다음 snapshot·재연결 때 따라잡는다). tailer가 쉬다 다시 시작할 때 원장이 바뀌었으면 새 원장을 이미 본 연결까지 한 번 1012로 닫는다.
- `useOpsLive`·`OpsLiveClient`: 1012(uvicorn이 lifespan 종료 전에 닫아 `bye{1001}`가 오지 않는다)와 1006을 — 이미 프레임을 받은 연결이면 — 서버 재시작으로 보고 1001처럼 jitter(힌트 또는 0~5초) 뒤 재연결해 `since`로 이어 받는다. 프레임 하나 없이 닫힌 1001·1012·1006은 재시작 루프일 수 있어 실패 backoff로 센다(반복되면 polling 전환).
- 운영 계약 schema 이름을 모두 `Ops*`로 바꿨다(`PageMeta` → `OpsPageMeta`, `Envelope` → `OpsEnvelope`, `SourceStatus`·`LiveEvent`·`LogRecord`·`ActionOutcome`·WS 메시지 등 35개 → `OpsSourceStatus`·`OpsLiveEvent`·…). 앱이 자기 `PageMeta`·`Problem` 같은 모델과 함께 ops 모델을 OpenAPI에 넣어도 schema 이름이 부딪히지 않는다(Map이 내보낼 때 이름을 바꿔야 했다). Python 클래스·`ops-contract.schema.json`·TS `ops-contract.gen.ts` 타입 이름이 같이 바뀐다. 이미 `Ops`로 시작하던 `OpsMeta`·`OpsProblem`은 그대로다.
- `RequestLogMiddleware`의 `route`가 prefix를 포함한 외부 경로 템플릿이다: FastAPI 0.139+의 지연 `include_router`에서는 `scope["route"].path`에 prefix(`/v1`)가 빠져 있어 `scope["fastapi"]["effective_route_context"].path`를 먼저 쓰고, `Mount`·서버 `root_path`(proxy `--root-path` 포함) 아래면 `root_path`를 언제나 앞에 붙인다 — 바깥에서 본 전체 경로의 템플릿이다. 판정 함수 `ops.request_log.route_template(scope)`를 공개한다(Map의 하위 클래스 우회가 필요 없다).
- ui 0.2.11: TS 가림이 위와 같게 바뀌었다(`isInfraIpv4` 추가 export)와 위 재연결 규칙. tokens·toast는 내장 정책 bytes 변화로 patch.

#### Breaking

운영 계약 schema·Python 클래스·TS 타입 이름이 `Ops*`로 바뀐다(위). 가림 **출력 모양**이 바뀐다 — `://u:p@host` → `://redacted@host`, 공인 IP host → `redacted.invalid`, 사설·기반 시설 IP는 URL·자유 텍스트 모두 더 이상 가리지 않는다. `redact_url()`은 query·fragment만이 아니라 authority·경로까지 가린다.

### 이관

- 호출 로그를 쓰는 앱(PinVi #873, Map·Geo·Concierge)은 dev9(·ui 0.2.11)로 다시 핀한다. 앱 쪽 우회(hook을 try로 감싼 코드)가 있으면 지운다.
- ops 모델·TS 계약 타입 import를 `Ops*` 이름으로 바꾼다(기계적 치환 — 옛 이름 별칭은 두지 않는다). OpenAPI 내보내기에서 이름을 바꾸던 우회(Map)는 지운다. 앱 OpenAPI 스냅샷·생성 타입의 schema 이름이 바뀐다.
- `RequestLogMiddleware` 하위 클래스로 route 템플릿을 고치던 우회(Map `MapRequestLogMiddleware`)는 지운다.
- 가림 출력을 고정한 앱 쪽 테스트·벡터(`[REDACTED]@`, `[REDACTED:pii]` IP 기대값)는 새 모양으로 갱신한다. 사설 IP가 가려진다고 가정한 검사는 지운다.
- `redact_url()`을 직접 부르던 코드는 경로·host까지 가려진다는 점을 확인한다(입력은 URL 하나여야 한다 — 자유 텍스트면 `redact_text`로 넘긴다).
- `OpsAllowedAction.dry_run`(T-323, 아래): 서버는 **자기 UI가 이 릴리스(ui 0.2.11)를 채택한 뒤에만** `dry_run` 항목을 내려 준다. dev8 계약 모델(`extra="forbid"`)을 쓰는 소비자는 `dry_run` 필드를 거절한다.

### 함께 실리는 것: 운영 콘솔 화면 — 개요·Dagster 카탈로그·job·실행·실패 알림·스케줄·데이터셋(T-323)

[공용 운영 콘솔 설계](docs/architecture/ops-console.md) §3.2 화면 1~7·§4.4~§4.9의 공용 부품이다.

#### 추가(py, extra `ops`)

- `ops.models.OpsAllowedAction.dry_run: bool = False` — 같은 동작의 실제 실행·미리보기를 각자 항목(각자 tier·`disabled_reason`)으로 내려 준다(설계 §4.3·§4.8a·§4.9). 계약 스냅샷 `ops-contract.schema.json`·`ops-contract.gen.ts`를 재생성했다.

#### 추가(ui, `@kor-travel/ui/ops`)

- 계약 타입 `ops-contract-pipeline.ts`: `OpsDagsterCatalog`·`OpsRunDetail`(step·시도·원인 사슬·정체 요약·`src_ver`)·`OpsStallEstimate`·`OpsFailureSignature`·`OpsScheduleItem`·`OpsDatasetItem`(설계 JSON 그대로), 설계에 JSON이 없는 `OpsOverviewData`(`provided` 카드 목록)·`OpsJobDetail`(`resource_usage_provided`·`failure_total`)·`OpsRunListItem`·`OpsRunEvent`(임시 정본 — Python `ops.models` 정본화는 후속).
- `OpsOverview`(`provided`에 있는 카드만, 카드별 의존 원천 `cardSources` — 확인 불가 카드만 값 숨김, 오래됨은 확인 시각), `DagsterCatalog`·`RunStrip`(최근 20회 띠 roving tabindex·7일 성공률·평균/p95·다음 실행·열린 서명·코드 위치 로드 상태), `JobDetail`(정책·소요 추이·실패 원인·트리거 분포·자원 사용·asset·실행 이력 cursor·JSON 창), `RunDetail`·`StepGantt`·`FailureChain`(서버 기준 실시간 경과·시도 칸 간트·바깥 → 안 원인 사슬·정체 추정·실시간 지표 자리 `renderLiveMetrics`·이벤트 로그 오류만/step 묶음·JSON 창), `FailureInbox`(ack `params.memo` 500자·mute `params.hours` 기본 24·최대 168·unmute·전달 상태·사람이 한 취소 포함 토글), `ScheduleBoard`(`override`·`overdue`·hold 플래그·코드 기본값·tick, 코드 위치별 상태 분리), `DatasetFreshness`(플래그·quota·완결성·`dataset.refresh`와 `dry_run` 항목 미리보기·계획 slot `renderDryRunPlan`).
- 공용 부품: `OpsScreenAction`·`OpsActionBar`(서버 `allowed_actions`만, 동작+`dry_run`별 버튼, 멱등 키당 `params` 고정)·`OPS_ACTION_LABELS`·`rollupSources`·`opsEmptyMessage`(목록 원천 확인 불가면 "없음" 대신 확인 불가)·`OpsSourceNotice`·`OpsMeter`(native `meter`)·`OpsLink`·`opsSafeHref`(상대 경로·http(s)만, `\`·제어 문자 거절).
- 동작 상태 저장소 `ops-action-state`: `OpsActionStateProvider`(`snapshotVersion`)·`createOpsActionStateStore`(확정 항목 200개 상한)·`useOpsActionEntry`·`useOpsActionDraft`·`useOpsSnapshotVersion`. 가상 스크롤로 행이 unmount돼도 확정되지 않은 의도(고정된 `Idempotency-Key`·params)와 입력 초안이 남는다. 화면마다 하나를 만들고 `actionStore` prop으로 앱이 줄 수도 있다.
- 레지스트리(`ops-status`) 추가: `tick` domain(`STARTED`·`SUCCESS`·`FAILURE`·`SKIPPED`), `location` domain(`LOADING`·`LOADED`, 파생 `LOAD_ERROR`), `delivery` `pending`(전송 대기). 설계 §2.3 표에 같은 행을 더했다.
- `OpsActionRunResponse.effect`(동작 응답 `data.effect`, 선택), `ActionButton` prop `stateKey`·`snapshotVersion`·`disabledReasonDisplay`, `newActionId`(비보안 컨텍스트에서 `getRandomValues` UUID v4 대체).

#### 변경(ui)

- `ActionButton`: 스냅샷 토큰(`snapshotVersion` prop 또는 `OpsActionStateProvider`)이 있으면 `accepted` 뒤 같은 토큰·같은 `allowed` 내용인 동안 "반영 대기"로 막고, 토큰이 바뀌거나 동작 항목 내용이 바뀌면 푼다(객체 참조로 비교하지 않으므로 react-query 구조 공유와 무관). 토큰이 바뀐 뒤에는 앞 스냅샷의 성공 결과(accepted·unchanged) 문구를 지우고, 막힘·거부(이유)·결과 확인 필요는 그 항목의 다음 시도까지 남긴다. 토큰이 없으면 예전과 같다. dry-run의 `accepted`·`unchanged`는 "미리보기 완료 — 효과 없음"으로 보인다.

##### Breaking

- 레지스트리 앱 덮어쓰기(`createOpsStatusRegistry(overrides)`): 새 domain이 기존 라벨을 함께 쓴다 — `건너뜀`(step·tick), `진행 중`·`성공`·`실패`(run·step·tick), `정상`(source·location). 같은 라벨 ⇒ 같은 tone 불변 때문에 이제 한 domain만 tone을 바꾸면 개발 모드에서 throw한다(예: step `SKIPPED`만 info로). 같은 라벨을 쓰는 domain을 함께 덮어쓴다. 현재 이 함수를 부르는 소비자는 없다.

#### 소비자 조치

- 채택하는 앱은 스냅샷·`OpsActionHandlers`(`run`·`checkStatus`·`onResult` — `accepted`면 스냅샷 다시 읽기)·href 빌더를 주입하고 목록 화면에 `listSources`를 넘긴다(설계 §13.1-14). 반영 대기는 `meta.generated_at`이 바뀌어야 풀린다. 데이터셋 미리보기는 서버가 `dry_run: true` 항목을 내려 줄 때만 보인다. 개요는 `provided`를 채운다.

### 함께 실리는 것: 운영 콘솔 화면 — 로그·API 호출·요청 타임라인(T-324)

[공용 운영 콘솔 설계](docs/architecture/ops-console.md) §3.2 "API 호출"·"로그"·§4.8·§9.2·§9.3의 공용 부품이다. dev8 대비 추가만 한다. 아래 모델 이름은 개명 전 이름이다 — 이 릴리스에서 위 `Ops*` 규칙으로 바뀌어 나간다(`LogRecord` → `OpsLogRecord`, `DependencyStatus` → `OpsDependencyStatus` 등).

#### 추가(py, extra `ops`)

- `kortravelcommon.ops.models`(`DependencyStatus`는 `SourceStatus`를 상속해 모양이 같게 유지된다): `LogRecord`(`GET {ops}/logs` 항목·`log.tail` `data`)·`LogListData`, `TimelineItem`(`{at, app, kind, ref, summary, level}`)·`TimelineData`, `QuotaUsage`(`used`·`limit≥1`·`resets_at`)·`OutboundTargetStats`(`calls`·`errors`·`p95_ms`·`last_call_at`·`quota`·`quota_exhausted`)·`OutboundCallsData`(구간 `[window_from, window_to)`), `InboundRequestRecord`(§9.2 `ops_request_log`), `DependencyStatus`(`source` domain 상태). 계약 스냅샷 `ops-contract.schema.json`·`ops-contract.gen.ts`를 재생성했다.

#### 수정(py)

- `ops.request_log`의 오류 코드 검사와 `ops.request_id.is_valid_request_id`가 `re.match` + `$`라 끝 줄바꿈(`"TIMEOUT
"`, `"<uuid>
"`)을 받던 것을 `fullmatch`로 고쳤다(계약 모델 `ErrorCode`·TS `isValidRequestId`와 같은 판정).

#### 추가(ui, `@kor-travel/ui/ops`)

- 순수 함수·상수는 `"use client"`가 없는 `ops-explorer-model`에 둔다(서버 컴포넌트에서 `isValidRequestId` 등을 쓸 수 있다).
- `LogExplorer`: `source` 탭·`min_level`·`q`(debounce, 지우면 바로)·keyset cursor(`fetchPage` 주입, 제어형 필터 선택), `log.tail` 실시간 tail — 첫 쪽에서만 맨 위에 더한다. 스냅샷을 읽는 중에 온 줄은 모았다가 합치며 `seq ≤ liveCursor`(스냅샷에 든 줄)는 버린다(§5.6). 일시정지 중에는 대기 건수만 보이고 재개하면 한 번에 넣는다. 보존 상한(`maxLiveRows` 기본 500)을 넘어 버린 줄이 있으면 그 사실과 "처음부터 다시 읽기"를 보인다. `onSnapshot({filters, liveCursor, ledgerId})`로 앱이 `log.tail`을 (다시) 구독한다. `createOpsLogTailFeed`(useOpsLive `onEvent` 연결, envelope `seq` 전달)·`logRecordFromLiveEvent`·`logTailFilter`·`matchesLogFilters`.
- `CallExplorer`(탭: 상위 API별·아웃바운드 호출·인바운드 요청·의존성 상태 — 주입한 조회가 있는 탭만), `OutboundTargetTable`, `QuotaBar`(`role="meter"`, 80% 이상 경고 tone·한도 소진 플래그, `quotaLevel`·`OPS_QUOTA_WARNING_RATIO`), `OutboundCallTable`(HTTP 상태 tone UX-G5.4, URL은 JSON 보기에서만), `InboundRequestTable`, `formatErrorRate`. 한 번 연 탭은 붙여 두고(cursor 유지) 열지 않은 탭은 읽지 않는다.
- `DependencyHealthList`(확인 불가 → 오래됨 → 정상 순, 레지스트리 밖 값·해석 불가 시각은 확인 불가, `staleAfterMs`보다 오래된 `ok`는 오래됨), `effectiveDependencyStatus`·`mergeDependencyStatus`·`dependencyStatusFromLiveEvent`.
- `RequestExplorer`·`isValidRequestId`(openapi M4.1 — Python `is_valid_request_id`와 같은 식).
- `RequestTimeline`(시각순 병합·앱 배지·종류 라벨·수준 tone·첫 항목 대비 경과, 앱별 `meta.sources` 띠와 불완전 표시, 여러 앱이면 시계 차이 안내 — 보정하지 않는다), `sortTimelineItems`.
- 공용 부품: `OpsRefLink`(교차 링크 — 상대 경로·http(s)만 링크, `isSafeOpsHref`), `OpsSourcesStrip`·`isPartialSources`, `OpsJsonButton`, `useOpsCursorList`(필터가 바뀌면 첫 쪽·옛 cursor 폐기(A→B→A 포함)·옛 필터의 행과 `nextCursor`를 보이지 않음·이전 요청 abort·`refreshKey`·`onLoaded`), `OpsPage.liveCursor`·`ledgerId`, `compareSeq`, `OpsListError`.

#### 소비자 조치

- 없음(추가만). 채택하는 앱은 조회 함수·교차 링크 주소·`log.tail` 구독을 주입한다. 목록 API는 최신순이어야 실시간 tail이 맞게 끼워진다.

## py 0.1.0.dev8 — 운영 콘솔 P0b(T-322): 동작 멱등 저장소·로그/요청 로그·RequestIdMiddleware — 2026-12-12

태그 `py-v0.1.0.dev8`(소스 `060ee844b6e57db68b17a32344201e41b9316315`, PR116 병합). 자산 digest는 [릴리스 기록](docs/evidence/releases/py-0.1.0.dev8.md)에 있다. 같은 소스로 ui 0.2.10·tokens 0.1.11·toast 0.1.10 catalog를 동결했다([기록](docs/evidence/releases/ops-console-ui-0.2.10-catalog.md)).

py 0.1.0.dev7(088fa94)은 P0b 병합 전에 발행됐다. 같은 버전을 다시 발행하지 않으므로 P0b는 dev8이다. ui·tokens·toast 변경은 없다.

### 추가

- `kortravelcommon.ops.request_id`: 순수 ASGI `RequestIdMiddleware`(openapi M4·M4.1 — UUID v4/v7·ULID만 재사용, `trust_incoming` 기본 False·bool 또는 peer 판정 callable, 응답 헤더·`scope["state"]`·contextvar; 상관 키 변수는 표준 라이브러리 `ops.context` 하나), `current_request_id`, `RequestIdLogFilter`, `actor_var`. T-307의 request-id 절반(ADR-023 결정 1)이며 지표 절반은 공유하지 않는다.
- `ops.store`: `ops_action`·`ops_log`·`ops_request_log`·`ops_call_log` DDL 생성기(`store_upgrade_sql(LedgerConfig)`)와 권한 — runtime은 로그 세 표 INSERT·SELECT, `ops_action`은 SELECT·INSERT·DELETE + 상태 열만 UPDATE이고 감사 보호 trigger가 첫 시도 `in_progress` 밖의 삭제와 정해진 밖의 상태 전이를 막는다. 보존 삭제는 `maintenance_roles`. `call_log_writer`.
- `ops.action_store.ActionStore`: `ops_action(actor, action_id)` 멱등 — `begin`(new·replay·in_progress·mismatch, 시도 토큰, lease 만료 → `unknown` 202 확정), `renew`, `complete`(토큰 fencing, 결과·HTTP 상태 짝 검사, effect 가림, 결과 + 원장 `action` 이벤트 한 transaction, 첫 시도 `rejected`는 미저장·recover 시도 `rejected`는 `unknown` 보존), `get`(actor 격리), `reopen_for_recover`(새 시도, 가린 `params`로 재전송). READ COMMITTED 고정. 본문 지문은 앱 키 HMAC(`fingerprint_key`, 원문 기준 — 가린 값만 다른 본문도 mismatch), `params_need_operator`(가린 params는 재전송 금지 → `RECOVERY_NEEDS_OPERATOR`). runtime·정비 역할 겹침은 DDL 생성 때 거절. `REPLAY_HEADERS`.
- `ops.log_handler.OpsLogHandler`(기본 `WARNING`, 가림, 손실 허용 큐, `ops_log` INSERT와 `log.tail` 이벤트를 한 transaction — `ops_log_writer`), `ops.request_log.RequestLogMiddleware`(오류·느린 요청·쓰기 전부, GET 표본 10%, route 템플릿, client는 HMAC) + `request_log_writer`.
- `QueueCallSink.submit`은 다른 스레드에서 불러도 된다(깨우기는 이벤트 루프 스레드만).

#### Breaking

없음. 새 모듈만 더한다. `QueueCallSink`는 `stop()`이 남은 기록을 비우고 멈춘 뒤 제출을 `dropped`로 센다(동작 보강, 시그니처 호환).

### 이관

- Map·PinVi(P1): migration에 `store_upgrade_sql(LedgerConfig(..., maintenance_roles=(정비 역할,)))`(runtime 역할과 겹치면 안 된다), `RequestIdMiddleware`(믿을 peer만 `trust_incoming`)·`RequestLogMiddleware`·`OpsLogHandler` 등록, 동작 처리기에 `ActionStore(fingerprint_key=앱 비밀)`.

## py 0.1.0.dev7 · ui 0.2.10 — 운영 콘솔 P0 공용 프리미티브(T-320) + heartbeat check 재시작 고리 수정 — py 2026-12-12 발행, ui 0.2.10 catalog 2026-12-12 동결(060ee84)

태그 `py-v0.1.0.dev7`(소스 `088fa9450471b5317580f0c23139633115a1728e`, PR115 병합 — PR114 포함). 자산 digest와 소비자 채택은 [릴리스 기록](docs/evidence/releases/py-0.1.0.dev7.md)에 있다. ui 0.2.10 발행은 별도다.

이 dev7 하나에 두 변경이 함께 들어간다: (1) 운영 콘솔 P0 공용 프리미티브(PR114), (2) heartbeat check가 앞 컨테이너 실행·앞 부팅의 파일로 새 writer를 죽이지 않는다(PR115).

[공용 운영 콘솔 설계](docs/architecture/ops-console.md)(ADR-022·ADR-023 accepted)의 §13 P0 몫이다. map·pinvi가 P1에서 채택한다. 원장·통합 시험 대상은 PostgreSQL 18만이다(운영 공용 instance).

### 추가(py, 새 extra `ops`)

- `kortravelcommon.ops.events`: 원장 DDL 생성기 `ledger_upgrade_sql`/`ledger_downgrade_sql(LedgerConfig)` — `ops_event`·`ops_event_seq`(CACHE 1)·`ops_event_watermark`(`ledger_id`)·`ops_event_pending`·`ops_event_txmark`(두 번 미루는 deferred apply trigger — 원장 잠금은 transaction의 마지막 잠금)·`ops_live_ticket_claim`·`ops_bridge_state`·`ops_bridge_run`, `SECURITY DEFINER`(`search_path` 고정) `emit_event`·삭제 함수와 권한(runtime 역할: `emit_event` EXECUTE·원장·watermark SELECT·ticket claim·브리지 상태 표 쓰기. 보존 삭제 함수는 `maintenance_roles`만, 보존 하한 1시간). 중복 제거는 RC 한 문장 `ON CONFLICT`, RR 이상은 `NOT EXISTS` 한 문장 → 23505(`dedupe_key` 제약)일 때만 행 단위 fallback. `emit_event`·`emit_events`(가림 뒤 저장, 64 KiB 초과는 요약), `read_live_cursor`, `purge_ledger`(watermark 먼저 commit 후 seq 기준 삭제).
- `ops.tailer`·`ops.live`: 구독자가 있을 때만 1초 tail(프로세스별 high-water), `LiveHub`·`build_live_router` — `WS /live`(`Origin` accept 전 403·인증 전 상한·subprotocol `kt-ops-live.v1`·nonce 1회 claim·hello `ledger_id`·subscribe/since/handoff/reset·순서 보장 hb `delivered_through`·backpressure·lease 15분·속도·크기 제한·`bye` jitter 힌트), `POST /live/ticket`, polling 대체 `GET /live/events?subs&max_events`.
- `ops.ticket`(`kt1.` HMAC 1회용 ticket), `ops.cursor`(S3 HMAC cursor·kid 교체), `ops.models`(계약 Pydantic 모델·JSON Schema 스냅샷), `ops.redaction`(+`redaction.json` 정본), `ops.signature`(`failure_components`·`signature_v1`), `ops.actions`(tier 확인·결과 5종 → HTTP·`Idempotency-Key`·Dagster 제출 키), `ops.calllog`(`instrument()` hook·transport 래퍼·손실 허용 `QueueCallSink`), `ops.purge`(`purge_older_than`), `ops.dagster_bridge`(advisory leader + epoch fencing, 2초/5초, 끝난 run 로그 catch-up·cursor 저장, 명명 operation `KtOps*`).
- `kortravelcommon.http.bounded_request(..., sink=, call_target=, call_operation=)`: 호출 로그 기록(hook 금지 유지 — 소유자 결정 Q7 A안).

### 추가(ui)

- `@kor-travel/ui/ops`: 상태 레지스트리(`ops-status`)·배지(status·level·http·flag·live), `KstTime`, `FilterBar`, `CursorPager`, `JsonViewer`·`JsonModal`(가림 이중 적용·복사), `ConfirmAction`(tier 0~3), `ActionButton`(비활성 이유·같은 `action_id` 재시도), `useOpsLive`·`OpsLiveClient`(WS + polling 대체·reset → 다시 읽기·탭 숨김 정지), 계약 타입(스냅샷 생성), 가림 생성 사본.
- `@kor-travel/ui/ops-ticket`: 서버(BFF) 전용 ticket 발급기(WebCrypto, Python과 같은 바이트).

#### Breaking

없음. 새 extra·새 subpath만 더한다. 운영 WS ticket(`kt1.`, ADR-015 인증 프리미티브)도 새 공개 API라 Breaking이 아니다(형식을 바꿀 때는 새 접두와 Breaking·이관 절). `bounded_request`의 새 인자는 기본 `None`이다. tokens·toast는 내장 정책 bytes 변화로 patch만 올린다.

### 이관

- Map·PinVi(P1): `kor-travel-common[ops]` 핀, 원장 migration(`ledger_upgrade_sql`, 앱 runtime 역할 권한 같은 migration), `LiveHub`·라우터 등록, 클라이언트 `useOpsLive` 전환. 상세 체크리스트는 설계 §13.1.

H1 적대 리뷰 P1(재현됨). `/tmp`는 컨테이너 재시작을 넘어 남고 `init: true` 아래 writer PID는 매번 같은 값(예: 7)이라, 600초 넘게 낡은 앞 실행의 파일이 남은 채 새 실행의 entrypoint가 preflight(Map: import + DB 3.5~4초)를 도는 동안 첫 healthcheck(`start_interval` 5초)이 오면 `check --escalate-*`가 **새** 프로세스를 SIGKILL했다 → 재시작 고리(로컬 재현: dev6 이미지 45초에 재시작 6회·SIGKILL 7회).

### 수정(py, heartbeat — H1 적대 리뷰 P1)

- `check_heartbeat`: 파일의 BOOTTIME이 PID 1 시작 시각(`/proc/1/stat` starttime ÷ `SC_CLK_TCK`, 같은 `CLOCK_BOOTTIME` 기준, 여유 2초)보다 앞서면 앞 실행이 남긴 파일로 보고 unhealthy(1)만 돌려준다 — escalation하지 않는다. 이번 실행의 writer가 표지를 쓴 뒤부터는 평소대로 판정한다. `/proc/1/stat`을 읽지 못하면 예전처럼 판정한다.
- 죽이기 직전 기록된 PID의 `/proc/<pid>/cmdline`에 `kortravelcommon.heartbeat`가 없으면(PID 재사용) 죽이지 않는다. cmdline을 읽지 못하면 막지 않는다(없는 PID면 kill이 ESRCH로 끝난다).
- **호스트 재부팅**: 파일에 기록된 BOOTTIME이 지금 BOOTTIME보다 앞서면(여유 2초 넘게) 재부팅 전(앞 부팅)의 파일로 보고 unhealthy(1)만 돌려준다 — 재부팅 뒤 BOOTTIME이 0부터 다시 세어 나이가 음수(→ 0, 신선)로 보이거나 같은 번호의 다른 PID를 죽이지 않는다.
- **의도한 맞바꿈**: 앞 실행(또는 앞 부팅)의 낡은 파일이 남은 채 새 프로세스가 **첫 표지를 쓰기 전에** 멈추면, 이제 죽이지 않고 unhealthy로만 남는다(Docker는 unhealthy를 재시작하지 않으므로 손으로 살려야 한다). 표지를 쓰는 지점은 래퍼 시작 직후라 이 창은 짧다 — 재시작 고리를 없애는 대가로 받아들인다. 표지를 쓴 뒤의 정지는 예전처럼 600초(첫 healthy 전 1800초) 뒤 SIGKILL된다(리뷰 실측: GIL을 쥐고 멈춘 서버 약 603초에 종료).
- 새 키워드 인자 `pid1_started`·`is_writer`(시험 주입용, 기본 `None` → 위 `/proc` 판정).
- 로컬 재현(같은 시나리오, `--init --restart=always`, preflight 대역 10초): dev7 이미지는 재시작 0회·SIGKILL 0회·healthy.

heartbeat 쪽 Breaking 없음 — 소비자 healthcheck argv는 그대로다(핀만 dev7로).

## py 0.1.0.dev6 — heartbeat 파일 healthcheck(점검마다 인터프리터를 띄우지 않는다) — 2026-12-12

태그 `py-v0.1.0.dev6`(소스 `cda3c1a7fcdc64acde9a2ab6b2cfeebf35bc73c1`, PR111). 자산 digest와 소비자 채택은 [릴리스 기록](docs/evidence/releases/py-0.1.0.dev6.md)에 있다.

odroid(4코어 ARM, 포화) 실측: Docker healthcheck이 점검마다 Python 분당 약 7.5회·Node 약 6.7회를 새로 띄웠고, 부하가 클 때 probe 자체가 timeout으로 끝나 건강한 서비스를 unhealthy로 표시했다. 로컬 x86에서 `python -I -c "import grpc; ..."` 81.5 ms CPU, `python -I -m kortravelcommon.http_health` 25.8 ms, `find -mmin` 1.3 ms(30회 평균, `getrusage`). HTTP 전용 점검은 소비자가 curl exec로 바꾸고, 판정이 복잡한 Dagster code server는 이 모듈로 옮긴다.

### 추가

- `kortravelcommon.heartbeat`(core): `write_heartbeat`(같은 디렉터리 임시 파일 → `os.replace`), `clear_heartbeat`, `heartbeat_age_seconds`, `is_fresh`, `Heartbeat(path, probe, *, interval_seconds=30, startup_interval_seconds=5)`(daemon 스레드, probe가 정확히 `True`일 때만 갱신, 예외는 실패, `start()`가 옛 파일을 먼저 지운다, 첫 성공 전에는 짧은 주기), probe 공장 `grpc_live_probe(port)`(`grpc_health`와 같은 판정)·`http_probe(port, path)`(`http_health`와 같은 판정).
- CLI `python -m kortravelcommon.heartbeat run --file F (--grpc-port P | --http-port P [--http-path] | --probe module:factory) [--interval] [--startup-interval] [--timeout-seconds] -- <명령>`: heartbeat 스레드를 켠 뒤 대상(console script entry point 또는 `-m module`)을 **같은 프로세스**에서 실행한다. `--probe` factory는 `sys.argv`가 대상 명령행으로 바뀐 뒤 한 번 불려 probe callable을 돌려준다. 이 모듈 logger에만 handler를 달고 대상의 root logging은 건드리지 않는다. `check --file F --max-age S`(0/1)는 시험·수동 확인용이다.
- `kortravelcommon.dagster_heartbeat`(core, grpc는 probe 때, dagster는 reaper 스레드에서만 import): `code_server_probe`(`--probe` factory — 대상 명령행의 `-p`·`--location-name`/`-m`을 읽는다), `CodeServerProbe`, `location_from_argv`, `port_from_argv`, `runs_in_flight`, `reap_orphan_runs`. Manager `x-dagster-code-server-probe`(Map·PinVi·Concierge)·Transport 사본의 판정을 그대로 옮겼다 — proxy `Check` → 자식 `ListRepositories`(load error·닿지 못함·시간 초과), 첫 healthy 전 proxy 실패는 세지 않음, 3회 이상 + 종류별 시간(90초·90초·5분/30분) + run worker 없음(천장 2시간)이면 PID 1 SIGTERM, 첫 healthy 뒤 고아 run 정리를 별도 스레드에서 한 번(실패 시 5분 뒤). 상태는 `/tmp` 파일이 아니라 프로세스 메모리다.
- **바깥 escalation**(적대 리뷰 P1 — GIL을 쥔 채 정지하면 heartbeat 스레드도 멈춰 프로세스 안 판정이 PID 1을 끝내지 못하고, Docker는 unhealthy를 재시작하지 않는다): `check --escalate-after S --escalate-never-healthy-after S [--hold-while-run-workers --escalate-ceiling S]`. healthcheck이 `find F -mmin +2 -exec python -I -m kortravelcommon.heartbeat check ... --file {} +`로 **파일이 낡았을 때만** 이 별도 프로세스를 띄우고, 정해진 시간 넘게 낡았으면(run worker가 있으면 천장까지 기다림) 파일에 기록된 writer PID에 SIGKILL — `init: true`의 tini가 자식 종료로 끝나 `restart`가 다시 띄운다(로컬 실측: ctypes로 GIL을 쥔 채 멈춘 서버가 escalation 뒤 137로 종료). 파일 내용은 `<beat|starting> <wall> <CLOCK_BOOTTIME> <pid>`이고 check는 나이를 BOOTTIME으로 잰다(wall clock이 앞으로 뛰면 healthy). 시작할 때 mtime 1970의 `starting` 표지를 쓴다 — 앞 생애의 신선한 파일을 덮고 첫 성공 전 정지도 잡는다(대가: 기동 중 healthcheck마다 check가 뜬다). 표지를 쓰지 못하면 시작을 실패시킨다(fail-fast).
- 알려진 한계: wall clock이 **뒤로** 뛰면 mtime이 미래라 find가 신선하다고 보고 check를 부르지 않는다(다음 갱신까지, 정지했다면 시계가 그 mtime을 지날 때까지 — odroid는 RTC가 없어 부팅 직후가 위험 구간).
- 옛 inline probe 대비 시간: "3번 이상"이 heartbeat 주기(30초)로 세지므로 Docker 주기 90초였던 transport의 load error 확정은 약 180초 → 약 90초. unhealthy 표시는 파일이 2분 낡은 뒤 retries를 거쳐 30초·retries 5에서 약 4.5분. grpc 밖 예외(import 실패 등)는 세지 않는다(재시작 고리 방지). 두 RPC는 한 예산 8초를 공유한다. `--timeout-seconds`는 `--probe`와 함께 쓰면 거절한다. 파일 쓰기 실패 traceback은 연속 구간마다 한 번. console script 반환값은 `sys.exit` 규칙(문자열은 stderr·1). `check`에 `--` 대상이 오면 사용 오류. location·port는 dagster 하위 명령 뒤에서 읽는다. 고아 run 정리는 proxy에 dagster storage를 import해 상주 메모리가 는다.
- 정지 판정: probe가 자기 listen 소켓으로 serving 경로를 한 바퀴 돌아야 갱신한다 — 프로세스·스레드가 살아 있어도 serving 경로가 막히면 파일이 낡는다(실제 프로세스 시험: SIGSTOP, 첫 요청부터 막히는 서버, SIGKILL).

#### Breaking

없음.

### 이관

- Docker healthcheck: `["CMD", "find", F, "-mmin", "+2", "-exec", "false", "{}", "+"]`(GNU find — Debian 이미지에 기본). 파일은 컨테이너 안 쓰기 가능한 경로(`/tmp`)에 둔다.
- Transport·Manager(Map·PinVi·Concierge): inline code server probe를 `--probe kortravelcommon.dagster_heartbeat:code_server_probe`로 바꾼다(고아 run 정리·PID 1 종료가 프로세스 안 루프로 옮겨 간다).
- Geo·Weather: Manager compose의 code server `command`를 `python -m kortravelcommon.heartbeat run --file /tmp/kt-heartbeat --grpc-port P -- dagster code-server start ...`로, healthcheck을 위 find로 바꾼다(이미지 핀이 dev6 이상이어야 한다).

## py 0.1.0.dev5 — Dagster run 런타임(executor·op 안 재시도)·Prometheus multiprocess·앱 소스 bytecode — 2026-12-12

태그 `py-v0.1.0.dev5`(소스 `8216eeb4007eef8d34cf882d1e8af6a63d979650`, PR109). 자산 digest와 소비자 채택은 [릴리스 기록](docs/evidence/releases/py-0.1.0.dev5.md)에 있다.

Weather·Transport가 2026-12-11 Dagster run 비용 조사(odroid, run마다 run worker가 code location 전체를 다시 import — 프로세스당 import CPU 15~26초, multiprocess executor는 step마다 한 번 더)에서 각자 만든 프로젝트 무관 부품을 공용으로 옮긴다. 두 저장소의 적대 리뷰에서 고친 경계(아래)를 그대로 가져왔다.

### 추가

- `kortravelcommon.dagster_runtime`(`[dagster]`): `SINGLE_PROCESS_EXECUTOR`, `RETRY_WAIT_EXECUTOR`(`retry_wait_multiprocess`, `max_concurrent=1`), `STEP_PRIORITY_TAG`, `policy_waits`, `executor_for(*ops, op_retry_policy=None)`, `single_process_job(**job_kwargs)`, `consolidated_job(*, name, chains, tags=None, description=None, **job_kwargs)`, `escalate_run_tag`.
  - job 수준 `op_retry_policy`에 대기가 있으면 `executor_for`·`consolidated_job`은 `RETRY_WAIT_EXECUTOR`를 고르고 `single_process_job`은 거절한다(Weather 리뷰). 재시도 0회·delay 없는 정책은 in-process를 유지한다.
  - `consolidated_job` 별칭은 다른 op 이름·앞 별칭과 겹치지 않는 가장 작은 n(`<op>_<n>`)이다(Transport 리뷰).
- `kortravelcommon.dagster_retry`(`[dagster]`): `retry_in_op(*, should_retry, max_retries, delay_seconds, sleep=None, final_attempt=None, label="일시 오류", marker=None)`, `release_traceback_frames`. Dagster `Failure`·`RetryRequested`는 `should_retry`와 관계없이 재시도하지 않는다. 잘못된 간격(음수·NaN·무한·숫자 아님·예외)은 0초로 두고 경고한다. `sleep`을 주지 않으면 대기 때 `time.sleep`을 찾고, 주면 그 callable을 쓴다(호출자 전역을 나중에 바꾸려면 호출 때 찾는 lambda를 넘긴다). 대기를 op 안에서 끝내고 `RetryRequested(seconds_to_wait=0)`을 원인 사슬과 함께 올린다 — in-process에서 종료 요청이 대기를 바로 끊는다(재현 시험: op 안 대기 <3초, executor 대기 >5초). 대기는 `except` 밖이고 원인 사슬의 traceback을 끊어 실패한 시도의 frame을 대기 동안 붙잡지 않는다.
- `kortravelcommon.process_role`(core): `is_code_server_process(orig_argv=None)` — `sys.orig_argv`의 `api grpc` 진입점. spawn·forkserver(module preload) 자식은 `-c` 명령이라 아니다.
- `kortravelcommon.prometheus_multiprocess`(새 extra `[prometheus]` = `prometheus-client>=0.20,<1`): `SingleFlightRegistry`·`SingleFlightTimeout`, `compact_dead_multiprocess_files(directory, *, is_dead, on_skip)`, `multiprocess_read_lock`, `valid_metric_key`, `ARCHIVE_PID`·`LOCK_FILE`·`SKIP_*`. float 합 압축의 단조성 여유, 읽는 쪽 공유 잠금, 깨진 archive·원본·살아 있는 파일 건너뜀을 포함한다.
- `kortravelcommon.build_bytecode --source DIR`(여러 번, 절대 경로): 앱 import 소스 루트(`src`·패키지 디렉터리 — 아래 모든 `.py`를 test 트리 포함 컴파일하므로 저장소 루트·test·깨진 fixture 트리는 넘기지 않는다)를 checked-hash·optimize 0·force·모든 CPU로 컴파일한다. `--stdlib`과 함께 쓸 수 있고 둘 다 없으면 사용 오류(2)다. 범위 밖 cache 목적지는 거절하고 범위 밖 symlink 소스는 건너뛴다.

#### Breaking

없음. `build_bytecode --stdlib` 동작·메시지는 같다(내부 오류 문구 "stdlib 범위" → "컴파일 범위"는 stderr에 나오지 않는다).

### 이관

- Weather: `kortravelweather.prometheus_multiprocess`·`kortravelweather_dagster.{runtime,process_role}`를 지우고 import를 바꾼다. `transient_retry`는 분류·횟수·간격만 두고 `retry_in_op`을 쓴다. Dockerfile 앱 소스 컴파일을 `build_bytecode --source`로 바꾼다. 핀에 `prometheus` extra를 더한다.
- Transport: `app.dagster.runtime`을 지우고 import를 바꾼다. backend Dockerfile 앱 소스 컴파일을 `build_bytecode --source /app/app`으로 바꾼다.
- Geo: 해당하는 것만 채택한다(executor·bytecode).

## py 0.1.0.dev4 — 주소 갱신 sensor `has_work`의 원천 비교를 count(hash join)로 — 2026-12-04

Transport PR #345 후속 제안 4(odroid CPU 포화 조사)의 common 몫이다. 태그 `py-v0.1.0.dev4`(소스 `ebae0766505b81985de3c072ebbad117d4c04d1d`, PR107). 자산 digest와 소비자 채택은 [릴리스 기록](docs/evidence/releases/py-0.1.0.dev4.md)에 있다.

### 변경

- `DatabaseAddressSource.has_work`·`pending_failures`: "원천에 할 일이 하나라도 있는가"를 `LIMIT 1`이 아닌 `count(*) > 0`으로 묻는다. 술어(`_due`·수동 `_work`·실패)와 결과(bool)는 같다.
  - 까닭: sensor(10분)의 평소 답은 "없음"이고, 없음을 증명하려면 원천 전체를 비교해야 한다. `LIMIT 1`(또는 `EXISTS`)이면 PG planner가 OR 술어 때문에 due 행이 거의 전부라고 추정해 원천 행마다 entries PK를 찌르는 nested loop를 고른다. count는 조기 종료가 없어 전체 비용으로 계획되고, 운영·합성(PG17, 1M행·통계 낡음 포함) 실측에서 hash join이었다.
  - `pending_failures`는 술어 `status='error'`가 join을 inner로 좁혀 두 형태의 계획이 같다(합성 1M행 53~55 ms). 일관성 목적이며 성능 근거는 없다.
  - 운영 실측(odroid 공용 PG, `pg_stat_statements` 2026-11-17~12-04): transport `has_work` 2,154회·평균 4,136 ms·회당 48,302 블록(누적 8,908초), weather 2,289회·평균 361 ms·회당 4,460 블록. 같은 질의 EXPLAIN ANALYZE 교대 4회(부하 평균 11/4코어): transport 0.89~2.14초·49,455 블록 → 0.17~0.35초·8,520 블록, weather 55~96 ms·4,463 블록 → 14~16 ms·253 블록.
- 내부 `_failed_targets()`(select)를 `_failed()`(술어)로 바꿨다. 공개 API가 아니다.

#### Breaking

없음. 공개 시그니처·반환·SQL 술어는 그대로이고 질의 형태만 바뀐다. 할 일이 있을 때 조기 종료하지 않으므로 그 경우도 hash join 한 번(위 수치)이 든다.

### 이관

- Transport·Weather는 이 PR 병합 커밋(40자리)으로 `kor-travel-common` 핀을 올린다. 코드·migration·인덱스 변경은 필요 없다(hash join은 새 인덱스를 쓰지 않는다).
- 선택: Transport `fuel_stations`는 행이 넓어(1.2만 행·57 MB) hash join의 원천 쪽이 seq scan 6,142 블록이다. 기존 부분 인덱스 `ix_fuel_stations_map_coordinates (longitude, latitude)`에 `INCLUDE (id)`를 더하면 index-only scan(약 190 블록)이 된다. 효과가 작아 이 변경의 조건이 아니다.

## ui 0.2.9 · tokens 0.1.10 · toast 0.1.9 — 지도 필터 칩 해제 버튼 coarse 터치 영역 44px, 토글 버튼 눌림 표시 — 2026-12-04

### 변경

`map-controls.css`의 compact 다중 선택 combobox(`.kt-map-combobox`) 칩 해제 버튼(`[data-slot="combobox-chip-remove"]`)은 1.5rem(24px)이고, coarse 포인터 블록은 combobox만 44px로 키우고 이 버튼은 그대로 두었다. 그래서 터치 화면에서 칩 해제 영역이 24×24px였다(작업면 coarse 44px 계약 위반). 이제 `.kt-map-workspace` 안 coarse 포인터에서:

- 해제 버튼은 보이는 24px·아이콘 크기를 그대로 두고 `::after`(가운데 정렬 44×44px)로 터치 영역을 넓힌다. 칩 높이 24px도 그대로다.
- 칩 줄(`.kt-map-selected-chips`, 가로 스크롤 상자)이 combobox의 padding·1px border까지 덮어 44px 높이가 되고(`align-self: stretch`·음수 `margin-block`·`overflow-y: hidden`) 칩은 가운데 정렬된다. 스크롤 상자가 터치 영역을 24px로 잘라내지 않는다. 부수 효과로 해제 버튼 포커스 outline도 더 이상 위아래가 잘리지 않는다.
- 칩 간격 4px → 10px, 칩 줄 끝 10px 여백: 한쪽 10px씩 넓어진 영역이 다음 칩과 겹치지 않고 마지막 칩에서 잘리지 않는다.

데스크톱(fine 포인터)과 `.kt-map-workspace` 밖의 기존 combobox(30px 높이)는 바뀌지 않는다. 소비자 DOM 계약은 그대로다: `data-slot="combobox-chips"` 상자에 `kt-map-combobox`, 그 안 `.kt-map-selected-chips` > `[data-slot="combobox-chip"]` > `[data-slot="combobox-chip-remove"]`. combobox border가 1px이 아니면 영역 높이가 그만큼 줄어든다.

시험: `smoke/map-chip-browser.spec.ts`(320/390 coarse·1440 fine, 새 `map-chip-contracts` 페이지). 해제 버튼 상자 24×24·칩 24px 유지, coarse에서 `elementFromPoint` 가로·세로 44px 이상, 다음 칩·입력과 겹치지 않음, 칩 줄 가로·세로 넘침 없음, 보이는 버튼 밖 18px 탭이 그 칩만 지움, fine과 작업면 밖은 24px 그대로. 내장 정책 bytes가 바뀌므로 tokens 0.1.10·toast 0.1.9도 patch를 올렸고 두 패키지의 실행 코드·CSS는 바뀌지 않는다.

### 변경 — 토글 버튼 눌림 표시(issue #103)

`Button`의 `outline`·`ghost` variant에 `aria-pressed` 스타일이 없어서, `aria-pressed`로 켜고 끄는 토글 버튼이 켜졌을 때와 꺼졌을 때 모양이 같았다. 스크린리더는 눌림을 읽지만 눈으로는 필터가 켜졌는지 알 수 없었다(예: `DagsterLogControls`의 "오류 로그만 보기" — 목록이 비면 "오류가 없음"과 "필터가 켜짐"을 구분할 수 없음). 이제 두 variant는 `aria-pressed="true"`일 때:

- 테두리 `border-primary`(`--kt-brand`), 배경 `bg-accent`(`--kt-brand-tint`), 글자 `text-accent-foreground`(`--kt-brand`)이고, 색만으로 구분하지 않도록 `inset 0 0 0 1px var(--primary)` 그림자를 더해 테두리가 2px로 보인다(layout 변화 없음, WCAG 1.4.1 — dark에서 켜짐/꺼짐 색 차이는 테두리 2.06:1·배경 1.02:1뿐이다). 지도 종류 필터(`.kt-map-kinds` 눌림)와 같은 시각 언어이며 토큰만 쓴다.
- hover하면 테두리·글자·굵기 단서가 `--kt-brand-hover`로 바뀌고 켜짐 배경은 유지된다(지도 종류 필터와 같다). 키보드 포커스 outline(UX-G9.1)과 함께 보인다.
- dark에서도 같다(`dark:border-input`·`dark:bg-input/30`이 눌림을 덮지 않게 `dark:aria-pressed:*`를 함께 둔다). OS 설정 dark(`dark-media.css`)도 같은 토큰을 따른다.
- forced-colors(Windows 고대비): 켜짐은 `forced-color-adjust: none`으로 시스템 `Highlight` 배경·테두리, `HighlightText` 글자로 칠한다(그대로 두면 배경이 시스템 색으로 지워져 켜짐/꺼짐이 같아진다). `forced-color-adjust: none`은 포커스 outline 색도 고정하므로(`--kt-focus`는 검은 Canvas에서 2.96:1) 켜진 버튼의 키보드 포커스 outline은 `CanvasText`로 되돌린다. 지도 종류 필터 켜짐도 같은 규칙과 굵기 단서를 받는다(`map-controls.css`).
- 대비(tokens 기준): 눌림 테두리/페이지 light 5.08·dark 8.92, 눌림 글자/눌림 배경 light 4.73·dark 6.26. 꺼짐 테두리(`--kt-border`)는 페이지 대비 1.17이다.
- `default`·`secondary`·`destructive`·`destructive-solid`·`link`는 바뀌지 않는다. `aria-pressed`를 쓰지 않는 버튼도 바뀌지 않는다. `aria-pressed="mixed"`는 꾸미지 않는다(꺼짐과 같아 보인다 — 쓰려면 앱이 별도 표시를 둔다).

같은 패턴 점검: `MapKindFilter`는 이미 눌림 색이 있었고 이번에 굵기 단서·forced-colors를 더했다. `DagsterOperations` 실행 선택 버튼(`.dagster-run-select`)은 선택 행(`tr[data-selected]` 배경·왼쪽 brand 선)으로 표시하므로 그대로 둔다.

시험: `test/button-pressed.test.tsx`(variant class 계약·`DagsterLogControls` 토글), `smoke/pressed-browser.spec.ts`(새 `pressed-contracts`·`pressed-media-contracts` 페이지). light·`.dark`·OS 설정 dark(`colorScheme: "dark"`)에서 계산 색을 sRGB로 읽어(해석 실패는 표식 색으로 잡는다) 켜짐/꺼짐 배경·테두리·글자 차이와 굵기 단서, 켜짐 테두리 3:1·글자 4.5:1 이상, hover 테두리·글자 변화와 배경·굵기 유지, 키보드 포커스 outline과 공존, `DagsterLogControls`를 눌렀을 때 outline 켜짐과 같은 모양, 지도 종류 필터, forced-colors에서 켜짐이 `Highlight`/`HighlightText`이고 꺼짐과 다르며 켜진 버튼의 포커스 outline이 `CanvasText`임을 잰다. 굵기 단서는 `<테두리와 같은 색> 0px 0px 0px 1px inset`인지 색까지 대조한다.

### 이관

- 소비자는 이 PR 병합 뒤 main pack catalog 커밋을 `common-ref`로 올리며 vendored `kor-travel-ui-0.2.9.tgz`·`kor-travel-tokens-0.1.10.tgz`(toast 사용 시 `kor-travel-toast-0.1.9.tgz`)로 바꾼다. 코드 변경은 필요 없다. 같은 문제를 앱에서 덮어쓴 로컬 보정(Transport admin 등)은 이관 때 지운다.
- `aria-pressed` 토글에 앱이 직접 눌림 class(예: `aria-pressed:bg-*`, `variant={on ? "secondary" : "outline"}`)를 덧댄 곳은 이관 때 지운다. 그대로 두면 공용 눌림 스타일과 겹친다.
- `--accent`·`--accent-foreground`·`--primary`를 앱 브랜드로 바꾼 소비자는 눌림 대비(글자/배경 4.5:1, 테두리/주변 3:1)를 다시 재야 한다. PinVi admin은 `--accent-foreground` #ff385c on `--accent` #ffeef1이 3.14:1로 AA 미달이다 — PinVi 채택 항목으로 눌림 글자 색(또는 accent 쌍)을 조정한다.
- Dagster 로그 페이지 이동 문구는 Common의 "첫 로그 페이지"·"다음 로그 페이지"로 통일한다. Map admin `ops/pipeline/events-panel.tsx`의 "다음 이벤트 페이지"는 Map 이관 PR에서 "다음 로그 페이지"로 바꾸거나 `DagsterLogControls`를 쓴다(Common 문구는 바뀌지 않는다).

## UI 0.2.8 · tokens 0.1.9 · toast 0.1.8 — 수집 파이프라인 공용 운영 UI

- Map의 수집 파이프라인 메뉴 계약과 앱별 경로 매핑을 추가했다.
- Dagster 실행 및 서비스 제어 확인창, 데몬 상태, 로그 필터와 페이지 이동을 공용화했다.

## py 0.1.0.dev3 — Dagster 운영 실행 상태·취소·재실행 계약(`kortravelcommon.dagster_ops`) — 2026-11-28

태그 `py-v0.1.0.dev3`(소스 `aefdc8695aecc09fd73c97c083b00e6379681c07`, PR95). 자산 digest와 소비자 채택은 [릴리스 기록](docs/evidence/releases/py-0.1.0.dev3.md)에 있다.

### 변경

- 새 모듈 `kortravelcommon.dagster_ops`: 앱 운영 API가 공용 Dagster instance의 GraphQL을 호출해 자기 저장소의 실행을 다루는 계약이다. 호출자가 GraphQL 함수를 주입한다.
- `execute_run_action(graphql, run_id=, action=, location_name=, repository_name=, app_state_tags=())`: 요청 직전에 실행을 다시 읽고 코드 위치·저장소가 호출자와 다르면 `run_not_found`로 거절한다. `RunAction.FORCE_CANCEL`은 QUEUED·STARTED이고 종료 가능한 실행만 강제 취소한다. `RunAction.REEXECUTE`는 FAILURE 실행만, 진행 중인 재실행(`dagster/parent_run_id`가 이 실행인 run)이 없고 앱 상태 tag(`app_state_tags`)가 없을 때 같은 job·원본 run config로 전체를 다시 실행한다. 제출 키는 원본 run id에서 만든 UUIDv5라서 여러 프로세스가 동시에 눌러도 같은 대체 실행을 돌려준다.
- `supports_full_reexecution`: op 선택·asset 선택·asset check 선택이 있거나 파티션·backfill·재실행 계보 tag(`dagster/partition`·`partition_set`·`backfill`·`root_run_id`·`parent_run_id`)가 붙은 실행은 전체 재실행 대상에서 뺀다. 저장된 step 목록이 있으면 현재 전체 실행 계획의 step과 같을 때만 허용한다.
- `run_actions(status, can_terminate=, has_app_state=)`: 현재 상태에서 가능한 작업 목록. 화면의 버튼 노출과 서버 판정을 같은 규칙으로 맞춘다.
- `parse_daemon_statuses(instance)`·`DAEMON_HEALTH_FIELDS`·`DaemonStatus`: 데몬 하트비트 응답을 데몬 종류·필수 여부·정상 여부·마지막 하트비트·오류 클래스 이름만으로 줄인다(오류 본문은 넘기지 않는다).
- `RunControlError.code`는 `run_not_found`·`action_unavailable`·`dagster_error` 중 하나다. GraphQL 오류 본문은 담지 않는다.

#### Breaking

없음. 기존 공개 함수·시그니처는 그대로이고 모듈 추가뿐이다.

### 이관

- 앱 소비자는 새 40자리 common SHA(`aefdc86` 이상)로 재핀한다. 기존 코드 변경은 필요 없다. 운영 UI의 실행 취소·재실행을 공용화하려면 앱 서버가 사용자 권한을 확인한 뒤 자기 코드 위치·저장소 이름으로 `execute_run_action`을 부른다.
- 공용 Dagster 호스트 이미지(Manager vendored wheel)는 갱신하지 않아도 된다. dev2→dev3 차이는 앱이 import하는 모듈뿐이라 daemon·webserver 동작이 같다.

## py 0.1.0.dev2 — daemon 연결 풀 잠금 밖 대기·크기·대기 env 설정·webserver storage pre-ping — 2026-11-24

2026-11-23 수집 실패 감사(Map 저장소 `docs/reports/2026-11-23-collection-failure-audit.md` §1.4: n150 daemon 기동 4.8시간 동안 pool 부족 경고 574건·sensor/scheduler 반복 실패, webserver pre-ping 없음)의 common 몫이다.

### 변경

- daemon-pool: `DaemonQueuePool.connect`가 수명 잠금 밖에서 대기한다. 잠금은 scope·퇴역 검사와 진행 중 대여 수(`_inflight`) 증감만 감싸고 대기·연결 생성·pre-ping은 원 QueuePool이 한다. 이전에는 잠금 안에서 대기해 동시 대기자가 한 명씩 timeout을 다 썼다(대기자 8명·timeout 1초에서 마지막이 약 8초). 이제 각자 timeout만큼만 기다린다. 연결 상한은 원 QueuePool overflow 계수가 지키고, dispose/recreate는 진행 중 대여도 대여 중으로 보고 거절한다(이전에는 잠금을 기다린 뒤 판단했다).
- daemon-pool 기본 대기 1초 → 10초. 크기·대기를 env로 바꿀 수 있다: `KOR_TRAVEL_DAGSTER_DAEMON_POOL_SIZE`(기본 4, 1~10)·`KOR_TRAVEL_DAGSTER_DAEMON_POOL_MAX_OVERFLOW`(기본 4, 0~10, 크기와 합 10 이하)·`KOR_TRAVEL_DAGSTER_DAEMON_POOL_TIMEOUT_SECONDS`(기본 10, 1~20). ASCII 정수만 받고 빈 값·범위 밖은 원 CLI 호출 전에 종료 코드 2로 거절한다. 기동 때 stderr에 적용 수치 한 줄을 남긴다(DSN 없음). `activation(pool_size=, max_overflow=, pool_timeout=)` 키워드 인자와 `validate_settings`를 추가했다.
- 새 opt-in webserver storage pre-ping: `kor-travel-dagster-webserver`에 `KOR_TRAVEL_DAGSTER_WEBSERVER_POOL_PRE_PING=1`이면 자기 프로세스의 shared URL에 SQLAlchemy plugin `kortravel_webserver_pre_ping`(새 entry point)을 더한다. dagster-postgres `optimize_for_webserver`의 재생성 engine(명시 `pool_size`, `poolclass` 없음)에만 `pool_pre_ping=True`를 더하고 크기·recycle·statement_timeout은 그대로다. daemon과 같은 shared storage YAML·psycopg2 DSN일 때만 켜고 아니면 종료 코드 2다. 켜지면 stderr에 한 줄을 남기고, `--help`·`--version`은 그대로 원 CLI에 맡기며 숨김 `--instance-ref`는 거절한다. grpc_server workspace만 지원한다.

#### Breaking

공개 함수 제거·시그니처 변경은 없다(키워드 인자 추가만). daemon-pool 기본 pool_timeout이 1초에서 10초로 늘어 포화 시 storage 호출이 실패 대신 더 오래 기다린다(SDK 재시도 포함 최악 약 72초). 진행 중 대여가 있을 때 dispose/recreate가 대기 없이 거절된다.

### 이관

- 앱 소비자(code-server 이미지)는 새 40자리 common SHA로 재핀한다. 코드 변경은 필요 없다.
- 공용 Dagster 호스트 이미지는 Manager가 common wheel을 vendor한다. daemon·webserver에 적용하려면 Manager가 vendor wheel·파일 해시 기록·adoption 시험·이미지 tag를 갱신하고 이미지를 다시 만들어야 한다(Manager 시험이 wheel 파일명·버전·파일 목록을 고정 대조한다). Manager가 dev0에 머물러 있으면 dev1(2+2→4+4)과 dev2를 함께 받는다. code-server 이미지 재핀만으로는 daemon 동작이 바뀌지 않는다.
- daemon당 primary 상한은 3×(size+overflow)다(기본 24). 같은 DB role을 webserver·run worker가 함께 쓰므로 role `CONNECTION LIMIT`(Manager 공용 plane 45) 안에 드는지 확인한다. 대기 상한 20초는 Manager의 heartbeat 허용 300초 기준이다.
- webserver pre-ping은 Manager가 webserver 컨테이너에 `KOR_TRAVEL_DAGSTER_WEBSERVER_POOL_PRE_PING=1`을 줄 때만 켜진다.

## ui 0.2.7·tokens 0.1.8·toast 0.1.7 — Dialog·AlertDialog 넓은 본문 가로 넘침 — 2026-11-24

### 변경

`DialogContent`·`AlertDialogContent`의 grid가 `grid-cols-[minmax(0,1fr)]` 칸 하나를 명시한다. 0.2.6까지는 칸이 암시적 `auto`라, 스크롤 컨테이너가 아닌 래퍼 안에 든 넓은 자식(표 등)의 min-content만큼 칸이 커졌고 좁은 화면에서 머리글·본문 전체가 모달 안에서 가로로 넘쳤다(concierge 반복 작업 상세 390px: 칸 419px > 안쪽 326px, 모달 `scrollWidth` 451 > 358). 이제 자식은 모달 안쪽 폭에 맞고, 넓은 표는 `Table` 컨테이너(`overflow-x-auto`)가 자체 가로 스크롤을 맡는다(표 컨테이너가 모달의 직계 자식이면 0.2.6에서도 넘치지 않았다). 모달 자신의 `overflow-y-auto`(가로도 auto)는 그대로라 앱 본문이 스스로 넘치면 모달 안 스크롤로 남는다. 접두 없는 소비자 `grid-cols-*`가 기본 칸을 대신한다(`md:grid-cols-*`만 주면 md 미만은 기본 칸). `unstyled`에는 붙지 않는다.

앱 본문 안의 자기 grid(암시적 auto 칸)·폭 없는 입력·가로 flex 줄이 넘치는 경우는 이 변경으로 고쳐지지 않는다. 그 grid에 `grid-cols-1`(또는 `minmax(0,1fr)`)이나 입력에 `min-w-0`·`w-full`을 두는 것은 앱 몫이다.

보이는 차이: 스크롤 컨테이너가 아닌 넓은 자식(고정 폭 요소·`<pre>` 등)은 칸 전체를 넓히는 대신 자기 상자 밖으로 넘치고, 모달 가로 스크롤로 받는다. 이때 `DialogFooter`의 바닥 띠 배경·테두리 상자는 스크롤된 구간까지 넓어지지 않는다. 래퍼 안의 `truncate`는 이제 실제로 말줄임된다. 내용 크기 폭(`w-fit`·`w-auto`) 모달은 min-content가 패딩뿐이라 지원하지 않는다(현재 소비자 사용처 없음).

시험: `dialog.test.tsx`(칸 클래스·소비자 override·unstyled), `smoke/dialog-overflow-browser.spec.ts`(320/390/1440. Dialog는 min-width:0 없는 세로 flex 래퍼 안의 600px 가상 표와 줄바꿈 없는 일반 표(약 1000px), AlertDialog는 블록 래퍼 안의 일반 표. 모달 `scrollWidth ≤ clientWidth`, grid 칸 하나 ≤ 안쪽 폭, 제목·자식·표 컨테이너가 안쪽 폭 안, md 미만에서 표 컨테이너가 실제로 가로 스크롤, 1440 lg 모달에서 600px 가상 표는 스크롤 없이 들어감). 옛 클래스로 되돌리면 단위 시험 1건과 smoke 6건(두 모달×세 폭)이 FAIL한다. 내장 정책 bytes가 바뀌므로 tokens 0.1.8·toast 0.1.7도 patch를 올렸고 두 패키지의 실행 코드·CSS는 바뀌지 않는다.

#### Breaking

없음. 공개 prop·기본값·`data-slot`은 그대로다. 이전에 자식 min-content만큼 넓어지던 모달 본문이 모달 안쪽 폭에 맞춰지고, 그 자식 안의 표가 가로로 스크롤된다.

### 이관

새 common-ref를 채택하는 소비자는 vendored `@kor-travel/ui` 0.2.7·`@kor-travel/tokens` 0.1.8(toast 사용 시 0.1.7)로 함께 올리고 version·SHA512는 `frontend-artifacts.json`에서 옮긴다(catalog 동결은 이 변경의 main pack 뒤 별도 PR). Dialog 본문 래퍼에 넘침을 막으려고 둔 `min-w-0`·`overflow-x-hidden`·고정 `max-w` 보정은 그대로 둬도 무해하다. 모달 안 표 폭을 재던 e2e는 모달 대신 표 컨테이너의 가로 스크롤을 단언하도록 바꿀 수 있다.

## py 0.1.0.dev1 — Dagster 실패 재시도 sensor 순회·사유 없는 실패 분류·연속 실패 차단기·jitter backoff — 2026-11-24

2026-11-23 수집 실패 감사(Map 저장소 `docs/reports/2026-11-23-collection-failure-audit.md` §4 #14·#8, §2.5 #6·#8·#9, §1.3 P2)의 common 몫이다.

### 변경

- `infrastructure_retry_sensor`·`infrastructure_retry_sensor_for_jobs`: 실패 run을 최신순 100건씩 끝까지 다시 순회하던 방식을 RUN_FAILURE event high-water 순회로 바꿨다. cursor `failures:<storage_id>`는 판정을 마친 마지막 event이고 다음 tick은 그 뒤부터 읽는다. 공용 plane의 다른 project 실패는 `run_ids` 한 번으로 걸러진다. 5초 협력 예산이 지나면 판정한 곳까지 저장하고 나머지는 다음 tick에 맡긴다. `FAILURE_LOOKBACK_SECONDS`(1시간)보다 오래된 실패는 보지 않고, `FAILURE_SETTLE_SECONDS`(120초)보다 젊은 실패는 다음 tick에 읽는다. 옛 cursor(run_id·`head`·3필드 `steps:`)와 cursor 없음은 이 창부터 시작하고 5·6필드 `steps:` checkpoint는 그대로 이어 받는다. 순서는 오래된 실패부터다(이전: 최신부터).
- 같은 sensor가 사유(JobFailureData) 없이 밖에서 실패 처리된 run을 `classify_unreported_failure`로 분류해 `kortravelcommon/failure_class` tag와 warning 로그를 남긴다. `launch_failure`(RUN_START 없음)·`worker_lost`(시작 뒤 소실)는 기존 판정·횟수 상한으로 재예약하고, `canceled`(최대 실행시간 초과 포함)·`step_failure`·`worker_alive`(실패 기록 뒤 실행 event가 있거나 RUN_START 뒤 launch 경로 오류로 실패 처리 — 중복 실행 위험)는 보고만 한다. 이전에는 모두 건너뛰었다. 분류·차단기 tag는 재시도 child에 넘기지 않는다.
- `coalescing_schedule(queued_stale_after_seconds=...)`(선택): 그보다 오래 QUEUED인 run마다 warning을 남기고, 남은 실행이 그 run 하나뿐이면 이번 tick을 허용한다(대기열은 최대 1건만 는다). 생략하면 기존과 같다.
- 새 `failure_breaker(...)`: 같은 실패 지문(사유|첫 실패 step|원 예외 형식, RetryPolicy 래퍼는 푼다)으로 threshold회 연속 실패하면 schedule tick을 건너뛰는 `should_execute`. 대기는 base에서 시작해 시험 실행이 실패할 때마다 두 배(max에서 멈춤), 대기가 지나면 시험 1회를 허용하고 그 run이 끝날 때까지 기다린다. 열림을 처음 본 실패 run에 `kortravelcommon/breaker=open`·지문·연속 횟수 tag를 남기고 선택 `on_open(context, streak)`을 한 번 부른다. worker·launch 장애·취소·backfill run은 세지 않는다. 상태는 run 이력에서 매번 다시 계산한다. 직접 구현용으로 `failure_streak`·`failure_fingerprint`·`breaker_retry_at`·`FailureStreak`도 공개한다.
- 새 core-only `kortravelcommon.backoff`: `backoff_seconds(attempt, base_seconds, cap_seconds, jitter=0.5)`(지수 증가·상한·비율 jitter)와 `retry_after_seconds(value)`(HTTP `Retry-After` 초·HTTP-date 해석, 잘못되면 None).
- 주소 갱신(`reverse_address`) 실패 행의 `next_retry_at`에 간격 1/4 jitter를 넣었다(같은 장애로 함께 실패한 행이 같은 시각에 몰리지 않게). 상한은 24시간이다(이전 계산의 최대는 약 17시간).
- daemon-pool: primary engine pool을 2+2에서 4+4로 늘렸다(primary 연결 상한 12→24). 대기는 1초 그대로다(수명 잠금 안 대기가 직렬화되어 늘리면 대기자 수만큼 곱해진다).

#### Breaking

공개 함수 시그니처 제거·변경은 없다(인자 추가만). 재시도 sensor의 cursor 형식·순회 순서·대상 창이 바뀌고, 재예약한 parent의 `infra_retry_pending=true`는 다시 읽지 않아 그대로 남는다. daemon 프로세스의 최대 연결 수가 늘어난다.

### 이관

- 소비자는 새 40자리 common SHA로 재핀한다. 재시도 sensor는 코드 변경 없이 새 순회·분류를 쓴다. 배포 직후 첫 tick은 최근 1시간 실패부터 다시 판정하므로 그 창의 사유 없는 launch 실패가 재예약될 수 있다(재시도 상한·기존 child 확인은 그대로). 재시도는 실패 뒤 최소 120초 뒤에 나간다.
- 결정적 오류가 반복되는 schedule은 `should_execute=failure_breaker(project=..., location_name=..., job=job, threshold=3, base_cooldown_seconds=900, max_cooldown_seconds=21600)`을 `coalescing_schedule` 또는 `ScheduleDefinition`에 넣는다. 오류 코드별로 가르려면 오류마다 예외 형식을 나누거나 `fingerprint=`를 준다.
- 오래 QUEUED인 run이 짧은 주기 예약을 막을 수 있는 job은 `queued_stale_after_seconds`를 주기의 몇 배로 준다. STARTED 상한은 job의 `dagster/max_runtime`(RecoveryPolicy)이 맡으므로 주기에 비례하게 낮춘다(5분 job에 14,400초는 과하다).
- daemon-pool 채택 plane은 공유 PG `max_connections`에 daemon당 primary 24 연결 여유가 있는지 확인한다.
- 운영 경보는 `kortravelcommon/breaker=open`·`kortravelcommon/failure_class` tag로 run을 찾을 수 있다.

## ui 0.2.6·tokens 0.1.7·toast 0.1.6 — 선택 칸 터치 영역·아코디언 포커스·Dialog 긴 제목 — 2026-11-23

### 변경

`VirtualTable` 선택 칸(`td`/`th`)은 md(48rem) 미만에서 `h-11`·`w-11`·`min-w-11`·`p-0`이고 체크박스가 가운데에 놓인다. 체크박스의 md 미만 `after`(padding box 14px + 2×15px = 44px)가 칸과 정확히 겹쳐 터치 영역이 44×44px이면서 이웃 행·옆 칸(행 작업 버튼 등)으로 새지 않는다(0.2.5는 44px `after`가 37~41px 안팎 행 밖으로 1~3px, 24~36px 칸 밖으로 수 px 새었다). 칸은 positioned로 만들지 않아 클릭 가능한 행의 inset 포커스 outline·선택 배경이 첫 칸에서 끊기지 않는다. 가상 표는 넓어진 8px을 같은 조건에서 표 최소 폭에 더해 마지막 칸이 행 밖으로 밀리지 않는다. 데스크톱 행 높이·열 폭·터치 영역·보이는 체크박스 16px은 그대로다.

`AccordionContent`는 `overflow-hidden` 대신 `overflow: clip` + `overflow-clip-margin: 4px`로 자른다. 안쪽 컨트롤의 포커스 outline(2px+offset 2px)이 잘리지 않고, 넓은 자식·애니메이션 중 높이는 여전히 잘려 바깥 스크롤 범위에 더해지지 않는다. `overflow-clip-margin`이 없는 WebKit에서는 이전과 같이 잘린다(퇴행 없음).

`DialogContent`가 닫기 버튼을 그릴 때(`showCloseButton` 기본, `unstyled` 아님) 그 안의 `DialogTitle`이 오른쪽 `pr-7`(28px)을 비우고, `DialogTitle`은 `wrap-anywhere`로 공백 없는 긴 토큰도 줄바꿈한다. 긴 제목이 320/390px에서 닫기 버튼과 겹치지 않는다. 여백은 제목 자신의 클래스라 소비자 `className`의 `pr-*`가 이긴다.

시험: `touch-focus-dialog.test.tsx`(클래스 계약), `smoke/touch-focus-browser.spec.ts`(320/390/1440 hit-test·픽셀 outline·제목 글자 사각형 기하, 잘림 대조군 포함). 내장 정책 bytes가 바뀌므로 tokens 0.1.7·toast 0.1.6도 patch를 올렸고 두 패키지의 실행 코드·CSS는 바뀌지 않는다.

#### Breaking

없음. 공개 prop·기본값·`data-slot`은 그대로다. md 미만 선택 칸 높이·폭이 44px이 된다.

### 이관

새 common-ref를 채택하는 소비자는 vendored `@kor-travel/ui` 0.2.6·`@kor-travel/tokens` 0.1.7(toast 사용 시 0.1.6)로 함께 올리고 version·SHA512는 `frontend-artifacts.json`에서 옮긴다(catalog 동결은 이 변경의 main pack 뒤 별도 PR). 앱이 선택 열 체크박스 터치 영역·행 높이를 덮어쓰던 규칙, `AccordionContent`의 `overflow-visible`·내부 padding 보정, Dialog 제목의 `pr-*`·닫기 버튼 위치 보정이 있으면 지운다.

## ui 0.2.5·tokens 0.1.6·toast 0.1.5 — 입력·선택 컨트롤 포커스 — 2026-11-23

### 변경

`Input`·`Textarea`·`NativeSelect`·`SelectTrigger`·`Checkbox`·`Switch`·`AccordionTrigger`·`ScrollArea` viewport·`Badge`(링크로 쓸 때)의 키보드 포커스를 Button·TabsTrigger와 같은 UX-G9.1 레시피(FS-7.8)로 맞췄다: `outline 2px`(`--kt-focus`)·offset 2px 하나만 그린다. 이전의 `outline-none`과 3px 반투명 box-shadow ring(`focus-visible:ring-3 ring-ring/50`)·테두리 색 변화(`focus-visible:border-ring`)를 없앴다. 선택 카드 `FieldLabel`이 내부 컨트롤 포커스 때 그리던 두 번째 ring·테두리와, 이를 숨기려고 `Checkbox`·`Switch`에 있던 `group-has-[:focus-visible]/field-label:*` 보정도 지웠다. `Switch`·`AccordionTrigger`·`Badge`의 `transition-all`은 색·배경·테두리 색 전환으로 좁혔다. `aria-invalid` 표시는 그대로다.

`Checkbox`·`Switch`의 `after` 터치 영역을 md(48rem) 미만에서 44px 이상으로 넓혔다(`::after`는 테두리 안쪽 기준: 체크박스 14px + 2×15px, 스위치 sm 높이 12px + 2×16px). 보이는 크기와 데스크톱 밀도는 바뀌지 않는다. 시험 `field-focus.test.tsx`가 이를 고정한다. 내장 정책 bytes가 바뀌므로 tokens 0.1.6·toast 0.1.5도 patch를 올렸고 두 패키지의 실행 코드·CSS는 바뀌지 않는다.

#### Breaking

없음. 공개 prop·기본값·`data-slot`은 그대로이고 포커스 표시 모양과 모바일 터치 영역만 바뀐다.

### 이관

새 common-ref를 채택하는 소비자는 vendored `@kor-travel/ui` 0.2.5·`@kor-travel/tokens` 0.1.6(toast 사용 시 0.1.5)로 함께 올리고 version·SHA512는 `frontend-artifacts.json`에서 옮긴다(catalog 동결은 이 변경의 main pack 뒤 별도 PR). 앱에서 입력·선택 포커스를 덮어쓰던 클래스(`focus-visible:ring-0`·`outline-none`·추가 `focus-visible:outline-*`)나 전역 `input:focus` 규칙은 지운다.

## ui 0.2.4·tokens 0.1.5·toast 0.1.4 — TabsTrigger 포커스 — 2026-11-21

### 변경

`TabsTrigger`의 키보드 포커스를 0.2.3 Button과 같은 UX-G9.1 레시피(FS-7.8)로 바꿨다: `outline 2px`(`--kt-focus`)·offset 2px 하나만 그린다. 이전의 3px 반투명 box-shadow ring(`focus-visible:ring-[3px] ring-ring/50`)·두 번째 1px outline(`focus-visible:outline-1 outline-ring`)·테두리 색 변화(`focus-visible:border-ring`)가 겹쳐 그려지던 것과 outline까지 전환하던 `transition-all`을 없앴다(전환은 색·배경·테두리 색·그림자만). 테두리 두께는 상태와 무관하게 1px이고 클릭·active 이동은 없다. 시험 `tabs-focus.test.tsx`가 두 variant(`default`·`line`)에서 이를 고정한다. 내장 정책 bytes가 바뀌므로 tokens 0.1.5·toast 0.1.4도 patch를 올렸고 두 패키지의 실행 코드·CSS는 바뀌지 않는다.

#### Breaking

없음. 공개 prop·기본값·`data-slot`은 그대로이고 포커스 표시 모양만 바뀐다.

### 이관

새 common-ref를 채택하는 소비자는 vendored `@kor-travel/ui` 0.2.4·`@kor-travel/tokens` 0.1.5(toast 사용 시 0.1.4)로 함께 올리고 version·SHA512는 `frontend-artifacts.json`에서 옮긴다(catalog 동결은 이 변경의 main pack 뒤 별도 PR). 로컬 tabs wrapper에서 공통 `TabsTrigger`의 ring·outline을 덮어쓰던 클래스(`focus-visible:ring-0`·추가 `focus-visible:outline-*` 등)는 지운다.

## 추가 owned 역할의 공유 Python 이름 — 2026-11-20

### 변경

원래 네 lock의 105개 공유 이름 밖에서 실제 역할/소스 조사로 발견한 49개를 기존 application catalog에 더했다. MCP의 정확 동반 배포를 실제 사용 때만 대조한다. pip/setuptools/wheel은 `buildTool` 분류와 명시적인 `--python-build-tools`로 분리하고 미사용 도구를 설치 대상으로 만들지 않는다. 기존 floor survey·Common Python tree·UI/npm packs는 유지한다.

### 이관

[application 규칙](docs/standards/versions.md#선택-python-application-profile)의 실제 소비 constraints·Python 경계·설치 관측을 따른다. NumPy/AV/pyproj 선택에 맞는 owned 앱 Python metadata와 실제 normal/native를 확인한다. MCP 2 및 미사용 legacy Google 선언 정리는 소비자 API 시험과 함께 이관한다. source/metadata 해석을 전체 운영 동작으로 표시하지 않는다.

## 공유 Python application catalog 확장 — 2026-11-20

### 변경

기존 `--strict-python-application`을 실제 공유 runtime·전이·dev lock 전체의 유한한 catalog로 확장했다. 정확 값·Python 호환 경계·Git SDK source는 `versions.json`이 소유한다. 실제 소비 constraints와 명시적 설치 버전 관측의 교집합을 검사하며 미사용 패키지 설치를 요구하지 않는다. 현재 Dagster/Google SDK 호환 상한과 외부 daemon-pool 프로필을 구분한다.

### 이관

[버전 규칙의 application profile](docs/standards/versions.md#선택-python-application-profile)에 따라 실제 사용하는 shared lock/constraints를 재해석하고, requirements 역할은 실제 Python과 연결한다. 설치 관측은 동작·바이트 증거와 별도다. 기본 floor survey, Common Python package, npm/UI catalog·canonical packs는 바뀌지 않는다.

## ui 0.2.3·tokens 0.1.4·toast 0.1.3 — 관리자 셸 — 2026-11-19

### 변경

소유자 요청에 따라 관리자 화면의 모바일 메뉴를 좌측 drawer로 접고 페이지 제목·설명을 한 줄 상단 바에 둔다([ADR-021](docs/adr/021-admin-shell-left-drawer-and-single-top-bar.md), [T-222](docs/tasks/T-222-admin-shell.md)). `@kor-travel/ui`에 `AdminShell`·`AdminTopBar`·`AdminPageTitle`·`formatAdminTitle`(subpath `admin-shell`)을 더하고 `AppMenu`에 `orientation`(`responsive` 기본·`vertical`·`horizontal`)·`compact`를 더했다. 기존 `AppMenu` 기본 마크업·클래스·prop 기본값은 그대로다. 내장 정책 bytes가 바뀌므로 tokens 0.1.4·toast 0.1.3도 patch를 올렸고 두 패키지의 실행 코드·CSS는 바뀌지 않는다.

Button 포커스를 UX-G9.1 레시피로 바꿨다: 키보드 포커스에서 `outline 2px`(`--kt-focus`)·offset 2px 하나만 그리고, 이전의 테두리 색 변화·반투명 3px box-shadow ring·`outline-none`·`transition-all`을 없앴다. 소비자 wrapper가 덧붙이던 outline·ring 클래스와 전역 `button` 규칙이 이것과 겹쳐 테두리가 두꺼워지거나 이중으로 보이던 문제의 공통 쪽 원인이다.

#### Breaking

없음. 공개 prop·기본값·`data-slot`은 그대로이고 포커스 표시 모양만 바뀐다.

### standards

[ux-guide](docs/standards/ux-guide.md) UX-G1.2(모바일 좌측 drawer MUST)·UX-G1.5(한 줄 상단 바 "영역 - 페이지" + 작은 설명, 앱 설명 금지)·UX-G1.6, [responsive-web](docs/standards/responsive-web.md) RW-9, [ui-contract](docs/standards/ui-contract.md) §4.2·§4.6·§4.7·UC-5를 갱신하고 [frontend-stack](docs/standards/frontend-stack.md) FS-7.8(전역 요소 규칙은 layer 밖 금지, 상태 스타일 금지)을 더했다.

### 이관

새 common-ref를 채택하는 소비자는 vendored `@kor-travel/ui` 0.2.3·`@kor-travel/tokens` 0.1.4(toast 사용 시 0.1.3)로 함께 올리고 version·SHA512는 `frontend-artifacts.json`에서 옮긴다(catalog 동결은 이 변경의 main pack 뒤 별도 PR). 관리자 셸 교체는 각 저장소의 이관 PR에서 한다: 자체 rail·strip·헤더 밴드를 `AdminShell`로 바꾸고, 앱 설명 문구를 지우고, section·title을 `area`·`title`로, meta 또는 description을 `description`으로 옮긴다. 레이아웃에 셸을 두는 앱은 페이지에서 `AdminPageTitle`로 설명·동작을 넘긴다. 사용법은 [UI 안내](packages/ui/README.md#관리자-셸)다.

Button을 쓰는 앱은 0.2.3으로 올리면서 FS-7.8에 맞춰 정리한다: (1) 로컬 `button-variants`의 `buttonInteractionClasses`에서 `outline-solid`·`focus-visible:outline-*`·`focus-visible:ring-0`을 지운다(남길 것은 `disabled:opacity-100 disabled:pointer-events-auto` 같은 앱 정책뿐). (2) `globals.css`의 layer 밖 `button:hover`·`button:active`·`button:disabled`·`button:focus-visible`·`button.secondary`·`button.ghost`·`button.danger`·`.button`과 `input`·`select`·`textarea`·`a`의 `:hover`·`:focus-visible` 규칙을 지우거나, 아직 쓰는 레거시 마크업이 있으면 `@layer components` 안의 `.legacy-button` 같은 앱 접두 클래스로 옮긴다. (3) `:focus-visible` 전역 outline은 `@layer base` 안에만 둔다. Button에 `focus-visible:ring-*`·`focus-visible:border-ring`을 덧붙여 쓰던 호출부는 그 효과가 사라진다(링은 outline 하나). Input·Textarea·NativeSelect·Select·Checkbox·Switch 등 다른 공통 컴포넌트의 포커스 레시피는 아직 UX-G9.1로 바꾸지 않았다(후속 task).

## 공통 Node 축 26.13.1 — 2026-11-18

### 변경

`versions.json`의 `axes.node.recommended`를 22.23.1에서 26.13.1(최신 LTS 줄 26의 최신 patch)로, `image`를 `node:26.13.1-bookworm-slim`으로 올렸다(T-029). `floor`(22.12)·npm 축(12.0.1)·`@types/node`는 그대로다. common 자신의 `.nvmrc`·`engines.node`·lock을 같은 값으로 맞췄고, `frontend.yml`·`consumer-smoke.yml`은 적어 둔 `node-version` 대신 `.nvmrc`(`node-version-file`)와 `axes.npm.recommended`를 읽는다. 생성 정책 `frontend-dependencies.json`과 `ui`·`tokens`·`toast` tarball은 바뀌지 않는다(Node 축은 생성 정책 밖).

### 이관

이 커밋을 호출 SHA와 `common-ref`로 함께 고정하는 소비자는 같은 PR에서 Node를 26.13.1로 옮긴다: 기준 디렉터리(`root`)의 `.nvmrc`와 있으면 `.node-version`, 모든 anchor(`frontends[].package`·`toolchain-manifests`)의 정확 `engines.node`, CI `setup-node`의 Node, `node-dockerfiles`가 가리키는 Dockerfile의 **모든** Node `FROM`(`node:26.13.1-<배포판>@sha256:<digest>`). npm(12.0.1)·`engines.npm`·`packageManager`·`.npmrc`는 그대로이고, 새 Node stage마다 npm 12.0.1 명시 선택도 그대로 필요하다(Node 26 동봉 npm은 11.20.0). T-024 채택 커밋(`e18d189`) 이후 판을 호출하면서 ref를 올리지 않은 소비자는 영향이 없다. 옛 판(`97f8ed9`·`9e16393`)은 main 축을 읽으므로 그 호출자가 모두 옮긴 뒤에 병합한다.

## frontend guard ADR-019 판 — 2026-11-18

### 변경

재사용 `frontend-consumer-guard.yml`이 정책 세 파일(`versions.json`·`frontend-dependencies.json`·`frontend-artifacts.json`)과 Node/npm 도구 축을 common main이 아니라 호출자의 `common-ref`에서 읽는다(ADR-019, T-024). guard 자신의 Node는 그 ref의 `.nvmrc`, npm은 `axes.npm.recommended`로 고른다. 다른 저장소의 호출에서는 호출 SHA와 `common-ref`가 같은지 확인한다. 선택 입력 `root`(기본 `.`)를 더했다. 최신 정본과의 차이는 주간 `frontend-guard-lag-report.yml`(exit 0)로 본다.

### 이관

호출 SHA와 `common-ref`를 T-024가 지정한 채택 커밋 `e18d1892dcc3915a5e6e57ccad550a852b793780`으로 함께 올린 소비자만 새 동작을 얻는다. 옛 판(`55a921b`·`97f8ed9`·`9e16393`)을 호출하는 소비자는 지금과 같다(계속 main을 읽는다). 채택 커밋의 정책은 직전 main과 같아 pinvi·weather·transport·docker-manager·geo·concierge는 SHA 두 자리만 바꾸면 통과한다(evidence). Map은 Node 축이 26.13.1인 T-029 커밋으로 옮긴다.

## ui 0.2.1·tokens 0.1.2·toast 0.1.1 후보 — 2026-11-17

### 변경

정책 정본에서 `vworld-map-web`을 1.0.3에서 1.0.4로, `vworld-map-rn`을 1.0.1에서 1.0.2로 올렸다(maplibre-vworld-react #33·#34). 1.0.4는 `vworld://` 타일 스킴을 문자열로 https로 바꿔 Firefox·Safari에서 바탕지도가 비던 결함을 고쳤다. rn 1.0.2는 web과 대조해 `fitBounds` padding 전달·마커 anchor/offset·명시 `mapStyle`을 고쳤다. `vworld-map-core` 1.0.1은 그대로다.
UI·tokens·toast의 실행 코드와 CSS는 바뀌지 않는다. 내장 `dependency-policy.json`이 새 정본을 담도록 patch 버전으로 올렸다. toast는 빌드 단계가 없어 정책 사본이 루트와 같은지, 세 패키지 버전이 `versions.json`과 같은지를 toast 시험이 확인한다.
docs CI `packages` job은 smoke가 검증한 ui/tokens pack과 toast pack을 `common-release-packs-<source SHA>` artifact로 보관한다.

후보12 동결: producer `938d1db`의 CI pack(ui `sha512-Yk0T…`, tokens `sha512-IF5q…`, toast `sha512-R4UI…`)과 maplibre-vworld-react `79b70997`의 web 1.0.4(`sha512-yuie…`)·rn 1.0.2(`sha512-ZJ6W…`)를 `frontend-artifacts.json`에 고정했다.

### 이관

새 common-ref를 채택하는 소비자는 vendored `@kor-travel/ui` 0.2.1·`@kor-travel/tokens` 0.1.2(toast 사용 시 0.1.1)와, 쓰는 경우 `vworld-map-web` 1.0.4·`vworld-map-rn` 1.0.2를 함께 갱신한다. 산출물 원장의 version·SHA512는 `frontend-artifacts.json`에서 그대로 옮긴다. 기존 common-ref에 고정된 소비자는 바뀌지 않는다. 각자의 고정 SHA에서 정책·정본·checker를 읽기 때문이다.

## 2026-11-12 — 공통 산출물과 소비자 규약 정산

### standards

공통 C11과 소비 앱의 주 이관 PR은 독립 리뷰·정확 CI 후 머지했다. 같은 버전의 산출물 bytes 재발행 금지는 유지한다. Pinvi 모바일 Expo SDK58 네 패치와 필수 Expo Doctor를 [필수 라이브러리](docs/standards/frontend-libraries.md)에 명시했다. 앱별 실제 배포·수용은 별도 확인하며 미완료 앱을 완료로 표시하지 않는다.

이하 과거 후보별 변경 기록:

## 0.2.0 구현 후보 — 2026-11-11

### Breaking

공통 UI의 primitive 엔진을 shadcn/ui Radix로 바꾸고 TanStack9 VirtualTable을 제공한다. Base UI render 합성은 Radix asChild로 이관한다. 공통 표는 가상화 모드에도 의미 있는 table 구조와 ARIA를 유지한다. 기존 Geo div-grid 마크업에 의존한 선택자는 table 계약으로 이관하며 서버 정렬·클라이언트 정렬 의미와 cell 인스턴스 수명을 보존한다. 토큰0.1.1과 정확 React19.3.1을 소비한다.

### 변경

폼·상태·글꼴 공통 경로와 선언·workspace lock·산출물 무결성 검사기를 추가했다. 현재는 소비자 검증과 독립 리뷰 전 후보이며 릴리스·배포 완료가 아니다.

### Fixed

- 긴 Dialog·AlertDialog는 viewport에서 상하 여백을 확보하고 내부에서 스크롤한다.
  끝의 생성·이동·승인 버튼과 상단 닫기에 접근하고, Radix 포털·포커스 복원을 유지한다.
- DialogContent·AlertDialogContent의 overlayProps는 내부 단일 Overlay에 소비자의
  ref·이벤트·className·testid를 전달한다. unstyled(기본 false)는 Content와 내부 Overlay의
  기본 CSS 레시피만 생략하며 Radix 모달·초점·해제 동작과 슬롯은 유지한다.

### 이관

기존 관리자 화면의 별도 viewport 높이 제한은 공통 기본값으로 대체할 수 있다.
public center/sheet처럼 기존 표현을 소유하는 어댑터는 unstyled와 className/overlayProps로
배치·배경·폭·본문 스크롤을 정하고, 취소/진행 중 정책은 기존 Radix 이벤트에서 유지한다.
기본 md의 최대384px을 유지하고, 화면이 좁으면 양옆16px 여백 안으로 줄어든다. sm/2xl의 누락된 최대 폭은
기존 폭 체계의320px/1280px로 연결하고, lg/xl/full도 viewport 양옆16px 여백을 보존한다.
소비자 className의 일반·반응형 최대 폭은 마지막에 적용한다.

### 정책 우회 회귀 수정

정적 재export·타입 참조·리터럴 지연 import/require와 확장 모듈 소스에도 같은 금지 경로 계약을 적용한다. 도달한 linked workspace의 개발 CSS compiler도 버전·bytes를 검사하며 무관한 workspace와 registry 자체의 개발 목록은 섞지 않는다. 기존 실패11개와 추가 확장자 실패4개를 재현하고 정책68개를 통과했다. UI/CSS 실행 파일은 이 수정에서 바뀌지 않는다.

### CSS 빌드 정책 후속 후보

Lightning CSS의 원본 수정 단일 산출물을 웹·모바일의 개발 의존성으로 고정한다. exact SemVer build metadata, 공유 vendor 상대 경로, 개발 그래프의 중첩 bytes, root·Next smoke/example의 lock 및 CI 복사 경로를 함께 검사한다. [정책](docs/standards/frontend-libraries.md)과 [동봉 고지](vendor/README.md)를 따른다. 기존 UI/tokens 등 산출물 재생성과 소비자 반영은 부모 통합 단계다.

### 원본 FocusScope와 전체 전이 산출물 고정

초기 패널의 Shift+Tab 역진입은 원본 Radix 수정1.3.1+kortravel.fix.2의 단일 MIT 배포물로 연결한다. 웹은 file 직접 의존성과 root override로 같은 엔진을 공급하고 앱 source의 개별 Radix import 금지는 유지한다. patchedRadixPackages를 exact 축·artifact에 연결하고 생성 전에 스키마를 검증한다.

루트뿐 아니라 도달한 런타임·빌드·linked workspace 개발 그래프의 모든 공통 artifact 복사본에 동일 version/integrity를 요구한다. 정책175개와 1차 원본 Scope26개·source browser9개에 이어2차 disabled-fieldset·legend 원본38개와 실제 NPM 버전/ESM/CJS를 확인했다. 1차 결과를2차 packed browser 성공으로 합산하지 않는다. 최종 공통 packed browser·소비자·독립 리뷰·CI·배포는 해당 입력에서 별도 검증한다. UI/tokens는 미출시0.2.0/0.1.1의 최종 후보를 한 번 pack하며 출시된 같은 버전을 다른 bytes로 재발행하지 않는다.

## 2026-10-25 — 남은 높이 지도 작업면 후보

UI dev.8에 opt-in MapWorkspace·MapFilterPanel·MapStage와 상세 header/접기를 추가했다. 기존 dev.7 기본값과 스타일은 유지한다. [계약](docs/standards/map-controls.md).

실제 소비자에서 요약35%가 가격을 가리는 후속을 재현해 자연 높이와 상세 동작 최소공간으로
배분하도록 수정했다. 짧은 높이의 필터 접힘·긴 label 접근도 보강했다. 가로/200%의 물리적
내용 부족은 통과로 세지 않으며 [검증 기록](docs/reports/2026-10-25-map-workspace.md)의 v2 절에 남겼다.

## 2026-10-24 — 공용 지도 작업면 후보

- UI dev.7에 지도 종류 아이콘·필터·지도/목록 탭·건수와 실제 좌표/줌·상세 오버레이를 추가했다. Map/Transport/Weather가 공용 API와 스타일을 채택한다. [계약](docs/standards/map-controls.md).

## 2026-10-23 — daemon workspace 갱신 opt-in

- 고정 SDK의 전체 workspace metadata 갱신을 원60초 또는180초로 선택한다.
  원 실패 유예240초·CLI·pool·신호 처리를 보존하며 미설정 기본 동작은 같다.
- 소비자 설치/설정/운영 비용 검증은 별도 gate다.

# CHANGELOG

이 문서는 소비자에게 보이는 변경(패키지 공개 API·CSS·규칙·템플릿)을 기록한다. 형식은 Keep a Changelog(`https://keepachangelog.com/ko/1.1.0/`)를 따르되 단일 파일 안에 패키지별 절(`tokens`/`ui`/`py`/`standards`)을 둔다(브리프 D-18·D-31). 릴리스 시 해당 패키지 절만 `## [<pkg>-vX.Y.Z] - YYYY-MM-DD`로 옮기고 나머지는 `[Unreleased]`에 남긴다. 절차는 [release runbook](docs/runbooks/release.md), 버전 규칙은 [versions](docs/standards/versions.md)가 정본이다. 내부 구현 일지는 [journal](docs/journal.md)에 둔다.

절 제목(`Added`/`Changed`/`Deprecated`/`Removed`/`Fixed`/`Security`/`Breaking`)은 영어, 항목 본문은 한국어다. 0.x minor의 파괴 변경(토큰 이름/의미·`data-slot`/`data-testid`·prop 기본값·정렬 모드·CSS 파일 경로)은 해당 패키지 절에 `#### Breaking`과 이관 절(전→후·alias 유지 기간)을 반드시 두고, patch에는 `Breaking`이 있을 수 없다(D-31).

## [Unreleased]

### ui

#### Fixed

- UI 0.2.2 준비: VirtualTable 루트를 좁은 grid 안에서 축소해 모바일 열을 내부 가로 스크롤로 접근하게 한다. 공개 props·슬롯·정렬 기본값은 유지한다. 정확 축과 내장 정책 동기화에 따라 tokens 0.1.3·toast 0.1.2를 새로 준비하고 기존 공개 자산 bytes는 보존한다. [회귀 검증](docs/evidence/virtual-table-grid-overflow.md).

- TableRow의 색상 전환에서 outline을 제외해 포커스 표시에 전환 지연이 적용되지 않게 한다. 고지의 shadcn CSS 동봉 설명을 실제 상태와 맞춘다. 실제 브라우저 delta 판정은 독립 리뷰에서 확인한다.

- 개발 후보 dev.9의 LoginForm은 SSR·초기 hydration 중 입력과 submit을 native disabled로 닫는다. client handler 준비 후 기존 비동기 pending 포커스·오류·재시도 계약을 유지한다. 공개 props·슬롯·인증 정책은 바뀌지 않는다. [T-217](docs/tasks/T-217-login-hydration-readiness.md).

### Python 회수 sensor tick 예산·정체 경보

- `reconciliation_sensor`에 opt-in `budget_seconds`(콜백에 남은 시간 함수 전달·전용 1-slot 대기 상한)와
  `on_stall`(콜백 예외를 cursor의 정체 시계에 기록하고 임계 경과 시 경보)을 추가한다. 기존 호출은 그대로다.
- core-only `kortravelcommon.stall`(정체 시계)과 `kortravelcommon.pg_errors`(driver import 없는
  SQLSTATE·제약·primary message 추출), `call_with_deadline`의 선택 `slots` 인자를 추가한다.
  사용법과 소비자 책임은 [가이드 §19](docs/runbooks/dagster-adoption.md#19-회수-sensor의-tick-예산과-정체-경보)를 따른다.
- `kortravelcommon.stall`: wall clock이 뒤로 가 `first_failed_at`이 미래가 되면 `observe_failure`가
  같은 key라도 `now`에서 시계를 다시 시작하고, `due_alert`는 미래 `alerted_at`을 경보하지 않은 것으로
  본다. 이전에는 역행 폭만큼 경보가 억제됐다. 그 밖의 동작과 고정 4필드 형태는 그대로다.

### Python daemon PostgreSQL 연결 재사용

- 선택 daemon-pool extra와 정식 kor-travel-dagster-daemon CLI, SQLAlchemy
  kortravel_daemon_pool plugin을 추가한다. daemon 전용 profile에서 최초 세 primary engine의
  연결을 재사용하고 공식 SDK의 임시 instance는 NullPool 수명을 유지한다.
  기존 native timeout과 fork/scope·pool 정리 경계를 보존한다.
  지원 버전·운영 미검증 범위는 [채택 가이드](docs/runbooks/dagster-adoption.md)를 따른다.

### Python native 멱등 제출

- 선택 dagster-webserver extra와 같은 프로세스의 native CLI/schema adapter를 추가한다.
  launchIdempotentRun은 권한을 보존하며 selector/UUID에 영속 native run ID를 부여하고,
  같은 요청의 config/tag 충돌을 거절한다. 기존 native mutation과 core import는 유지한다.
- run별 OS/session lock과 같은 native run-storage connection의 fresh status/submit으로
  stale NOT_STARTED 제출 경합과 잠금 session 유실 뒤 상태 역행을 막는다.
  native Pool.recreate로 webserver 연결 timeout/creator/options를 계승하고 원 pool의
  checkout을 점유하지 않는다. 공식 NullPool/QueuePool만 지원한다.
  정식 console alias와 python-m 진입을 함께 제공한다. native eventlog의 실패 시도와
  권위 run상태·지원 coordinator/저장소·busy 재시도·운영 미검증 경계는
  [가이드](docs/runbooks/dagster-idempotent-launch.md)를 따른다.

### Python 주소 갱신 집계 보정

- 최근 정상 확인 시각을 현재 원천·동일 좌표의 파생 결과에서만 집계한다.
  제외·삭제·이동한 위치의 과거 결과는 보존하되 현재 확인 시각에 섞지 않는다.
  같은 좌표의 재시도 실패는 마지막 정상 확인일을 유지한다.

### Python 다중 job 인프라 재시도

- infrastructure_retry_sensor_for_jobs가 명시 job/policy의 기존 엄격 판정을 한 failure
  page·cursor·tick budget으로 공유한다. 기존 단일 API·Common34 정산과 native 설정은 유지한다.
- [적용 가이드](docs/runbooks/dagster-multi-job-retry.md)의 센서 전이·pending·운영 미검증 경계를 따른다.

### Python 경량 HTTP 생존 점검

- core-only `kortravelcommon.http_health` 함수·CLI: loopback GET 한 번, 전체 deadline·16KiB 헤더·strict2xx·조용한 종료 코드를 제공한다.
- redirect·본문·재시도와 앱별 경로·운영 재시작은 포함하지 않는다. [적용 가이드](docs/runbooks/http-health-probe.md)를 따른다. 소비자 실제 채택·운영 효과는 후속이다.

### Python 조회 전용 gRPC health

- 선택 grpc-health extra와 grpc_health의 live/ready API·quiet CLI를 추가한다.
  기대 repository 검증·공유 논리4초·자동 RPC retry/proxy 우회 차단을 제공하며 기존 API는 유지한다.
- 조회는 run/DB/프로세스를 변경하지 않는다. 소비자의 기존 reaper/kill 책임 분리와
  실제 배포·운영 효과는 후속이다. [가이드 §14](docs/runbooks/dagster-adoption.md#14-생존정의-준비-조회와-복구-동작-분리)를 따른다.

### Python 고정 phase 예약 분산

- Dagster 의존성이 없는 `kortravelcommon.scheduling.staggered_cron`을 추가한다.
  명시적인 분 주기/phase로 일일 예약 횟수를 보존하며 잘못된 주기·bool을 거절한다.
  소비자 적용·실제 CPU/RSS·수집 신선도 실측은 후속이며 이 함수만으로 보장하지 않는다.

### Python HTTP 조회 보강

- `http` extra와 `bounded_request`: plain 응답 크기·전체 읽기 deadline·별도 정리 예산을 제한한다.
- Map·PinVi에서 재사용할 때 HTTPX 인증 중간 응답과 response hook의 body cap 우회를 차단한다.
- 기존 core/Dagster API는 유지하며 HTTP 소비자는 `http` extra로 이관한다. 상세는 [적용 가이드](docs/runbooks/dagster-adoption.md#9-graphql상태-조회의-응답과-대기-상한)를 따른다.

### 실행 복구와 운영 UI 개발 후보

- UI `0.1.0-dev.6`: 모바일 표 가독성과 내부 keyboard 스크롤을 보강하고 기본 상세OFF 구성의 grid 너비 전파를 막는다. 기존 dev.3/4/5 artifact bytes는 보존한다.

- UI `0.1.0-dev.4`: PinVi 채택에서 실행 상한 미확인과 일반 지연 경고를 구분한다.

- UI `0.1.0-dev.3`: geo의 상태 카드·목록/상세·코드 위치·tick 표시를 비교해 공용 계약으로 새로 구현했다.
  선택 상세(`showRunDetails`)와 코드 위치(`showRepositories`)는 기본적으로 꺼져 있으며 앱이 상세를 주입할 수 있다.
  실행 검색·상태 필터·센서 tick과 조회 실패 시 마지막 snapshot 경고를 제공한다.

#### Breaking

- `DagsterRun.maxRuntimeSeconds`가 `number | undefined`에서 `number | null | undefined`로 넓어진다.
  기존 값을 읽어 number-only 변수/콜백에 전달하던 코드는 null guard가 필요하다.

- 실행 표는 전체 행을 한 번에 표시하던 방식에서 페이지당 50행으로 바뀐다. 전체 조회 결과의 집계·검색은 유지한다.
- `DagsterSchedule.jobName`은 확인되지 않은 작업을 표현하기 위해 `string | null`이 된다.

#### Migration

- 실제 run tag의 양수 cap은 숫자, cap을 확인하지 못한 run은 null을 전달한다.
  cap을 읽을 때 `typeof value === "number" && Number.isFinite(value) && value > 0`으로 좁힌다.
  속성을 생략한 소비자는 기존 600초 heuristic을 유지하지만 상세의 “지연 판단 기준” 문구를 받는다.
  null·잘못된 숫자는 “미확인”이며 cap 기반 stalled count에 포함하지 않는다.
  기존 dev.3 bytes는 유지하고 nullable 표현이 필요한 소비자만 dev.4 artifact로 이관한다.

- 실행 행 전체를 DOM에서 검사하던 소비자는 페이지 이동 또는 검색으로 찾는다. 행 식별자와 기존 `data-slot`은 유지한다.
  자세한 채택은 [Dagster 적용 가이드](docs/runbooks/dagster-adoption.md)의 운영 UI 절을 따른다.
- `schedule.jobName`을 문자열 함수에 전달하던 소비자는 먼저 null 여부를 확인한다. API가 작업 정보를 제공하지 않으면
  null을 전달한다. 접힌 행은 `스케줄 · 이름`, 작업 상세는 `미확인`으로 표시하며 `jobLabel`에 스케줄 이름을 전달하지 않는다.

- UI `0.1.0-dev.2`: transport 채택 시 필요한 5분/4시간/8시간 주기를 한국어로 표시한다.
  하루/시간 경계에서 균등하지 않거나 잘못된 cron은 추측하지 않고 원본을 유지한다.
  실행·스케줄 표의 키보드 진입과 종료된 실행의 경과 시간도 보존한다.

- Python `kortravelcommon.dagster`·`deadline`: 멱등 job의 제한된 인프라 재시도, 중복 예약 합침, 주입형 lease 회수 sensor와 호출 대기 상한.
- native retry 미설정 instance용 `infrastructure_retry_sensor`: 실패 기록을 100건씩 순환 조회하고,
  metadata 장애 후 같은 기록을 다시 확인한다. native/fallback 예산을 합산하며 부분 실행 확대와
  이전 실행 상태 태그 전달을 막는다. 동기 호출은 종료 전까지 프로세스당 4개 상한을 유지한다.
- UI `0.1.0-dev.1`: weather에서 추출한 `DagsterOperations`, snapshot 타입/표시 함수와 범위가 한정된 CSS. 앱이 인증·조회·URL·label을 주입한다.

### tokens

#### Added

- `@kor-travel/tokens` 계약: `--kt-*` 의미 토큰(surface 4·text 4·icon·border·control-line·brand 4·focus·status 4+tint·overlay·radius 2·control 2·rail·duration 2·ease 2·shadow 2·z 5·font 스택), admin/consumer 프로필, `.dark` 값 완비·활성화 opt-in, 대비 검사 규칙, 정본 `tokens.css`와 생성물(`tokens.json`·`tokens.ts`·`tailwind-preset.cjs`), 레거시 어휘 shim `aliases/map-vocabulary.css`. 패키지 실물은 T-101([design tokens](docs/standards/design-tokens.md)).
- T-102에서 map·weather·geo 공통 어휘를 `--kt-*`로 연결하는 선택 shim, weather의 `--rail`·font·spacing·panel radius 오버라이드 예제, CSS 문법·import closure·mode·경로 경계를 검사하는 `check_aliases.py`를 추가했다. shim은 map의 `radius-md` control 의미를 유지하고 weather 예제에서 panel 의미를 앱 소유로 재선언한다([T-102](docs/tasks/T-102-map-vocabulary-shim.md)).

#### Breaking

- T-104에서 `shadcn.css`는 `--chart-1..5`를 선언하지 않는다. 차트 슬롯은 common 값이 아닌 소비자 앱 소유 계약으로 확정했으므로, 채택 앱은 `shadcn.css`를 로드하기 전 또는 같은 프로필 스코프에서 다섯 슬롯을 직접 선언해야 한다. `--background`·`--foreground` 등 semantic 파생 alias는 그대로 유지된다.

#### Migration

- 기존 common fallback을 사용한 앱은 차트 팔레트의 실제 색을 앱의 `:root`와 `.dark` 또는 `[data-kt-surface]` 스코프에 옮긴 뒤 CSS 산출물에서 `--chart-1..5`가 존재하는지 확인한다. common은 차트 색을 결정하거나 스코프에서 재선언하지 않는다. 채택 PR은 전·후 값 diff와 6폭 시각 기준선을 evidence로 남긴다([consumer adoption](docs/runbooks/consumer-adoption.md) §4.4·§5).

#### Fixed

- T-101 post-fix에서 DTCG 2025.10 자료형·`$root` 계층·alias/profile 참조를 생성기에서 보장하고, build 전 생성물 drift 검사·dark 전수 값 비교·Tailwind v3/v4 유틸리티·OS/class dark 상속·Tailwind 없는 hairline 규칙을 고정했다. 두 독립 적대 리뷰어가 초기 12건을 모두 수정된 것으로 재현했다([최종 리뷰](docs/reviews/adversarial/2026-09-07-t101-post-fix-01.md)).

### ui

#### Added

- T-215 개발 후보: `LoginForm`·`LoginError`·`LoginStatus`, 주입형 `AppMenu`, 안전한 로컬 경로·활성 경로·로그인 오류 함수와 여섯 프로젝트 예시를 추가했다. 신규 API이므로 기존 계약의 파괴 변경은 없다. 정식 릴리스·소비자 채택은 미완료다.

- `@kor-travel/ui` 계약 초안: React 19 전용(peer `^19.0.0`), overlay만 `@base-ui/react`·비-overlay는 native + `useRender`, `kt-` 접두 유틸리티만 사용, Button·DataTable 계약(`manualSorting` 기본 `true`), 마크업 계약(`data-slot`·`data-testid`·heading·sr-only), `@kor-travel/ui/cn`. 패키지 실물은 T-201([ui contract](docs/standards/ui-contract.md)).

### py

#### Added

- `kor-travel-common`(import `kortravelcommon`) 구조 초안: hatchling, `requires-python >=3.11`, core는 stdlib+pydantic, extras `[api]`·`[db]`·`[dagster]`·`[testing]`·`[http]`, 모듈 우선순위(export CLI·health·time·quality → settings·db·request_id·metrics → errors·security_headers·cors·trusted_proxy·testing·alembic·http·dagster), 인증은 범위 밖. 패키지 실물은 T-302([backend stack](docs/standards/backend-stack.md)).

### standards

#### Added

- T-103에서 `kt_contrast.py`의 대비·baseline 검사와 `ux_lint.py`의 UX 금지 패턴·Git 추가행 검사, 4앱 조사 예제·빈 baseline 템플릿을 추가했다([도구](tools/README.md)).
- common CI의 고정 액션·읽기 권한·두 OS 검증과 source SHA 확인을 구현했다. 비밀·운영 주소 guard의 스냅샷/예외/실패 계약 및 branch protection 절차를 추가하고 조사 문서의 민감 값을 치환했다(T-009).

#### Breaking

- MDX UX 검사는 Python 단독 실행 대신 Node와 common 루트의 잠긴 파서를 요구한다. 실행 전에 `npm ci --ignore-scripts`를 수행하고 `tools/mdx_mask.mjs`를 포함한 checkout을 사용한다. 잘못된 MDX·파서 미설치는 exit 2이며 수동 해석 fallback은 없다. 기존 본문 `const`·`//`·들여쓰기 추정 대신 실제 MDX 문법을 적용한다. 실행 코드는 ESM·표현식·JSX에, 문서 인용은 fence/inline code에 두는 이관 예와 근거는 [ADR-016](docs/adr/016-mdx-parser-for-ux-lint.md)에 있다.

#### Changed

- npm·PyPI 게시·이름 확보 계획을 제외하고 파일 배포용 식별자를 확정했다. 검증한 common 후보를 보존한 뒤 다음 minor 구현을 진행하며, 실제 소비자 검증과 정식 발행은 별도 gate로 유지한다([ADR-014](docs/adr/014-common-implementation-without-registry-publishing.md)).
- T-104 대비 계약은 일반 텍스트·상태 텍스트 4.5:1, 비텍스트 아이콘·컨트롤 경계·focus·tint mark 3:1로 정렬했다. `surface-muted`를 읽기 배경으로 사용하는 앱은 4.5:1 쌍을 추가한다.

#### Fixed

- 버전 검사기가 정책 중첩 오타·역전 범위·예외 중복/만료를 검출하고 npm 사전 배포·별칭·shrinkwrap을 미확인으로 표시한다. optional·상위 hoist·전이 설치본을 대조한다(T-005). 7개 소비자 고정 입력 보고를 정책 값과 분리한다.

- SPDX 출처 대조의 경로 별칭·표 공백·qualified geo 우회를 수정하고, 설정 템플릿에 출처 기록과 라이선스를 함께 전달하는 배치 절차를 추가했다.

- T-003: geo 설정 템플릿 6개의 누락된 출처·GPL-3.0-only 고지를 보완했다. 도입 후보의 고정 버전 라이선스 원문과 저작권 사본을 보존하고, SPDX·출처 대조 도구를 추가했다. 설정을 복사할 때 [파일별 고지](templates/agent-config/README.md)도 함께 유지한다.

#### Added

- 규칙 문서 초안(`docs/standards/`: design-tokens·ux-guide·responsive-web·frontend-stack·ui-contract·openapi·backend-stack·ci-deploy·licensing·versions·agent-conventions)과 예외 레지스트리 `openapi-exceptions.yaml`.
- T-010에서 `versions-check`·`contrast-check`·`docs-check` 재사용 workflow와 두 fixture `workflows-selftest`, 고정 SHA 소비자 핀 레지스트리, GPL 승인·digest·tarball metadata를 닫힌 입력으로 검사하는 `consumer_smoke.py`를 추가했다. 실제 소비자 dispatch와 주간 실행은 T-010a 외부 gate다.
- 버전 레지스트리 `versions.json` v1(floor/recommended/exceptions/blocked/enforce)과 `tools/check_versions.py` report 모드, 소비자 매니페스트 규약 `kor-travel-common.consumer-manifest.v1`.
- 소비자 배포 템플릿 `templates/`(AGENTS 공통 절·CLAUDE 포인터·consumer PR·채택 체크리스트·dependabot·ESLint 조각).
- 배포 채널·태그·SemVer 0.x 규칙, 소비자 채택·릴리스 runbook, 2인 독립 적대적 리뷰 gate, PR 본문 6항목 템플릿.
- 저장소 골격: canview 계층 문서(`AGENTS.md`→`docs/README.md`→`docs/resume.md`→task), ADR-001~013, 리뷰 archive, validator 2종(`validate_document_links`·`validate_plan`)과 회귀 테스트, CI `docs` job.
- 고지·출처 파일: `NOTICE`, `THIRD_PARTY_NOTICES.md`, `PROVENANCE.md`, `CONTRIBUTING.md`(SPDX 헤더·AI 보조 생성물 조항).

#### Fixed

- 미해석 버전·빈 입력·정책 오타·부정확한 URL ref가 검사 성공으로 처리되던 경우와 Linux에서 inline code를 Markdown 링크로 오인하던 경우를 회귀 시험으로 고정했다.
- [ADR-013](docs/adr/013-package-release-execution-contract.md)에 릴리스 순서·UI peer·공개 Python facade·승인 소비자 선택을 정리했다. 최초 릴리스 전 계획 정정으로 소비자 설치 변경은 없으며 이후 구현·pack/wheel 계약 시험은 각 상세 task가 소유한다.
