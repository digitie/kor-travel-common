// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useState } from "react";
import { useBackDismiss } from "./back-dismiss.js";

type RootProps = { open?: boolean; defaultOpen?: boolean; onOpenChange?: (open: boolean) => void };

/** Dialog, AlertDialog, Popover의 Root 속성에 뒤로 가기를 잇는다. 닫기 버튼과 같은 `onOpenChange(false)`로 전달한다. */
export function useBackDismissRoot<P extends RootProps>({ open: controlled, defaultOpen = false, onOpenChange, ...props }: P, enabled = true) {
  const [local, setLocal] = useState(defaultOpen);
  const open = controlled ?? local;
  const change = (next: boolean) => {
    if (controlled === undefined) setLocal(next);
    onOpenChange?.(next);
  };
  useBackDismiss({ open: open && enabled, onDismiss: () => change(false) });
  return { ...props, open, onOpenChange: change };
}
