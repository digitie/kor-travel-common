// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import type { ReactNode } from "react";
import { ADMIN_RAIL_TONE_CLASS, adminRailSurface } from "./admin-rail-tone.js";
import type { AdminRailService } from "./admin-rail-tone.js";

/** 로그인 전 화면의 메뉴 자리. PC는 왼쪽, 좁은 화면은 위쪽 띠다. 로그인하면 같은 자리에 메뉴가 나타난다. */
export function AdminLoginRail({ service, brand }: { service: AdminRailService; brand: ReactNode }) {
  return <div data-slot="admin-login-rail" {...adminRailSurface(service)}
    className={`${ADMIN_RAIL_TONE_CLASS} shrink-0 border-kt-border pt-[env(safe-area-inset-top)] pr-[env(safe-area-inset-right)] pl-[env(safe-area-inset-left)] lg:w-64 lg:border-r lg:pr-0`}>
    <p data-slot="login-brand" className="flex min-h-14 min-w-0 items-center border-b border-kt-border px-5 py-2 text-kt-md font-semibold [overflow-wrap:anywhere] lg:min-h-12 lg:text-kt-sm">{brand}</p>
  </div>;
}
