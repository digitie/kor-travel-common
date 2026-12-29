// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useRef, useState, useSyncExternalStore } from "react";
import { useClusterZoom, type ClusterZoomMap, type ClusterZoomToken } from "@kor-travel/ui/cluster-zoom";

const subscribe = () => () => {};
function makeMap(getContainer: () => HTMLElement) {
  const events = new EventTarget();
  let longitude = 128;
  const map: ClusterZoomMap = {
    getContainer,
    getCenter: () => ({ lng: longitude, lat: 37 }),
    getZoom: () => 13,
    getBounds: () => ({ getWest: () => longitude - 1, getEast: () => longitude + 1, getSouth: () => 36, getNorth: () => 38 }),
    isMoving: () => false,
    stop: () => undefined,
    on: (type, listener) => events.addEventListener(type, listener),
    off: (type, listener) => events.removeEventListener(type, listener),
  };
  return {
    map,
    arrive(lng: number) {
      longitude = lng;
      events.dispatchEvent(new Event("moveend"));
    },
    pan() { events.dispatchEvent(new Event("movestart")); },
  };
}

export default function Page() {
  const ready = useSyncExternalStore(subscribe, () => true, () => false);
  const container = useRef<HTMLDivElement>(null);
  const [engine] = useState(() => makeMap(() => container.current!));
  const [scope, setScope] = useState(0);
  const previous = useRef<ClusterZoomToken | null>(null);
  const latest = useRef<ClusterZoomToken | null>(null);
  const zoom = useClusterZoom(String(scope));
  function expand(local: boolean, destination = 128) {
    previous.current = latest.current;
    zoom.begin(engine.map, { center: [128, 37], zoom: 13 }, { local });
    engine.arrive(destination);
    latest.current = zoom.token(engine.map);
  }
  return <main>
    <fieldset disabled={!ready}>
      <legend>지도 묶음 확인</legend>
      <button type="button" onClick={() => expand(true)}>바로 확대</button>
      <button type="button" onClick={() => expand(false)}>조회 시작</button>
      <button type="button" onClick={() => expand(true, 127)}>도착 실패</button>
      <button type="button" onClick={() => zoom.settle(latest.current)}>조회 완료</button>
      <button type="button" onClick={() => zoom.settle(previous.current)}>이전 응답</button>
      <button type="button" onClick={() => zoom.cancel(latest.current)}>조회 실패</button>
      <button type="button" onClick={engine.pan}>지도 이동</button>
      <button type="button" onClick={() => setScope(n => n + 1)}>필터 변경</button>
    </fieldset>
    <div ref={container} data-testid="map" style={{ position: "relative", width: 240, height: 160, overflow: "hidden" }}>
      <button type="button" className="maplibregl-marker" role="button" style={{ position: "absolute", top: 10, left: 10, width: 20, height: 20 }}>점</button>
      <button type="button" className="maplibregl-marker" role="button" data-is-cluster="true" style={{ position: "absolute", top: 50, left: 50, width: 30, height: 30 }}>38</button>
    </div>
    <button type="button" className="maplibregl-marker" role="button">다른 지도</button>
    {zoom.status}
  </main>;
}
