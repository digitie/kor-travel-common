# UX 가이드 — admin·사용자 표면 공통 규칙(UX-G0~G9)

이 문서는 kor-travel 제품군 웹 화면의 구조·밀도·상태·접근성·문구 규칙의 정본이다. 색 값, 메뉴 항목, 권한, 라우트는 앱이 정한다(UX-G0.1). PC와 모바일의 수치는 [responsive-web](responsive-web.md), 토큰은 [design-tokens](design-tokens.md), 컴포넌트 마크업은 [ui-contract](ui-contract.md)가 정본이다.

마지막 갱신: 2026-12-25(UI 1.13.0 코드와 대조). 근거 열의 약칭: `ux` = [ux-patterns 조사](../survey/cross/ux-patterns.md), `dt` = [design-tokens 조사](../survey/cross/design-tokens.md). 조사는 2026-09의 기록이며 지금 앱의 상태가 아니다.

## 0. 적용 범위와 수준

| 항목 | 규칙 |
|---|---|
| 규칙 ID | `UX-Gn.m`(장 n, 규칙 m). 조사 §2의 번호와 같다 |
| 수준 | **MUST**와 **SHOULD**. 보안 경계에 닿는 규칙(UX-G6.6·G7.3)은 늘 MUST다 |
| 신규와 기존 | 새 코드는 MUST를 예외 없이 따른다. 남은 위반은 앱의 baseline(§5)에 적고 **새 위반만** 막는다 |
| 장 분리 | §1은 관리 화면, §2는 사용자 화면이다. 밀도 규칙이 달라 한 규칙을 두 표면에 그대로 적용하지 않는다(`ux` G0.2) |
| 검사 | grep으로 찾을 수 있는 금지 패턴(§4)은 `tools/ux_lint.py`가 본다. 나머지는 리뷰와 e2e로 본다 |
| 엔진 | 공용 창은 Radix, 공용 토스트는 `@kor-travel/toast`다. 어느 것을 쓸지는 앱이 정한다. 이 문서는 동작을 정한다 |
| 인용 금지 | Hallmark SKILL 본문과 앱의 `design.md` 원문을 옮기지 않는다([licensing](licensing.md)) |

## 1. admin 표면

### UX-G0. 범위와 소유

| ID | 규칙 | 수준 | 근거 |
|---|---|---|---|
| UX-G0.1 | common은 구조·밀도·상태·접근성·문구 규칙을 소유하고, 브랜드 색·nav 항목·권한·라우트는 앱이 소유한다 | MUST | `ux` G0.1(5앱 동일 선언) |
| UX-G0.2 | admin 표면과 사용자 표면은 장을 분리하고, 한 앱에 공존할 때는 스코프 셀렉터(`[data-kt-surface]`)로 밀도를 나눈다 | MUST | `ux` G0.2, `dt` §3.6.5 |
| UX-G0.3 | 규칙 문서는 grep 가능한 금지 패턴 목록(§4)을 포함하고, 도구가 그 목록만 검사한다 | MUST | `ux` G0.3, D-13 |

### UX-G1. 셸(Rail-Workbench)

| ID | 규칙 | 수준 | 근거 |
|---|---|---|---|
| UX-G1.1 | 데스크톱(≥1024px): 좌측 rail 16rem, 접힘 4rem. 접힘 상태는 `localStorage "<app>:sidebar-collapsed"`에 저장 | MUST | `ux` G1.1(4앱), C1·C2 |
| UX-G1.2 | <1024px: rail을 숨기고 상단 바 왼쪽 메뉴 버튼(`aria-expanded`·`aria-controls`)으로 여는 좌측 off-canvas drawer를 쓴다. drawer는 UX-G4.8의 모달 접근성 계약(포커스 가둠·Esc·배경 비활성·포커스 복원)을 만족하고, 메뉴 이동 시 닫고 본문으로 포커스를 옮기며, reduced-motion에서 움직임을 끈다. 메뉴를 본문 위 가로 strip으로 쌓지 않는다. 공통 구현은 `AdminShell`([ui-contract](ui-contract.md) §4.7) | MUST | 소유자 결정 2026-11-19, [ADR-021](../adr/021-admin-shell-left-drawer-and-single-top-bar.md) |
| UX-G1.3 | skip link → `<main id="main-content" tabIndex={-1}>`(링 끔은 이 컨테이너만). 대상 id는 앱이 바꿀 수 있으나 한 앱에 하나 | MUST | `ux` G1.3(5앱) |
| UX-G1.4 | 활성 nav = `aria-current="page"` + 색 이외의 형태(좌측 2px brand mark) + `bg-kt-brand-tint` | MUST | `ux` G1.4(4앱), C5 |
| UX-G1.5 | 페이지 제목은 PC·모바일 모두 화면 맨 위의 한 줄 상단 바(약 48px, 아래 hairline)다: [메뉴 버튼(모바일)] → `h1` "영역 - 페이지"(예: "날씨 - 날씨지도") → 작은 설명(한 줄 말줄임, 전체는 `title` 속성) → 오른쪽 actions(primary ≤1, secondary ≤2). 앱 설명 문구(예: "Weather Scraper / admin")와 별도 section·meta 줄을 두지 않는다. 현재 pathname 문자열을 헤더에 노출하지 않는다 | MUST | 소유자 결정 2026-11-19, [ADR-021](../adr/021-admin-shell-left-drawer-and-single-top-bar.md) |
| UX-G1.6 | 로그아웃은 rail footer(데스크톱)/drawer footer(모바일). 별도 사이트 footer 없음 | MUST | `ux` G1.6(4앱), ADR-021 |
| UX-G1.7 | nav 정본은 셸 밖 모듈(`admin-pages.ts` 형태)에 두어 h1·nav 라벨·e2e가 같은 문자열을 소비한다. 활성 판정(longest-prefix)은 단위 테스트로 고정 | SHOULD | `ux` G1.7 |
| UX-G1.8 | 우측 inspector rail(`--kt-rail` 22rem)은 `xl`(1280px) 이상에서만 2열 | SHOULD | `ux` G1.8(2앱) |
| UX-G1.9 | nav 항목의 접근성 이름은 라벨만이다. 스프린트·상태 같은 운영 정보는 `data-*` 또는 시각 보조 텍스트로 둔다 | MUST | `ux` C20, D-13 |

### UX-G2. 목록 화면

| ID | 규칙 | 수준 | 근거 |
|---|---|---|---|
| UX-G2.1 | 툴바는 `FilterBar/FilterField/FilterActions`: 가시 라벨 위·hint 아래·wrap, 가로 스크롤 금지. 정렬은 컬럼 헤더, page-size는 pager | SHOULD | `ux` G2.1(2앱) |
| UX-G2.2 | 표는 4상태(loading skeleton + `aria-busy` / empty / error + `다시 시도` / data)를 표 내부에서 렌더한다 | MUST(공용 `VirtualTable`을 쓸 때) / SHOULD | `ux` G2.2, D-09 |
| UX-G2.3 | 서버 페이징 목록은 서버 정렬(`manualSorting: true`). 클라이언트 정렬은 전체 데이터를 보유한 목록에만. "현재 페이지 안에서만 정렬"을 사용자에게 숨기지 않는다 | MUST | `ux` G2.3, C10, D-09 |
| UX-G2.4 | pager 라벨 `첫 페이지/이전/다음/마지막 페이지`, 요약 `페이지 n / m · 총 N건`, 경계는 native disabled, 전환 중 `loading`(포커스 유지) | SHOULD | `ux` G2.4(2앱) |
| UX-G2.5 | 행 선택 목록은 `role="listbox"/"option"` + roving tabindex(↑↓/Home/End). 선택 = tint + 2px mark. disabled 사유는 흐리지 않고 `title`로 | SHOULD | `ux` G2.5 |
| UX-G2.6 | 행 체크박스 접근성 이름 `"{행 라벨} 선택"`, bulk 액션은 선택 시 표 위 `role="region"` 바 | SHOULD | `ux` G2.6 |
| UX-G2.7 | 모바일 표 대체(카드)는 표와 같은 데이터·testid 계약을 유지한다 | SHOULD | `ux` G2.7(2앱), [responsive-web](responsive-web.md) §10 |

### UX-G3. 상세·편집

| ID | 규칙 | 수준 | 근거 |
|---|---|---|---|
| UX-G3.1 | 섹션 컨테이너는 1층(카드 안 카드 금지). 공용 부품은 `AdminSectionCard`(`headingLevel`) | MUST | `ux` G3.1(6앱) |
| UX-G3.2 | 상세 dl은 `DetailList`: `—` null glyph, 식별자 mono, `tabular-nums`, copyable·help 슬롯 | SHOULD | `ux` G3.2(3앱) |
| UX-G3.3 | 폼 필드 = 라벨 위 · 컨트롤 · 메시지 슬롯 1개 예약(error가 hint를 대체). `aria-describedby`는 표시 중인 메시지만. required `*`는 `aria-hidden`이고 접근성 이름에서 제외 | SHOULD | `ux` G3.3(admin·user 동일) |
| UX-G3.4 | 제출 실패 시 첫 오류 필드로 포커스(규칙 순서 = 포커스 순서) | SHOULD | `ux` G3.4(2앱) |
| UX-G3.5 | 파괴적 설정 변경은 저장 전 변경 전/후 diff 미리보기 | SHOULD | `ux` G3.5 |
| UX-G3.6 | dirty 이탈 경고(`beforeunload`) | **규칙 없음**(§8) | `ux` G3.6·§5-2 |

### UX-G4. 피드백

| ID | 규칙 | 수준 | 근거 |
|---|---|---|---|
| UX-G4.1 | 성공은 조용히: 자기 영역이 다시 그려지는 mutation은 토스트를 띄우지 않고, 교차 페이지 효과만 토스트. 성공을 알리는 Alert를 두지 않는다. 화면에 남아야 하는 결과(예: 저장 구역의 안내)는 그 자리에 적는다. 토스트 엔진은 앱이 고르며 공용 `@kor-travel/toast`를 쓸 수 있다 | MUST | `ux` G4.1, C8, D-09 |
| UX-G4.2 | 오류는 what / why / what-to-do 3부 + 회복 행동 1~2개. stack trace만 남는 dead-end 금지. 요청 번호가 있으면 항상 노출 | MUST | `ux` G4.2, C19 |
| UX-G4.3 | 런타임 오류는 chunk/RSC/network 계열에 한해 같은 pathname 1회 hard reload(`sessionStorage` 플래그), 반복 시 오류 패널. 공용 부품은 `AppErrorPanel`과 `error-recovery`다 | MUST | `ux` G4.3(5앱), C19 |
| UX-G4.4 | 빈 상태 = 좌측 정렬, 무엇이 비었나 1문장 + 다음 행동 1개. dashed 테두리·가운데 정렬·아이콘 타일 금지 | MUST | `ux` G4.4, C11 |
| UX-G4.5 | 로딩: 형태가 정해진 목록/카드는 Skeleton(`aria-hidden`, 감싸는 영역 `aria-busy`), 인라인 액션은 버튼 스피너(라벨 유지), 페이지 스피너는 목적지 불명확한 대기만 | SHOULD | `ux` G4.5 |
| UX-G4.6 | 파괴적·비가역 행동은 공용 확인 다이얼로그: 질문형 제목 + 결과 1줄, **동사 라벨 필수**(`확인`/`OK`/`예` 금지, 기본값 없음), 취소 초기 포커스, destructive 채움은 다이얼로그 안에서만. `window.confirm` 금지(§4 P8) | MUST | `ux` G4.6, C7 |
| UX-G4.7 | 가역 행동은 즉시 실행 + Undo 스낵바(`role="status"`), 마지막 1건 | SHOULD | `ux` G4.7 |
| UX-G4.8 | 모달 접근성 계약: 열릴 때 포커스 이동, Tab trap, Escape 닫기, 닫힐 때 트리거로 복원(트리거와 떨어진 창은 `useDialogFocusReturn`으로 연 자리에 돌려준다), body scroll lock, 배경 `inert`. 한 화면에 두 모달 스택을 섞지 않는다. 공용 `Dialog`·`AlertDialog`(Radix)가 이 계약을 지킨다 | MUST | `ux` G4.8(3앱), C18 |

### UX-G5. 상태 표현

| ID | 규칙 | 수준 | 근거 |
|---|---|---|---|
| UX-G5.1 | 5-tone: `success`(활성·완료) · `warning`(사람 결정 대기·저하) · `destructive`(실제 잘못된 것만) · `info`(정보·기계 진행 중) · `neutral`(보관·비활성·정상 취소) | MUST | `ux` G5.1, C9 |
| UX-G5.2 | enum raw 렌더 금지. 라벨은 `statusLabel()` 단일 정본, 같은 한글 라벨은 같은 tone(테스트로 잠금) | SHOULD | `ux` G5.2 |
| UX-G5.3 | 배지는 dot + 텍스트(색 단독 의미 전달 금지) | MUST | `ux` G5.3(4앱) |
| UX-G5.4 | HTTP 코드 tone: 2xx neutral · 3xx info · 4xx warning · 5xx destructive | SHOULD | `ux` G5.4 |
| UX-G5.5 | 상태색은 dot·배지·소수치 강조에만. 큰 표면 채움 금지 | SHOULD | `ux` G5.5(2앱) |
| UX-G5.6 | 값 없음은 `—`, 단위는 값이 있을 때만, 로딩 중 가짜 0 금지. stale·추정 값을 확정값처럼 렌더하지 않는다 | SHOULD | `ux` G5.6, [canview 체크리스트](../survey/cross/canview-structure-checklist.md) A6.13 |

앱이 다른 이름의 상태를 쓰면 앱이 다섯 색에 잇는 표를 둔다. 뜻이 확인되지 않은 상태의 색은 짐작으로 바꾸지 않는다.

### UX-G6. 위험 작업

| ID | 규칙 | 수준 | 근거 |
|---|---|---|---|
| UX-G6.1 | 복원·교체류는 단계형(선택 → 미리보기 → dry-run → 확인·실행) + typed confirmation(정확 문구 입력, 복사 버튼 없음, 일치 여부 `aria-live`) | SHOULD | `ux` G6.1 |
| UX-G6.2 | 확인 문구에 영향 범위(대상 수·이름·DB 포함 경고)를 명시 | SHOULD | `ux` G6.2 |
| UX-G6.3 | 장기 작업은 phase 목록 + 상태 아이콘으로 진행 표시 | SHOULD | `ux` G6.3 |
| UX-G6.4 | 필요 역할을 다이얼로그 안에 안내 | SHOULD | `ux` G6.4 |
| UX-G6.5 | UI에서 막은 작업은 CLI 명령 원형을 제시(`CopyableCommand`) | SHOULD | `ux` G6.5 |
| UX-G6.6 | 개발 전용·위험 버튼은 클라이언트 게이트만으로 부족하다. 서버가 차단해야 하며 UI 숨김을 "유일한 방어선"으로 두지 않는다 | MUST(보안) | `ux` G6.6, [openapi](openapi.md) |

### UX-G7. 로그인

| ID | 규칙 | 수준 | 근거 |
|---|---|---|---|
| UX-G7.1 | 로그인 폼은 한 열이고 이름은 글자로 쓴다. 카드 테두리와 아이콘 타일을 두지 않는다. 오류 live region은 늘 렌더한다. 보내는 중에는 단추가 `loading`이라 탭 순서가 바뀌지 않는다. 관리 화면은 로그인 전에도 메뉴 자리를 그 서비스의 색으로 보인다(`AdminLoginPage` `railService`) | MUST | `ux` G7.1, C15 |
| UX-G7.2 | 오류 문구는 상태 코드/오류 코드 → 한국어 맵(503 설정 누락 / 429 시도 제한 / 403 출처 / 기타 자격 증명) | MUST | `ux` G7.2(5앱) |
| UX-G7.3 | `next` 리다이렉트 경로는 로컬 경로만 허용(`sanitizeLocalPath`) | MUST(보안) | `ux` G7.3 |

공용 부품은 `LoginForm`과 `AdminLoginPage`다([ui-contract](ui-contract.md) §4.7). 계정, 세션 저장소, 시도 제한의 설정은 앱이 정한다([ADR-015](../adr/015-common-shared-systems-scope.md)).

### UX-G8. 도움말·복사·JSON·지도

| ID | 규칙 | 수준 | 근거 |
|---|---|---|---|
| UX-G8.1 | HelpTip: 마우스를 올리거나 초점이 가면 tooltip, 누르면 popover다. 누를 때만 여는 것도 된다(`ClickHelpTip`). 눌리는 자리는 마우스 화면 24px 이상, 터치 화면 44px이다. `ClickHelpTip`은 앱이 이 크기를 맞춘다. 이름은 `도움말: {label}`이고 `ClickHelpTip`은 `label` 그대로다 | 눌리는 자리 MUST / 나머지 SHOULD | `ux` G8.1, C17 |
| UX-G8.2 | CopyButton: 성공하면 아이콘이 바뀌고 sr-only live로 `복사됨`을 알린다. 복사하지 못하면 앱의 알림으로 직접 고르라고 알린다 | SHOULD | `ux` G8.2 |
| UX-G8.3 | JSON은 `JsonViewer`(mono 12px, `—`, copyable, destructive tone) 또는 접이식 | SHOULD | `ux` G8.3 |
| UX-G8.4 | 지도 화면은 공용 틀과 부품을 쓴다. 관리 화면은 [map-controls](map-controls.md), 공개 화면은 `map-shell`과 `detail-sheet`([UI README](../../packages/ui/README.md#공개-지도-화면의-틀))다. VWorld 배경지도 패키지(`maplibre-vworld-*`)와 표식의 뜻은 공용 범위 밖이다 | SHOULD | `ux` G8.4, C22 |

### UX-G9. 접근성·모션·타이포(횡단)

| ID | 규칙 | 수준 | 근거 |
|---|---|---|---|
| UX-G9.1 | focus 링 = `outline 2px` 불투명 토큰 + offset 2px, 즉시 표시(transition 밖). `outline-none` 금지. 끄는 자리는 프로그램 포커스 컨테이너 닫힌 목록뿐 | MUST | `ux` G9.1, [design-tokens](design-tokens.md) TK-8 |
| UX-G9.2 | `disabled`와 `aria-disabled` 두 벌. 진행 중은 `aria-busy` + `aria-disabled`(native disabled 안 걺, 포커스 유지). 흐림은 root가 아니라 라벨 자식 래퍼에만 | MUST | `ux` G9.2, D-09 Button |
| UX-G9.3 | reduced-motion 전역 규칙 + "사라지면 상태를 알 수 없는 애니메이션(스피너)은 유지, 자리표시(skeleton)는 끈다" | MUST | `ux` G9.3, §1.12(7앱 전역 규칙 보유) |
| UX-G9.4 | 전환 유틸은 열거형만. `transition-all`·`transition-colors`·맨 `transition` 금지(v4 전환 목록에 `outline-color`가 포함돼 링이 페이드된다) | MUST | `ux` G9.4, §4 P1 |
| UX-G9.5 | 한글 라벨에 `uppercase`·`tracking-*` 금지. 라벨에만 적용하며 제목의 음수 자간은 허용한다 | MUST | `ux` G9.5(4앱) |
| UX-G9.6 | admin 타입 스케일 7단(12/13.5/15/17/20/24/30), 본문 15px, 최소 12px, `text-[Npx]` 금지 | MUST | `ux` G9.6, C13, [design-tokens](design-tokens.md) TK-5 |
| UX-G9.7 | 앱이 새로 그리는 것의 radius는 2종(6px 컨트롤/8px 패널)이다. 공용 부품은 부품의 값을 그대로 쓴다. 새 컨트롤의 높이는 토큰 2종(36/30px)이나 공용 `Button`의 크기([ui-contract](ui-contract.md) §4.2)를 쓴다. 더 작은 것(24px 이상)은 정렬 단추, 닫기, HelpTip, 복사처럼 정해진 것만 둔다. 터치 화면에서는 모두 44px이다([responsive-web](responsive-web.md) RW-4) | MUST | `ux` G9.7, `dt` §3.1.2 |
| UX-G9.8 | hairline 2종: 장식 `border-kt-border` vs 컨트롤 경계 `border-kt-control-line`(3:1). 장식선을 입력 경계에 쓰지 않는다 | MUST | `ux` G9.8, TK-4·TK-8 |
| UX-G9.9 | `html, body { overflow-x: clip }`(`hidden` 금지). 표·지도·작업면만 자체 overflow | MUST | `ux` G9.9(4앱), [responsive-web](responsive-web.md) §7 |
| UX-G9.10 | 다크 모드는 light 기본. 다크 값은 토큰이 준비하고 활성화는 앱 opt-in | MUST | `ux` C14, TK-7 |

## 2. 사용자 표면

사용자 화면의 색, 밀도, 어휘는 앱의 디자인 문서가 정한다. 공개 지도 화면의 틀과 훅은 공용 부품을 쓸 수 있다. 아래는 관리 화면의 규칙 가운데 그대로 적용하는 것과 바꿔 적용하는 것이다(근거: `ux` §1.11·§1.14·§3.1·§3.3).

| admin 규칙 | 사용자 웹 | 모바일 앱 | 수준 |
|---|---|---|---|
| UX-G1.1~1.2 셸 | 좁은 화면은 하단 탭바, `lg` 이상은 상단 탭. 화면 하나짜리 앱은 셸이 없어도 된다. 판정은 폭과 포인터 능력으로 한다(UA 스니핑 금지) | 네이티브 헤더 | MUST |
| UX-G1.3 skip link | 같음 | 해당 없음 | SHOULD |
| UX-G1.4 활성 nav | 색 말고도 모양으로 구분한다 | 아이콘과 라벨 | MUST |
| UX-G2.x 목록 | 표 대신 줄 목록이나 카드. 네 상태는 같다 | 같음 | SHOULD |
| UX-G3.3 폼 | 같음. 컨트롤 44px, 입력 글자 16px | 48px | SHOULD |
| UX-G4.1 성공은 조용히 | 같음(축하 토스트 금지) | 같음 | MUST |
| UX-G4.4 빈 상태 | 왼쪽 정렬 | 가운데 허용(플랫폼 관용, C11) | MUST |
| UX-G4.6 확인 | 동사 라벨 | 같음 | MUST |
| UX-G4.8 모달 | 같음 | 플랫폼 기본 | MUST |
| UX-G5 상태 | 색만으로 알리지 않는다 | 같음 | SHOULD |
| UX-G7 로그인 | UX-G7.2·G7.3은 같다. 모양은 앱이 정한다 | 앱이 정한다 | SHOULD |
| UX-G9.1·9.3 초점·모션 | 같음 | reduced-motion | MUST |
| UX-G9.6 글자 | 본문 16px(입력 포함, iOS 확대 방지), 12px 미만 금지 | 16/14/12 | MUST(하한) |
| UX-G9.7 밀도 | 터치 화면에서 44px | 48px 버튼·입력, 44px 체크박스·칩 | MUST(표면별) |
| UX-G9.9 overflow | 같음 | — | MUST |

## 3. 충돌 결정(C1~C22)

앱마다 달랐던 것 가운데 무엇을 고르기로 했는지 적는다. "반영" 열의 규칙이 정본이다. 앱별 처음 상태는 [ux-patterns 조사](../survey/cross/ux-patterns.md) §4에 있다.

| # | 충돌 | 결정 | 반영 |
|---|---|---|---|
| C1, C2 | 메뉴 폭과 접힘 | 16rem, 접으면 4rem | UX-G1.1 |
| C3 | 셸 전환 폭 | 1024(`lg`) | [responsive-web](responsive-web.md) §2 |
| C4 | 좁은 화면의 메뉴 | 왼쪽 drawer([ADR-021](../adr/021-admin-shell-left-drawer-and-single-top-bar.md)). 가로 strip은 쓰지 않는다 | UX-G1.2·G4.8 |
| C5 | 활성 nav | 관리 화면은 tint와 mark | UX-G1.4 |
| C6 | 컨트롤 높이 | 표면별로 나누고 터치 화면은 모두 44px | UX-G9.7, §2 |
| C7 | 확인 창의 라벨 | 동사 라벨, 기본값 없음, `window.confirm` 금지 | UX-G4.6, §4 P8 |
| C8 | 토스트 | 정책은 같게, 엔진은 앱이 고른다 | UX-G4.1 |
| C9 | 상태 색 이름 | 다섯 가지 | UX-G5.1 |
| C10 | 정렬 기본값 | 페이지를 나눈 목록은 서버가 정렬. `VirtualTable`의 `manualSorting` 기본은 `true` | UX-G2.3 |
| C11 | 빈 상태 정렬 | 왼쪽. 모바일 앱만 가운데 허용 | UX-G4.4, §2 |
| C12 | 글꼴 | Pretendard를 불러오는 앱은 그것을 먼저 쓴다. 불러오는 것은 앱이 한다 | [design-tokens](design-tokens.md) TK-12 |
| C13 | 글자 크기 | 본문 15px, 하한 12px | UX-G9.6 |
| C14 | 다크 | light 기본, 켜는 것은 앱 | UX-G9.10 |
| C15 | 로그인 | 글자로 쓴 이름 | UX-G7.1 |
| C16 | 헤더 | "영역 - 페이지" 한 줄. pathname을 보이지 않는다 | UX-G1.5 |
| C17 | 도움말 | tooltip과 popover. 누를 때만 여는 것도 된다 | UX-G8.1 |
| C18 | 모달 엔진 | 행동 계약을 지키고 두 스택을 섞지 않는다 | UX-G4.8 |
| C19 | 오류 페이지 | `AppErrorPanel` | UX-G4.3 |
| C20 | nav 이름의 운영 정보 | 라벨만 | UX-G1.9 |
| C21 | 생성 도구의 스탬프 | 공용 배포 파일에는 SPDX 헤더와 `Origin:`만 둔다 | [licensing](licensing.md) |
| C22 | 지도 배경 패키지 | 범위 밖 | UX-G8.4 |

## 4. 금지 패턴(grep 목록)

`tools/ux_lint.py`가 검사하는 패턴이다. 정규식의 정본은 그 파일이고 아래는 읽기 쉽게 줄인 것이다. 앱 프런트의 `*.ts`, `*.tsx`, `*.css`, `*.mdx`를 보고 시험, 빌드 결과, 생성물은 뺀다. 색 정의 파일은 `--token-files`로 P4b에서 뺀다.

| ID | 패턴(ripgrep) | 잡는 것 | 대체 | 관련 규칙 |
|---|---|---|---|---|
| P1 | `(^\|[\s"'`])transition(-all\|-colors)?(?=[\s"'`]\|$)` | `transition-all`, `transition-colors`, 맨 `transition`(`id`나 설명 속성에 쓴 낱말은 뺀다) | `transition-[color,background-color,border-color]`, `transition-opacity` | UX-G9.4 |
| P2 | `text-\[\d+(\.\d+)?px\]` | px 임의 폰트 크기 | `text-kt-2xs`~`text-kt-2xl` | UX-G9.6 |
| P3 | `rounded(-[a-z]{1,2})?-(2xl\|3xl\|4xl\|\[)` | 큰 radius·임의 radius. 안쪽 모서리를 맞추려고 radius 토큰에서 px를 뺀 값(`rounded-l-[calc(var(--radius-control)-1px)]`)은 토큰을 따르므로 잡지 않는다. 이름이 `2xl`~`4xl`인 토큰은 잡는다 | `rounded-kt-control`, `rounded-kt-panel` | UX-G9.7 |
| P4a | `(bg\|text\|border\|outline\|ring\|fill\|stroke\|from\|to\|via)-\[(#\|oklch\(\|rgba?\(\|hsla?\()` | 클래스 안 raw 색 | `bg-kt-*` 토큰 유틸리티 | TK-9 |
| P4b | `#[0-9a-fA-F]{3,8}\b\|oklch\(\|rgba?\(\|hsla?\(` (CSS, allowlist 밖) | 토큰 파일 밖 raw 색 | 토큰 파일로 이동 | TK-9 |
| P5 | `\b(bg\|text\|border\|ring\|outline\|fill\|stroke\|from\|to\|via\|shadow)-[a-z][a-z0-9-]*/\d{1,3}\b` | 팔레트 alpha | 불투명 tint 토큰, overlay 토큰 | TK-9 |
| P6 | `\boutline-none\b` | 포커스 링 제거(모든 variant 접두 포함) | `focus-visible:outline-0`(닫힌 목록만) | UX-G9.1 |
| P7 | `aria-(disabled\|busy):opacity-` | root 흐림 | 라벨 자식 래퍼 `opacity-55` | UX-G9.2 |
| P8 | `\bwindow\.confirm\b\|(^\|[^.\w])confirm\(` | 브라우저 확인 대화상자. 훅의 결과나 함수 매개변수로 받은 `confirm`은 뺀다 | 공용 확인 다이얼로그 | UX-G4.6 |

W1~W6은 기본 보고에서 `warnings`에 표시한다. `--base`는 추가 행을, `--fail-new` 단독 실행은 전체를 P 규칙처럼 `findings`에 넣어 검사한다. 기한이 있는 baseline과 외부 코드 표시는 같은 기준을 따른다. MDX는 보지 않는다.

| ID | 잡는 것 | 잡지 않는 것 | 대체 | 관련 규칙 |
|---|---|---|---|---|
| W1 | CSS의 12px(0.75rem) 미만 `font-size`와 `font` | `em`, `%`, 변수로 적은 크기 | 12px 이상의 크기 토큰 | UX-G9.6 |
| W2 | `uppercase`, `tracking-wide`~`widest`, CSS의 `text-transform: uppercase`와 0보다 큰 `letter-spacing` | 음수 자간, input과 Input의 코드 표기. 영문만 적는 자리인지는 사람이 본다 | 지우고 굵기와 색으로 가른다 | UX-G9.5 |
| W3 | 같은 파일에 대신할 초점 모양이 없는 `outline: none` | 초점 때 외곽선, 테두리, 그림자, 바탕을 바꾸는 규칙이 같은 파일에 있는 것 | 2px 외곽선 | UX-G9.1 |
| W4 | `animate-spin`과 함께 적은 `motion-reduce:animate-none`, `motion-safe:animate-spin` | 자리표시(skeleton)를 멈추는 것 | 지운다. 스피너는 계속 돈다 | UX-G9.3 |
| W5 | 화면 어디에도 `viewport-fit=cover`가 없는데 쓴 `safe-area-inset-*`(파일마다 한 번) | `--root` 없이 일부 파일만 볼 때 | `viewport`에 `viewportFit: "cover"` | RW-6 |
| W6 | `disabled`에 진행 상태(`isPending`, `saving`, `busy` 등)를 넣은 단추 | `loading`을 함께 넘긴 단추, 닫기와 취소, React Native | 공용 `Button`의 `loading` | UX-G9.2 |

- 제외 규칙: 행에서 패턴이 백틱(`` ` ``)으로 감싸여 있으면(주석·문서 인용) 무시한다. 인라인 억제 주석은 두지 않는다 — 예외는 baseline 파일(§5)로만.
- 출력: 전체 위반을 보고하고, `--base <sha>`를 주면 새로 더한 줄의 위반만 실패로 한다.
- 명령: `python3 -B -X utf8 tools/ux_lint.py --root <frontend-dir> --baseline <baseline.json> [--base <sha>] [--token-files tokens.css,brand.css] [--external-dirs src/charts]`. Windows Python에서도 돌아야 한다.
- 외부 코드: 받아 와서 고치지 않는 코드의 폴더는 `--external-dirs`(앱의 `policy.toml`에서는 `[adoption]`의 `external`)로 선언한다. 위반을 결과의 `external`에 따로 세고 실패로 하지 않는다. 앱이 고친 코드가 섞인 폴더에는 쓰지 않는다.
- 앱의 CI에서 `tools/consumer_adoption.py`로 부르는 방법은 [검사 재현](../tasks/T-513-consumer-followups.md#검사-재현)에 있다.

## 5. 기존 위반 baseline

baseline은 앱 저장소의 파일이며 매니페스트 `ux_gate.baseline`이 경로를 가리킨다. 빈 틀은 [templates/ux-baseline.json](../../templates/ux-baseline.json)이다.

```json
{
  "schema": "kor-travel-common.ux-baseline.v1",
  "entries": [
    { "rule": "P8", "path": "src/example-client.tsx", "count": 2,
      "reason": "확인 창 교체 전", "until": "2027-06-30", "task": "앱의 할 일 번호" }
  ]
}
```

- `count`는 상한이다. 같은 파일에서 건수가 늘면 실패하고, 줄면 같은 PR에서 숫자를 줄인다.
- `until`이 지난 항목은 예외로 치지 않는다.
- 앱별 건수는 이 문서에 적지 않는다. 앱의 baseline과 검사 결과가 정본이다.

## 6. 마커 팔레트 규칙(common 소유는 규칙만)

| ID | 규칙 | 수준 | 근거 |
|---|---|---|---|
| UX-G5.7 | 카테고리 팔레트는 16슬롯 코드(`P-01`~`P-16`, 정규식 `^P-(0[1-9]\|1[0-6])$`)로만 데이터에 저장하고 hex는 렌더 시 정본에서 조회한다 | MUST | `dt` §3.5(map API 검증 규칙) |
| UX-G5.8 | 마커 위 라벨(가격·번호)은 마커 채움색 대비 4.5:1(본문 크기) 또는 3:1(≥18px bold). 미달 슬롯은 라벨을 어두운/밝은 ink로 자동 선택한다 | MUST | TK-13 원칙 적용 |
| UX-G5.9 | 마커 팔레트를 CTA·nav·상태 tone에 재사용하지 않는다 | MUST | `dt` §3.5 |
| UX-G5.10 | 색의 정본은 한 곳에 두고 다른 앱은 받아 쓴다. 어디에 둘지는 [T-505](../tasks/T-505-shared-library-marker-palette-request.md)에서 정한다 | MUST | `dt` §3.5 |

## 7. 예외 등록 절차

1. 규칙 ID·표면·사유·`until`·종료 task를 매니페스트 `exceptions[]`(형식 규칙)나 baseline(§5, grep 패턴)에 적는다.
2. 끝나는 날이 없는 예외는 `until: null`과 `review` 날짜를 둔다.
3. 예외는 채택 PR 본문의 검사 결과 표에 나타나야 한다([consumer adoption runbook](../runbooks/consumer-adoption.md)).

## 8. 열린 결정

| 항목 | 지금 |
|---|---|
| dirty 이탈 경고 | 규칙 없음 |
| 다크 모드 | light 기본. 켜는 것은 앱 |
| 마커 색의 정본 | [T-505](../tasks/T-505-shared-library-marker-palette-request.md) |
| 검사를 실패로 올리는 일 | [T-502](../tasks/T-502-gate-promotion-enforce-fail.md) |

## 9. 근거

- 지금 부품: [ui-contract](ui-contract.md), [UI README](../../packages/ui/README.md).
- 결정: [ADR-015](../adr/015-common-shared-systems-scope.md), [ADR-017](../adr/017-shadcn-radix-shared-components.md), [ADR-021](../adr/021-admin-shell-left-drawer-and-single-top-bar.md), [설계 브리프](../plan/design-brief.md) D-13.
- 처음 비교(2026-09): [ux-patterns 조사](../survey/cross/ux-patterns.md), [design-tokens 조사](../survey/cross/design-tokens.md), [ui-components 조사](../survey/cross/ui-components.md).
