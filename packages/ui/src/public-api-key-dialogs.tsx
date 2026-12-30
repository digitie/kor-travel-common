// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 외부 키의 발급, 발급 결과, 바꾸기, 폐기 창. 키의 원문은 결과 창이 열려 있는 동안만 메모리에 있다.
"use client";

import { Check, Circle, CircleDot, Copy } from "lucide-react";
import { useId, useRef, useState, type ReactNode } from "react";

import {
  AlertDialog, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "./alert-dialog.js";
import { Button } from "./button.js";
import { useClipboardCopy } from "./copy-button.js";
import { useDialogFocusReturn } from "./dialog-focus-return.js";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "./dialog.js";
import { Input } from "./input.js";
import { Label } from "./label.js";
import { NativeSelect, NativeSelectOption } from "./native-select.js";
import {
  expiryFromChoice, expiryText, formatCount, keyName, keyState, lastUsedText, limitText, parseLimit, parseSites,
  type ExpiryChoice, type ExternalKey, type ExternalKeyChanges, type ExternalKeyIssue, type ExternalKeyIssued, type ExternalKeyLimits,
  type ExternalKeyPlace,
} from "./public-api-key-model.js";
import { KEY_DIALOG, KEY_FOOTER } from "./public-api-key-layout.js";
import { cn } from "./utils.js";

export type ScopeOption = { value: string; label: string };
type DialogClass = { dialogClassName?: string };
const HELP = "text-xs text-kt-text-secondary break-keep";
const DETAILS = "grid grid-cols-[6.5rem_minmax(0,1fr)] gap-x-3 gap-y-1.5 text-sm [&_dd]:wrap-anywhere [&_dt]:text-kt-text-secondary";

function Field({ label, id, help, error, children }: { label: string; id: string; help?: string; error?: string | null; children: ReactNode }) {
  return (
    <div className="grid min-w-0 content-start gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children}
      {(error || help) && <p id={`${id}-help`} className={error ? "text-xs text-kt-destructive break-keep" : HELP}>{error || help}</p>}
    </div>
  );
}

/** 처리하는 동안 두 번 누르지 못하게 한다. 예외의 원문은 값이 섞일 수 있어 보이지 않는다. */
export function useKeyTask(message: string) {
  const running = useRef(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function run(task: () => Promise<void>) {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    setError(null);
    try {
      await task();
    } catch {
      setError(message);
    } finally {
      running.current = false;
      setBusy(false);
    }
  }
  return { busy, error, run };
}

type LimitDraft = { expiry: ExpiryChoice; date: string; minute: string; day: string };
const limitDraft = (limits: ExternalKeyLimits) => ({ minute: limits.perMinute === null ? "" : formatCount(limits.perMinute), day: limits.perDay === null ? "" : formatCount(limits.perDay) });

function readLimits(draft: LimitDraft, current: string | null, now: number) {
  const values = {
    per_minute: parseLimit(draft.minute), per_day: parseLimit(draft.day),
    expires_at: expiryFromChoice(draft.expiry, draft.date, current, now),
  };
  const valid = values.per_minute !== undefined && values.per_day !== undefined && values.expires_at !== undefined;
  return { values, ready: valid ? (values as Pick<ExternalKeyIssue, "per_minute" | "per_day" | "expires_at">) : null };
}

/** 만료와 한도 세 칸. 발급 창과 바꾸기 창이 함께 쓴다. */
function LimitFields({ draft, set, values, keep, help = "", disabled }: {
  draft: LimitDraft; set: (part: Partial<LimitDraft>) => void; values: ReturnType<typeof readLimits>["values"];
  /** 바꾸기 창이면 참. "그대로"와 날짜 고르기를 더한다. */
  keep?: boolean; help?: string; disabled: boolean;
}) {
  const id = useId();
  const wrong = values.per_minute === undefined || values.per_day === undefined;
  const limits = [["minute", "1분 한도(회)", values.per_minute], ["day", "하루 한도(회)", values.per_day]] as const;
  return (
    <div className="grid gap-3">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        <div className="col-span-2 grid min-w-0 content-start gap-3 sm:col-span-1">
        <Field label="만료" id={`${id}expiry`}>
          <NativeSelect id={`${id}expiry`} className="w-full" value={draft.expiry} disabled={disabled} onChange={(event) => set({ expiry: event.target.value as ExpiryChoice })}>
            {keep && <NativeSelectOption value="keep">그대로</NativeSelectOption>}
            <NativeSelectOption value="90d">{keep ? "오늘부터 90일" : "90일"}</NativeSelectOption>
            <NativeSelectOption value="1y">{keep ? "오늘부터 1년" : "1년"}</NativeSelectOption>
            {keep && <NativeSelectOption value="date">날짜 고르기</NativeSelectOption>}
            <NativeSelectOption value="none">없음</NativeSelectOption>
          </NativeSelect>
        </Field>
          {draft.expiry === "date" && (
            <Field label="만료일" id={`${id}date`} error={draft.date && values.expires_at === undefined ? "오늘이나 앞으로의 날짜를 고르세요." : null} help="그날 밤 12시까지 쓸 수 있습니다.">
              <Input id={`${id}date`} type="date" value={draft.date} disabled={disabled} aria-describedby={`${id}date-help`} onChange={(event) => set({ date: event.target.value })} />
            </Field>
          )}
        </div>
        {limits.map(([name, label, value]) => (
          <Field key={name} label={label} id={`${id}${name}`}>
            <Input id={`${id}${name}`} inputMode="numeric" autoComplete="off" placeholder="없음" value={draft[name]} disabled={disabled}
              aria-invalid={value === undefined || undefined} aria-describedby={`${id}limits`} onChange={(event) => set({ [name]: event.target.value })} />
          </Field>
        ))}
      </div>
      <p id={`${id}limits`} className={wrong ? "text-xs text-kt-destructive break-keep" : HELP}>{wrong ? "한도는 1 이상의 숫자로 적으세요." : `한도를 비우면 제한하지 않습니다.${help}`}</p>
    </div>
  );
}

function SitesField({ browser, value, sites, onChange, disabled }: { browser: boolean; value: string; sites: string[] | undefined; onChange: (value: string) => void; disabled: boolean }) {
  const id = useId();
  const error = browser && value.trim() && !sites?.length ? "https://example.com처럼 주소의 앞부분만 적으세요." : null;
  return (
    <Field label="쓸 수 있는 사이트" id={id} error={error}
      help={browser ? "여러 곳이면 쉼표로 나눕니다. 브라우저 밖에서는 주소를 꾸밀 수 있어 완전한 보호는 아닙니다." : "서버나 앱은 요청 헤더로 키를 보내므로 사이트를 지정하지 않습니다."}>
      <Input id={id} value={browser ? value : "해당 없음"} disabled={!browser || disabled} inputMode="url" autoComplete="off" spellCheck={false} placeholder="https://example.com"
        aria-invalid={error ? true : undefined} aria-describedby={`${id}-help`} onChange={(event) => onChange(event.target.value)} />
    </Field>
  );
}

const PLACES = [
  ["server", "서버나 앱", "요청 헤더로 보냅니다. 권장합니다."],
  ["browser", "브라우저 지도", "주소에 붙입니다. 헤더 전용이면 쓸 수 없습니다."],
] as const;

function PlaceFields({ places, value, onChange, disabled }: { places: readonly ExternalKeyPlace[]; value: ExternalKeyPlace; onChange: (value: ExternalKeyPlace) => void; disabled: boolean }) {
  const id = useId();
  return (
    <fieldset className="grid min-w-0 gap-2" disabled={disabled}>
      <legend className="mb-1.5 text-sm font-medium">쓰는 곳</legend>
      {PLACES.map(([name, title, help]) => {
        const available = places.includes(name);
        const Indicator = name === value ? CircleDot : Circle;
        const reason = name === "browser" ? "이 서비스는 요청 헤더만 받습니다." : "이 서비스는 브라우저 키만 받습니다.";
        return (
          <label key={name} htmlFor={id + name} className={cn(
            "relative flex min-h-[44px] min-w-0 items-center gap-2.5 rounded-lg border px-3 py-2 has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-kt-focus",
            name === value ? "border-kt-brand bg-kt-brand-tint" : "border-kt-control-line",
            !available && "bg-kt-surface-muted text-kt-text-secondary",
          )}>
            <input id={id + name} type="radio" name={id} value={name} checked={name === value} disabled={!available}
              className="absolute inset-0 m-0 size-full cursor-pointer opacity-0 disabled:cursor-not-allowed"
              title={available ? undefined : reason} aria-labelledby={id + name + "-title"} aria-describedby={id + name + "-help"}
              onChange={() => { if (available) onChange(name); }} />
            <Indicator aria-hidden="true" className="pointer-events-none size-4 shrink-0" />
            <span className="pointer-events-none grid min-w-0 flex-1 gap-0.5">
              <span id={id + name + "-title"} className="text-sm font-medium">{title}</span>
              <span id={id + name + "-help"} className={HELP}>{help}</span>
            </span>
          </label>
        );
      })}
    </fieldset>
  );
}

function ScopeField({ options, value, onChange, disabled }: { options: readonly ScopeOption[]; value: string; onChange: (value: string) => void; disabled: boolean }) {
  const id = useId();
  if (options.length < 2) return <div className="grid gap-1.5 text-sm"><span className="font-medium">권한</span><span>{options[0]?.label}</span></div>;
  return (
    <Field label="권한" id={id}>
      <NativeSelect id={id} className="w-full" value={value} disabled={disabled} onChange={(event) => onChange(event.target.value)}>
        {options.map((option) => <NativeSelectOption key={option.value} value={option.value}>{option.label}</NativeSelectOption>)}
      </NativeSelect>
    </Field>
  );
}

function FormDialog({ title, description, submit, ready, task, onSubmit, onClose, children, dialogClassName }: DialogClass & {
  title: string; description: string; submit: string; ready: boolean; task: Pick<ReturnType<typeof useKeyTask>, "busy" | "error">;
  onSubmit: () => void; onClose: () => void; children: ReactNode;
}) {
  const focus = useDialogFocusReturn();
  const close = () => { if (!task.busy) onClose(); };
  return (
    <Dialog open onOpenChange={(open) => { if (!open) close(); }}>
      <DialogContent className={cn(KEY_DIALOG, "flex max-w-lg flex-col gap-0 p-0", dialogClassName)} {...focus}>
        <DialogHeader className="shrink-0 p-4"><DialogTitle>{title}</DialogTitle><DialogDescription>{description}</DialogDescription></DialogHeader>
        <form className="contents" noValidate onSubmit={(event) => { event.preventDefault(); if (ready && !task.busy) onSubmit(); }}>
          <div className="grid min-h-24 min-w-0 gap-4 overflow-y-auto overscroll-contain scroll-py-2 px-4 pt-1 pb-4">{children}</div>
          {task.error && <p role="alert" className="text-sm text-kt-destructive break-keep">{task.error}</p>}
          <DialogFooter className={cn(KEY_FOOTER, "mx-0 mb-0 shrink-0")}>
            <Button type="button" variant="outline" disabled={task.busy} onClick={close}>취소</Button>
            <Button type="submit" loading={task.busy} disabled={!ready}>{submit}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export function IssueKeyDialog({ scopes, places, limits, now, labelMaxLength = 80, onIssue, onClose, dialogClassName }: DialogClass & {
  scopes: readonly ScopeOption[]; places: readonly ExternalKeyPlace[]; limits: Readonly<Record<ExternalKeyPlace, ExternalKeyLimits>>;
  now: number; labelMaxLength?: number; onIssue: (input: ExternalKeyIssue) => Promise<void>; onClose: () => void;
}) {
  const id = useId();
  const first = places[0] ?? "server";
  const [label, setLabel] = useState("");
  const [scope, setScope] = useState(scopes[0]?.value ?? "");
  const [place, setPlace] = useState<ExternalKeyPlace>(first);
  const [site, setSite] = useState("");
  const [draft, setDraft] = useState<LimitDraft>({ expiry: "1y", date: "", ...limitDraft(limits[first]) });
  // 창이 열린 사이 허용 범위가 좁아져도 이전 사이트나 브라우저 한도를 보내지 않는다.
  if (places.length && !places.includes(place)) {
    setPlace(first);
    setSite("");
    setDraft({ ...draft, ...limitDraft(limits[first]) });
  }
  const task = useKeyTask("발급하지 못했습니다. 목록에 새 키가 생겼으면 폐기하고 다시 발급하세요.");
  const { values, ready } = readLimits(draft, null, now);
  const sites = place === "browser" ? parseSites(site) : [];
  const name = label.trim();
  const input = places.includes(place) && ready && name && sites && (place === "server" || sites.length) ? { label: name, scopes: [scope], sites, ...ready } : null;
  return (
    <FormDialog title="키 발급" description="값은 발급한 뒤 한 번만 보입니다." submit="발급" ready={input !== null} task={task} onClose={onClose} dialogClassName={dialogClassName}
      onSubmit={() => { if (input) void task.run(() => onIssue(input)); }}>
      <Field label="이름" id={id} help="누가 어디에 쓰는지 알아볼 수 있게 적습니다.">
        <Input id={id} value={label} maxLength={labelMaxLength} autoComplete="off" disabled={task.busy} aria-describedby={`${id}-help`} onChange={(event) => setLabel(event.target.value)} />
      </Field>
      <ScopeField options={scopes} value={scope} onChange={setScope} disabled={task.busy} />
      <PlaceFields places={places} value={place} disabled={task.busy} onChange={(next) => { setPlace(next); setDraft({ ...draft, ...limitDraft(limits[next]) }); }} />
      <SitesField browser={place === "browser"} value={site} sites={sites} onChange={setSite} disabled={task.busy} />
      <LimitFields draft={draft} set={(part) => setDraft({ ...draft, ...part })} values={values} disabled={task.busy}
        help={place === "server" ? " 우리 앱끼리 쓰는 키는 한도를 비우고 만료를 ‘없음’으로 고르세요." : ""} />
    </FormDialog>
  );
}

function changesOf(item: ExternalKey, next: Pick<ExternalKeyIssue, "per_minute" | "per_day" | "expires_at">, sites: string[] | null): ExternalKeyChanges {
  const changes: ExternalKeyChanges = {};
  if (next.per_minute !== item.per_minute) changes.per_minute = next.per_minute;
  if (next.per_day !== item.per_day) changes.per_day = next.per_day;
  if (next.expires_at !== item.expires_at) changes.expires_at = next.expires_at;
  if (sites && sites.join() !== [...(item.sites ?? [])].sort().join()) changes.sites = sites;
  return changes;
}

export function ChangeKeyDialog({ item, scopeText, place, allowBrowser, now, onChange, onClose, dialogClassName }: DialogClass & {
  item: ExternalKey; scopeText: string; place: string; allowBrowser: boolean; now: number; onChange: (changes: ExternalKeyChanges) => Promise<void>; onClose: () => void;
}) {
  const browser = allowBrowser && !!item.sites?.length;
  const [site, setSite] = useState(() => item.sites?.join(", ") ?? "");
  const [draft, setDraft] = useState<LimitDraft>({ expiry: "keep", date: "", ...limitDraft({ perMinute: item.per_minute, perDay: item.per_day }) });
  const task = useKeyTask("바꾸지 못했습니다. 창을 닫고 목록을 확인해 주세요.");
  const { values, ready } = readLimits(draft, item.expires_at, now);
  const sites = browser ? parseSites(site) : null;
  const changes = ready && sites !== undefined && (!browser || sites?.length) ? changesOf(item, ready, sites) : null;
  const stops = changes?.per_day != null && item.today_requests >= changes.per_day;
  return (
    <FormDialog title={`‘${keyName(item)}’ 키 바꾸기`} description="키의 값, 권한, 쓰는 곳은 바꿀 수 없습니다. 바꾸려면 새로 발급하세요." submit="저장"
      ready={changes !== null && Object.keys(changes).length > 0} task={task} onClose={onClose} dialogClassName={dialogClassName}
      onSubmit={() => { if (changes) void task.run(() => onChange(changes)); }}>
      <dl className={DETAILS}>
        <dt>키</dt><dd className="font-mono">…{item.key_hint}</dd>
        <dt>권한</dt><dd>{scopeText}</dd>
        <dt>쓰는 곳</dt><dd>{browser ? "브라우저 지도" : item.sites === null ? place : "서버나 앱"}</dd>
        <dt>지금 만료</dt><dd>{expiryText(item, now)}</dd>
      </dl>
      <SitesField browser={browser} value={site} sites={sites ?? undefined} onChange={setSite} disabled={task.busy} />
      <LimitFields draft={draft} set={(part) => setDraft({ ...draft, ...part })} values={values} keep disabled={task.busy} />
      <p role="status" className="text-sm text-kt-warning break-keep empty:hidden">{stops && `오늘 이미 ${formatCount(item.today_requests)}회 불렀습니다. 저장하면 내일까지 이 키의 요청을 막습니다.`}</p>
    </FormDialog>
  );
}

const COPY_FAILED = { unsupported: "자동 복사를 쓸 수 없습니다. 키를 직접 골라 복사하세요.", error: "복사하지 못했습니다. 키를 직접 골라 복사하세요." };

export function IssuedKeyDialog({ issued: { api_key: value, item }, allowBrowser, now, onClose, dialogClassName }: DialogClass & { issued: ExternalKeyIssued; allowBrowser: boolean; now: number; onClose: () => void }) {
  const [failure, setFailure] = useState<keyof typeof COPY_FAILED | null>(null);
  const { copied, copy } = useClipboardCopy(value, { onFailure: setFailure });
  const button = useRef<HTMLButtonElement>(null);
  const focus = useDialogFocusReturn({ initialFocus: button });
  return (
    // 바깥을 눌러 실수로 닫으면 값을 다시 볼 수 없다.
    <Dialog open onOpenChange={(open) => { if (!open) onClose(); }}>
      <DialogContent className={cn(KEY_DIALOG, "max-w-lg", dialogClassName)} {...focus} onInteractOutside={(event) => event.preventDefault()}>
        <DialogHeader><DialogTitle>키를 발급했습니다</DialogTitle><DialogDescription>지금 한 번만 보입니다. 닫으면 다시 볼 수 없으니 먼저 복사하세요.</DialogDescription></DialogHeader>
        <div className="grid gap-3">
          <code data-slot="external-key-value" className="rounded-lg border border-kt-border bg-kt-surface-subtle p-3 font-mono text-sm break-all select-all">{value}</code>
          <Button ref={button} type="button" onClick={() => { setFailure(null); void copy(); }}>{copied ? <Check aria-hidden="true" /> : <Copy aria-hidden="true" />}{copied ? "복사됨" : "키 복사"}</Button>
          <p role="status" className="sr-only">{copied ? "키를 복사했습니다." : ""}</p>
          {failure && <p role="alert" className="text-xs text-kt-destructive">{COPY_FAILED[failure]}</p>}
          <dl className={DETAILS}>
            <dt>이름</dt><dd>{keyName(item)}</dd>
            <dt>쓰는 곳</dt><dd>{allowBrowser && item.sites?.length ? `브라우저 지도 · ${item.sites.join(", ")}` : "서버나 앱"}</dd>
            <dt>만료</dt><dd>{expiryText(item, now)}</dd>
            <dt>한도</dt><dd>{limitText(item)}</dd>
          </dl>
        </div>
        <DialogFooter className={KEY_FOOTER}><Button type="button" variant="outline" onClick={onClose}>닫기</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function RevokeKeyDialog({ item, now, onRevoke, onClose, dialogClassName }: DialogClass & { item: ExternalKey; now: number; onRevoke: () => Promise<void>; onClose: () => void }) {
  const task = useKeyTask("폐기하지 못했습니다. 다시 시도해 주세요.");
  const focus = useDialogFocusReturn();
  const used = item.last_used_at === null ? "아직 쓰인 기록이 없습니다." : `마지막 사용은 ${lastUsedText(item, now)}이고 오늘 ${formatCount(item.today_requests)}회 불렀습니다.`;
  const effect = keyState(item, now) === "expired"
    ? "이미 만료되어 요청을 받지 않는 키입니다. 폐기하면 앱을 이전 버전으로 되돌려도 쓸 수 없습니다. 되돌릴 수 없습니다."
    : `몇 초 안에 이 키의 요청을 모두 거절합니다. 되돌릴 수 없고, 다시 쓰려면 새로 발급해야 합니다. ${used}`;
  return (
    <AlertDialog open onOpenChange={(open) => { if (!open && !task.busy) onClose(); }}>
      <AlertDialogContent className={cn(KEY_DIALOG, dialogClassName)} {...focus}>
        <AlertDialogHeader>
          <AlertDialogTitle>‘{keyName(item)}’ 키를 폐기할까요?</AlertDialogTitle>
          <AlertDialogDescription>{effect}</AlertDialogDescription>
        </AlertDialogHeader>
        {task.error && <p role="alert" className="text-sm text-kt-destructive">{task.error}</p>}
        <AlertDialogFooter className={KEY_FOOTER}>
          <AlertDialogCancel size="sm" variant="outline" disabled={task.busy}>취소</AlertDialogCancel>
          <Button type="button" size="sm" variant="destructive-solid" loading={task.busy} onClick={() => void task.run(onRevoke)}>폐기</Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
