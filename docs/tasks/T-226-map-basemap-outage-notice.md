# T-226 바탕지도 타일 장애 안내와 복구 — 완료 (2026-12-30, PR #384)

- 상태: DONE
- 우선순위: P2
- Gate: 공용 패키지 시험·2인 적대 리뷰·소비자 빌드·브라우저 검증
- 선행: 없음
- 외부 선행: 소비자별 패키지 고정과 운영 검증

## 2026-12-20 통합 후보 #272

지도 SDK의 장애 이벤트와 공용 UI를 연결했다. 재시도·닫기와 복구를 제공하며 폐기한 지도의 응답은 버린다. Weather에서 503 지속, 최초 실패, 범위 이동 및 확대 수준 변경을 포함한 5개 Chromium 회귀 시나리오가 통과했다. 302·500 응답은 SDK 단계의 실험과 구분한다.

[소비자별 조사와 적용 기준](../plan/admin-adoption-272.md)을 따른다. 검증은 루트에서 `npm run build`, `npm run lint`, `npm run doctor` 및 해당 패키지 시험으로 진행한다. 실배포와 계정별 검증 전에는 완료로 옮기지 않는다. 아래 초기 조사와 제안은 구현 전 기록이다.

## 배경 — 2026-12-18~19 VWorld 전면 중단

- VWorld가 2026-12-18 18:00 ~ 12-19 06:00 KST 계획 중단("디지털 트윈국토 5차 성과 적용", <https://www.vworld.kr/notice/serviceNotice.html>)을 했다. 이 동안 모든 VWorld 요청이 — 틀린 키로도 — 그 공지 페이지로 **302**를 돌려줬다.
- Map admin·PinVi·geo·weather·concierge·transport 전부 **안내 없는 흰 지도**를 보였다. 지도 컨테이너는 그려지고, 스타일은 클라이언트에서 만들어지므로 스타일 단계는 성공하며, 바탕지도 타일 요청만 전부 실패했다.
- `vworld-map-web` 1.1.0의 `errorFallback`(maplibre-vworld-react #35)은 `missing-api-key`·`webgl-unsupported`·`map-init-error`·`style-load-failed`·`load-timeout`만 분류한다. 같은 파일의 JSDoc이 "Tile errors … are never classified; observe them with `onError` + `isVWorldTileError`"라고 명시한다. 그래서 common의 `MapStatusOverlay`·`mapStatusFallback`(common #255, `@kor-travel/ui/map-engine`)은 아무것도 보이지 않았다.
- `MapStatusOverlay`의 `loading` 상태 `slowAfterMs`(기본 20초)는 "스타일 뒤 타일이 멈춰 `load`가 오지 않는 경우"를 맡는다고 적혀 있지만, 이번처럼 타일이 **빨리 실패**하면 MapLibre는 `load`를 내므로 이 경로도 잡지 못한다. 첫 로드 뒤 운영 중에 장애가 시작되는 경우는 더더욱 못 잡는다.

## 목표

바탕지도 타일이 계속 실패하면 지도 위에 **막지 않는 안내**(예: "바탕지도 서비스가 일시 중단되었습니다 — 지도 위 정보는 계속 볼 수 있습니다")를 보이고, 다시 시도를 제공하며, 타일이 다시 성공하면 **저절로 사라진다**. 앱의 데이터 레이어(마커·경로·폴리곤)와 상호작용은 그대로 둔다.

## 현재 실물(코드 읽기)

| 위치 | 사실 |
|---|---|
| `vworld-map-web` `VWorldMapView.web.tsx` | `onError?: (event: maplibregl.ErrorEvent) => void` 단일 prop. 없으면 키를 가린 `console.warn`. `map.on('error')`에서 받고, `load` 전 스타일 실패만 `fail()`로 분류 |
| 같은 파일 · 사용자 정의 프로토콜 | `unsupportedTileFallback`일 때 `vworld.ts`가 `window`에 `vworld-tile-error` CustomEvent를 쏘고, 컴포넌트가 이를 가짜 `ErrorEvent`로 바꿔 `onError`에 넘긴다 — **MapLibre `error` 이벤트가 아니다** |
| `vworld-map-core` `redact.ts` `isVWorldTileError` | `sourceId`가 `vworld`로 시작, URL에 `/req/wmts/`, 메시지에 `tile`·`failed to fetch`, 상태 404·408·429·500·502·503·504 중 하나면 참. **넓은 휴리스틱**이라 앱 오버레이 소스의 실패(메시지 `tile`, 404)도 참이 될 수 있다. 302→HTML(이미지 디코드 실패·CORS 실패)은 메시지에 따라 갈린다 |
| common `packages/ui/src/map-engine.tsx` | 엔진을 import하지 않는다(모듈 주석). `MapStatusErrorCode` 5종을 엔진과 같은 값으로 다시 적고, `MapStatusOverlay`는 `loading`·`error` 두 상태뿐이다. `error`는 지도 자리를 **대신하는** 판이다(`role="alert"`, 초점 이동) — 이번 경우엔 맞지 않는다 |

## 배치 결정 — 감지는 어디에 두는가

### 안 A: 엔진(`vworld-map-web`)이 분류한다

엔진이 자신이 만든 바탕지도 소스(id·타일 URL·사용자 정의 프로토콜)의 성공·실패를 세고, 임계를 넘으면 `onBasemapStatus?.({ status: "degraded" | "ok", since, failures })` 같은 콜백(이름은 구현 때 결정)을 부른다. 옵션은 `basemapFailureThreshold`(연속 실패 수)·`basemapFailureWindowMs`(창) 정도.

- 장점: 바탕지도 소스 id·URL 패턴·사용자 정의 프로토콜 경로(`vworld-tile-error`)를 **엔진만 정확히 안다**. 앱 `onError`를 가로채지 않는다(지금 `onError`는 단일 prop이라 래퍼가 쓰면 앱의 기록을 덮는다). 성공 신호(타일 로드)도 엔진이 같은 자리에서 받는다. RN(`vworld-map-rn`)도 같은 규칙을 `vworld-map-core`에서 나눠 쓸 수 있다. 엔진을 쓰는 모든 소비자가 혜택을 받는다.
- 단점: 외부 저장소 릴리스(minor)가 먼저다. common은 엔진 새 버전이 나올 때까지 기다린다. 엔진 공개 API가 늘어난다.

### 안 B: common 래퍼가 MapLibre `error`·`data` 이벤트를 듣는다

common이 `onLoad`로 받은 `map`에 `error`·`sourcedata` 청취자를 붙이고, 바탕지도 소스 id로 걸러 센다.

- 장점: common 릴리스만으로 끝난다. 엔진 API를 늘리지 않는다.
- 단점: (1) 사용자 정의 프로토콜 실패는 MapLibre `error`로 오지 않아 **놓친다**. (2) 바탕지도 소스 id를 common이 하드코딩해야 해 엔진 내부에 결합한다. (3) `map-engine.tsx`의 "엔진을 import하지 않는다" 경계와 부딪히거나, 그 경계를 지키려면 MapLibre 이벤트 모양을 다시 적어야 한다. (4) `isVWorldTileError`의 넓은 휴리스틱을 그대로 쓰면 앱 오버레이 실패에도 배너가 뜬다.

### 권장: 안 A(감지는 엔진) + common은 표시·연결만

- **엔진**: 바탕지도 소스로 한정한 실패/성공 집계와 `basemap` 상태 콜백. `isVWorldTileError`는 그대로 두되, 집계는 휴리스틱이 아닌 **엔진이 만든 소스 id·프로토콜 경로**로 판정한다.
- **common**: `MapStatusOverlay`에 비차단 상태(예: `state: "basemap-unavailable"`) 또는 별도 `MapBasemapNotice` 부품, 그리고 엔진 콜백을 상태로 바꾸는 작은 훅(예: `useBasemapStatus()` → `{ status, onBasemapStatus, retry }`). common은 엔진을 import하지 않는 경계를 지키고, 콜백 인자 모양만 `MapStatusErrorCode`처럼 다시 적는다.
- 엔진 릴리스가 늦어지면 **임시안**으로 안 B를 common에 두지 않는다 — 놓치는 경로가 있고 이중 감지를 나중에 걷어내야 한다. 대신 앱이 기존 `onError` + `isVWorldTileError`로 배너를 켜는 예시를 문서에만 남기는 것은 허용(소유자 판단).

## 감지 규칙 초안(엔진)

- 대상: 엔진이 추가한 VWorld 바탕지도 소스(배경·위성·하이브리드 등)만. 앱이 더한 소스·레이어는 세지 않는다.
- 실패로 세는 것: 네트워크 오류(`Failed to fetch`·CORS), 302 등 리다이렉트 끝의 HTML·비이미지 응답(디코드 실패 포함), 5xx, 408·429. 401·403은 키 문제라 **별도 사유**(`basemap-auth`)로 나눌지 구현 때 결정 — 이번 장애는 틀린 키도 302였으므로 302를 키 오류로 오인하지 않는다. 404는 줌·범위 밖 정상 응답일 수 있어 세지 않는다(또는 낮은 가중치).
- 성공으로 세는 것: 바탕지도 소스 타일 로드 완료(MapLibre `data`/`sourcedata`의 `tile` 이벤트 또는 프로토콜 핸들러 성공).
- 진입: 연속 실패 N회(초안 N=8) **또는** 슬라이딩 창(초안 30초)에서 실패 비율 ≥ 80%이고 표본 ≥ 6. 첫 로드 직후 일시적 실패 몇 개로 뜨지 않게 한다.
- 해제(히스테리시스): 진입보다 엄격하게 — 연속 성공 M회(초안 M=3) 또는 창 안 성공 비율 ≥ 50%. 해제 뒤 최소 유지 시간(초안 10초) 동안 재진입을 막아 깜빡임을 없앤다.
- 다시 시도: 상태가 `degraded`일 때 콜백 인자의 `retry()`가 바탕지도 소스 타일만 다시 요청(소스 reload)한다. 지도를 다시 만들지 않는다. 화면이 보이지 않을 때(`document.hidden`)는 재시도·집계를 멈춘다. 선택으로 지수 백오프 자동 재시도(상한 5분).
- 소음 억제: 같은 상태 전이에 콜백 1회, `console.warn`은 진입·해제 때 1줄씩만(키 가림 유지). 타일마다 기록하지 않는다.

## UX·접근성(common)

- 배너형: 지도 상단(또는 하단) 가장자리 띠. 지도 데이터 레이어·컨트롤을 덮지 않고 `pointer-events`는 배너 자신에만. 지도 초점·키보드 조작을 빼앗지 않는다(오류 판처럼 초점을 옮기지 않는다).
- `role="status"`(`aria-live="polite"`), 진입 때 한 번 알림. 닫기 버튼으로 숨길 수 있고, 숨긴 뒤 같은 장애 동안 다시 뜨지 않는다(해제 후 새 장애면 다시 뜬다).
- 기본 문구(한국어, `copy`로 재정의): 제목 "바탕지도 서비스가 일시 중단되었습니다", 보조 "지도 위 정보는 계속 볼 수 있습니다. 잠시 뒤 저절로 복구됩니다.", 버튼 "바탕지도 다시 불러오기". 원본 URL·키·HTTP 상태는 화면에 쓰지 않는다.
- VWorld 공지 링크는 선택(prop으로 URL을 받을 때만, 새 탭, `rel="noopener noreferrer"`). 기본은 링크 없음.
- 대체 바탕지도(단색 배경·OSM 등)는 **별도 소유자 결정**으로 남긴다 — 라이선스·출처 표기·정책(국내 지도 반출) 검토가 필요하다. 이 task 범위 밖이며, 결정되면 엔진 옵션으로 따로 연다.
- 다크 모드·좁은 화면(모바일 PinVi)에서 배너가 지도 컨트롤과 겹치지 않는지 확인한다.

## 관측성

- 엔진 콜백과 별도로 common 훅에 선택형 `onIssue?.({ kind: "basemap-degraded" | "basemap-recovered", durationMs? })` 기록 훅을 둔다. 앱이 클라이언트 지표·로그로 바탕지도 장애 횟수·지속 시간을 셀 수 있게 한다. 원본 오류·URL은 넘기지 않는다(넘기면 `redactVWorldUrl`로 가린 값만).
- 관리 셸 역할 형식 오류 보고기([T-225](T-225-ui-admin-roles-issue-reporter.md))와 같은 보고 경로에 얹을 수 있는지는 **메모로만** 남긴다 — 이 task에서 연결하지 않는다.

## 테스트

- 엔진 단위: 가짜 소스 이벤트로 연속 실패·비율·히스테리시스·최소 유지·앱 소스 무시·`document.hidden` 정지를 검사.
- common 단위(vitest+RTL): 배너 표시·`role="status"`·닫기 유지·해제 시 사라짐·초점 비이동·문구 재정의·`onIssue` 예외 삼킴.
- e2e(Playwright): 모의 타일 서버(route 가로채기)로 (1) 모든 WMTS 요청 302→HTML, (2) 500, (3) 실패 뒤 성공 복귀를 재현해 배너 진입·자동 해제·다시 시도를 확인. 앱 오버레이 소스만 실패하면 배너가 **뜨지 않음**도 확인. 실제 VWorld에는 의존하지 않는다.

## 도입 순서

1. `maplibre-vworld-react`: 감지·콜백·`retry` 구현, `vworld-map-core`에 규칙 공유, minor 릴리스(`vworld-map-web` 1.2.0 예상).
2. common `@kor-travel/ui`: 배너 상태·훅·문구, minor 릴리스.
3. 앱 채택 — 각 앱은 vendor tgz 두 개(`vworld-map-web`·`@kor-travel/ui`) 갱신 + 지도 래퍼에 훅 연결 한 곳. 조사한 `package.json` 기준:

| 앱 | 지도 사용 위치 | 작업량 |
|---|---|---|
| kor-travel-map | `packages/kor-travel-map-admin/frontend`(`vworld-map-web` 1.1.0, `@kor-travel/ui` 1.6.1 vendor) | S |
| PinVi | `apps/web`, `apps/mobile`(RN은 `vworld-map-rn` — 엔진 RN 쪽 지원 여부에 따라 별도) | S(web) / RN은 후속 |
| kor-travel-geo | `kor-travel-geo-ui`(`vworld-map-web` 1.1.0, `@kor-travel/ui` 1.6.1 vendor) | S |
| kor-travel-weather | `packages/kor-travel-weather-admin/frontend` | S |
| kor-travel-transport | `packages/kor-travel-transport-admin/frontend`, `packages/kor-travel-fuel-mcp-ui`(같은 tgz 공유) | S |
| kor-travel-concierge | `frontend` | S |
| kor-travel-docker-manager | 지도를 그리지 않음(`package.json`에 `vworld-map-web`·`maplibre-gl` 없음) | 해당 없음 |

배포는 각 앱의 다음 정기 배포에 묶는다(긴급 배포 불필요 — 장애 중에도 데이터 레이어는 동작했다).

## 수용 기준(구현 시)

- 모의 302·500 타일 서버 e2e에서 진입 임계 안에 배너가 뜨고, 성공 복귀 뒤 해제 조건에서 사라진다.
- 앱 오버레이 소스 실패만으로는 배너가 뜨지 않는다.
- 배너가 지도 상호작용·초점·데이터 레이어를 막지 않는다(e2e에서 마커 클릭 확인).
- 상태 전이당 콜백·로그 1회.
- 대체 바탕지도는 포함하지 않는다(별도 결정).

## 2026-12-30 검증 범위

Weather에서 302, 500, 503 타일 오류 복구와 오버레이 실패 분리를 시험했다. 전체 소비자와 실제 장애 시험은 남아 있다.

## 2026-12-30 통합 검증

7개 저장소의 웹 지도 8개 표본에서 타일 302·500, 정상 복귀, 오버레이 오류 분리와 키보드·마커 조작을 검증했다. SDK 경계 5건, 브라우저 표본 27건에서 처리 순서를 확인했다. 처음에 실패한 두 곳을 추가로 고쳤다.

- [Transport #491](https://github.com/digitie/kor-travel-transport/pull/491)의 유가 MCP 위젯은 단일 실패에서 안내를 켜지 않고 정상 타일이 복구되면 안내를 지운다. 격리한 Chromium에서 기존 14건과 추가 5건을 통과했다.
- [Geo #747](https://github.com/digitie/kor-travel-geo/pull/747)에서 초기 로드 전과 이동 중의 401·403을 재현하고 실제 타일이 성공하면 같은 소스의 안내만 해제했다. 500 응답 10회에서 개별 경고 10개가 사라지고 복구 전후 상태 전이는 한 쌍만 남았다. 두 리뷰어가 수정 후 다시 확인했다. 단위 시험 584건과 Chromium·Firefox 53건이 통과했다. Chromium 전용 동작은 Firefox에서 한 건 생략했다.

실제 배포와 계정별 운영 검증은 남아 있다. 운영 장애를 일으키는 시험은 하지 않았다.

## 2026-12-30 지도 교체 순서와 버튼 경계 회귀

- `packages/ui/test/map-basemap.test.tsx`에서 이전 안내를 닫은 뒤 이전 지도의 폐기보다 새 장애가 먼저 도착하는 순서를 추가했다. 뒤늦은 이전 지도의 성공·장애·폐기가 새 안내를 지우지 않았다. Enter는 새 지도만 한 번 재시도했다. 새 지도의 성공을 두 번 알려도 복구는 새 장애 시작부터 500ms로 한 번만 기록했다. 이 시간은 시험 입력값이다. 훅 시험 4건과 마커·지도 표현 시험 36건이 통과했다.
- `packages/ui/smoke/basemap-notice-browser.spec.ts`에서 Firefox의 479·480·768px 닫기 버튼 높이가 좌표 차분으로 43.9999847px로 나왔다. 같은 요소의 DOMRect와 계산한 CSS 크기는 44×44px였다. DOMRect의 너비·높이를 직접 읽도록 고쳤고 최소 44px 기준을 유지했다. 320·390·479·480·768px의 한 줄 배치, 초점 테두리, 재시도·닫기와 320px 글자 200%를 Chromium·Firefox에서 각 6건 통과했다.

외부망을 막고 공용 예제와 모의 상태를 썼다. 위 소비자 타일 시험은 앞선 검증 기록이다. 기능 기준은 격리 환경에서 확인했으며 실배포와 계정별 확인은 남아 있다. iPhone은 제외하고 7일 관측은 별도 후속으로 둔다.

## 2026-12-30 최종 대조

공용 지도 교체 시험에서 이전 지도의 지연 응답과 폐기가 현재 장애를 지우지 않으며, 재시도 입력이 새 지도로 한 번만 전달되는 것을 확인했다. Pinvi의 캔버스 중단 안내 27건도 통과했다. 실제 공급자 장애를 만들지 않고 모의 응답으로 안내의 가림과 복귀 경로를 검증했다.
