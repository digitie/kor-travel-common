// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useState } from "react";
import { BasemapNotice } from "@kor-travel/ui/map-engine";

/** 지도 자리에는 색만 칠한다. 안내가 지도를 얼마나 가리는지, 단추가 눌리는지 본다. */
export default function Page() {
  const [open, setOpen] = useState(true);
  const [tries, setTries] = useState(0);
  return <main className="p-4">
    <div className="relative h-90 bg-kt-surface-muted" role="region" aria-label="지도">
      {open && <BasemapNotice onRetry={() => setTries(tries + 1)} onDismiss={() => setOpen(false)} />}
    </div>
    <p>다시 시도 {tries}번</p>
  </main>;
}
