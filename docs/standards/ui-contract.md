# `@kor-travel/ui` 공개 계약 — data-slot·testid·heading·sr-only·prop 기본값·버전 규칙

- 정본 지위: 이 문서는 `@kor-travel/ui`의 **공개 계약**(export 이름·prop 기본값·마크업 훅·문구·버전 규칙)의 정본 **초안**이다. 이 문서에 없는 마크업은 계약이 아니며 자유롭게 바뀔 수 있다.
- 확정 task: **T-204** — 실물 패키지(T-201 골격·T-203 소형 13종·T-205~T-210)와 대조해 확정하는 task가 남아 있다. "후보"로 표기한 값은 실물에서 확정될 때까지 소비자 코드가 의존하지 않는다. 마지막 갱신: 2026-09-06.
- 근거 약칭: `ui` = [ui-components 조사](../survey/cross/ui-components.md), `ux` = [ux-patterns 조사](../survey/cross/ux-patterns.md), `dt` = [design-tokens 조사](../survey/cross/design-tokens.md), `inv/<app>` = [인벤토리](../survey/README.md) §3.1. 결정: [설계 브리프](../plan/design-brief.md) D-09·D-10·D-31.

## 1. 계약의 범위

**UC-1 (MUST)** 다음이 공개 계약이며 변경은 §9의 버전 규칙을 따른다.

| 항목 | 내용 |
|---|---|
| export | 패키지 subpath와 named export 이름·타입 |
| prop 기본값 | 표에 "기본" 열로 적은 값(예: Button `type="button"`, DataTable `manualSorting: true`) |
| 마크업 훅 | `data-slot` 이름, testid를 받는 prop 이름, ARIA role·상태 속성 |
| heading 구조 | 각 컴포넌트가 만드는 heading 레벨과 그 제어 prop |
| 문구 | sr-only·기본 라벨 한국어 문자열(§5) |
| CSS | `kt-` 유틸리티만 사용(소비자가 `@source`로 스캔), 배포 CSS 파일 경로 |
| peer | `react ^19.0.0`, `react-dom ^19.0.0`, `@kor-travel/tokens`(호환 minor 하나), `@base-ui/react ^1.6.0`(0.1 useRender부터 필수; 권장 값은 versions.json) |

계약이 아닌 것: 내부 클래스 문자열, DOM 깊이, 애니메이션 시간, 아이콘 모양. 소비자 e2e는 `data-slot`·testid prop·문구·role로만 요소를 잡는다.

## 2. 패키지 형태

**UC-2 (MUST)** D-10 결정의 요약이다(정본은 [style-delivery](../architecture/style-delivery.md)와 ADR-007, 색인 [ADR README](../adr/README.md)).

| 항목 | 규칙 |
|---|---|
| 형식 | ESM + `.d.ts`, `'use client'`·`'use no memo'` 지시문 보존, 컴파일된 JS + Tailwind 소스 클래스(`kt-`) |
| subpath | `@kor-travel/ui`(전체), `@kor-travel/ui/cn`, 컴포넌트별 subpath(`@kor-travel/ui/button` 등, 후보) |
| React | 19 전용. ref는 prop으로 받고 `forwardRef`를 쓰지 않는다. React 18 앱(geo·ktdm)은 tokens부터 채택 |
| 엔진 | overlay(Dialog·AlertDialog·Popover·Tooltip·Tabs·Breadcrumb·HelpTip)만 `@base-ui/react`. 비-overlay(Button·Checkbox·Input·Textarea·NativeSelect·Separator·Badge)는 native 요소 + `useRender`로 `render` 합성 선택 지원 |
| 아이콘 | 인라인 SVG. `lucide-react` peer 없음 |
| 타입 검사 | `noUncheckedIndexedAccess: true` |
| 소비자 필수 | `@import "@kor-travel/tokens/theme.css"` + `@source "../node_modules/@kor-travel/ui"`([frontend-stack](frontend-stack.md) §4) |
| 스모크 | webpack·Turbopack 양쪽 `next build`(consumer-smoke) |

## 3. 공통 마크업 규약

**UC-3 (MUST)**

| 규칙 | 내용 | 근거 |
|---|---|---|
| UC-3.1 `data-slot` | 모든 컴포넌트 루트와 이름 있는 부분에 `data-slot="<component>[-<part>]"`(kebab-case)를 둔다. 예: `button`, `button-spinner`, `table-container`, `checkbox`, `dialog-popup`, `admin-shell-rail`. shadcn `base-nova` 생성물의 관행이며 map·ktdm 셸이 같은 이름을 이미 공유한다 | `inv/ktdm` §3(`admin-shell-rail/header/main` 동일), `ui` §3.2 |
| UC-3.2 testid | 패키지는 `data-testid`를 **하드코딩하지 않는다**. testid는 prop(`testId`, `rowTestId`, `containerTestId`, `sortTestIdPrefix`, `viewportProps`)으로만 부착된다. 소비자가 기존 e2e testid를 그대로 넘긴다 | pinvi e2e 잠금(`ui` §3.3) |
| UC-3.3 엔진 무관 셀렉터 | 내부 셀렉터는 `[data-slot=…]`만 쓴다(예: 선택 열 패딩 `[&:has([data-slot=checkbox])]:pr-0`). `[role=checkbox]` 같은 엔진 종속 셀렉터 금지 | `ui` §3.2 |
| UC-3.4 ARIA | `aria-busy`·`aria-disabled`·`aria-sort`·`aria-current`·`aria-live`는 표의 계약대로. `role="table"` 행에 `aria-selected`를 두지 않는다(무효 속성) | `ui` §3.3 |
| UC-3.5 문구 | 한국어 고정 문구는 §5 사전만. 문구 변경은 파괴 항목 | D-31 |
| UC-3.6 스코프 | `base.scoped.css` 사용 앱은 `[data-kt-surface]` 안에서만 base 규칙을 받는다. pinvi의 `data-pv-surface`는 앱 속성으로 병존 | [design-tokens](design-tokens.md) §7.1 |
| UC-3.7 알림 주입 | 토스트가 필요한 컴포넌트(CopyButton·DetailList)는 `onNotify?(message, tone)` prop으로 앱 엔진에 위임한다. 패키지는 토스트를 렌더하지 않는다 | D-09, `ux` C8 |

## 4. 컴포넌트별 계약

표기: "기본" = prop 기본값, "슬롯" = `data-slot` 이름, "heading" = 만들어지는 heading, "문구" = §5 사전 참조. 릴리스 묶음은 브리프 §6 T-2xx.

### 4.1 1차 소형(T-203, ui v0.1.0)

| 컴포넌트 | 루트·슬롯 | 주요 prop(기본) | heading·ARIA | 근거 |
|---|---|---|---|---|
| `Badge` | `<span data-slot="badge">` | `variant`(10종, map·pinvi·concierge 동일 집합 — 이름 목록은 T-203에서 실물 대조 기입), `render?`(링크 배지 합성) | 없음 | `ui` §2.1·§4.1 |
| `Skeleton` | `<div data-slot="skeleton" aria-hidden="true">` | — | 로딩 상태는 **감싸는 영역**이 `aria-busy` | `ux` G4.5 |
| `Separator` | `<div role="separator" aria-orientation data-slot="separator">` | `orientation`(`"horizontal"`), `decorative`(`true` → `role="none"`) | | `ui` §3.4 |
| `Card`, `CardHeader`, `CardTitle`, `CardDescription`, `CardAction`, `CardContent`, `CardFooter` | `data-slot="card"`, `card-header`… 7종 | `size`(`"default"`\|`"sm"`) | `CardTitle`은 `role="heading"` + `aria-level`(기본 2, `headingLevel`) — 후보 | `ui` §2.1, `inv/geo` §3 |
| `Alert`, `AlertTitle`, `AlertDescription`, `AlertActions` | `<div role="alert" data-slot="alert">` | `variant`(`"default"`\|`"destructive"`\|`"warning"`\|`"info"`; 성공 variant 없음) | what/why/what-to-do 3부 | `ux` G4.1·G4.2 |
| `Input`, `Textarea` | native `<input data-slot="input">` / `<textarea data-slot="textarea">` | `size`(`"default"` 36px\|`"sm"` 30px) | `aria-invalid` 스타일 | `ui` §4.1 |
| `NativeSelect`, `NativeSelectOption` | native `<select data-slot="native-select">` | `size` 동일 | `fireEvent.change` 구동 가능 | `inv/geo` §3 |
| `Field` 계열 11종 | `Field`, `FieldLabel`, `FieldDescription`, `FieldError`, `FieldMessage`, `FieldGroup`, `FieldSet`, `FieldLegend`, `FieldContent`, `FieldTitle`, `FieldSeparator` | `orientation` | `FieldError`는 `role="alert"`; `FieldSet`은 `<fieldset>` + `FieldLegend` | `ui` §2.1 |
| `EmptyState` | `<div data-slot="empty-state">` 좌정렬 | `title`, `description?`, `action?`, `icon?`, `framed`(`false`), `size`(`"default"`) | title은 `<p data-slot="empty-state-title">`(heading 아님, 후보) | `ux` G4.4 |
| `SectionCard` | `<section data-slot="section-card" aria-labelledby>` + `section-card-header` / `-body` / `-footer` | `title`, `description?`, `actions?`, `footer?`, `size`, `headingLevel`(`2`), `className`, `contentClassName` | `h{headingLevel}` in header. 카드 안 카드 금지 | `ux` G3.1, `ui` §4.1 |
| `FilterBar`, `FilterField`, `FilterActions` | `<div role="search" data-slot="filter-bar">`(후보) / `filter-field` / `filter-actions` | `FilterField`: `label`(가시), `hint?`, `htmlFor` | 가로 스크롤 없음(wrap) | `ux` G2.1 |
| `StatStrip` | `<dl data-slot="stat-strip" aria-label>` | `items[{label, value, unit?, caption?, tone?: StatusTone, href?, loading?, help?, testId?}]`, `isLoading`, `size`, `framed`(`false`), `ariaLabel` | `dt`/`dd`; 줄 맨 앞의 글은 같은 자리에서 시작하고 선은 칸 사이에만; 값 없음 `—`; 로딩 중 가짜 0 금지 | `ui` §2.2, `ux` G5.6 |

`StatusTone = "success" | "warning" | "destructive" | "info" | "neutral"`([ux-guide](ux-guide.md) UX-G5.1). ktdm `ok/warn/danger`는 소비자 alias.

### 4.2 Button·오류 패널(T-205)

**Button** — D-09 계약. 루트 native `<button data-slot="button">`, 스피너 `data-slot="button-spinner"`. 포커스는 0.2.3부터 UX-G9.1 레시피 하나다: `focus-visible:outline-2`·`outline-offset-2`·`outline-kt-focus`, 테두리 색 변화·반투명 box-shadow ring·`outline-none`·`transition-all` 없음(outline은 transition 밖). 앱 전역 CSS 규칙은 [frontend-stack](frontend-stack.md) FS-7.8을 따른다.

**TabsTrigger**도 0.2.4부터 Button과 같은 포커스 레시피다: `focus-visible:outline-2`·`outline-offset-2`·`outline-kt-focus` 하나만 그리고, 이전의 3px 반투명 ring·`outline-1 outline-ring`(두 번째 outline)·`border-ring` 테두리 색 변화·`transition-all`은 없다. 테두리는 상태와 무관하게 1px(`border`)이고 클릭·active 이동은 없다.

**입력·선택 컨트롤**(`Input`·`Textarea`·`NativeSelect`·`SelectTrigger`·`Checkbox`·`Switch`·`AccordionTrigger`·`ScrollArea` viewport·링크 `Badge`)도 0.2.5부터 같은 레시피 하나다: `focus-visible:outline-2`·`outline-offset-2`·`outline-kt-focus`, `outline-none`·반투명 ring·`border-ring` 테두리 색 변화 없음. 선택 카드 `FieldLabel`은 포커스 표시를 따로 그리지 않고 내부 컨트롤의 outline만 보인다. `Checkbox`·`Switch`는 md 미만에서 `after` 터치 영역이 44px 이상이다(보이는 크기 불변).

`VirtualTable` 선택 칸은 0.2.6부터 md 미만에서 44×44px·padding 0(`h-11`·`w-11`·`min-w-11`·`p-0`)이고 체크박스가 가운데에 놓여, 체크박스의 44px `after` 터치 영역이 칸과 일치한다(이웃 행·옆 칸과 겹침 없음). 칸은 positioned가 아니다. 데스크톱 행 높이·열 폭은 그대로다. `AccordionContent`는 `overflow: clip` + `overflow-clip-margin: 4px`로 잘라 안쪽 포커스 outline이 보인다. `DialogContent`가 닫기 버튼을 그리면 그 안의 `DialogTitle`이 오른쪽 `pr-7`을 비우고(소비자 `pr-*` 우선) `wrap-anywhere`로 줄바꿈한다.

`DialogContent`·`AlertDialogContent`는 0.2.7부터 grid 칸 하나를 `minmax(0,1fr)`로 명시한다(같은 variant의 소비자 `grid-cols-*`가 대체, `unstyled` 제외). 자식은 모달 안쪽 폭에 맞고, 넓은 표는 `Table` 컨테이너가 자체 가로 스크롤을 맡는다. 앱 본문 안의 자기 grid·폭 없는 입력 넘침은 앱 몫이다. 내용 크기 폭(`w-fit`·`w-auto`) 모달은 지원하지 않는다.

| prop | 기본 | 계약 |
|---|---|---|
| `type` | `"button"` | 엔진과 무관하게 **명시** 기본. 폼 제출은 `type="submit"` 명시 |
| `variant` | `"default"` | 7종: `default`·`outline`·`secondary`·`ghost`·`destructive`·`destructive-solid`·`link` |
| `size` | `"default"` | 8종: `default`(36px)·`sm`(30px)·`icon`·`icon-sm` + deprecated alias `xs`·`lg`·`icon-xs`·`icon-lg`(1 minor 후 제거 예고) |
| `loading` | `false` | `aria-disabled="true"` + `aria-busy="true"` + 스피너 + **포커스 유지**(native `disabled` 안 걺) + `onClick` 차단(`preventDefault`로 submit 차단). 라벨은 유지 |
| `disabled` | `false` | native `disabled`. `loading`과 동시면 `nativeDisabled = disabled && !loading` |
| `disabledReason` | — | 있으면 `title`로 노출. root `opacity` 흐림 금지(라벨 자식 래퍼 `opacity-55`) |
| `render` | — | `useRender` 합성(`render={<Link/>}`). `asChild`는 없다 |
| `nativeButton` | `true` | `render`로 비-button 요소를 줄 때 `false` |

회귀 위험(`ui` §3.1): pinvi 사용자 `Button`은 `loading`에 native disabled를 거는 반대 계약이므로 사용자 표면은 소비 대상이 아니다. base-ui `Button`의 `type` 기본 부여는 **미확인**이라 이 계약은 native 요소에서 명시로 보장한다(§10).

**AppErrorPanel** — `props {error, reset?, standalone?}`(map·geo·ktdm 동일 시그니처). `<div role="alert" data-slot="app-error-panel">`, `standalone`이면 `h1` 아니면 `h2`. 행동 `다시 시도`(reset) / `이전 화면`(history back). chunk/RSC/network 오류는 같은 pathname에서 1회 hard reload(`sessionStorage` 키 `reloadStorageKey`, 기본 `"kt-error-reload"`, 후보). mono 상세는 `<details>`.

### 4.3 overlay·Table·Checkbox(T-206)

| 컴포넌트 | 부분(export) | 슬롯 | 계약 | 근거 |
|---|---|---|---|---|
| `Dialog` | `Dialog`, `DialogTrigger`, `DialogPortal`, `DialogBackdrop`, `DialogPopup`, `DialogViewport`, `DialogHeader`, `DialogTitle`, `DialogDescription`, `DialogFooter`, `DialogClose` | `dialog-backdrop`, `dialog-popup`, `dialog-viewport`, `dialog-title`… | base-ui. `hasUnsavedInput`(`false`; `true`면 Esc·바깥 클릭으로 닫히지 않음), `viewportProps`(pass-through, `data-testid` 포함). 애니메이션 상태는 `data-starting-style`/`data-ending-style`/`data-open`. `DialogTitle`은 `h2`. 포커스 계약은 [ux-guide](ux-guide.md) UX-G4.8 | `ui` §3.4, D-09 |
| `AlertDialog` | Dialog와 동형 + `AlertDialogClose` | `alert-dialog-*` | `Action/Cancel` 컴포넌트 없음 → `AlertDialogClose` + `Button` 조합. 취소 초기 포커스, 동사 라벨은 호출부 책임(UX-G4.6) | `ui` §3.4 |
| `Popover` | `Popover`, `PopoverTrigger`, `PopoverPositioner`, `PopoverPopup`, `PopoverClose` | `popover-popup` | base-ui | |
| `Tooltip` | `Tooltip`, `TooltipTrigger`, `TooltipPopup`, `TooltipProvider` | `tooltip-popup` | hover 800ms / focus 0ms 기본(`delay`) | `ux` G8.1 |
| `Tabs` | `Tabs`, `TabsList`, `Tab`, `TabsPanel` | `tabs-list`, `tabs-tab`, `tabs-panel` | base-ui 이름(`Tab`/`Panel`). radix `Trigger/Content` 이름 없음 | `ui` §5.2 |
| `Breadcrumb` | `Breadcrumb`(`<nav aria-label="breadcrumb">`), `BreadcrumbList`(`<ol>`), `BreadcrumbItem`, `BreadcrumbLink`(`render` 합성), `BreadcrumbPage`(`aria-current="page"`), `BreadcrumbSeparator`(`aria-hidden`) | `breadcrumb-*` | | `ux` G1.5 |
| `HelpTip` | `HelpTip` | `help-tip` | `label` 필수 → `aria-label="도움말: {label}"`, 24px 박스 + `before:-inset-2` 40px 히트, tooltip + click popover. `mode`(`"tooltip-popover"`\|`"popover"`, 후보) | `ux` G8.1·C17 |
| `Table` 계열 | `Table`, `TableHeader`, `TableBody`, `TableFooter`, `TableRow`, `TableHead`, `TableCell`, `TableCaption` | `table-container`(`<div>` 스크롤 컨테이너), `table`, `table-row`… | `containerClassName`, `containerStyle`, `containerTestId`; `TableHeader sticky`(`false`); `TableHead scope="col"` 기본; hover는 `data-clickable` 행만; 선택 열 `[&:has([data-slot=checkbox])]:pr-0`; Card 안에서는 테두리 flush | `ui` §3.2 |
| `Checkbox` | `Checkbox` | native `<input type="checkbox" data-slot="checkbox">` | `checked`, `defaultChecked`, `indeterminate`(`false` → DOM `indeterminate` + `data-indeterminate`), `onCheckedChange(checked: boolean)`; 폼 직렬화는 native가 보장 | `ui` §3.4, D-09 |

### 4.4 DataTable·Pager(T-208)

**DataTable** — TanStack v8 헤드리스 + 표면. 루트는 `Table` 계열을 쓰므로 슬롯은 `table-container`·`table` + `data-table` 상태 슬롯.

| 영역 | prop(기본) | 계약 |
|---|---|---|
| 컬럼 | `columns: ColumnDef<TData, unknown>[]` + `meta: {align, wrap, className, headerClassName, cellClassName, headerStyle}` | 우측 정렬은 `meta.align: "right"` + `tabular-nums` |
| 정렬 | `manualSorting`(**`true`**), `sorting`/`onSortingChange`(제어형) 또는 내부 상태, `initialSorting`, `enableSortingRemoval`(TanStack 기본값 유지; 서버 정렬 목록은 `false` 권장), `enableMultiSort`(`false`) | `manualSorting: false`일 때만 `getSortedRowModel`. 헤더 버튼 `aria-sort`, `h-7`(micro-control 예외), 글리프 `aria-hidden`, `sortTestIdPrefix`(있으면 `data-testid="{prefix}-sort-{column.id}"`) |
| 선택 | `enableRowSelection`(`false`; `boolean \| (row) => boolean`), `rowSelection`/`onRowSelectionChange`, `rowSelectionLabel(row)`, `renderBulkActions(selected)` | 체크박스 `aria-label="{rowSelectionLabel} 선택"`, bulk 바 `role="region" aria-label="선택 작업"` |
| 가상화 | `virtualized`(`false`), `estimateRowSize`(40), `overscan`(12), `stickyHeader`(`false`), `containerStyle`(고정 높이 필수) | 가상 경로는 `display: grid` + `role="table"/"rowgroup"/"row"/"columnheader"/"cell"` 명시 + `aria-rowcount`; `rowTestId`는 가상 경로에도 부착 |
| 4상태 | `isLoading`(`false`) → skeleton 행 × `skeletonRowCount`(6) + 컨테이너 `aria-busy="true"` + sr-only `불러오는 중…`; `isError`/`error`/`errorTitle`/`errorState`/`onRetry`(Promise면 버튼 `loading`) → `Alert variant="destructive"` + `다시 시도`; `emptyMessage`(`"항목이 없습니다."`)/`emptyState{title, description, action, icon}` → `EmptyState`; data | 순서: loading > error > empty > data |
| 행 | `onRowClick`(Enter/Space, `tabIndex=0`, `data-clickable`), `isRowActive(row)` → `data-state="selected"`, `rowTestId(row)`, `rowIdentity(row)` | `aria-selected` 없음 |
| 접근성 | `ariaLabel`(→ `<caption>` 또는 `aria-label`), `containerTestId` | 스크롤 컨테이너 `tabIndex=0` + 이름 |
| 미포함 | 검색 툴바·`getSearchText`·`rowHeader`(geo `VirtualTable` 잔류)·`mobileCard`(pinvi 어댑터 잔류)·페이지네이션(별도) | `ui` §3.3, D-09 |

**OffsetPager / CursorPager** — `<nav data-slot="pager" aria-label="{labelPrefix} 페이지 이동">`. 버튼 접근성 이름 `"{labelPrefix} 첫 페이지"`·`이전`·`다음`·`마지막 페이지`, 요약 `페이지 n / m · 총 N건`(Cursor는 `총` 생략 가능), 경계 native `disabled`, 전환 중 `Button loading`(포커스 유지), `framed`(`false`), page-size 선택은 pager 안(`pageSizeOptions`).

### 4.5 복사·JSON·상세·상태(T-209)

| 컴포넌트 | 루트·슬롯 | prop(기본) | 계약 |
|---|---|---|---|
| `CopyButton` | `<button data-slot="copy-button">` | `value`, `label`, `onNotify?` | `aria-label="{label} 복사"`; 성공 = 아이콘 스왑 1200ms + sr-only `aria-live="polite"` `복사됨`; 실패·비보안 컨텍스트 = 인라인 상태(`data-state="error"\|"unsupported"`) + `onNotify` 호출 |
| `JsonViewer` | `<pre data-slot="json-viewer">` | `value`, `maxHeight`(`"md"`; `sm`/`md`/`lg`), `tone?`(`"destructive"`), `copyable`(`false`) | mono 12px(`text-kt-2xs`), 빈 값 `—` |
| `DetailList` | `<dl data-slot="detail-list">` | `items[{label, value, mono?, copyable?, href?, help?, numeric?}]`, `layout`(`"stacked"`\|`"inline"`), `columns`(1) | 라벨 열 8rem, `—` null glyph, `numeric`은 우측 + `tabular-nums`, `help` → HelpTip, `copyable` → CopyButton(`onNotify` 전달) |
| `StatusBadge`, `LevelBadge`, `HttpStatusBadge`, `LiveBadge` | `<span data-slot="status-badge" data-tone>` | `tone: StatusTone`, `label`; 사전 주입형(`labels`/`tones` prop 또는 `StatusLabelProvider`) | dot(`aria-hidden`) + 텍스트; `LiveBadge`는 `role="status" aria-live="polite"`; `HttpStatusBadge` mono + 2xx neutral/3xx info/4xx warning/5xx destructive. `statusLabel()` 사전은 앱 소유 |

### 4.6 헤더·스킵 링크·폼(T-210)

| 컴포넌트 | 루트·슬롯 | prop(기본) | 계약 |
|---|---|---|---|
| `AdminPageHeader` | `<header data-slot="admin-shell-header">` | `title`, `description?`, `section?`, `breadcrumbs?[{label, href?}]`, `help?`, `meta?`, `actions?` | ADR-021로 대체: 페이지 제목·설명·동작은 §4.7 `AdminTopBar` 한 줄 상단 바가 만든다. 이 행은 T-210 계획 기록으로 남긴다 |
| `AdminSkipLink` | `<a data-slot="skip-link">` | `targetId`(`"main-content"`) | 문구 `본문으로 건너뛰기`. `<main id={targetId} tabIndex={-1}>`는 앱이 렌더 |
| `AdminRailGrid` | `<div data-slot="admin-rail-grid">` | `rail`(ReactNode) | `xl:grid-cols-[minmax(0,1fr)_var(--kt-rail)]`, 그 아래는 1열 |
| `FormFieldInput`, `FormSelect`, `FormTextArea` | `data-slot="form-field"` | `label`, `hint?`, `error?`, `required?`, `help?`, `reserveMessage`(`true`) | 라벨 위 · 컨트롤 · 메시지 슬롯 1개 예약(error가 hint 대체), `aria-describedby`는 표시 중 메시지만, required `*` `aria-hidden` + 접근성 이름 보정 |
| `validateForm` (`form-validation`) | 헤드리스 | `rules[]` | `{errors, firstErrorField}`; 규칙 순서 = 포커스 순서 |

셸 골격은 §4.7 `AdminShell`이 제공하고(ADR-021), nav 항목·로그아웃·RBAC 구성과 `ConfirmDialog` 엔진 선택은 앱 소유다. 공용 `LoginForm`·로그인 오류/상태 슬롯의 마크업 계약은 T-214에서 패키지로 제공하며, endpoint·IdP·redirect·세션 왕복은 앱이 주입한다([ADR-015](../adr/015-common-shared-systems-scope.md), T-214·T-312). 셸·기준선 템플릿 채널은 T-211에서 별도로 다룬다.

### 4.7 로그인·탐색 메뉴(T-215 개발 후보)

사용자 요청에 따른 선행 구현이며 정식 릴리스 gate는 [T-215](../tasks/T-215-shared-login-menu.md)와 T-214를 따른다. T-201의 전체 프리미티브 계획을 완료로 바꾸지 않는다.

| export/subpath | 공개 계약 |
|---|---|
| `LoginForm` / `login-form` | `onSubmit({credentials:{username,password},nextPath})` 필수. `nextPath` 기본 `/`, `pending` 기본 false, `error`·`onClearError`·`defaultUsername`·`usernameLabel`(아이디)·`brand`(kor travel)·`description`·`footer`·`testId` 선택. username 앞뒤 공백만 제거하며 password는 변형하지 않는다. form은 `aria-busy`, 입력은 required/자동완성/명시 label, 대기 시 readOnly. SSR·초기 hydration에서는 입력과 CTA가 native disabled이며 client effect 준비 뒤 활성화한다. 준비 후 대기 CTA는 native disabled 없이 `aria-disabled`+`aria-busy`로 포커스를 유지하고 동일 틱 중복 제출을 차단한다. 완료·실패 뒤 password DOM 값을 지운다. 위젯은 네트워크·저장소를 사용하지 않는다. |
| `AdminLoginPage` / `login-form` | `LoginForm`에 관리자 로그인 요청과 이동을 더한 화면. `brand` 필수. `railService`를 넘기면 `admin-login-rail`(메뉴 자리)과 `login-submit`이 그 서비스의 메뉴 색을 쓰고 `login-brand`는 폼 밖 메뉴 자리에 한 번만 나온다. 생략하면 색과 배치가 그대로다. |
| `LoginError` / `login-error` | `error`·`id` 선택. 항상 존재하는 `p[role=alert][aria-atomic=true]`, 빈 오류도 슬롯 유지. |
| `LoginStatus` / `login-status` | `status` 필수: checking / authenticated / unauthenticated. `userLabel` 선택. `p[role=status]`에 `data-state`를 표시한다. 인증 판정은 소비자 책임. |
| `AppMenu` / `app-menu` | `groups[{id,label?,items}]` 필수. 항목은 `{id,label,href,exact?}` 또는 `{id,label,onSelect}`, 공통 `icon?`·`hint?`·`disabled?`. `pathname` 기본 `/`, `activeItemId` 미지정이면 경계가 맞는 최장 경로 하나, null이면 비활성. `label` 기본 `주 메뉴`, `testId`, `linkComponent` 선택. `orientation`(기본 `responsive` = lg 미만 가로·이상 세로, `vertical`, `horizontal`)과 `compact`(기본 false, `vertical`에서만 라벨을 sr-only로 두고 `title`과 아이콘(없으면 첫 글자)만 표시)는 0.2.3에 더했으며, 명시하지 않으면 `AdminShell`의 rail·drawer가 `AppMenuLayoutContext`로 정한다. 명시했을 때만 `nav[data-orientation]`이, 접힘일 때만 `[data-compact]`가 붙는다. native nav/ul/a/button, 활성 링크 `aria-current=page`+tint+2px mark, 버튼 type=button. disabled 링크는 href 없는 `span[role=link][aria-disabled=true]`, 버튼은 native disabled. `hint`·icon은 접근성 이름에서 제외. 라벨만 접근성 이름이다. |
| `sanitizeLocalPath` / `navigation` | 루트 기준 로컬 경로만 허용하고 외부·역슬래시·제어문자·경계 문자 인코딩·중첩 인코딩을 `/`로 치환한다. 안전한 pathname/query/hash는 URL 정규화 후 유지. 소비자가 성공 이동에 반환된 경로를 사용한다. |
| `getActiveMenuItemId` / `navigation` | query/hash 없는 로컬 href만 자동 판정한다. 루트는 정확 일치, exact=true 항목은 하위 경로에 활성화하지 않는다. 동률은 첫 항목. hash/query 상태는 앱이 `activeItemId`로 주입. |
| `AdminShell` / `admin-shell` | `menu`(ReactNode, 보통 `AppMenu`) 필수. `area?`·`title?`·`description?`·`descriptionTitle?`·`actions?`는 상단 바 기본값. `brand?`·`railFooter?`는 ReactNode 또는 `({collapsed,inDrawer})=>ReactNode`. 접힌 rail에서는 함수형 `brand`만 그린다. `navigationKey?`(바뀌면 drawer 닫힘·본문 포커스), `collapsible`(true), `collapsedStorageKey?`(값 `"true"`/`"false"`; 기존 값이 `"1"`/`"0"`이면 그 형식을 읽고 유지), `defaultCollapsed`(false), `fillViewport`(false), `mainId`(`main-content`), `labels?`(메뉴 열기·메뉴 닫기·메뉴·본문으로 건너뛰기·메뉴 접기·메뉴 펼치기), `className`·`railClassName`·`drawerClassName`·`mainClassName`·`testId`. lg 이상 rail 16rem/접힘 4rem, 미만은 메뉴 버튼(Radix Dialog Trigger: `aria-expanded`·`aria-controls`·`aria-haspopup=dialog`)과 좌측 drawer(`role=dialog`, 이름 `labels.menu`). drawer 안 링크·동작 클릭(수정 키·새 창 제외)과 lg 전환에서 닫는다. `<main id tabIndex=-1>`과 skip link를 렌더한다. |
| `AdminTopBar` / `admin-shell` | `area?`·`title?`·`description?`·`descriptionTitle?`·`actions?`·`leading?`·`className`·`testId`. `header[data-slot=admin-shell-header]` 한 줄(min-h 48px, sticky, safe-area 상단). `h1`은 `formatAdminTitle(area,title)`와 같은 `title` 속성, 설명은 `p` 한 줄 말줄임에 문자열(또는 `descriptionTitle`)을 `title` 속성으로 둔다. 페이지 `h1`은 여기서만 만든다. |
| `AdminPageTitle` / `admin-shell` | `AdminTitleContent`와 같은 prop. `AdminShell` 안에서는 아무것도 그리지 않고 상단 바의 지정 필드만 덮어쓰며 unmount 시 셸 값으로 돌아간다. 셸 밖에서는 `AdminTopBar`를 그린다. 서버 첫 렌더의 제목은 셸 prop이 담당한다. |
| `formatAdminTitle` / `admin-shell` | `(area, page)` → `"영역 - 페이지"`. 한쪽이 비거나 둘이 같으면 남은 하나. document.title에도 쓴다. |
| `getLoginErrorMessage` / `login-messages` | 503=설정 확인, 429=시도 제한, 403=허용되지 않은 요청, 기타=자격 증명 확인의 한국어 기본 사전. 서버 원문 오류를 자동 출력하지 않는다. |

슬롯은 `login-form`, `login-brand`, `login-username`, `login-password`, `login-error`, `login-submit`, `login-footer`, `login-status`, `admin-login`, `admin-login-rail`, `app-menu`, `app-menu-group`, `app-menu-group-label`, `app-menu-item`, `app-menu-link`, `app-menu-action`, `app-menu-initial`과 셸의 `admin-shell`, `admin-shell-skip-link`, `admin-shell-rail`, `admin-shell-brand`, `admin-shell-collapse`, `admin-shell-nav`, `admin-shell-rail-footer`, `admin-shell-body`, `admin-shell-header`, `admin-shell-heading`, `admin-shell-title`, `admin-shell-area`, `admin-shell-description`, `admin-shell-actions`, `admin-shell-menu-button`, `admin-shell-main`, `admin-shell-drawer`, `admin-shell-drawer-overlay`, `admin-shell-drawer-header`, `admin-shell-drawer-close`, `admin-shell-drawer-nav`, `admin-shell-drawer-footer`이다. 로그인은 페이지 h1 아래 h2 `로그인`을 만든다. CTA는 `로그인` / `로그인 중…`, 상태는 `로그인 상태 확인 중…` / `로그인됨`(사용자 이름이 있으면 `{userLabel}님, 로그인됨`) / `로그인이 필요합니다.`다. 콜백 예외는 `로그인하지 못했습니다. 잠시 후 다시 시도해 주세요.`로 표시한다.

메뉴 ID는 그룹 내 및 항목 전체에서 유일해야 한다. 그룹/항목/권한/경로/로그아웃 정책은 소비자 소유다. `AppMenu`의 기본 반응형 배치는 lg 미만에서 가로 strip, lg 이상에서 세로 rail이다. 관리자 화면은 [ADR-021](../adr/021-admin-shell-left-drawer-and-single-top-bar.md)에 따라 `AdminShell` 안에서 rail·drawer의 세로 목록으로 쓴다. 최신 Next App Router에서는 client adapter가 Link와 콜백을 주입하고 서버는 `navigation` subpath만 직접 import할 수 있다. 스타일·통합 사용법은 [패키지 안내](../../packages/ui/README.md)를 따른다.

### 4.8 Dagster 운영 표시(T-216 개발 후보)

`DagsterOperations`와 `dagster-operations` subpath는 동일 컴포넌트를 제공한다.
필수 props는 `snapshot`(null 허용), `onRefresh`, `runUrl`, `scheduleUrl`이다.
선택 props는 `jobLabel`(기본 원문 ID), `locationUrl`, `loading`(false), `error`(빈 문자열),
`testId`이다. `scheduleUrl(name, repository)`는 location/name 문맥을 제공하며 이름만 받는
기존 콜백도 사용 가능하다. 확장 상태는 location/repository/schedule 복합 identity로 구분한다.
슬롯은 `dagster-operations`, `-refresh`, `-error`, `-summary`, `-run-table`,
`-schedule-table`, `-schedule-detail`이다(뒤의 이름도 `dagster-operations` 접두사를 사용).
`dagster-model` subpath는 snapshot DTO·상태/주기/경과 표시 함수를 제공하며 React를 import하지 않는다.
run의 `maxRuntimeSeconds`가 유한한 양수이면 정체 의심 상한에 사용하고, 없는 경우 600초로 판정한다.
`dagster.css`는 `.kt-dagster-operations` 안에만 적용한다. 원격 조회·GraphQL scope·인증·재실행 권한은
소비자 소유이며 callback URL은 소비자가 안전한 Dagster 링크로 구성한다. 재시도 버튼은 조회
새로고침만 수행한다. pending 시 새로고침을 disabled하며 실패 메시지는 React text로 표시한다.

### 4.9 설정 구역·계정 표시·메뉴 구성(T-223, ui 1.5.0)

props 전체와 사용법은 [공용 설정·메뉴·역할](../architecture/shared-admin-settings.md)이 설명하고, 아래 마크업·기본값이 계약이다.

| export/subpath | 공개 계약 |
|---|---|
| `SettingsSection` / `settings` | 루트 `settings-section`. e2e는 `settings-notice`를 `[role=status]` 또는 `[role=alert]`로 좁혀 찾는다(오류일 때 두 요소가 있다). `headingLevel` 기본 2. `save`가 있으면 `settings-save-bar`와 저장 버튼(기본 `저장`, `formId`가 있으면 그 form을 submit). 안내는 항상 있는 `settings-notice[role=status]`와 오류일 때만 그리는 `settings-notice[data-tone=error][role=alert]`. |
| `SecretStatusBadge` / `settings` | `secret-status-badge[data-state=configured\|missing\|error]`, 문구 `설정됨`·`미설정`(`label`로 바꿀 수 있음)·`읽을 수 없음`, hint는 끝 4자만 `····{hint}`. `error`(저장한 값을 읽을 수 없음)면 `SecretField`는 입력을 막고 `secret-field-error`에 이유(`SECRET_KEY_MISSING`·`SECRET_DECRYPT_FAILED`)를 한국어로 보인다. 응답 검사는 `secretStatusSchema`(`error` 없는 이전 응답도 통과). |
| `SecretField`·`SecretSettingsForm` / `settings` | `secret-field[data-state]`, `input[type=password][autocomplete=new-password]`, 저장된 값은 렌더하지 않는다. 폼 루트 `secret-settings-form`, `canEdit=false`면 `[data-readonly=true]`로 입력 없이 상태만 보이고 안내 기본 `관리자만 변경할 수 있습니다.`. 성공 `저장했습니다.`, 실패 `저장하지 못했습니다. 다시 시도해 주세요.` 출처 `secret-field-origin[data-source=db\|env]`(`관리 화면에서 저장 · …`·`환경 설정의 값 사용`). `onClear`가 있으면 `secret-field-clear` 단추 이름 `{라벨} 저장한 값 지우기`, 확인창 `{라벨}에 저장한 값을 지울까요?`·`취소`·`지우기`, 성공 `저장한 값을 지웠습니다.`, 실패 `저장한 값을 지우지 못했습니다. 다시 시도해 주세요.` |
| `AuthEventTable` / `settings` | `auth-event-table[data-state=loading\|error\|empty\|ready]`, 행 `auth-event-row[data-outcome]`, 오류 `auth-event-error`. 표 이름 기본 `로그인 기록`, 빈 문구 기본 `로그인 기록이 없습니다.`, 이벤트 `로그인`·`로그아웃`, 결과 `성공`·`실패`. |
| `PublicApiKeyPanel` / `settings` | `public-api-key-panel`·`-form`·`-created`·`-value`·`-copy`·`-row[data-state=active\|revoked]`·`-revoke`·`-empty`·`-error`. 생성 버튼 기본 `랜덤 생성`(`createLabel`), 라벨 입력 `라벨`·placeholder 기본 `예: 운영 연동`(`labelPlaceholder`)·`labelMaxLength` 80, 권한 범위 `권한 범위`, 상태 `사용 중`·`폐기됨`, 폐기 버튼 이름 `{라벨} 키 폐기`, 확인창 `'{라벨}' 키를 폐기할까요?`·`취소`·`폐기`. 원문 키는 live region 밖. |
| `AdminIdentity` / `admin-identity` | `admin-identity[data-collapsed]`·`admin-identity-name`·`admin-identity-roles`, testid는 `testId` prop. 역할 없음 `권한 없음`, `rolesStatus="malformed"`이면 `권한 확인 불가`, 이름 없음 `관리자 계정`, 접힘 title `{이름} · 권한: {라벨}`. |
| `AdminRolesNotice` / `admin-roles-notice` | `admin-roles-notice[role=alert]`·`admin-roles-notice-message`·`admin-roles-notice-retry`·`admin-roles-notice-status[aria-live=polite]`(alert 밖 형제), testid는 `testId` prop. `status="malformed"`일 때만 그린다. 문구 `권한 정보를 받지 못했습니다. 다시 로그인하거나 관리자에게 문의하세요.`, 버튼 `다시 시도`(다시 받는 중 `aria-disabled`·초점 유지), 다시 받아도 형식 오류면 `다시 확인했지만 권한 정보를 받지 못했습니다.`. 성공해 사라지면 안내 안의 초점을 본문(`returnFocusTo`, 기본 `main[data-slot=admin-shell-main]`)으로 옮기며 대상에 `tabindex`가 없으면 `-1`을 붙인다. |
| `buildAdminMenu` / `admin-menu` | 그룹 id `home`·도메인·`ops-pipeline`·`ops-monitoring`·`ops-extensions`·`system`, 시스템 라벨 `시스템`, 앱 전용 링크 그룹 기본 라벨 `운영 도구`(`opsMenuGroups({ extensionsLabel })`로 앱이 바꿈, id는 그대로), 항목 `파일 관리`·`백업`·`설정`·`API 점검`. |
| `adminHomeItem`, `ADMIN_HOME_MENU_LABEL` / `admin-menu` | 첫 메뉴 항목. 이름 `홈`, 집 모양 아이콘, `exact: true`를 채운다. 표준 항목(`opsMenuGroups`, `system`, `security`)의 `icon`은 생략하면 기본 아이콘, `null`이면 없음, 그 밖에는 앱의 값이다. |
| `AdminShell` `railTone` / `admin-shell` | 기본 `surface`. `brand`면 rail·drawer에 `data-tone=brand`·`data-kt-surface=rail`과 `--kt-rail-*` 재정의를 둔다. 기본값을 `brand`로 바꾸는 것은 파괴 항목이다. |

**비밀번호 변경 API**(`createPasswordRotation().handle` / `admin-password-rotation`). 인증과 Origin 거절이 아래보다 먼저다. 응답에는 비밀번호, 해시, 경로를 넣지 않는다.

| 저장소 상태 | `GET` | `POST` |
|---|---|---|
| 켜지 않음(`path`가 `undefined`) | 200 `{"state":"unconfigured"}` | 503 `UNCONFIGURED` |
| 읽기 전용 | 200 `{"version":n,"state":"read_only"}` | 503 `READ_ONLY`(시도 횟수와 감사에 남지 않는다) |
| 정상 | 200 `{"version":n}` | 200 `{"version":n+1}`, 거절은 400·403·409·429 |
| 없음·손상·잘못된 경로(빈 문자열 포함) | 503 `UNAVAILABLE` | 503 `UNAVAILABLE` |

켜지 않은 앱과, 켰는데 배포 설정에서 경로가 빠진 앱은 모두 `path`가 `undefined`라 이 모듈이 구분하지 못한다. 둘 다 200 `unconfigured`이며 로그인은 초기 해시로 돌아간다. 그래서 기능을 켠 앱의 배포 뒤 점검은 상태 코드가 아니라 본문으로 한다. **`version`이 있고 `state`가 없어야 정상이다.**

쓰기 가능 여부는 파일과 디렉터리의 권한만 물어 판정한다. 디스크가 가득 찬 상태는 조회로 알 수 없고 변경이 503 `UNAVAILABLE`로 끝난다.

### 4.10 뒤로 가기와 지도 상세 틀(T-227, ui 1.8.0)

사용법은 [UI README](../../packages/ui/README.md#뒤로-가기로-창-닫기)가 설명하고, 아래가 계약이다.

| export/subpath | 공개 계약 |
|---|---|
| `useBackDismiss`·`BackDismissRoot`·`dismissTopLayer` / `back-dismiss` | `{open, onDismiss}`. 열린 창마다 같은 주소의 방문 기록을 하나 두고 `history.state.ktBack`에 표시한다. 뒤로 가기는 마지막 창 하나에만 전달하고, 창이 어떤 방법으로 닫혀도 기록을 회수한다. `onDismiss` 뒤에도 `open`이면 기록을 되돌린다. 뒤로 가기 뒤에 열린 창은 다음 사용자 조작 때 기록을 더한다. 이 이동의 `popstate`는 다른 처리기에 전달하지 않는다. `BackDismissRoot`는 최상위 레이아웃의 `<body>` 바로 아래에 둔다. 없거나 늦게 연결되면 Chromium에서는 라우터도 `popstate`를 받고, 닫힌 창의 기록이 다음 이동까지 남는다(1.8.1). 열림을 주소로 정하는 창이 있으면 필수다. 없으면 개발 모드에서 콘솔에 한 번 알린다. |
| `backDismiss` / `dialog`·`alert-dialog`·`confirm-dialog` | 기본 `false`. 켜면 뒤로 가기가 `onOpenChange(false)`(확인 창은 취소)를 부른다. 처리 중(`pending`)인 확인 창은 닫히지 않는다. 기본값을 바꾸는 것은 파괴 항목이다. |
| `DetailSheet` / `detail-sheet` | `section[role=dialog][data-slot=detail-sheet]`, `aria-modal` 없음, `data-docked`·`data-expanded`(`true`\|`false`), 끄는 동안 `data-dragging`. `dockedQuery` 기본 `(min-width: 64rem)`. 이름은 `DetailSheetTitle`(`h2`)이나 `aria-label`로 준다. 패널 밖 입력칸과 다른 창의 Escape는 무시한다. |
| `DetailSheetHandle`·`Header`·`Title`·`Close`·`Body` / `detail-sheet` | `detail-sheet-*`. 손잡이는 `상세 크게 보기`·`상세 줄이기` 버튼(`aria-expanded`·`aria-controls`)이며 넓은 화면에서는 그리지 않는다. 닫기 기본 이름 `닫기`. |
| `useSheetSwipe` / `sheet-swipe` | `{sheet, scrollSelector, enabled, onClose, ignore?}`와, 함께 주거나 함께 빼는 `{expanded, fullHeight, onExpand}`. 손짓만 맡고 미는 동안 `true`인 ref를 돌려준다. 아래로 밀면 펼친 상태에서도 바로 `onClose`를 부른다. `[data-sheet-grab]`에서는 내용이 스크롤돼 있어도 아래로 민다. 시트에 `transform`·`height`·`transition-*`을 직접 적고 끝나면 지운다. 같은 일을 하는 단추는 앱이 둔다. |
| `detail-sheet.css` | `@layer components`에 배치만 둔다. 공개 변수는 `--kt-detail-peek`·`-full`·`-width`·`-left`·`-z`다. 열린 채 바꿔도 패널을 다시 만들지 않는다. 앱은 `ref`로 실제 폭을 잰다. |
| `Popover`의 `backDismiss` / `popover` | 기본은 없음. true나 false를 주면 뒤로 가기로 맨 위의 풍선만 닫고, 열린 채 바꿔도 다시 만들지 않는다. |
| `MapShell`과 그 부품 / `map-shell` | `data-slot`은 `map-shell`, `map-shell-top`, `map-shell-body`, `map-shell-search`, `map-shell-chips`, `map-shell-chip`, `map-list-sheet`, `map-search-results`, `map-rows`, `map-row`, `map-facts`, `map-mark`, `map-cluster-mark`. 상세가 열리면 뿌리에 `data-detail`. 손잡이의 이름은 `목록 크게 보기`·`목록 줄이기`, 지우기는 `검색 지우기`. 넓은 화면의 조건은 `MAP_SHELL_WIDE`다. |
| `map-shell.css` | `kt-map-shell-map`(지도 자리), `kt-map-shell-locate`(지도 위 단추), `kt-map-shell-detail`(`DetailSheet`에 주는 겉모양), `kt-map-quiet`(보조 글자), `kt-map-tag`, `kt-map-actions`, `kt-map-section`, `kt-map-state`(상세 안의 종류, 단추 줄, 작은 제목, 기다림과 오류)는 앱이 쓰는 클래스다. 색 변수는 파일 머리에 적었다. |
| `useClusterZoom` / `cluster-zoom` | `{status, begin, token, settle, cancel, clear}`. 표식 선택자 기본은 `.maplibregl-marker[role="button"]`, 묶음은 `data-is-cluster="true"`. |
| `useChartTimeKeys` / `chart-time-selector`, `useChartColors` / `chart-colors`, `useMediaQuery` / `use-media-query` | 화면을 그리지 않는 훅이다. |
| `useTypedBeforeReady` / `typed-before-ready` | 화면이 준비되기 전에 입력 칸에 적은 글자를 살린다. `Input`과 `Textarea`에는 들어 있고, 앱이 직접 그린 칸에만 붙인다. |
| `requestUserPosition` / `user-position`, `shareText`·`copyText` / `share-text` | 예외를 던지지 않고 결과를 값으로 준다. 까닭의 이름을 더하는 것은 앱의 분기를 넓히므로 변경 기록에 적는다. |
| `directionsLinks`·`mapSearchLinks`·`kakaoPlaceLink` / `map-directions` | 주소만 만든다. 표시 이름과 순서는 앱이 정한다. |

관리 화면 지도의 오른쪽 상세는 계속 [`MapDetailOverlay`](map-controls.md)를 쓴다. `DetailSheet`는 사용자 지도처럼 모바일 높이 단계와 뒤로 가기가 필요한 화면에 쓴다.

## 5. 문구 사전

**UC-4 (MUST)** 아래 문자열은 계약이며 변경은 파괴 항목이다. 소비자 e2e는 이 문구를 그대로 단언할 수 있다.

| 키 | 문구 | 사용처 |
|---|---|---|
| `loading` | `불러오는 중…` | DataTable sr-only(pinvi e2e 잠금) |
| `copied` | `복사됨` | CopyButton sr-only live |
| `copyLabel` | `{label} 복사` | CopyButton `aria-label` |
| `empty` | `항목이 없습니다.` | DataTable `emptyMessage` 기본 |
| `retry` | `다시 시도` | DataTable 오류, AppErrorPanel |
| `back` | `이전 화면` | AppErrorPanel |
| `pager.first/prev/next/last` | `첫 페이지` / `이전` / `다음` / `마지막 페이지` | Pager 접근성 이름(`labelPrefix` 앞에 붙음) |
| `pager.summary` | `페이지 {n} / {m} · 총 {N}건` | Pager 요약 |
| `pager.nav` | `{labelPrefix} 페이지 이동` | Pager `<nav aria-label>` |
| `help` | `도움말: {label}` | HelpTip `aria-label` |
| `select` | `{label} 선택` | DataTable 행 체크박스 |
| `bulk` | `선택 작업` | bulk 바 `aria-label` |
| `skip` | `본문으로 건너뛰기` | AdminSkipLink |
| `null` | `—` | 값 없음 glyph(DetailList·StatStrip·JsonViewer) |

문구는 한국어 고정이며 i18n 훅은 두지 않는다(D-32). geo `emptyHint` 기본 `결과가 없습니다.`는 소비자가 `emptyMessage`로 넘긴다.

## 6. heading 구조

**UC-5 (MUST)**

| 위치 | heading | 제어 |
|---|---|---|
| 페이지 제목 | `h1` — `AdminTopBar`(`AdminShell` 상단 바)만 만든다(ADR-021) | — |
| 섹션 | `SectionCard` `h{headingLevel}`(기본 `2`) | `headingLevel` |
| 카드 | `CardTitle` `role="heading" aria-level`(기본 2) | `headingLevel`(후보) |
| 다이얼로그 | `DialogTitle`/`AlertDialogTitle` = `h2` | — |
| 빈 상태·오류 패널 | `EmptyState` title은 heading 아님; `AppErrorPanel`은 `standalone ? h1 : h2` | `standalone` |
| 상세 리스트·통계 | `dl`/`dt`(heading 아님) | — |

한 페이지에 `h1`은 하나, 레벨을 건너뛰지 않는다. 접근성 이름에 배지·운영 정보를 넣지 않는다([ux-guide](ux-guide.md) UX-G1.9).

## 7. geo·pinvi·map e2e 셀렉터 대응표

**UC-6 (SHOULD)** 소비자 e2e가 잠근 셀렉터와 공통 계약의 대응이다. 이관 PR은 이 표대로 셀렉터를 바꾸거나, 전환 기간에 기존 클래스(`className`)를 그대로 넘겨 두 셀렉터가 모두 잡히게 한다. 대응 없음은 앱 잔류다.

| 앱 | 기존 셀렉터·계약(사실) | 공통 대응 | 비고 |
|---|---|---|---|
| geo | `section.panel .panel-header h2`, `[data-ui="panel"]` | `section[data-slot="section-card"] [data-slot="section-card-header"] h2` | `Panel` → `SectionCard`(`className="panel"` 유지 가능). e2e 40 스펙 회귀 주의(`inv/geo` §9) |
| geo | `pre.json-box` | `pre[data-slot="json-viewer"]` | `JsonBlock` → `JsonViewer`(`copyable`) |
| geo | `span.status` + `severityClass` `ok/warn/error` | `span[data-slot="status-badge"][data-tone]` | tone 매핑 `ok→success`, `warn→warning`, `error→destructive`; `CANCELLED` 보류 |
| geo | `.vtable-*`, `VirtualTable as="grid"` 검색 툴바·`rowHeader` | 대응 없음 | `VirtualTable` 잔류(D-09) |
| geo | `<Button asChild>` 12곳, `*Trigger asChild` 5곳 | `render={…}` | T-444 |
| geo | `AlertDialogAction/Cancel`, `TabsTrigger/Content`, `DialogPortal/Overlay/Content`, `data-[state=open]` | `AlertDialogClose + Button`, `Tab/TabsPanel`, `DialogBackdrop/Popup`, `data-open`·`data-starting-style` | `ui` §5.2 |
| geo | `.skip-link`, `data-sidebar-collapsed` | `[data-slot="skip-link"]`, 셸은 앱 잔류 | |
| pinvi | `data-testid="admin-table-scroll"` | `containerTestId="admin-table-scroll"` | `AdminTable` 어댑터가 전달 |
| pinvi | `data-testid="admin-table-sort-<key>"` | `sortTestIdPrefix="admin-table"` | 후보 |
| pinvi | `data-testid="admin-mobile-cards"` | 대응 없음 | `mobileCard`는 어댑터 잔류([responsive-web](responsive-web.md) §10) |
| pinvi | sr-only `불러오는 중…` | §5 `loading` 동일 문구 | |
| pinvi | `#admin-main-content` | `AdminSkipLink targetId="admin-main-content"` | |
| pinvi | `data-pv-surface="admin"`, `data-mobile-layout` | `data-kt-surface` 병존, 앱 속성 유지 | |
| pinvi | `Dialog hasUnsavedInput`, `viewportProps.data-testid` | 동일 이름으로 흡수 | §8 |
| map | `#main-content`, `data-slot="admin-shell-rail/header/main"`, `localStorage kor-travel-map:sidebar-collapsed` | 셸은 앱 잔류(템플릿 T-211), `AdminPageHeader`는 `admin-shell-header` 슬롯 유지 | |
| map | `[data-slot="button-spinner"]`, `[data-slot=table-container]`, `[role=checkbox]` 선택 열 | 동일 슬롯; 선택 열은 `[data-slot=checkbox]`로 교체(T-412, 호출부 3파일) | `ui` §3.2 |
| map | pager 접근성 이름 `"{prefix} 첫 페이지"`, `rowSelectionLabel` | 동일 | |
| ktdm | `data-slot="admin-shell-rail/header/main"`, `skip-link` | 동일 이름 | 셸은 앱 잔류 |

## 8. pinvi 확장의 흡수

**UC-7 (MUST)** pinvi가 이식하면서 추가한 확장 중 공통 계약으로 흡수하는 것과 앱 잔류로 두는 것(`ui` §3.3·§7-6).

| 확장 | 흡수 | 위치 |
|---|---|---|
| `Dialog.hasUnsavedInput`, `Dialog.viewportProps` | **흡수** | §4.3 |
| `Table.containerStyle`, `containerTestId`, `TableHeader.sticky`, `th scope="col"`, `data-clickable` hover | **흡수** | §4.3 |
| `DataTable.initialSorting`, `enableSortingRemoval`, `rowTestId`(가상 경로 포함), `stickyHeader`, `noUncheckedIndexedAccess` 가드, `meta.headerStyle` | **흡수** | §4.4 |
| sr-only `불러오는 중…` | **흡수** | §5 |
| `data-pv-surface` 토큰 스코프 | 병존(앱 속성), 공통은 `data-kt-surface` | §3 |
| `AdminTable`(`manualSorting=false`, `serverSort`, `virtualizeThreshold`, `maxHeight`, `mobileCard`), `AdminPage`/`Section`/`FilterBar` 어댑터, `DataTable.tsx` shim | 앱 잔류 | pinvi 소유 |
| Checkbox native + `forwardRef` | native는 흡수, `forwardRef`는 React 19 ref prop으로 대체 | §4.3 |
| 사용자 UI(`ui/Button`, `ui/Dialog`, `ui/ConfirmDialog`) | 소비 대상 아님 | D-29 |

## 9. 버전 규칙과 파괴 항목

**UC-8 (MUST)** D-31과 ADR-026 결정의 적용이다. 릴리스 절차는 [release runbook](../runbooks/release.md), 버전 레지스트리는 [versions.md](versions.md).

| 구분 | 항목 | 버전 |
|---|---|---|
| 파괴(minor) | 토큰 이름·의미 변경, `data-slot` 이름 변경·삭제, testid prop 이름 변경, §5 문구 변경, prop 기본값 변경(예: `manualSorting`·`type`·`headingLevel`·`emptyMessage`), 정렬 모드 의미 변경, export 이름 변경·삭제, CSS 파일 경로 변경, peer 범위 축소, deprecated alias 제거, heading 레벨 변경 | `1.N+1.0`. CHANGELOG `### Breaking` + 이관 절 필수. rc 대신 발행 전에 앱 하나에서 시험한다([ADR-026](../adr/026-breaking-changes-ship-as-minor-in-1x.md)) |
| 비파괴(patch 이상) | 선택 prop 추가, 새 컴포넌트·subpath 추가, 슬롯 **추가**, variant 추가, 내부 클래스·DOM 깊이 변경, 버그 수정(계약 유지) | `1.N.M+1`(additive). 파괴 변경과 함께면 minor |
| 폐기 | 토큰 이름·prop 폐기는 1 minor 동안 alias·경고 유지 후 다음 minor에서 제거 | 예고 → 제거 |
| 독립 버전 | tokens·ui·py는 독립 버전. ui는 `@kor-travel/tokens`의 호환 minor 하나를 peer | 구체적 호환 조합은 [packages](../architecture/packages.md) UI 절·ADR-013 |

파괴 항목 여부가 애매하면 파괴로 본다. 소비자 e2e·계약 테스트가 먼저 깨지도록 계약 테스트(§11)를 유지한다.

## 10. base-ui 미확인 3건(릴리스 차단)

**UC-9 (MUST)** 아래 3건은 T-201에서 base-ui 소스로 확인하기 전 릴리스하지 않는다(D-09).

| # | 미확인 | 이 계약의 대응 |
|---|---|---|
| 1 | base-ui `Button`이 `type="button"`을 기본 부여하는지(pinvi 주석 근거만) | native `<button>`에 명시 기본이므로 엔진과 무관. 확인 결과는 evidence로 기록 |
| 2 | base-ui `Checkbox`가 폼 제출 시 hidden input을 두는지 | native `<input>` 채택으로 회피 |
| 3 | base-ui Toast API | 토스트는 앱 소유. `onNotify` 주입만 |

## 11. 검증

**UC-10 (MUST)**

| 검사 | 도구 | 내용 |
|---|---|---|
| 계약 단위 테스트 | Vitest + RTL + jsdom(`packages/ui`) | 컴포넌트마다 슬롯·기본값·문구·ARIA·heading을 단언. map `data-table.test.tsx`(175줄)·pinvi `AdminTable*.test.tsx`(418줄)를 이관 출발점으로 |
| 타입 | `tsc` `noUncheckedIndexedAccess` | |
| 스모크 | consumer-smoke(패키지별 승인 소비자 pinned SHA, webpack + Turbopack) | `kt-` 유틸리티 생성·지시문 보존 |
| 드리프트 | `tools/ui_drift.py`(T-211) | npm 소비자의 로컬 패치 사본 탐지. 우회 패치 ≥2 → 배포 방식 재검토(D-28) |
| 이관 evidence | 소비자 e2e(map 30·pinvi 56·geo 23) + §7 셀렉터 diff | 채택 PR 본문 |

## 12. 열린 결정

| # | 항목 | 기본값(이 문서) |
|---|---|---|
| O-1 | pinvi 라이선스(L6) | ui 1차 소비자 = map + pinvi admin; L6 외부 반영 전이면 airport 소형 부품으로 대체(D-16) |
| O-3 | UI 배포 방식 | npm 1차 |
| O-22 | dirty 이탈 경고 | Dialog `hasUnsavedInput`만 흡수, `beforeunload` 규칙 없음 |
| — | 컴포넌트별 subpath, `sortTestIdPrefix`, `reloadStorageKey`, `HelpTip.mode`, `FilterBar role="search"`, `CardTitle headingLevel`, Badge variant 목록 | 후보. T-201·T-203·T-204 확정 |
| — | ConfirmDialog 공통 API(4종 공존) | 미포함, T-508 |

## 13. 근거

- 컴포넌트 매트릭스·계약 차이·회귀 위험·엔진·등록 방식: [ui-components 조사](../survey/cross/ui-components.md) §2~§7.
- 행동 규칙(셸·목록·피드백·상태·도움말): [ux-patterns 조사](../survey/cross/ux-patterns.md) §1·§2.
- geo e2e 셀렉터 계약: [geo 인벤토리](../survey/inventory/kor-travel-geo.md) §3·§9.
- pinvi testid·어댑터·`cn`·tsconfig: [pinvi 인벤토리](../survey/inventory/pinvi.md) §3·§8.
- map DataTable·ESLint·슬롯 이름: [map 인벤토리](../survey/inventory/kor-travel-map.md) §3·§8, [ktdm 인벤토리](../survey/inventory/kor-travel-docker-manager.md) §3.
- 결정: [설계 브리프](../plan/design-brief.md) D-01·D-09·D-10·D-16·D-29·D-31·D-32, O-1·O-3·O-22.
