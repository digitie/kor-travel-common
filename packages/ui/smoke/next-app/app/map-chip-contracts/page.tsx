// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useState } from "react";
import { MapFilterBar, MapFilterField, MapWorkspace } from "@kor-travel/ui/map-controls";
import { Button } from "@kor-travel/ui/button";
import { Input } from "@kor-travel/ui/input";

// ui 0.2.9 회귀 표면: 소비자(Transport·Map·PinVi 등)의 compact 다중 선택 combobox DOM을 그대로 흉내 낸다.
// coarse 포인터 작업면에서 칩 해제 버튼의 터치 영역이 44px인지, 데스크톱·작업면 밖 기본값은 그대로인지 잰다.
const OPTIONS = ["철도", "항공"];

function ChipCombobox({ id, testId }: { id: string; testId: string }) {
  const [value, setValue] = useState(OPTIONS);
  return <div data-testid={testId} data-slot="combobox-chips" className="kt-map-combobox flex min-w-0 items-center gap-1 rounded-md border">
    <div className="kt-map-selected-chips">{value.map((item) => <span key={item} data-slot="combobox-chip" className="inline-flex items-center gap-1 rounded-sm bg-secondary pl-1 text-secondary-foreground">
      <span className="min-w-0 truncate" title={item}>{item}</span>
      <Button variant="ghost" size="icon-xs" data-slot="combobox-chip-remove" aria-label={`${item} 선택 해제`}
        onClick={() => setValue((current) => current.filter((entry) => entry !== item))}>×</Button>
    </span>)}</div>
    <Input id={id} data-slot="combobox-chip-input" role="combobox" aria-expanded={false} aria-label={testId}
      className="min-w-0 flex-1 border-0 bg-transparent shadow-none" autoComplete="off" placeholder="추가 선택" />
  </div>;
}

export default function MapChipContracts() {
  return <main style={{ display: "grid", gap: 16, padding: 8 }}>
    <h1 style={{ fontSize: 16, margin: 0 }}>지도 필터 칩 해제 터치 영역</h1>
    <MapWorkspace style={{ minHeight: 120 }}>
      <MapFilterBar>
        <MapFilterField className="kt-map-kind-field" label="데이터 출처" htmlFor="workspace-source"><ChipCombobox id="workspace-source" testId="workspace-chips" /></MapFilterField>
      </MapFilterBar>
    </MapWorkspace>
    <MapFilterBar>
      <MapFilterField className="kt-map-kind-field" label="기존 출처" htmlFor="legacy-source"><ChipCombobox id="legacy-source" testId="legacy-chips" /></MapFilterField>
    </MapFilterBar>
  </main>;
}
