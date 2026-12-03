// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import "./media.css";
import { PressedSurface } from "../pressed-surface";

// OS 설정 dark(dark-media.css, class 없음)를 쓰는 소비자 구성. smoke는 colorScheme: "dark"로 연다.
export default function PressedMediaContracts() {
  return <main style={{ display: "grid", gap: 16, padding: 8 }}>
    <h1 style={{ fontSize: 16, margin: 0 }}>토글 버튼 눌림 상태(OS 설정)</h1>
    <PressedSurface scheme="media" />
  </main>;
}
