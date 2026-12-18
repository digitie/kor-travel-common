// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
// identity 응답(`GET /v1/admin/me` 등)의 역할을 한 곳에서 읽고, 형식이 틀리면 최소 권한 + 안내로 셸을 유지한다(AC-17).
import * as React from "react";

import { AdminButton } from "./admin-feedback.js";
import {
  parseAdminIdentity,
  reportAdminRolesIssue,
  type AdminRolesIssueEvent,
  type AdminRolesStatus,
  type ParseAdminRolesOptions,
  type ParsedAdminRoles,
} from "./admin-identity.js";
import { cn } from "./utils.js";

/** `useAdminRoles`의 결과. 응답을 아직 받지 못했으면 `pending`(역할 없음, 안내·경고 없음)이다. */
export type AdminRolesState =
  | ParsedAdminRoles
  | { readonly roles: readonly string[]; readonly status: "pending"; readonly issues: readonly []; readonly dropped: 0 };

const PENDING: AdminRolesState = { roles: [], status: "pending", issues: [], dropped: 0 };

export interface UseAdminRolesOptions extends ParseAdminRolesOptions {
  /** 형식 오류·모르는 역할을 앱 지표·이벤트로 보내는 훅. 응답이 바뀔 때 한 번 부른다. 응답 내용은 받지 않는다. */
  onIssue?: (event: AdminRolesIssueEvent) => void;
}

/**
 * 성공(2xx) identity 응답 본문을 읽어 역할 상태를 돌려준다. 로딩 중에는 `undefined`를 넘긴다(`pending`).
 * 401(로그인으로 이동)·403(접근 거부 화면)은 이 훅에 넘기지 않는다 — 앱의 기존 처리 그대로다.
 * 형식이 틀리면 역할은 빈 집합이고 `console.warn`(페이지에서 한 번)과 `onIssue`로 알린다.
 */
export function useAdminRoles(body: unknown, options: UseAdminRolesOptions = {}): AdminRolesState {
  const { appRoles, onIssue } = options;
  const appKey = appRoles ? JSON.stringify(appRoles) : "";
  // appRoles 배열은 렌더마다 새로 만들어도 내용이 같으면 다시 해석하지 않는다.
  const parsed = React.useMemo<AdminRolesState>(
    () => body === undefined ? PENDING : parseAdminIdentity(body, { appRoles: appKey ? JSON.parse(appKey) as string[] : undefined }),
    [body, appKey],
  );
  const report = React.useEffectEvent((value: ParsedAdminRoles) => reportAdminRolesIssue(value, onIssue));
  React.useEffect(() => {
    if (parsed.status !== "pending" && parsed.status !== "ok") report(parsed);
  }, [parsed]);
  return parsed;
}

export interface AdminRolesNoticeProps {
  /** `useAdminRoles().status` 또는 `parseAdminRoles().status`. `malformed`일 때만 보인다. */
  status: AdminRolesStatus | "pending";
  /** identity 응답을 다시 받는다(react-query `refetch` 등). */
  onRetry: () => void;
  /** 다시 받는 중이면 버튼을 잠근다. 초점은 버튼에 남는다(`aria-disabled`). */
  retrying?: boolean;
  testId?: string;
  className?: string;
}

/** 역할 응답 형식이 틀렸을 때 셸 본문 위에 두는 안내. 셸·로그아웃·읽기 전용 홈은 그대로 둔다. */
export function AdminRolesNotice({ status, onRetry, retrying = false, testId, className }: AdminRolesNoticeProps) {
  if (status !== "malformed") return null;
  return (
    <div role="alert" data-slot="admin-roles-notice" data-testid={testId}
      className={cn("flex flex-wrap items-center gap-x-3 gap-y-2 rounded-kt-control border border-kt-border bg-kt-warning-tint px-3 py-2 text-kt-sm text-kt-text-primary", className)}>
      <p data-slot="admin-roles-notice-message" className="m-0 min-w-0 flex-1 break-keep">
        권한 정보를 받지 못했습니다. 다시 로그인하거나 관리자에게 문의하세요.
      </p>
      <AdminButton type="button" variant="outline" loading={retrying} onClick={onRetry}
        data-slot="admin-roles-notice-retry">
        다시 시도
      </AdminButton>
    </div>
  );
}
