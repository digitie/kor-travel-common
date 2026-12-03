// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useState } from "react";
import { Button } from "@kor-travel/ui/button";
import { DagsterLogControls } from "@kor-travel/ui/dagster-workbench";
import { MapKindFilter } from "@kor-travel/ui/map-controls";

// ui 0.2.9 회귀 표면: outline·ghost 토글 버튼(aria-pressed)과 지도 종류 필터의 켜짐/꺼짐이 눈으로 구분되는지.
// scheme="dark"는 .dark class, "media"는 OS 설정(dark-media.css)을 따른다. DagsterLogControls 토글은 실제로 눌러 본다.
const KINDS = [{ value: "on", label: "켜진 종류" }, { value: "off", label: "꺼진 종류" }];

export function PressedSurface({ scheme }: { scheme: "light" | "dark" | "media" }) {
  const [errorsOnly, setErrorsOnly] = useState(false);
  return <section data-testid={scheme} className={(scheme === "dark" ? "dark " : "") + "bg-background text-foreground"}
    style={{ display: "grid", gap: 8, padding: 12 }}>
    <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
      <Button variant="outline" size="sm" aria-pressed={false} data-testid="outline-off">꺼짐</Button>
      <Button variant="outline" size="sm" aria-pressed data-testid="outline-on">켜짐</Button>
      <Button variant="ghost" size="sm" aria-pressed={false} data-testid="ghost-off">꺼짐</Button>
      <Button variant="ghost" size="sm" aria-pressed data-testid="ghost-on">켜짐</Button>
    </div>
    <div data-testid="log-controls"><DagsterLogControls errorsOnly={errorsOnly} onFilter={setErrorsOnly} onNextPage={() => undefined} /></div>
    <MapKindFilter options={KINDS} value={["on"]} onToggle={() => undefined} testId="kinds" />
  </section>;
}
