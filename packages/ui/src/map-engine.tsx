// SPDX-License-Identifier: GPL-3.0-or-later AND GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-concierge@69444971f764e96e5f7c7ac2f2c2323694f97f40 frontend/src/components/VWorldMap.tsx (GPL-3.0-or-later)
// Derived-From: kor-travel-concierge@69444971f764e96e5f7c7ac2f2c2323694f97f40 frontend/src/components/VWorldKeyProvider.tsx, frontend/src/lib/map-camera.ts
// Derived-From: kor-travel-map@b4489a1d7f75d4784286048c20edd6677270133b packages/kor-travel-map-admin/frontend/src/components/vworld-map-view.tsx
// Derived-From: kor-travel-weather@b54d0535de4e216c6a418b52be3f19bfeff9f8a5 packages/kor-travel-weather-admin/frontend/components/{vworld-map-view,weather-map}.tsx
// Derived-From: kor-travel-geo@fa8f1e7b3bed32cb0712266b2ccbb2f51b10a2f4 kor-travel-geo-ui/components/vworld/map-utils.ts (GPL-3.0-only)
// Derived-From: pinvi@d64c3fe189415a18c0de53fef9e7026f999495bc apps/web/components/trips/TripMapView.tsx
// Modified: 2026-12-17 — 지도 엔진을 주입받는 적재·WebGL 확인·상태 표시·카메라·크기 동기화로 분리했다.
// Modified: 2026-12-18 — 엔진 errorFallback·loadingSkeleton에 넘기는 지도 표시 불가 오버레이를 더했다.
"use client";

import { TriangleAlertIcon } from "lucide-react";
import {
  createContext, use, useCallback, useEffect, useEffectEvent, useLayoutEffect, useMemo, useRef, useState,
  type ReactElement, type ReactNode, type Ref,
} from "react";
import { createStore, type StoreApi } from "zustand/vanilla";
import { parseVWorldBrowserKey } from "./vworld-key.js";

// 이 모듈은 지도 엔진(vworld-map-web·maplibre-gl)을 import하지 않는다. 엔진 생성·제거·카메라 적용·
// 컨테이너 ResizeObserver는 엔진이 소유하고, 소비 앱이 엔진 모듈을 주입한다(AGENTS.md §1 엔진 중복 금지).

/* ───────────────────────── 엔진 적재 ───────────────────────── */

/**
 * maplibre-gl 6은 worker URL을 import.meta.url로 계산하는데 Next 번들이 그 값을 바꿔 worker가 조용히 죽는다.
 * 앱이 predev/prebuild에서 worker 두 파일을 `public/maplibre/`로 복사하고 이 경로를 가리킨다.
 */
export const DEFAULT_MAPLIBRE_WORKER_URL = "/maplibre/maplibre-gl-worker.mjs";

/** `setWorkerUrl`만 쓰는 maplibre-gl 모듈의 최소 모양. */
export type MapLibreWorkerModule = { setWorkerUrl(url: string): void };

export type MapEngineLoaderOptions<T> = {
  /** 엔진 모듈을 동적 import한다. 예: `() => import("vworld-map-web")`. */
  loadEngine: () => Promise<T>;
  /** worker URL을 지정할 maplibre-gl 모듈. 생략하면 worker 설정을 건너뛴다. */
  loadMapLibre?: () => Promise<MapLibreWorkerModule>;
  /** null이면 worker URL을 바꾸지 않는다. */
  workerUrl?: string | null;
};

export type MapEngineLoader<T> = {
  /** 동시 호출은 진행 중인 적재 하나를 공유한다. 실패하면 다음 호출이 새로 받는다. */
  load(): Promise<T>;
  /** 성공한 적재도 잊는다. 시험과 강제 재적재용이다. */
  reset(): void;
};

/** 브라우저 전용 엔진을 한 번만 적재하고, 첫 지도 생성 전에 worker URL을 지정한다. */
export function createMapEngineLoader<T>({
  loadEngine,
  loadMapLibre,
  workerUrl = DEFAULT_MAPLIBRE_WORKER_URL,
}: MapEngineLoaderOptions<T>): MapEngineLoader<T> {
  let pending: Promise<T> | null = null;
  const load = () => {
    const attempt: Promise<T> = Promise.all([
      // 동기 throw도 거부된 적재로 다룬다.
      Promise.resolve().then(loadEngine),
      loadMapLibre && workerUrl !== null ? Promise.resolve().then(loadMapLibre) : null,
    ]).then(([engine, maplibre]) => {
      if (maplibre && workerUrl !== null) maplibre.setWorkerUrl(workerUrl);
      return engine;
    }).catch((error: unknown) => {
      // chunk 로드 실패는 다음 시도(지도 다시 시도)에서 새로 받는다.
      if (pending === attempt) pending = null;
      throw error;
    });
    pending = attempt;
    return attempt;
  };
  return {
    load: () => pending ?? load(),
    reset: () => { pending = null; },
  };
}

export type MapEngineModuleState<T> =
  | { readonly status: "loading" }
  | { readonly status: "ready"; readonly engine: T }
  | { readonly status: "failed"; readonly error: unknown };

/**
 * 렌더 중에 엔진 모듈을 받는다. `attempt`(예: `useMapRetry().attempt`)가 바뀌면 `loader.load()`를 다시 호출하므로
 * 실패한 chunk도 재시도로 회복된다. `next/dynamic`·`React.lazy`는 거부된 적재를 캐시해 같은 컴포넌트로는
 * 다시 받지 않으므로 재시도가 필요한 지도는 이 훅을 쓴다.
 * `loader`는 모듈 범위에서 한 번만 만든다. 렌더 중에 `createMapEngineLoader`를 호출하면 매 렌더마다 새 loader가
 * 되어 적재를 무한히 다시 시작한다.
 */
export function useMapEngineModule<T>(loader: MapEngineLoader<T>, attempt = 0): MapEngineModuleState<T> {
  const [result, setResult] = useState<{ attempt: number; loader: MapEngineLoader<T>; state: MapEngineModuleState<T> } | null>(null);
  useEffect(() => {
    let active = true;
    loader.load().then(
      (engine) => { if (active) setResult({ attempt, loader, state: { status: "ready", engine } }); },
      (error: unknown) => { if (active) setResult({ attempt, loader, state: { status: "failed", error } }); },
    );
    return () => { active = false; };
  }, [loader, attempt]);
  return result && result.attempt === attempt && result.loader === loader ? result.state : { status: "loading" };
}

/* ───────────────────────── 키 공급 ───────────────────────── */

export type VWorldKeyState = {
  /** 지도에 넘길 정리된 키. 설정되지 않았으면 빈 문자열이다. */
  readonly apiKey: string;
  readonly configured: boolean;
  /** 키를 서버에서 받아 오는 중(예: 실행 설정 조회). 이때는 "키 없음"을 확정하지 않는다. */
  readonly loading: boolean;
};

const EMPTY_KEY_STATE: VWorldKeyState = Object.freeze({ apiKey: "", configured: false, loading: false });
const VWorldKeyContext = createContext<VWorldKeyState>(EMPTY_KEY_STATE);

/**
 * 서버가 실행 시 env에서 읽은 브라우저 키를 하위 지도에 공급한다. 서버 레이아웃이 요청마다 `value`를 채운다.
 * 형식이 맞지 않는 값은 키 없음으로 본다. 값은 DOM 속성이나 로그에 쓰지 않는다.
 */
export function VWorldKeyProvider({ value, loading = false, children }: {
  value: string | null | undefined;
  loading?: boolean;
  children?: ReactNode;
}) {
  const { key, status } = parseVWorldBrowserKey(value);
  const state = useMemo<VWorldKeyState>(
    () => ({ apiKey: key, configured: status === "ok", loading }),
    [key, status, loading],
  );
  return <VWorldKeyContext value={state}>{children}</VWorldKeyContext>;
}

/** 키 공급 상태. Provider가 없으면 키 없음이다. */
export function useVWorldKey(): VWorldKeyState {
  return use(VWorldKeyContext);
}

/** 정리된 키 문자열만 필요할 때 쓴다. 없으면 빈 문자열이다. */
export function useVWorldBrowserKey(): string {
  return use(VWorldKeyContext).apiKey;
}

/* ───────────────────────── WebGL 확인 ───────────────────────── */

export type WebGLProbeResult = "ready" | "unsupported" | "unreleasable";

/**
 * MapLibre 6은 WebGL2 초기화 실패 때 throw 없이 미완성 지도를 반환해 load·fallback이 모두 오지 않는다.
 * 지도 생성 전에 1×1 검사 context를 만들고, 그 context를 확실히 해제한 경우에만 `ready`다.
 * 해제가 불확실하면 context를 더 만들지 않도록 `unreleasable`을 돌려준다.
 */
export function probeWebGL2(
  createCanvas: () => HTMLCanvasElement = () => document.createElement("canvas"),
): WebGLProbeResult {
  let allocated = false;
  try {
    const canvas = createCanvas();
    canvas.width = canvas.height = 1;
    const context = canvas.getContext("webgl2", {
      alpha: true, depth: true, stencil: true, premultipliedAlpha: true,
      antialias: false, preserveDrawingBuffer: false,
      powerPreference: "high-performance", failIfMajorPerformanceCaveat: false,
      desynchronized: false,
    });
    if (!context) return "unsupported";
    allocated = true;
    const release = context.getExtension("WEBGL_lose_context");
    if (!release) return "unreleasable";
    release.loseContext();
    return context.isContextLost() ? "ready" : "unreleasable";
  } catch {
    return allocated ? "unreleasable" : "unsupported";
  }
}

/** 확인이 끝날 때까지 지도를 만들지 않는다. 지원하지 않으면 다시 시도 가능한 대체 화면을 보인다. */
export function MapWebGLGuard({ children, onRetry, probe = probeWebGL2, checking, unsupported, unreleasable }: {
  children: ReactNode;
  onRetry?: () => void;
  /** 시험·특수 환경용 확인 함수. */
  probe?: () => WebGLProbeResult;
  checking?: ReactNode;
  unsupported?: ReactNode;
  unreleasable?: ReactNode;
}) {
  const [status, setStatus] = useState<WebGLProbeResult | "checking">("checking");
  // 마운트마다 한 번만 확인한다. probe가 재렌더마다 바뀌어도 검사 context를 더 만들지 않는다.
  const runProbe = useEffectEvent(() => setStatus(probe()));
  useEffect(() => {
    // 첫 그리기 뒤에 확인해 SSR·hydration과 같은 프레임에서 context를 만들지 않는다.
    const frame = window.requestAnimationFrame(runProbe);
    return () => window.cancelAnimationFrame(frame);
  }, []);
  // 상태마다 다른 key로 새로 삽입해 alert·status가 매번 다시 알려지게 한다.
  if (status === "checking") return <>{checking ?? <MapLoadingState key="checking" onRetry={onRetry} />}</>;
  if (status === "unsupported") {
    return <>{unsupported ?? <MapEngineState key="unsupported" kind="failure" onRetry={onRetry} />}</>;
  }
  if (status === "unreleasable") {
    return <>{unreleasable ?? <MapEngineState key="unreleasable" kind="blocked" />}</>;
  }
  return <>{children}</>;
}

/* ───────────────────────── 상태 표시 ───────────────────────── */

export type MapEngineStateKind = "loading" | "slow" | "failure" | "blocked" | "keyless" | "key-loading";

const DEFAULT_MESSAGES: Record<MapEngineStateKind, string> = {
  loading: "지도 로딩 중",
  slow: "지도 응답이 지연되고 있습니다. 네트워크 연결을 확인해 주세요.",
  failure: "지도를 불러오지 못했습니다. 브라우저의 그래픽 가속 설정을 확인해 주세요.",
  blocked: "지도를 안전하게 초기화하지 못했습니다. 페이지를 새로고침하거나 다른 브라우저로 접속해 주세요.",
  keyless: "VWorld 지도 키 없음",
  "key-loading": "VWorld 지도 키 확인 중",
};

/**
 * 지도 자리에 겹치는 상태 판. `data-slot="map-engine-state"`·`data-state`가 계약이다.
 * 진행·안내는 status, 실패는 alert로 알린다. 스타일은 `@kor-travel/ui/map-engine.css`.
 */
export function MapEngineState({ kind, message, onRetry, retryLabel = "지도 다시 시도", overlay = false, className }: {
  kind: MapEngineStateKind;
  message?: ReactNode;
  onRetry?: () => void;
  retryLabel?: string;
  /** 참이면 지도 위에 반투명하게 겹치고 입력을 지도에 통과시킨다(키 없음 안내 등). */
  overlay?: boolean;
  className?: string;
}) {
  const alert = kind === "failure" || kind === "blocked";
  return <div data-slot="map-engine-state" data-state={kind} data-overlay={overlay ? "" : undefined} className={className}>
    <div data-slot="map-engine-state-body">
      <p role={alert ? "alert" : "status"}>{message ?? DEFAULT_MESSAGES[kind]}</p>
      {onRetry && !overlay ? <button type="button" data-slot="map-engine-retry" onClick={onRetry}>{retryLabel}</button> : null}
    </div>
  </div>;
}

/**
 * 엔진 load 전 표시. 타일 요청이 끝나지 않으면 MapLibre load도 오지 않으므로 시간이 지나면 지연 안내와
 * 재시도(지도만 재생성)를 보인다. 자동 재시도는 하지 않는다.
 */
export function MapLoadingState({ onRetry, timeoutMs = 15_000, message, slowMessage, className }: {
  onRetry?: () => void;
  timeoutMs?: number;
  message?: ReactNode;
  slowMessage?: ReactNode;
  className?: string;
}) {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const timer = window.setTimeout(() => setSlow(true), timeoutMs);
    return () => window.clearTimeout(timer);
  }, [timeoutMs]);
  return slow
    ? <MapEngineState kind="slow" message={slowMessage ?? (onRetry ? undefined : `${DEFAULT_MESSAGES.slow} 페이지를 새로고침해 주세요.`)}
      onRetry={onRetry} className={className} />
    : <MapEngineState kind="loading" message={message} className={className} />;
}

/** 지도만 다시 만들 때 쓰는 증가 키. `<Guard key={attempt}>`처럼 엔진 하위 트리에 연결한다. */
export function useMapRetry(): { attempt: number; retry: () => void } {
  const [attempt, setAttempt] = useState(0);
  const retry = useCallback(() => setAttempt((value) => value + 1), []);
  return { attempt, retry };
}

/* ───────────────────────── 지도 표시 불가 오버레이 ───────────────────────── */

/**
 * `vworld-map-web` 1.1.0 `VWorldMapErrorCode`와 같은 값. 엔진을 import하지 않으려고 여기서 다시 적는다.
 * 엔진은 minor에서 코드를 더할 수 있으므로 받는 쪽은 `string`도 받고 모르는 코드는 일반 안내로 보인다.
 */
export type MapStatusErrorCode =
  | "missing-api-key"
  | "webgl-unsupported"
  | "map-init-error"
  | "style-load-failed"
  | "load-timeout";

/** 알려진 {@link MapStatusErrorCode} 전부. */
export const MAP_STATUS_ERROR_CODES: readonly MapStatusErrorCode[] = Object.freeze([
  "missing-api-key", "webgl-unsupported", "map-init-error", "style-load-failed", "load-timeout",
]);

export function isMapStatusErrorCode(value: unknown): value is MapStatusErrorCode {
  return typeof value === "string" && (MAP_STATUS_ERROR_CODES as readonly string[]).includes(value);
}

/** 엔진 `isRetryableMapError`와 같다. 모르는 코드는 다시 시도를 내지 않는다(엔진의 `retryable`을 따로 넘긴다). */
export function isRetryableMapStatusCode(code: string): boolean {
  return code === "map-init-error" || code === "style-load-failed" || code === "load-timeout";
}

/** 문구 재정의. 원본 오류 메시지·URL·키를 넣지 않는다. */
export type MapStatusCopy = { title?: ReactNode; hint?: ReactNode; retryLabel?: string };

type DefaultCopy = { title: string; hint: (canRetry: boolean) => string };
const NETWORK_HINT = (canRetry: boolean) => canRetry
  ? "네트워크 연결을 확인한 뒤 다시 시도해 주세요."
  : "네트워크 연결을 확인한 뒤 페이지를 새로고침해 주세요.";
const ERROR_COPY: Record<MapStatusErrorCode | "default", DefaultCopy> = {
  "missing-api-key": { title: "지도 키가 설정되지 않았습니다", hint: () => "관리자에게 문의해 주세요." },
  "webgl-unsupported": {
    title: "이 브라우저에서는 지도를 표시할 수 없습니다",
    hint: () => "브라우저 설정에서 하드웨어 가속(그래픽 가속)을 켜거나 다른 브라우저로 접속해 주세요.",
  },
  "map-init-error": {
    title: "지도를 시작하지 못했습니다",
    hint: (canRetry) => canRetry ? "다시 시도해 주세요. 계속되면 페이지를 새로고침해 주세요." : "페이지를 새로고침해 주세요.",
  },
  "style-load-failed": { title: "지도를 불러오지 못했습니다", hint: NETWORK_HINT },
  "load-timeout": { title: "지도 응답이 지연되고 있습니다", hint: NETWORK_HINT },
  default: {
    title: "지도를 표시할 수 없습니다",
    hint: (canRetry) => canRetry ? "잠시 뒤 다시 시도해 주세요." : "페이지를 새로고침하거나 관리자에게 문의해 주세요.",
  },
};
const LOADING_MESSAGE = "지도를 불러오는 중…";
const RETRY_LABEL = "다시 시도";

// 다시 시도 버튼은 누르는 즉시 사라진다. 같은 문서에 다음으로 나타나는 오버레이(로딩 또는 다시 실패)가 초점을 받는다.
const RETRY_FOCUS_WINDOW_MS = 10_000;
const pendingRetryFocus = new WeakMap<Document, number>();

function takeRetryFocus(doc: Document): boolean {
  const at = pendingRetryFocus.get(doc);
  pendingRetryFocus.delete(doc);
  return at !== undefined && Date.now() - at <= RETRY_FOCUS_WINDOW_MS;
}

export type MapStatusOverlayProps =
  | {
    state: "loading";
    /** 기본 "지도를 불러오는 중…". */
    message?: ReactNode;
    className?: string;
  }
  | {
    state: "error";
    /** 엔진 오류 코드. 모르는 값은 일반 안내로 보이고 화면에 그대로 쓰지 않는다. */
    code: MapStatusErrorCode | (string & {});
    /** 엔진 `retry`. 다시 시도할 수 있을 때만 버튼을 보인다. */
    retry?: () => void;
    /** 엔진 `retryable`. 알려진 코드는 표가 우선하고(거짓이면 끈다), 모르는 코드는 참일 때만 버튼을 보인다. */
    retryable?: boolean;
    copy?: MapStatusCopy;
    /** 표시된 뒤 한 번 호출한다(기록용). render 중 부수효과를 피하려고 effect에서 부른다. */
    onShow?: () => void;
    className?: string;
  };

/** 다시 시도 뒤 나타난 판이 초점을 받고, 초점을 가진 채 사라지면 지도 영역으로 넘긴다. */
function useOverlayFocus(onShow?: () => void) {
  const root = useRef<HTMLDivElement>(null);
  const focusTarget = useRef<HTMLElement>(null);
  const showEvent = useEffectEvent(() => onShow?.());
  useEffect(() => {
    const element = root.current;
    showEvent();
    if (!element || !takeRetryFocus(element.ownerDocument)) return;
    const active = element.ownerDocument.activeElement;
    // 사용자가 그사이 다른 곳으로 옮긴 초점은 빼앗지 않는다.
    if (!active || active.contains(element)) focusTarget.current?.focus({ preventScroll: true });
  }, []);
  useLayoutEffect(() => {
    const element = root.current;
    return () => {
      // 초점을 가진 채 사라지면 body로 떨어지지 않게 초점 가능한 조상(지도 영역)으로 넘기고, 곧 다음 판(다시 실패 등)이
      // 나타나면 그 판이 이어받게 한다.
      if (!element?.contains(element.ownerDocument.activeElement)) return;
      pendingRetryFocus.set(element.ownerDocument, Date.now());
      element.parentElement?.closest<HTMLElement>("[tabindex]")?.focus({ preventScroll: true });
    };
  }, []);
  return { root, focusTarget };
}

type LoadingProps = Extract<MapStatusOverlayProps, { state: "loading" }>;
type ErrorProps = Extract<MapStatusOverlayProps, { state: "error" }>;

function MapStatusLoading({ message, className }: LoadingProps) {
  const { root, focusTarget } = useOverlayFocus();
  return <div ref={root} data-slot="map-status-overlay" data-state="loading" aria-busy="true" className={className}>
    <div ref={focusTarget as Ref<HTMLDivElement>} data-slot="map-status-body" role="status" aria-live="polite" tabIndex={-1}>
      <span data-slot="map-status-spinner" aria-hidden="true" />
      <p data-slot="map-status-title">{message ?? LOADING_MESSAGE}</p>
    </div>
  </div>;
}

/** 알려진 코드는 표로 판정한다(키 없음·WebGL 미지원은 `retryable`이 참이어도 끈다). 모르는 코드는 엔진 값이 참일 때만. */
function canRetryMapStatus(known: MapStatusErrorCode | null, retryable: boolean | undefined): boolean {
  return known !== null ? isRetryableMapStatusCode(known) && retryable !== false : retryable === true;
}

function MapStatusError({ code, retry, retryable, copy, onShow, className }: ErrorProps) {
  const { root, focusTarget } = useOverlayFocus(onShow);
  const known = isMapStatusErrorCode(code) ? code : null;
  const onRetry = retry && canRetryMapStatus(known, retryable) ? retry : null;
  const fallback = ERROR_COPY[known ?? "default"];
  const hint = copy?.hint ?? fallback.hint(onRetry !== null);
  return <div ref={root} data-slot="map-status-overlay" data-state="error" data-code={known ?? "unknown"}
    className={className}>
    <div data-slot="map-status-body">
      <div ref={onRetry ? undefined : focusTarget as Ref<HTMLDivElement>} data-slot="map-status-message"
        role="alert" tabIndex={-1}>
        <TriangleAlertIcon aria-hidden="true" size={20} />
        <p data-slot="map-status-title">{copy?.title ?? fallback.title}</p>
        {hint ? <p data-slot="map-status-hint">{hint}</p> : null}
      </div>
      {onRetry ? <button ref={focusTarget as Ref<HTMLButtonElement>} type="button" data-slot="map-status-retry"
        onClick={(event) => {
          pendingRetryFocus.set(event.currentTarget.ownerDocument, Date.now());
          onRetry();
        }}>{copy?.retryLabel ?? RETRY_LABEL}</button> : null}
    </div>
  </div>;
}

/**
 * 지도를 보일 수 없을 때(로딩·실패) 지도 자리를 덮는 판. 부모는 `position: relative`와 높이를 가진다.
 * 로딩은 `status`, 실패는 `alert`로 알린다. 원본 오류·주소·키는 받지도 그리지도 않는다.
 * `data-slot="map-status-overlay"`·`data-state`(`loading`·`error`)·`data-code`(알려진 코드 또는 `unknown`)가 계약이다.
 * 스타일은 `@kor-travel/ui/map-engine.css`.
 */
export function MapStatusOverlay(props: MapStatusOverlayProps) {
  return props.state === "loading" ? <MapStatusLoading {...props} /> : <MapStatusError {...props} />;
}

/** 엔진 `errorFallback` 인자와 구조가 같다. `vworld-map-web`의 `VWorldMapErrorState`를 그대로 받는다. */
export type MapStatusFallbackState = {
  code: string;
  /** 받기만 하고 그리지 않는다. `onFailure`로만 넘긴다. */
  error?: unknown;
  retryable?: boolean;
  retry?: () => void;
};

export type MapStatusFallbackOptions = {
  /** 코드별 문구 재정의. `default`는 모르는 코드에 쓴다. */
  copy?: Partial<Record<MapStatusErrorCode | "default", MapStatusCopy>>;
  className?: string;
  /** 실패가 표시된 뒤 한 번 호출한다. 원본 오류를 기록할 때 앱이 가린 뒤 남긴다. */
  onFailure?: (failure: { code: string; error: unknown }) => void;
};

/**
 * 엔진 `errorFallback` render prop을 만든다. 예: `errorFallback={createMapStatusFallback({ onFailure })}`.
 * React Server Component에서는 함수를 넘길 수 없으므로 지도를 감싼 client component에서 쓴다.
 */
export function createMapStatusFallback(options: MapStatusFallbackOptions = {}): (state: MapStatusFallbackState) => ReactElement {
  const { copy, className, onFailure } = options;
  return function mapStatusFallback({ code, error, retryable, retry }: MapStatusFallbackState) {
    const known = isMapStatusErrorCode(code) ? code : "default";
    return <MapStatusOverlay key={code} state="error" code={code} retry={retry} retryable={retryable}
      copy={copy?.[known]} className={className}
      onShow={onFailure ? () => onFailure({ code, error }) : undefined} />;
  };
}

/** 기본 문구의 `errorFallback`. `<VWorldMapView errorFallback={mapStatusFallback} />`. */
export const mapStatusFallback: (state: MapStatusFallbackState) => ReactElement = createMapStatusFallback();

/* ───────────────────────── 카메라 ───────────────────────── */

/** 엔진 `cameraTarget` prop과 같은 모양. 저장소가 매번 새 배열을 만든다. */
export type MapCameraTarget = { center: [number, number]; zoom: number };
export type MapCameraState = {
  readonly zoom: number;
  readonly signature: string | null;
  readonly target: MapCameraTarget | undefined;
};

export type MapCameraStore = {
  readonly store: StoreApi<MapCameraState>;
  /** 엔진의 zoomend·moveend에서 현재 줌을 저장만 한다. 구독자는 다시 그리지 않는다. */
  trackZoom(zoom: number): void;
  /**
   * 선택 대상이 바뀔 때 카메라 목표를 한 번 고정한다. 같은 대상·같은 `focusKey`는 무시한다.
   * `focusKey`를 올리면 같은 대상도 다시 이동한다(목록에서 같은 행을 다시 누른 경우). 정수가 아니면 0으로 본다.
   * 줌의 미세 차이는 `focusKey`를 1000으로 나눈 나머지로 만든다. 1000 간격의 값은 같은 줌이지만 목표 객체는 새로 만든다.
   */
  focus(id: string | number, center: readonly [number, number], focusKey?: number): void;
};

/**
 * 엔진의 `cameraTarget` prop에 연결하는 카메라 저장소. 줌 추적과 이동 목표를 분리해
 * 사용자의 확대·축소가 마커·팝업 재렌더를 일으키지 않는다. 확대 수준은 현재 줌과 `focusZoom` 중 큰 값이다.
 */
export function createMapCameraStore(initialZoom: number, focusZoom: number): MapCameraStore {
  const store = createStore<MapCameraState>(() => ({ zoom: initialZoom, signature: null, target: undefined }));
  return {
    store,
    trackZoom(zoom) {
      if (Number.isFinite(zoom)) store.setState({ zoom });
    },
    focus(id, center, rawFocusKey = 0) {
      const focusKey = Number.isFinite(rawFocusKey) ? Math.trunc(rawFocusKey) : 0;
      const [lng, lat] = center;
      if (!Number.isFinite(lng) || !Number.isFinite(lat)) return;
      const signature = JSON.stringify([id, focusKey, lng, lat]);
      const current = store.getState();
      if (signature === current.signature) return;
      // 같은 목표를 다시 요청해도 엔진이 새 이동으로 인식하도록 줌에 무시할 만큼 작은 차이를 둔다.
      store.setState({
        signature,
        target: { center: [lng, lat], zoom: Math.max(current.zoom, focusZoom) + (((focusKey % 1000) + 1000) % 1000) * 1e-9 },
      });
    },
  };
}

/* ───────────────────────── 크기 동기화 ───────────────────────── */

/** `resize`·컨테이너·캔버스만 쓰는 지도 인스턴스의 최소 모양(MapLibre Map과 호환). */
export type ResizableMap = {
  resize(): unknown;
  getContainer(): HTMLElement;
  getCanvas(): HTMLElement;
};

/**
 * 컨테이너와 캔버스 크기가 다르면 즉시 맞춘다. MapLibre는 ResizeObserver→rAF로 늦게 따라가므로
 * fitBounds처럼 현재 상자로 계산하는 호출 직전에 쓴다. 크기를 바꿨으면 true다.
 */
export function syncMapSize(map: ResizableMap): boolean {
  const container = map.getContainer();
  const canvas = map.getCanvas();
  if (container.clientWidth === canvas.clientWidth && container.clientHeight === canvas.clientHeight) return false;
  map.resize();
  return true;
}

/** 다음 프레임에 한 번 `resize()`한다. 반환 함수로 취소한다. 지도가 없으면 아무것도 하지 않는다. */
export function scheduleMapResize(map: Pick<ResizableMap, "resize"> | null | undefined): () => void {
  if (!map || typeof window === "undefined") return () => undefined;
  const frame = window.requestAnimationFrame(() => {
    try {
      map.resize();
    } catch {
      // 이미 제거된 지도는 다시 맞출 대상이 없다.
    }
  });
  return () => window.cancelAnimationFrame(frame);
}

/**
 * 숨겨졌던 지도 탭·패널이 다시 보일 때 한 번 크기를 맞춘다. 숨김(display:none) 동안에는 엔진의
 * ResizeObserver가 0 크기를 보고 캔버스를 줄이기 때문이다.
 */
export function useMapResizeOnShow(map: Pick<ResizableMap, "resize"> | null | undefined, visible: boolean): void {
  useEffect(() => (visible ? scheduleMapResize(map) : undefined), [map, visible]);
}

/**
 * 지도가 아직 레이어·소스를 다룰 수 있는지 확인한다. `remove()` 뒤에는 MapLibre가 `_removed`를 세우고
 * `style`을 지워 getLayer/getSource가 throw한다. 비공개 필드를 읽으므로 MapLibre 주 버전 갱신 때 다시 확인한다.
 */
export function isMapUsable(map: object | null | undefined): boolean {
  if (!map) return false;
  const internals = map as { _removed?: unknown; style?: unknown };
  return !internals._removed && Boolean(internals.style);
}
