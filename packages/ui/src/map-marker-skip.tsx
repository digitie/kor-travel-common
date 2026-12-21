// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useCallback, useLayoutEffect, useRef, useState } from "react";
import { cn } from "./utils.js";

const focusLabel = "sr-only focus:not-sr-only focus:absolute focus:start-3 focus:bottom-3 focus:z-50 focus:max-w-[calc(100%-1.5rem)] focus:rounded-lg focus:bg-kt-surface-card focus:px-4 focus:py-3 focus:text-kt-sm focus:font-medium focus:text-kt-text-primary focus:shadow-md focus:outline-2 focus:outline-offset-2 focus:outline-kt-focus";

/** 위치 기준이 있는 지도 안에서 표식 목록 바로 앞에 놓는다. */
export function MapMarkerSkipLink({ targetId, label = "지도 표식 건너뛰기", className }: {
  targetId: string; label?: string; className?: string;
}) {
  return (
    <a
      data-slot="map-marker-skip-link"
      href={`#${encodeURIComponent(targetId)}`}
      className={cn(focusLabel, className)}
      onClick={(event) => {
        event.preventDefault();
        event.currentTarget.ownerDocument.getElementById(targetId)?.focus({ preventScroll: true });
      }}
    >
      {label}
    </a>
  );
}

/** 마지막 표식 뒤에 놓는다. 다음 Tab은 지도 다음의 조작부로 이동한다. */
export function MapMarkerSkipTarget({ id, label = "지도 표식 끝", className }: {
  id: string; label?: string; className?: string;
}) {
  return (
    <span data-slot="map-marker-skip-target" id={id} tabIndex={-1} className={cn(focusLabel, className)}>
      {label}
    </span>
  );
}

/** 숨긴 표식이나 묶음 안의 원래 건수를 제외한 최종 화면의 수량. */
export type VisibleMapMarkers = { points: number; clusters: number };

function resultText({ points, clusters }: VisibleMapMarkers) {
  if (![points, clusters].every(value => Number.isSafeInteger(value) && value >= 0)) return null;
  if (!points && !clusters) return "확대했습니다. 보이는 지점과 묶음이 없습니다.";
  const items = [points && "지점 " + points + "개", clusters && "묶음 " + clusters + "개"];
  return "확대했습니다. " + items.filter(Boolean).join("와 ") + "가 보입니다.";
}

/**
 * 선택·필터가 바뀌면 scopeKey를 바꾼다. 각 확대의 콜백은 해당 begin()의 반환값에만 연결한다.
 * 엔진 이벤트 해제, 취소 판정과 초점 이동은 앱이 맡는다. 범위 키에는 조회 조건을 함께 넣는다.
 */
export function useClusterZoomAnnouncement(scopeKey: string) {
  const generation = useRef(0);
  const [notice, setNotice] = useState<{ id: number; text: string; scope: string } | null>(null);
  useLayoutEffect(() => () => {
    generation.current++;
    setNotice(null);
  }, [scopeKey]);

  const begin = useCallback(() => {
    const id = ++generation.current;
    setNotice(null);
    let destination: string | undefined;
    const displayed = new Map<string, string | null>();
    const active = () => generation.current === id;
    function cancel() {
      if (active()) generation.current++;
      displayed.clear();
    }
    function announce() {
      if (destination === undefined || !displayed.has(destination)) return;
      const text = displayed.get(destination);
      cancel();
      if (text) setNotice({ id, text, scope: scopeKey });
    }
    return {
      /** 이동 완료 시점의 최종 범위. */
      moved(range: string) {
        if (!active() || destination !== undefined || !range.trim()) return;
        destination = range;
        announce();
      },
      /** 캐시도 화면에 반영된 뒤 호출한다. 실패는 null이며 오류 안내는 앱이 맡는다. */
      displayed(range: string, result: VisibleMapMarkers | null) {
        if (!active() || !range.trim() || (destination !== undefined && destination !== range)) return;
        // 이동이 끝나기 전에는 같은 범위의 최신 표시 결과가 캐시를 대체한다.
        displayed.set(range, result === null ? null : resultText(result));
        announce();
      },
      cancel,
    };
  }, [scopeKey]);

  // 같은 문구가 다시 와도 고정된 낭독 영역 안에서 새 노드로 교체한다.
  const status = (
    <span role="status" aria-atomic="true" className="sr-only">
      {notice?.scope === scopeKey && <span key={notice.id}>{notice.text}</span>}
    </span>
  );
  return { begin, status };
}
