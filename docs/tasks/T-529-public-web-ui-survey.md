# T-529 공개 웹 화면 부품의 공용화 조사

- 상태: IN_PROGRESS
- 우선순위: P3
- Gate: 문서 검증, 소유자 확인
- 선행: 없음

## 목표

fuel, ev, forest, PinVi의 공개 화면을 읽고 공용 패키지로 옮길 것과 앱에 둘 것을 나눈다. 이 문서는 조사와 설계만 다룬다. 구현은 #341과 앱별 채택 PR에서 한다.

코드를 읽고 확인했다. 3번(뒤로 가기), 9번(PinVi의 색), 11번(시트 밀기)은 화면을 띄워 확인했다. 나머지의 "화면이 그대로다"라는 말은 코드로 판단한 것이라 구현 PR에서 전후 화면을 비교해야 한다.

## 결론

- 지도 상태 안내, 배경 지도 장애 안내, 표식 건너뛰기, 상세 시트, 뒤로 가기, 조합 입력 검색은 이미 공용이다. 새로 만들 큰 부품은 ev와 forest가 함께 쓸 지도와 시트의 틀 하나다(8번).
- 남은 겹침은 대부분 작은 훅과 함수다. 모양은 앱에 두고 동작만 공용으로 옮긴다.
- fuel과 PinVi의 주유소 상세가 가장 많이 겹친다. 하지만 유가 전용 코드라 common에는 넣지 않는다.
- 이미 공용인데 쓰지 않는 것이 있다. 가장 큰 차이는 fuel과 ev의 상세가 휴대폰의 뒤로 가기로 닫히지 않는 것이다.

| 후보 | 겹치는 앱 | 권고 | 우선순위 | 화면 변화 |
|---|---|---|---|---|
| 1. 차트가 화면의 색을 읽는 코드 | fuel(두 곳), PinVi | 훅만 공용화 | 1 | 없음 |
| 2. 내 위치 요청과 실패 구분 | fuel, ev, forest | 함수만 공용화 | 1 | 없음(안내 문구는 앱이 고른다) |
| 3. 뒤로 가기로 상세와 풍선 닫기 | fuel, PinVi, ev(8번에서) | 있는 공용 기능을 쓰고 Popover에 옵션 추가 | 2 | 모양은 그대로, **동작이 바뀜** |
| 4. 묶음을 확대한 결과 읽어 주기 | fuel, PinVi, 앞으로 ev와 forest | 지도 이동과 잇는 코드까지 훅으로 공용화 | 3 | 없음(화면 읽기 프로그램만) |
| 5. 길찾기 주소, 공유와 복사의 결과 처리 | fuel, forest, PinVi | 함수만 공용화 | 3 | 없음 |
| 6. 차트의 날짜를 키보드로 고르기 | fuel, PinVi | 훅만 공용화 | 3 | 없음 |
| 7. 화면 폭 조건을 읽는 훅 | forest, PinVi, common 내부 | 있는 것을 공개 | 4 | 없음 |
| 8. ev 공개 화면을 forest와 같게 | ev, forest | 시안을 승인함(2026-12-25). 함께 쓸 틀은 #341에 넣고 화면은 transport PR에서 만든다 | 2 | **바뀜**(시안 승인) |
| 9. PinVi 공개 화면의 공용 색 연결 | PinVi, forest, fuel | 잇기 | 4 | 지도 안내 화면 세 곳의 색이 **바뀜**(승인) |
| 10. 가로로 미는 칩 줄의 끝 표시 | PinVi, 앞으로 forest | 보류 | - | - |
| 11. 시트를 손가락으로 미는 동작 | PinVi, 앞으로 forest·fuel·ev | 공용 훅은 다음 버전에 넣음([#341](https://github.com/digitie/kor-travel-common/pull/341), 2026-12-25 결정). fuel과 forest의 상세에 붙이기로 함 | 1 | 붙이는 앱은 **동작이 바뀜** |

## 조사 기준

2026-12-24에 읽고, 2026-12-25의 `origin/main`에서 바뀐 곳을 다시 확인했다. fuel, ev, forest의 공개 화면 코드는 그대로다. PinVi는 여행 화면이 바뀌어 11번이 새로 생겼다.

| 저장소 | 커밋 | 공개 화면의 자리 |
|---|---|---|
| transport | `29ef9582` | `packages/kor-travel-transport-admin/frontend`의 `app/public/ev`, `app/public/fuel`, `components/public-*` |
| forest | `cb22fc8` | `packages/kor-travel-forest-web` |
| pinvi | `efc0db18` | `apps/web`(관리 화면 제외) |
| common | `84829748` | `packages/ui/src`, `packages/tokens`, `packages/toast` |

fuel과 ev는 관리 화면과 같은 이미지다. 실행 방식에 따라 `proxy.ts`가 공개 경로만 열고 `app/layout.tsx`가 관리 화면의 틀을 뺀다. 그래서 fuel과 ev는 PR 하나로 함께 바뀌고, 같은 부품을 쓰는 관리 화면도 함께 시험해야 한다.

아래의 경로는 위 자리에서 시작한다. 줄 수는 파일 전체이고 "약"은 눈으로 센 값이다.

## 후보별 근거

### 1. 차트가 화면의 색을 읽는 코드

- fuel: `components/fuel-price-chart.tsx`(124줄)와 `components/fuel-distribution-chart.tsx`(49줄)에 각각 약 15줄
- PinVi: `components/map/FuelPriceChart.tsx`(229줄)에 약 25줄. 파일 머리에 fuel에서 가져왔다고 적혀 있다.

셋 다 CSS 변수를 읽어 차트가 아는 색으로 바꾸고, 화면의 `class`, `data-theme`, `style`이 바뀌면 다시 읽는다. 값이 같으면 다시 그리지 않는 것도 같다. 가격 차트는 `body`도 보고 분포 차트는 운영체제의 어두운 화면 설정도 본다. 이유가 적혀 있지 않아 우연한 차이로 본다.

common의 `chart-runtime`에 변수 이름 목록을 받아 색을 돌려주는 훅을 둔다. 유종이나 가격 이름은 넣지 않는다. 앱에서 약 55줄이 줄고 common에 약 25줄이 생긴다. 설정은 변수 이름 목록 하나다.

### 2. 내 위치 요청과 실패 구분

| 앱 | 자리 | 하는 일 |
|---|---|---|
| fuel | `lib/locate-user.ts`(53줄), `components/public-fuel-map.tsx`의 약 60줄 | 빠른 위치를 먼저, 실패하면 정밀 위치를 요청한다. 실패를 여섯 가지로 나누고 이후 위치를 따라간다. |
| ev | `components/public-ev-map.tsx`의 `Locate` 약 60줄 | fuel의 요청 함수를 쓴다. 지도를 옮기면 취소한다. 실패 안내는 한 가지다. |
| forest | `components/forest-app.tsx`의 `useMyLocation` 약 12줄 | 한 번만 요청한다. 실패 안내는 한 가지다. |
| PinVi | `MyLocationControl.tsx`(143줄), `lib/useLocationFollow.ts`, `lib/locationAdapter.ts`(69줄) | 위치 동의를 받고 지도가 위치를 따라간다. 요청 틀은 모바일 앱과 함께 쓴다. |

fuel의 `requestUserPosition`과 실패 종류를 common으로 옮긴다. ev의 시간 제한과 취소(약 12줄)도 그 함수에 넣는다. forest는 정밀 위치를 한 번 더 시도하게 되어 실패가 줄지만 안내가 늦게 나올 수 있다. 줄 수는 거의 줄지 않는다. 얻는 것은 세 앱의 실패 처리가 같아지는 것이다.

단추의 자리와 모양, 안내 문구, 지도를 옮기는 방식, 국내 범위 검사는 앱에 둔다. 국내 범위의 북쪽 끝은 fuel이 39.5도, ev가 40도인데 이유가 코드에 없다. transport에서 맞추면 된다.

PinVi는 그대로 둔다. 동의 절차와 따라가기는 일부러 다르게 만든 것이다.

### 3. 뒤로 가기로 상세와 풍선 닫기

forest와 PinVi의 상세는 common `DetailSheet`와 `useBackDismiss`로 뒤로 가기에 닫힌다. transport는 레이아웃에 `BackDismissRoot`만 있고 부르는 곳이 없다. 그래서 다음은 뒤로 가기를 누르면 닫히지 않고 이전 페이지로 간다.

- fuel의 주유소 상세(`components/transport-map.tsx`의 `MapDetailOverlay`), 가격 분포 창과 지역 고르기 창(`components/ui/dialog.tsx`가 `backDismiss`를 켜지 않음)
- ev의 충전소 상세(`components/public-ev.tsx`)
- fuel의 안내 풍선(`components/info-button.tsx`, 29줄)과 유종·필터 풍선(`components/public-fuel-controls.tsx`)

상세는 `useBackDismiss`를, 창은 있는 옵션 `backDismiss`를 쓰면 된다. 앱마다 몇 줄이다. common `Popover`에는 같은 옵션이 없어서 PinVi가 `components/ui/BackPopover.tsx`(23줄)를 따로 만들었다. `Popover`에 `backDismiss`를 더하면 fuel도 쓰고 PinVi의 파일도 줄어든다. PinVi는 모바일에서만 켜므로 켜고 끄는 값이 도중에 바뀌어도 되게 만든다.

모양은 그대로지만 누르는 결과가 바뀐다. 소유자가 맨 위의 하나만 닫기로 정했다. fuel의 상세를 `DetailSheet`로 바꾸는 것은 권하지 않는다. 높이와 자리가 달라져 화면이 바뀐다.

### 4. 묶음을 확대한 결과 읽어 주기

묶음을 눌러 확대한 뒤 보이는 장소 수를 화면 읽기 프로그램에 알리는 `useClusterZoomAnnouncement`가 common `map-marker-skip.tsx`(103줄)에 있다. fuel과 PinVi만 쓰고 ev와 forest에는 이 안내가 없다.

이 훅을 지도에 잇는 코드는 앱이 직접 쓴다. fuel(`components/transport-map.tsx`의 `finishMove`와 그 아래 effect)과 PinVi(`lib/useClusterZoomAnnouncement.ts`, 103줄)가 같은 일을 한다. 이동이 끝난 자리가 요청한 자리인지 같은 오차로 비교하고, 자료가 온 뒤 화면을 두 번 그릴 때까지 기다리고, 지도 안에 보이는 표식을 센다. 표식의 CSS 클래스 이름만 다르다. 이 부분(앱마다 약 40줄)을 common으로 옮기면 ev와 forest도 적은 코드로 안내를 붙일 수 있다.

지도는 필요한 함수만 가진 모양으로 받아 common이 지도 라이브러리를 가져오지 않게 한다. 표식과 묶음을 가리는 방법과 자료가 다 왔는지는 앱이 넘긴다. 이동 도중 취소하는 순서가 까다로워 3단계에 둔다.

### 그 밖에 이미 공용인데 쓰지 않는 것

- forest에는 `app/error.tsx`와 `app/global-error.tsx`가 없어 화면이 멈추면 Next의 기본 화면이 나온다. common의 `app-error-panel`과 `error-recovery`를 쓴다. 새로 생기는 화면이라 시안을 한 번 보인다. 2단계에 넣는다.
- 복사 훅 `useClipboardCopy`(common `copy-button.tsx`)는 공개 화면에서 아무도 쓰지 않는다. 5번에서 함께 다룬다.
- PinVi `apps/web`은 `@kor-travel/toast`를 설치하지만 불러오는 코드가 없다. 다음 채택 PR에서 뺄 수 있는지 확인한다.

### 5. 길찾기 주소, 공유와 복사의 결과 처리

| 앱 | 자리 |
|---|---|
| fuel | `lib/fuel-station-links.ts`(33줄), `components/station-address-actions.tsx`(102줄), `components/public-fuel-station.tsx`(57줄) |
| PinVi | `components/map/FuelStationActions.tsx`(183줄)의 `Directions`와 `send` |
| forest | `lib/format.ts`의 `directionsUrl` 2줄, `components/forest-app.tsx`의 `shareUrl` 약 10줄 |

fuel과 PinVi는 네이버, 카카오, Google, Apple의 길찾기 주소를 같은 방식으로 만든다. 이미 조금씩 어긋났다.

- fuel은 PC에서 네이버 웹 지도를 연다. PinVi의 "네이버지도"는 PC에서도 앱 주소다. 옆에 "웹 지도"가 따로 있다.
- forest만 장소 이름의 쉼표를 지운다. 카카오 주소가 쉼표로 값을 나누기 때문이다.

공용으로 둘 것은 두 가지다.

- 목적지와 앱 이름을 받아 길찾기 주소 목록을 돌려주는 함수
- 공유나 복사를 하고 `shared`, `copied`, `cancelled`, `failed` 가운데 하나를 돌려주는 함수

단추, 문구, 어떤 지도를 보일지, 공유할 내용(주소인지 링크인지)은 앱에 둔다. 앱에서 약 60줄이 줄고 common에 약 50줄이 생긴다. PinVi의 `buildMapLinks`는 장소를 여는 다른 주소이고 모바일 앱과 함께 쓰므로 그대로 둔다.

### 6. 차트의 날짜를 키보드로 고르기

fuel과 PinVi의 유가 차트가 방향키, Home, End로 날짜를 옮기는 코드를 각각 약 15줄 갖고 있다. 둘 다 common의 `nextChartTime`은 쓰지만 `ChartTimeSelector`는 쓰지 않는다. 그 부품은 단추와 도움말이 늘 보이는데, 두 앱은 초점이 갈 때만 단추를 보이기 때문이다.

`ChartTimeSelector`에서 키 처리만 훅으로 나누고 두 앱이 그 훅을 쓴다. Escape로 해제하는지(fuel), 다시 눌러 해제하는지(PinVi)는 지금 있는 옵션으로 고른다. 줄어드는 양이 작으니 1번을 적용한 뒤에 한다.

차트 전체를 공용으로 만들지는 않는다. fuel의 차트는 관리 화면과 통계 화면도 쓰며 최저·최고 범위, 주·월 묶음, 가장 싼 주유소 링크가 있다. PinVi는 30일 한 가지다. 합치면 설정이 대여섯 개 늘고 유가 전용 이름이 common에 들어온다.

### 7. 화면 폭 조건을 읽는 훅

forest `useWide`(약 8줄), PinVi `lib/useMobileWebLayout.ts`(32줄), common `detail-sheet.tsx`의 비공개 `useMedia`(8줄)가 같은 일을 한다. `useMedia`를 공개하면 된다. 조건 값은 앱마다 다르므로 앱에 둔다. 이것만으로 PR을 만들지 말고 다른 단계에 붙인다.

### 8. ev 공개 화면을 forest와 같게

2026-12-25에 소유자가 ev의 공개 화면을 forest와 같게 하기로 정했다. 시안은 색을 두 가지로 보였고 소유자가 (나)를 골랐다. (가)는 forest와 같은 초록, (나)는 지금의 ev 색이다.

| 곳 | 지금 ev | forest와 같게 하면 |
|---|---|---|
| 머리글과 검색 | 검은 띠, 단추를 눌러 찾기 | 지도 위에 뜬 검색 상자, 적는 동안 찾기 |
| 칩 | 없음 | 느린, 빠른, 아주 빠른. 번개 표시가 범례 |
| 휴대폰 배치 | 지도와 목록이 화면을 나눔 | 지도가 화면 가득, 목록은 아래 시트 |
| PC 배치 | 왼쪽 목록 350~444px | 왼쪽 패널 408px |
| 목록 | 40곳씩 넘김 | 화면 안의 곳을 가까운 순서로 |
| 지도 다시 찾기 | "이 지도에서 찾기" | 지도를 옮기면 바로 |
| 상세 | 목록 자리에서 바뀜 | 공용 `DetailSheet`, 뒤로 가기로 닫힘 |
| 표식 | 알약 모양. 색은 대기 여부 | 높이 30px. 색과 번개 수는 충전 속도, 대기 수는 아래 숫자 |
| 묶음 | 검은색 44px | 개수에 따라 30~46px |
| 확대 단추, 축척 | 있음 | 없음 |

지금 ev에 있는 정보(대기와 전체 수, 최대 출력, 운영사, 이용 시간, 충전기별 상태·유형·갱신 시각, 충전소 ID)는 모두 남긴다. 이용 요금은 지금 자료에 없다. 충전 속도도 자료에 없어 출력으로 나눈다. 대기 여부로 거르는 칩은 만들지 않는다.

**서버도 고쳐야 한다.** ev의 조회는 정해진 수만큼 잘라 주고 묶음과 전체 수를 주지 않는다. forest처럼 지도를 옮길 때마다 찾으려면 범위와 확대 단계, 충전 속도를 받아 묶음과 개수를 돌려주는 조회가 transport 백엔드에 필요하다. 화면만 먼저 바꾸면 넓은 지도에서 일부만 보인다. 그때는 "이 지도에서 찾기"와 쪽 넘기기를 남겨야 한다.

공용으로 올릴 것은 forest의 다음 부분이다. 지금 forest의 `app/globals.css`(약 230줄)와 `components/forest-app.tsx`에 있다.

- 지도, 아래 시트, 옆 패널의 배치와 목록 시트의 손잡이, 높이 계산
- 떠 있는 검색 상자와 칩 줄의 모양
- 목록 한 줄(색 점, 이름, 거리, 설명)과 상세의 정보 표
- 개수에 따라 커지는 묶음과 종류별 색의 표식 모양

색과 문구, 자료 조회, 표식을 지도에 붙이는 코드는 앱에 둔다. forest의 화면은 그대로여야 한다. 색은 `--kt-*`와 부품의 변수로만 정해 앱마다 자기 색을 쓴다.

다른 후보와의 관계는 이렇다. ev는 2번, 4번, 5번, 7번을 이 화면에 함께 붙인다. 3번의 ev 상세와 11번의 ev 상세는 `DetailSheet`를 쓰면서 함께 풀리므로 지금 화면에 먼저 붙이지 않는다.

fuel에 미치는 영향도 확인했다.

- fuel과 ev가 함께 쓰는 것은 `components/map-overlays.tsx`, `lib/locate-user.ts`, `lib/vworld-presentation.ts`, `lib/fuel-station-links.ts`, `app/transport-palette.css`다. ev만 바꿀 때 이 파일의 모양과 색은 고치지 않는다. ev의 색은 ev 화면 안에서만 덮는다. 그러면 fuel의 화면은 그대로다.
- `components/ev-station.tsx`는 관리 화면도 쓴다. 공개 상세는 새로 만들고 이 파일은 관리 화면용으로 남긴다.
- 이미지가 하나라 fuel과 관리 화면도 새 이미지를 받는다. 두 화면의 전후 비교를 시험에 넣는다.
- 바꾸고 나면 fuel만 다른 모양으로 남는다. fuel은 이번 결정에 없다.

### 9. PinVi 공개 화면의 공용 색 연결

| 앱 | 색을 정하는 방식 |
|---|---|
| forest | `app/forest-palette.css`(38줄)에서 공용 이름 `--kt-*`를 덮는다. |
| fuel, ev | `app/transport-palette.css`(75줄)의 자체 이름을 쓴다. |
| PinVi | 공개 화면은 `@pinvi/design-tokens`를 쓰고, `--kt-*`는 관리 화면에서만 이어 놓았다. |

브랜드 색은 앱별이고 그대로 둔다. 다만 PinVi 공개 화면에 공용 부품을 그대로 놓으면 common의 기본색이 나올 수 있다. 지금은 필요한 곳마다 색을 덮어 쓴다. 공개 화면에서 `--kt-*`를 PinVi 색에 한 번 이으면 덮어 쓰는 코드가 줄지만, 지금 기본색으로 보이는 곳이 바뀔 수 있다.

예시 자료로 화면을 띄워 색을 잇기 전후를 비교했다. 달라진 곳은 지도의 안내 화면 세 곳이다.

- 바탕지도가 끊겼을 때: "바탕지도 다시 불러오기" 글자가 초록에서 PinVi 빨강으로
- 지도를 불러오는 동안: 바탕이 초록빛 회색에서 회색으로, 도는 표시가 빨강으로
- 지도를 열 수 없을 때: 바탕이 회색으로

탐색 지도, 주유소 상세와 창, 묶음은 달라지지 않았다. 로그인해서 쓰는 여행 화면은 비교하지 않았다. 달라지는 쪽이 PinVi 색과 맞으므로 잇는 것을 권한다.

### 10. 가로로 미는 칩 줄의 끝 표시

PinVi `lib/useScrollCue.ts`(84줄)는 칩이 더 있다는 것을 끝에 보여 준다. forest의 칩 줄도 휴대폰에서 옆으로 밀지만 표시가 없다. 지금 쓰는 앱이 하나라 옮기지 않는다. forest가 같은 표시를 넣기로 하면 그때 옮긴다.

### 11. 시트를 손가락으로 미는 동작

PinVi의 새 `lib/useSheetSwipe.ts`(187줄)는 시트가 손가락을 따라 움직이고, 위로 밀면 펼치고 아래로 밀면 닫는다. 여행 목록(`components/trips/TripDetail.tsx`)과 장소 상세(`components/map/DetailPanel.tsx`)가 쓴다. common `DetailSheet`에도 머리글을 끌어 높이를 바꾸는 코드가 있어, PinVi는 미는 동안 공용 쪽을 막아 둔다. 같은 손짓을 두 곳이 다루는 셈이다.

forest의 상세는 공용 끌기를 써서 손잡이를 잡을 때만 손가락을 따라온다. 목록은 `components/forest-app.tsx`의 `Handle`(약 15줄)이고 손을 뗀 뒤에 높이가 바뀐다. PinVi는 내용 위에서 밀어도 된다.

2026-12-25에 소유자가 이 훅을 다음 common 버전에 넣기로 정했다. 구현은 #341에서 한다. fuel과 forest의 상세에는 그 버전을 채택할 때 붙인다.

- forest의 상세: 공용 `DetailSheet`라 PinVi와 같은 방법으로 붙인다.
- fuel의 상세: 전체 높이로 펼치는 단계가 없어 닫기만 쓴다.
- ev의 상세: 지금은 시트가 아니다. forest와 같은 모양으로 바꾼 뒤(8번) forest와 같은 방법으로 붙인다.
- forest 첫 화면의 "이 화면" 목록: 붙이지 않는다. 훅은 아래로 밀면 닫는데 이 목록은 요약 높이로 줄어들기만 한다. "아래로 밀면 줄이기"는 다음 버전에 넣지 않는다. 필요하면 옵션을 더하고 소유자에게 먼저 확인한다. 지금의 `Handle`은 그대로 둔다.

## 앱에 두는 것

| 항목 | 이유 |
|---|---|
| 주유소 상세 묶음(가격 등급, 분포 창, 인증 표시, 상표 로고, 유종 규칙) | fuel과 PinVi가 가장 많이 겹치는 곳이다. PinVi의 `fuel-detail.css`(380줄)도 fuel에서 가져왔다. 하지만 유가 전용이고 상표 이미지가 있으며, PinVi는 규칙을 모바일 앱과 함께 쓴다. 등급 색과 분포 그래프도 앱마다 다르다. |
| 지도 겉틀과 불러오기 | 지도 라이브러리를 직접 다뤄야 한다. common은 지도 라이브러리를 가져오지 않는다. 안내 화면은 이미 공용이다. |
| 확대 단추, 출처 접기 | fuel과 ev는 `components/map-overlays.tsx`를 이미 함께 쓴다. forest와 PinVi는 자리와 모양이 다르다. |
| 현위치 점, 선택한 표식을 위로 올리기 | 지도 라이브러리의 일이다. fuel과 PinVi가 같은 불편을 각각 돌아가고 있으니 라이브러리에서 고치는 편이 낫다. |
| 지도 이동 | 비켜야 할 패널과 움직임이 앱마다 다르다. |
| 필터 칩 | PinVi의 칩은 소유자가 정한 모양이다. forest의 칩은 8번에서 ev와 함께 쓴다. fuel은 풍선 안에서 고른다. |
| 검색 상자 | 조합 입력 처리는 이미 공용이다. ev와 forest의 모양은 8번에서 함께 쓰고 나머지는 앱마다 다르다. |
| 목록 시트와 옆 목록 | ev와 forest의 틀은 8번에서 공용으로 만든다. PinVi는 내용과 틀이 달라 앱에 둔다. 미는 동작은 11번에서 다룬다. |
| 빈·오류·로딩 문구 | 각각 몇 줄이고 문구와 자리가 다르다. |
| 토스트 | forest는 아래쪽 공용 토스트, fuel은 오른쪽 위 알림, ev는 지도 위 한 줄이다. 쓰임이 다르다. |
| 안내 풍선 | fuel의 `InfoButton`과 PinVi의 `InfoPopoverButton`은 이미 공용 `Popover` 위에 있다. 제목, 닫기 단추, 상태 점이 서로 다르다. 뒤로 가기만 3번에서 맞춘다. |
| 날씨, 역·공항, 휴게소, 여행지 축약 화면 | PinVi에만 있고 소유자가 모양을 정했다. |
| 코스 높낮이 그래프 | forest에만 있다. |
| 출처와 수집 시각 | 자료마다 적어야 할 말이 다르다. |
| 어두운 화면 | 네 앱의 공개 화면에 어두운 색이 정해져 있지 않다. 지금 맞출 것이 없다. |
| 누르는 범위를 44px로 넓히는 CSS | 한두 줄이고 단추마다 크기가 달라 공용 클래스로 만들면 설정이 더 길다. |

공항 주차 화면(transport의 `frontend/`)은 이번 요청에 없어 보지 않았다.

## 고정 결정

- 브랜드 색은 앱별이다. PinVi 모바일 앱은 범위 밖이다.
- 소유자가 시안을 보고 정한 PinVi 화면의 모양은 바꾸지 않는다.
- 공용화해도 지금 화면이 그대로 보이는 것이 원칙이다. 바뀌는 것은 시안을 먼저 보인다.
- 지도 라이브러리와 유가 같은 앱 전용 코드는 common에 넣지 않는다.
- 이미 나온 UI 1.12.1과 Python 1.14.1에는 들어 있지 않다. 그 다음 버전의 일이다.

## 구현 범위

이 PR은 이 문서와 작업 목록 한 줄이 전부다. 1~3단계의 common 구현은 #341에 함께 넣는다. 앱의 적용은 저장소마다 PR 하나로, 그 버전의 다른 채택과 함께 한다.

| 단계 | common | 앱 적용 순서 | 시험 | 되돌리기 |
|---|---|---|---|---|
| 1 | 색 읽기 훅, 위치 요청 함수, `useMedia` 공개 | transport(fuel) → forest → PinVi(색 읽기만) | 훅의 단위 시험. 위치 허용, 거부, 시간 초과, 취소를 흉내 낸 시험. 차트의 전후 화면 비교 | 앱의 옛 코드로 되돌린다. common의 새 함수는 남아도 영향이 없다. |
| 2 | `Popover`의 `backDismiss` | transport(fuel) → PinVi(`BackPopover` 줄이기) → forest(오류 화면) | 휴대폰 폭에서 상세, 창, 풍선을 겹쳐 열고 뒤로 가기로 하나씩 닫기. 실제 휴대폰 확인 | 옵션을 끈다. |
| 3 | 길찾기 주소 함수, 공유·복사 함수, 차트 키 처리 훅, 확대 안내를 지도에 잇는 훅 | transport → PinVi → forest | 주소를 글자 단위로 비교. 공유 지원, 취소, 미지원, 복사 거부. 키보드 조작. 확대 도중 다시 움직였을 때 안내하지 않기 | 앱의 옛 함수로 되돌린다. |
| 4 | 없음(PinVi 색 연결) | PinVi | 390px와 1440px의 전후 화면 비교 | 앱 PR을 되돌린다. |
| ev | 지도와 시트·옆 패널의 틀(8번). 시안을 승인하면 1단계 다음에 한다. | transport 백엔드(지도 조회) → forest(화면 그대로 옮기기) → ev | forest는 390px와 1440px의 전후가 같은지, ev는 시안과 같은지, fuel과 관리 화면은 그대로인지 비교. 뒤로 가기와 밀기는 실제 휴대폰으로 확인 | ev 화면을 되돌린다. 새 조회와 공용 틀은 남아도 영향이 없다. |

transport를 먼저 하는 까닭은 옮길 코드의 원본이 그곳에 있고 이미 브라우저 시험(`e2e/public-ev.spec.ts`, `e2e/public-fuel-map.spec.ts`)이 있기 때문이다. common으로 옮길 때는 transport의 파일을 원본으로 하고 출처를 적는다.

## 소유자의 결정

2026-12-25에 권고대로 승인했다. 1~7번은 다음 common 버전([#341](https://github.com/digitie/kor-travel-common/pull/341))에 넣고, 앱에 붙이는 일은 그 버전의 채택 PR에서 한다.

| 물음 | 결정 |
|---|---|
| 1. 휴대폰의 뒤로 가기로 닫기 | 닫는다. 맨 위에 떠 있는 상세, 창, 풍선 하나만 닫는다. fuel과 ev에 적용한다. |
| 2. ev 시안 | 틀은 시안대로, 색은 (나) 지금의 ev 색으로 한다. 아래 "ev에 더해 정한 것"을 함께 넣는다. |
| 3. PinVi의 공용 색 연결 | 잇는다. 채택 전에 로그인해서 쓰는 여행 화면도 예시 자료로 전후를 비교한다. 지도 안내 화면 세 곳 말고 달라지는 곳이 있으면 먼저 알린다. |
| 4. 주유소 상세 코드 | fuel과 PinVi가 따로 둔다. |
| 5. 시트 밀기 | fuel과 forest의 상세에 붙인다. forest 첫 화면의 "이 화면" 목록은 그대로 둔다. |

ev에 더해 정한 것:

- 충전 속도는 세 단계다. 느린(40kW 미만), 빠른(40kW 이상 100kW 미만), 아주 빠른(100kW 이상). 색과 함께 번개 수(1, 2, 3개)와 표식의 길이로도 구별한다.
- "대기 N대"를 살린다. 서버가 충전기 상태를 짧은 간격으로 받는 수집을 새로 만든다. 30분 넘게 받지 못하면 대기 수를 숨기고 총 대수만 보인다. "실시간 아님" 대신 상태를 받은 시각을 적는다.
- 유형과 상태는 코드 대신 환경공단 활용가이드의 이름으로 적는다. 모르는 코드는 "알 수 없음"이다.

forest의 오류 화면은 새 화면이라 넣기 전에 시안을 보인다.

## 범위 밖

- 구현, 버전 올리기, 앱 PR
- 관리 화면, PinVi 모바일 앱, 공항 주차 화면
- 지도 라이브러리 수정

## 예상 변경 파일

- 이 PR: `docs/tasks.md`와 이 문서
- 구현 PR: `packages/ui/src`의 `chart-runtime.tsx`, `chart-time-selector.tsx`, `popover.tsx`, `detail-sheet.tsx`, `map-marker-skip.tsx`와 위치 요청, 길찾기·공유의 새 파일

## 수용 기준

- [x] 네 앱의 공개 화면이 어느 경로인지 확인했다.
- [x] 후보마다 자리, 다른 점, 비용, 권고를 적었다.
- [x] 앱에 두는 것과 이유를 적었다.
- [x] 소유자가 1, 3, 4, 5번을 정했다.
- [x] 소유자가 ev 시안(2번)을 승인했다.
- [x] 정한 것을 #341의 구현과 앱별 채택으로 나눴다.

## 검증 명령

```bash
python -B -X utf8 tools/validate_document_links.py
python -B -X utf8 tools/validate_plan.py
git diff --check origin/main
```

## evidence

- 2026-12-24: 코드를 읽었다. 2026-12-25: 바뀐 main을 다시 읽어 기준 커밋을 고쳤다. 문서 검사 도구를 돌렸다.
- 2026-12-25: 3번과 11번은 운영 화면에서 실제로 뒤로 가고 밀어 보았다. 9번은 PinVi를 로컬에서 예시 자료로 띄워 비교했다.
- 2026-12-25: ev와 forest를 390px와 1440px에서 나란히 비교하고 가짜 자료로 시안을 만들었다. 시안 그림은 PR에 넣지 않는다.
- 앱과 common의 빌드와 시험은 NOT_RUN(조사만 했고 코드를 바꾸지 않았다).

## rollback

PR을 되돌린다. 코드와 배포에 영향이 없다.
