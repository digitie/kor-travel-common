// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
// identity 응답(`GET /v1/admin/me` 등)의 역할을 한 곳에서 읽고, 형식이 틀리면 최소 권한 + 안내로 셸을 유지한다(AC-17).
import * as React from "react";

import { AdminAlert, AdminButton, AlertActions } from "./admin-feedback.js";
import { AlertDescription } from "./alert.js";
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
  /** 형식 오류·모르는 역할을 앱 지표·이벤트로 보내는 훅. 해석 결과가 바뀔 때 한 번 부른다. 응답 내용은 받지 않는다. */
  onIssue?: (event: AdminRolesIssueEvent) => void;
  /** 성공 응답에서만 보고할 때 사용한다. false여도 역할 해석·안내·콘솔 경고는 그대로다. */
  reportEnabled?: boolean;
  /**
   * 응답을 아직 받지 못했는지(react-query `isPending` 등). 넘기면 이 값으로 `pending`을 정한다. 넘기지 않으면 본문이
   * `undefined`일 때만 `pending`이다 — `data ?? null`처럼 로딩 중에 `null`을 넘기면 형식 오류로 보인다.
   */
  pending?: boolean;
}

/**
 * 성공(2xx) identity 응답 본문(봉투를 벗긴 `{roles, …}`)을 읽어 역할 상태를 돌려준다. 로딩 중이면 `pending`(역할 없음,
 * 안내·경고 없음)이다. 401(로그인으로 이동)·403(접근 거부 화면)·5xx·연결 실패는 이 훅에 넘기지 않는다 — 앱의 기존 처리
 * 그대로다. 형식이 틀리면 역할은 빈 집합이고 `console.warn`(페이지에서 한 번)과 `onIssue`로 알린다. 개발 모드
 * StrictMode에서는 effect가 두 번 돌아 `onIssue`도 두 번 불릴 수 있다.
 */
export function useAdminRoles(body: unknown, options: UseAdminRolesOptions = {}): AdminRolesState {
  const { appRoles, onIssue, pending, reportEnabled = true } = options;
  const appKey = appRoles ? JSON.stringify(appRoles) : "";
  const waiting = pending ?? body === undefined;
  // appRoles 배열은 렌더마다 새로 만들어도 내용이 같으면 다시 해석하지 않는다.
  const parsed = React.useMemo<AdminRolesState>(
    () => waiting ? PENDING : parseAdminIdentity(body, { appRoles: appKey ? JSON.parse(appKey) as string[] : undefined }),
    [waiting, body, appKey],
  );
  const report = React.useEffectEvent(() => {
    if (parsed.status !== "pending" && parsed.status !== "ok") reportAdminRolesIssue(parsed, reportEnabled ? onIssue : undefined);
  });
  // 본문 객체를 렌더마다 새로 만들어도(`data ?? {}`) 해석 결과가 같으면 다시 알리지 않는다.
  const signature = `${parsed.status}:${parsed.issues.join(",")}:${parsed.dropped}`;
  // 실패 뒤 성공 본문도 같은 형식 오류일 수 있으므로 허용 전환을 별도로 관찰한다.
  React.useEffect(() => {
    report();
  }, [signature, reportEnabled]);
  return parsed;
}

export interface AdminRolesNoticeProps {
  /** `useAdminRoles().status` 또는 `parseAdminRoles().status`. `malformed`일 때만 보인다. */
  status: AdminRolesStatus | "pending";
  /** identity 응답을 다시 받는다(react-query `refetch` 등). */
  onRetry: () => void;
  /** 다시 받는 중이면 버튼을 잠근다. 초점은 버튼에 남는다(`aria-disabled`). 끝났는데도 형식 오류면 다시 알린다. */
  retrying?: boolean;
  /**
   * 다시 시도가 성공해 안내가 사라질 때 초점을 옮길 곳. 안내 안에 초점이 있었을 때만 옮긴다.
   * 기본은 `AdminShell` 본문(`main[data-slot=admin-shell-main]`, 없으면 첫 `main`)이다.
   */
  returnFocusTo?: () => HTMLElement | null;
  testId?: string;
  className?: string;
}

function defaultFocusTarget(): HTMLElement | null {
  return document.querySelector<HTMLElement>("main[data-slot=admin-shell-main]") ?? document.querySelector<HTMLElement>("main");
}

/** 역할 응답 형식이 틀렸을 때 셸 본문 위에 두는 안내. 셸·로그아웃·읽기 전용 홈은 그대로 둔다. */
export function AdminRolesNotice({ status, onRetry, retrying = false, returnFocusTo, testId, className }: AdminRolesNoticeProps) {
  const shown = status === "malformed";
  const focusInside = React.useRef(false);
  const [previous, setPrevious] = React.useState({ retrying, shown });
  const [failedAgain, setFailedAgain] = React.useState(false);
  if (previous.retrying !== retrying || previous.shown !== shown) {
    // 다시 받기가 끝났는데도 형식 오류면 같은 문구가 그대로라 아무 일도 없던 것처럼 보이지 않게 따로 알린다.
    setFailedAgain(previous.retrying && !retrying && shown);
    setPrevious({ retrying, shown });
  }
  const restoreFocus = React.useEffectEvent(() => {
    if (!focusInside.current) return;
    focusInside.current = false;
    const target = (returnFocusTo ?? defaultFocusTarget)();
    if (!target) return;
    if (!target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1");
    target.focus();
  });
  React.useEffect(() => {
    if (!shown) restoreFocus();
  }, [shown]);
  if (!shown) return null;
  return (
    <>
      <AdminAlert variant="warning" role="alert" data-slot="admin-roles-notice" data-testid={testId} className={cn("text-kt-sm", className)}
        onFocusCapture={() => { focusInside.current = true; }}
        onBlurCapture={event => {
          if (!event.currentTarget.contains(event.relatedTarget as Node | null)) focusInside.current = false;
        }}>
        <AlertDescription data-slot="admin-roles-notice-message" className="break-keep text-kt-text-primary">
          권한 정보를 받지 못했습니다. 다시 로그인하거나 관리자에게 문의하세요.
        </AlertDescription>
        <AlertActions>
          <AdminButton type="button" variant="outline" size="lg" loading={retrying} onClick={onRetry}
            data-slot="admin-roles-notice-retry">
            다시 시도
          </AdminButton>
        </AlertActions>
      </AdminAlert>
      {/* alert 밖에 두어 재시도 결과만 polite로 읽히게 한다(alert 전체를 다시 읽지 않게). */}
      <p data-slot="admin-roles-notice-status" aria-live="polite" className="m-0 mt-1 text-kt-xs text-kt-text-secondary empty:hidden">
        {failedAgain ? "다시 확인했지만 권한 정보를 받지 못했습니다." : ""}
      </p>
    </>
  );
}
