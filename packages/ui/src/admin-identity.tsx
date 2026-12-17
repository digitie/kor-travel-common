// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 관리자 rail 하단의 계정·권한 표시. 코드 복사 없이 PinVi 화면 동작(역할 표시·이메일 title)만 참고했다.
import { UserRoundIcon } from "lucide-react";

import { cn } from "./utils.js";

export interface AdminIdentityRole {
  /** 앱의 역할 키(표시하지 않는다). */
  key: string;
  /** 화면에 보일 한국어 라벨. 예: "관리자", "운영자". */
  label: string;
}

/** 공통 기준 역할(낮은 권한부터). Python `kortravelcommon.admin_roles.BASELINE_ROLES`와 같다. */
export const ADMIN_BASELINE_ROLES = ["viewer", "operator", "admin"] as const;
export type AdminBaselineRole = (typeof ADMIN_BASELINE_ROLES)[number];

/** 기준 역할의 표시 라벨. Python `ROLE_LABELS`와 같다. */
export const ADMIN_ROLE_LABELS: Readonly<Record<AdminBaselineRole, string>> = {
  viewer: "조회자",
  operator: "운영자",
  admin: "관리자",
};

/** 역할 키 목록을 표시용 `{key, label}`로 바꾼다. 기준 역할 순서 뒤에 앱 역할을 이름순으로 두고 라벨이 없으면 키를 쓴다. */
export function adminIdentityRoles(keys: readonly string[], extraLabels: Readonly<Record<string, string>> = {}): AdminIdentityRole[] {
  const labels: Record<string, string> = { ...ADMIN_ROLE_LABELS, ...extraLabels };
  const unique = Array.from(new Set(keys.map(key => key.trim()).filter(Boolean)));
  const baseline: readonly string[] = ADMIN_BASELINE_ROLES;
  const ordered = [
    ...baseline.filter(key => unique.includes(key)),
    ...unique.filter(key => !baseline.includes(key)).sort(),
  ];
  return ordered.map(key => ({ key, label: labels[key] ?? key }));
}

/** 역할 모델을 아직 넣지 않은 앱(단일 관리자 계정·프록시 actor)의 과도기 표시. */
export const ADMIN_ROLE: AdminIdentityRole = { key: "admin", label: ADMIN_ROLE_LABELS.admin };

export interface AdminIdentityProps {
  /** 표시 이름(없으면 email, 둘 다 없으면 "관리자 계정"). */
  name?: string | null;
  email?: string | null;
  roles: readonly AdminIdentityRole[];
  /** AdminShell의 접힌 rail이면 아이콘만 남기고 이름·권한은 title과 sr-only로 제공한다. */
  collapsed?: boolean;
  testId?: string;
  className?: string;
}

/** rail 하단의 로그인 계정과 권한. 역할이 없으면 "권한 없음"으로 표시한다. */
export function AdminIdentity({ name, email, roles, collapsed = false, testId, className }: AdminIdentityProps) {
  const who = name?.trim() || email?.trim() || "관리자 계정";
  const labels = Array.from(new Set(roles.map(role => role.label.trim()).filter(Boolean)));
  const roleText = labels.length ? labels.join(", ") : "권한 없음";
  const summary = `${who} · 권한: ${roleText}`;
  const mail = email?.trim();
  return (
    <div data-slot="admin-identity" data-testid={testId} data-collapsed={collapsed ? "true" : undefined}
      title={collapsed ? summary : mail && mail !== who ? mail : undefined}
      className={cn("flex min-h-11 min-w-0 items-center gap-2.5 rounded-kt-control text-kt-text-primary",
        collapsed ? "justify-center px-0" : "px-3", className)}>
      <UserRoundIcon aria-hidden="true" className="size-4 shrink-0 text-kt-icon" />
      {collapsed ? <span className="sr-only">{summary}</span> : (
        <div className="min-w-0 flex-1">
          <p data-slot="admin-identity-name" className="m-0 truncate text-kt-xs font-semibold">{who}</p>
          <p data-slot="admin-identity-roles" className="m-0 truncate text-kt-2xs text-kt-text-secondary">
            <span className="sr-only">권한: </span>{roleText}
          </p>
        </div>
      )}
    </div>
  );
}
