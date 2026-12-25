// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useState } from "react";
import { MapDetailOverlay, MapStage } from "@kor-travel/ui/map-controls";

const icon = "inline-flex size-8 shrink-0 items-center justify-center border border-border pointer-coarse:size-11";

/** 앱이 머리글에 설명 줄, 제목, 단추를 함께 넣은 모양. `?long`이면 이름이 길고 `?h=`는 지도의 높이다. */
export default function Page() {
  const [pressed, setPressed] = useState("");
  const query = typeof window === "undefined" ? new URLSearchParams() : new URLSearchParams(window.location.search);
  const [long] = useState(() => query.has("long"));
  return <main className="p-3">
    <output data-testid="pressed">{pressed}</output>
    <div data-testid="frame" className="relative h-[500px] [&>*]:h-full">
      <MapStage role="region" aria-label="지도" detail={
        <MapDetailOverlay aria-label="장소 상세" collapsible onDismiss={() => setPressed("닫기")} header={
          <div className="flex min-w-0 flex-wrap items-center justify-between gap-1">
            <div className="min-w-0 flex-[1_1_8rem]">
              <span className="text-xs">선택한 위치</span>
              <div className="flex items-center gap-1"><h2 suppressHydrationWarning>{long ? "국립공원 지리산 천왕봉 탐방로 입구 관측 지점" : "예시 위치"}</h2><button type="button" className={icon} aria-label="도움말" onClick={() => setPressed("도움말")}>i</button></div>
            </div>
            <div className="flex gap-1">{["새로고침", "위치로 이동"].map(name => <button key={name} type="button" className={icon} aria-label={name} onClick={() => setPressed(name)}>+</button>)}</div>
          </div>}>
          {Array.from({ length: 30 }, (_, i) => <p key={i} className="p-2">본문 {i + 1}</p>)}
        </MapDetailOverlay>}>
        <div className="h-full bg-kt-surface-muted" />
      </MapStage>
    </div>
  </main>;
}
