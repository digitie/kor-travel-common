// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useState } from "react";
import { Button } from "@kor-travel/ui/button";
import { DagsterLogControls } from "@kor-travel/ui/dagster-workbench";

// ui 0.2.9 회귀 표면: outline·ghost 토글 버튼(aria-pressed)의 켜짐/꺼짐이 눈으로 구분되는지.
// 같은 조합을 light와 .dark 안에서 나란히 그리고, DagsterLogControls 토글은 실제로 눌러 본다.
function Surface({ scheme }: { scheme: "light" | "dark" }) {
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
  </section>;
}

export default function PressedContracts() {
  return <main style={{ display: "grid", gap: 16, padding: 8 }}>
    <h1 style={{ fontSize: 16, margin: 0 }}>토글 버튼 눌림 상태</h1>
    <Surface scheme="light" />
    <Surface scheme="dark" />
  </main>;
}
