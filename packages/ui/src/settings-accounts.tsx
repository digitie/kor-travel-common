// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 관리자 계정 구역과 첫 로그인 비밀번호 화면. `admin-accounts`의 `/api/auth/accounts`를 쓴다.
"use client";

import { KeyRoundIcon, LogOutIcon, MonitorXIcon, PlusIcon, PowerIcon } from "lucide-react";
import { useRef, useState, type FormEvent, type MouseEvent, type ReactNode, type RefObject } from "react";
import { z } from "zod";

import { AdminLoginRail } from "./admin-login-rail.js";
import type { AdminRailService } from "./admin-rail-tone.js";
import { AdminButton } from "./admin-feedback.js";
import { Badge } from "./badge.js";
import { Checkbox } from "./checkbox.js";
import { useClipboardCopy } from "./copy-button.js";
import { useDialogFocusReturn } from "./dialog-focus-return.js";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "./dialog.js";
import { Input } from "./input.js";
import { formatKst } from "./ops-time-format.js";
import { useOpsQuery } from "./ops-query.js";
import { AdminPasswordSection, SettingsSection } from "./settings.js";
import { AdminPasswordSettings } from "./settings-management.js";
import type { useAdminSettingsSession } from "./settings-query.js";
import { cn } from "./utils.js";
import { readRequestId, responseRequestId, thrownRequestId, withRequestId } from "./request-id.js";
import { ErrorText } from "./request-id-note.js";

const ACCOUNTS_PATH = "/api/auth/accounts";

export type AdminRoleOption = { id: string; label: string; description: string };

/** 권한을 나누지 않은 앱의 권한. 서버의 `DEFAULT_ACCOUNT_ROLES`와 같다. */
export const DEFAULT_ROLE_OPTIONS: readonly AdminRoleOption[] = [
  { id: "admin", label: "관리자", description: "모든 화면과 계정 관리" },
  { id: "operator", label: "운영자", description: "계정 관리를 뺀 모든 화면" },
];

const accountSchema = z.object({
  username: z.string(), roles: z.array(z.string()), state: z.enum(["active", "password_change", "disabled"]),
  temporary_expires_at: z.number().nullable(), last_login_at: z.number().nullable(),
  failures_24h: z.number(), self: z.boolean(), first: z.boolean(),
});
const listSchema = z.object({
  state: z.enum(["ready", "read_only", "unconfigured"]), roles: z.array(z.string()), accounts: z.array(accountSchema),
  events: z.array(z.object({ id: z.number(), at: z.number(), actor: z.string(), target: z.string(), action: z.string(),
    roles_before: z.array(z.string()).nullable(), roles_after: z.array(z.string()).nullable() })),
});
const changeSchema = z.object({ temporary: z.string().optional(), synced: z.boolean().optional() });
type Account = z.infer<typeof accountSchema>;
type Action = "create" | "enable" | "disable" | "reset" | "set_roles" | "revoke_sessions";
type Change = { action: Action; username: string; roles?: string[] };
type Confirmed = Change & { action: Exclude<Action, "create"> };

const ERRORS: Record<string, string> = {
  INVALID_CREDENTIALS: "내 비밀번호가 맞지 않습니다.",
  RATE_LIMITED: "비밀번호를 여러 번 틀렸습니다. 잠시 뒤에 다시 시도해 주세요.",
  BUSY: "다른 요청을 확인하고 있습니다. 잠시 뒤에 다시 시도해 주세요.",
  USERNAME_TAKEN: "이미 있는 아이디입니다. 사용 중지한 계정의 아이디도 다시 쓸 수 없습니다.",
  LAST_ADMIN: "관리자가 한 명은 남아 있어야 합니다.",
  SELF_CHANGE: "내 계정에서는 할 수 없습니다. 다른 관리자에게 요청해 주세요.",
  STATE_CHANGED: "다른 곳에서 계정을 바꿨습니다. 창을 닫고 목록을 확인해 주세요.",
  NOT_FOUND: "계정을 찾을 수 없습니다. 창을 닫고 목록을 확인해 주세요.",
  FORBIDDEN: "계정을 관리할 권한이 없습니다.",
  AUTH_REQUIRED: "로그인이 끝났습니다. 다시 로그인해 주세요.",
  INVALID_REQUEST: "입력한 값을 확인해 주세요.",
  READ_ONLY: "계정 저장소가 읽기 전용이라 바꿀 수 없습니다.",
};
const UNKNOWN_ERROR = "바꾸지 못했습니다. 잠시 뒤에 다시 시도해 주세요.";

const EVENTS: Record<string, string> = {
  create: " 계정을 추가", enable: " 계정을 다시 켬", disable: " 계정을 사용 중지", reset: "의 비밀번호를 초기화",
  set_roles: "의 권한을 변경", revoke_sessions: "의 세션을 끊음",
};
/** 아이디를 읽는 소리에 맞춘 조사. */
const subject = (name: string) => name + (/(?:[lmn013678]|ng)$/.test(name) ? "이" : "가");

const CONFIRM: Record<Exclude<Action, "create">, { title: (name: string) => string; text: string; button: string }> = {
  enable: { title: name => `${name} 계정을 다시 켤까요?`, text: "임시 비밀번호를 새로 만들어 한 번 보여 줍니다.", button: "다시 켜기" },
  disable: {
    title: name => `${name} 계정을 사용 중지할까요?`,
    text: "모든 기기에서 바로 로그아웃되고 비밀번호가 지워집니다. 작업 기록은 남습니다. 다시 켜면 임시 비밀번호를 새로 만듭니다.",
    button: "사용 중지",
  },
  reset: {
    title: name => `${name} 계정의 비밀번호를 초기화할까요?`,
    text: "모든 기기에서 바로 로그아웃됩니다. 임시 비밀번호를 새로 만들어 한 번 보여 줍니다.", button: "초기화",
  },
  set_roles: { title: name => `${name} 계정의 권한을 바꿀까요?`, text: "다음 요청부터 바뀐 권한을 씁니다.", button: "권한 저장" },
  revoke_sessions: { title: name => `${name} 계정의 세션을 끊을까요?`, text: "모든 기기에서 바로 로그아웃됩니다.", button: "세션 끊기" },
};

/** 첫 계정의 비밀번호만 이전 버전이 읽는다. */
const FIRST_ACCOUNT = " 이 계정은 앱을 이전 버전으로 되돌렸을 때 로그인할 수 있는 유일한 계정입니다.";

/** "오늘 14:32", "12월 21일 09:10". 올해가 아니면 연도를 붙인다. */
function at(seconds: number): string {
  const [date = "", time = ""] = (formatKst(seconds * 1000) ?? "").split(" ");
  const [year = "", month, day] = date.split("-");
  const today = formatKst(Date.now()) ?? "";
  const minute = time.slice(0, 5);
  if (today.startsWith(date)) return `오늘 ${minute}`;
  return `${today.startsWith(year) ? "" : `${year}년 `}${Number(month)}월 ${Number(day)}일 ${minute}`;
}

async function request(init: RequestInit): Promise<unknown> {
  const response = await fetch(ACCOUNTS_PATH, { cache: "no-store", redirect: "error", credentials: "same-origin", ...init });
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const code = z.object({ error: z.string() }).safeParse(body).data?.error ?? "";
    throw new RequestFailure(code, readRequestId(body, response.headers));
  }
  return response.json();
}

/** `message`는 서버의 오류 코드다. 화면에는 `ERRORS`의 문구로 바꿔 보인다. */
class RequestFailure extends Error {
  constructor(code: string, readonly requestId: string | null) {
    super(code);
  }
}

function StateBadge({ account }: { account: Account }) {
  if (account.state === "disabled") return <Badge variant="neutral">사용 중지</Badge>;
  if (account.state === "active") return <Badge variant="success">사용 중</Badge>;
  const expired = (account.temporary_expires_at ?? 0) * 1000 <= Date.now();
  return <Badge variant="warning">{expired ? "임시 비밀번호 만료" : "비밀번호 변경 대기"}</Badge>;
}

// 열의 합이 55rem이다. 메뉴를 펼치면 넓은 창에서도 카드가 좁으므로 창이 아니라 목록이 놓인 칸의 폭으로 고른다.
const COLUMNS = "@min-[55rem]/accounts:grid @min-[55rem]/accounts:grid-cols-[minmax(9rem,1.1fr)_minmax(12rem,1.7fr)_9.5rem_9rem_6rem_4.5rem] @min-[55rem]/accounts:items-center @min-[55rem]/accounts:gap-x-4";

function AccountRow({ account, label, onManage }: { account: Account; label: (role: string) => string; onManage?: (event: MouseEvent<HTMLElement>) => void }) {
  return <li className={cn("relative grid gap-1.5 border-b border-kt-border py-3 last:border-0", COLUMNS)}>
    <span className={cn("min-w-0 pr-20 font-medium wrap-anywhere @min-[55rem]/accounts:pr-0", account.state === "disabled" && "text-kt-text-secondary")}>
      {account.username}{account.self ? <span className="ml-1.5 text-xs font-normal text-kt-text-secondary">나</span> : null}
    </span>
    <span>{account.roles.map(label).join(", ")}</span>
    <span><StateBadge account={account} /></span>
    <span className="text-kt-text-secondary tabular-nums">
      {account.last_login_at === null ? "로그인한 적 없음" : <><span className="@min-[55rem]/accounts:hidden">마지막 로그인 </span>{at(account.last_login_at)}</>}
    </span>
    <span className={cn("tabular-nums", account.failures_24h ? "text-kt-warning" : "hidden text-kt-text-secondary @min-[55rem]/accounts:inline")}>
      <span className="@min-[55rem]/accounts:hidden">24시간 실패 </span>{account.failures_24h}회
    </span>
    {onManage ? <span className="absolute top-3 right-0 @min-[55rem]/accounts:static @min-[55rem]/accounts:text-right">
      <AdminButton type="button" variant="outline" className="max-md:min-h-11" aria-label={`${account.username} 관리`} onClick={onManage}>관리</AdminButton>
    </span> : null}
  </li>;
}

/** 고른 권한을 앱이 정한 순서로 돌려준다. */
function ordered(options: readonly AdminRoleOption[], roles: ReadonlySet<string>) {
  return options.map(option => option.id).filter(id => roles.has(id));
}

function RoleFields({ options, value, onChange, locked }: {
  options: readonly AdminRoleOption[]; value: ReadonlySet<string>; onChange: (roles: ReadonlySet<string>) => void; locked?: boolean;
}) {
  return <fieldset className="grid gap-2 text-sm"><legend className="mb-1 font-medium">권한</legend>
    {options.map(({ id, label, description }) => <label key={id} className="flex min-h-8 max-md:min-h-11 pointer-coarse:min-h-11 items-start gap-2.5">
      <Checkbox className="mt-0.5" aria-label={label} checked={value.has(id)} disabled={locked && id === "admin"}
        onCheckedChange={checked => {
          const next = new Set(value);
          if (checked === true) next.add(id); else next.delete(id);
          onChange(next);
        }} />
      <span className="grid"><span>{label}</span><span className="text-xs text-kt-text-secondary">{description}</span></span>
    </label>)}
  </fieldset>;
}

type Trigger = RefObject<HTMLElement | null>;
type DialogClass = { dialogClassName?: string };

/** 자기 비밀번호를 받아 바꾸는 창. 오류가 나도 닫지 않고 비밀번호만 비운다. */
function ChangeDialog({ title, description, button, destructive, disabled, children, submit, onClose, trigger, dialogClassName }: DialogClass & {
  title: string; description: string; button: string; destructive?: boolean; disabled?: boolean; children?: ReactNode;
  submit: (password: string, form: FormData) => Promise<void>; onClose: () => void; trigger: Trigger;
}) {
  const focus = useDialogFocusReturn({ finalFocus: trigger });
  const inFlight = useRef(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function run(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (inFlight.current || disabled) return;
    const form = event.currentTarget;
    const field = form.elements.namedItem("current-password") as HTMLInputElement;
    inFlight.current = true;
    setBusy(true);
    setError(null);
    try {
      await submit(field.value, new FormData(form));
    } catch (cause) {
      const known = cause instanceof RequestFailure && Object.hasOwn(ERRORS, cause.message) ? ERRORS[cause.message] : undefined;
      // 할 일을 아는 오류에는 번호를 붙이지 않는다.
      setError(known ?? withRequestId(UNKNOWN_ERROR, thrownRequestId(cause)));
    } finally {
      field.value = "";
      inFlight.current = false;
      setBusy(false);
    }
  }
  return <Dialog open onOpenChange={open => { if (!open && !busy) onClose(); }}><DialogContent className={cn("sm:max-w-md", dialogClassName)} {...focus}>
    <DialogHeader><DialogTitle>{title}</DialogTitle><DialogDescription>{description}</DialogDescription></DialogHeader>
    <form method="post" className="grid gap-4" onSubmit={event => void run(event)}>
      {children}
      <label className="grid gap-1 text-sm">내 비밀번호
        <Input required type="password" name="current-password" autoComplete="current-password" readOnly={busy} />
        <span className="text-xs text-kt-text-secondary">계정을 바꾸려면 내 비밀번호가 필요합니다.</span>
      </label>
      {error ? <p role="alert" className="text-sm text-destructive"><ErrorText>{error}</ErrorText></p> : null}
      <DialogFooter>
        <AdminButton type="button" variant="outline" disabled={busy} onClick={onClose}>취소</AdminButton>
        <AdminButton type="submit" variant={destructive ? "destructive-solid" : "default"} loading={busy} disabled={disabled}>{button}</AdminButton>
      </DialogFooter>
    </form>
  </DialogContent></Dialog>;
}

function CreateDialog({ options, change, onClose, trigger, dialogClassName }: DialogClass & {
  options: readonly AdminRoleOption[]; change: (input: Change, password: string) => Promise<void>; onClose: () => void; trigger: Trigger;
}) {
  const [roles, setRoles] = useState<ReadonlySet<string>>(() => new Set(options.some(option => option.id === "operator") ? ["operator"] : []));
  return <ChangeDialog title="계정 추가" description="임시 비밀번호를 만들어 한 번 보여 줍니다." button="계정 추가"
    disabled={!roles.size} onClose={onClose} trigger={trigger} dialogClassName={dialogClassName}
    submit={(password, form) => change({ action: "create", username: String(form.get("username")).trim(), roles: ordered(options, roles) }, password)}>
    <label className="grid gap-1 text-sm">아이디
      <Input required name="username" autoComplete="off" autoCapitalize="none" spellCheck={false}
        pattern="[a-z0-9][a-z0-9\-]{1,30}[a-z0-9]" title="영문 소문자, 숫자, 하이픈으로 3~32자" />
      <span className="text-xs text-kt-text-secondary">만든 뒤에는 바꿀 수 없습니다. 영문 소문자, 숫자, 하이픈을 씁니다.</span>
    </label>
    <RoleFields options={options} value={roles} onChange={setRoles} />
  </ChangeDialog>;
}

function TemporaryDialog({ username, value, onClose, trigger, dialogClassName }: DialogClass & { username: string; value: string; onClose: () => void; trigger: Trigger }) {
  const focus = useDialogFocusReturn({ finalFocus: trigger });
  const [failed, setFailed] = useState(false);
  const { copy, copied } = useClipboardCopy(value, { onFailure: () => setFailed(true) });
  // 바깥을 눌러 닫으면 비밀번호를 다시 볼 수 없으므로 버튼으로만 닫는다.
  return <Dialog open><DialogContent className={cn("sm:max-w-md", dialogClassName)} showCloseButton={false} {...focus}>
    <DialogHeader><DialogTitle>{username}의 임시 비밀번호</DialogTitle><DialogDescription>이 창을 닫으면 다시 볼 수 없습니다.</DialogDescription></DialogHeader>
    <div className="grid gap-3">
      <div className="flex items-center gap-2">
        <Input readOnly className="font-mono" value={value} aria-label="임시 비밀번호" autoComplete="off" onFocus={event => event.target.select()} />
        <AdminButton type="button" variant="outline" onClick={() => { setFailed(false); void copy(); }}>{copied ? "복사됨" : "복사"}</AdminButton>
      </div>
      {failed ? <p role="alert" className="text-sm">복사하지 못했습니다. 직접 선택해 복사하세요.</p> : null}
      <p className="text-sm text-kt-text-secondary">3일 안에 로그인해야 합니다. 처음 로그인하면 새 비밀번호로 바꾸게 합니다.</p>
    </div>
    <DialogFooter><AdminButton type="button" onClick={onClose}>전달했습니다</AdminButton></DialogFooter>
  </DialogContent></Dialog>;
}

function ManageRow({ icon: Icon, title, text, button, destructive, onClick }: {
  icon: typeof KeyRoundIcon; title: string; text: string; button: string; destructive?: boolean; onClick: () => void;
}) {
  return <div className="flex items-center gap-3 border-t border-kt-border py-3">
    <Icon size={16} aria-hidden="true" className="shrink-0 text-kt-icon" />
    <span className="grid min-w-0 flex-1 text-sm"><span>{title}</span><span className="text-xs text-kt-text-secondary">{text}</span></span>
    <AdminButton type="button" variant={destructive ? "destructive" : "outline"} onClick={onClick}>{button}</AdminButton>
  </div>;
}

function ManageDialog({ account, options, locked, onPick, onClose, trigger, dialogClassName }: DialogClass & {
  account: Account; options: readonly AdminRoleOption[]; locked: boolean;
  onPick: (input: Confirmed) => void; onClose: () => void; trigger: Trigger;
}) {
  const focus = useDialogFocusReturn({ finalFocus: trigger });
  const { username, self } = account;
  const [roles, setRoles] = useState<ReadonlySet<string>>(() => new Set(account.roles));
  const changed = ordered(options, roles).join() !== ordered(options, new Set(account.roles)).join();
  return <Dialog open onOpenChange={open => { if (!open) onClose(); }}><DialogContent className={cn("sm:max-w-md", dialogClassName)} {...focus}>
    <DialogHeader><DialogTitle>{username}</DialogTitle><DialogDescription>
      {account.last_login_at === null ? "로그인한 적 없음" : `마지막 로그인 ${at(account.last_login_at)}`}
    </DialogDescription></DialogHeader>
    {account.state === "disabled" ? <ManageRow icon={PowerIcon} title="다시 켜기" text="임시 비밀번호를 새로 만듭니다." button="켜기"
      onClick={() => onPick({ action: "enable", username })} /> : <div>
      <RoleFields options={options} value={roles} onChange={setRoles} locked={self} />
      {self ? <p className="mt-2 text-xs text-kt-text-secondary">내 계정에서는 관리자 권한을 빼거나 사용을 중지할 수 없습니다.</p> : null}
      <div className="mt-3 flex justify-end pb-4">
        <AdminButton type="button" disabled={locked || !changed || !roles.size} onClick={() => onPick({ action: "set_roles", username, roles: ordered(options, roles) })}>권한 저장</AdminButton>
      </div>
      {self ? null : <ManageRow icon={KeyRoundIcon} title="비밀번호 초기화" text="임시 비밀번호를 새로 만듭니다." button="초기화"
        onClick={() => onPick({ action: "reset", username })} />}
      <ManageRow icon={MonitorXIcon} title="세션 끊기" text="모든 기기에서 로그아웃합니다." button="끊기"
        onClick={() => onPick({ action: "revoke_sessions", username })} />
      {self ? null : <ManageRow icon={PowerIcon} title="사용 중지" text="로그인을 막습니다. 기록은 남습니다." button="사용 중지" destructive
        onClick={() => onPick({ action: "disable", username })} />}
    </div>}
  </DialogContent></Dialog>;
}

type Open =
  | { kind: "create" } | { kind: "manage"; account: Account } | { kind: "confirm"; input: Confirmed; first: boolean }
  | { kind: "temporary"; username: string; value: string } | null;

const TITLE = "관리자 계정";
const DESCRIPTION = "사람마다 계정을 하나씩 만드세요. 작업 기록에 계정 이름이 남습니다.";
const UNAVAILABLE = {
  read_only: "계정 저장소가 읽기 전용이라 바꿀 수 없습니다. 로그인은 그대로 사용할 수 있습니다.",
  unconfigured: "이 앱에서는 계정을 추가할 수 없습니다. 비밀번호 저장소를 켜면 쓸 수 있습니다.",
};

/** 열린 창 하나를 그린다. */
function AccountDialogs({ open, setOpen, options, locked, change, trigger, dialogClassName }: DialogClass & {
  open: Open; setOpen: (next: Open) => void; options: readonly AdminRoleOption[]; locked: boolean;
  change: (input: Change, password: string) => Promise<void>; trigger: Trigger;
}) {
  const close = () => setOpen(null);
  if (!open) return null;
  if (open.kind === "create") return <CreateDialog options={options} change={change} onClose={close} trigger={trigger} dialogClassName={dialogClassName} />;
  if (open.kind === "temporary") return <TemporaryDialog username={open.username} value={open.value} onClose={close} trigger={trigger} dialogClassName={dialogClassName} />;
  if (open.kind === "manage") return <ManageDialog account={open.account} options={options} locked={locked} onClose={close} trigger={trigger} dialogClassName={dialogClassName}
    onPick={input => setOpen({ kind: "confirm", input, first: open.account.first })} />;
  const { action, username } = open.input;
  return <ChangeDialog title={CONFIRM[action].title(username)} description={CONFIRM[action].text + (open.first && action === "disable" ? FIRST_ACCOUNT : "")}
    button={CONFIRM[action].button} destructive={action === "disable"}
    submit={password => change(open.input, password)} onClose={close} trigger={trigger} dialogClassName={dialogClassName} />;
}

function Accounts({ username, sessionKey, options, dialogClassName }: DialogClass & {
  username: string; sessionKey: string | number | null; options: readonly AdminRoleOption[];
}) {
  const { data: loaded, failed, error, retry, refresh } = useOpsQuery(
    ["accounts", sessionKey], async signal => listSchema.parse(await request({ signal })), { enabled: sessionKey !== null });
  // 다시 읽는 동안이나 읽지 못했을 때 목록과 열린 창을 지우지 않는다. 임시 비밀번호는 다시 볼 수 없다.
  const [shown, setShown] = useState(loaded);
  if (loaded && loaded !== shown) setShown(loaded);
  const data = loaded ?? shown;
  const [open, setOpen] = useState<Open>(null);
  const [unsynced, setUnsynced] = useState(false);
  const trigger = useRef<HTMLElement>(null);
  const label = (role: string) => options.find(option => option.id === role)?.label ?? role;
  /** 준 권한. 바꿨으면 전과 뒤를 함께 보인다. */
  const granted = (before: string[] | null, after: string[] | null) => after === null ? ""
    : ` (${[before, after].filter(roles => roles?.length).map(roles => roles!.map(label).join(", ")).join(" → ")})`;

  function start(event: MouseEvent<HTMLElement>, next: Open) {
    trigger.current = event.currentTarget;
    setOpen(next);
  }

  async function change(input: Change, typed: string) {
    try {
      const result = changeSchema.parse(await request({
        method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ ...input, current_password: typed }),
      }));
      // 내 세션을 끊었으면 이 화면도 끝난다. 다시 열면 로그인 화면으로 간다.
      if (input.action === "revoke_sessions" && input.username === username) {
        window.location.reload();
        return;
      }
      setUnsynced(result.synced === false);
      setOpen(result.temporary ? { kind: "temporary", username: input.username, value: result.temporary } : null);
    } finally {
      // 응답을 받지 못했어도 서버에서는 바뀌었을 수 있다.
      refresh();
    }
  }

  const unread = failed ? <div role="alert" className="grid justify-items-start gap-2 pb-3 text-sm">
    <p><ErrorText>{withRequestId("계정 목록을 불러오지 못했습니다.", thrownRequestId(error))}</ErrorText></p>
    <AdminButton type="button" variant="outline" onClick={retry}>다시 시도</AdminButton>
  </div> : null;
  if (!data) return <SettingsSection title={TITLE} description={DESCRIPTION}>
    {unread ?? <p role="status" className="text-sm text-kt-text-secondary">계정을 불러오는 중입니다.</p>}
  </SettingsSection>;

  const ready = data.state === "ready";
  const mismatch = [...data.roles].sort().join() !== options.map(option => option.id).sort().join();
  return <>
    <SettingsSection title={TITLE} description={DESCRIPTION} actions={ready
      ? <AdminButton type="button" disabled={mismatch} onClick={event => start(event, { kind: "create" })}><PlusIcon aria-hidden="true" />계정 추가</AdminButton> : undefined}>
      <div className="@container/accounts text-sm">
        {unread}
        {data.state === "ready" ? null : <p role="status" className="pb-3 text-kt-text-secondary">{UNAVAILABLE[data.state]}</p>}
        {mismatch ? <p role="alert" className="pb-3">화면과 서버의 권한 목록이 달라 계정을 추가하거나 권한을 바꿀 수 없습니다. 앱의 설정을 확인해 주세요.</p> : null}
        {unsynced ? <p role="alert" className="pb-3">계정은 바꿨지만 앱에 알리지 못했습니다. 다시 로그인하면 반영됩니다.</p> : null}
        <div aria-hidden="true" className={cn("hidden border-b border-kt-border pb-2 text-xs text-kt-text-secondary", COLUMNS)}>
          <span>아이디</span><span>권한</span><span>상태</span><span>마지막 로그인</span><span>실패(24시간)</span><span />
        </div>
        <ul aria-label="관리자 계정 목록">
          {data.accounts.map(account => <AccountRow key={account.username} account={account} label={label}
            onManage={ready ? event => start(event, { kind: "manage", account }) : undefined} />)}
        </ul>
      </div>
    </SettingsSection>
    <AdminPasswordSection sessionKey={username} title="내 비밀번호" description="바꾸면 다른 기기에서는 로그아웃됩니다." />
    {data.events.length ? <SettingsSection title="최근 계정 변경"><ul className="grid gap-2 text-sm">
      {data.events.map(event => <li key={event.id} className="flex flex-wrap gap-x-4">
        <span className="text-kt-text-secondary tabular-nums">{at(event.at)}</span>
        <span>{subject(event.actor)} {event.target}{EVENTS[event.action] ?? ` ${event.action}`}{granted(event.roles_before, event.roles_after)}</span>
      </li>)}
    </ul></SettingsSection> : null}
    <AccountDialogs open={open} setOpen={setOpen} options={options} locked={mismatch} change={change} trigger={trigger} dialogClassName={dialogClassName} />
  </>;
}

/**
 * 계정 목록, 내 비밀번호, 최근 변경. `admin` 권한이 있을 때만 그린다. `session`은 `useAdminSettingsSession`의 결과다.
 *
 * 창에 돌아올 때마다 `sessionKey`가 바뀌므로 그것으로 감싸거나 조건을 걸지 않는다. 다시 그리면 열린 임시 비밀번호 창이
 * 사라진다. 이 구역은 계정이 바뀌거나 로그아웃할 때만 비운다. `roles`는 서버에 준 권한과 같아야 한다.
 */
export function AdminAccountsSection({ session, roles = DEFAULT_ROLE_OPTIONS, dialogClassName }: {
  session: Pick<ReturnType<typeof useAdminSettingsSession>, "sessionKey" | "account">; roles?: readonly AdminRoleOption[];
  /** 이 구역이 여는 모든 창에 더할 class. */
  dialogClassName?: string;
}) {
  if (!session.account?.isAdmin) return null;
  const { username } = session.account;
  return <div data-slot="admin-accounts" className="grid min-w-0 gap-4">
    <Accounts key={username} username={username} sessionKey={session.sessionKey} options={roles} dialogClassName={dialogClassName} />
  </div>;
}

export type AdminFirstPasswordPageProps = {
  homePath?: string; loginPath?: string;
  /** `AdminLoginPage`에 넘기는 것과 같은 값을 넘긴다. 이어서 나오는 두 화면의 바탕색이 같아진다. */
  surfaceClassName?: string;
} & (
  /** `AdminLoginPage`에 넘기는 이름과 메뉴 색을 그대로 넘긴다. 둘 다 생략하면 메뉴 색을 쓰지 않는다. */
  { brand: string; railService: AdminRailService } | { brand?: undefined; railService?: undefined });

/** 임시 비밀번호로 로그인한 계정이 먼저 가는 화면. 앱의 `/password`에 둔다. */
export function AdminFirstPasswordPage({ homePath = "/", loginPath = "/login", surfaceClassName = "", brand, railService }: AdminFirstPasswordPageProps) {
  const [leaving, setLeaving] = useState(false);
  const [failed, setFailed] = useState<string | null>(null);
  async function logout() {
    if (leaving) return;
    setLeaving(true);
    setFailed(null);
    let requestId: string | null = null;
    try {
      const response = await fetch("/api/auth/logout", { method: "POST", credentials: "same-origin", cache: "no-store" });
      if (!response.ok) {
        requestId = await responseRequestId(response);
        throw new Error();
      }
      window.location.replace(loginPath);
    } catch {
      setLeaving(false);
      setFailed(withRequestId("로그아웃하지 못했습니다. 다시 시도해 주세요.", requestId));
    }
  }
  return <main data-slot="admin-first-password" data-kt-surface=""
    className={`flex min-h-dvh flex-col bg-kt-surface-page text-kt-text-primary ${railService ? "lg:flex-row" : "justify-center"} ${surfaceClassName}`}>
    {railService ? <AdminLoginRail service={railService} brand={brand} /> : null}
    <div className={`flex min-w-0 flex-col px-4 py-8 ${railService ? "flex-1 lg:justify-center" : ""}`}>
    <div className="mx-auto grid w-full max-w-md gap-4">
      <SettingsSection headingLevel={1} title="새 비밀번호를 정하세요"
        description="임시 비밀번호로 로그인했습니다. 12자 이상의 새 비밀번호로 바꾸면 계속할 수 있습니다.">
        <AdminPasswordSettings sessionKey="first" first railService={railService} onChanged={() => window.location.replace(homePath)} />
      </SettingsSection>
      <div className="grid justify-items-center gap-2">
        <AdminButton type="button" variant="ghost" loading={leaving} onClick={() => void logout()}><LogOutIcon aria-hidden="true" />로그아웃</AdminButton>
        {failed ? <p role="alert" className="text-sm"><ErrorText>{failed}</ErrorText></p> : null}
      </div>
    </div>
    </div>
  </main>;
}
