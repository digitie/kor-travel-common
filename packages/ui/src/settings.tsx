// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 관리 화면 "설정"의 공용 구역. 저장·인증·전송(봉투, 멱등 키)은 앱이 어댑터로 주입한다.
// 공용 부품으로 새로 작성했다. Map·Geo·Concierge 화면의 동작만 참고했고 소비자 코드를 복사하지 않았다.
"use client";

import { CheckIcon, CopyIcon, KeyRoundIcon, SaveIcon, Trash2Icon } from "lucide-react";
import { Fragment, type ComponentProps, useEffect, useId, useRef, useState, type ReactNode, type RefObject } from "react";
import { z } from "zod";

import { AdminAlert, AdminButton, AlertActions, AlertDescription } from "./admin-feedback.js";
import { AdminSectionCard } from "./admin-section-card.js";
import { AlertDialogCancel } from "./alert-dialog.js";
import { Badge } from "./badge.js";
import { Button } from "./button.js";
import { TriggerConfirm } from "./confirm-dialog.js";
import { useClipboardCopy } from "./copy-button.js";
import { Input } from "./input.js";
import { NativeSelect, NativeSelectOption } from "./native-select.js";
import { formatKst } from "./ops-time-format.js";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "./table.js";
import { authAuditReasonLabel } from "./admin-auth-reasons.js";
import { AdminPasswordSettings, ApiCheckList } from "./settings-management.js";
import { validSettingsSession, type SettingsState } from "./settings-query.js";
import { cn } from "./utils.js";

const NULL_GLYPH = "—";

export { AdminPasswordSettings, ApiCheckList, authAuditReasonLabel };
export {
  useAdminSettingsSession, useSettingsQuery, useSettingsSessionGuard,
  type AdminSettingsAccount, type AdminSettingsSessionOptions, type SettingsQueryOptions, type SettingsSessionGuardOptions, type SettingsState,
} from "./settings-query.js";

export type SettingsNoticeTone = "success" | "error" | "info";

export interface SettingsNotice {
  tone: SettingsNoticeTone;
  message: ReactNode;
}

export interface SettingsSaveBar {
  onSave: () => void;
  /** 기본 `저장`. */
  label?: string;
  disabled?: boolean;
  disabledReason?: string;
  pending?: boolean;
  notice?: SettingsNotice | null;
  /** 결과 안내로 초점을 옮길 때 쓴다. */
  noticeRef?: RefObject<HTMLParagraphElement | null>;
  /** 지정하면 저장 버튼이 이 id의 form을 제출한다(Enter 제출). */
  formId?: string;
}

export interface SettingsSectionProps {
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  headingLevel?: 1 | 2 | 3 | 4 | 5 | 6;
  ariaLabel?: string;
  className?: string;
  children?: ReactNode;
  /** 지정하면 카드 하단에 저장 버튼과 결과 안내를 둔다. */
  save?: SettingsSaveBar;
}

type Phase = "idle" | "pending" | "success" | "error";

/** 렌더 전 중복 실행을 막는다. 예외 원문은 비밀이 섞일 수 있어 표시하지 않는다. */
function useAction() {
  const [phase, setPhase] = useState<Phase>("idle");
  const busy = useRef(false);
  async function run(task: () => Promise<void>): Promise<boolean> {
    if (busy.current) return false;
    busy.current = true;
    setPhase("pending");
    try {
      await task();
      setPhase("success");
      return true;
    } catch {
      setPhase("error");
      return false;
    } finally {
      busy.current = false;
    }
  }
  return { phase, run, reset: () => setPhase("idle") };
}

/** 오류가 아닌 비어 있는 값(빈 문자열 포함)은 오류로 보지 않는다. */
function hasError(error: ReactNode) {
  return error !== undefined && error !== null && error !== false && error !== "";
}

/** 앱이 넘긴 오류. 글자면 요청 번호를 나눠 그리고, 앱이 그린 화면은 그대로 둔다. */
function errorNode(error: ReactNode) {
  return typeof error === "string" ? <ErrorText>{error}</ErrorText> : error;
}

function SettingsNoticeText({ notice, noticeRef }: { notice?: SettingsNotice | null; noticeRef?: RefObject<HTMLParagraphElement | null> }) {
  // 상태 영역은 항상 두어 처음 나타나는 문구도 읽히게 하고, 오류는 별도 alert 요소로 새로 그린다.
  const error = notice?.tone === "error";
  return (
    <>
      <p data-slot="settings-notice" data-tone={error ? undefined : notice?.tone} role="status" ref={noticeRef} tabIndex={-1}
        className={cn("min-w-0 text-[length:var(--text-kt-xs)] break-keep wrap-anywhere focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-kt-focus",
          notice?.tone === "success" ? "text-kt-success" : "text-muted-foreground")}>
        {error ? null : notice?.message}
      </p>
      {error ? (
        <p data-slot="settings-notice" data-tone="error" role="alert"
          className="min-w-0 text-[length:var(--text-kt-xs)] text-destructive break-keep wrap-anywhere">{errorNode(notice.message)}</p>
      ) : null}
    </>
  );
}

/** 제목·설명·본문과 선택적인 저장 막대를 가진 설정 구역. */
export function SettingsSection({
  title, description, actions, headingLevel = 2, ariaLabel, className, children, save,
}: SettingsSectionProps) {
  const footer = save ? (
    <div data-slot="settings-save-bar" className="flex w-full min-w-0 flex-wrap items-center justify-end gap-x-3 gap-y-2">
      <SettingsNoticeText notice={save.notice} noticeRef={save.noticeRef} />
      <AdminButton type={save.formId ? "submit" : "button"} form={save.formId} loading={save.pending === true} disabled={save.disabled}
        disabledReason={save.disabledReason}
        onClick={save.formId ? undefined : () => { if (!save.pending && !save.disabled) save.onSave(); }}>
        <SaveIcon aria-hidden="true" />{save.label?.trim() || "저장"}
      </AdminButton>
    </div>
  ) : undefined;
  return (
    <div data-slot="settings-section" className={cn("min-w-0", className)}>
      <AdminSectionCard title={title} description={description} actions={actions} headingLevel={headingLevel}
        ariaLabel={ariaLabel} footer={footer}>
        {children}
      </AdminSectionCard>
    </div>
  );
}

/** 저장한 값은 있는데 읽을 수 없는 이유. Python `kortravelcommon.settings.SecretStatus.error`와 같다. */
export const SECRET_STATUS_ERRORS = ["SECRET_KEY_MISSING", "SECRET_DECRYPT_FAILED"] as const;
export type SecretStatusError = (typeof SECRET_STATUS_ERRORS)[number];

/** 저장된 비밀값의 상태. 값 자체는 절대 담지 않는다. `error`가 있으면 저장한 값을 읽을 수 없다(읽기 전용). */
export interface SecretStatus {
  configured: boolean;
  hint?: string | null;
  error?: SecretStatusError | null;
}

/** 설정 API 응답의 `SecretStatus` 검사. `error`가 없는 이전 응답도 그대로 통과한다. */
export const secretStatusSchema = z.object({
  configured: z.boolean(),
  hint: z.string().nullish(),
  error: z.enum(SECRET_STATUS_ERRORS).nullish(),
});

export type SecretStatusState = "configured" | "missing" | "error";

/** `data-state` 값. 알 수 없는 `error` 문자열도 정상으로 보지 않고 `error`다. */
export function secretStatusState(status: SecretStatus): SecretStatusState {
  const error: unknown = status.error;
  if (typeof error === "string" && error !== "") return "error";
  return status.configured ? "configured" : "missing";
}

/** 읽을 수 없는 비밀값의 안내 문구. 서버 원문은 쓰지 않는다. */
export function secretStatusErrorMessage(error: SecretStatusError | string | null | undefined): string {
  if (error === "SECRET_KEY_MISSING") {
    return "암호화 키가 설정되지 않아 저장된 값을 읽을 수 없습니다. 암호화 키를 설정하기 전에는 변경할 수 없습니다.";
  }
  if (error === "SECRET_DECRYPT_FAILED") {
    return "저장된 값을 현재 암호화 키로 복호화할 수 없습니다. 암호화 키 목록을 확인하기 전에는 변경할 수 없습니다.";
  }
  return "저장된 값을 읽을 수 없습니다. 운영자에게 문의하세요.";
}

const BADGE_TEXT: Record<SecretStatusState, string> = { configured: "설정됨", missing: "미설정", error: "읽을 수 없음" };
const BADGE_TONE: Record<SecretStatusState, string> = { configured: "success", missing: "neutral", error: "error" };

export function SecretStatusBadge({ status, label, className }: {
  status: SecretStatus;
  /** 상태 글자. API가 볼 수 없는 환경 설정을 쓰는 키는 "저장 안 함"처럼 저장 여부만 말한다. 읽을 수 없는 상태는 바꾸지 않는다. */
  label?: string;
  className?: string;
}) {
  const state = secretStatusState(status);
  // 어댑터가 원문을 잘못 넘겨도 끝 4자만 보인다. 미설정이면 힌트를 보이지 않는다.
  const hint = status.configured ? status.hint?.trim().slice(-4) : undefined;
  return (
    <Badge data-slot="secret-status-badge" data-state={state} tone={BADGE_TONE[state]} className={className}>
      {(state === "error" ? undefined : label?.trim()) || BADGE_TEXT[state]}
      {hint ? <span className="font-mono">····{hint}</span> : null}
    </Badge>
  );
}

function SecretErrorText({ status, id, clearable = false }: { status: SecretStatus; id?: string; clearable?: boolean }) {
  if (secretStatusState(status) !== "error") return null;
  return (
    <p id={id} data-slot="secret-field-error" className="text-[length:var(--text-kt-xs)] text-destructive break-keep wrap-anywhere">
      {clearable && status.error === "SECRET_DECRYPT_FAILED"
        ? "저장된 값을 현재 암호화 키로 복호화할 수 없습니다. 암호화 키 목록을 확인하거나, 저장한 값을 지우고 새로 입력하세요."
        : secretStatusErrorMessage(status.error)}
    </p>
  );
}

/** 값의 출처와 마지막 변경. 넘기지 않으면 보이지 않는다. */
export interface SecretOrigin {
  /** `db`는 관리 화면에서 저장한 값, `env`는 환경 설정, `none`은 없음. */
  source?: "db" | "env" | "none" | null;
  /** 저장한 때. 오프셋이 있는 ISO 8601. */
  updatedAt?: string | null;
  updatedBy?: string | null;
}

const SOURCE_TEXT = { db: "관리 화면에서 저장", env: "환경 설정의 값 사용" } as const;

/** 출처, 저장한 때, 저장한 사람을 한 줄로 보인다. 보일 것이 없으면 그리지 않는다. */
function SecretOriginText({ origin, id }: { origin: SecretOrigin; id?: string }) {
  if (origin.source !== "db" && origin.source !== "env") return null;
  const at = origin.source === "db" ? formatKst(origin.updatedAt) : null;
  const by = origin.source === "db" ? origin.updatedBy?.trim() : null;
  return (
    <p id={id} data-slot="secret-field-origin" data-source={origin.source}
      className="min-w-0 text-[length:var(--text-kt-xs)] text-muted-foreground break-keep wrap-anywhere">
      {SOURCE_TEXT[origin.source]}
      {at && origin.updatedAt ? <>{" · "}<time dateTime={origin.updatedAt} className="tabular-nums">{at}</time></> : null}
      {by ? ` · ${by}` : null}
    </p>
  );
}

export interface SecretFieldProps {
  label: ReactNode;
  description?: ReactNode;
  status: SecretStatus;
  /** 상태 글자. 없으면 `설정됨`·`미설정`이다. */
  statusLabel?: string;
  origin?: SecretOrigin;
  /** 출처 줄 오른쪽에 두는 동작(저장한 값 지우기 등). */
  action?: ReactNode;
  value: string;
  onChange: (value: string) => void;
  id?: string;
  name?: string;
  disabled?: boolean;
  placeholder?: string;
}

/** 쓰기 전용 비밀값 입력. 비워 두면 현재 값을 유지하며 저장된 값을 표시하지 않는다.
 * 저장한 값을 읽을 수 없으면(`status.error`) 입력을 막고 이유를 보인다. */
export function SecretField({
  label, description, status, statusLabel, origin, action, value, onChange, id, name, disabled = false, placeholder,
}: SecretFieldProps) {
  const generated = useId();
  const inputId = id ?? generated + "-input";
  const state = secretStatusState(status);
  const unreadable = state === "error";
  const hasOrigin = origin?.source === "db" || origin?.source === "env";
  const describedBy = [
    description ? generated + "-description" : null, generated + "-status", unreadable ? generated + "-error" : null,
    hasOrigin ? generated + "-origin" : null,
  ].filter(Boolean).join(" ");
  return (
    <div data-slot="secret-field" data-state={state}
      className="flex min-w-0 flex-col gap-1.5">
      <div className="flex min-w-0 flex-wrap items-center gap-2">
        <label htmlFor={inputId} className="text-sm font-medium break-keep wrap-anywhere">{label}</label>
        <span id={generated + "-status"}><SecretStatusBadge status={status} label={statusLabel} /></span>
      </div>
      <Input id={inputId} name={name} type="password" value={unreadable ? "" : value} disabled={disabled || unreadable}
        readOnly={unreadable} autoComplete="new-password" spellCheck={false} autoCapitalize="off" autoCorrect="off"
        data-1p-ignore="true" data-lpignore="true" aria-describedby={describedBy}
        placeholder={unreadable ? "변경할 수 없음" : placeholder ?? (status.configured ? "변경할 때만 입력(비워 두면 유지)" : "값 입력")}
        onChange={event => { if (!unreadable) onChange(event.currentTarget.value); }} />
      <SecretErrorText status={status} id={generated + "-error"} clearable={Boolean(action)} />
      {description ? (
        <p id={generated + "-description"} className="text-[length:var(--text-kt-xs)] text-muted-foreground break-keep wrap-anywhere">
          {description}
        </p>
      ) : null}
      <SecretFieldFooter origin={origin} originId={generated + "-origin"} action={action} />
    </div>
  );
}

function SecretFieldFooter({ origin, originId, action }: { origin?: SecretOrigin; originId?: string; action?: ReactNode }) {
  if (!action && origin?.source !== "db" && origin?.source !== "env") return null;
  return (
    <div className="flex min-w-0 flex-wrap items-center justify-between gap-x-3 gap-y-1">
      {origin ? <SecretOriginText origin={origin} id={originId} /> : null}
      {action ? <div className="ms-auto">{action}</div> : null}
    </div>
  );
}

export interface SecretFieldSpec extends SecretOrigin {
  key: string;
  label: ReactNode;
  description?: ReactNode;
  status: SecretStatus;
  /** 상태 글자. 없으면 `설정됨`·`미설정`이다. */
  statusLabel?: string;
}

/** 공용 관리 API(`kortravelcommon.provider_keys.api.ProviderKeyItem`)의 한 줄. */
export interface ProviderKeyItem {
  key: string;
  label: string;
  env_var: string;
  env_visible?: boolean;
  source: "db" | "env" | "none";
  status: SecretStatus;
  updated_at?: string | null;
  updated_by?: string | null;
}

/** 공용 관리 API의 한 줄을 `SecretSettingsForm`의 필드로 바꾼다. */
export function providerKeyField(item: ProviderKeyItem): SecretFieldSpec {
  return {
    key: item.key,
    label: item.label,
    description: `환경 변수 ${item.env_var}`,
    status: item.status,
    // API가 볼 수 없는 환경 설정이 있을 수 있으므로 키가 없다고 말하지 않는다.
    statusLabel: item.source === "none" && item.env_visible === false ? "저장 안 함" : undefined,
    source: item.source,
    updatedAt: item.updated_at,
    updatedBy: item.updated_by,
  };
}

export interface SecretSettingsFormProps {
  title: ReactNode;
  description?: ReactNode;
  headingLevel?: 1 | 2 | 3 | 4 | 5 | 6;
  fields: readonly SecretFieldSpec[];
  /** 앞뒤 공백을 제거하고 비어 있지 않은 입력만 받는다. 실패는 예외로 알린다. */
  onSave: (changed: Record<string, string>) => Promise<void>;
  /** 저장한 값 하나를 지운다. 주면 `source`가 `db`인 필드에 "저장한 값 지우기"가 생긴다. 암호화 키가 없어도 지울 수
   * 있으므로 `canEdit`가 false여도 보인다. 지울 권한이 없는 사용자에게는 넘기지 않는다. */
  onClear?: (key: string) => Promise<void>;
  /** 지우기 확인 창의 설명. */
  clearDescription?: ReactNode;
  /** 서버가 거절한 이유를 화면 문구로 바꾼다. 예외 원문에는 입력값이 섞일 수 있으니 아는 오류 코드만 바꾸고 나머지는 null을 준다. */
  errorMessage?: (error: unknown) => string | null | undefined;
  /** false면 입력 없이 설정 상태만 보여 준다(읽기 전용). */
  canEdit?: boolean;
  /** 읽기 전용일 때의 안내. 기본 `관리자만 변경할 수 있습니다.` 환경 변수로만 관리하는 키는 그 사실을 적는다. */
  readOnlyNotice?: ReactNode;
  saveLabel?: string;
}

const CLEAR_DESCRIPTION = "환경 설정에 값이 있으면 그 값을 쓰고, 없으면 이 키를 쓰는 작업이 멈춥니다.";

function ClearSecretButton({ name, description, loading, disabled, onConfirm }: {
  name: string; description: ReactNode; loading: boolean; disabled: boolean; onConfirm: () => void;
}) {
  return (
    <TriggerConfirm title={`${name}에 저장한 값을 지울까요?`} description={description}
      trigger={(
        <AdminButton type="button" size="sm" variant="outline" data-slot="secret-field-clear"
          loading={loading} disabled={disabled} disabledReason="다른 작업을 처리하는 중입니다"
          aria-label={`${name} 저장한 값 지우기`}>
          <Trash2Icon aria-hidden="true" />저장한 값 지우기
        </AdminButton>
      )}
      footer={close => (
        <>
          <AlertDialogCancel size="sm" variant="outline">취소</AlertDialogCancel>
          <Button type="button" size="sm" variant="destructive-solid"
            onClick={() => { close(); onConfirm(); }}>지우기</Button>
        </>
      )} />
  );
}

function ReadOnlySecrets({ fields, notice, clearButton }: {
  fields: readonly SecretFieldSpec[]; notice: ReactNode; clearButton: (field: SecretFieldSpec) => ReactNode;
}) {
  return (
    <>
      <p data-slot="settings-notice" data-tone="info" className="text-[length:var(--text-kt-xs)] text-muted-foreground">{notice}</p>
      <dl className="grid min-w-0 gap-3">
        {fields.map(field => {
          const action = clearButton(field);
          const hasOrigin = field.source === "db" || field.source === "env";
          return (
            <div key={field.key} data-slot="secret-field" data-state={secretStatusState(field.status)}
              className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1">
              <dt className="text-sm font-medium break-keep wrap-anywhere">{field.label}</dt>
              <dd className="m-0"><SecretStatusBadge status={field.status} label={field.statusLabel} /></dd>
              {secretStatusState(field.status) === "error" ? (
                <dd className="m-0 basis-full"><SecretErrorText status={field.status} clearable={Boolean(action)} /></dd>
              ) : null}
              {field.description ? (
                <dd className="m-0 basis-full text-[length:var(--text-kt-xs)] text-muted-foreground break-keep wrap-anywhere">
                  {field.description}
                </dd>
              ) : null}
              {hasOrigin || action ? (
                <dd className="m-0 basis-full"><SecretFieldFooter origin={field} action={action} /></dd>
              ) : null}
            </div>
          );
        })}
      </dl>
    </>
  );
}

/** 저장할 값만 고른다. 읽을 수 없는 값은 읽기 전용이라 입력이 남아 있어도 보내지 않는다. */
function changedSecrets(fields: readonly SecretFieldSpec[], values: Record<string, string>) {
  const changed: Record<string, string> = {};
  for (const field of fields) {
    const value = values[field.key]?.trim();
    if (value && secretStatusState(field.status) !== "error") changed[field.key] = value;
  }
  return changed;
}

function secretNotice(phase: Phase, clearing: boolean, reason: string | null): SettingsNotice | null {
  if (phase === "success") return { tone: "success", message: clearing ? "저장한 값을 지웠습니다." : "저장했습니다." };
  if (phase !== "error") return null;
  const fallback = clearing ? "저장한 값을 지우지 못했습니다. 다시 시도해 주세요." : "저장하지 못했습니다. 다시 시도해 주세요.";
  return { tone: "error", message: reason ?? fallback };
}

/** 저장과 지우기는 한 번에 하나만 하고 결과 안내를 함께 쓴다. `clearing`은 지우는 필드이며 저장이면 null이다. */
function useSecretAction(errorMessage: SecretSettingsFormProps["errorMessage"]) {
  const [last, setLast] = useState<{ clearing: string | null; reason: string | null }>({ clearing: null, reason: null });
  const { phase, run, reset } = useAction();
  const noticeRef = useRef<HTMLParagraphElement>(null);
  const pending = phase === "pending";
  // 지우면 그 필드의 버튼이 사라지므로 초점을 결과 안내로 옮긴다.
  useFocusOnSuccess(last.clearing === null ? "idle" : phase, noticeRef);

  async function perform(clearing: string | null, task: () => Promise<void>) {
    if (pending) return false;
    setLast({ clearing, reason: null });
    return run(async () => {
      try {
        await task();
      } catch (error) {
        setLast({ clearing, reason: errorMessage?.(error)?.trim() || null });
        throw error;
      }
    });
  }

  return {
    pending, perform, noticeRef,
    clearing: pending ? last.clearing : null,
    notice: secretNotice(phase, last.clearing !== null, last.reason),
    /** 입력을 고치면 지난 결과를 지운다. */
    dismiss: () => { if (!pending) reset(); },
  };
}

/** 여러 비밀값을 한 번에 저장한다. 성공하면 입력을 비우고 상위의 새 상태를 표시한다. */
export function SecretSettingsForm({
  title, description, headingLevel, fields, onSave, onClear, clearDescription = CLEAR_DESCRIPTION, errorMessage,
  canEdit = true, readOnlyNotice = "관리자만 변경할 수 있습니다.", saveLabel,
}: SecretSettingsFormProps) {
  const formId = useId() + "-form";
  const [values, setValues] = useState<Record<string, string>>({});
  const { pending, clearing, notice, noticeRef, perform, dismiss } = useSecretAction(errorMessage);
  const changed = changedSecrets(fields, values);
  const dirty = Object.keys(changed).length > 0;

  function save() {
    if (!canEdit || !dirty) return;
    void perform(null, () => onSave({ ...changed })).then(ok => { if (ok) setValues({}); });
  }

  function clearButton(field: SecretFieldSpec) {
    if (!onClear || field.source !== "db") return null;
    return (
      <ClearSecretButton name={typeof field.label === "string" ? field.label : field.key} description={clearDescription}
        loading={clearing === field.key} disabled={pending}
        onConfirm={() => void perform(field.key, () => onClear(field.key))} />
    );
  }

  if (!canEdit) {
    return (
      <div data-slot="secret-settings-form" data-readonly="true">
        <SettingsSection title={title} description={description} headingLevel={headingLevel}>
          <ReadOnlySecrets fields={fields} notice={readOnlyNotice} clearButton={clearButton} />
          {onClear ? <SettingsNoticeText notice={notice} noticeRef={noticeRef} /> : null}
        </SettingsSection>
      </div>
    );
  }

  return (
    <div data-slot="secret-settings-form">
      <SettingsSection title={title} description={description} headingLevel={headingLevel}
        save={{ onSave: save, formId, label: saveLabel, pending: pending && clearing === null, notice, noticeRef,
          disabled: !dirty || pending, disabledReason: pending ? "다른 작업을 처리하는 중입니다" : "변경할 값을 입력하세요" }}>
        <form id={formId} method="post" className="grid min-w-0 gap-4" onSubmit={event => { event.preventDefault(); save(); }}
          onKeyDown={event => {
            // 제출 버튼이 form 밖(저장 막대)에 있어도 입력란 Enter로 저장한다. 한글 조합 중 Enter는 제외한다.
            if (event.key !== "Enter" || event.nativeEvent.isComposing || !(event.target instanceof HTMLInputElement)) return;
            event.preventDefault();
            save();
          }}>
          {fields.map(field => (
            <SecretField key={field.key} name={field.key} label={field.label} description={field.description}
              status={field.status} statusLabel={field.statusLabel} origin={field} action={clearButton(field)}
              value={values[field.key] ?? ""} disabled={pending}
              onChange={next => {
                setValues(current => ({ ...current, [field.key]: next }));
                dismiss();
              }} />
          ))}
        </form>
      </SettingsSection>
    </div>
  );
}

function KstTimeText({ value }: { value?: string | null }) {
  const text = formatKst(value);
  if (!text || !value) return <span className="text-muted-foreground">{NULL_GLYPH}</span>;
  return <time dateTime={value} className="whitespace-nowrap tabular-nums">{text}</time>;
}

export type AuthEventType = "login" | "logout";
export type AuthEventOutcome = "success" | "failure";

/** 앱별 감사 기록을 정규화한 한 행. `at`은 오프셋이 있는 ISO 8601이다. */
export interface AuthEventRow {
  id: string;
  at: string;
  type: AuthEventType;
  outcome: AuthEventOutcome;
  username?: string | null;
  /** 기록의 사유 코드. 표가 `authAuditReasonLabel`로 바꿔 보인다. 모르는 값은 그대로 보인다. */
  reason?: string | null;
  client?: string | null;
}

export interface AuthEventTableProps {
  rows?: readonly AuthEventRow[] | null;
  loading?: boolean;
  /** `true`면 기본 문구, 노드면 그 문구로 오류를 표시한다. */
  error?: ReactNode;
  onRetry?: () => void;
  ariaLabel?: string;
  emptyMessage?: ReactNode;
}

const AUTH_EVENT_LABELS: Record<string, string> = { login: "로그인", logout: "로그아웃" };

/** 목록 오류 안내. 다시 시도 버튼은 `onRetry`가 있을 때만 둔다. */
function ListError({ slot, error, fallback, loading, onRetry }: {
  slot: string; error: ReactNode; fallback: string; loading: boolean; onRetry?: () => void;
}) {
  return (
    <AdminAlert variant="destructive" data-slot={slot}>
      <AlertDescription>{errorNode(error === true ? fallback : error)}</AlertDescription>
      {onRetry ? (
        <AlertActions>
          <AdminButton type="button" size="sm" variant="outline" loading={loading} onClick={onRetry}>다시 시도</AdminButton>
        </AlertActions>
      ) : null}
    </AdminAlert>
  );
}

const AUTH_COLUMNS = ["시각", "이벤트", "결과", "사용자", "사유", "클라이언트"] as const;

const KEY_COLUMNS = ["라벨", "힌트", "권한 범위", "상태", "생성", "폐기", "작업"] as const;

function SettingsCell({ label, children, className }: {
  label: typeof AUTH_COLUMNS[number] | typeof KEY_COLUMNS[number]; children: ReactNode; className?: string;
}) {
  return <TableCell role="cell" className={cn(className,
    "@max-[36rem]/audit:grid @max-[36rem]/audit:grid-cols-[5rem_minmax(0,1fr)] @max-[36rem]/audit:items-start",
    "@max-[36rem]/audit:min-w-0 @max-[36rem]/audit:gap-2 @max-[36rem]/audit:px-0 @max-[36rem]/audit:py-1",
    "@max-[36rem]/audit:whitespace-normal @max-[36rem]/audit:wrap-anywhere",
  )}>
    <span aria-hidden="true" className="hidden text-muted-foreground @max-[36rem]/audit:block">{label}</span>
    {children}
  </TableCell>;
}

function AuthEventRows({ rows, ariaLabel }: { rows: readonly AuthEventRow[]; ariaLabel: string }) {
  // 좁은 구역도 같은 표를 쓴다. 표시 방식을 바꿔도 보조 기술에 행과 열 머리글을 유지한다.
  return (
    <Table aria-label={ariaLabel} role="table" className="@max-[36rem]/audit:block">
      <TableHeader role="rowgroup" className="@max-[36rem]/audit:sr-only">
        <TableRow role="row">
          {AUTH_COLUMNS.map(label => <TableHead key={label} role="columnheader" scope="col">{label}</TableHead>)}
        </TableRow>
      </TableHeader>
      <TableBody role="rowgroup" className="@max-[36rem]/audit:block">
        {rows.map(row => (
          <TableRow key={row.id} role="row" data-slot="auth-event-row" data-outcome={row.outcome}
            className="@max-[36rem]/audit:block @max-[36rem]/audit:py-2">
            <SettingsCell label="시각" className="@max-[36rem]/audit:[&_time]:whitespace-normal"><KstTimeText value={row.at} /></SettingsCell>
            <SettingsCell label="이벤트">{AUTH_EVENT_LABELS[row.type] ?? row.type}</SettingsCell>
            <SettingsCell label="결과">
              <Badge tone={row.outcome === "success" ? "success" : "error"} className="@max-[36rem]/audit:justify-self-start">
                {row.outcome === "success" ? "성공" : "실패"}
              </Badge>
            </SettingsCell>
            <SettingsCell label="사용자" className="break-all whitespace-normal">{row.username || NULL_GLYPH}</SettingsCell>
            <SettingsCell label="사유" className="min-w-40 whitespace-normal break-keep wrap-anywhere">{row.reason ? authAuditReasonLabel(row.reason) : NULL_GLYPH}</SettingsCell>
            <SettingsCell label="클라이언트">
              <span className="block max-w-72 truncate text-xs text-muted-foreground @max-[36rem]/audit:max-w-none @max-[36rem]/audit:whitespace-normal @max-[36rem]/audit:overflow-visible"
                title={row.client ?? undefined}>
                {row.client || NULL_GLYPH}
              </span>
            </SettingsCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

function listState(failed: boolean, loading: boolean, count: number) {
  if (failed) return "error";
  if (count) return "ready";
  return loading ? "loading" : "empty";
}

/** 로그인·로그아웃 기록을 읽기 전용으로 보여 준다. */
export function AuthEventTable({
  rows, loading = false, error, onRetry, ariaLabel = "로그인 기록", emptyMessage = "로그인 기록이 없습니다.",
}: AuthEventTableProps) {
  const items = rows ?? [];
  const failed = hasError(error);
  const state = listState(failed, loading, items.length);
  return (
    <div data-slot="auth-event-table" data-state={state} aria-busy={loading || undefined} className="@container/audit min-w-0 space-y-3">
      {failed ? <ListError slot="auth-event-error" error={error} fallback="로그인 기록을 불러오지 못했습니다." loading={loading} onRetry={onRetry} /> : null}
      {state === "loading" ? (
        <p role="status" data-slot="auth-event-loading" className="text-sm text-muted-foreground">로그인 기록을 불러오는 중입니다.</p>
      ) : null}
      {state === "empty" ? (
        <p data-slot="auth-event-empty" className="text-sm text-muted-foreground">{emptyMessage}</p>
      ) : null}
      {items.length ? <AuthEventRows rows={items} ariaLabel={ariaLabel} /> : null}
    </div>
  );
}

export interface PublicApiKeyRow {
  id: string;
  label?: string | null;
  keyHint: string;
  state: "active" | "revoked";
  createdAt: string;
  revokedAt?: string | null;
  scope?: string | null;
}

export interface PublicApiKeyScopeOption {
  value: string;
  label: string;
}

export interface PublicApiKeyCreateInput {
  /** 앞뒤 공백을 제거한 값. 빈 문자열은 이름 없는 키다. */
  label: string;
  scope?: string;
}

export interface PublicApiKeyPanelProps {
  keys?: readonly PublicApiKeyRow[] | null;
  /** 발급한 원문 키를 돌려준다. 원문은 패널이 한 번만 표시하고 보관하지 않는다. */
  onCreate: (input: PublicApiKeyCreateInput) => Promise<{ key: string }>;
  onRevoke: (id: string) => Promise<void>;
  scopeOptions?: readonly PublicApiKeyScopeOption[];
  defaultScope?: string;
  labelMaxLength?: number;
  loading?: boolean;
  error?: ReactNode;
  onRetry?: () => void;
  canEdit?: boolean;
  /** 생성 버튼 문구. 기본 `랜덤 생성`(Map e2e가 이 문구를 사용한다). */
  createLabel?: string;
  /** 라벨 입력 placeholder. 기본 `예: 운영 연동`. */
  labelPlaceholder?: string;
  title?: ReactNode;
  description?: ReactNode;
  headingLevel?: 1 | 2 | 3 | 4 | 5 | 6;
}

function CreatedKey({ value, onDismiss }: { value: string; onDismiss: () => void }) {
  const [failure, setFailure] = useState<"unsupported" | "error" | null>(null);
  const { copied, copy } = useClipboardCopy(value, { onFailure: setFailure });
  return (
    <div data-slot="public-api-key-created"
      className="min-w-0 space-y-2 rounded-lg border border-kt-border bg-muted/40 p-3">
      {/* 원문 키는 live region 밖에 두어 스크린리더가 자동으로 읽지 않게 한다. */}
      <p role="status" className="text-sm font-medium break-keep">새 키를 발급했습니다. 지금 한 번만 표시되니 안전한 곳에 복사해 두세요.</p>
      <div className="flex min-w-0 flex-wrap items-center gap-2">
        <code data-slot="public-api-key-value" className="min-w-0 flex-1 rounded-md bg-background px-2 py-1 font-mono text-sm break-all select-all">
          {value}
        </code>
        <AdminButton type="button" size="sm" variant="outline" data-slot="public-api-key-copy"
          data-state={copied ? "copied" : undefined} onClick={() => { setFailure(null); void copy(); }}>
          {copied ? <CheckIcon aria-hidden="true" /> : <CopyIcon aria-hidden="true" />}
          {copied ? "복사됨" : "키 복사"}
        </AdminButton>
        <AdminButton type="button" size="sm" variant="ghost" onClick={onDismiss}>닫기</AdminButton>
      </div>
      {failure ? (
        <p role="alert" className="text-[length:var(--text-kt-xs)] text-destructive">
          {failure === "unsupported" ? "자동 복사를 사용할 수 없습니다. 키를 직접 선택해 복사하세요." : "클립보드 복사에 실패했습니다. 키를 직접 선택해 복사하세요."}
        </p>
      ) : null}
    </div>
  );
}

function RevokeKeyButton({ name, loading, disabled, onConfirm }: {
  name: string; loading: boolean; disabled: boolean; onConfirm: () => void;
}) {
  return (
    <TriggerConfirm title={`'${name}' 키를 폐기할까요?`}
      description="폐기 즉시 이 키의 요청이 거부되며 되돌릴 수 없습니다."
      trigger={(
        <AdminButton type="button" size="sm" variant="destructive" className="max-md:min-h-11" data-slot="public-api-key-revoke"
          loading={loading} disabled={disabled}
          disabledReason="다른 작업을 처리하는 중입니다" aria-label={`${name} 키 폐기`}>
          <Trash2Icon aria-hidden="true" />폐기
        </AdminButton>
      )}
      footer={close => (
        <>
          <AlertDialogCancel size="sm" variant="outline">취소</AlertDialogCancel>
          <Button type="button" size="sm" variant="destructive-solid"
            onClick={() => { close(); onConfirm(); }}>폐기</Button>
        </>
      )} />
  );
}

function PublicApiKeyTable({ items, loading, scopes, canEdit, busy, revoking, onRevoke }: {
  items: readonly PublicApiKeyRow[]; loading: boolean; scopes: readonly PublicApiKeyScopeOption[];
  canEdit: boolean; busy: boolean; revoking: string | null; onRevoke: (id: string) => void;
}) {
  const showScope = scopes.length > 0 || items.some(item => item.scope);
  const scopeLabel = (value?: string | null) => scopes.find(option => option.value === value)?.label ?? value ?? NULL_GLYPH;
  return (
    <div aria-busy={loading || undefined} className="@container/audit min-w-0">
      <Table aria-label="공개 API 키 목록" role="table" className="@max-[36rem]/audit:block">
        <TableHeader role="rowgroup" className="@max-[36rem]/audit:sr-only">
          <TableRow role="row">
            {KEY_COLUMNS.map(label => label !== "권한 범위" || showScope
              ? <TableHead key={label} role="columnheader" scope="col">{label}</TableHead> : null)}
          </TableRow>
        </TableHeader>
        <TableBody role="rowgroup" className="@max-[36rem]/audit:block">
          {items.map(item => {
            const name = item.label?.trim() || "이름 없음";
            const active = item.state === "active";
            return (
              <TableRow key={item.id} role="row" className="@max-[36rem]/audit:block @max-[36rem]/audit:py-2" data-slot="public-api-key-row" data-state={item.state}>
                <SettingsCell label="라벨" className="min-w-32 whitespace-normal break-keep wrap-anywhere font-medium"><span>{name}</span></SettingsCell>
                <SettingsCell label="힌트"><span className="font-mono text-xs">…{item.keyHint}</span></SettingsCell>
                {showScope ? <SettingsCell label="권한 범위"><span>{scopeLabel(item.scope)}</span></SettingsCell> : null}
                <SettingsCell label="상태">
                  <Badge tone={active ? "success" : "neutral"}>{active ? "사용 중" : "폐기됨"}</Badge>
                </SettingsCell>
                <SettingsCell label="생성" className="@max-[36rem]/audit:[&_time]:whitespace-normal"><KstTimeText value={item.createdAt} /></SettingsCell>
                <SettingsCell label="폐기" className="@max-[36rem]/audit:[&_time]:whitespace-normal"><KstTimeText value={item.revokedAt} /></SettingsCell>
                <SettingsCell label="작업" className="text-right @max-[36rem]/audit:text-left @max-[36rem]/audit:[&_button]:justify-self-start">
                  {active && canEdit ? (
                    <RevokeKeyButton name={name} loading={revoking === item.id}
                      disabled={busy && revoking !== item.id} onConfirm={() => onRevoke(item.id)} />
                  ) : NULL_GLYPH}
                </SettingsCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </div>
  );
}

function panelNotice(create: Phase, revoke: Phase): SettingsNotice | null {
  if (create === "error") return { tone: "error", message: "공개 API 키를 만들지 못했습니다. 다시 시도해 주세요." };
  if (revoke === "error") return { tone: "error", message: "공개 API 키를 폐기하지 못했습니다. 다시 시도해 주세요." };
  if (revoke === "success") return { tone: "success", message: "공개 API 키를 폐기했습니다." };
  return null;
}

/** 선택지가 늦게 도착하거나 바뀌어도 목록에 있는 값만 고른다. */
function pickScope(scopes: readonly PublicApiKeyScopeOption[], chosen: string | null, fallback?: string) {
  const has = (value?: string | null): value is string => value != null && scopes.some(option => option.value === value);
  if (has(chosen)) return chosen;
  if (has(fallback)) return fallback;
  return scopes[0]?.value ?? "";
}

/** 폐기한 행의 버튼이 사라지므로 결과 안내로 포커스를 옮긴다. 확인창이 포커스를 되돌린 뒤 대상이 사라져
 * body로 빠진 경우도 한 번 더 바로잡는다. */
function useFocusOnSuccess(phase: Phase, ref: RefObject<HTMLParagraphElement | null>) {
  useEffect(() => {
    if (phase !== "success") return undefined;
    const focus = () => ref.current?.focus();
    focus();
    const timer = setTimeout(() => {
      if (!document.activeElement || document.activeElement === document.body) focus();
    }, 300);
    return () => clearTimeout(timer);
  }, [phase, ref]);
}

function PublicApiKeyForm({ label, onLabel, labelMaxLength, labelPlaceholder, scopes, scope, onScope, canEdit, creating, busy, createLabel, onSubmit }: {
  label: string; onLabel: (value: string) => void; labelMaxLength: number; labelPlaceholder: string;
  scopes: readonly PublicApiKeyScopeOption[]; scope: string; onScope: (value: string) => void;
  canEdit: boolean; creating: boolean; busy: boolean; createLabel?: string; onSubmit: () => void;
}) {
  const id = useId();
  const locked = !canEdit || creating;
  return (
    <form data-slot="public-api-key-form" className="flex min-w-0 flex-wrap items-end gap-x-3 gap-y-2"
      onSubmit={event => { event.preventDefault(); onSubmit(); }}>
      <div className="flex w-full max-w-sm min-w-0 flex-col gap-1.5">
        <label htmlFor={id + "-label"} className="text-sm font-medium">라벨</label>
        <Input id={id + "-label"} value={label} maxLength={labelMaxLength} disabled={locked}
          placeholder={labelPlaceholder} autoComplete="off" onChange={event => onLabel(event.currentTarget.value)} />
      </div>
      {scopes.length ? (
        <div className="flex min-w-0 flex-col gap-1.5">
          <label htmlFor={id + "-scope"} className="text-sm font-medium">권한 범위</label>
          <NativeSelect id={id + "-scope"} value={scope} disabled={locked} onChange={event => onScope(event.currentTarget.value)}>
            {scopes.map(option => <NativeSelectOption key={option.value} value={option.value}>{option.label}</NativeSelectOption>)}
          </NativeSelect>
        </div>
      ) : null}
      <AdminButton type="submit" loading={creating} disabled={!canEdit || busy}
        disabledReason={canEdit ? "다른 작업을 처리하는 중입니다" : "관리자만 키를 만들 수 있습니다"}>
        <KeyRoundIcon aria-hidden="true" />{createLabel?.trim() || "랜덤 생성"}
      </AdminButton>
    </form>
  );
}

/** 공개 API 키 발급·목록·폐기. 전송과 권한 판단은 앱의 어댑터가 담당한다. */
export function PublicApiKeyPanel({
  keys, onCreate, onRevoke, scopeOptions, defaultScope, labelMaxLength = 80, loading = false, error, onRetry,
  canEdit = true, createLabel, labelPlaceholder = "예: 운영 연동", title = "공개 API 키",
  description = "키는 생성 직후 한 번만 표시됩니다. 폐기한 키는 즉시 거부되며 되돌릴 수 없습니다.", headingLevel,
}: PublicApiKeyPanelProps) {
  const [label, setLabel] = useState("");
  const scopes = scopeOptions ?? [];
  const [scope, setScope] = useState<string | null>(null);
  const selectedScope = pickScope(scopes, scope, defaultScope);
  const [created, setCreated] = useState<string | null>(null);
  const [revoking, setRevoking] = useState<string | null>(null);
  const create = useAction();
  const revoke = useAction();
  const noticeRef = useRef<HTMLParagraphElement>(null);
  useFocusOnSuccess(revoke.phase, noticeRef);
  const items = keys ?? [];
  const state = listState(hasError(error), loading, items.length);
  const busy = create.phase === "pending" || revoke.phase === "pending";

  function submit() {
    if (!canEdit || busy) return;
    const input: PublicApiKeyCreateInput = { label: label.trim().slice(0, labelMaxLength) };
    if (scopes.length) {
      if (!scopes.some(option => option.value === selectedScope)) return;
      input.scope = selectedScope;
    }
    setCreated(null);
    revoke.reset();
    void create.run(async () => {
      const result = await onCreate(input);
      if (typeof result?.key !== "string" || !result.key) throw new Error("발급 응답에 키가 없습니다.");
      setCreated(result.key);
      setLabel("");
    });
  }

  function revokeKey(keyId: string) {
    if (!canEdit || busy) return;
    setRevoking(keyId);
    create.reset();
    void revoke.run(() => onRevoke(keyId)).finally(() => setRevoking(null));
  }

  return (
    <div data-slot="public-api-key-panel">
      <SettingsSection title={title} description={description} headingLevel={headingLevel}>
        <PublicApiKeyForm label={label} onLabel={value => { setLabel(value); create.reset(); }}
          labelMaxLength={labelMaxLength} labelPlaceholder={labelPlaceholder} scopes={scopes} scope={selectedScope}
          onScope={setScope} canEdit={canEdit} creating={create.phase === "pending"} busy={busy}
          createLabel={createLabel} onSubmit={submit} />
        {created ? <CreatedKey value={created} onDismiss={() => setCreated(null)} /> : null}
        <SettingsNoticeText notice={panelNotice(create.phase, revoke.phase)} noticeRef={noticeRef} />
        {state === "error" ? <ListError slot="public-api-key-error" error={error} fallback="공개 API 키 목록을 불러오지 못했습니다." loading={loading} onRetry={onRetry} /> : null}
        {state === "loading" ? <p role="status" className="text-sm text-muted-foreground">공개 API 키를 불러오는 중입니다.</p> : null}
        {state === "empty" ? <p data-slot="public-api-key-empty" className="text-sm text-muted-foreground">발급한 공개 API 키가 없습니다.</p> : null}
        {items.length ? (
          <PublicApiKeyTable items={items} loading={loading} scopes={scopes} canEdit={canEdit} busy={busy}
            revoking={revoking} onRevoke={revokeKey} />
        ) : null}
      </SettingsSection>
    </div>
  );
}

export {
  SettingsWorkspace, PasswordRotationForm, McpTokenDetails, mcpListEntry, MCP_EXPIRY_OPTIONS, mcpExpiresAt, mcpTokenStatus,
} from "./settings-management.js";
import { ErrorText } from "./request-id-note.js";

export function IssuedMcpToken({ value, onDismiss, testId }: {
  value: string; onDismiss: () => void; testId?: string;
}) {
  const [failed, setFailed] = useState(false);
  const { copy, copied } = useClipboardCopy(value, { onFailure: () => setFailed(true) });
  return <div className="grid gap-2">
    <p role="status" className="text-sm">토큰은 지금 한 번만 표시됩니다. 안전한 곳에 보관하세요.</p>
    <div className="flex min-w-0 flex-wrap items-end gap-2">
      <label className="grid min-w-36 flex-1 gap-1 text-sm">발급된 MCP 토큰
        <Input readOnly type="text" autoComplete="off" spellCheck={false} value={value}
          data-testid={testId} className="font-mono" onFocus={event => event.target.select()} /></label>
      <AdminButton type="button" variant="outline" aria-label="토큰 복사"
        onClick={() => { setFailed(false); void copy(); }}>{copied ? "복사됨" : "복사"}</AdminButton>
      <AdminButton type="button" variant="ghost" onClick={onDismiss}>닫기</AdminButton>
    </div>
    {failed && <p role="alert">클립보드에 복사할 수 없습니다. 직접 선택해 복사하세요.</p>}
  </div>;
}

type SectionFrame = Omit<SettingsSectionProps, "save" | "children">;

export interface SettingsBoundaryProps {
  /** 계정·권한·로그인 세대가 바뀔 때 교체한다. 쿠키나 토큰은 넘기지 않는다. */
  sessionKey: string | number | null;
  state: SettingsState;
  section?: SectionFrame;
  loadingMessage?: string;
  deniedMessage?: string;
  errorMessage?: string;
  retryLabel?: string;
  onRetry?: () => void;
  /** 기존 화면의 안내와 재시도 UI를 유지한다. null이면 안내도 숨긴다. */
  loadingFallback?: ReactNode;
  deniedFallback?: ReactNode;
  errorFallback?: ReactNode;
  children?: ReactNode;
}

/** 페이지 본문 또는 카드 한 구역을 보호한다. 권한이 없거나 확인 중이면 편집 동작도 마운트하지 않는다. */
export function SettingsBoundary({
  state, sessionKey, section, children, onRetry, retryLabel = "다시 시도",
  loadingMessage = "설정을 불러오는 중입니다.", deniedMessage = "설정을 볼 권한이 없습니다.",
  errorMessage = "설정을 불러오지 못했습니다.",
  loadingFallback = <p role="status" className="m-0 text-sm text-muted-foreground">{loadingMessage}</p>,
  deniedFallback = <p role="status" className="m-0 text-sm text-muted-foreground">{deniedMessage}</p>,
  errorFallback = <div role="alert" className="grid justify-items-start gap-2 text-sm">
    <p className="m-0"><ErrorText>{errorMessage}</ErrorText></p>
    {validSettingsSession(sessionKey) && onRetry && <AdminButton type="button" variant="outline" size="sm" onClick={onRetry}>{retryLabel}</AdminButton>}
  </div>,
}: SettingsBoundaryProps) {
  const ready = state === "ready" && validSettingsSession(sessionKey);
  const body = ready ? children : state === "loading" ? loadingFallback : state === "error" ? errorFallback : deniedFallback;
  if (!ready && body == null) return null;
  return <Fragment key={JSON.stringify([sessionKey, state])}>
    {ready && section ? <SettingsSection {...section} save={undefined}>{body}</SettingsSection> : body}
  </Fragment>;
}

type SettingsCardProps = SectionFrame & { sessionKey: string | number | null };

export function AdminPasswordSection({
  sessionKey, title = "관리자 비밀번호", description = "현재 비밀번호와 다른 12자 이상의 새 비밀번호를 입력하세요.", ...frame
}: Omit<SettingsCardProps, "title"> & { title?: ReactNode }) {
  if (!validSettingsSession(sessionKey)) return null;
  return <SettingsBoundary sessionKey={sessionKey} state="ready" section={{ ...frame, title, description }}>
    <AdminPasswordSettings sessionKey={sessionKey} />
  </SettingsBoundary>;
}

export function ApiCheckSection({
  sessionKey, checks, run, title = "연결 점검", ...frame
}: Omit<SettingsCardProps, "title"> & { title?: ReactNode } & Pick<ComponentProps<typeof ApiCheckList>, "checks" | "run">) {
  if (!validSettingsSession(sessionKey)) return null;
  return <SettingsBoundary sessionKey={sessionKey} state="ready" section={{ ...frame, title }}>
    <ApiCheckList sessionKey={sessionKey} checks={checks} run={run} />
  </SettingsBoundary>;
}

/** 표의 기존 갱신·오류 표시와 앱별 추가 페이지 이동을 유지한다. */
export function AuthEventSection({
  sessionKey, rowsSessionKey, rows, loading, error, onRetry, emptyMessage, tableAriaLabel, children, ...frame
}: SettingsCardProps & Omit<AuthEventTableProps, "ariaLabel"> & {
  /** 행과 추가 페이지를 조회하기 시작한 세대. 이전 결과에 현재 세대를 덧씌우지 않는다. */
  rowsSessionKey: string | number | null;
  tableAriaLabel?: string;
  children?: ReactNode;
}) {
  if (!validSettingsSession(sessionKey)) return null;
  if (sessionKey !== rowsSessionKey) {
    // 이전 세대의 오류 문구·버튼·페이지도 재사용하지 않는다.
    return <AuthEventTable loading={loading || !hasError(error)} error={hasError(error)} />;
  }
  return <SettingsBoundary sessionKey={sessionKey} state="ready" section={frame} deniedFallback={null}>
    <AuthEventTable rows={rows} loading={loading} error={error} onRetry={onRetry}
      emptyMessage={emptyMessage} ariaLabel={tableAriaLabel} />
    {children}
  </SettingsBoundary>;
}
