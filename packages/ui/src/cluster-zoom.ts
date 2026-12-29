// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: pinvi@efc0db1837f16fee70336d430ae3fabe274cf87a apps/web/lib/useClusterZoomAnnouncement.ts (GPL-3.0-or-later)
// Derived-From: useClusterZoomAnnouncement
// Modified: 2026-12-25 — 지도 라이브러리 대신 쓰는 함수만 받고, 묶음을 가리는 방법과 초점 이동을 앱에 맡긴다.
"use client";

import { useCallback, useEffectEvent, useLayoutEffect, useRef, useState } from "react";
import { useClusterZoomAnnouncement, type VisibleMapMarkers } from "./map-marker-skip.js";

type MapEvent = "moveend" | "movestart";
/** 이 훅이 쓰는 지도의 함수. MapLibre 지도를 그대로 넘긴다. */
export interface ClusterZoomMap {
  getCenter(): { lng: number; lat: number };
  getZoom(): number;
  getBounds(): { getWest(): number; getSouth(): number; getEast(): number; getNorth(): number };
  getContainer(): HTMLElement;
  isMoving(): boolean;
  stop(): unknown;
  on(type: MapEvent, listener: () => void): unknown;
  off(type: MapEvent, listener: () => void): unknown;
}

type Expansion = { map: ClusterZoomMap; task: ReturnType<ReturnType<typeof useClusterZoomAnnouncement>["begin"]>; stop: () => void };
/** 조회를 시작할 때 받아 두었다가 그 조회의 결과가 왔을 때 돌려준다. */
export type ClusterZoomToken = { readonly expansion: Expansion; readonly range: string };

export interface ClusterZoomOptions {
  /** 지도 안에서 표식을 찾는 선택자. */
  markers?: string;
  /** 표식이 묶음인가. 기본은 `data-is-cluster="true"`다. */
  isCluster?: (marker: HTMLElement) => boolean;
}

function rangeOf(map: ClusterZoomMap) {
  const bounds = map.getBounds();
  return JSON.stringify([map.getZoom(), bounds.getWest(), bounds.getSouth(), bounds.getEast(), bounds.getNorth()]);
}

/** 표식이 지도와 면적으로 겹치고 숨겨져 있지 않은지 본다. 가시성 API가 없으면 위치와 크기만 본다. */
export function isMapMarkerVisible(marker: Element, view: DOMRectReadOnly): boolean {
  const box = marker.getBoundingClientRect();
  return view.width > 0 && view.height > 0 && box.width > 0 && box.height > 0 &&
    box.right > view.left && box.left < view.right && box.bottom > view.top && box.top < view.bottom &&
    marker.checkVisibility?.({ opacityProperty: true, visibilityProperty: true }) !== false;
}

/** 화면 밖이거나 숨긴 표식은 세지 않는다. 묶음은 안에 든 수가 아니라 하나로 센다. */
function countMarkers(map: ClusterZoomMap, markers: string, isCluster: (marker: HTMLElement) => boolean): VisibleMapMarkers | null {
  const root = map.getContainer();
  const view = root.getBoundingClientRect();
  if (!view.width || !view.height) return null;
  const result = { points: 0, clusters: 0 };
  for (const marker of root.querySelectorAll<HTMLElement>(markers)) {
    if (!isMapMarkerVisible(marker, view)) continue;
    result[isCluster(marker) ? "clusters" : "points"]++;
  }
  return result;
}

const byData = (marker: HTMLElement) => marker.dataset.isCluster === "true";

/**
 * 묶음을 눌러 확대한 뒤 무엇이 보이는지 화면 읽기 프로그램에 한 번 알린다. `status`를 지도 옆에 그린다.
 *
 * 지도를 옮기기 직전에 `begin`을 부른다. 옮긴 뒤 새로 조회하는 지도는 조회할 때 `token`을 받아 두고 결과를 화면에 넣은 뒤
 * `settle`에, 실패하면 `cancel`에 준다. 가진 자료를 나누기만 하는 지도는 `begin`의 `local`을 켠다.
 * 확대하던 중이나 결과를 기다리는 중에 사용자가 지도를 움직이면 알리지 않는다.
 */
export function useClusterZoom(scopeKey: string, { markers = '.maplibregl-marker[role="button"]', isCluster = byData }: ClusterZoomOptions = {}) {
  const { begin: announce, status } = useClusterZoomAnnouncement(scopeKey);
  const current = useRef<Expansion | null>(null);
  const [arrival, setArrival] = useState<ClusterZoomToken | null>(null);
  const [result, settle] = useState<ClusterZoomToken | null>(null);
  const count = useEffectEvent((map: ClusterZoomMap) => countMarkers(map, markers, isCluster));

  const clear = useCallback(() => {
    current.current?.stop();
    current.current = null;
  }, []);
  // 거르기나 고른 곳이 바뀌면(scopeKey) 앞의 확대는 알리지 않는다.
  useLayoutEffect(() => clear, [clear, scopeKey]);

  const begin = useCallback((map: ClusterZoomMap, target: { center: readonly [number, number]; zoom: number }, { local = false } = {}) => {
    clear();
    // 앞의 이동을 멈추며 나오는 moveend는 새로 듣기 전에 흘려보낸다.
    map.stop();
    const task = announce();
    const expansion: Expansion = {
      map, task,
      stop() {
        map.off("moveend", moved);
        map.off("movestart", clear);
        task.cancel();
      },
    };
    function moved() {
      map.off("moveend", moved);
      const { lng, lat } = map.getCenter();
      if (Math.abs(lng - target.center[0]) > 1e-5 || Math.abs(lat - target.center[1]) > 1e-5 || Math.abs(map.getZoom() - target.zoom) > 1e-6) return clear();
      const token = { expansion, range: rangeOf(map) };
      task.moved(token.range);
      setArrival(token);
      map.on("movestart", clear);
      if (local) settle(token);
    }
    current.current = expansion;
    // react-doctor-disable-next-line react-doctor/effect-needs-cleanup -- effect가 아니라 누를 때 듣는다. `stop`이 도착, 취소, 언마운트에서 모두 뗀다.
    map.on("moveend", moved);
  }, [announce, clear]);

  const issue = useCallback((map: ClusterZoomMap): ClusterZoomToken | null => {
    const expansion = current.current;
    return expansion?.map === map ? { expansion, range: rangeOf(map) } : null;
  }, []);
  const cancel = useCallback((failed: ClusterZoomToken | null) => {
    if (failed && failed.expansion === current.current && failed.range === rangeOf(failed.expansion.map)) clear();
  }, [clear]);

  // 결과가 와도 표식이 그려지고 겹친 것이 합쳐진 다음에 센다.
  useLayoutEffect(() => {
    if (!result || !arrival || arrival.expansion !== result.expansion || arrival.range !== result.range || current.current !== result.expansion) return;
    const { expansion: { map, task }, range } = result;
    let frame = requestAnimationFrame(() => {
      frame = requestAnimationFrame(() => {
        if (current.current !== result.expansion || map.isMoving() || range !== rangeOf(map)) return;
        task.displayed(range, count(map));
        clear();
      });
    });
    return () => cancelAnimationFrame(frame);
  }, [arrival, clear, result]);

  return { status, begin, token: issue, settle, cancel, clear };
}
