// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useState } from "react";
import { useBackDismiss } from "@kor-travel/ui/back-dismiss";
import { DetailSheet, DetailSheetBody, DetailSheetClose, DetailSheetHandle, DetailSheetHeader, DetailSheetTitle } from "@kor-travel/ui/detail-sheet";
import { useSheetSwipe } from "@kor-travel/ui/sheet-swipe";
import { useMediaQuery } from "@kor-travel/ui/use-media-query";

type Kind = "list" | "close" | "detail" | "off";
const rows = Array.from({ length: 30 }, (_, i) => `장소 ${i + 1}`);

/** 앱이 만든 시트. 자리와 높이, 단추는 앱이 갖고 손짓만 훅에 맡긴다. `off`는 훅을 끈 대조군이다. */
function AppSheet({ kind, onClose }: { kind: Exclude<Kind, "detail">; onClose: () => void }) {
  const [sheet, setSheet] = useState<HTMLElement | null>(null);
  const [expanded, setExpanded] = useState(false);
  const [menu, setMenu] = useState(false);
  const common = { sheet, scrollSelector: "[data-testid=body]", enabled: kind !== "off", onClose, ignore: "[data-row-handle]" };
  useSheetSwipe(kind === "close" ? common : { ...common, expanded, fullHeight: () => window.innerHeight - 64, onExpand: () => setExpanded(true) });
  return (
    <section ref={setSheet} aria-label="목록 시트" data-testid="sheet" className={`fixed inset-x-0 bottom-0 flex flex-col border border-border bg-card ${expanded ? "top-16" : "h-[44svh]"}`}>
      <header data-sheet-grab="" data-testid="head" className="flex min-h-14 shrink-0 items-center gap-2 px-4">
        <h2 className="flex-1 font-semibold">목록</h2>
        {kind !== "close" && <button type="button" className="min-h-11 px-3" aria-expanded={expanded} onClick={() => setExpanded(!expanded)}>{expanded ? "목록 줄이기" : "목록 펼치기"}</button>}
        <button type="button" className="min-h-11 px-3" onClick={onClose}>닫기</button>
      </header>
      <div data-testid="body" className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
        <div data-testid="chips" className="flex gap-2 overflow-x-auto px-4 py-2">{rows.map(row => <span key={row} className="min-h-11 shrink-0 border border-border px-3 py-2">{row}</span>)}</div>
        <input aria-label="메모" className="mx-4 min-h-11 border border-input px-3" />
        <label className="inline-flex min-h-11 items-center gap-2"><input type="checkbox" />골라 보기</label>
        <button type="button" className="min-h-11 px-3" aria-haspopup="menu" data-state={menu ? "open" : "closed"} onClick={() => setMenu(!menu)}>더 보기</button>
        <ul>{rows.map(row => <li key={row} className="flex min-h-14 items-center gap-3 px-4"><span data-row-handle="" data-testid="row-handle" className="size-11 touch-none bg-muted" />{row}</li>)}</ul>
      </div>
    </section>
  );
}

/** 공용 상세 틀. 머리글을 포인터로 끄는 기능이 같은 손짓을 다시 받지 않게 ref로 막는다. 넓은 화면에서는 손짓을 끄고, `내용 바꾸기`는 늦게 온 내용처럼 줄을 새로 만든다. */
function Detail({ onClose }: { onClose: () => void }) {
  const [sheet, setSheet] = useState<HTMLElement | null>(null);
  const [expanded, setExpanded] = useState(false);
  const [loaded, setLoaded] = useState(0);
  const wide = useMediaQuery("(min-width: 37.5rem)");
  const swiping = useSheetSwipe({ sheet, scrollSelector: '[data-slot="detail-sheet-body"]', enabled: !wide, onClose, expanded, fullHeight: () => window.innerHeight - 56, onExpand: () => setExpanded(true) });
  // 미는 중이라 닫기를 거절하면 남긴다. 손을 뗀 뒤에는 거절하면 안 된다.
  const dismiss = () => { if (swiping.current) document.documentElement.dataset.refused = "미는 중"; else onClose(); };
  useBackDismiss({ open: true, onDismiss: dismiss });
  return (
    <DetailSheet ref={setSheet} open onClose={dismiss} expanded={expanded} onExpandedChange={next => { if (!swiping.current) setExpanded(next); }} data-testid="sheet">
      <DetailSheetHandle />
      <DetailSheetHeader data-testid="head"><DetailSheetTitle>장소 상세</DetailSheetTitle><DetailSheetClose /></DetailSheetHeader>
      <DetailSheetBody data-testid="body">{rows.map(row => <p key={`${loaded} ${row}`} className="py-4">{row}</p>)}<button type="button" className="min-h-11" onClick={() => setLoaded(loaded + 1)}>내용 바꾸기</button></DetailSheetBody>
    </DetailSheet>
  );
}

/** 뒤 페이지도 스크롤된다. 시트를 미는 손짓이 페이지로 넘어가면 페이지가 움직인다. */
export default function Page() {
  const [kind, setKind] = useState<Kind>();
  const close = () => setKind(undefined);
  return (
    <main className="h-[250vh] p-4 pt-32">
      <h1 className="text-lg font-semibold">시트를 손가락으로 밀기</h1>
      {([["list", "펼치는 시트"], ["close", "닫기만 하는 시트"], ["detail", "상세 틀"], ["off", "밀기를 끈 시트"]] as const).map(([value, name]) => <button key={value} type="button" className="block min-h-11" onClick={() => setKind(value)}>{name}</button>)}
      {kind === "detail" ? <Detail onClose={close} /> : kind ? <AppSheet key={kind} kind={kind} onClose={close} /> : null}
    </main>
  );
}
