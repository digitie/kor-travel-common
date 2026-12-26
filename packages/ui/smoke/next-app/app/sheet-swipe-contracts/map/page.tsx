// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useState, useSyncExternalStore } from "react";
import { DetailSheet, DetailSheetBody, DetailSheetClose, DetailSheetHeader, DetailSheetTitle } from "@kor-travel/ui/detail-sheet";
import { MAP_SHELL_WIDE, MapShell, MapShellBody } from "@kor-travel/ui/map-shell";
import { useSheetSwipe } from "@kor-travel/ui/sheet-swipe";

const never = () => () => {};
const LONG = "국립공원공단 북한산국립공원사무소 도봉탐방지원센터 앞 임시 공영주차장 제2구역 안내소";
/** 주소의 값(`?labeled&long&back&padded&drag`)으로 상세의 모양을 고른다. `drag`는 `useSheetSwipe` 없이 시트의 끌기만 쓴다. */
const useOption = (name: string) => useSyncExternalStore(never, () => new URLSearchParams(window.location.search).has(name), () => false);

/** 지도 틀의 상세를 손가락으로 민다. 좁고 낮은 화면에서는 본문이 아니라 상세가 통째로 스크롤된다. */
export default function Page() {
  const [open, setOpen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [sheet, setSheet] = useState<HTMLElement | null>(null);
  const labeled = useOption("labeled"), long = useOption("long"), back = useOption("back"), padded = useOption("padded"), drag = useOption("drag");
  const close = () => setOpen(false);
  const swiping = useSheetSwipe({ sheet, scrollSelector: '[data-slot="detail-sheet-body"]', enabled: !drag, onClose: close, expanded, fullHeight: () => window.innerHeight, onExpand: () => setExpanded(true) });
  return <MapShell sheet={0} detailOpen={open} panel={<MapShellBody>
    <DetailSheet ref={setSheet} open={open} onClose={() => { if (!swiping.current) close(); }} expanded={expanded} onExpandedChange={next => { if (!swiping.current) setExpanded(next); }} dockedQuery={MAP_SHELL_WIDE} className="kt-map-shell-detail" data-testid="sheet">
      <DetailSheetHeader data-sheet-grab={drag ? undefined : ""} data-testid="head" onDoubleClick={() => setExpanded(true)} style={padded ? { paddingRight: "calc(36px + 4.75rem)" } : undefined}>{back ? <button type="button" aria-label="뒤로" className="size-11 shrink-0">‹</button> : null}<DetailSheetTitle>{long ? LONG : "장소 상세"}</DetailSheetTitle><DetailSheetClose labeled={labeled} /></DetailSheetHeader>
      <DetailSheetBody data-testid="body">{Array.from({ length: 30 }, (_, i) => <p key={i} className="py-4">장소 {i + 1}</p>)}</DetailSheetBody>
    </DetailSheet>
  </MapShellBody>}>
    <div className="kt-map-shell-map bg-kt-surface-muted" role="region" aria-label="지도"><button type="button" className="min-h-11 px-3" onClick={() => setOpen(true)}>상세 열기</button></div>
  </MapShell>;
}
