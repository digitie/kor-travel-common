// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

export { AdminLoginPage, LoginForm } from "./login-form.js";
export type { AdminLoginPageProps, AdminLoginResult, LoginFormProps, LoginCredentials, LoginSubmission } from "./login-form.js";
export { LoginError } from "./login-error.js";
export type { LoginErrorProps } from "./login-error.js";
export { LoginStatus } from "./login-status.js";
export type { LoginStatusProps } from "./login-status.js";
export { AppMenu } from "./app-menu.js";
export type { AppMenuProps, AppMenuGroup, AppMenuItem, AppMenuLinkItem, AppMenuActionItem, AppMenuLinkProps, AppMenuOrientation, AppMenuLayout } from "./app-menu.js";
export { AdminShell, AdminTopBar, AdminPageTitle, formatAdminTitle } from "./admin-shell.js";
export type { AdminShellProps, AdminShellLabels, AdminShellSlotState, AdminTopBarProps, AdminPageTitleProps, AdminTitleContent } from "./admin-shell.js";
export { ADMIN_RAIL_TONE_CLASS } from "./admin-shell.js";
export type { AdminRailService, AdminRailTone } from "./admin-shell.js";
export {
  AdminIdentity, ADMIN_ROLE, ADMIN_BASELINE_ROLES, ADMIN_ROLE_LABELS, ADMIN_ROLES_MAX, adminIdentityRoles,
  hasAdminRole, parseAdminIdentity, parseAdminRoles, readAdminIdentityResponse, reportAdminRolesIssue,
} from "./admin-identity.js";
export type {
  AdminIdentityProps, AdminIdentityRole, AdminBaselineRole, AdminIdentityResult, AdminRolesInput, AdminRolesIssue,
  AdminRolesIssueEvent, AdminRolesStatus, ParseAdminRolesOptions, ParsedAdminRoles,
} from "./admin-identity.js";
export { AdminRolesNotice, useAdminRoles } from "./admin-roles-notice.js";
export type { AdminRolesNoticeProps, AdminRolesState, UseAdminRolesOptions } from "./admin-roles-notice.js";
export { adminHomeItem, buildAdminMenu, ADMIN_HOME_MENU_LABEL, ADMIN_SECURITY_MENU_LABELS, ADMIN_SYSTEM_MENU_LABELS, ADMIN_SYSTEM_GROUP_LABEL } from "./admin-menu.js";
export type { AdminMenuSections, AdminSecurityMenuKey, AdminSystemMenuItem, AdminSystemMenuKey } from "./admin-menu.js";
export { sanitizeLocalPath, getActiveMenuItemId } from "./navigation.js";
export type { MenuRoute } from "./navigation.js";
export { getLoginErrorMessage } from "./login-messages.js";
export { DagsterOperations } from "./dagster-operations.js";
export type { DagsterOperationsProps } from "./dagster-operations.js";
export type { DagsterSnapshot, DagsterRun, DagsterRepository, DagsterSchedule } from "./dagster-model.js";
