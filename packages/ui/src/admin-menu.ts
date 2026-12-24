// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 관리자 주 메뉴의 공통 그룹 순서와 표준 항목의 이름·기본 아이콘. 경로와 권한은 앱이 정한다.
import { adminMenuIcon } from "./admin-menu-icons.js";
import type { AppMenuGroup, AppMenuItem, AppMenuLinkItem } from "./app-menu.js";

/** 관리 화면의 첫 메뉴 이름. 화면 제목에도 이 값을 쓴다. */
export const ADMIN_HOME_MENU_LABEL = "홈";

/** 시스템 그룹의 표준 항목 이름. 이 순서대로 놓는다. */
export const ADMIN_SYSTEM_MENU_LABELS = {
  status: "시스템 상태",
  files: "파일 관리",
  backup: "백업",
  retention: "보존 정책",
  settings: "설정",
  apiCheck: "API 점검",
} as const;

export const ADMIN_SECURITY_MENU_LABELS = {
  audit: "로그인·관리자 감사",
  credentials: "비밀번호·키",
  mcp: "MCP 토큰",
} as const;
export type AdminSecurityMenuKey = keyof typeof ADMIN_SECURITY_MENU_LABELS;
export type AdminSystemMenuKey = keyof typeof ADMIN_SYSTEM_MENU_LABELS;
export const ADMIN_SYSTEM_GROUP_LABEL = "시스템";

/** 표준 이름을 쓰는 항목. 이름은 helper가 채운다. `icon`을 생략하면 기본 아이콘, `null`이면 아이콘이 없다. */
export type AdminSystemMenuItem = Omit<AppMenuLinkItem, "label">;

/** 첫 메뉴 항목. 이름과 아이콘을 앱끼리 같게 하고, 하위 주소에서는 선택하지 않는다. */
export function adminHomeItem(item: AdminSystemMenuItem): AppMenuLinkItem {
  return { ...item, exact: item.exact ?? true, label: ADMIN_HOME_MENU_LABEL, icon: adminMenuIcon("home", item.icon) };
}

export interface AdminMenuSections {
  /** 맨 위 이름 없는 그룹. `adminHomeItem()`으로 만든 항목을 넣는다. */
  home?: readonly AppMenuItem[];
  /** 앱 도메인 그룹. 앱이 정한 순서를 유지한다. */
  domains?: readonly AppMenuGroup[];
  /** `opsMenuGroups()`의 결과. 수집 파이프라인 → 모니터링 → 앱 전용 링크(`ops-extensions`) 순으로 정렬한다. */
  ops?: readonly AppMenuGroup[];
  security?: Partial<Record<AdminSecurityMenuKey, AdminSystemMenuItem>>;
  system?: Partial<Record<AdminSystemMenuKey, AdminSystemMenuItem>> & {
    /** 개발 전용 도구 등 표준 밖 항목. 시스템 그룹 맨 끝에 둔다. */
    extra?: readonly AppMenuItem[];
  };
}

const OPS_ORDER = ["ops-pipeline", "ops-monitoring", "ops-extensions"];
const RESERVED = new Set(["home", "system", "admin-security", ...OPS_ORDER]);

declare const process: { env: { NODE_ENV?: string } } | undefined;

function isProductionBuild(): boolean {
  // 번들러가 상수로 바꾼다. process가 없는 브라우저는 운영으로 본다(사용자 화면에서 throw하지 않는다).
  return typeof process === "undefined" || process.env.NODE_ENV === "production";
}

const reportedLabels = new Set<string>();

/**
 * 겹치는 그룹 이름은 메뉴 목록의 접근 가능한 이름을 같게 만든다. 개발·시험에서는 던져 바로 고치게 하고,
 * 운영에서는 이름표 실수로 관리 셸 전체를 멈추지 않는다 — 한 번 `console.error`로 알리고 뒤에 오는
 * 그룹 이름에 그룹 id를 덧붙여(`이름 (id)`) 화면 낭독기가 구별하게 한 채 그린다.
 */
function distinctGroupLabels(groups: AppMenuGroup[], production = isProductionBuild()): AppMenuGroup[] {
  const seen = new Set<string>();
  return groups.map(group => {
    const label = group.label?.trim();
    if (!label) return group;
    if (!seen.has(label)) {
      seen.add(label);
      return group;
    }
    const message = `buildAdminMenu: 그룹 이름 '${label}'이 겹칩니다. 메뉴 목록의 접근 가능한 이름이 같아집니다.`;
    if (!production) throw new Error(message);
    if (!reportedLabels.has(label)) {
      reportedLabels.add(label);
      console.error(`${message} 운영에서는 그룹 id를 덧붙여 그립니다(${group.id}).`);
    }
    return { ...group, label: `${label} (${group.id})` };
  });
}

/**
 * 홈 → 도메인 → 수집 파이프라인 → 모니터링 → 앱 전용 링크 → 시스템 → 보안·감사 순의 메뉴 그룹을 만든다. 빈 그룹은 뺀다.
 * 예약 id·중복 id·외부 ops 그룹은 개발자 오류로 보고 예외를 던진다. 겹치는 그룹 이름은 개발·시험(`NODE_ENV !== "production"`)에서만
 * 던지고, 운영에서는 `console.error` 한 번과 함께 그룹 id를 덧붙여 그린다. 메뉴 정의는 모듈 상수나 시험에서 확인한다.
 */
export function buildAdminMenu({ home = [], domains = [], ops = [], system = {}, security = {} }: AdminMenuSections): AppMenuGroup[] {
  const domainIds = new Set<string>();
  for (const group of domains) {
    if (RESERVED.has(group.id)) throw new Error(`buildAdminMenu: 도메인 그룹 id '${group.id}'는 예약어입니다.`);
    if (domainIds.has(group.id)) throw new Error(`buildAdminMenu: 도메인 그룹 id '${group.id}'가 중복됩니다.`);
    domainIds.add(group.id);
  }
  const orderedOps = OPS_ORDER.flatMap(id => ops.filter(group => group.id === id));
  const unknownOps = ops.filter(group => !OPS_ORDER.includes(group.id));
  if (unknownOps.length) throw new Error("buildAdminMenu: ops에는 opsMenuGroups()의 그룹만 넣습니다.");
  const { extra = [], ...standard } = system;
  const systemItems: AppMenuItem[] = [];
  for (const key of Object.keys(ADMIN_SYSTEM_MENU_LABELS) as AdminSystemMenuKey[]) {
    const item = standard[key];
    if (item) systemItems.push({ ...item, label: ADMIN_SYSTEM_MENU_LABELS[key], icon: adminMenuIcon(key, item.icon) });
  }
  systemItems.push(...extra);
  const securityItems = (Object.keys(ADMIN_SECURITY_MENU_LABELS) as AdminSecurityMenuKey[]).flatMap(key => {
    const item = security[key];
    return item ? [{ ...item, label: ADMIN_SECURITY_MENU_LABELS[key], icon: adminMenuIcon(key, item.icon) }] : [];
  });
  const groups: AppMenuGroup[] = [
    { id: "home", items: home },
    ...domains,
    ...orderedOps,
    { id: "system", label: ADMIN_SYSTEM_GROUP_LABEL, items: systemItems },
    { id: "admin-security", label: "보안·감사", items: securityItems },
  ];
  const result = distinctGroupLabels(groups.filter(group => group.items.length > 0));
  const ids = result.flatMap(group => group.items.map(item => item.id));
  const duplicate = ids.find((id, index) => ids.indexOf(id) !== index);
  if (duplicate) throw new Error(`buildAdminMenu: 메뉴 항목 id '${duplicate}'가 중복됩니다.`);
  return result;
}
