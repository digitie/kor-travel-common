// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { createContext, use, useMemo, useState, type ReactNode } from "react";

type Progress = { pending: boolean; status: string | null };
type Shared = readonly [Readonly<Record<string, Progress>>, (actionId: string, next: Progress) => void];

const IDLE: Progress = { pending: false, status: null };
const SharedProgress = createContext<Shared | null>(null);

/** 같은 동작의 확정 단추를 폭에 따라 다른 자리에 하나씩 보일 때 감싼다. 처리하는 도중에 자리가 바뀌어도 진행 표시와 결과가 보이는 쪽에 있다. */
export function ResolveProgressProvider({ children }: { children: ReactNode }) {
  const [all, setAll] = useState<Shared[0]>({});
  const value = useMemo<Shared>(() => [all, (actionId, next) => setAll((before) => ({ ...before, [actionId]: next }))], [all]);
  return <SharedProgress value={value}>{children}</SharedProgress>;
}

/** 확정 요청의 진행과 결과. 감싸지 않은 단추는 자기 것만 갖는다. */
export function useResolveProgress(actionId: string): readonly [Progress, (next: Progress) => void] {
  const [own, setOwn] = useState(IDLE);
  const shared = use(SharedProgress);
  return shared ? [shared[0][actionId] ?? IDLE, (next) => shared[1](actionId, next)] : [own, setOwn];
}
