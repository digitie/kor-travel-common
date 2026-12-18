# VWorld 지도 엔진 연결부

웹 앱들이 각자 가지고 있던 VWorld 지도 연결부의 공통 부분을 `@kor-travel/ui`에서 제공한다.
여기에는 실행 시 키 공급, worker 경로, WebGL 사전 확인, 로딩·실패 표시, 카메라 목표, 크기 동기화와 build 산출물 키 검사가 포함된다.
지도 생성·제거·스타일·마커·컨테이너 ResizeObserver는 계속 지도 엔진(`vworld-map-web`·`maplibre-gl`)이 맡는다.
common은 엔진을 import하거나 복사하지 않고([AGENTS.md](../../AGENTS.md) §1), 앱이 엔진 모듈을 주입한다.
화면 배치·필터·좌표 표시는 [지도 작업면 계약](../standards/map-controls.md), 타일 안내·묶음 표시는 `map-presentation`이 맡는다.

## 하위 경로

| 하위 경로 | 실행 위치 | 내용 |
|---|---|---|
| `@kor-travel/ui/vworld-key` | 서버·브라우저 | `parseVWorldBrowserKey`·`isVWorldApiKeyConfigured`·`readVWorldBrowserKey(env, name)`·`vworldBrowserKeyWarning`, 키 없는 배경 `keylessMapStyle()`·`keylessTransformRequest`·`NEUTRAL_TILE_DATA_URI` |
| `@kor-travel/ui/map-engine` | 브라우저(`"use client"`) | `VWorldKeyProvider`·`useVWorldKey`·`useVWorldBrowserKey`, `createMapEngineLoader`·`useMapEngineModule`·`DEFAULT_MAPLIBRE_WORKER_URL`, `probeWebGL2`·`MapWebGLGuard`, `MapEngineState`·`MapLoadingState`·`useMapRetry`, 지도 표시 불가 오버레이 `MapStatusOverlay`·`mapStatusFallback`·`createMapStatusFallback`·`MAP_STATUS_ERROR_CODES`·`isMapStatusErrorCode`·`isRetryableMapStatusCode`(타입 `MapStatusErrorCode`·`MapStatusOverlayProps`·`MapStatusCopy`·`MapStatusFallbackState`·`MapStatusFallbackOptions`), `createMapCameraStore`, `syncMapSize`·`scheduleMapResize`·`useMapResizeOnShow`·`isMapUsable` |
| `@kor-travel/ui/map-engine.css` | 브라우저 | `data-slot="map-engine-state"`·`map-engine-retry`, `map-status-overlay`·`map-status-retry` 스타일 |
| `@kor-travel/ui/copy-maplibre-worker.mjs` | build(Node) | 앱의 maplibre-gl worker와 형제 파일을 `public/maplibre/`로 복사 |
| `@kor-travel/ui/assert-no-baked-map-key.mjs` | build 뒤(Node) | `.next` 등 산출물에 지도 키가 박혔는지 검사. 종료 0 없음, 1 박힘, 2 사용 오류 |

## 사용

키는 `next build`가 아니라 UI 서버 실행 시 env에서 읽는다. `NEXT_PUBLIC_*`는 값을 번들에 박으므로 쓰지 않는다.
인증된 서버 레이아웃이 요청마다 값을 읽어 `VWorldKeyProvider`에 넘긴다. 서버 기동 때 `vworldBrowserKeyWarning`으로 이름과 상태만 남기고 값은 기록하지 않는다.

```tsx
// app/(admin)/layout.tsx (서버 컴포넌트)
import { connection } from "next/server";
import { readVWorldBrowserKey } from "@kor-travel/ui/vworld-key";
import { VWorldKeyProvider } from "@kor-travel/ui/map-engine";

export default async function AdminLayout({ children }: { children: React.ReactNode }) {
  // 반드시 요청 시점에 렌더한다. 정적 prerender되면 build 때 키가 HTML·RSC에 박히거나 교체 뒤에도 옛 키가 남는다.
  await connection();
  const { key } = readVWorldBrowserKey(process.env, "KTC_VWORLD_BROWSER_KEY");
  return <VWorldKeyProvider value={key}>{children}</VWorldKeyProvider>;
}
```

키를 내려 주는 레이아웃은 `await connection()`(또는 `export const dynamic = "force-dynamic"`)으로 **반드시** 동적 렌더한다. 인증 경계 안의 레이아웃에만 두고, 로그인 화면처럼 인증 전 화면에는 키를 내려 주지 않는다.

```tsx
// components/app-map.tsx
"use client";
import "@kor-travel/ui/map-engine.css";
import { keylessMapStyle } from "@kor-travel/ui/vworld-key";
import {
  MapEngineState, MapLoadingState, MapWebGLGuard, createMapEngineLoader, useMapEngineModule, useMapRetry, useVWorldKey,
} from "@kor-travel/ui/map-engine";

const engineLoader = createMapEngineLoader({
  loadEngine: () => import("vworld-map-web"),
  loadMapLibre: () => import("maplibre-gl"),
});
const KEYLESS = keylessMapStyle(); // 모듈 범위에서 한 번 만든다(재렌더마다 setStyle 방지)

export function AppMap() {
  const { apiKey, configured, loading } = useVWorldKey();
  const { attempt, retry } = useMapRetry();
  const engine = useMapEngineModule(engineLoader, attempt);
  return <div role="region" aria-label="VWorld 지도" style={{ position: "relative", height: "100%" }}>
    <MapWebGLGuard key={attempt} onRetry={retry}>
      {engine.status === "failed" ? <MapEngineState kind="failure" onRetry={retry} />
        : engine.status === "loading" ? <MapLoadingState onRetry={retry} />
        : <engine.engine.VWorldMapView apiKey={apiKey} mapStyle={configured ? undefined : KEYLESS}
            loadingSkeleton={<MapLoadingState onRetry={retry} />}
            fallback={<MapEngineState kind="failure" onRetry={retry} />} /* … */ />}
    </MapWebGLGuard>
    {!configured ? <MapEngineState kind={loading ? "key-loading" : "keyless"} overlay /> : null}
  </div>;
}
```

- `createMapEngineLoader`는 동시 호출을 한 번의 적재로 묶고, 실패하면 다음 재시도에서 다시 받는다. worker URL은 첫 지도 생성 전에 지정한다.
- 재시도로 chunk 실패를 회복하려면 `useMapEngineModule(loader, attempt)`를 쓴다. `next/dynamic`·`React.lazy`는 거부된 적재를 캐시해 같은 컴포넌트를 다시 마운트해도 적재하지 않는다. 이들을 계속 쓰는 앱은 실패 시 새로고침을 안내한다.
- `MapWebGLGuard`는 마운트마다 한 번 1×1 WebGL2 context를 만들고 해제를 확인한 뒤에만 자식을 렌더한다. 해제가 불확실하면 context를 더 만들지 않고 새로고침을 안내한다.
- `MapEngineState`의 `overlay`는 지도 조작을 통과시키는 반투명 안내이며 버튼을 두지 않는다. 진행·안내는 `status`, 실패는 `alert`로 알린다.
- `createMapCameraStore(initialZoom, focusZoom)`의 `store`를 `useStore(store, (s) => s.target)`로 구독해 엔진 `cameraTarget`에 넘긴다. 줌 추적(`trackZoom`)은 목표를 바꾸지 않아 마커가 다시 그려지지 않는다. 같은 대상을 다시 이동하려면 `focusKey`를 올린다.
- 엔진이 컨테이너 크기 변화를 따라간다. 숨겼던 탭을 다시 보일 때는 `useMapResizeOnShow(map, visible)`, fitBounds 직전에는 `syncMapSize(map)`을 호출한다.
- 키 없는 배경은 두 방식 중 하나를 고른다. `mapStyle={keylessMapStyle()}`는 원격 source가 없는 배경이다. 엔진이 키 존재를 요구하는 경우 공개 표식 키와 `transformRequest={keylessTransformRequest}`로 모든 요청을 로컬 데이터 URI로 바꾼다.

## 지도를 표시할 수 없을 때 — `errorFallback`(vworld-map-web 1.1.0 이상)

`vworld-map-web` 1.1.0([maplibre-vworld-react #35](https://github.com/digitie/maplibre-vworld-react/pull/35))은 실패를 코드로만 분류하고 문구·디자인·접근성은 소비자에게 맡긴다.
common은 그 자리에 바로 넘기는 판을 준다. 엔진을 import하지 않으므로 코드 목록(`MapStatusErrorCode`)과 재시도 판정은 엔진의 `VWorldMapErrorCode`·`isRetryableMapError`를 같은 값으로 옮겨 두었고, `mapStatusFallback`의 인자 타입은 엔진의 `VWorldMapErrorState`를 구조적으로 받는다(대입 가능성은 `packages/ui/test/map-status-overlay.test.tsx`가 엔진 타입 사본으로 고정하고, 이 파일은 `check:examples`의 `tsc`가 타입 검사한다).

```tsx
"use client";
import "@kor-travel/ui/map-engine.css";
import { MapStatusOverlay, mapStatusFallback } from "@kor-travel/ui/map-engine";
import { VWorldMapView } from "vworld-map-web";

export function AppMap({ apiKey }: { apiKey: string }) {
  // 판은 position:absolute로 가장 가까운 위치 지정 조상(이 영역)을 덮는다. 범례·도구 막대는 이 영역 밖에 둔다.
  // tabIndex={-1}이면 다시 시도 뒤 지도가 뜰 때 초점이 이 영역으로 돌아온다.
  return <div role="region" aria-label="지도" tabIndex={-1} style={{ position: "relative", height: "100%" }}>
    <VWorldMapView apiKey={apiKey} loadTimeoutMs={15_000}
      loadingSkeleton={<MapStatusOverlay state="loading" />}
      errorFallback={mapStatusFallback} />
  </div>;
}
```

| 코드 | 제목 / 안내 | 다시 시도 |
|---|---|---|
| (로딩) | "지도를 불러오는 중…" — `role="status"`, 회전 표시는 `prefers-reduced-motion`에서 멈춘다 | — |
| (지연, `data-state="slow"`) | `slowAfterMs`(기본 20초) 뒤 "지도 응답이 지연되고 있습니다…" | `onRetry`를 주면 있음, 없으면 새로고침 안내 |
| `missing-api-key` | "지도 키가 설정되지 않았습니다" / "관리자에게 문의해 주세요." 키 값은 받지도 보이지도 않는다 | 없음 |
| `webgl-unsupported` | "이 브라우저에서는 지도를 표시할 수 없습니다" / 하드웨어(그래픽) 가속·다른 브라우저 안내 | 없음 |
| `map-init-error` | "지도를 시작하지 못했습니다" | 있음 |
| `style-load-failed` | "지도를 불러오지 못했습니다" / 네트워크 확인 | 있음 |
| `load-timeout` | "지도 응답이 너무 늦어 불러오지 못했습니다" / 네트워크 확인 | 있음 |
| 그 밖(엔진이 minor에서 더한 코드) | "지도를 표시할 수 없습니다" — 코드 문자열은 그리지 않고 `data-code="unknown"` | 엔진 `retryable`이 참일 때만 |

- 실패는 `role="alert"`로 알린다. 원본 `error`·URL·키는 DOM에 쓰지 않는다. 기록이 필요하면 `createMapStatusFallback({ onFailure })`를 쓴다 — 판이 마운트된 뒤 effect에서 `{ code, error }`를 받는다(StrictMode 개발 모드에서는 두 번, 콜백이 던진 예외는 삼킨다).
- **원본 오류를 그대로 남기지 않는다.** VWorld 타일·스타일 URL은 키를 query가 아니라 **경로 조각**(`/req/wmts/1.0.0/<키>/Base/…`)에 넣으므로 query 이름 가림(`redactText`)으로는 가려지지 않는다. `error.message`·`error.stack`에서 알려진 키 값을 바꾸고 URL을 걷어낸 뒤 남기거나, `code`만 남긴다.
- 문구는 `createMapStatusFallback({ copy: { "load-timeout": { title, hint, retryLabel }, default: { … } } })`로 코드별로 바꾼다. 원본 오류 메시지를 문구에 넣지 않는다.
- 다시 시도 버튼은 44px(또는 `--kt-control-h`) 이상이다. 누르면 엔진이 실패 판을 지우므로 바로 이어 나타나는 판(로딩 판, 또는 다시 실패한 판의 버튼·버튼이 없으면 alert 바깥 칸)이 초점을 받는다. 판이 초점을 가진 채 사라지면 `tabindex`가 있는 가장 가까운 조상(위 예의 지도 영역)으로 넘긴다. 넘겨주기는 같은 commit(버튼 클릭은 1초) 안에서만 유효해 지도가 뜬 뒤 나중에 나타난 무관한 판은 초점을 가져가지 않고, 사용자가 옮긴 초점도 빼앗지 않는다.
- `data-slot="map-status-overlay"`·`data-state`(`loading`·`slow`·`error`)·`data-code`(알려진 코드 또는 `unknown`)가 계약이다. 엔진은 실패 판을 지도 컨테이너의 `className`/`style`과 `data-vworld-map-error`를 가진 `<div>`로 감싼다.
- `VWorldMapView`는 client component에서 렌더한다. `createMapStatusFallback(...)`의 반환 함수는 Server Component에서 만들어 넘길 수 없으므로 지도를 감싼 client component에서 호출한다.
- 키 없는 배경(`mapStyle={keylessMapStyle()}`)을 쓰는 앱에는 `missing-api-key`가 오지 않는다 — 엔진은 `mapStyle`이 있으면 키 없음을 실패로 보지 않는다. 키 없음 안내는 지금처럼 `MapEngineState kind="keyless"` 겹침 판으로 한다.
- `errorFallback`을 쓰면 엔진이 WebGL2 사전 확인과 GPU 초기화 오류 분류를 하므로 `MapWebGLGuard`가 필요 없다. 다만 엔진은 검사 context 해제를 확인하지 않으므로(`unreleasable` 판정 없음) 그 보호가 필요한 앱은 Guard를 남긴다. 엔진 `loadTimeoutMs`는 스타일(`style.load`)까지만 재고 그 뒤 타일이 멈춰 `load`가 오지 않는 경우는 실패로 보지 않는다 — 로딩 판의 `slowAfterMs` 지연 안내가 이 경우를 맡는다(`MapLoadingState`와 같은 역할). 지연 안내에서 지도를 다시 만들려면 `onRetry={retry}`를 주고 `useMapRetry().attempt`를 `VWorldMapView`의 `key`로 쓴다.
- `MapEngineState`·`MapLoadingState`·`MapWebGLGuard`는 1.0.x 엔진을 쓰는 앱을 위해 그대로 둔다.

### build 설정

```json
{
  "scripts": {
    "predev": "node node_modules/@kor-travel/ui/copy-maplibre-worker.mjs",
    "prebuild": "node node_modules/@kor-travel/ui/copy-maplibre-worker.mjs"
  }
}
```

CI의 build 단계 뒤에 검사용 키를 build env와 검사 env에 같은 값으로 주고 다음을 실행한다. 값은 실제 키가 아니어야 하지만 앱이 유효한 키로 받아들이는 형식(16자 이상, 영숫자·`-`·`_`, 자리표시자 아님)이어야 한다. 앱이 키 없음으로 판정하는 값을 주면 번들에 빈 문자열만 들어가 검사가 의미 없이 통과하므로, 검사기는 이런 값을 사용 오류(2)로 거부한다. `--env`에는 변수 이름만 받고 값이나 경로를 출력하지 않는다.
`.next`에 그 값이 있으면 1로 실패하며 파일 경로만 출력한다. 심볼릭 링크는 따라가지 않는다.

```bash
KTC_VWORLD_BROWSER_KEY=<검사용 값> node node_modules/@kor-travel/ui/assert-no-baked-map-key.mjs --env KTC_VWORLD_BROWSER_KEY .next
```

## 엔진 결함 우회와 제거 조건

다음 두 보조는 지도 엔진의 결함을 앱 쪽에서 피하는 임시 장치다. 엔진(maplibre-vworld-react의 `vworld-map-web`, 또는 MapLibre)이 고치면 지운다. 상류 이슈는 아직 등록하지 않았으며 엔진 저장소에 등록하는 것이 후속 작업이다.

| 보조 | 우회하는 결함 | 제거 조건 |
|---|---|---|
| `probeWebGL2`·`MapWebGLGuard` | MapLibre 6이 WebGL2 초기화에 실패해도 throw하지 않고 미완성 지도를 돌려줘 load·`fallback`이 모두 오지 않는다 | `vworld-map-web` 1.1.0 `errorFallback`이 사전 확인·GPU 초기화 오류를 `webgl-unsupported`로 보고한다. 모든 소비자가 1.1.0 이상과 `errorFallback`으로 옮긴 뒤 지운다(해제 미확인 `unreleasable` 보호가 필요 없는지 함께 판단) |
| `isMapUsable` | `remove()` 뒤 `getLayer`·`getSource`가 throw하므로 비공개 `_removed`·`style`로 판정한다 | 엔진이 공개 수명 상태(예: 제거 여부)를 제공하거나 MapLibre 주 버전 갱신 때 다시 확인 |

## 소비 앱 이관 메모

common은 소비 저장소를 수정하지 않는다. 각 앱의 이관 PR에서 아래 로컬 코드를 지울 수 있다. 판단 근거는 2026-12-17 각 저장소 `origin/main`이다.

| 앱 | 대체 가능한 로컬 코드 | 앱에 남는 것 |
|---|---|---|
| Concierge | `frontend/src/components/VWorldKeyProvider.tsx`, `src/lib/vworld-browser-key.ts`(env 이름만 남김), `src/lib/map-camera.ts`, `scripts/assert-no-baked-map-key.mjs`, `scripts/copy-maplibre-worker.mjs`, `VWorldMap.tsx`의 `loadVWorldMapWeb`·`MapWebGLGuard`·`MapLoadingSkeleton`·`MapFallback`·`MapRetryButton`·`KEYLESS_MAP_STYLE` | 장소 마커·팝업, 서버 레이아웃의 키 주입 |
| Map admin | `src/lib/vworld-style.ts`의 `isVWorldApiKeyConfigured`·키 없는 배경, `scripts/copy-maplibre-worker.mjs`, `vworld-map-view.tsx`의 모듈 범위 `setWorkerUrl` | Feature 레이어·묶음·길게 누르기 |
| Weather admin | `lib/vworld-style.ts`의 키 판정, `vworld-map-view.tsx`의 `NEUTRAL_TILE`·키 없는 `transformRequest`, `scripts/copy-maplibre-worker.mjs`, `weather-map.tsx`의 탭 전환 `requestAnimationFrame(() => map.resize())` | 날씨 마커·타일 복구 판정 |
| Transport admin | `scripts/copy-maplibre-worker.mjs`, `transport-map.tsx`의 모듈 범위 `setWorkerUrl`·`vworldApiKey()` 키 판정 | 교통·유가 지도·묶음 레이어 |
| Geo UI | `components/vworld/map-utils.ts`의 `isMapUsable`, `CoordinateMap`의 "키 확인 중·미설정" 안내(`MapEngineState` `key-loading`·`keyless`) | `/api/runtime-config` 조회와 탭 범위 키 재정의(`lib/vworld-key.tsx`). 조회 결과를 `VWorldKeyProvider`의 `value`·`loading`으로 넘긴다 |
| PinVi web | `apps/web/components/trips/TripMapView.tsx`의 `syncMapSize` | 여행 지도와 모바일 래퍼(`apps/mobile`은 RN 엔진이라 대상 밖) |

이관 때 확인할 점은 다음과 같다.

- **키 전달을 먼저 실행 시 env로 옮긴다.** 2026-12-17 기준 Concierge만 실행 시 키를 쓴다. 다음 앱은 아직 `NEXT_PUBLIC_VWORLD_API_KEY`를 build 때 읽으므로 키 내장 검사를 켜면 실패한다. 각 앱은 키를 서버 env에서 읽어 `VWorldKeyProvider`로 내리는 변경을 먼저 하고, 그 뒤 CI에 검사를 추가한다.
  - Map admin: `admin-features-client.tsx`·`feature-create-client.tsx`·`dedup-review-client.tsx`·`enrichment-review-client.tsx`·`curated-feature-map-client.tsx`·`features-client.tsx`·`components/feature-detail-view.tsx`의 `process.env.NEXT_PUBLIC_VWORLD_API_KEY`. 공개(비인증) 지도 화면은 "인증 경계 안의 레이아웃에만" 규칙과 충돌하므로, 도메인 제한 공개 키를 따로 두거나 키 없는 배경을 쓰는 정책을 먼저 정한다
  - Weather admin: `weather-map.tsx`의 `apiKey={process.env.NEXT_PUBLIC_VWORLD_API_KEY}`
  - Transport admin: `transport-map.tsx`의 `VWORLD_KEY`와 `Dockerfile`의 build ARG
  - PinVi web: `apps/web/Dockerfile`의 build ARG·ENV
  - Geo UI: `lib/runtime-config.ts`의 `NEXT_PUBLIC_VWORLD_API_KEY` 대체값(실행 설정 조회 자체는 이미 실행 시점이다)

- `isVWorldApiKeyConfigured`는 Map의 기존 판정(빈 값·`CHANGE_ME`)보다 엄격하다. 영숫자·`-`·`_` 외 문자와 자리표시자를 모두 키 없음으로 본다.
- 상태 판 문구와 `data-slot`이 앱 e2e 선택자와 다르면 선택자를 바꾸거나 `message`로 기존 문구를 넘긴다.
- 검증 범위: common 단위 시험(vitest·node test)만 실행했다. 소비 앱 빌드·e2e·실제 WebGL 브라우저 확인은 각 이관 PR에서 수행한다(NOT_RUN(common에서 소비자 저장소 미실행)).
