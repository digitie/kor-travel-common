// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useEffect, useRef, useState } from "react";
import { DetailSheet, DetailSheetBody, DetailSheetClose, DetailSheetHeader, DetailSheetTitle } from "@kor-travel/ui/detail-sheet";
import { Popover, PopoverAnchor, PopoverContent, PopoverTrigger } from "@kor-travel/ui/popover";

/** 창과 상세 패널을 여러 방법으로 열고 닫을 때 초점이 어디로 가는지 본다. */
export default function Page() {
  const [place, setPlace] = useState<string>();
  const [free, setFree] = useState(false);
  const [menu, setMenu] = useState(false);
  const [help, setHelp] = useState(true);
  const map = useRef<HTMLDivElement>(null);
  const [marker, setMarker] = useState(false);
  const pin = useRef<HTMLDivElement>(null);
  const show = (name: string) => { setMarker(false); setPlace(name); };
  // 지도 라이브러리처럼 DOM에 직접 듣는다. 마커는 초점을 받지 못한다.
  useEffect(() => {
    const element = pin.current;
    const pick = () => { setMarker(true); setPlace("마커 장소"); };
    element?.addEventListener("click", pick);
    return () => element?.removeEventListener("click", pick);
  }, []);
  return (
    <main className="grid justify-items-start gap-4 p-4">
      <h1 className="text-lg font-semibold">초점이 돌아가는 자리</h1>
      <Popover>
        <PopoverTrigger>필터</PopoverTrigger>
        <PopoverContent><input aria-label="필터 값" /></PopoverContent>
      </Popover>
      <Popover open={free} onOpenChange={setFree}>
        <PopoverAnchor asChild><span>기준 자리</span></PopoverAnchor>
        <PopoverContent aria-label="트리거 없는 창"><input aria-label="창 값" /><button type="button" onClick={() => setFree(false)}>창 닫기</button></PopoverContent>
      </Popover>
      <button type="button" onClick={() => setFree(true)}>트리거 없이 열기</button>
      <Popover open={menu} onOpenChange={setMenu}>
        <PopoverTrigger>더 보기</PopoverTrigger>
        <PopoverContent><button type="button" onClick={() => { setMenu(false); show("메뉴에서 연 장소"); }}>메뉴에서 상세 열기</button></PopoverContent>
      </Popover>
      <Popover backDismiss={help}>
        <PopoverTrigger>안내</PopoverTrigger>
        <PopoverContent aria-label="안내 창"><input aria-label="안내 값" /><button type="button" onClick={() => setHelp(false)}>뒤로 가기 끄기</button></PopoverContent>
      </Popover>
      <button type="button" onClick={() => show("첫 장소")}>상세 열기</button>
      <div ref={map} tabIndex={-1} data-testid="map" className="relative h-[30rem] w-full overflow-hidden bg-kt-surface-subtle">
        <div ref={pin} data-testid="marker" className="absolute top-2 right-2 size-11 bg-kt-brand" />
        <DetailSheet open={place !== undefined} contentKey={place} onClose={() => setPlace(undefined)} finalFocus={marker ? map : undefined}>
          <DetailSheetHeader><DetailSheetTitle>{place}</DetailSheetTitle><DetailSheetClose /></DetailSheetHeader>
          <DetailSheetBody>
            <Popover backDismiss><PopoverTrigger>영업시간</PopoverTrigger><PopoverContent id="hours" aria-label="영업시간 창">매일 9시</PopoverContent></Popover>
          </DetailSheetBody>
        </DetailSheet>
      </div>
      <p>빈 자리</p>
      <input aria-label="다른 입력 칸" />
    </main>
  );
}
