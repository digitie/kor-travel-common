// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 관리자 주 메뉴의 공통 그룹 순서와 시스템 항목 이름. 경로·권한·아이콘은 앱이 정한다.
import type { AppMenuGroup, AppMenuItem, AppMenuLinkItem } from "./app-menu.js";

/** 시스템 그룹의 표준 항목 이름. 이 순서대로 놓는다. */
export const ADMIN_SYSTEM_MENU_LABELS = {
  files: "파일 관리",
  backup: "백업",
  settings: "설정",
  apiCheck: "API 점검",
} as const;

export type AdminSystemMenuKey = keyof typeof ADMIN_SYSTEM_MENU_LABELS;
export const ADMIN_SYSTEM_GROUP_LABEL = "시스템";

/** 표준 이름을 쓰는 시스템 항목. 라벨은 helper가 채운다. */
export type AdminSystemMenuItem = Omit<AppMenuLinkItem, "label">;

export interface AdminMenuSections {
  /** 맨 위 이름 없는 그룹(대시보드 등). */
  home?: readonly AppMenuItem[];
  /** 앱 도메인 그룹. 앱이 정한 순서를 유지한다. */
  domains?: readonly AppMenuGroup[];
  /** `opsMenuGroups()`의 결과. 수집 파이프라인 → 모니터링 → 앱 전용 링크(`ops-extensions`) 순으로 정렬한다. */
  ops?: readonly AppMenuGroup[];
  system?: Partial<Record<AdminSystemMenuKey, AdminSystemMenuItem>> & {
    /** 개발 전용 도구 등 표준 밖 항목. 시스템 그룹 맨 끝에 둔다. */
    extra?: readonly AppMenuItem[];
  };
}

const OPS_ORDER = ["ops-pipeline", "ops-monitoring", "ops-extensions"];
const RESERVED = new Set(["home", "system", ...OPS_ORDER]);

/**
 * 홈 → 도메인 → 수집 파이프라인 → 모니터링 → 앱 전용 링크 → 시스템 순의 메뉴 그룹을 만든다. 빈 그룹은 뺀다.
 * 예약 id·중복 id·겹치는 그룹 이름·외부 ops 그룹은 개발자 오류로 보고 예외를 던진다. 메뉴 정의는 모듈 상수나 시험에서 확인한다.
 */
export function buildAdminMenu({ home = [], domains = [], ops = [], system = {} }: AdminMenuSections): AppMenuGroup[] {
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
    if (item) systemItems.push({ ...item, label: ADMIN_SYSTEM_MENU_LABELS[key] });
  }
  systemItems.push(...extra);
  const groups: AppMenuGroup[] = [
    { id: "home", items: home },
    ...domains,
    ...orderedOps,
    { id: "system", label: ADMIN_SYSTEM_GROUP_LABEL, items: systemItems },
  ];
  const result = groups.filter(group => group.items.length > 0);
  const labels = result.flatMap(group => group.label?.trim() ? [group.label.trim()] : []);
  const sameLabel = labels.find((label, index) => labels.indexOf(label) !== index);
  if (sameLabel) throw new Error(`buildAdminMenu: 그룹 이름 '${sameLabel}'이 겹칩니다. 메뉴 목록의 접근 가능한 이름이 같아집니다.`);
  const ids = result.flatMap(group => group.items.map(item => item.id));
  const duplicate = ids.find((id, index) => ids.indexOf(id) !== index);
  if (duplicate) throw new Error(`buildAdminMenu: 메뉴 항목 id '${duplicate}'가 중복됩니다.`);
  return result;
}
