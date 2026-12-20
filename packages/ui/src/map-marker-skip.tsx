// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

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
