// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { StrictMode, Suspense, useCallback, useRef, useState, type CSSProperties } from "react";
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

/** 상세 본문 안의 한 위치. 뒤로 가기, Escape, X가 상세를 닫기 전에 요약 위치로 돌아온다. */
function Spot({ at, onBack }: { at: boolean; onBack: () => void }) {
  useBackDismiss({ open: at, onDismiss: onBack });
  return null;
}

function Contracts() {
  const router = useRouter();
  const path = usePathname();
  const zoom = useSearchParams().get("zoom") ?? "없음";
  const [place, setPlace] = useState<string>();
  const [weather, setWeather] = useState(false);
  const [taps, setTaps] = useState(0);
  const [form, setForm] = useState(false);
  const [text, setText] = useState("");
  const [asking, setAsking] = useState(false);
  const closeForm = () => (text ? setAsking(true) : setForm(false));
  const pick = (name: string) => { setPlace(name); setWeather(false); setSpot(false); };
  const [trip, setTrip] = useState(false);
  const [width, setWidth] = useState(0);
  const measure = useCallback((node: HTMLElement | null) => {
    if (!node) return;
    const watch = new ResizeObserver(() => setWidth(node.offsetWidth));
    watch.observe(node);
    return () => { watch.disconnect(); setWidth(0); };
  }, []);
  const [spot, setSpot] = useState(false);
  const body = useRef<HTMLDivElement>(null);
  const forecast = useRef<HTMLHeadingElement>(null);
  const toSummary = () => { setSpot(false); body.current?.scrollIntoView({ block: "start" }); };
  return <main className="p-4">
    <h1>뒤로 가기 계약</h1>
    <p>확대 <output data-testid="zoom">{zoom}</output></p>
    <button type="button" onClick={() => setForm(true)}>입력 창 열기</button>
    <button type="button" onClick={() => setTrip(!trip)}>일정 {trip ? "접기" : "펼치기"}</button>
    <p>지도 왼쪽 여백 <output data-testid="covered">{(trip ? 240 : 0) + width}</output></p>
    <div data-testid="map" className="relative h-[600px] overflow-hidden bg-kt-surface-subtle"
      style={{ "--kt-detail-left": trip ? "240px" : 0 } as CSSProperties}>
      {trip ? <aside aria-label="일정" className="absolute inset-y-0 left-0 w-[240px] bg-kt-surface-card">일정</aside> : null}
      <div className="absolute inset-x-2 top-2 flex flex-wrap justify-end gap-2">
        {places.map(name => <button type="button" key={name} onClick={() => pick(name)}>{name}</button>)}
        <button type="button" onClick={() => setTaps(taps + 1)}>지도 {taps}</button>
        <input aria-label="지도 검색" />
      </div>
      <DetailSheet ref={measure} open={Boolean(place)} contentKey={place} onClose={() => { setPlace(undefined); setWeather(false); setSpot(false); }}>
        <DetailSheetHandle />
        <DetailSheetHeader>
          <DetailSheetTitle>{weather ? "날씨" : place}</DetailSheetTitle>
          <button type="button" onClick={() => setWeather(true)}>날씨 보기</button>
          <DetailSheetClose aria-label={spot ? "요약으로" : "닫기"} onClick={event => { if (spot) { event.preventDefault(); toSummary(); } }} />
        </DetailSheetHeader>
        <DetailSheetBody>
          {weather ? <Weather onClose={() => setWeather(false)} /> : <>
            {place === "첫 장소" && <button type="button" onClick={() => pick("둘째 장소")}>상세에서 바꾸기</button>}
            <Link href={`${path}/next`}>다음 페이지로</Link>
            <button type="button" onClick={() => { setPlace(undefined); router.push(`${path}/next`); }}>닫고 이동</button>
            <button type="button" onClick={() => { setPlace(undefined); router.push(`${path}/next?day=`); }}>닫고 날짜로 이동</button>
            <button type="button" onClick={() => { setPlace(undefined); router.push(`${path}/slow`); }}>닫고 느린 화면으로</button>
            <a href="tel:0212345678" onClick={() => setPlace(undefined)}>닫고 전화</a>
            <button type="button" onClick={() => { setPlace(undefined); window.location.assign(`${path}/next?full=1`); }}>닫고 새 문서로</button>
            <button type="button" onClick={() => { setPlace(undefined); setTimeout(() => window.location.assign(`${path}/next?full=1`)); }}>닫고 조금 뒤 새 문서로</button>
            <button type="button" onClick={() => router.replace(`${path}?zoom=9`, { scroll: false })}>확대 9</button>
            <Spot at={spot} onBack={toSummary} />
            <div ref={body}><button type="button" onClick={() => { setSpot(true); forecast.current?.scrollIntoView({ block: "start" }); }}>예보 위치로</button></div>
            <div className="h-[600px]">긴 내용</div>
            <h3 ref={forecast}>예보</h3>
            <textarea aria-label="메모" />
            <div className="h-[600px]">긴 내용</div>
            <label><input type="checkbox" className="sr-only" />알림 받기</label>
            <button type="button"><span className="sr-only">맨 끝</span>버튼</button>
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

export function BackDismissContracts() {
  return <StrictMode><Suspense><Contracts /></Suspense></StrictMode>;
}
