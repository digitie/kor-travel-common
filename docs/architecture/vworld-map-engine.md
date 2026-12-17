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
| `@kor-travel/ui/map-engine` | 브라우저(`"use client"`) | `VWorldKeyProvider`·`useVWorldKey`·`useVWorldBrowserKey`, `createMapEngineLoader`·`useMapEngineModule`·`DEFAULT_MAPLIBRE_WORKER_URL`, `probeWebGL2`·`MapWebGLGuard`, `MapEngineState`·`MapLoadingState`·`useMapRetry`, `createMapCameraStore`, `syncMapSize`·`scheduleMapResize`·`useMapResizeOnShow`·`isMapUsable` |
| `@kor-travel/ui/map-engine.css` | 브라우저 | `data-slot="map-engine-state"`·`map-engine-retry` 스타일 |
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

### build 설정

```json
{
  "scripts": {
    "predev": "node node_modules/@kor-travel/ui/copy-maplibre-worker.mjs",
    "prebuild": "node node_modules/@kor-travel/ui/copy-maplibre-worker.mjs"
  }
}
```

CI의 build 단계 뒤에 검사용 키(16자 이상, 실제 키 아님)를 build env와 검사 env에 같은 값으로 주고 다음을 실행한다.
`.next`에 그 값이 있으면 1로 실패하며 파일 경로만 출력한다. 심볼릭 링크는 따라가지 않는다.

```bash
KTC_VWORLD_BROWSER_KEY=<검사용 값> node node_modules/@kor-travel/ui/assert-no-baked-map-key.mjs --env KTC_VWORLD_BROWSER_KEY .next
```

## 소비 앱 이관 메모

common은 소비 저장소를 수정하지 않는다. 각 앱의 이관 PR에서 아래 로컬 코드를 지울 수 있다. 판단 근거는 2026-12-17 각 저장소 `origin/main`이다.

| 앱 | 대체 가능한 로컬 코드 | 앱에 남는 것 |
|---|---|---|
| Concierge | `frontend/src/components/VWorldKeyProvider.tsx`, `src/lib/vworld-browser-key.ts`(env 이름만 남김), `src/lib/map-camera.ts`, `scripts/assert-no-baked-map-key.mjs`, `scripts/copy-maplibre-worker.mjs`, `VWorldMap.tsx`의 `loadVWorldMapWeb`·`MapWebGLGuard`·`MapLoadingSkeleton`·`MapFallback`·`MapRetryButton`·`KEYLESS_MAP_STYLE` | 장소 마커·팝업, 서버 레이아웃의 키 주입 |
| Map admin | `src/lib/vworld-style.ts`의 `isVWorldApiKeyConfigured`·키 없는 배경, `scripts/copy-maplibre-worker.mjs`, `vworld-map-view.tsx`의 모듈 범위 `setWorkerUrl` | Feature 레이어·묶음·길게 누르기 |
| Weather admin | `lib/vworld-style.ts`의 키 판정, `vworld-map-view.tsx`의 `NEUTRAL_TILE`·키 없는 `transformRequest`, `scripts/copy-maplibre-worker.mjs`, `weather-map.tsx`의 탭 전환 `requestAnimationFrame(() => map.resize())` | 날씨 마커·타일 복구 판정 |
| Transport admin | `scripts/copy-maplibre-worker.mjs` | 교통·유가 지도 전체 |
| Geo UI | `components/vworld/map-utils.ts`의 `isMapUsable`, `CoordinateMap`의 "키 확인 중·미설정" 안내(`MapEngineState` `key-loading`·`keyless`) | `/api/runtime-config` 조회와 탭 범위 키 재정의(`lib/vworld-key.tsx`). 조회 결과를 `VWorldKeyProvider`의 `value`·`loading`으로 넘긴다 |
| PinVi web | `apps/web/components/trips/TripMapView.tsx`의 `syncMapSize` | 여행 지도와 모바일 래퍼(`apps/mobile`은 RN 엔진이라 대상 밖) |

이관 때 확인할 점은 다음과 같다.

- `isVWorldApiKeyConfigured`는 Map의 기존 판정(빈 값·`CHANGE_ME`)보다 엄격하다. 영숫자·`-`·`_` 외 문자와 자리표시자를 모두 키 없음으로 본다.
- 상태 판 문구와 `data-slot`이 앱 e2e 선택자와 다르면 선택자를 바꾸거나 `message`로 기존 문구를 넘긴다.
- 검증 범위: common 단위 시험(vitest·node test)만 실행했다. 소비 앱 빌드·e2e·실제 WebGL 브라우저 확인은 각 이관 PR에서 수행한다(NOT_RUN(common에서 소비자 저장소 미실행)).
