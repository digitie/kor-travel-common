// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 이름이 정해진 관리자 메뉴 항목의 기본 아이콘. 앱끼리 같은 항목이 같은 모양으로 보이게 한 곳에 둔다.
import {
  Archive, Bell, Bot, CalendarClock, CalendarRange, ChartNoAxesCombined, Files, HeartPulse, History, House,
  KeyRound, LayoutDashboard, ListTree, Network, Plug, ScrollText, ServerCog, Settings, Workflow,
} from "lucide-react";
import type { ReactNode } from "react";

const ICONS = {
  home: House,
  overview: LayoutDashboard,
  dagster: Workflow,
  failures: Bell,
  schedules: CalendarClock,
  collections: CalendarRange,
  datasets: HeartPulse,
  resources: ChartNoAxesCombined,
  calls: Network,
  logs: ListTree,
  status: ServerCog,
  files: Files,
  backup: Archive,
  retention: History,
  settings: Settings,
  apiCheck: Plug,
  audit: ScrollText,
  credentials: KeyRound,
  mcp: Bot,
} as const;

/** 앱이 넘긴 아이콘을 먼저 쓴다. `undefined`면 기본 아이콘, `null`이면 아이콘을 두지 않는다. */
export function adminMenuIcon(key: keyof typeof ICONS, icon?: ReactNode): ReactNode {
  if (icon !== undefined) return icon;
  const Icon = ICONS[key];
  return <Icon aria-hidden="true" className="size-4" />;
}
