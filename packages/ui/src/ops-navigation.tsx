// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { adminMenuIcon } from "./admin-menu-icons.js";
import { sanitizeLocalPath } from "./navigation.js";
import { COLLECTION_PIPELINE_TITLE } from "./collection-pipeline.js";
import type { AppMenuGroup, AppMenuLinkItem } from "./app-menu.js";
import type { ComponentType, ReactNode } from "react";

/** docs/architecture/ops-console.md §3.1 순서. 상세 화면은 부모 항목을 선택한다. */
export const OPS_NAV_ITEMS = [
  { group: "pipeline", view: "overview", label: "운영 개요", capability: "overview" },
  { group: "pipeline", view: "dagster", label: "Dagster 카탈로그", capability: "dagster" },
  { group: "pipeline", view: "failures", label: "실패 알림", capability: "failures" },
  { group: "pipeline", view: "schedules", label: "스케줄·센서", capability: "dagster" },
  { group: "pipeline", view: "datasets", label: "데이터셋 신선도", capability: "datasets" },
  { group: "pipeline", view: "resources", label: "자원·실시간 지표", capability: "resources" },
  { group: "monitoring", view: "calls", label: "API 호출", capability: "calls" },
  { group: "monitoring", view: "logs", label: "로그·요청 타임라인", capability: "logs" },
] as const;

export type OpsNavView = (typeof OPS_NAV_ITEMS)[number]["view"];

/** 제공 기능 목록을 방어적으로 읽는다. 배열이 아니면 빈 목록(아무 화면도 열지 않음), 문자열이 아닌 값은 버린다. */
function capabilitySet(capabilities: unknown): ReadonlySet<string> {
  if (!Array.isArray(capabilities)) return new Set();
  return new Set(capabilities.filter((name): name is string => typeof name === "string"));
}

export function opsNavLabel(view: OpsNavView): string {
  return OPS_NAV_ITEMS.find(item => item.view === view)?.label ?? view;
}

export type OpsNavExtension = { href: string; label: string; active?: boolean };
export type OpsNavLinkProps = {
  href: string;
  children: ReactNode;
  "aria-current"?: "page";
  className: string;
};
export type OpsNavigationProps = {
  capabilities: readonly string[];
  /** job, run 등 상세 진입 시 연결된 주 화면의 view. */
  active: string;
  hrefFor: (view: OpsNavView) => string;
  /** 앱의 권한 검사를 거친 고유 링크. 중복 없는 내부 경로를 넘긴다. */
  extensions?: readonly OpsNavExtension[];
  linkComponent?: ComponentType<OpsNavLinkProps>;
};

/** 일반 링크로 동작한다. 경로와 라우터는 소비자가 소유한다. */
export function OpsNavigation({ capabilities, active, hrefFor, extensions = [], linkComponent }: OpsNavigationProps) {
  const Link = linkComponent ?? "a";
  const enabled = capabilitySet(capabilities);
  const items = OPS_NAV_ITEMS
    .filter(item => enabled.has(item.capability))
    .map(({ view, label }) => ({ label, href: hrefFor(view), active: active === view }));
  const links = [...items, ...extensions];
  if (!links.length) return null;
  const current = links.find(link => link.active);
  return (
    <nav aria-label="운영 콘솔 화면" data-slot="ops-navigation"
      className="mb-4 flex min-w-0 flex-wrap gap-1 border-b border-kt-border pb-2">
      {links.map(link => (
        <Link key={link.href} href={link.href} aria-current={link === current ? "page" : undefined}
          className="inline-flex min-h-11 min-w-0 max-w-full items-center rounded-kt-control px-3 py-2 text-kt-sm text-kt-text-secondary no-underline [overflow-wrap:anywhere] hover:bg-kt-surface-subtle focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-kt-focus aria-[current=page]:bg-kt-brand-tint aria-[current=page]:font-semibold aria-[current=page]:text-kt-text-primary">
          {link.label}
        </Link>
      ))}
    </nav>
  );
}

export type OpsMenuRoutes = Partial<Record<OpsNavView, string>>;

/** 수집 화면(`OpsCollectionsScreen`)의 메뉴 이름. 앱은 화면 제목에도 이 값을 쓴다. */
export const OPS_COLLECTIONS_LABEL = "수집 일정";

/** 앱 전용 링크 그룹(`ops-extensions`)의 기본 표시 이름. 앱은 `opsMenuGroups({ extensionsLabel })`로 바꾼다. */
export const OPS_EXTENSIONS_GROUP_LABEL = "운영 도구";

function routeKey(href: string) {
  if (!href || sanitizeLocalPath(href) !== href) return null;
  const url = new URL(href, "https://local.invalid");
  const keys = Array.from(url.searchParams.keys());
  if (new Set(keys).size !== keys.length) return null;
  url.searchParams.sort();
  return JSON.stringify([url.pathname.replace(/\/+$/, "") || "/", url.search]);
}

/** 권한과 경로가 모두 있는 화면만 표시한다. 확장 링크도 앱에서 권한을 확인한 뒤 넘긴다. */
export function opsMenuGroups({ capabilities, routes, extensions = [], extensionsLabel, failureCount, icons, collections }: {
  capabilities: readonly string[];
  routes: OpsMenuRoutes;
  extensions?: readonly AppMenuLinkItem[];
  /**
   * 앱 전용 링크 그룹의 표시 이름(예: "지도 데이터"). 비었거나 공백뿐이면 `OPS_EXTENSIONS_GROUP_LABEL`을 쓴다.
   * 짧은 명사구(2~6자 권장)로 쓰고 다른 그룹 이름과 겹치지 않게 한다(`buildAdminMenu`가 겹침을 거부한다).
   * 그룹 id `ops-extensions`는 바뀌지 않는다. 링크가 하나도 없으면 그룹 자체를 만들지 않는다.
   */
  extensionsLabel?: string;
  /** 조회 권한이 있는 미확인 실패 건수. 결측과 0은 배지를 붙이지 않는다. */
  failureCount?: number | null;
  /** 기본 아이콘을 바꿀 때만 넘긴다. `null`이면 그 항목에 아이콘을 두지 않는다. */
  icons?: Partial<Record<OpsNavView | "collections", ReactNode>>;
  /**
   * 수집 화면의 경로. 권한을 확인한 앱만 넘긴다. "스케줄·센서" 다음에 `수집 일정`으로 보인다.
   * 넘기지 않으면 항목이 없다. 같은 경로가 `extensions`에도 있으면 이 항목만 남는다.
   */
  collections?: string;
}): AppMenuGroup[] {
  const pipeline: AppMenuLinkItem[] = [];
  const monitoring: AppMenuLinkItem[] = [];
  const seen = new Set<string>();
  const enabled = capabilitySet(capabilities);
  const add = (href: string | undefined) => {
    const key = href ? routeKey(href) : null;
    if (!key || seen.has(key)) return false;
    seen.add(key);
    return true;
  };
  for (const { group, view, label, capability } of OPS_NAV_ITEMS) {
    const href = routes[view];
    if (view === "datasets" && collections && add(collections)) {
      pipeline.push({ id: "ops-collections", href: collections, label: OPS_COLLECTIONS_LABEL,
        icon: adminMenuIcon("collections", icons?.collections) });
    }
    if (!enabled.has(capability) || !href || !add(href)) continue;
    const items = group === "pipeline" ? pipeline : monitoring;
    items.push({
      id: "ops-" + view, href, label, exact: view === "overview", icon: adminMenuIcon(view, icons?.[view]),
      alertCount: view === "failures" ? failureCount ?? undefined : undefined,
    });
  }
  const ids = new Set<string>();
  const extra = extensions.filter(item => {
    const key = routeKey(item.href);
    if (!key || seen.has(key) || !item.id.trim() || item.id.startsWith("ops-") || ids.has(item.id)) return false;
    ids.add(item.id);
    seen.add(key);
    return true;
  });
  return [
    { id: "ops-pipeline", label: COLLECTION_PIPELINE_TITLE, items: pipeline },
    { id: "ops-monitoring", label: "모니터링", items: monitoring },
    { id: "ops-extensions", label: extensionsLabel?.trim() || OPS_EXTENSIONS_GROUP_LABEL, items: extra },
  ].filter(group => group.items.length > 0);
}

/** 현재 주소의 경로와 필수 쿼리를 함께 비교한다. 별도 상세 경로는 허용된 부모에만 연결한다. */
export function activeOpsMenuId(groups: readonly AppMenuGroup[], location: string,
  details: Partial<Record<OpsNavView, readonly string[]>> = {}): string | null {
  if (!routeKey(location)) return null;
  const current = new URL(location, "https://local.invalid");
  let best: { id: string; length: number; query: number } | undefined;
  for (const group of groups) for (const item of group.items) {
    if (!item.href || item.disabled) continue;
    const view = OPS_NAV_ITEMS.find(entry => "ops-" + entry.view === item.id)?.view;
    for (const route of [item.href, ...(view ? details[view] ?? [] : [])]) {
      if (!routeKey(route)) continue;
      const target = new URL(route, current.origin);
      const path = target.pathname.replace(/\/+$/, "") || "/";
      const here = current.pathname.replace(/\/+$/, "") || "/";
      if (current.origin !== target.origin || (here !== path && (item.exact || !here.startsWith(path + "/")))) continue;
      const query = target.searchParams.size;
      if (Array.from(target.searchParams).some(([k, v]) => current.searchParams.get(k) !== v)) continue;
      if (!best || path.length > best.length || (path.length === best.length && query > best.query)) {
        best = { id: item.id, length: path.length, query };
      }
    }
  }
  return best?.id ?? null;
}
