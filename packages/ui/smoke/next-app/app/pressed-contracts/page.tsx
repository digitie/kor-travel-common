// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { PressedSurface } from "../pressed-surface";

export default function PressedContracts() {
  return <main style={{ display: "grid", gap: 16, padding: 8 }}>
    <h1 style={{ fontSize: 16, margin: 0 }}>토글 버튼 눌림 상태</h1>
    <PressedSurface scheme="light" />
    <PressedSurface scheme="dark" />
  </main>;
}
