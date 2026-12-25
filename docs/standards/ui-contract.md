# `@kor-travel/ui` 공개 계약 — data-slot·testid·heading·sr-only·prop 기본값·버전 규칙

이 문서는 `@kor-travel/ui`의 공개 계약(export 이름, prop 기본값, 마크업 훅, 문구, 버전 규칙)의 정본이다. 여기에 없는 마크업은 계약이 아니며 자유롭게 바뀔 수 있다. 사용법은 [UI README](../../packages/ui/README.md)에 있다.

마지막 갱신: 2026-12-25(UI 1.13.0 코드와 대조). 처음 계획의 근거는 [§13](#13-근거)에 있다.

## 1. 계약의 범위

**UC-1 (MUST)** 다음이 공개 계약이며 변경은 §9의 버전 규칙을 따른다.

| 항목 | 내용 |
|---|---|
| export | 패키지 subpath와 named export 이름·타입 |
| prop 기본값 | 표에 "기본"으로 적은 값(예: Button `type="button"`, VirtualTable `manualSorting: true`) |
| 마크업 훅 | `data-slot` 이름, testid를 받는 prop 이름, ARIA role·상태 속성 |
| heading 구조 | 각 컴포넌트가 만드는 heading 레벨과 그 제어 prop |
| 문구 | sr-only·기본 라벨 한국어 문자열(§5) |
| CSS | 배포 CSS 파일 경로와 문서에 적은 변수·클래스. 유틸리티는 소비자가 `@source`로 스캔한다 |
| peer | `react`, `react-dom`, `@kor-travel/tokens`. `echarts`와 `motion`은 그 부품을 쓰는 앱만 설치한다. 값은 [package.json](../../packages/ui/package.json)이 정본이다 |

계약이 아닌 것: 내부 클래스 문자열, DOM 깊이, 애니메이션 시간, 아이콘 모양. 소비자 e2e는 `data-slot`·testid prop·문구·role로만 요소를 잡는다.

## 2. 패키지 형태

**UC-2 (MUST)** 결정의 정본은 [style-delivery](../architecture/style-delivery.md), [ADR-007](../adr/007-react-ui-package-delivery.md), [ADR-017](../adr/017-shadcn-radix-shared-components.md)이다.

| 항목 | 규칙 |
|---|---|
| 형식 | ESM + `.d.ts`, `"use client"`·`"use no memo"` 지시문 보존, 컴파일된 JS 안의 Tailwind 클래스 |
| subpath | 부품은 `@kor-travel/ui/button`처럼 파일마다 있다. `cn`은 `@kor-travel/ui/utils`에 있다. 목록은 `package.json`의 `exports`가 정본이다. 루트 `@kor-travel/ui`는 로그인, 메뉴, 셸, 역할, Dagster 표시만 낸다 |
| React | 19. ref는 prop으로 받고 `forwardRef`를 쓰지 않는다 |
| 엔진 | shadcn/ui 구성과 Radix(`radix-ui`)다. 다른 요소로 그리려면 `asChild`를 쓴다. `render` prop은 없다. `Input`, `Textarea`, `NativeSelect`, `Table`은 native 요소다 |
| 아이콘 | `lucide-react`. 패키지의 의존성이라 앱이 따로 맞출 필요가 없다 |
| 타입 검사 | `noUncheckedIndexedAccess: true` |
| 소비자 필수 | tokens의 CSS import와 `@source`([frontend-stack](frontend-stack.md) §4) |

## 3. 공통 마크업 규약

**UC-3 (MUST)**

| 규칙 | 내용 |
|---|---|
| UC-3.1 `data-slot` | 컴포넌트 루트와 이름 있는 부분에 `data-slot="<component>[-<part>]"`(kebab-case)를 둔다. 예: `button`, `table-container`, `dialog-content`, `admin-shell-rail` |
| UC-3.2 testid | 패키지는 `data-testid`를 **하드코딩하지 않는다**. testid는 prop(`testId`, `rowTestId`, `containerTestId`, `tableTestId`, `sortButtonTestIdPrefix`)이나 앱이 넘긴 속성으로만 붙는다 |
| UC-3.3 셀렉터 | 앱의 셀렉터는 `data-slot`과 표준 role을 쓴다. Radix가 붙이는 `data-radix-*`와 생성된 id에 기대지 않는다. 열림 상태는 `data-state="open"\|"closed"`로 잡는다 |
| UC-3.4 ARIA | `aria-busy`·`aria-disabled`·`aria-sort`·`aria-current`·`aria-live`는 표의 계약대로 쓴다. `role="table"`의 행에 `aria-selected`를 두지 않는다(무효 속성) |
| UC-3.5 문구 | 한국어 고정 문구는 §5 사전을 따른다. 문구 변경은 파괴 항목이다 |
| UC-3.6 스코프 | `base.scoped.css`를 쓰는 앱은 `[data-kt-surface]` 안에서만 base 규칙을 받는다([design-tokens](design-tokens.md) §7.1) |
| UC-3.7 알림 주입 | 알림이 필요한 부품은 앱이 넘긴 함수를 부른다(예: `createCopyButton(feedback)`). 부품이 토스트를 직접 그리지 않는다. 토스트 엔진은 `@kor-travel/toast`를 쓸 수 있고 고르는 것은 앱이다 |

## 4. 컴포넌트별 계약

표기: "기본"은 prop 기본값이다. **조립 함수**(`create…`)는 앱이 모듈에서 한 번 불러 자기 `Button`, `Link`, 문구를 연결하는 부품이다. 이 표에 없는 subpath의 사용법은 [UI README](../../packages/ui/README.md)에 있다.

### 4.1 기본 부품

| 컴포넌트 | 슬롯 | 주요 prop(기본) | ARIA·동작 |
|---|---|---|---|
| `Badge` | `badge` | `variant`(`default`): `default`·`secondary`·`destructive`·`outline`·`ghost`·`link`·`success`·`warning`·`info`·`neutral`·`destructive-tint`. `size`(`sm` 20px, `md` 24px), `asChild`(`false`) | 없음 |
| `Skeleton` | `skeleton` | — | 로딩은 **감싸는 영역**이 `aria-busy`로 알린다 |
| `Separator` | `separator` | `orientation`(`horizontal`), `decorative`(`true`) | 장식이면 접근성 트리에서 빠진다 |
| `Card` 계열 7종 | `card`, `card-header`, `card-title`, `card-description`, `card-action`, `card-content`, `card-footer` | `size`(`default`, `sm`) | `CardTitle`은 `div`다. heading이 필요하면 `role="heading"`과 `aria-level`을 넘기거나 `AdminSectionCard`를 쓴다 |
| `Alert`, `AlertTitle`, `AlertDescription`, `AlertAction` | `alert`, `alert-title`, `alert-description`, `alert-action` | `variant`(`default`): `default`·`warning`·`info`·`success`·`destructive` | `role="alert"` |
| `Input`, `Textarea` | `input`, `textarea` | native 속성 | 화면이 준비되기 전에 적은 글자를 살린다 |
| `NativeSelect`, `NativeSelectOption`, `NativeSelectOptGroup` | `native-select`, `native-select-wrapper`, `native-select-icon` 등 | `size`(`default`, `sm`) | native `<select>` |
| `Select` 계열 | `select-trigger`, `select-content`, `select-item` 등 | `SelectTrigger` `size`(`default`), `SelectContent` `position`(`item-aligned`) | Radix |
| `Field` 계열 | `field`, `field-label`, `field-description`, `field-error`, `field-group`, `field-set`, `field-legend`, `field-content`, `field-separator` | `orientation`(`vertical`) | `Field`는 `role="group"`, `FieldError`는 `role="alert"` |
| `Checkbox`, `Switch` | `checkbox`, `checkbox-indicator`, `switch`, `switch-thumb` | `checked`(`true`\|`false`\|`"indeterminate"`), `onCheckedChange` | Radix. native `<input type="checkbox">`가 아니므로 시험은 role과 `aria-checked`로 본다 |
| `Empty` 계열 | `empty`, `empty-header`, `empty-icon`, `empty-title`, `empty-description`, `empty-content` | — | **폐기 예정.** 가운데 정렬이라 UX-G4.4와 맞지 않는다. `EmptyState`를 쓴다. 다음 minor에서 지운다 |
| `EmptyState` / `empty-filter` | `empty-state` | `title`, `description?`, `action?`, `icon?`, `framed`(`false`), `size`(`default`) | 왼쪽 정렬. 제목은 heading이 아니다 |
| `FilterBar`, `FilterField`, `FilterActions` / `empty-filter` | `filter-bar`, `filter-field`, `filter-actions` | `FilterField`: `label`(보이는 글), `hint?`, `htmlFor?` | 줄바꿈하며 가로로 스크롤하지 않는다. `htmlFor`가 없으면 라벨이 컨트롤을 감싼다 |
| `StatStrip`(`createStatStrip`) | `stat-strip` | `items[{key?, label, value, unit?, caption?, tone?, href?, loading?, help?, testId?}]`, `isLoading`(`false`), `size`(`default`, `lg`), `framed`(`false`), `ariaLabel?` | `dl`/`dt`/`dd`. 줄 맨 앞의 글은 같은 자리에서 시작하고 선은 칸 사이에만 있다. 값이 없거나 로딩 중이면 단위도 숨긴다 |
| `AdminSectionCard` / `admin-section-card` | `Card`의 슬롯 | `title`, `description?`, `actions?`, `footer?`, `size`(`sm`), `headingLevel`(`2`), `ariaLabel?` | 제목은 `role="heading"`과 `aria-level`. `ariaLabel`이 있을 때만 `role="region"`. 카드 안에 카드를 두지 않는다 |

상태 색 이름은 `StatusTone = "success" | "warning" | "destructive" | "info" | "neutral"`이다([ux-guide](ux-guide.md) UX-G5.1).

### 4.2 Button·오류 패널

**Button** — `button[data-slot=button]`. `data-variant`, `data-size`가 붙고 처리 중이면 `data-loading`이 붙는다.

| prop | 기본 | 계약 |
|---|---|---|
| `type` | `"button"` | 폼 제출은 `type="submit"`을 적는다 |
| `variant` | `"default"` | `default`·`outline`·`secondary`·`ghost`·`destructive`·`destructive-solid`·`link` |
| `size` | `"default"` | `default`(32px)·`xs`(24px)·`sm`(28px)·`lg`(36px)와 `icon`·`icon-xs`·`icon-sm`·`icon-lg`. 높이는 마우스 화면의 값이다. 손가락으로 누르는 화면에서는 모두 44px 이상이다([responsive-web](responsive-web.md) RW-4) |
| `loading` | `false` | `aria-disabled`와 `aria-busy`를 달고 클릭과 제출을 막는다. `asChild`의 자식과 안쪽 요소의 처리도 막는다. native `disabled`를 걸지 않아 **초점이 남는다**. 스피너는 그리지 않는다. 라벨이나 아이콘은 앱이 바꾼다 |
| `disabled` | `false` | native `disabled`. `loading`과 함께면 `loading`이 우선한다 |
| `disabledReason` | — | `disabled`일 때 `title`로 보인다 |
| `asChild` | `false` | 자식 요소(예: 링크)에 모양과 속성을 넘긴다. 이때 `type`은 붙이지 않는다 |

`variant`가 `outline`이나 `ghost`인 단추에 `aria-pressed="true"`를 주면 눌림 모양이 보인다.

**진행 중 표시** — 앱의 일을 기다리는 동안에는 누른 컨트롤에 native `disabled`를 걸지 않는다(UX-G9.2). 초점이 사라지기 때문이다.

- `Button`, `AlertDialogAction`, `SelectTrigger`, `NativeSelect`, `Switch`, `Checkbox`는 `loading`을 받는다. `aria-busy`와 `aria-disabled`를 달고, 누르거나 바꾸지 못하게 하고, 초점은 그대로 둔다. `NativeSelect`는 `value`로 값을 정하는 칸에만 쓴다.
- 공용 부품이 아닌 단추와 폼은 `@kor-travel/ui/pending`의 `pendingProps(busy)`, `pendingFormProps(busy)`를 펼친다. 폼은 단추를 막아도 `requestSubmit()`이나 제출 단추 없는 폼의 Enter가 통과하므로 `pendingFormProps`를 쓴다.
- `useSingleRun(run)`은 `[start, pending]`을 준다. 화면이 진행 중으로 바뀌기 전의 두 번째 실행까지 막는다.
- `DropdownMenuItem`의 `disabled`는 native 속성이 아니라서 그대로 쓴다.
- **다른 줄이나 다른 일** 때문에 막는 단추는 `disabled`를 쓴다. 한 단추가 두 경우를 다 겪으면 `loading={busyId === row.id} disabled={busyId !== null}`로 적는다. `loading`이 이긴다.

**요청 번호** — 오류를 서버 기록에서 찾는 번호다(UX-G4.2). 오류 안내와 로그 화면이 모두 "요청 번호"로 적는다. API의 이름은 `request_id`와 `X-Request-ID`다.

- `readRequestId(body, headers?)` / `request-id`: 본문의 `request_id`(`detail`이나 `error` 안도 본다)가 먼저고, 없으면 `X-Request-ID` 헤더다. 영문, 숫자, `.`, `_`, `:`, `-`로 된 64자까지만 받고 나머지는 버린다.
- `withRequestId(문구, 번호)`는 끝에 `(요청 번호 …)`를 붙이고 `splitRequestId`가 다시 나눈다. 글만 넘길 수 있는 알림은 이대로 보인다.
- `RequestIdNote` / `request-id-note`: 작은 보조 글과 복사 단추. `ErrorText`는 `withRequestId`로 만든 문구를 받아 번호를 아래 줄에 나눠 그린다. `InlineError`와 운영 화면의 오류 자리는 스스로 나눠 그린다.
- 공개 화면은 `publicRequestId(status, 번호)`를 거쳐 서버 오류(5xx)일 때만 보인다.

**초점 표시** — `Button`, `TabsTrigger`, 입력과 선택 컨트롤, `AccordionTrigger`, `ScrollArea` viewport, 링크 `Badge`가 같은 모양을 쓴다. `focus-visible`일 때 2px outline을 2px 띄워 `outline-kt-focus` 색으로 그린다. 테두리 색을 바꾸거나 반투명 ring을 더하지 않고, 전환 효과에 outline을 넣지 않는다. 선택 카드 `FieldLabel`은 안쪽 컨트롤의 outline만 보인다. 앱의 전역 CSS는 [frontend-stack](frontend-stack.md) FS-7.8을 따른다.

**터치 영역** — `Checkbox`와 `Switch`는 보이는 크기를 그대로 두고 눌리는 자리만 44px로 넓힌다. `VirtualTable`의 선택 칸은 좁은 화면과 터치 화면에서 44×44px이라 이웃 칸과 겹치지 않는다.

**AppErrorPanel**(`createAppErrorPanel({useRecovery, Button, render?})` / `app-error-panel`) — `error`, `reset?`, `standalone`(`false`), `inShell`(`false`). 루트는 `section[role=alert]`이고 제목은 `h1`이다. 단추는 `다시 시도`·`이전 화면`, 상세는 `<details>`(`오류 정보 보기`·`오류 정보 닫기`)다. 화면 파일을 못 받은 오류는 `createErrorRecovery({storagePrefix, …})` / `error-recovery`가 경로마다 한 번만 새로 고친다.

### 4.3 창·표

| 컴포넌트 | 부분(export) | 슬롯 | 계약 |
|---|---|---|---|
| `Dialog` | `DialogTrigger`, `DialogPortal`, `DialogOverlay`, `DialogContent`, `DialogHeader`, `DialogFooter`, `DialogTitle`, `DialogDescription`, `DialogClose` | `dialog-overlay`, `dialog-content`, `dialog-title` 등 | `DialogContent`: `size`(`md`; `sm`·`lg`·`xl`·`2xl`·`full`), `showCloseButton`(`true`), `overlayProps?`, `unstyled`(`false`). `Dialog`: `backDismiss`(`false`). 초점 계약은 [ux-guide](ux-guide.md) UX-G4.8 |
| `AlertDialog` | Dialog와 같은 부분과 `AlertDialogMedia`, `AlertDialogAction`, `AlertDialogCancel` | `alert-dialog-*` | `size`(`default`, `sm`). `Cancel`의 기본 모양은 `outline`. 첫 초점은 취소에 있다. 동사 라벨은 부르는 쪽이 정한다(UX-G4.6) |
| 확인 창 / `confirm-dialog` | `createConfirmDialog`, `usePanelConfirm`, `TriggerConfirm`, `ControlledConfirm` | `alert-dialog-*` | `createConfirmDialog`와 `usePanelConfirm`의 취소 라벨 기본은 `취소`다. `TriggerConfirm`과 `ControlledConfirm`의 취소 단추는 앱이 넣는다. 앞의 둘은 `confirmLabel`에 `확인`·`예`·`OK` 같은 말을 받지 않는다. 개발 중에는 오류를 내고 운영에서는 `진행`으로 바꾼다. 어느 것을 쓸지는 앱이 정한다 |
| `Popover` | `PopoverTrigger`, `PopoverAnchor`, `PopoverContent`, `PopoverHeader`, `PopoverTitle`, `PopoverDescription` | `popover-*` | `align`(`center`). `backDismiss`는 §4.10 |
| `Tooltip` | `TooltipProvider`, `TooltipTrigger`, `TooltipContent` | `tooltip-*` | `TooltipProvider`의 `delayDuration` 기본은 `0`이다 |
| `Tabs` | `TabsList`, `TabsTrigger`, `TabsContent` | `tabs-list`, `tabs-trigger`, `tabs-content` | `orientation`(`horizontal`), `TabsList` `variant`(`default`) |
| `Breadcrumb` | `BreadcrumbList`, `BreadcrumbItem`, `BreadcrumbLink`(`asChild`), `BreadcrumbPage`, `BreadcrumbSeparator`, `BreadcrumbEllipsis` | `breadcrumb-*` | `BreadcrumbPage`는 `aria-current="page"` |
| `HelpTip`, `ClickHelpTip` / `help-tip` | 같음 | `popover-*`, `tooltip-*` | `HelpTip`의 이름은 `도움말: {label}`이다. 마우스를 올리거나 초점이 가면 tooltip, 누르면 popover다. `ClickHelpTip`은 누를 때만 열리고, 이름은 `label`(`도움말`) 그대로이며, 크기는 앱이 `className`으로 정한다. 겉모양과 초점 정책은 `createHelpTip`으로 바꾼다 |
| `Table` 계열 | `TableHeader`, `TableBody`, `TableFooter`, `TableRow`, `TableHead`, `TableCell`, `TableCaption` | `table-container`(스크롤 상자), `table`, `table-row` 등 | 스크롤 상자는 `role="group"`, `tabIndex=0`이고 이름은 `{표 이름} (가로 스크롤)`이나 `표 가로 스크롤`이다. `containerClassName`·`containerStyle`·`containerTestId` 등으로 바꾼다. `TableHeader` `sticky`(`false`), `TableHead`는 `scope="col"` |

`DialogContent`와 `AlertDialogContent`의 자식은 창 안쪽 폭에 맞는다. 넓은 표는 `Table`의 스크롤 상자가 맡는다. 폭을 내용에 맞추는 창(`w-fit`, `w-auto`)은 지원하지 않는다. `DialogContent`가 닫기 단추를 그리면 `DialogTitle`이 오른쪽을 비운다. `AccordionContent`는 안쪽 초점 표시가 잘리지 않는다.

### 4.4 VirtualTable·Pager

**VirtualTable** / `virtual-table` — TanStack Table 위의 표다. `DataTable`과 `DataTableClampCell`은 같은 부품의 다른 이름이다.

| 영역 | prop(기본) | 계약 |
|---|---|---|
| 컬럼 | `columns`와 `meta: {align, wrap, rowHeader, className, headerClassName, cellClassName, headerStyle}` | 숫자와 시각은 `meta.align: "right"` |
| 정렬 | `manualSorting`(**`true`**), `sorting`·`onSortingChange`, `initialSorting`(`[]`), `enableSortingRemoval`(`true`) | 전체 자료를 가진 목록만 `manualSorting={false}`로 화면에서 정렬한다. 정렬할 수 있는 머리 칸에 `aria-sort`가 붙는다. `sortButtonTestIdPrefix`가 있으면 단추의 testid는 `{prefix}{열 id}`다 |
| 선택 | `enableRowSelection`(`false`, 행마다 정하는 함수도 받음), `rowSelection`·`onRowSelectionChange`, `rowSelectionLabel?`, `renderBulkActions?` | 체크박스 이름은 `{행 이름} 선택`이고 `rowSelectionLabel`이 없으면 `행 선택`, 머리 칸은 `전체 선택`이다. 고른 행이 있으면 `bulk-actions[role=region]` 이름 `선택 항목 작업` |
| 가상화 | `virtualized`(`false`), `estimateRowSize`(`40`), `overscan`(`12`), `stickyHeader`(`false`), `height?` | 켜면 `role="table"`·`rowgroup`·`row`·`columnheader`·`cell`과 `aria-rowcount`·`aria-rowindex`를 직접 단다. 높이를 정해야 한다 |
| 상태 | `isLoading`, `skeletonRowCount`(`6`), `isError`·`error`·`errorTitle`·`errorState`·`onRetry`, `emptyMessage`(`"데이터가 없습니다."`)·`emptyState` | 오류를 먼저 본다. 로딩은 표에 `aria-busy`를 단다. 오류 제목 기본은 `목록을 불러오지 못했습니다`, `onRetry`가 있으면 `다시 시도`가 보이고 Promise가 끝날 때까지 잠긴다 |
| 행 | `onRowClick`(Enter·Space 포함), `isRowActive` → `data-state="selected"`, `rowTestId`, `rowIdentity`, `renderRowDetails` | `aria-selected`를 달지 않는다 |
| 이름 | `ariaLabel`, `caption`, `containerTestId`, `tableTestId`, `tableSlot`(`"table"`) | 스크롤 상자는 §4.3 `Table`과 같다 |

검색 도구 줄, 카드 보기, 페이지 이동은 들어 있지 않다.

**OffsetPager·CursorPager**(`createPaginationBar` / `pagination-bar`) — `nav[data-slot=pager]`. 이름은 `{navAriaPrefix 또는 ariaPrefix} pagination {placement}`에서 있는 것만 잇는다. 단추에 보이는 글은 `첫 페이지`·`이전`·`다음`·`마지막 페이지`, 접근성 이름은 `첫 페이지`·`이전 페이지`·`다음 페이지`·`마지막 페이지` 앞에 `ariaPrefix`를 붙인 것이다. 요약은 `페이지 n / m`이고 `totalCount`를 주면 `· 총 N건`을 잇는다. `CursorPager`에는 마지막 페이지 단추가 없다. 끝에 있는 단추는 `disabled`, 읽는 중에는 `loading`이라 초점이 남는다. 한 쪽에 몇 건을 볼지는 앱이 따로 둔다.

### 4.5 복사·JSON·상세·상태

모두 조립 함수다. 앱의 `Button`, `Link`, 알림, 상태 사전을 한 번 연결한다.

| 컴포넌트 | 슬롯 | prop(기본) | 계약 |
|---|---|---|---|
| `CopyButton`(`createCopyButton`) | `data-state="copied"` | `value`, `label`(`"값"`) | 이름은 `{label} 복사`. 성공하면 1.2초 동안 아이콘이 바뀌고 sr-only로 `복사됨`을 알린다. 실패나 보안 연결이 아닌 곳에서는 앱이 넘긴 `feedback.error`나 `feedback.info`를 부른다 |
| `JsonViewer`(`createJsonViewer`) | `json-viewer` | `value`, `maxHeight`(`"md"`; `sm`·`lg`), `tone`(`"default"`; `destructive`), `copyable`(`false`), `aria-label?` | 값이 없으면 앱이 정한 빈 값 글자 |
| `DetailList`(`createDetailList`) | `detail-list` | `items[{label, value, mono?, copyable?, href?, help?, numeric?}]`, `layout`(`"stacked"`; `inline`), `columns`(`"auto"`; `1`·`2`) | `dl`. 값이 없으면 빈 값 글자. `copyable`은 글자와 숫자에만 단추를 단다 |
| `StatusBadge`, `LevelBadge`, `SeverityBadge`, `HttpStatusBadge`, `LiveBadge`(`createStatusBadges`) | `data-tone` | `status`(또는 `level`·`code`·`state`), `tone?`, `label?`, `hideDot`(`false`) | 점과 글을 함께 쓴다. `HttpStatusBadge`는 코드만 보이고 점이 없으며 `tone`과 `label`을 받지 않는다. `LiveBadge`는 `role="status"`와 `aria-live="polite"`. 상태의 이름과 색은 앱의 사전이 정한다 |

### 4.6 폼

| 컴포넌트 | 계약 |
|---|---|
| `createFormFields({Input, HelpTip, FieldMessage})` / `shared-fields` | `FormField`, `FormSelect`, `FormTextArea`를 만든다. `label`, `hint?`, `help?`, `error?`, `required?`, `reserveMessage`(`true`). 라벨은 위, 메시지는 아래 한 자리이고 오류가 안내를 대신한다. 오류가 있으면 `aria-invalid`, `aria-describedby`는 지금 보이는 메시지만 가리킨다. 필수 표시 `*`는 접근성 이름에 들어가지 않는다 |
| `useFieldIds`, `useFieldFeedback`, `describedBy` / `shared-fields` | 앱이 직접 그린 입력 칸에 같은 연결을 준다 |

폼 검증(`validateForm`)은 공용으로 두지 않는다([ADR-020](../adr/020-python-ui-scope-after-resurvey.md) #13). 페이지 제목, 본문으로 건너뛰기, 로그아웃 자리는 §4.7 `AdminShell`이 맡는다([ADR-021](../adr/021-admin-shell-left-drawer-and-single-top-bar.md)). 메뉴 항목과 권한은 앱이 정한다.

### 4.7 로그인·탐색 메뉴·셸

| export/subpath | 공개 계약 |
|---|---|
| `LoginForm` / `login-form` | `onSubmit({credentials:{username,password},nextPath})` 필수. `nextPath` 기본 `/`, `pending` 기본 false, `error`·`onClearError`·`defaultUsername`·`usernameLabel`(아이디)·`brand`(kor travel)·`description`·`footer`·`testId` 선택. username 앞뒤 공백만 제거하며 password는 변형하지 않는다. form은 `aria-busy`, 입력은 required/자동완성/명시 label, 대기 시 readOnly. SSR·초기 hydration에서는 입력과 CTA가 native disabled이며 client effect 준비 뒤 활성화한다. 준비 후 대기 CTA는 native disabled 없이 `aria-disabled`+`aria-busy`로 포커스를 유지하고 동일 틱 중복 제출을 차단한다. 완료·실패 뒤 password DOM 값을 지운다. 위젯은 네트워크·저장소를 사용하지 않는다. |
| `AdminLoginPage` / `login-form` | `LoginForm`에 관리자 로그인 요청과 이동을 더한 화면. `brand` 필수. `railService`를 넘기면 `admin-login-rail`(메뉴 자리)과 `login-submit`이 그 서비스의 메뉴 색을 쓰고 `login-brand`는 폼 밖 메뉴 자리에 한 번만 나온다. 생략하면 색과 배치가 그대로다. |
| `LoginError` / `login-error` | `error`·`id` 선택. 항상 존재하는 `p[role=alert][aria-atomic=true]`, 빈 오류도 슬롯 유지. |
| `LoginStatus` / `login-status` | `status` 필수: checking / authenticated / unauthenticated. `userLabel` 선택. `p[role=status]`에 `data-state`를 표시한다. 인증 판정은 소비자 책임. |
| `AppMenu` / `app-menu` | `groups[{id,label?,items}]` 필수. 항목은 `{id,label,href,exact?}` 또는 `{id,label,onSelect}`, 공통 `icon?`·`hint?`·`disabled?`. `pathname` 기본 `/`, `activeItemId` 미지정이면 경계가 맞는 최장 경로 하나, null이면 비활성. `label` 기본 `주 메뉴`, `testId`, `linkComponent` 선택. `orientation`(기본 `responsive` = lg 미만 가로·이상 세로, `vertical`, `horizontal`)과 `compact`(기본 false, `vertical`에서만 라벨을 sr-only로 두고 `title`과 아이콘(없으면 첫 글자)만 표시)를 적지 않으면 `AdminShell`의 rail·drawer가 `AppMenuLayoutContext`로 정한다. 명시했을 때만 `nav[data-orientation]`이, 접힘일 때만 `[data-compact]`가 붙는다. native nav/ul/a/button, 활성 링크 `aria-current=page`+tint+2px mark, 버튼 type=button. disabled 링크는 href 없는 `span[role=link][aria-disabled=true]`, 버튼은 native disabled. `hint`·icon은 접근성 이름에서 제외. 라벨만 접근성 이름이다. |
| `sanitizeLocalPath` / `navigation` | 루트 기준 로컬 경로만 허용하고 외부·역슬래시·제어문자·경계 문자 인코딩·중첩 인코딩을 `/`로 치환한다. 안전한 pathname/query/hash는 URL 정규화 후 유지. 소비자가 성공 이동에 반환된 경로를 사용한다. |
| `getActiveMenuItemId` / `navigation` | query/hash 없는 로컬 href만 자동 판정한다. 루트는 정확 일치, exact=true 항목은 하위 경로에 활성화하지 않는다. 동률은 첫 항목. hash/query 상태는 앱이 `activeItemId`로 주입. |
| `AdminShell` / `admin-shell` | `menu`(ReactNode, 보통 `AppMenu`) 필수. `area?`·`title?`·`description?`·`descriptionTitle?`·`actions?`는 상단 바 기본값. `brand?`·`railFooter?`는 ReactNode 또는 `({collapsed,inDrawer})=>ReactNode`. 접힌 rail에서는 함수형 `brand`만 그린다. `navigationKey?`(바뀌면 drawer 닫힘·본문 포커스), `collapsible`(true), `collapsedStorageKey?`(값 `"true"`/`"false"`; 기존 값이 `"1"`/`"0"`이면 그 형식을 읽고 유지), `defaultCollapsed`(false), `fillViewport`(false), `mainId`(`main-content`), `labels?`(메뉴 열기·메뉴 닫기·메뉴·본문으로 건너뛰기·메뉴 접기·메뉴 펼치기), `className`·`railClassName`·`drawerClassName`·`mainClassName`·`testId`. `documentTitle?`은 탭 제목이다. 기본은 상단 바와 같은 "영역 - 페이지"이고 앱의 metadata보다 우선한다. 문자열이면 그 글을 쓰고 `false`면 건드리지 않는다. 셸이 사라지면 앱이 정한 제목으로 돌아간다. lg 이상 rail 16rem/접힘 4rem, 미만은 메뉴 버튼(Radix Dialog Trigger: `aria-expanded`·`aria-controls`·`aria-haspopup=dialog`)과 좌측 drawer(`role=dialog`, 이름 `labels.menu`). drawer 안 링크·동작 클릭(수정 키·새 창 제외)과 lg 전환에서 닫는다. `<main id tabIndex=-1>`과 skip link를 렌더한다. |
| `AdminTopBar` / `admin-shell` | `area?`·`title?`·`description?`·`descriptionTitle?`·`actions?`·`leading?`·`className`·`testId`. `header[data-slot=admin-shell-header]` 한 줄(min-h 48px, sticky, safe-area 상단). `h1`은 `formatAdminTitle(area,title)`와 같은 `title` 속성, 설명은 `p` 한 줄 말줄임에 문자열(또는 `descriptionTitle`)을 `title` 속성으로 둔다. 페이지 `h1`은 여기서만 만든다. |
| `AdminPageTitle` / `admin-shell` | `AdminTitleContent`와 같은 prop. `AdminShell` 안에서는 아무것도 그리지 않고 상단 바의 지정 필드만 덮어쓰며 unmount 시 셸 값으로 돌아간다. 셸 밖에서는 `AdminTopBar`를 그린다. 서버 첫 렌더의 제목은 셸 prop이 담당한다. |
| `formatAdminTitle` / `admin-shell` | `(area, page)` → `"영역 - 페이지"`. 한쪽이 비거나 둘이 같으면 남은 하나. `AdminShell`은 탭 제목도 이 값으로 맞춘다. |
| `getLoginErrorMessage` / `login-messages` | 503=설정 확인, 429=시도 제한, 403=허용되지 않은 요청, 기타=자격 증명 확인의 한국어 기본 사전. 서버 원문 오류를 자동 출력하지 않는다. |

슬롯은 `login-form`, `login-brand`, `login-username`, `login-password`, `login-error`, `login-submit`, `login-footer`, `login-status`, `admin-login`, `admin-login-rail`, `app-menu`, `app-menu-group`, `app-menu-group-label`, `app-menu-item`, `app-menu-link`, `app-menu-action`, `app-menu-initial`과 셸의 `admin-shell`, `admin-shell-skip-link`, `admin-shell-rail`, `admin-shell-brand`, `admin-shell-collapse`, `admin-shell-nav`, `admin-shell-rail-footer`, `admin-shell-body`, `admin-shell-header`, `admin-shell-heading`, `admin-shell-title`, `admin-shell-area`, `admin-shell-description`, `admin-shell-actions`, `admin-shell-menu-button`, `admin-shell-main`, `admin-shell-drawer`, `admin-shell-drawer-overlay`, `admin-shell-drawer-header`, `admin-shell-drawer-close`, `admin-shell-drawer-nav`, `admin-shell-drawer-footer`이다. 로그인은 페이지 h1 아래 h2 `로그인`을 만든다. CTA는 `로그인` / `로그인 중…`, 상태는 `로그인 상태 확인 중…` / `로그인됨`(사용자 이름이 있으면 `{userLabel}님, 로그인됨`) / `로그인이 필요합니다.`다. 콜백 예외는 `로그인하지 못했습니다. 잠시 후 다시 시도해 주세요.`로 표시한다.

메뉴 ID는 그룹 내 및 항목 전체에서 유일해야 한다. 그룹/항목/권한/경로/로그아웃 정책은 소비자 소유다. `AppMenu`의 기본 반응형 배치는 lg 미만에서 가로 strip, lg 이상에서 세로 rail이다. 관리자 화면은 [ADR-021](../adr/021-admin-shell-left-drawer-and-single-top-bar.md)에 따라 `AdminShell` 안에서 rail·drawer의 세로 목록으로 쓴다. 최신 Next App Router에서는 client adapter가 Link와 콜백을 주입하고 서버는 `navigation` subpath만 직접 import할 수 있다. 스타일·통합 사용법은 [패키지 안내](../../packages/ui/README.md)를 따른다.

### 4.8 Dagster 운영 표시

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
| `useTypedBeforeReady` / `typed-before-ready` | 화면이 준비되기 전에 적은 글자와 고른 값을 살린다. `Input`, `Textarea`, `NativeSelect`에는 들어 있고, 앱이 직접 그린 칸에만 붙인다. 체크박스와 라디오는 값 자리에 `checked`를 준다. 처음부터 글이 든 `<textarea>`에는 `useDraftBeforeReady`도 쓴다. 새로 고침이나 뒤로 가기로 브라우저가 되살린 옛 값도 고른 값으로 본다. 고르자마자 저장하는 칸에는 `autoComplete="off"`를 준다. |
| `requestUserPosition` / `user-position`, `shareText`·`copyText` / `share-text` | 예외를 던지지 않고 결과를 값으로 준다. 까닭의 이름을 더하는 것은 앱의 분기를 넓히므로 변경 기록에 적는다. |
| `directionsLinks`·`mapSearchLinks`·`kakaoPlaceLink` / `map-directions` | 주소만 만든다. 표시 이름과 순서는 앱이 정한다. |

관리 화면 지도의 오른쪽 상세는 계속 [`MapDetailOverlay`](map-controls.md)를 쓴다. `DetailSheet`는 사용자 지도처럼 모바일 높이 단계와 뒤로 가기가 필요한 화면에 쓴다.

## 5. 문구 사전

**UC-4 (MUST)** 아래 문자열은 계약이며 변경은 파괴 항목이다. 소비자 e2e는 이 문구를 그대로 단언할 수 있다. 절마다 따로 적은 문구도 같다.

| 문구 | 사용처 |
|---|---|
| `복사됨`, `{label} 복사` | CopyButton의 sr-only 안내와 이름 |
| `데이터가 없습니다.` | VirtualTable `emptyMessage` 기본 |
| `목록을 불러오지 못했습니다`, `다시 시도` | VirtualTable 오류 |
| `다시 시도`, `이전 화면` | AppErrorPanel |
| `첫 페이지`, `이전 페이지`, `다음 페이지`, `마지막 페이지` | Pager 단추의 접근성 이름(`ariaPrefix`가 앞에 붙는다) |
| `페이지 {n} / {m} · 총 {N}건` | Pager 요약 |
| `도움말: {label}` | HelpTip 이름 |
| `전체 선택`, `행 선택`, `{행 이름} 선택`, `선택 항목 작업` | VirtualTable 선택 |
| `취소` | 확인 창의 취소 기본 |
| `본문으로 건너뛰기`, `메뉴 열기`, `메뉴 닫기` | AdminShell |

값이 없을 때의 글자(보통 `—`)는 앱이 조립 함수에 넘긴다. 문구는 한국어 고정이며 i18n 훅은 두지 않는다.

## 6. heading 구조

**UC-5 (MUST)**

| 위치 | heading | 제어 |
|---|---|---|
| 페이지 제목 | `h1`. `AdminTopBar`(`AdminShell` 상단 바)만 만든다([ADR-021](../adr/021-admin-shell-left-drawer-and-single-top-bar.md)) | — |
| 섹션 | `AdminSectionCard`, `SettingsSection`: 기본 2단계 | `headingLevel` |
| 창 | `DialogTitle`·`AlertDialogTitle`·`DetailSheetTitle` = `h2` | — |
| 빈 상태 | `EmptyState`의 제목은 heading이 아니다 | — |
| 오류 패널 | `AppErrorPanel` = `h1`. 페이지를 대신할 때 쓴다 | — |
| 상세 목록·통계 | `dl`/`dt` | — |

한 페이지에 `h1`은 하나이고 레벨을 건너뛰지 않는다. 접근성 이름에 배지와 운영 정보를 넣지 않는다([ux-guide](ux-guide.md) UX-G1.9).

## 7. 앱별 셀렉터 대응

**UC-6** 종료. 앱의 옛 셀렉터를 공용 이름으로 옮기던 표였다. 앱이 1.x를 채택해 더 쓰지 않는다. 처음 표는 [2026-09 조사](../survey/cross/ui-components.md)에 근거가 남아 있다.

## 8. 앱 확장의 흡수

**UC-7** 종료. 이식할 때 더한 확장을 흡수할지 정하던 표였다. 흡수한 것은 §4에 있다.

## 9. 버전 규칙과 파괴 항목

**UC-8 (MUST)** [ADR-026](../adr/026-breaking-changes-ship-as-minor-in-1x.md)의 적용이다. 릴리스 절차는 [release runbook](../runbooks/release.md), 버전 레지스트리는 [versions.md](versions.md).

| 구분 | 항목 | 버전 |
|---|---|---|
| 파괴(minor) | 토큰 이름·의미 변경, `data-slot` 이름 변경·삭제, testid prop 이름 변경, §5 문구 변경, prop 기본값 변경(예: `manualSorting`·`type`·`headingLevel`·`emptyMessage`), 정렬 모드 의미 변경, export 이름 변경·삭제, CSS 파일 경로 변경, peer 범위 축소, deprecated alias 제거, heading 레벨 변경 | `1.N+1.0`. CHANGELOG `### Breaking` + 이관 절 필수. rc 대신 발행 전에 앱 하나에서 시험한다([ADR-026](../adr/026-breaking-changes-ship-as-minor-in-1x.md)) |
| 비파괴(patch 이상) | 선택 prop 추가, 새 컴포넌트·subpath 추가, 슬롯 **추가**, variant 추가, 내부 클래스·DOM 깊이 변경, 버그 수정(계약 유지) | `1.N.M+1`(additive). 파괴 변경과 함께면 minor |
| 폐기 | 토큰 이름·prop 폐기는 1 minor 동안 alias·경고 유지 후 다음 minor에서 제거 | 예고 → 제거 |
| 독립 버전 | tokens·ui·py는 독립 버전. ui는 `@kor-travel/tokens`의 정확한 버전 하나를 peer로 요구한다 | 조합은 [packages](../architecture/packages.md)에 있다 |

파괴 항목 여부가 애매하면 파괴로 본다. 소비자 e2e·계약 테스트가 먼저 깨지도록 계약 테스트(§11)를 유지한다.

## 10. 엔진 미확인 항목

**UC-9** 철회([ADR-020](../adr/020-python-ui-scope-after-resurvey.md) #14). 처음 고른 엔진의 확인 목록이었다. 지금 엔진은 Radix다([ADR-017](../adr/017-shadcn-radix-shared-components.md)).

## 11. 검증

**UC-10 (MUST)**

| 검사 | 도구 | 내용 |
|---|---|---|
| 계약 단위 테스트 | Vitest + Testing Library(`packages/ui/test`) | 슬롯·기본값·문구·ARIA·heading |
| 브라우저 시험 | Playwright(`packages/ui/smoke`) | 초점, 터치 높이, 좁은 화면, 셸, 지도 |
| 타입 | `npm run check`, `check:examples` | `noUncheckedIndexedAccess`와 사용 예시 |
| 설치 | `check:dependencies`(앱) | 앱이 고정한 버전과 묶음의 해시 |
| 채택 | 앱의 CI와 e2e | 채택 PR 본문에 결과를 적는다 |

## 12. 열린 결정

미저장 이탈 경고는 정하지 않았다. 앱마다 다른 항목의 공용화는 [T-508](../tasks/T-508-deferred-items-reevaluation.md)에서 다시 본다.

## 13. 근거

- 지금 계약: [packages/ui/src](../../packages/ui/src), [package.json](../../packages/ui/package.json), [UI README](../../packages/ui/README.md).
- 결정: [ADR-007](../adr/007-react-ui-package-delivery.md), [ADR-017](../adr/017-shadcn-radix-shared-components.md), [ADR-020](../adr/020-python-ui-scope-after-resurvey.md), [ADR-021](../adr/021-admin-shell-left-drawer-and-single-top-bar.md), [ADR-026](../adr/026-breaking-changes-ship-as-minor-in-1x.md).
- 처음 계획(2026-09): [ui-components 조사](../survey/cross/ui-components.md), [ux-patterns 조사](../survey/cross/ux-patterns.md), [설계 브리프](../plan/design-brief.md) D-09·D-10·D-31.
