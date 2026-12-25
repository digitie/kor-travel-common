# PC/Mobile Web 규약 — 표면 분류·breakpoint·검사 폭·터치·안전영역·overflow

이 문서는 웹 화면의 반응형 수치와 검사 절차의 정본이다. 셸, 목록, 피드백 같은 동작은 [ux-guide](ux-guide.md), 밀도 토큰의 값은 [design-tokens](design-tokens.md) §5.2·§7이 정본이다.

마지막 갱신: 2026-12-25(UI 1.13.0 코드와 대조). 근거 열의 `ux`는 [ux-patterns 조사](../survey/cross/ux-patterns.md)다. 조사는 2026-09의 기록이며 지금 앱의 상태가 아니다.

## 1. 표면 분류와 기본 자세

**RW-1 (MUST)** 모든 화면은 아래 세 표면 중 하나로 분류하고 그 기본 자세를 따른다. 분류는 앱의 디자인 문서에 적는다.

| 표면 | 기본 자세 | 셸 |
|---|---|---|
| Admin | **PC-first + 최소 모바일 보장**: 1024px 이상은 왼쪽 메뉴, 그 아래는 왼쪽 drawer([ADR-021](../adr/021-admin-shell-left-drawer-and-single-top-bar.md)). 320px부터 문서 전체의 가로 스크롤을 만들지 않는다. 표·지도·작업면만 자체 overflow | `AdminShell`, [ux-guide](ux-guide.md) UX-G1 |
| 사용자 웹 | **mobile-first**: 44px 타깃, 16px 입력, 안전영역 패딩. 판정은 폭과 포인터 능력으로 한다(UA 스니핑 금지) | 하단 탭바와 상단 탭, 또는 공개 지도 틀 `map-shell`. 화면 하나짜리는 없어도 된다 |
| 모바일 앱 | 네이티브 헤더와 SafeArea, 48px 버튼·입력 | 네이티브 |

모바일 앱은 UI 부품을 쓰지 않는다. 이 문서의 수치만 함께 쓴다.

## 2. breakpoint

**RW-2 (MUST)** breakpoint는 Tailwind v4 기본값을 그대로 쓰고 재정의하지 않는다(`--breakpoint-*` 커스텀 금지). 셸 전환은 `lg` 하나뿐이다.

| 이름 | 값 | 용도 |
|---|---|---|
| `sm` | 640px | 헤더의 동작과 요약을 한 줄로, 본문 여백 확대 |
| `md` | 768px | 2열 상세, 표의 카드 전환, 44px 규칙의 경계 |
| `lg` | 1024px | **셸 전환**, 공개 지도 틀의 옆 패널, 사용자 웹의 탭바와 상단 탭 |
| `xl` | 1280px | 오른쪽 상세 열(`--kt-rail` 22rem), 수집 목록의 표와 카드 |

- RW-2.1 JS와 CSS의 조건은 `(max-width: 1023px)`나 `(width < 64rem)`로 쓴다. 셸 전환에 다른 값을 쓰지 않는다.
- RW-2.2 터치 크기는 `(pointer: coarse)`로 판정한다. User-Agent 문자열로 모바일을 판정하지 않는다.
- RW-2.3 내용의 전환 폭도 위 네 값에서 고른다. 부품 자신의 폭이 중요하면 container query를 쓴다. 새 코드에 앱만의 값을 더하지 않는다. 공용 지도는 낮은 화면 때문에 높이도 본다. 공개 지도 틀의 옆 패널은 `lg`이거나, 폭 600px 이상이면서 높이 480px 이하일 때 나온다. 관리 지도의 필터는 폭 640px 이하나 높이 480px 이하에서 접힌다.
- RW-2.4 철회. 한 앱의 옛 문서 값을 정리하던 규칙이었다.

## 3. 검사 폭과 시각 기준선

**RW-3 (MUST)** 검사 폭은 **320 / 375 / 414 / 768 / 1024 / 1440**px 6폭이다(`ux` §3.2, 설계 문서 합집합).

| 항목 | 규칙 | 근거 |
|---|---|---|
| 화면을 바꾸는 PR | 바꾸기 전과 후를 같은 폭에서 찍어 견주고 결과를 PR에 적는다. 그림을 저장소에 넣지 않는다. 찍는 도구는 앱의 Playwright를 쓴다 | 설계 브리프 D-21 |
| 원인을 모르는 차이 | 남으면 그 변경을 되돌린다 | D-08 |
| 320px | 관리 화면의 본문, 표의 스크롤 상자, 헤더가 잘리지 않고 읽혀야 한다 | `ux` §3.2 |

각 폭에서 확인하는 항목. 시험으로 단언할 수 있는 것은 단언한다.

| 항목 | 단언 |
|---|---|
| 문서 가로 스크롤 없음 | `document.documentElement.scrollWidth <= window.innerWidth` |
| 셸 상태 | <1024: 메뉴 버튼 표시·rail 숨김·drawer는 열 때만; ≥1024: rail 렌더·메뉴 버튼 숨김 |
| 상단 바 | 한 줄(≤56px), h1·설명은 말줄임과 `title` 속성, actions는 오른쪽 고정 |
| 표 | `[data-slot="table-container"]`만 `overflow-x: auto` |
| 터치 타깃 | §4 수치(`getBoundingClientRect`) |
| 텍스트 | `text-kt-2xs`(12px) 미만 렌더 없음 |

## 4. 터치·히트 영역

**RW-4 (MUST)** 독립 컨트롤 높이와 최소 히트 영역은 표면별로 다르며 섞지 않는다(`ux` §3.3, C6).

| 표면 | 독립 컨트롤 | 최소 히트 영역 | micro-control 처리 | 근거 |
|---|---|---|---|---|
| Admin | 36px(`h-kt-control`) / 30px(`h-kt-control-sm`) | 24px(WCAG 2.5.8) | 24px 아이콘 버튼은 의사요소(`before:-inset-2`)로 40px 히트 확장, 체크박스 16px + 8px 패딩 = 32px. 허용 목록은 [ux-guide](ux-guide.md) UX-G9.7 | [design-tokens](design-tokens.md) §5.2 |
| 사용자 웹 | 44px(`min-h-11`) | 44px | `sm` 버튼은 coarse pointer에서 44px로 승격 | `ux` §3.3 |
| 모바일 앱 | 48px(`min-h-12`) 버튼·입력 | 44px(체크박스·칩) | — | `ux` §3.3 |

- 768px 미만에서 44px로 올리는 규칙은 앱의 CSS에 둔다(`:where(a[href], button, select, summary, …) { min-height: 2.75rem }`, `utilities`보다 앞선 layer). **공용 부품은 이 규칙을 덮지 않는다.** 누르는 부품에 11보다 작은 `min-h-*`를 주면 `max-md:min-h-11`을 함께 준다. `touch-target-browser.spec.ts`가 320px와 390px에서 실제 높이를 잰다.
- 표의 Admin 높이는 마우스 화면의 값이다. **터치 화면(`pointer: coarse`)에서는 폭과 상관없이 44px이다.** 이 규칙은 공용 부품이 갖는다(`pointer-coarse:min-h-11`). 부품에 레이어 밖의 CSS로 높이를 줄 때는 같은 조건을 함께 적는다. 줄 높이를 늘리지 않으려는 아이콘 단추, 체크박스, 스위치는 의사요소로 눌리는 자리만 44px로 넓힌다. 같은 시험이 390px, 1100px, 1440px에서 잰다. 일부러 뺀 것은 시험의 `SMALL_ON_PURPOSE`에 까닭과 함께 적는다. 넓힌 자리가 이웃 단추의 보이는 상자를 덮지 않는지도 함께 잰다. **폭의 예외:** job 목록의 "최근 20회" 막대는 하나가 24px이다. 44px이면 20개가 한 줄에 들어가지 않는다.
- **앱이 넘긴 크기와 터치 규칙의 순서:** 앱이 `h-7`, `size-6`, `min-h-9`를 넘겨도 터치 화면에서는 44px이 이긴다. 더 큰 `h-14`는 그대로다. 까닭이 있어 작게 두려면 `pointer-coarse:min-h-0 pointer-coarse:min-w-0`를 넘긴다. 레이어 밖의 앱 CSS가 `min-height`를 정하면 그 값이 이긴다.
- 마우스 화면에서도 이미 44px로 둔 관리 화면은 그대로 둔다(기한 없는 예외). 그 밖에 다른 높이가 필요한 화면은 매니페스트 `exceptions[]`에 까닭과 `review` 날짜를 적는다.

## 5. 타이포 하한

**RW-5 (MUST)** 폰트 하한은 표면별로 다음과 같다. 스케일 이름·값은 [design-tokens](design-tokens.md) TK-5, 금지 패턴은 [ux-guide](ux-guide.md) §4 P2.

| 표면 | 본문 | 최소 | 이름 |
|---|---|---|---|
| Admin | 15px(`text-kt-sm`) | 12px(`text-kt-2xs`) | `text-kt-*` |
| 사용자 웹 | 16px(입력 포함 — iOS 자동 확대 방지) | 12px | 앱이 정한다 |
| 모바일 앱 | 16px | 12px | `text-base/sm/xs` |

입력 요소의 `font-size`는 사용자 웹에서 16px 미만으로 두지 않는다. admin은 PC-first라 15px 입력을 허용한다.

## 6. 안전영역

**RW-6 (MUST)** 하단·상단 고정 요소가 있을 때만 `env(safe-area-inset-*)`를 더한다.

| 표면 | 규칙 | 근거 |
|---|---|---|
| Admin | 하단 고정 바(bulk 액션 바 등)가 있을 때만 `pb-[calc(0.5rem+env(safe-area-inset-bottom))]`. 공용 셸과 로그인 화면의 위쪽 여백은 부품이 이미 갖는다 | `ux` §3 |
| 사용자 웹 | 탭바 `pb-[env(safe-area-inset-bottom)]` + `main` 하단 패딩 `--app-tabbar-h` + 안전영역; sticky 상단 헤더는 `env(safe-area-inset-top)`; `viewport-fit=cover` 메타 | `ux` §3 |
| 모바일 앱 | `SafeAreaView edges={['top','bottom']}` | `ux` §3 |

## 7. overflow

**RW-7 (MUST)** 문서 루트는 `html, body { overflow-x: clip }`이다. `overflow-x: hidden`은 sticky·anchor positioning을 깨므로 금지한다(`ux` G9.9).

Radix 창이 떠 있는 동안에는 `radix.css`가 `html`의 값을 잠시 푼다. 풀지 않으면 창이 `body`에 거는 `overflow: hidden`이 화면으로 넘어가지 않아 sticky인 메뉴와 상단 바가 밀려난다. 앱은 `html:has(> body[data-scroll-locked])`의 `overflow-x`를 다시 정하지 않는다.

| 대상 | 규칙 |
|---|---|
| 표 | `[data-slot="table-container"]`가 `overflow-x: auto`. 스크롤 가능하면 `tabIndex={0}` + 접근 가능한 이름(`aria-label` 또는 `aria-labelledby`)으로 키보드 스크롤을 보장 |
| 지도·작업면 | 컴포넌트 루트가 자체 overflow. full-bleed 지도는 셸 본문 패딩을 제거하되 문서 폭을 넘지 않는다 |
| 가로 탭 | 그 줄 안에서만 `overflow-x: auto`. 관리 화면의 주 메뉴에는 쓰지 않는다(RW-9) |
| 긴 문자열 | 컨테이너 `min-w-0` + 식별자는 `truncate`/`break-all`, 한글 본문은 `word-break: keep-all` |
| 검사 | §3 6폭 `scrollWidth` 단언 |

## 8. 다크 기본

**RW-8 (MUST)** 웹 표면은 light 기본이다(`ux` C14). 토큰은 `.dark` 값을 준비하고(TK-7) 활성화는 앱이 `dark-class.css`/`dark-media.css` 중 하나를 import해 opt-in한다. OS 설정을 따르는 자동 dark는 `dark-media.css`로 한다. 시험은 light에서 하고, dark를 켠 앱만 dark를 더한다.

## 9. 모바일 셸 전략

**RW-9 (MUST)** admin의 좁은 화면 셸은 **좌측 off-canvas drawer**이며 [ux-guide](ux-guide.md) UX-G1.2·UX-G4.8의 접근성 계약을 만족해야 한다([ADR-021](../adr/021-admin-shell-left-drawer-and-single-top-bar.md)). 메뉴와 제목이 세로 공간을 차지하지 않도록 상단 가로 strip은 쓰지 않는다. 하단 탭바는 사용자 웹 전용이다.

| 전략 | 규칙 | 참조 구현 | 근거 |
|---|---|---|---|
| 좌측 drawer(admin) | 폭 `min(280px, 84vw)`, 한 줄 상단 바(약 48px) 왼쪽 메뉴 버튼, backdrop, 닫힘 시 미렌더, focus trap, body scroll lock, 이동·lg 전환 시 닫힘, reduced-motion 시 움직임 없음 | `@kor-travel/ui` `AdminShell` | ADR-021, `ux` §1.1 |
| 하단 탭바(사용자 웹) | 4 + 더보기 시트, 앱 밖 목적지는 시트로, 셸 밖 페이지(여행 상세 등)는 chrome 제거 허용, `--app-tabbar-h` 56px | 앱이 가진다 | `ux` §3.4 |

admin 셸 골격은 `@kor-travel/ui`의 `AdminShell`로 제공한다. 메뉴 항목, 권한, 로그아웃은 앱이 넘긴다([ui-contract](ui-contract.md) §4.7). 공개 지도 화면은 하단 시트와 옆 패널을 `map-shell`로 만든다([UI README](../../packages/ui/README.md#공개-지도-화면의-틀)).

## 10. 표의 모바일 대체

**RW-10 (SHOULD)** 좁은 화면에서 표를 카드로 바꿀 때는 같은 자료와 같은 testid를 유지한다([ux-guide](ux-guide.md) UX-G2.7). `VirtualTable`은 카드를 그리지 않으므로 앱이 바꾼다. 공용 수집 목록은 1280px 미만에서 카드로 바뀐다. 표의 스크롤 상자만 가로로 움직이거나 `<details>`로 접어도 된다.

## 11. e2e 뷰포트

**RW-11 (SHOULD)** e2e의 기본은 `Desktop Chrome`(1280×720)이다. 셸이나 표를 바꾸는 앱은 §3의 좁은 폭에서도 한 번 돌린다. 터치 높이는 `hasTouch`를 켜고 `getBoundingClientRect().height`로 잰다. mocked와 live를 나누는 방법은 [frontend-stack](frontend-stack.md) §8에 있다.

## 12. 앱별 격차

종료. 앱별 처음 상태는 [ux-patterns 조사](../survey/cross/ux-patterns.md) §3에 있다. 남은 예외는 앱의 매니페스트 `exceptions[]`에 적는다.

## 13. 검증 요약

| 검사 | 도구 | 시점 |
|---|---|---|
| 6폭 화면 비교·`scrollWidth` | 앱의 Playwright | 토큰·스타일·셸을 바꾸는 PR |
| 공용 부품의 터치 높이와 좁은 화면 | `packages/ui/smoke` | common의 UI 변경 |
| 앱의 터치 타깃 | 앱 e2e | 채택 PR |
| breakpoint·overflow 위반 | 리뷰(`overflow-x: hidden`, 커스텀 `--breakpoint-`) | 채택 PR |

## 14. 열린 결정

다크 모드는 light가 기본이고 켜는 것은 앱이 정한다. 그 밖에 열린 것은 없다.

## 15. 근거

- 지금 부품: [ui-contract](ui-contract.md), [UI README](../../packages/ui/README.md).
- 결정: [ADR-021](../adr/021-admin-shell-left-drawer-and-single-top-bar.md), [설계 브리프](../plan/design-brief.md) D-08·D-13·D-21.
- 처음 비교(2026-09): [ux-patterns 조사](../survey/cross/ux-patterns.md) §1.1·§1.11·§3·§4, [design-tokens 조사](../survey/cross/design-tokens.md) §3.1.2·§3.6.5.
