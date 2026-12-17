// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  DEFAULT_MAPLIBRE_WORKER_URL, MapEngineState, MapLoadingState, MapWebGLGuard, VWorldKeyProvider,
  createMapCameraStore, createMapEngineLoader, useMapEngineModule, isMapUsable, probeWebGL2, scheduleMapResize, syncMapSize,
  useMapResizeOnShow, useMapRetry, useVWorldBrowserKey, useVWorldKey,
} from "../src/map-engine.js";

const SAMPLE = "TEST-0000-0000-0000-SAMPLE";

describe("엔진 적재", () => {
  it("worker URL을 지정한 뒤 엔진을 돌려주고 동시 호출은 한 번만 적재한다", async () => {
    const setWorkerUrl = vi.fn();
    const loadEngine = vi.fn(async () => ({ name: "engine" }));
    const loadMapLibre = vi.fn(async () => ({ setWorkerUrl }));
    const loader = createMapEngineLoader({ loadEngine, loadMapLibre });
    const [first, second] = await Promise.all([loader.load(), loader.load()]);
    expect(first).toBe(second);
    expect(loadEngine).toHaveBeenCalledTimes(1);
    expect(setWorkerUrl).toHaveBeenCalledWith(DEFAULT_MAPLIBRE_WORKER_URL);
    await loader.load();
    expect(loadEngine).toHaveBeenCalledTimes(1);
    loader.reset();
    await loader.load();
    expect(loadEngine).toHaveBeenCalledTimes(2);
  });

  it("실패한 적재는 잊고 다음 호출에서 다시 받는다", async () => {
    const loadEngine = vi.fn()
      .mockRejectedValueOnce(new Error("chunk"))
      .mockResolvedValueOnce("engine");
    const loader = createMapEngineLoader({ loadEngine });
    await expect(loader.load()).rejects.toThrow("chunk");
    await expect(loader.load()).resolves.toBe("engine");
    expect(loadEngine).toHaveBeenCalledTimes(2);
  });

  it("maplibre 적재의 동기 throw도 거부로 다룬다", async () => {
    const loader = createMapEngineLoader({ loadEngine: async () => 1, loadMapLibre: () => { throw new Error("worker"); } });
    await expect(loader.load()).rejects.toThrow("worker");
  });

  it("workerUrl이 null이면 maplibre를 적재하지 않는다", async () => {
    const loadMapLibre = vi.fn();
    await createMapEngineLoader({ loadEngine: async () => 1, loadMapLibre, workerUrl: null }).load();
    expect(loadMapLibre).not.toHaveBeenCalled();
  });
});

describe("렌더 중 엔진 적재", () => {
  function EngineView({ loader }: { loader: ReturnType<typeof createMapEngineLoader<string>> }) {
    const { attempt, retry } = useMapRetry();
    const engine = useMapEngineModule(loader, attempt);
    if (engine.status === "failed") return <MapEngineState kind="failure" onRetry={retry} />;
    if (engine.status === "loading") return <MapEngineState kind="loading" />;
    return <p>{engine.engine}</p>;
  }

  it("첫 적재가 실패하면 실패 화면을 보이고 재시도가 엔진을 다시 받는다", async () => {
    const loadEngine = vi.fn()
      .mockImplementationOnce(() => { throw new Error("chunk"); })
      .mockResolvedValueOnce("엔진 준비");
    const loader = createMapEngineLoader<string>({ loadEngine });
    render(<EngineView loader={loader} />);
    expect(screen.getByRole("status")).toHaveTextContent("지도 로딩 중");
    await userEvent.click(await screen.findByRole("button", { name: "지도 다시 시도" }));
    expect(await screen.findByText("엔진 준비")).toBeInTheDocument();
    expect(loadEngine).toHaveBeenCalledTimes(2);
  });
});

function KeyProbe() {
  const state = useVWorldKey();
  return <output data-testid="key" data-configured={String(state.configured)} data-loading={String(state.loading)}>
    {useVWorldBrowserKey()}
  </output>;
}

describe("키 공급", () => {
  it("Provider 밖에서는 키 없음이다", () => {
    render(<KeyProbe />);
    expect(screen.getByTestId("key")).toHaveTextContent("");
    expect(screen.getByTestId("key")).toHaveAttribute("data-configured", "false");
  });

  it("정리된 키를 공급하고 형식이 틀린 값은 공급하지 않는다", () => {
    const { rerender } = render(<VWorldKeyProvider value={` ${SAMPLE} `}><KeyProbe /></VWorldKeyProvider>);
    expect(screen.getByTestId("key")).toHaveTextContent(SAMPLE);
    expect(screen.getByTestId("key")).toHaveAttribute("data-configured", "true");
    rerender(<VWorldKeyProvider value="your_vworld_key_here" loading><KeyProbe /></VWorldKeyProvider>);
    expect(screen.getByTestId("key")).toHaveTextContent("");
    expect(screen.getByTestId("key")).toHaveAttribute("data-loading", "true");
  });
});

type FakeContext = {
  getExtension(name: string): { loseContext(): void } | null;
  isContextLost(): boolean;
};

function canvasWith(context: FakeContext | null | "throw") {
  return () => ({
    width: 0,
    height: 0,
    getContext: () => {
      if (context === "throw") throw new Error("gpu");
      return context;
    },
  }) as unknown as HTMLCanvasElement;
}

describe("WebGL 확인", () => {
  it("검사 context를 해제했을 때만 ready다", () => {
    let lost = false;
    const releasable: FakeContext = { getExtension: () => ({ loseContext: () => { lost = true; } }), isContextLost: () => lost };
    expect(probeWebGL2(canvasWith(releasable))).toBe("ready");
    expect(probeWebGL2(canvasWith({ getExtension: () => null, isContextLost: () => false }))).toBe("unreleasable");
    expect(probeWebGL2(canvasWith({ getExtension: () => ({ loseContext: () => undefined }), isContextLost: () => false }))).toBe("unreleasable");
    expect(probeWebGL2(canvasWith(null))).toBe("unsupported");
    expect(probeWebGL2(canvasWith("throw"))).toBe("unsupported");
  });

  it("확인 전에는 지도를 만들지 않고, 결과에 따라 지도나 대체 화면을 보인다", async () => {
    const probe = vi.fn(() => "ready" as const);
    render(<MapWebGLGuard probe={probe}><div data-testid="map" /></MapWebGLGuard>);
    expect(screen.queryByTestId("map")).toBeNull();
    expect(screen.getByRole("status")).toHaveTextContent("지도 로딩 중");
    expect(await screen.findByTestId("map")).toBeInTheDocument();
    expect(probe).toHaveBeenCalledTimes(1);
  });

  it("지원하지 않으면 다시 시도할 수 있는 alert를 보인다", async () => {
    const onRetry = vi.fn();
    render(<MapWebGLGuard probe={() => "unsupported"} onRetry={onRetry}><div data-testid="map" /></MapWebGLGuard>);
    expect(await screen.findByRole("alert")).toHaveTextContent("그래픽 가속");
    await userEvent.click(screen.getByRole("button", { name: "지도 다시 시도" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId("map")).toBeNull();
  });

  it("해제가 불확실하면 재시도 버튼 없이 새로고침을 안내한다", async () => {
    render(<MapWebGLGuard probe={() => "unreleasable"} onRetry={() => undefined}><div /></MapWebGLGuard>);
    expect(await screen.findByRole("alert")).toHaveTextContent("새로고침");
    expect(screen.queryByRole("button")).toBeNull();
  });
});

describe("상태 표시", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("data-slot·data-state 계약과 겹침 표시를 지킨다", () => {
    render(<MapEngineState kind="keyless" overlay onRetry={() => undefined} />);
    const state = screen.getByRole("status").closest("[data-slot='map-engine-state']");
    expect(state).toHaveAttribute("data-state", "keyless");
    expect(state).toHaveAttribute("data-overlay", "");
    expect(screen.getByRole("status")).toHaveTextContent("VWorld 지도 키 없음");
    // 겹침 판은 입력을 지도에 넘기므로 버튼을 두지 않는다.
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("시간이 지나면 지연 안내와 재시도를 보인다", () => {
    const onRetry = vi.fn();
    render(<MapLoadingState onRetry={onRetry} timeoutMs={1000} />);
    expect(screen.getByRole("status")).toHaveTextContent("지도 로딩 중");
    act(() => { vi.advanceTimersByTime(1000); });
    expect(screen.getByRole("status")).toHaveTextContent("지연");
    act(() => { screen.getByRole("button", { name: "지도 다시 시도" }).click(); });
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("재시도 함수가 없으면 새로고침을 안내한다", () => {
    render(<MapLoadingState timeoutMs={10} />);
    act(() => { vi.advanceTimersByTime(10); });
    expect(screen.getByRole("status")).toHaveTextContent("새로고침");
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("재시도 키가 증가한다", () => {
    function Retry() {
      const { attempt, retry } = useMapRetry();
      return <button type="button" onClick={retry}>{attempt}</button>;
    }
    render(<Retry />);
    act(() => { screen.getByRole("button").click(); });
    expect(screen.getByRole("button")).toHaveTextContent("1");
  });
});

describe("카메라", () => {
  it("줌 추적은 목표를 바꾸지 않고, 새 대상만 목표를 고정한다", () => {
    const camera = createMapCameraStore(6.2, 12);
    const listener = vi.fn();
    camera.store.subscribe((state, previous) => { if (state.target !== previous.target) listener(); });
    camera.trackZoom(8);
    camera.trackZoom(Number.NaN);
    expect(camera.store.getState().zoom).toBe(8);
    expect(listener).not.toHaveBeenCalled();
    camera.focus(1, [127, 37]);
    expect(camera.store.getState().target).toEqual({ center: [127, 37], zoom: 12 });
    camera.focus(1, [127, 37]);
    expect(listener).toHaveBeenCalledTimes(1);
    camera.trackZoom(15);
    camera.focus("2", [128, 36]);
    expect(camera.store.getState().target?.zoom).toBe(15);
  });

  it("focusKey를 올리면 같은 대상도 다시 이동하고, 잘못된 좌표는 무시한다", () => {
    const camera = createMapCameraStore(6, 12);
    camera.focus(1, [127, 37]);
    const first = camera.store.getState().target;
    camera.focus(1, [127, 37], 1);
    const second = camera.store.getState().target;
    expect(second).not.toBe(first);
    expect(second?.zoom).not.toBe(first?.zoom);
    camera.focus(2, [Number.NaN, 37]);
    expect(camera.store.getState().target).toBe(second);
    camera.focus(3, [127, 37], Number.NaN);
    expect(camera.store.getState().target?.zoom).toBe(12);
    camera.focus(3, [127, 37], 1001);
    expect(camera.store.getState().target?.zoom).toBeCloseTo(12 + 1e-9, 12);
  });
});

describe("크기 동기화", () => {
  function fakeMap(container: [number, number], canvas: [number, number]) {
    const el = (w: number, h: number) => ({ clientWidth: w, clientHeight: h }) as HTMLElement;
    return { resize: vi.fn(), getContainer: () => el(...container), getCanvas: () => el(...canvas) };
  }

  it("컨테이너와 캔버스가 다를 때만 resize한다", () => {
    const same = fakeMap([100, 50], [100, 50]);
    expect(syncMapSize(same)).toBe(false);
    expect(same.resize).not.toHaveBeenCalled();
    const grown = fakeMap([160, 50], [100, 50]);
    expect(syncMapSize(grown)).toBe(true);
    expect(grown.resize).toHaveBeenCalledTimes(1);
  });

  it("다음 프레임에 한 번 resize하고 취소할 수 있다", () => {
    const frames: FrameRequestCallback[] = [];
    vi.spyOn(window, "requestAnimationFrame").mockImplementation((callback) => { frames.push(callback); return frames.length; });
    const cancel = vi.spyOn(window, "cancelAnimationFrame").mockImplementation(() => undefined);
    const map = { resize: vi.fn(() => { throw new Error("removed"); }) };
    scheduleMapResize(map);
    frames[0]?.(0);
    expect(map.resize).toHaveBeenCalledTimes(1);
    scheduleMapResize(map)();
    expect(cancel).toHaveBeenCalled();
    expect(scheduleMapResize(null)).toBeTypeOf("function");
    vi.restoreAllMocks();
  });

  it("다시 보일 때만 크기를 맞춘다", () => {
    const frames: FrameRequestCallback[] = [];
    vi.spyOn(window, "requestAnimationFrame").mockImplementation((callback) => { frames.push(callback); return frames.length; });
    const map = { resize: vi.fn() };
    function View({ visible }: { visible: boolean }) {
      useMapResizeOnShow(map, visible);
      return null;
    }
    const { rerender } = render(<View visible={false} />);
    expect(frames).toHaveLength(0);
    rerender(<View visible />);
    frames[0]?.(0);
    expect(map.resize).toHaveBeenCalledTimes(1);
    vi.restoreAllMocks();
  });

  it("제거된 지도는 사용할 수 없다", () => {
    expect(isMapUsable({ style: {} })).toBe(true);
    expect(isMapUsable({ style: {}, _removed: true })).toBe(false);
    expect(isMapUsable({})).toBe(false);
    expect(isMapUsable(null)).toBe(false);
  });
});
