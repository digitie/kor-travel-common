// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import type { ComponentType, ReactNode } from "react";

/** docs/architecture/ops-console.md §3.1 순서. 상세 화면은 부모 항목을 선택한다. */
export const OPS_NAV_ITEMS = [
  { view: "overview", label: "운영 개요", capability: "overview" },
  { view: "dagster", label: "Dagster 카탈로그", capability: "dagster" },
  { view: "failures", label: "실패 알림", capability: "failures" },
  { view: "schedules", label: "스케줄·센서", capability: "dagster" },
  { view: "datasets", label: "데이터셋 신선도", capability: "datasets" },
  { view: "resources", label: "자원·실시간 지표", capability: "resources" },
  { view: "calls", label: "API 호출", capability: "calls" },
  { view: "logs", label: "로그", capability: "logs" },
] as const;

export type OpsNavView = (typeof OPS_NAV_ITEMS)[number]["view"];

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
  const enabled = new Set(capabilities);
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
