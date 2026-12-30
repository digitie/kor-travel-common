# 공용 로그인·탐색 메뉴·관리자 셸

React 19용 `@kor-travel/ui` 개발 후보다. 사용자 요청에 따른 [T-215](../../docs/tasks/T-215-shared-login-menu.md)의 최소 구현이며 T-201 전체 기반·T-214 릴리스 gate 완료를 뜻하지 않는다. 실제 채택 전에 [UI 계약](../../docs/standards/ui-contract.md)과 소비자별 React 업그레이드·라이선스·빌드 gate를 확인한다.

## 사용

소비자는 검증한 UI·tokens tarball을 설치한다. 소비자 Tailwind CSS 진입점에서 다음을 포함한다. `@source` 경로는 소비자 CSS 위치에 맞춘다.

```css
@import "tailwindcss";
@import "@kor-travel/tokens/theme.css";
@import "@kor-travel/tokens/base.css";
@source "../node_modules/@kor-travel/ui/dist";
```

인증·redirect는 소비자 콜백이다. `authenticate`는 앱이 구현하고 HTTP 상태를 `getLoginErrorMessage`로 매핑하거나 안전한 한국어 문구를 `error`에 전달한다. 콜백을 Promise로 반환하면 위젯이 기다리는 동안 중복 제출을 막는다.

```tsx
"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { AppMenu, LoginForm } from "@kor-travel/ui";
import type { LoginCredentials } from "@kor-travel/ui";

export function Login({ authenticate }: {
  authenticate: (credentials: LoginCredentials) => Promise<void>;
}) {
  const router = useRouter();
  return <LoginForm brand="우리 서비스" nextPath="/admin" onSubmit={async ({ credentials, nextPath }) => {
    await authenticate(credentials);
    router.replace(nextPath);
  }} />;
}

export function Menu() {
  const pathname = usePathname();
  return <AppMenu pathname={pathname} linkComponent={Link} groups={[
    { id: "main", items: [{ id: "home", label: "홈", href: "/" }] },
  ]} />;
}
```

Next의 Server Component에서 콜백을 전달하지 않는다. 위 예처럼 Client Component에서 adapter를 구성한다. Next 의존은 소비자에만 있고 패키지는 서버 순수 함수 subpath(`navigation`, `login-messages`)도 제공한다. 인증 상태·권한은 서버에서 검증하며 `LoginStatus`나 메뉴 숨김은 접근 제어가 아니다.

## 관리자 셸

관리자 화면은 `AdminShell`을 레이아웃에 한 번 둔다([ADR-021](../../docs/adr/021-admin-shell-left-drawer-and-single-top-bar.md)). lg(1024px) 이상은 좌측 rail(16rem, 아이콘 4rem 접힘), 그 아래는 한 줄 상단 바 왼쪽 메뉴 버튼으로 여는 좌측 drawer다. 페이지 제목은 상단 바의 `h1` "영역 - 페이지"이고 설명은 같은 줄에 작은 글씨로 말줄임한다. 앱 설명 문구는 넣지 않는다.

```tsx
// app/(admin)/layout.tsx
"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { AdminShell, AppMenu } from "@kor-travel/ui";
import { NAV_GROUPS, pageLabel } from "@/lib/admin-pages"; // 앱 소유 nav 정본

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  return <AdminShell area="날씨" title={pageLabel(pathname)} brand="날씨" navigationKey={pathname}
    collapsedStorageKey="kor-travel-weather:sidebar-collapsed"
    railFooter={({ collapsed }) => <LogoutButton iconOnly={collapsed} />}
    menu={<AppMenu groups={NAV_GROUPS} pathname={pathname} linkComponent={Link} />}>
    {children}
  </AdminShell>;
}

// app/(admin)/weather/page.tsx 안의 client 컴포넌트
<AdminPageTitle title="날씨지도" description={`활성 위치 카탈로그 ${count}곳`} actions={<RefreshButton />} />
```

- `title`은 페이지 이름(또는 이미 합친 문자열), `area`는 서비스 영역이다. `formatAdminTitle(area, title)`로 document.title도 맞춘다.
- `navigationKey`가 바뀌거나 drawer 안 메뉴를 누르면 drawer가 닫히고 포커스가 `<main id="main-content">`로 간다.
- `AppMenu`는 셸 안에서 자동으로 세로 목록이 된다. 셸 밖 기존 사용은 그대로다.
- 지도처럼 화면 높이를 채우는 페이지는 `fillViewport`와 `mainClassName`으로 본문 스크롤을 직접 다룬다.
- 페이지마다 셸을 감싸는 앱은 `AdminShell`에 `title`·`description`·`actions`를 직접 줘도 된다.
- 모바일 폭(320px)에서 상단 바 `actions`는 아이콘 버튼 1~2개로 둔다. 많으면 본문 툴바로 옮긴다.
- 셸 안의 `AppMenu`에 `orientation`을 직접 주지 않는다(주면 셸의 세로·접힘 배치를 이긴다).
- drawer가 열려 있으면 rail의 메뉴도 DOM에 남으므로 `AppMenu testId`가 두 번 나온다. e2e는 `getByRole("dialog")` 안으로 범위를 좁힌다.
- drawer 움직임은 `@kor-travel/tokens/radix.css`(tw-animate·`data-open` variant)를 불러온 앱에서만 보인다. 없어도 동작은 같다.
- 저장된 접힘 상태는 hydration 뒤 적용되므로 첫 화면에서 rail 폭이 한 번 바뀔 수 있다.

## 선택 peer

아래 진입점을 쓰는 앱만 `echarts`와 `motion`을 정확한 버전으로 **둘 다** 설치한다. 하나라도 없으면 `next build`가 `Can't resolve`로 실패한다. 표에 없는 진입점에는 필요 없다. 표가 실제 import와 다르면 시험(`test/source-contract.test.ts`)이 실패한다.

| 진입점 | 필요한 peer |
|---|---|
| `@kor-travel/ui/echarts-line-chart` | `echarts 6.1.0`, `motion 15.0.3` |
| `@kor-travel/ui/ops-collections` | `echarts 6.1.0`, `motion 15.0.3` |

## 운영 콘솔(`ops`)

`@kor-travel/ui/ops`는 운영 콘솔 공용 프리미티브다. 계약·동작 규칙의 정본은
[운영 콘솔 설계](../../docs/architecture/ops-console.md)이고 여기서는 진입점만 적는다.

- 상태 레지스트리(`opsStatus`·`createOpsStatusRegistry`)와 배지(`OpsStatusBadge`·`OpsLiveBadge` 등). 앱 덮어쓰기는 `OpsStatusProvider`로 준다.
- `KstTime`·`formatDurationMs`, `FilterBar`, `CursorPager`(keyset만), `JsonViewer`·`JsonModal`(클라이언트 이중 가림).
- `@kor-travel/ui/ops-failure-resource`의 `useOpsFailureResource`는 실패 목록과 상세를 다시 읽는다. 앱은 `path`, `read`, `liveEnabled`, `url`, `getTicket`, `poll`, `onDenied`를 넘긴다. 상세에는 `signature`를 더한다. 150ms 동안 이벤트를 모으고 연결이 없으면 15초 간격으로 조회한다. 구독을 거절하면 앱이 넘긴 `verify`로 권한을 확인한 뒤 새 조회 결과로만 연결한다.
- `ConfirmAction`(tier 0~3)·`ActionButton`(`OpsAllowedAction` + 멱등 키 재사용), `useOpsLive`·`OpsLiveClient`(WS·polling 대체).
- 계약 타입은 `src/ops-contract.schema.json`(Python 모델 스냅샷)에서, 가림 규칙은 Python `redaction.json`에서 생성한다.
  정본이 바뀌면 `node packages/ui/scripts/gen-ops-contract.mjs`·`gen-ops-redaction.mjs`를 다시 돌린다(drift 시험이 막는다).
- 로그 상세(`OpsLogWorkspace`와 그 안의 `OpsLogConsole`)는 좁은 화면에서 [뒤로 가기 훅](#뒤로-가기로-창-닫기)을 쓴다. 1.7.4에서 올릴 때 고칠 시험은 [이관 절](../../CHANGELOG.md#174에서-이관)에 있다.
- 수집 일정, 주기 바꾸기, 부하, 수집 설명 화면은 `@kor-travel/ui/ops-collections`의 `OpsCollectionsScreen`이다. 차트를 쓰므로 `echarts`와 `motion` [peer](#선택-peer)가 필요하다. 붙이는 법은 [적용 가이드 §23](../../docs/runbooks/dagster-adoption.md#23-수집-화면-채택)에 있다.
- 외부에 발급한 키의 목록, 발급, 바꾸기, 폐기, 사용량 화면은 `@kor-travel/ui/public-api-keys`의 `ExternalKeysScreen`이다. 응답 모양은 Python `kortravelcommon.external_keys.api`와 같다. 차트 라이브러리는 필요 없다. 헤더로만 받는 앱은 `places={["server"]}`를 준다. 붙이는 법은 [채택 안내](../../docs/runbooks/api-callers.md#관리-화면)에 있다.
- WS ticket 발급기 `issueOpsTicket`은 서버 전용 `@kor-travel/ui/ops-ticket`이다. 공유 비밀을 브라우저 번들에 넣지 않는다.

## 검색·차트·지도 접근성

```tsx
import { useImeSearch } from "@kor-travel/ui/use-ime-search";

function Search({ initial, revision, submit }) {
  const { inputProps, inputKey } = useImeSearch({
    value: initial, resetKey: revision, onCommit: submit,
  });
  return <input key={inputKey} aria-label="장소 검색" {...inputProps} />;
}
```

- 계정 변경, 초기화, 후보 선택처럼 초안을 교체할 때만 새 revision을 발급한다. 문자열 또는 유한한 정수로 만들고 재사용하지 않는다. 입력의 key에 inputKey를 연결해 종료 전 조합 이벤트를 격리한다. 일반 응답은 입력을 바꾸지 않는다. 검색 결과에는 요청 취소와 최신 요청 판정을 따로 적용한다.
- `@kor-travel/ui/chart-time-selector`의 `ChartTimeSelector`에는 오름차순 times와 selected, onChange, label, renderValue를 전달한다. 실제 차트의 이미지 영역 밖에 두고 시각·단위·결측 여부를 읽도록 한다. 값이 사라지면 선택을 해제한다. 모달의 Escape 처리와 겹치면 clearOnEscape를 끈다.
- 단추와 문구를 앱이 그리는 차트는 같은 파일의 `useChartTimeKeys({ times, selected, onChange, clearOnEscape })`를 쓴다. 돌려받은 `onKeyDown`을 단추에 주고 `active`로 고른 시점을 보인다.
- canvas 차트의 색은 `@kor-travel/ui/chart-colors`의 `useChartColors(host, ["--brand", "--text-secondary"])`로 읽는다. `host`는 색 변수가 정해진 요소의 ref다. 같은 순서의 배열을 돌려주고 밝은·어두운 화면이 바뀌면 다시 읽는다. 처음에는 빈 배열이다.
- `@kor-travel/ui/map-marker-skip`의 `MapMarkerSkipLink`와 `MapMarkerSkipTarget`을 실제 마커 목록 앞뒤에 둔다. 지도별로 고유한 ID를 targetId와 id에 각각 지정한다. 포털이 사용하는 DOM 순서와 키보드 탭 이동, 이동 전후 스크롤 위치를 확인한다.

## 표(`virtual-table`)

- `VirtualTable`의 열 정의(`columns`)는 컴포넌트 밖에 두거나 `useMemo`로 고정한다. 그릴 때마다 새로 만들면 칸을 다시 만들어 칸 안에서 연 창과 메뉴가 닫히고 입력하던 값이 사라진다.

## 뒤로 가기로 창 닫기

휴대전화·브라우저의 뒤로 가기가 페이지를 벗어나는 대신 마지막에 연 창 하나를 닫는다. 닫기 버튼, Escape, 바깥 누르기로 닫아도 방문 기록은 남지 않는다.

```tsx
// app/layout.tsx: <body> 바로 아래 한 번. Suspense나 특정 메뉴의 layout.tsx 안에는 두지 않는다.
import { BackDismissRoot } from "@kor-travel/ui/back-dismiss";
<body><BackDismissRoot />{children}</body>

// 공통 창은 속성만 켠다.
<Dialog open={open} onOpenChange={setOpen} backDismiss>…</Dialog>

// 직접 만든 패널과 메뉴
useBackDismiss({ open: menuOpen && isMobile, onDismiss: () => setMenuOpen(false) });
```

- `BackDismissRoot`는 `backDismiss`나 `useBackDismiss`를 쓰는 앱과 운영 콘솔 로그 화면(`OpsLogWorkspace`, `OpsLogConsole`), `DetailSheet`를 쓰는 앱에 둔다. Chromium은 `popstate` 처리기를 등록한 순서대로 부르므로, 첫 화면과 함께 연결해야 앱 라우터보다 먼저 받는다. 라우터가 먼저 받으면 창을 닫는 이동을 화면 이동으로 처리한다.
- **열림을 주소(`searchParams`)로 정하고 `router.replace`로 닫는 창이 있으면 루트가 반드시 있어야 한다.** 루트가 없으면 Chromium에서 닫는 이동이 취소돼, 뒤로 가기로 창이 닫히지 않고 페이지도 떠나지 못한다. 닫기 버튼과 링크는 동작한다. 늦게 연결된 루트도 믿을 수 없다.
- 개발 모드(`next dev`)에서 루트 없이 창을 열면 콘솔에 한 번 알린다. 운영 빌드에는 나오지 않는다.
- 앱의 상태(`useState` 등)로 바로 여닫는 창은 루트가 없거나 늦게 연결돼도(1.8.1부터) 뒤로 가기로 하나씩 닫히고, 닫으면서 시작한 이동도 취소되지 않는다. 다만 Chromium에서 다음이 다르다. Firefox와 Safari는 루트가 있을 때와 같다. 루트가 있어도 첫 화면의 hydration이 실패해 React가 화면을 다시 그리면 첫째와 둘째 차이가 생긴다.
  - 닫힌 창의 기록이 다음 이동까지 남는다. 뒤로 가기는 남은 기록을 건너뛰므로 보통 한 번이면 된다. `history.state.ktBack.above`가 0이 되기를 기다리는 시험은 통과하지 않는다.
  - 새 탭에서 처음 연 화면처럼 돌아갈 페이지가 없으면 창을 닫은 뒤의 첫 뒤로 가기는 화면을 바꾸지 않는다. 외부 앱에서 연 탭을 뒤로 가기로 닫으려면 한 번 더 눌러야 한다.
  - 남은 기록에서 새로 고치거나 새 문서에 갔다가 돌아온 뒤, 스크립트가 준비되기 전에 누른 뒤로 가기도 한 번 더 필요하다. 훅을 창이 열릴 때만 부르는 화면은 스크립트가 준비된 뒤에도 남은 기록의 수만큼 더 눌러야 한다. 루트를 두거나, 훅을 화면에 늘 두고 `open`만 바꾼다.
  - 주소로 연 창을 닫기 버튼으로 닫은 뒤의 첫 뒤로 가기는 화면을 바꾸지 않을 수 있다.
  - 창을 닫는 `popstate`가 먼저 등록된 라우터와 앱의 처리기에도 온다. 앱의 처리기는 이 이동으로 화면을 바꾸거나 지도 위치를 되돌리지 않아야 한다.
- 저장하지 않은 내용이 있으면 `onDismiss`(또는 `onOpenChange`)에서 닫지 않고 확인 창을 연다. 창이 열린 채면 방문 기록도 되돌아간다. 확인 창에도 `backDismiss`를 켜면 다음 뒤로 가기는 확인 창만 닫는다.
- `Dialog`와 `AlertDialog`의 `backDismiss`는 처음 렌더할 때 정한다. 중간에 바꾸면 창이 다시 만들어진다.
- `Popover`의 `backDismiss`는 열린 채 바꿔도 된다. 휴대폰에서만 켜려면 `backDismiss={mobile}`처럼 true나 false를 늘 준다. 뺐다가 주면 풍선이 다시 만들어진다.
- 창이 열린 동안 바뀐 주소(`router.replace`)는 닫은 뒤에도 유지된다. 창을 닫으면서 `router.push`나 새 문서로 이동해도 된다. 옮긴 화면이 바로 `router.replace`해도 순서대로 반영된다.
- 창을 닫는 이동은 라우터에 전달하지 않으므로 지도 위치와 스크롤이 그대로다. 앱의 `popstate` 처리기에도 오지 않는다. 루트가 없거나 늦은 Chromium은 위의 차이를 따른다.
- 한계: `navigation`의 `navigate` 이벤트에서 뒤로 가기를 막는 화면(저장하지 않은 내용 확인 등)과 부딪친다. 창을 닫거나 기록을 정리하는 이동에도 이탈 확인이 뜨고, 그 이동을 막으면 기록이 어긋난다. 이런 앱은 아래처럼 창의 기록 안에서 뒤로 가는 이동을 제외한 뒤 켠다. 닫기를 거절했을 때는 한 칸 앞으로 되돌아가므로 그 이동도 제외되는지 앱에서 시험한다.

  ```ts
  const steps = navigation.currentEntry.index - event.destination.index;
  if (steps > 0 && steps <= (history.state?.ktBack?.above ?? 0)) return; // 창을 닫는 이동
  ```
- Chrome의 뒤로 가기 버튼은 사용자 조작 없이 더한 기록을 건너뛴다. 그래서 뒤로 가기 뒤에 새로 열린 창(확인 창 등)은 다음 클릭이나 키 입력 때 기록을 더한다. 그 전의 뒤로 가기도 그 창 하나만 닫는다.
- 한계: 다음 경우에는 Chrome에서 뒤로 가기가 창을 닫지 않고 페이지를 떠날 수 있다. 잃으면 안 되는 입력은 이 기능에만 맡기지 말고 임시 저장하거나 `beforeunload`로 한 번 더 묻는다. `beforeunload`는 앱 안의 화면 이동에서는 불리지 않으므로 임시 저장을 권한다.
  - `?place=` 같은 주소로 들어와 상세가 바로 열렸고 아직 한 번도 누르지 않았을 때
  - 닫기를 거절해 기록을 되돌리는 이동이 끝나기 전에 뒤로 가기를 또 눌렀을 때. 보통 수십 ms이고 느린 기기에서는 더 길다.
- 한계: Firefox와 Safari는 창을 닫은 뒤 기록을 정리하는 동안 온 뒤로 가기를 합쳐 한 번이 헛돌 수 있다. 느린 기기에서는 이 시간이 100ms를 넘는다. Safari 계열은 창을 닫으면서 `tel:` 링크를 열면 다음 뒤로 가기 한 번이 같은 페이지를 새로 읽을 수 있다(Linux WebKit에서 확인). 전화 버튼은 창을 닫지 않게 두는 편이 낫다. 창을 연 채 새로 고치거나 새 문서에 갔다가 돌아온 뒤, 스크립트가 준비되기 전에 누른 뒤로 가기 한 번은 화면이 바뀌지 않을 수 있다. React Native는 대상이 아니다.

## 지도 상세 틀

`DetailSheet`는 지도를 막지 않는 상세 패널의 동작만 맡는다. 64rem 미만에서는 아래에서 요약 높이로 열리고, 그 이상에서는 지도 왼쪽에 위아래로 붙는다. 색, 여백, 그림자와 등장 효과는 앱이 `className`으로 정한다.

```tsx
import "@kor-travel/ui/detail-sheet.css"; // 전역 CSS에서 Tailwind 다음에 불러온다.
import { DetailSheet, DetailSheetBody, DetailSheetClose, DetailSheetHandle, DetailSheetHeader, DetailSheetTitle } from "@kor-travel/ui/detail-sheet";

<div className="relative">{/* 지도 영역 */}
  <DetailSheet open={place != null} contentKey={place?.id} onClose={() => setPlace(null)}>
    <DetailSheetHandle />
    <DetailSheetHeader><DetailSheetTitle>{place?.name}</DetailSheetTitle><DetailSheetClose /></DetailSheetHeader>
    <DetailSheetBody>…</DetailSheetBody>
  </DetailSheet>
</div>
```

- 뒤로 가기, Escape, 아래로 끌기는 전체 높이를 요약 높이로, 요약 높이를 닫힘으로 한 단계씩 바꾼다. 넓은 화면에서는 뒤로 가기와 Escape가 바로 닫는다. 닫기 버튼은 어느 높이에서나 닫는다.
- 다른 장소를 고르면 `contentKey`만 바꾼다. 패널을 다시 열지 않고 본문을 맨 위로 올린 뒤 초점을 패널로 옮긴다.
- 지도 왼쪽에 앱의 패널이 떠 있으면 지도 영역이나 `DetailSheet`의 `style`에 `--kt-detail-left`를 준다. 접고 펼 때 값만 바꾸면 상세는 그대로 있고 스크롤과 초점도 유지된다. 상세가 차지하는 폭은 `ref`로 잰다.

  ```tsx
  const [width, setWidth] = useState(0);
  const measure = useCallback((node: HTMLElement | null) => {
    if (!node) return;
    const watch = new ResizeObserver(() => setWidth(node.offsetWidth));
    watch.observe(node);
    return () => { watch.disconnect(); setWidth(0); }; // 닫힘
  }, []);
  // 넓은 화면의 지도 왼쪽 여백 = 앱 패널의 폭 + width
  <DetailSheet ref={measure} style={{ "--kt-detail-left": `${panelWidth}px` } as CSSProperties} …>
  ```
- 상세 안의 한 위치(예: 날씨)로 스크롤했다가 요약 위치로 돌아오는 것도 한 단계로 받는다. `DetailSheet` 안의 컴포넌트에서 `useBackDismiss({ open: atWeather, onDismiss: toSummary })`를 부르면 뒤로 가기와 Escape가 상세보다 먼저 이 단계를 닫는다. X도 같게 하려면 `DetailSheetClose`의 `onClick`에서 `event.preventDefault()` 뒤 `toSummary()`를 부른다. 스크롤과 초점 이동은 앱이 한다. 스크롤 상자는 `DetailSheetBody`의 `ref`로 얻는다.
- 상세 안의 다른 화면(날씨 등)은 패널 안에서 내용을 바꾸고 `useBackDismiss`로 뒤로 가기를 받는다. 날씨 버튼으로 전체 높이를 열려면 `expanded`와 `onExpandedChange`를 쓴다.
- 공개 화면처럼 처음 온 사람이 많으면 `<DetailSheetClose labeled />`로 X 옆에 "닫기"를 적는다. `MapDetailOverlay`는 `labeledClose`이고 모양이 같다.
- 닫으면 연 요소로 초점이 돌아간다. 마커처럼 초점을 받지 않는 곳이나 주소로 바로 열면 `finalFocus`로 지정한다. ref나 함수를 받고, 함수는 닫은 뒤에 부른다. Safari는 마우스로 누른 버튼에 초점을 주지 않는다.
- 크기와 위치는 CSS 변수로 바꾼다: `--kt-detail-peek`(45dvh), `--kt-detail-full`, `--kt-detail-width`(360px), `--kt-detail-left`(0px), `--kt-detail-z`. 전환 폭은 `dockedQuery`로 바꾼다.
- 고른 장소를 가려지지 않은 영역의 가운데로 옮기는 일은 지도를 가진 앱이 한다.

### 시트를 손가락으로 밀기

`useSheetSwipe`는 아래에서 올라온 시트의 손짓만 맡는다. 위로 밀면 펼치고 이어서 내용을 스크롤하며, 아래로 밀면 펼친 상태에서도 한 번에 닫는다. 내용 위에서 시작한 손짓은 내용이 맨 위일 때만 닫는다. 앱이 만든 시트와 `DetailSheet`에 모두 쓴다.

```tsx
import { useDetailSheetSwipe } from "@kor-travel/ui/sheet-swipe";

const swipe = useDetailSheetSwipe({
  contentKey: place.id, enabled: mobile, expanded, onClose, onExpandedChange: setExpanded,
  fullHeight: sheet => parseFloat(getComputedStyle(sheet).maxHeight),
});
<DetailSheet {...swipe} open={open}>…</DetailSheet>
```

- 같은 시트에 다른 상세를 열 수 있으면 두 훅 모두 `contentKey`에 대상의 ID를 준다. 키가 바뀌면 이전 손짓과 예약한 닫기·펼치기를 취소한다. `useDetailSheetSwipe`는 이 키를 `DetailSheet`에도 전달한다.
- `useDetailSheetSwipe`는 `DetailSheetBody`를 찾아 밀기를 연결한다. 손잡이와 머리글의 포인터 이벤트가 같은 손짓을 다시 처리하지 않도록 두 콜백을 감싼다. 앱이 전체 높이와 닫을 대상을 정한다.
- 직접 만든 시트는 `useSheetSwipe`에 `sheet`, `scrollSelector`, `enabled`, `onClose`를 준다. 펼치는 단계가 있으면 `expanded`, `fullHeight`, `onExpand`도 함께 준다. `fullHeight`는 앱의 CSS가 정한 전체 높이와 같아야 놓았을 때 높이가 튀지 않는다.
- `swiping.current`는 손을 떼면 풀린다. 미는 도중 내용이 바뀌어 처음 닿은 줄이 사라지거나, 화면을 돌려 `enabled`가 꺼져도 같다.
- 같은 일을 하는 단추(펼치기·줄이기, 닫기)를 반드시 둔다. 훅은 키보드와 화면 읽기 프로그램을 대신하지 않는다.
- 스크롤 상자에 `overscroll-behavior: contain`을 준다. 내용이 스크롤된 채 아래로 밀 때는 브라우저가 스크롤하므로, 없으면 뒤 페이지가 이어서 움직인다. `DetailSheetBody`에는 이미 있다.
- 스크롤 상자 안에 붙은 머리글처럼 내용이 스크롤돼 있어도 밀려야 하는 곳에는 `data-sheet-grab`을 준다.
- 줄을 끄는 손잡이는 `ignore` 선택자로 뺀다. 가로로 미는 줄, 입력 중인 칸, 시트 안에서 작은 창이 열린 때는 훅이 스스로 비킨다.
- 시트의 모양과 높이, 뒤로 가기(`useBackDismiss`)는 앱이나 `DetailSheet`가 맡는다. 움직임 줄이기 설정에서는 놓자마자 바뀐다.
- 시험은 Chromium의 실제 터치 입력과 WebKit에 만들어 보낸 터치 이벤트로 한다. 아이폰의 스크롤은 시험하지 못하므로 [채택 문서의 실기기 확인](../../docs/architecture/consumers.md#ui-1130에서-더할-것)을 따른다.

## 공개 지도 화면의 틀

`map-shell`은 화면을 가득 채운 지도 위에 검색, 칩, 목록 시트, 상세를 놓는 배치다. 휴대폰에서는 목록이 아래 시트이고, 넓은 화면과 눕힌 휴대폰에서는 왼쪽 패널 하나에 모인다. 자료 조회, 문구, 색, 지도 라이브러리의 표식은 앱이 맡는다.

```tsx
import "@kor-travel/ui/detail-sheet.css";
import "@kor-travel/ui/map-shell.css"; // detail-sheet.css 다음에 불러온다.

const wide = useMediaQuery(MAP_SHELL_WIDE); // @kor-travel/ui/use-media-query
const { sheet, cover, onFrameChange } = useMapSheet({ wide, listed, detailOpen });
<MapShell sheet={sheet} detailOpen={detailOpen} panel={<>
  <MapShellTop title="예시 지도">
    <MapShellSearch label="장소 찾기" placeholder="장소 이름" value={query} resetKey={key} onCommit={setQuery} onClear={clear} />
    <MapShellChips label="종류"><MapShellChip pressed={on} mark={<MapDot color="var(--kind)" />} onClick={toggle}>종류</MapShellChip></MapShellChips>
  </MapShellTop>
  <MapShellBody>
    <MapListSheet label="이 화면의 장소" head={…} foot={…} hidden={detailOpen || searching} {...{ expanded, onExpandedChange, onFrameChange }}><MapRows>…</MapRows></MapListSheet>
    <MapSearchResults open={searching} label="검색 결과" status="3곳" hidden={detailOpen}>…</MapSearchResults>
    <DetailSheet className="kt-map-shell-detail" dockedQuery={MAP_SHELL_WIDE} …>…</DetailSheet>
  </MapShellBody>
</>}>
  <div className="kt-map-shell-map">{/* 지도 */}<button className="kt-map-shell-locate" aria-label="내 위치로">…</button></div>
</MapShell>
```

- 지도에서 가려진 아래쪽은 `cover`만큼이다. 지도를 옮길 때의 여백과 서버에 묻는 범위에 같이 써야 목록의 수와 보이는 표식의 수가 맞는다.
- `kt-map-shell-detail`은 `DetailSheet`의 머리글, 제목, 본문의 여백까지 정한다. 손잡이를 막대로 보이려면 `<DetailSheetHandle><span /></DetailSheetHandle>`로 쓴다. 상세 안에는 `kt-map-tag`(종류), `kt-map-actions`(단추 줄), `MapFacts`, `kt-map-section`(작은 제목), `kt-map-state`(기다림과 오류)를 쓴다.
- `MapSearchResults`는 늘 그려 두고 `open`만 바꾼다. 그래야 첫 안내도 화면 읽기 프로그램이 읽는다. 휴대폰에서 결과가 화면을 덮는 동안에는 지도에 초점이 가지 않는다.
- 폭 600px 미만이고 높이 320px 이하인 화면에서는 `--kt-detail-full`이 `100dvh`다. `useSheetSwipe`의 `fullHeight`는 숫자를 따로 적지 말고 `() => parseFloat(getComputedStyle(sheet).maxHeight)`처럼 시트에서 읽는다.
- 뒤로 가기는 앱이 `useBackDismiss`로 펼친 목록, 검색, 상세의 순서로 잇는다.
- 색은 `--kt-*`를 따른다. 종류, 묶음, 고른 표식의 색은 `map-shell.css` 머리에 적은 변수로 바꾼다. 다른 화면에 번지지 않게 그 화면의 뿌리에만 적는다.
- `MapMark`는 표식의 모양이다. 앱의 지도 표식 안에 넣고, 이름과 누르기는 바깥 표식이 갖는다. 내용이 길면 알약 모양으로 늘어나고 `--kt-map-mark-pad`로 좌우를 띄운다. 색만으로 뜻을 나누지 않는다.

## 화면이 준비되기 전에 적은 글자

서버가 그린 칸은 스크립트가 오기 전에도 적고 고를 수 있다. 값을 상태로 들고 있으면(`value`나 `checked`와 `onChange`) React가 붙은 뒤 처음 값으로 되돌린다. 공용 `Input`, `Textarea`, `NativeSelect`는 붙는 순간 칸의 값을 읽어 `onChange`를 한 번 부르므로 그대로 남는다.

- 앱이 직접 그린 `<input>`과 `<select>`에는 `@kor-travel/ui/typed-before-ready`의 훅을 붙인다: `useTypedBeforeReady(ref, value, onChange)`. `useImeSearch`를 쓰는 칸은 그 훅의 `inputProps.value`와 `inputProps.onChange`를 넘긴다.
- 비밀번호 칸은 값을 상태로 옮기지 않는다. 비밀번호는 `value` 없이 두고 제출할 때 폼에서 읽는다. 폼은 `method="post"`로 두어 스크립트 없이 제출돼도 주소에 붙지 않게 한다.
- 새로고침이나 뒤로 가기로 브라우저가 되살린 글자도 `onChange`로 온다. 주소의 검색어와 다르면 되살린 글자가 이긴다.
- 이때 `onChange`는 부모의 효과보다 먼저 불리고, `<form onChange>`처럼 바깥에 둔 처리기는 불리지 않는다. 부모의 효과에서 준비하는 ref에 기대지 않는다.
- 앱이 직접 그린 체크박스와 라디오는 값 자리에 `checked`를 준다: `useTypedBeforeReady(ref, checked, onChange)`.
- 처음부터 글이 든 `<textarea>`를 직접 그리면 `const draft = useDraftBeforeReady(ref)`를 먼저 부르고 `<textarea {...draft}>`로 펼친다.
- 여러 칸을 먼저 바꿨으면 `onChange`가 칸마다 이어서 불린다. 값을 한 상태에 모아 두면 `setForm(form => ({ ...form, name }))`처럼 앞 상태에서 만든다. `setForm({ ...form, name })`이면 마지막 칸만 남는다.
- 공용 `Checkbox`, `Switch`, `Select`는 단추라서 스크립트가 오기 전에는 바뀌지 않는다. 다시 누르면 된다.

## 지도에 함께 쓰는 작은 함수

- 지도에 따라 표식을 세는 시점이 다르면 `cluster-zoom`의 `isMapMarkerVisible(marker, view)`로 실제 표식과 지도의 `getBoundingClientRect()` 결과를 비교한다. 경계에 닿기만 하거나 크기가 없는 표식은 제외하고, `checkVisibility`가 있으면 투명도와 숨김도 확인한다.
- `cluster-zoom`의 `useClusterZoom(scopeKey, options?)`: 묶음을 눌러 확대한 뒤 보이는 지점과 묶음의 수를 한 번 읽어 준다. `begin(map, { center, zoom })`을 지도를 옮기기 직전에 부른다. `center`는 옮긴 뒤 지도의 가운데다. 시트에 가린 만큼 비켜 옮기면 비킨 값을 준다. 조회를 시작할 때 `token(map)`을 받아 두고, 결과를 화면에 넣은 뒤 `settle(token)`, 실패하면 `cancel(token)`을 부른다. 새로 조회하지 않는 지도는 `begin`에 `{ local: true }`를 준다. `status`를 지도 옆에 그린다. 초점은 앱이 `begin` 전에 `focusClusterCanvas`로 옮긴다.
- `user-position`의 `requestUserPosition({ signal, limitMs })`: 예외 대신 `{ ok: true, position }`이나 `{ ok: false, reason }`을 준다. `cancelled`는 안내하지 않는다. 문구와 국내 판정은 앱이 정한다.
- `map-directions`의 `directionsLinks(place, { appName })`, `mapSearchLinks(query)`, `kakaoPlaceLink(place)`: 주소만 만든다. PC에서는 `naverApp` 대신 `naverWeb`을 쓴다.
- `share-text`의 `shareText(data, copy?)`와 `copyText(text)`: `shared`, `copied`, `cancelled`, `unsupported`, `failed` 가운데 하나를 준다. 누른 자리에서 바로 부른다.
- `use-media-query`의 `useMediaQuery(query)`: 서버와 첫 화면에서는 false다.

## 예시·검증

`DagsterOperations`는 weather에서 추출한 운영 표시 컴포넌트다. `snapshot`, `onRefresh`,
`runUrl`, `scheduleUrl`을 주입하고 `jobLabel`·`locationUrl`·`loading`·`error`를 선택한다.
`@kor-travel/ui/dagster.css`와 tokens를 로드한다. `dagster-model` subpath는 React 없이
snapshot 타입·시간/주기/상태 표시 함수를 제공한다. 조회·인증·취소/재실행은 소비자 소유다.
실행 상한이 있는 run에는 `maxRuntimeSeconds`를 전달하여 긴 batch의 오탐을 방지한다.
기본 표시 시간대는 Asia/Seoul이다. URL callback은 앱이 검증한 내부 Dagster 링크만 반환한다.

[예시 안내](examples/README.md)의 여섯 프로젝트 데이터는 리모트 `main`의 고정 커밋에서 확인했다. 실제 앱 데이터·인증 서버는 연결하지 않는다. 최신 안정 기준과 실행 한계는 T-215 evidence를 따른다.

```bash
npm run build -w packages/ui
npm run check -w packages/ui
npm test -w packages/ui
npm pack -w packages/ui
```

`LoginForm`은 자체 `h2`를 제공하므로 앱의 페이지 `h1` 아래 배치한다. 메뉴 그룹·항목 ID는 각 배열에서 유일해야 하며 링크 항목 ID는 전체 메뉴에서 유일해야 한다. 앱이 권한에 맞게 필터링한 그룹을 넘긴다. hash/query 라우팅은 `activeItemId`로 판정하며 `null`은 모든 활성 표시를 끈다.

### 관리자 설정 구역

`@kor-travel/ui/settings`의 `SettingsWorkspace`에 권한을 확인한 구역만 `sections`로 전달한다. 순서는 일반 설정, 연동 설정, 파일 관리, 백업, 보존 정책, 비밀번호·키, 로그인·관리자 감사, MCP 토큰, 연결 검사다. 연결 검사는 `checks`를 쓴다. 앱 고유 내용은 자식 요소로 마지막에 둔다.

허용한 구역이 둘 이상이면 이동 버튼이 나타난다. 버튼은 같은 화면의 구역으로 초점을 옮기고 주소와 입력값을 유지한다. 한 구역만 표시하는 별도 경로에는 추가 탐색을 만들지 않는다. 화면이 없는 구역은 호출자가 제외한다. 내부에서 빈 화면을 반환할 수 있는 컴포넌트는 전달 전에 표시 여부를 결정한다. 세션 변경과 저장 권한 검사는 기존 경계에서 수행한다.

비밀번호 변경 API의 응답(`version`, `state`)과 점검 방법은 [공개 계약](../../docs/standards/ui-contract.md)을 따른다. 1.7.4까지는 미설정 조회가 503이었다. 바뀐 응답과 화면 문구는 [이관 절](../../CHANGELOG.md#174에서-이관)에서 확인한다.

## 지도 Google 로그인과 로그인 유지

웹 Client Component에서 선택값과 요청 상태를 관리한다.

```tsx
import { useState } from "react";
import { GoogleLogin } from "@kor-travel/ui/login";
import { defaultRemember } from "@kor-travel/ui/login-client";

function SignIn({ busy, login }: { busy: boolean; login: (remember: boolean) => void }) {
  const [remember, setRemember] = useState(defaultRemember("google"));
  return <GoogleLogin checked={remember} onChange={setRemember} onLogin={login}
    disabled={busy} label="로그인 유지 (30일)"
    hint={<p>공용 기기에서는 로그인 유지를 해제하세요.</p>} />;
}
```

PinVi 웹은 기존 제공자 버튼을 유지하고 같은 경로의 `RememberMe`에 `checked`, `onChange`, `disabled`, `label`을 전달한다. 필요하면 `ariaLabel`, `describedBy`, `id`, `inputClassName`, `labelClassName`을 지정한다. Google은 기본 선택하고 비밀번호는 `defaultRemember("password")`로 해제한다. PinVi 모바일은 이메일과 Google에 단일 값 `defaultRemember("pinvi-mobile")`을 사용한다. PinVi는 자체 로그인 또는 OAuth 시작 요청에 `rememberPayload(remember)`를 병합한다.

### 지도 클라이언트

`@kor-travel/ui/login-client`는 React와 저장소에 의존하지 않는다. `createWebProof`는 브라우저 Web Crypto를 사용한다.

```ts
import { createMapAuthClient, createWebProof } from "@kor-travel/ui/login-client";

const auth = createMapAuthClient("fuel"); // "ev", "parking", "forest"도 가능
const { verifier, challenge } = await createWebProof();
const url = await auth.start(challenge, remember);
// 앱에서 verifier, 시각, 복귀 경로를 탭별로 저장한 뒤 location.assign(url) 호출
```

웹은 같은 출처의 `/map-auth/{client}/`에만 요청한다. 콜백에서 fragment를 지우고 유효한 탭별 기록을 한 번만 소비한다. 허용한 복귀 경로만 복원한다. `await auth.exchange(code, verifier)`가 성공해도 `await auth.session()`에서 쿠키를 확인한 뒤 지도를 연다. 401은 null이고 잘못된 응답이나 장애는 예외다. `await auth.logout()`은 204와 401을 종료로 처리한다. 탭 간 전파와 페이지 복원 시 재검증은 앱이 담당한다.

Fuel Android는 `createMapAuthClient("fuel-android", { origin, fetch: nativeFetch })`를 사용한다. origin은 신뢰하는 앱 설정의 Fuel API HTTPS 출처만 사용한다. Expo에서 PKCE를 만들고 `start` 후 기존 브라우저 콜백을 검증한다. `exchange`가 반환한 `remember_me`와 선택이 다르면 발급된 토큰으로 로그아웃한다. 일치하고 선택한 경우에만 SecureStore에 보관한다. `session(token)`과 `logout(token)`은 Bearer를 사용한다. 복귀 시 재검증과 삭제 실패 시 잠금은 앱이 담당한다.

#### Android 네이티브 Google 로그인

Expo 앱이 이 패키지를 직접 의존성에 넣으면 Android 빌드에서
`expo-module.config.json`의 KTGoogleSignIn 모듈을 자동으로 연결한다.
웹 OAuth 클라이언트 ID와 1회용 nonce는 로그인할 때 서버에서 받는다.
`signInAndroidGoogle({clientId, nonce, bridge})`의 반환값은 즉시 서버에 전달하며
저장하거나 기록하지 않는다. 로그아웃 시에는 `bridge?.clear()`로 기기의
Credential Manager 상태를 비운다. 사용자가 취소한 경우 다시 로그인 화면을 열지 않는다.
