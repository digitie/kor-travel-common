// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import type { ReactNode } from "react";
import { BackDismissRoot } from "@kor-travel/ui/back-dismiss";
import { Mismatch } from "../screens";

export default function Layout({ children }: { children: ReactNode }) {
  return <><BackDismissRoot /><Mismatch />{children}</>;
}
