// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { StrictMode, Suspense, useState } from "react";
import { useBackDismiss } from "@kor-travel/ui/back-dismiss";
import { ControlledConfirm } from "@kor-travel/ui/confirm-dialog";
import { AlertDialogTitle } from "@kor-travel/ui/alert-dialog";
import { DetailSheet, DetailSheetBody, DetailSheetClose, DetailSheetHandle, DetailSheetHeader, DetailSheetTitle } from "@kor-travel/ui/detail-sheet";
import { Dialog, DialogContent, DialogTitle } from "@kor-travel/ui/dialog";

const places = ["첫 장소", "둘째 장소"];

function Weather({ onClose }: { onClose: () => void }) {
  useBackDismiss({ open: true, onDismiss: onClose });
  return <section aria-label="날씨"><button type="button" onClick={onClose}>상세로</button><p>맑음</p></section>;
}

function Contracts() {
  const router = useRouter();
  const zoom = useSearchParams().get("zoom") ?? "없음";
  const [place, setPlace] = useState<string>();
  const [weather, setWeather] = useState(false);
  const [taps, setTaps] = useState(0);
  const [form, setForm] = useState(false);
  const [text, setText] = useState("");
  const [asking, setAsking] = useState(false);
  const closeForm = () => (text ? setAsking(true) : setForm(false));
  const pick = (name: string) => { setPlace(name); setWeather(false); };
  return <main className="p-4">
    <h1>뒤로 가기 계약</h1>
    <p>확대 <output data-testid="zoom">{zoom}</output></p>
    <button type="button" onClick={() => setForm(true)}>입력 창 열기</button>
    <div data-testid="map" className="relative h-[600px] overflow-hidden bg-kt-surface-subtle">
      <div className="absolute inset-x-2 top-2 flex flex-wrap justify-end gap-2">
        {places.map(name => <button type="button" key={name} onClick={() => pick(name)}>{name}</button>)}
        <button type="button" onClick={() => setTaps(taps + 1)}>지도 {taps}</button>
        <input aria-label="지도 검색" />
      </div>
      <DetailSheet open={Boolean(place)} contentKey={place} onClose={() => { setPlace(undefined); setWeather(false); }}>
        <DetailSheetHandle />
        <DetailSheetHeader>
          <DetailSheetTitle>{weather ? "날씨" : place}</DetailSheetTitle>
          <button type="button" onClick={() => setWeather(true)}>날씨 보기</button>
          <DetailSheetClose />
        </DetailSheetHeader>
        <DetailSheetBody>
          {weather ? <Weather onClose={() => setWeather(false)} /> : <>
            <Link href="/back-dismiss-contracts/next">다음 페이지로</Link>
            <button type="button" onClick={() => { setPlace(undefined); router.push("/back-dismiss-contracts/next"); }}>닫고 이동</button>
            <button type="button" onClick={() => { setPlace(undefined); window.location.assign("/back-dismiss-contracts/next?full=1"); }}>닫고 새 문서로</button>
            <button type="button" onClick={() => { setPlace(undefined); setTimeout(() => window.location.assign("/back-dismiss-contracts/next?full=1")); }}>닫고 조금 뒤 새 문서로</button>
            <button type="button" onClick={() => router.replace("/back-dismiss-contracts?zoom=9", { scroll: false })}>확대 9</button>
            <div className="h-[1200px]">긴 내용</div>
          </>}
        </DetailSheetBody>
      </DetailSheet>
    </div>
    <div className="h-[1500px]">긴 페이지</div>
    <Dialog open={form} backDismiss onOpenChange={next => { if (!next) closeForm(); }}>
      <DialogContent aria-describedby={undefined}>
        <DialogTitle>여행 정보 수정</DialogTitle>
        <input aria-label="이름" value={text} onChange={event => setText(event.target.value)} />
      </DialogContent>
    </Dialog>
    <ControlledConfirm open={asking} backDismiss onCancel={() => setAsking(false)}>
      <AlertDialogTitle>저장하지 않은 내용이 있어요</AlertDialogTitle>
      <button type="button" onClick={() => setAsking(false)}>계속 쓰기</button>
      <button type="button" onClick={() => { setAsking(false); setText(""); setForm(false); }}>버리기</button>
    </ControlledConfirm>
  </main>;
}

export default function Page() {
  return <StrictMode><Suspense><Contracts /></Suspense></StrictMode>;
}
