# T-529 공개 웹 화면 부품의 공용화 조사

- 상태: IN_PROGRESS
- 우선순위: P3
- Gate: 문서 검증, 소유자 확인
- 선행: 없음

## 목표

fuel, ev, forest, PinVi의 공개 화면을 읽고 공용 패키지로 옮길 것과 앱에 둘 것을 나눈다. 이 문서는 조사와 설계만 다룬다. 구현은 소유자가 정한 뒤 단계별 PR에서 한다.

**모든 내용은 코드를 읽고 확인했다. 화면은 띄워 보지 않았다.** "화면이 그대로다"라는 말도 코드로 판단한 것이라 구현 PR에서 전후 화면을 비교해야 한다.

## 결론

- 지도 상태 안내, 배경 지도 장애 안내, 표식 건너뛰기, 상세 시트, 뒤로 가기, 조합 입력 검색은 이미 공용이다. 큰 부품을 새로 만들 일은 없다.
- 남은 겹침은 대부분 작은 훅과 함수다. 모양은 앱에 두고 동작만 공용으로 옮긴다.
- fuel과 PinVi의 주유소 상세가 가장 많이 겹친다. 하지만 유가 전용 코드라 common에는 넣지 않는다.
- 이미 공용인데 쓰지 않는 것이 있다. 가장 큰 차이는 fuel과 ev의 상세가 휴대폰의 뒤로 가기로 닫히지 않는 것이다.

| 후보 | 겹치는 앱 | 권고 | 우선순위 | 화면 변화 |
|---|---|---|---|---|
| 1. 차트가 화면의 색을 읽는 코드 | fuel(두 곳), PinVi | 훅만 공용화 | 1 | 없음 |
| 2. 내 위치 요청과 실패 구분 | fuel, ev, forest | 함수만 공용화 | 1 | 없음(안내 문구는 앱이 고른다) |
| 3. 뒤로 가기로 상세와 풍선 닫기 | fuel, ev, PinVi | 있는 공용 기능을 쓰고 Popover에 옵션 추가 | 2 | 모양은 그대로, **동작이 바뀜** |
| 4. 묶음을 확대한 결과 읽어 주기 | fuel, PinVi, 앞으로 ev와 forest | 지도 이동과 잇는 코드까지 훅으로 공용화 | 3 | 없음(화면 읽기 프로그램만) |
| 5. 길찾기 주소, 공유와 복사의 결과 처리 | fuel, forest, PinVi | 함수만 공용화 | 3 | 없음 |
| 6. 차트의 날짜를 키보드로 고르기 | fuel, PinVi | 훅만 공용화 | 3 | 없음 |
| 7. 화면 폭 조건을 읽는 훅 | forest, PinVi, common 내부 | 있는 것을 공개 | 4 | 없음 |
| 8. ev의 묶음 표시 | ev, fuel, PinVi | 시안을 보고 정함 | 4 | **바뀜, 시안 필요** |
| 9. PinVi 공개 화면의 공용 색 연결 | PinVi, forest, fuel | 시안을 보고 정함 | 4 | **바뀔 수 있음, 시안 필요** |
| 10. 가로로 미는 칩 줄의 끝 표시 | PinVi, 앞으로 forest | 보류 | - | - |

## 조사 기준

2026-12-24의 `origin/main`을 읽었다.

| 저장소 | 커밋 | 공개 화면의 자리 |
|---|---|---|
| transport | `4d59dfdd` | `packages/kor-travel-transport-admin/frontend`의 `app/public/ev`, `app/public/fuel`, `components/public-*` |
| forest | `190f4c6` | `packages/kor-travel-forest-web` |
| pinvi | `bb9bbbf1` | `apps/web`(관리 화면 제외) |
| common | `92194cff` | `packages/ui/src`, `packages/tokens`, `packages/toast` |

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

모양은 그대로지만 누르는 결과가 바뀌므로 소유자 확인이 필요하다. fuel의 상세를 `DetailSheet`로 바꾸는 것은 권하지 않는다. 높이와 자리가 달라져 화면이 바뀐다.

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

### 8. ev의 묶음 표시

ev는 지도 라이브러리의 `ClusterMarker`(지름 44)를 쓴다. fuel과 PinVi는 common `MapClusterBubble`을 쓴다. 바꾸면 크기, 글자, 색이 달라진다. ev만 고칠 이유가 급하지 않으니 시안을 보고 정한다. forest의 묶음은 개수에 따라 크기가 다르고 서버의 간격 계산과 맞춘 것이라 그대로 둔다.

### 9. PinVi 공개 화면의 공용 색 연결

| 앱 | 색을 정하는 방식 |
|---|---|
| forest | `app/forest-palette.css`(38줄)에서 공용 이름 `--kt-*`를 덮는다. |
| fuel, ev | `app/transport-palette.css`(75줄)의 자체 이름을 쓴다. |
| PinVi | 공개 화면은 `@pinvi/design-tokens`를 쓰고, `--kt-*`는 관리 화면에서만 이어 놓았다. |

브랜드 색은 앱별이고 그대로 둔다. 다만 PinVi 공개 화면에 공용 부품을 그대로 놓으면 common의 기본색이 나올 수 있다. 지금은 필요한 곳마다 색을 덮어 쓴다. 공개 화면에서 `--kt-*`를 PinVi 색에 한 번 이으면 덮어 쓰는 코드가 줄지만, 지금 기본색으로 보이는 곳이 바뀔 수 있다. 급하지 않으니 공용 부품을 더 쓰게 될 때 시안과 함께 한다.

### 10. 가로로 미는 칩 줄의 끝 표시

PinVi `lib/useScrollCue.ts`(84줄)는 칩이 더 있다는 것을 끝에 보여 준다. forest의 칩 줄도 휴대폰에서 옆으로 밀지만 표시가 없다. 지금 쓰는 앱이 하나라 옮기지 않는다. forest가 같은 표시를 넣기로 하면 그때 옮긴다.

## 앱에 두는 것

| 항목 | 이유 |
|---|---|
| 주유소 상세 묶음(가격 등급, 분포 창, 인증 표시, 상표 로고, 유종 규칙) | fuel과 PinVi가 가장 많이 겹치는 곳이다. PinVi의 `fuel-detail.css`(380줄)도 fuel에서 가져왔다. 하지만 유가 전용이고 상표 이미지가 있으며, PinVi는 규칙을 모바일 앱과 함께 쓴다. 등급 색과 분포 그래프도 앱마다 다르다. |
| 지도 겉틀과 불러오기 | 지도 라이브러리를 직접 다뤄야 한다. common은 지도 라이브러리를 가져오지 않는다. 안내 화면은 이미 공용이다. |
| 확대 단추, 출처 접기 | fuel과 ev는 `components/map-overlays.tsx`를 이미 함께 쓴다. forest와 PinVi는 자리와 모양이 다르다. |
| 현위치 점, 선택한 표식을 위로 올리기 | 지도 라이브러리의 일이다. fuel과 PinVi가 같은 불편을 각각 돌아가고 있으니 라이브러리에서 고치는 편이 낫다. |
| 지도 이동 | 비켜야 할 패널과 움직임이 앱마다 다르다. |
| 필터 칩 | PinVi의 칩은 소유자가 정한 모양이다. forest는 단순한 칩이고 fuel은 풍선 안에서 고른다. |
| 검색 상자 | 조합 입력 처리는 이미 공용이다. 남은 것은 앱마다 다른 모양이다. |
| 목록 시트와 옆 목록 | forest는 끌어서 높이를 바꾸고 ev는 화면을 나눈다. 틀이 서로 달라 겹치는 코드가 없다. |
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
- 진행 중인 1.11.1과 1.13.1에는 넣지 않는다. 그 다음 버전의 일이다.

## 구현 범위

이 PR은 이 문서와 작업 목록 한 줄이 전부다. 구현은 아래 순서로 따로 한다. 앱의 적용은 저장소마다 PR 하나로, 그 버전의 다른 채택과 함께 한다.

| 단계 | common | 앱 적용 순서 | 시험 | 되돌리기 |
|---|---|---|---|---|
| 1 | 색 읽기 훅, 위치 요청 함수, `useMedia` 공개 | transport(ev, fuel) → forest → PinVi(색 읽기만) | 훅의 단위 시험. 위치 허용, 거부, 시간 초과, 취소를 흉내 낸 시험. 차트의 전후 화면 비교 | 앱의 옛 코드로 되돌린다. common의 새 함수는 남아도 영향이 없다. |
| 2 | `Popover`의 `backDismiss` | transport → PinVi(`BackPopover` 줄이기) → forest(오류 화면) | 휴대폰 폭에서 상세, 창, 풍선을 겹쳐 열고 뒤로 가기로 하나씩 닫기. 실제 휴대폰 확인 | 옵션을 끈다. |
| 3 | 길찾기 주소 함수, 공유·복사 함수, 차트 키 처리 훅, 확대 안내를 지도에 잇는 훅 | transport → PinVi → forest | 주소를 글자 단위로 비교. 공유 지원, 취소, 미지원, 복사 거부. 키보드 조작. 확대 도중 다시 움직였을 때 안내하지 않기 | 앱의 옛 함수로 되돌린다. |
| 4 | 시안을 본 것만(ev 묶음, PinVi 색 연결) | 해당 앱만 | 390px와 1440px의 전후 화면 비교 | 앱 PR을 되돌린다. |

transport를 먼저 하는 까닭은 옮길 코드의 원본이 그곳에 있고 이미 브라우저 시험(`e2e/public-ev.spec.ts`, `e2e/public-fuel-map.spec.ts`)이 있기 때문이다. common으로 옮길 때는 transport의 파일을 원본으로 하고 출처를 적는다.

## 소유자가 정할 것

1. fuel과 ev의 상세, 창, 풍선을 휴대폰의 뒤로 가기로 닫을까? 권고는 닫는 것이다. forest와 PinVi가 이미 그렇다.
2. ev의 묶음 모양을 fuel과 같은 공용 모양으로 바꿀까? 권고는 지금은 그대로 두는 것이다. 바꾸려면 시안을 먼저 본다.
3. PinVi 공개 화면에서 공용 색 이름을 PinVi 색에 이을까? 권고는 공용 부품을 더 쓰게 될 때까지 미루는 것이다.
4. 주유소 상세 묶음을 fuel과 PinVi가 각자 계속 가질까? 권고는 그대로 두는 것이다. 고칠 때마다 두 번 고치는 일이 부담되면 common이 아니라 transport가 가진 별도 패키지로 나누는 방법이 있다.

forest의 오류 화면은 2단계에서 시안을 보인다. 1단계는 화면과 문구를 바꾸지 않으므로 먼저 정할 것이 없다.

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
- [ ] 소유자가 위 네 가지를 정한다.
- [ ] 정한 것을 단계별 작업으로 나눈다.

## 검증 명령

```bash
python -B -X utf8 tools/validate_document_links.py
python -B -X utf8 tools/validate_plan.py
git diff --check origin/main
```

## evidence

- 2026-12-24: 위 기준 커밋의 코드를 읽었다. 문서 검사 도구를 돌렸다.
- 화면 확인, 앱과 common의 빌드와 시험은 NOT_RUN(조사만 했고 코드를 바꾸지 않았다).

## rollback

PR을 되돌린다. 코드와 배포에 영향이 없다.
