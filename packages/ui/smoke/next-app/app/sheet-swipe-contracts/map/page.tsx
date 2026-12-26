// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useState, useSyncExternalStore } from "react";
import { DetailSheet, DetailSheetBody, DetailSheetClose, DetailSheetHeader, DetailSheetTitle } from "@kor-travel/ui/detail-sheet";
import { MAP_SHELL_WIDE, MapShell, MapShellBody } from "@kor-travel/ui/map-shell";
import { useSheetSwipe } from "@kor-travel/ui/sheet-swipe";

const never = () => () => {};

/** 지도 틀의 상세를 손가락으로 민다. 좁고 낮은 화면에서는 본문이 아니라 상세가 통째로 스크롤된다. */
export default function Page() {
  const [open, setOpen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [sheet, setSheet] = useState<HTMLElement | null>(null);
  // `?labeled`면 닫기에 글자를 함께 적는다.
  const labeled = useSyncExternalStore(never, () => window.location.search.includes("labeled"), () => false);
  const close = () => setOpen(false);
  const swiping = useSheetSwipe({ sheet, scrollSelector: '[data-slot="detail-sheet-body"]', enabled: true, onClose: close, expanded, fullHeight: () => window.innerHeight, onExpand: () => setExpanded(true) });
  return <MapShell sheet={0} detailOpen={open} panel={<MapShellBody>
    <DetailSheet ref={setSheet} open={open} onClose={() => { if (!swiping.current) close(); }} expanded={expanded} onExpandedChange={next => { if (!swiping.current) setExpanded(next); }} dockedQuery={MAP_SHELL_WIDE} className="kt-map-shell-detail" data-testid="sheet">
      <DetailSheetHeader data-sheet-grab="" data-testid="head"><DetailSheetTitle>장소 상세</DetailSheetTitle><DetailSheetClose labeled={labeled} /></DetailSheetHeader>
      <DetailSheetBody data-testid="body">{Array.from({ length: 30 }, (_, i) => <p key={i} className="py-4">장소 {i + 1}</p>)}</DetailSheetBody>
    </DetailSheet>
  </MapShellBody>}>
    <div className="kt-map-shell-map bg-kt-surface-muted" role="region" aria-label="지도"><button type="button" className="min-h-11 px-3" onClick={() => setOpen(true)}>상세 열기</button></div>
  </MapShell>;
}
