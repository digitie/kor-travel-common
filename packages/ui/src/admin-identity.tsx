// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 관리자 rail 하단의 계정·권한 표시. 코드 복사 없이 PinVi 화면 동작(역할 표시·이메일 title)만 참고했다.
import { UserRoundIcon } from "lucide-react";

import { ADMIN_ROLES_ISSUES, type AdminRolesIssue } from "./admin-roles-issues.js";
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

/** 역할 이름 형식. Python `admin_roles._ROLE`과 같다(ASCII 소문자로 시작, 64자 이하). */
const ROLE_NAME = /^[a-z][a-z0-9_]{0,63}$/;
const BASELINE_RANK: ReadonlyMap<string, number> = new Map(ADMIN_BASELINE_ROLES.map((role, index) => [role, index]));
/** identity 응답의 역할 목록 길이 상한. 넘으면 일부만 믿지 않고 응답 전체를 형식 오류로 본다. */
export const ADMIN_ROLES_MAX = 64;

/**
 * identity 응답 역할의 해석 결과.
 * - `ok`: 형식이 맞고 모든 값을 알아봤다(빈 목록도 `ok` — 서버가 "권한 없음"이라고 말한 것이다).
 * - `partial`: 모르는 역할 문자열을 버리고 아는 역할만 남겼다.
 * - `malformed`: 역할이 없거나(`missing`) 배열이 아니거나(`not-array`) 문자열이 아닌 값이 섞였거나(`invalid-entry`)
 *   너무 길거나(`too-many`) 모든 값이 모르는 역할이었다. 역할은 빈 집합(최소 권한)이다.
 */
export type AdminRolesStatus = "ok" | "partial" | "malformed";
/** 닫힌 어휘는 말단 모듈 `admin-roles-issues`가 정본이다(서버 처리기·보고기가 React 없이 읽는다). */
export { ADMIN_ROLES_ISSUES };
export type { AdminRolesIssue };

export interface ParsedAdminRoles {
  /** 부여된 역할(아는 역할만, 중복 없음, 기준 역할 순서 뒤에 앱 역할 이름순). */
  readonly roles: readonly string[];
  readonly status: AdminRolesStatus;
  readonly issues: readonly AdminRolesIssue[];
  /** 버린 값의 수. 값 자체는 담지 않는다(로그·지표로 응답 내용이 새지 않게). */
  readonly dropped: number;
}

export interface ParseAdminRolesOptions {
  /** 앱 고유 역할 이름. 기준 역할과 이 목록에 없는 문자열은 권한으로 받지 않는다. */
  appRoles?: readonly string[];
}

function knownRoles(appRoles: readonly string[] = []): ReadonlySet<string> {
  for (const role of appRoles) {
    if (typeof role !== "string" || !ROLE_NAME.test(role) || BASELINE_RANK.has(role)) {
      throw new Error(`parseAdminRoles: appRoles에는 기준 역할이 아닌 역할 이름만 넣습니다: ${JSON.stringify(role)}`);
    }
  }
  return new Set<string>([...ADMIN_BASELINE_ROLES, ...appRoles]);
}

function orderRoles(roles: Iterable<string>): string[] {
  const unique = Array.from(new Set(roles));
  return [
    ...ADMIN_BASELINE_ROLES.filter(role => unique.includes(role)),
    ...unique.filter(role => !BASELINE_RANK.has(role)).sort(),
  ];
}

/** `parseAdminRoles`가 만든 결과만 기억한다. 응답 본문처럼 모양만 같은 객체를 해석 결과로 믿지 않기 위해서다. */
const PARSED = new WeakSet<object>();

function parsedResult(result: ParsedAdminRoles): ParsedAdminRoles {
  const frozen = Object.freeze({ ...result, roles: Object.freeze([...result.roles]), issues: Object.freeze([...result.issues]) });
  PARSED.add(frozen);
  return frozen;
}

function malformed(issue: AdminRolesIssue, dropped = 0): ParsedAdminRoles {
  return parsedResult({ roles: [], status: "malformed", issues: [issue], dropped });
}

/** 구멍 없는 문자열 배열인지 본다(`every`는 빈 칸을 건너뛰므로 index로 돈다). */
function isStringList(value: readonly unknown[]): boolean {
  for (let index = 0; index < value.length; index++) {
    if (!(index in value) || typeof value[index] !== "string") return false;
  }
  return true;
}

/**
 * identity 응답(`GET /v1/admin/me` 등)의 `roles` 값을 방어적으로 읽는다. 던지지 않는다.
 * 형식이 틀리면 빈 집합(최소 권한)이고 관리자로 보지 않는다. 모르는 역할 문자열은 버린다(부여하지 않는다).
 * 대소문자·공백을 고치지 않고 정확히 같은 이름만 받는다. 앱 역할 목록(`appRoles`) 형식이 틀리면 개발자 오류로 예외를 던진다.
 */
export function parseAdminRoles(value: unknown, options: ParseAdminRolesOptions = {}): ParsedAdminRoles {
  const known = knownRoles(options.appRoles);
  if (value === undefined || value === null) return malformed("missing");
  if (!Array.isArray(value)) return malformed("not-array");
  if (value.length > ADMIN_ROLES_MAX) return malformed("too-many", value.length);
  if (!isStringList(value)) return malformed("invalid-entry", value.length);
  const granted = (value as readonly string[]).filter(role => known.has(role));
  const dropped = value.length - granted.length;
  if (!dropped) return parsedResult({ roles: orderRoles(granted), status: "ok", issues: [], dropped: 0 });
  return granted.length
    ? parsedResult({ roles: orderRoles(granted), status: "partial", issues: ["unknown-role"], dropped })
    : malformed("unknown-role", dropped);
}

/** identity 응답 본문 전체를 읽는다. 객체가 아니면(`null`·문자열·배열 등) 역할 없음(`missing`)이다. */
export function parseAdminIdentity(body: unknown, options: ParseAdminRolesOptions = {}): ParsedAdminRoles {
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    knownRoles(options.appRoles);
    return malformed("missing");
  }
  return parseAdminRoles((body as { roles?: unknown }).roles, options);
}

/**
 * identity 응답 하나의 분류. 401·403은 앱의 기존 처리(로그인 이동·접근 거부 화면)로 보내고, 형식 오류는 따로 다룬다.
 * `identity`의 `body`는 해석한 JSON이며 앱이 이름·이메일을 읽을 때 쓴다. 본문은 로그에 남기지 않는다.
 */
export type AdminIdentityResult =
  | { kind: "unauthenticated" }
  | { kind: "forbidden" }
  | { kind: "error"; status: number }
  | { kind: "identity"; body: unknown; roles: ParsedAdminRoles };

/**
 * `fetch` 응답을 읽는다. 401 → `unauthenticated`, 403 → `forbidden`, 그 밖의 실패·본문 수신 실패 → `error`.
 * 2xx인데 JSON이 아니거나(`body`는 `null`) 역할이 틀리면 `identity`의 `roles.status`가 `malformed`다(던지지 않는다).
 */
export async function readAdminIdentityResponse(
  response: Pick<Response, "status" | "ok" | "text">,
  options: ParseAdminRolesOptions & {
    /** 응답 봉투를 벗긴다. 예: Map `{data: {actor, roles}}` → `body => (body as {data?: unknown} | null)?.data`. 던지면 형식 오류다. */
    select?: (body: unknown) => unknown;
  } = {},
): Promise<AdminIdentityResult> {
  if (response.status === 401) return { kind: "unauthenticated" };
  if (response.status === 403) return { kind: "forbidden" };
  if (!response.ok) return { kind: "error", status: response.status };
  let text: string;
  try {
    text = await response.text();
  } catch {
    // 본문을 받는 중 끊겼으면 형식 오류가 아니라 실패다.
    return { kind: "error", status: response.status };
  }
  let body: unknown;
  try {
    body = JSON.parse(text) as unknown;
  } catch {
    // JSON이 아니면 `null`로 둔다. `undefined`는 `useAdminRoles`에서 로딩 중을 뜻하므로 쓰지 않는다.
    body = null;
  }
  if (options.select && body !== null) {
    try {
      body = options.select(body);
    } catch {
      body = null;
    }
    if (body === undefined) body = null;
  }
  return { kind: "identity", body, roles: parseAdminIdentity(body, options) };
}

/**
 * `parseAdminRoles` 결과 또는 역할 배열. 배열은 `parseAdminRoles`와 같은 형식 검사(문자열만·구멍 없음·64개 이하)를
 * 통과해야 하며 하나라도 틀리면 통째로 권한 없음이다. 역할 이름 형식이 아닌 값은 버린다(대소문자·공백을 고치지 않는다).
 * 객체는 `parseAdminRoles`·`parseAdminIdentity`·`useAdminRoles`가 만든 결과만 믿는다. 모양만 같은 객체(예: 응답 본문
 * `{roles: [...]}`, `useAdminRoles`의 `pending`)는 권한 없음이다.
 */
export type AdminRolesInput = { readonly roles: readonly string[] } | readonly string[] | null | undefined;

function grantedRoles(roles: unknown): readonly string[] {
  if (roles && typeof roles === "object" && PARSED.has(roles)) return (roles as ParsedAdminRoles).roles;
  if (roles && typeof roles === "object" && !Array.isArray(roles) && Array.isArray((roles as { roles?: unknown }).roles)) {
    // 복사한 해석 결과(spread·structuredClone·서버에서 넘긴 prop)나 응답 본문이다. 권한은 주지 않고 한 번 알린다.
    warnOnce("unparsed", "[admin-identity] 파서가 만들지 않은 역할 객체를 받았습니다. 권한 없음으로 봅니다 — parseAdminRoles·useAdminRoles 결과를 그대로 넘기세요.");
    return [];
  }
  if (!Array.isArray(roles) || roles.length > ADMIN_ROLES_MAX || !isStringList(roles)) return [];
  return (roles as readonly string[]).filter(role => ROLE_NAME.test(role));
}

/**
 * `granted`가 `required`를 충족하는지(Python `has_role`과 같다). 기준 역할은 위계(`admin` ⊇ `operator` ⊇ `viewer`)를,
 * 앱 고유 역할은 정확히 일치를 본다. `implies`는 앱 역할 → 기준 역할 대응이다. 메뉴·쓰기 버튼·설정 구역
 * `canEdit`는 이 함수로 정한다. 역할 값이 형식 오류면(배열이 아니면) false다. `required` 형식이 틀리면 예외다.
 */
export function hasAdminRole(
  granted: AdminRolesInput,
  required: string,
  options: { implies?: Readonly<Record<string, AdminBaselineRole>> } = {},
): boolean {
  if (typeof required !== "string" || !ROLE_NAME.test(required)) {
    throw new Error(`hasAdminRole: 역할 이름 형식이 아닙니다: ${JSON.stringify(required)}`);
  }
  const implies = options.implies ?? {};
  const roles = new Set<string>();
  for (const role of grantedRoles(granted)) {
    roles.add(role);
    const mapped = Object.hasOwn(implies, role) && !BASELINE_RANK.has(role) ? implies[role] : role;
    const rank = typeof mapped === "string" ? BASELINE_RANK.get(mapped) : undefined;
    if (rank !== undefined) for (const baseline of ADMIN_BASELINE_ROLES.slice(0, rank + 1)) roles.add(baseline);
  }
  return roles.has(required);
}

/**
 * 역할 키 목록을 표시용 `{key, label}`로 바꾼다. 기준 역할 순서 뒤에 앱 역할을 이름순으로 두고 라벨이 없으면 키를 쓴다.
 * `parseAdminRoles` 결과도 받는다. 배열은 `hasAdminRole`과 같은 규칙으로 읽는다(형식이 틀리면 빈 목록, 던지지 않는다).
 * 1.6.0까지는 앞뒤 공백을 지워 표시했지만, 권한 검사와 표시가 어긋나지 않게 이제 정확한 역할 이름만 표시한다.
 */
export function adminIdentityRoles(keys: AdminRolesInput, extraLabels: Readonly<Record<string, string>> = {}): AdminIdentityRole[] {
  const labelOf = (key: string): string => {
    for (const source of [extraLabels, ADMIN_ROLE_LABELS] as Readonly<Record<string, unknown>>[]) {
      const label = Object.hasOwn(source, key) ? source[key] : undefined;
      if (typeof label === "string" && label.trim()) return label;
    }
    return key;
  };
  const ordered = orderRoles(grantedRoles(keys));
  return ordered.map(key => ({ key, label: labelOf(key) }));
}

const warned = new Set<string>();

function warnOnce(key: string, message: string): void {
  if (warned.has(key)) return;
  warned.add(key);
  console.warn(message);
}

/** 형식 오류·모르는 역할을 관측하는 앱 훅에 넘기는 값. 응답 내용(역할 문자열)은 담지 않는다. */
export interface AdminRolesIssueEvent {
  status: Exclude<AdminRolesStatus, "ok">;
  issues: readonly AdminRolesIssue[];
  dropped: number;
}

/**
 * `ok`가 아닌 해석 결과를 알린다. `console.warn`은 같은 (상태·문제) 조합마다 페이지에서 한 번만 쓰고,
 * `onIssue`(앱 지표·이벤트 훅)는 부를 때마다 부른다 — 렌더마다 부르지 말고 응답이 바뀔 때 부른다(`useAdminRoles`가 그렇게 한다).
 * 응답 본문·역할 문자열은 어디에도 남기지 않는다. 훅의 예외는 삼킨다.
 */
export function reportAdminRolesIssue(parsed: ParsedAdminRoles, onIssue?: (event: AdminRolesIssueEvent) => void): void {
  if (parsed.status === "ok") return;
  const event: AdminRolesIssueEvent = { status: parsed.status, issues: [...parsed.issues], dropped: parsed.dropped };
  const key = `${event.status}:${event.issues.join(",")}`;
  warnOnce(key, `[admin-identity] 권한 응답 형식 오류(${key}, 버린 값 ${event.dropped}개). 최소 권한으로 표시합니다.`);
  try {
    onIssue?.(event);
  } catch {
    // 관측 실패가 화면을 깨뜨리지 않는다.
  }
}

/** @internal 시험 전용: 한 번만 쓰는 경고 기록을 비운다. 앱에서 쓰지 않는다. */
export function resetAdminRolesWarningsForTest(): void {
  warned.clear();
}

/** 역할 모델을 아직 넣지 않은 앱(단일 관리자 계정·프록시 actor)의 과도기 표시. */
export const ADMIN_ROLE: AdminIdentityRole = { key: "admin", label: ADMIN_ROLE_LABELS.admin };

export interface AdminIdentityProps {
  /** 표시 이름(없으면 email, 둘 다 없으면 "관리자 계정"). */
  name?: string | null;
  email?: string | null;
  roles: readonly AdminIdentityRole[];
  /**
   * 역할 응답 해석 상태(`parseAdminRoles().status`). `malformed`면 "권한 없음" 대신 "권한 확인 불가"로 표시한다.
   * 넘기지 않으면 예전과 같다.
   */
  rolesStatus?: AdminRolesStatus;
  /** AdminShell의 접힌 rail이면 아이콘만 남기고 이름·권한은 title과 sr-only로 제공한다. */
  collapsed?: boolean;
  testId?: string;
  className?: string;
}

/** rail 하단의 로그인 계정과 권한. 역할이 없으면 "권한 없음", 역할 응답 형식이 틀렸으면 "권한 확인 불가"로 표시한다. */
export function AdminIdentity({ name, email, roles, rolesStatus, collapsed = false, testId, className }: AdminIdentityProps) {
  const text = (value: unknown) => typeof value === "string" ? value.trim() : "";
  const who = text(name) || text(email) || "관리자 계정";
  // 앱이 응답을 그대로 넘겨도 셸이 깨지지 않게 배열·문자열 라벨만 읽는다.
  const list: readonly unknown[] = Array.isArray(roles) ? roles : [];
  const labels = rolesStatus === "malformed" ? [] : Array.from(new Set(list
    .map(role => role && typeof role === "object" ? text((role as { label?: unknown }).label) : "")
    .filter(Boolean)));
  const roleText = labels.length ? labels.join(", ") : rolesStatus === "malformed" ? "권한 확인 불가" : "권한 없음";
  const summary = `${who} · 권한: ${roleText}`;
  const mail = text(email);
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
