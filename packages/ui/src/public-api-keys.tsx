// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 외부에 발급한 키의 목록, 발급, 바꾸기, 폐기, 사용량(docs/runbooks/api-callers.md). 인증과 전송은 앱의 어댑터가 맡는다.
"use client";

import { ChartColumn, KeyRound, TriangleAlert } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";

import { AdminSectionCard } from "./admin-section-card.js";
import { Badge } from "./badge.js";
import { Button } from "./button.js";
import { SMALL_LIST } from "./ops-collection-parts.js";
import { OpsScreenFallback } from "./ops-screen-parts.js";
import { ChangeKeyDialog, IssueKeyDialog, IssuedKeyDialog, RevokeKeyDialog, type ScopeOption } from "./public-api-key-dialogs.js";
import {
  DEFAULT_EXTERNAL_KEY_LIMITS, PUBLIC_READ_SCOPE, expiryText, formatCount, isLive, keyName, keyState, lastUsedText, placeText,
  type ExternalKey, type ExternalKeyChanges, type ExternalKeyIssue, type ExternalKeyIssued, type ExternalKeyLimits, type ExternalKeyPlace,
  type ExternalKeyState, type ExternalKeyUsage,
} from "./public-api-key-model.js";
import { KEY_LAYOUT } from "./public-api-key-layout.js";
import { KeyUsage } from "./public-api-key-usage.js";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "./table.js";
import { cn } from "./utils.js";

export { DEFAULT_EXTERNAL_KEY_LIMITS } from "./public-api-key-model.js";
export type {
  ExternalKey, ExternalKeyChanges, ExternalKeyIssue, ExternalKeyIssued, ExternalKeyLimits, ExternalKeyPlace, ExternalKeyUsage,
} from "./public-api-key-model.js";

export type ExternalKeysScreenProps = {
  /** 목록. 아직 없으면 `undefined`. 다시 읽는 동안에는 앞의 목록을 그대로 둔다. */
  keys: readonly ExternalKey[] | undefined;
  loading?: boolean;
  /** 사람에게 보일 문구. 있으면 목록 대신(목록이 있으면 그 위에) 보인다. */
  error?: string | null;
  onRetry?: () => void;
  /** 관리자가 아니면 거짓. 보기만 한다. 서버도 따로 확인해야 한다. */
  canEdit?: boolean;
  /** 원문은 이 화면이 한 번 보이고 버린다. 앱은 응답을 캐시나 로그에 남기지 않는다. */
  onIssue: (input: ExternalKeyIssue) => Promise<ExternalKeyIssued>;
  /** 바뀐 항목만 온다. */
  onChange: (id: string, changes: ExternalKeyChanges) => Promise<unknown>;
  /** 만료된 키에도 온다. */
  onRevoke: (id: string) => Promise<unknown>;
  /**
   * 목록을 다시 읽는다. 위 세 요청이 끝나면(실패해도) 화면이 부르므로 세 함수는 요청만 보낸다.
   * 여기서 실패해도 요청의 결과는 바뀌지 않는다. 읽지 못했으면 `error`로 알린다.
   */
  onRefresh: () => unknown;
  /** 한국 날짜로 30일 치. */
  loadUsage: (id: string, signal: AbortSignal) => Promise<readonly ExternalKeyUsage[]>;
  /** 발급할 수 있는 권한. 기본은 공개 자료 읽기 하나다. */
  scopes?: readonly ScopeOption[];
  /** 주소에 붙이는 키를 받지 않는 앱은 `["server"]`만 준다. */
  places?: readonly ExternalKeyPlace[];
  limits?: Readonly<Record<ExternalKeyPlace, ExternalKeyLimits>>;
  /** 사용량을 볼 키. 주소로 관리하면 둘을 함께 준다. 없으면 화면이 기억한다. */
  usageKeyId?: string | null;
  onUsageKeyChange?: (id: string | null) => void;
  /** 이 화면이 여는 모든 창에 더할 class. */
  dialogClassName?: string;
  /** 시험과 화면 캡처에서 시각을 고정한다. */
  now?: number;
};

const DEFAULT_SCOPES: readonly ScopeOption[] = [{ value: PUBLIC_READ_SCOPE, label: "공개 자료 읽기" }];
const DEFAULT_PLACES: readonly ExternalKeyPlace[] = ["server", "browser"];
const STATES: Record<ExternalKeyState, readonly ["success" | "warning" | "neutral", string]> = {
  active: ["success", "사용 중"], soon: ["warning", "곧 만료"], expired: ["neutral", "만료됨"], revoked: ["neutral", "폐기됨"],
};

type RowProps = { item: ExternalKey; now: number };
type Open = { kind: "issue" } | { kind: "issued"; issued: ExternalKeyIssued } | { kind: "change" | "revoke"; item: ExternalKey };

function KeyBadge({ item, now }: RowProps) {
  const [variant, label] = STATES[keyState(item, now)];
  return <Badge variant={variant}>{label}</Badge>;
}

function KeyTitle({ item, place }: { item: ExternalKey; place: string }) {
  return (
    <div className="min-w-0 wrap-anywhere">
      <div className="font-medium">{keyName(item)}</div>
      <div className="text-xs text-kt-text-secondary"><span className="font-mono">…{item.key_hint}</span> · {place}</div>
    </div>
  );
}

function TodayUsage({ item, now }: RowProps) {
  if (!isLive(item, now)) return <span className="text-kt-text-secondary">–</span>;
  const { today_requests: used, today_limited: blocked, per_day: limit } = item;
  const ratio = limit === null ? 0 : Math.min(1, used / limit);
  return (
    <div className="grid min-w-0 gap-1">
      <span className="text-sm tabular-nums">{formatCount(used)}<span className="text-kt-text-secondary">{limit === null ? "회 · 한도 없음" : ` / ${formatCount(limit)}회`}</span></span>
      {limit !== null && (
        <span aria-hidden="true" className="block h-1.5 overflow-hidden rounded-full bg-kt-surface-muted">
          <span className={cn("block h-full rounded-full", ratio > 0.9 ? "bg-kt-warning" : "bg-kt-brand")} style={{ width: `${used ? Math.max(2, ratio * 100) : 0}%` }} />
        </span>
      )}
      {blocked > 0 && <span className="flex items-center gap-1 text-xs text-kt-warning"><TriangleAlert aria-hidden="true" className="size-3 shrink-0" />한도를 넘어 {formatCount(blocked)}회 막음</span>}
    </div>
  );
}

function EditActions({ item, now, onOpen }: RowProps & { onOpen?: (open: Open) => void }) {
  const state = keyState(item, now);
  if (!onOpen || state === "revoked") return null;
  return (
    <>
      {state !== "expired" && <Button type="button" size="sm" variant="outline" aria-label={`${keyName(item)} 키 바꾸기`} onClick={() => onOpen({ kind: "change", item })}>바꾸기</Button>}
      <Button type="button" size="sm" variant="destructive" aria-label={`${keyName(item)} 키 폐기`} onClick={() => onOpen({ kind: "revoke", item })}>폐기</Button>
    </>
  );
}

const HEAD = ["이름", "권한", "상태", "만료", "마지막 사용", "오늘 사용량"];

function KeyList({ items, now, scopeText, place, onUsage, onOpen }: {
  items: readonly ExternalKey[]; now: number; scopeText: (item: ExternalKey) => string; place: (item: ExternalKey) => string; onUsage: (id: string) => void; onOpen?: (open: Open) => void;
}) {
  const actions = (item: ExternalKey) => (
    <div className="flex flex-wrap gap-2 lg:flex-nowrap lg:justify-end">
      <Button type="button" size="sm" variant="outline" aria-label={`${keyName(item)} 키 사용량`} onClick={() => onUsage(item.id)}><ChartColumn aria-hidden="true" />사용량</Button>
      <EditActions item={item} now={now} onOpen={onOpen} />
    </div>
  );
  return (
    <>
      <div className="hidden lg:block">
        <Table aria-label="외부에 발급한 키">
          <TableHeader><TableRow>{HEAD.map((name) => <TableHead key={name}>{name}</TableHead>)}<TableHead><span className="sr-only">작업</span></TableHead></TableRow></TableHeader>
          <TableBody>{items.map((item) => (
            <TableRow key={item.id} data-state-name={keyState(item, now)} className={cn("[&>td]:whitespace-normal", !isLive(item, now) && "text-kt-text-secondary")}>
              <TableCell className="min-w-40"><KeyTitle item={item} place={place(item)} /></TableCell>
              <TableCell>{scopeText(item)}</TableCell>
              <TableCell><KeyBadge item={item} now={now} /></TableCell>
              <TableCell>{expiryText(item, now)}</TableCell>
              <TableCell>{lastUsedText(item, now)}</TableCell>
              <TableCell className="w-44"><TodayUsage item={item} now={now} /></TableCell>
              <TableCell>{actions(item)}</TableCell>
            </TableRow>
          ))}</TableBody>
        </Table>
      </div>
      <ul aria-label="외부에 발급한 키" className="m-0 list-none divide-y divide-kt-border p-0 lg:hidden">{items.map((item) => (
        <li key={item.id} className="grid gap-2 py-4 first:pt-0">
          <div className="flex items-start justify-between gap-2"><KeyTitle item={item} place={place(item)} /><span className="shrink-0"><KeyBadge item={item} now={now} /></span></div>
          <dl className={cn(SMALL_LIST, "gap-y-1.5 text-sm")}>
            <dt>권한</dt><dd>{scopeText(item)}</dd>
            <dt>만료</dt><dd>{expiryText(item, now)}</dd>
            <dt>마지막 사용</dt><dd>{lastUsedText(item, now)}</dd>
            {isLive(item, now) && <><dt>오늘 사용량</dt><dd className="min-w-0"><TodayUsage item={item} now={now} /></dd></>}
          </dl>
          {actions(item)}
        </li>
      ))}</ul>
    </>
  );
}

/** 결과 안내. 폐기한 버튼은 사라지므로 초점을 여기로 옮긴다. */
function useNotice() {
  const ref = useRef<HTMLParagraphElement>(null);
  const [notice, setNotice] = useState<{ text: string; focus: boolean } | null>(null);
  useEffect(() => {
    if (!notice?.focus) return;
    // 창이 닫히며 초점을 되돌린 다음에 옮긴다.
    const timer = setTimeout(() => ref.current?.focus(), 50);
    return () => clearTimeout(timer);
  }, [notice]);
  return {
    say: (text: string, focus = false) => setNotice({ text, focus }),
    clear: () => setNotice(null),
    node: <p ref={ref} role="status" tabIndex={-1} className="rounded-kt-control border border-kt-border bg-kt-info-tint px-3 py-2 text-sm empty:hidden">{notice?.text}</p>,
  };
}

function Dialogs({ open, setOpen, props, scopes, scopeText, now, say }: {
  open: Open | null; setOpen: (open: Open | null) => void; props: ExternalKeysScreenProps; scopes: readonly ScopeOption[];
  scopeText: (item: ExternalKey) => string; now: number; say: (text: string, focus?: boolean) => void;
}) {
  const { dialogClassName, places = DEFAULT_PLACES } = props;
  const close = () => setOpen(null);
  // 목록을 읽지 못한 것이 요청의 실패로 보이지 않게 따로 부른다. 응답을 받지 못했어도 서버에서는 바뀌었을 수 있어 늘 부른다.
  const send = async <T,>(request: Promise<T>) => {
    try {
      return await request;
    } finally {
      void Promise.resolve().then(props.onRefresh).catch(() => undefined);
    }
  };
  if (props.canEdit === false) return null;
  if (open?.kind === "issue") return (
    <IssueKeyDialog scopes={scopes} places={places} limits={props.limits ?? DEFAULT_EXTERNAL_KEY_LIMITS} now={now} onClose={close} dialogClassName={dialogClassName}
      onIssue={async (input) => {
        const issued = await send(props.onIssue(input));
        if (typeof issued?.api_key !== "string" || !issued.api_key) throw new Error("발급 응답에 키가 없습니다");
        setOpen({ kind: "issued", issued });
      }} />
  );
  if (open?.kind === "issued") return <IssuedKeyDialog issued={open.issued} allowBrowser={places.includes("browser")} now={now} dialogClassName={dialogClassName} onClose={() => { close(); say(`‘${keyName(open.issued.item)}’ 키를 발급했습니다.`, true); }} />;
  if (open?.kind === "change") return (
    <ChangeKeyDialog item={open.item} scopeText={scopeText(open.item)} allowBrowser={places.includes("browser")} place={placeText(open.item, places)} now={now} onClose={close} dialogClassName={dialogClassName}
      onChange={async (changes) => { await send(props.onChange(open.item.id, changes)); close(); say(`‘${keyName(open.item)}’ 키를 바꿨습니다. 몇 초 안에 적용됩니다.`); }} />
  );
  if (open?.kind === "revoke") return (
    <RevokeKeyDialog item={open.item} now={now} onClose={close} dialogClassName={dialogClassName}
      onRevoke={async () => { await send(props.onRevoke(open.item.id)); close(); say(`‘${keyName(open.item)}’ 키를 폐기했습니다.`, true); }} />
  );
  return null;
}

function useNow(fixed: number | undefined, keys: readonly ExternalKey[] | undefined) {
  const [read, setRead] = useState(() => ({ keys, at: Date.now() }));
  if (read.keys !== keys) setRead({ keys, at: Date.now() });
  return fixed ?? read.at;
}

function ListCard({ keys, loading = false, error, onRetry, children, action }: Pick<ExternalKeysScreenProps, "keys" | "loading" | "error" | "onRetry"> & { children: ReactNode; action: ReactNode }) {
  return (
    <AdminSectionCard title="외부에 발급한 키" description="다른 사람이나 앱이 공개 자료를 읽을 때 씁니다. 관리 기능과 내부 기능에는 쓸 수 없습니다." actions={action}>
      {(error || !keys) && <OpsScreenFallback slot="external-keys" loading={loading} error={error ?? null} onRetry={onRetry} />}
      {keys?.length === 0 && <p className="text-sm text-kt-text-secondary">발급한 키가 없습니다.</p>}
      {children}
    </AdminSectionCard>
  );
}

/** 외부 키 화면. 목록에서 "사용량"을 누르면 그 키의 사용량으로 바뀐다. */
export function ExternalKeysScreen(props: ExternalKeysScreenProps) {
  // 권한을 잃으면 진행 중인 요청의 콜백도 이전 트리에 남긴다. 계정 교체 시 호출자는 세션별 key를 쓴다.
  return <ExternalKeysSession key={props.canEdit === false ? "viewer" : "editor"} {...props} />;
}

function ExternalKeysSession(props: ExternalKeysScreenProps) {
  const { keys, canEdit = true, scopes = DEFAULT_SCOPES, places = DEFAULT_PLACES } = props;
  const now = useNow(props.now, keys);
  const [own, setOwn] = useState<string | null>(null);
  const [open, setOpen] = useState<Open | null>(null);
  const { say, clear, node } = useNotice();
  const usageId = props.usageKeyId === undefined ? own : props.usageKeyId;
  const show = (id: string | null) => { clear(); setOwn(id); props.onUsageKeyChange?.(id); };
  const scopeText = (item: ExternalKey) => item.scopes.map((value) => scopes.find((option) => option.value === value)?.label ?? value).join(", ");
  const place = (item: ExternalKey) => placeText(item, places);
  const edit = canEdit ? setOpen : undefined;
  const current = keys?.find((item) => item.id === usageId);
  return (
    <div data-slot="external-keys" className={cn(KEY_LAYOUT, "grid min-w-0 gap-4")}>
      {node}
      {usageId !== null && current ? (
        <KeyUsage key={current.id} item={current} scopeText={scopeText(current)} place={place(current)} load={props.loadUsage} now={now}
          actions={<div className="inline-flex flex-wrap gap-2"><Button type="button" size="sm" variant="outline" onClick={() => show(null)}>목록으로</Button><EditActions item={current} now={now} onOpen={edit} /></div>} />
      ) : (
        <ListCard {...props} action={canEdit ? <Button type="button" size="sm" onClick={() => { clear(); setOpen({ kind: "issue" }); }}><KeyRound aria-hidden="true" />키 발급</Button> : undefined}>
          {keys && keys.length > 0 && <KeyList items={keys} now={now} scopeText={scopeText} place={place} onUsage={show} onOpen={edit} />}
        </ListCard>
      )}
      <Dialogs open={open} setOpen={setOpen} props={props} scopes={scopes} scopeText={scopeText} now={now} say={say} />
    </div>
  );
}
