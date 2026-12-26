// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { z } from "zod";
import { ADMIN_RAIL_BUTTON_CLASS, adminRailSurface } from "./admin-rail-tone.js";
import type { AdminRailService } from "./admin-rail-tone.js";
import { AdminButton } from "./admin-feedback.js";
import { useOpsQuery } from "./ops-query.js";
import { Input } from "./input.js";
import { cn } from "./utils.js";
import { ErrorText } from "./request-id-note.js";
import { splitRequestId, thrownMessage, thrownRequestId, withRequestId } from "./request-id.js";
import { redactText } from "./ops-redaction.js";

const GROUPS = {
  general: "일반 설정", providers: "연동 설정", storage: "파일 관리", backup: "백업",
  retention: "보존 정책", accounts: "관리자 계정", credentials: "비밀번호·키", audit: "로그인·관리자 감사", mcp: "MCP 토큰", checks: "연결 검사",
} as const;
type SectionKey = keyof typeof GROUPS;

/** 이미 권한을 확인한 구역만 전달한다. 앱 전용 확장은 마지막에 표시한다. */
export function SettingsWorkspace({ sections, children, className }: {
  sections?: Partial<Record<SectionKey, ReactNode>>; children?: ReactNode; className?: string;
}) {
  const prefix = useId();
  const targets = useRef<Partial<Record<SectionKey, HTMLElement>>>({});
  const visible = (Object.keys(GROUPS) as SectionKey[]).filter(key => Boolean(sections?.[key]));
  const workspace = useRef<HTMLDivElement>(null);
  const previous = useRef<{ node: HTMLElement; section: HTMLElement | null } | null>(null);
  // 구역이나 이동 메뉴가 제거될 때만 복구한다. 입력이나 바깥 화면이 받은 초점은 유지한다.
  useLayoutEffect(() => {
    const root = workspace.current;
    const prior = previous.current;
    if (!root || !prior || prior.node.isConnected) return;
    previous.current = null;
    const doc = root.ownerDocument;
    if (doc.activeElement !== doc.body && doc.activeElement !== null) return;
    if (prior.section && root.contains(prior.section)) {
      prior.section.focus({ preventScroll: true });
      return;
    }
    const first = visible[0];
    (first ? targets.current[first] ?? root : root).focus();
  }, [visible]);
  function jump(key: SectionKey) {
    const target = targets.current[key];
    if (!target) return;
    target.focus({ preventScroll: true });
    target.scrollIntoView?.({ block: "start", inline: "nearest" });
  }
  return <div data-slot="settings-workspace" ref={workspace} tabIndex={-1}
    onFocusCapture={event => {
      const node = event.target;
      const root = event.currentTarget;
      const section = Object.values(targets.current).find(item => item?.contains(node)) ?? null;
      previous.current = root.contains(node) && (section || node.closest("[data-slot=settings-jump]"))
        ? { node, section } : null;
    }}
    onBlurCapture={event => { if (event.target.isConnected) previous.current = null; }}
    className={cn("grid min-w-0 gap-4", className)}>
    {visible.length > 1 && (
      <nav data-slot="settings-jump" aria-label="설정 구역 이동" className="col-span-full flex min-w-0 flex-wrap gap-2">
        {visible.map(key => (
          <AdminButton key={key} type="button" variant="outline" aria-controls={prefix + key}
            className="h-auto min-h-10 max-md:min-h-[44px] max-w-full whitespace-normal break-keep px-3 py-2"
            onClick={() => jump(key)}>
            {GROUPS[key]}
          </AdminButton>
        ))}
      </nav>
    )}
    {visible.map(key => (
      <section key={key} id={prefix + key} data-section={key} aria-label={GROUPS[key]}
        ref={node => { if (node) targets.current[key] = node; else delete targets.current[key]; }}
        tabIndex={-1}
        className="grid min-w-0 scroll-mt-20 content-start gap-4 rounded-lg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring">
        {sections?.[key]}
      </section>
    ))}
    {children}
  </div>;
}

const STATUS = { ok: "정상", failed: "실패", timeout: "시간 초과", unconfigured: "설정 필요" } as const;
const checkResponse = z.object({
  id: z.string(), status: z.enum(["ok", "failed", "timeout", "unconfigured"]),
  elapsed_ms: z.number().nonnegative().finite(),
});
type Check = { id: string; label: string; description?: string };
type Runner = (id: string, signal: AbortSignal) => Promise<unknown>;

function CheckRow({ check, run }: { check: Check; run: Runner }) {
  const flight = useRef<AbortController | null>(null);
  const [state, setState] = useState("점검 전");
  /** 앱이 던진 오류의 문구와 요청 번호. */
  const [reason, setReason] = useState<string | null>(null);
  const pending = state === "점검 중";
  useEffect(() => () => { flight.current?.abort(); flight.current = null; }, []);
  async function start() {
    if (flight.current) return;
    const request = new AbortController();
    flight.current = request;
    setState("점검 중");
    setReason(null);
    const timer = setTimeout(() => {
      if (request !== flight.current) return;
      flight.current = null;
      request.abort();
      setState(STATUS.timeout);
    }, 15000);
    try {
      const data = checkResponse.parse(await run(check.id, request.signal));
      if (data.id !== check.id) throw new Error();
      if (request === flight.current) setState(STATUS[data.status] + " · " + Math.round(data.elapsed_ms) + " ms");
    } catch (error) {
      if (request === flight.current) {
        const requestId = thrownRequestId(error);
        const told = thrownMessage(error);
        setState("점검 실패");
        setReason(requestId && withRequestId(told ? redactText(splitRequestId(told).message) : "점검 결과를 받지 못했습니다.", requestId));
      }
    } finally {
      clearTimeout(timer);
      if (request === flight.current) {
        flight.current = null;
      }
    }
  }
  return <li className="flex min-w-0 flex-wrap items-center gap-3 py-3">
    <div className="min-w-32 flex-1"><div className="text-sm font-medium">{check.label}</div>
      {check.description && <p className="text-xs text-muted-foreground">{check.description}</p>}</div>
    <span role="status" className="text-sm tabular-nums">{state}</span>
    <AdminButton type="button" variant="outline" loading={pending} aria-label={check.label + " 점검"}
      onClick={() => void start()}>점검</AdminButton>
    {reason && <p role="alert" className="m-0 basis-full text-xs text-destructive"><ErrorText>{reason}</ErrorText></p>}
  </li>;
}

/** 권한/계정 전환 시 진행 중인 작업과 이전 결과까지 버린다. */
export function ApiCheckList({ checks, run, sessionKey }: {
  checks: readonly Check[]; run: Runner; sessionKey: string | number;
}) {
  return <ul key={sessionKey} aria-label="API 점검" className="divide-y divide-kt-border">
    {checks.map(check => <CheckRow key={check.id} check={check} run={run} />)}
  </ul>;
}

const rotationVersion = z.object({ version: z.number().int().nonnegative() });
const rotationReadiness = z.union([
  z.object({ state: z.literal("unconfigured") }),
  rotationVersion.extend({ state: z.literal("read_only").optional() }),
]);
type Rotation = { current_password: string; new_password: string; expected_version: number };
type Rotate = (input: Rotation) => Promise<unknown>;
/** 화면이 읽은 상태와 서버의 상태가 다르다. 다시 읽으면 이유가 보인다. */
class StaleReadiness extends Error {}
const INVALID = "새 비밀번호는 현재 값과 다른 12자 이상으로 입력해 주세요.";

function newPasswordError(current: string, next: string, repeat: string) {
  if (!current || next === current || !next.trim() || Array.from(next).length < 12 ||
    new TextEncoder().encode(next).length > 1024 || /[\r\n\0]/.test(next)) return INVALID;
  if (repeat !== next) return "새 비밀번호가 일치하지 않습니다.";
  return null;
}

type RotationExtras = {
  /** 임시 비밀번호를 처음 바꾸는 화면이다. */
  first?: boolean;
  onChanged?: () => void;
  /** 단추에 이 서비스의 메뉴 색을 쓴다. 로그인과 이어지는 화면에서만 넘긴다. */
  railService?: AdminRailService;
};

function RotationFields({ initialVersion, rotate, first, onChanged, railService }: { initialVersion: number; rotate: Rotate } & RotationExtras) {
  const inFlight = useRef(false);
  const version = useRef(initialVersion);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ ok: boolean; text: string } | null>(null);
  async function save(form: HTMLFormElement) {
    if (inFlight.current) return;
    const data = new FormData(form);
    const current = String(data.get("current") ?? "");
    const next = String(data.get("next") ?? "");
    const problem = newPasswordError(current, next, String(data.get("repeat") ?? ""));
    if (problem) { setResult({ ok: false, text: problem }); return; }
    inFlight.current = true;
    setBusy(true);
    setResult(null);
    try {
      const updated = rotationVersion.parse(await rotate({
        current_password: current, new_password: next, expected_version: version.current,
      }));
      if (updated.version <= version.current) throw new Error();
      version.current = updated.version;
      setResult({ ok: true, text: "비밀번호를 변경했습니다." });
      onChanged?.();
    } catch {
      setResult({ ok: false, text: "변경을 확인하지 못했습니다. 현재 비밀번호와 최신 설정을 확인해 주세요." });
    } finally {
      form.reset();
      inFlight.current = false;
      setBusy(false);
    }
  }
  // 스크립트가 붙기 전에 눌려도 비밀번호가 주소에 붙지 않게 post로 둔다.
  return <form method="post" onSubmit={event => { event.preventDefault(); void save(event.currentTarget); }} className="grid gap-3">
    <fieldset disabled={busy} className="grid gap-3 sm:grid-cols-2">
      <legend className="sr-only">비밀번호 변경</legend>
      <label className="grid gap-1 text-sm sm:col-span-2">{first ? "임시 비밀번호" : "현재 비밀번호"}
        <Input required type="password" className="max-md:min-h-11" name="current" autoComplete="current-password" /></label>
      <label className="grid gap-1 text-sm">새 비밀번호
        <Input required type="password" className="max-md:min-h-11" name="next" autoComplete="new-password" /></label>
      <label className="grid gap-1 text-sm">새 비밀번호 확인
        <Input required type="password" className="max-md:min-h-11" name="repeat" autoComplete="new-password" /></label>
    </fieldset>
    <div className="flex flex-wrap items-center justify-end gap-3">
      {result && <p role={result.ok ? "status" : "alert"} className="text-sm">{result.text}</p>}
      <AdminButton type="submit" loading={busy}
        {...(railService && { ...adminRailSurface(railService), className: `min-h-11 ${ADMIN_RAIL_BUTTON_CLASS}` })}>비밀번호 변경</AdminButton>
    </div>
  </form>;
}

export function PasswordRotationForm({ version, sessionKey, rotate, ...extras }: {
  version: number; sessionKey: string | number; rotate: Rotate;
} & RotationExtras) {
  return <RotationFields key={JSON.stringify([sessionKey, version])} initialVersion={version} rotate={rotate} {...extras} />;
}

export const MCP_EXPIRY_OPTIONS = [
  { value: "30", label: "30일" }, { value: "7", label: "7일" },
  { value: "90", label: "90일" }, { value: "never", label: "무기한" },
] as const;

export function mcpExpiresAt(value: typeof MCP_EXPIRY_OPTIONS[number]["value"], now = Date.now()) {
  if (!MCP_EXPIRY_OPTIONS.some(o => o.value === value)) throw new RangeError("invalid expiry");
  return value === "never" ? null : new Date(now + Number(value) * 86400000).toISOString();
}

export function mcpTokenStatus(token: { revoked_at: string | null; expires_at: string | null }, now = Date.now()) {
  if (token.revoked_at) return "revoked";
  return token.expires_at === null || Date.parse(token.expires_at) > now ? "active" : "expired";
}

type McpRow = {
  token_id: string; name: string; masked_token: string; scopes: readonly string[];
  expires_at: string | null; last_used_at: string | null; revoked_at: string | null;
};

/** 발급 응답에 포함된 토큰 원문이나 앱 전용 속성을 목록 캐시에 복사하지 않는다. */
export function mcpListEntry<S extends string>(row: McpRow & { scopes: S[]; created_at: string; user_id?: string | null }) {
  const { token_id, name, masked_token, expires_at, last_used_at, revoked_at, created_at, user_id } = row;
  return { token_id, name, masked_token, expires_at, last_used_at, revoked_at, created_at, user_id, scopes: [...row.scopes] };
}

export function McpTokenDetails({ token }: { token: McpRow }) {
  const status = mcpTokenStatus(token);
  const time = (value: string) => new Date(value).toLocaleString("ko-KR", { timeZone: "Asia/Seoul" });
  return <div className="grid min-w-0 gap-1 text-sm">
    <span className="font-mono break-all">{token.masked_token}</span>
    <span>{({ active: "사용 중", revoked: "회수됨", expired: "만료됨" })[status]}
      {" · 만료 "}{token.expires_at ? time(token.expires_at) : "무기한"}
      {" · 마지막 사용 "}{token.last_used_at ? time(token.last_used_at) : "기록 없음"}</span>
    {token.scopes.length > 0 && <span className="break-all">권한 범위 {token.scopes.join(", ")}</span>}
  </div>;
}

/** 인증이 끝난 같은 출처의 관리자 전용 경로만 사용한다. 미구성 상태를 변경 가능으로 표시하지 않는다. */
async function passwordRequest(signal: AbortSignal, input?: Rotation): Promise<unknown> {
  const response = await fetch("/api/auth/password", {
    method: input ? "POST" : "GET", cache: "no-store", redirect: "error", credentials: "same-origin",
    headers: input ? { "content-type": "application/json" } : {},
    body: input ? JSON.stringify(input) : undefined, signal,
  });
  if (response.status === 409) throw new StaleReadiness();
  const body: unknown = await response.json();
  if (response.ok) return body;
  const { error } = z.object({ error: z.string() }).parse(body);
  throw error === "UNCONFIGURED" || error === "READ_ONLY" ? new StaleReadiness() : new Error("password request failed");
}

export function AdminPasswordSettings({ sessionKey, first, onChanged, railService }: { sessionKey: string | number } & RotationExtras) {
  const active = useRef<AbortController | null>(null);
  useLayoutEffect(() => {
    const controller = new AbortController();
    active.current = controller;
    return () => {
      active.current = null;
      controller.abort();
    };
  }, [sessionKey]);
  const { data, failed, retry } = useOpsQuery(["password", sessionKey], async signal => rotationReadiness.parse(await passwordRequest(signal)));
  if (failed) return <div className="flex flex-wrap items-center gap-3">
    <p role="status" className="text-sm text-muted-foreground">비밀번호 변경을 사용할 수 없습니다. 관리자 권한과 저장소 설정을 확인해 주세요.</p>
    <AdminButton type="button" variant="outline" className="max-md:min-h-11" onClick={retry}>다시 확인</AdminButton>
  </div>;
  if (!data) return <p role="status">변경 권한 확인 중</p>;
  if (data.state === "unconfigured") return <p role="status" className="text-sm text-muted-foreground">이 앱에서는 비밀번호 변경이 꺼져 있습니다. 전에 켰다면 저장소 설정을 확인해 주세요.</p>;
  if (data.state === "read_only") return <div className="flex flex-wrap items-center gap-3">
    <p role="status" className="text-sm text-muted-foreground">비밀번호 저장소가 읽기 전용이라 변경할 수 없습니다. 로그인은 그대로 사용할 수 있습니다. 저장소의 쓰기 권한을 확인해 주세요.</p>
    <AdminButton type="button" variant="outline" className="max-md:min-h-11" onClick={retry}>다시 확인</AdminButton>
  </div>;
  async function rotate(input: Rotation) {
    const request = active.current;
    if (!request) throw new Error();
    try {
      const result = await passwordRequest(request.signal, input);
      request.signal.throwIfAborted();
      return result;
    } catch (error) {
      if (!request.signal.aborted && error instanceof StaleReadiness) retry();
      throw error;
    }
  }
  return <div className="grid gap-3">
    {first ? null : <p className="text-sm text-muted-foreground">다른 창에서 변경한 경우 최신 설정을 다시 읽습니다. 현재 비밀번호를 다시 입력하세요.</p>}
    <PasswordRotationForm sessionKey={sessionKey} version={data.version} rotate={rotate} first={first} onChanged={onChanged} railService={railService} />
  </div>;
}
