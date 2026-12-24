// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useEffect, useId, useRef, useState, useSyncExternalStore } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { createStore } from "zustand/vanilla";
import { useStore } from "zustand";
import type { FormEvent, ReactNode } from "react";
import { getLoginErrorMessage } from "./login-messages.js";
import { LoginError } from "./login-error.js";
import { sanitizeLocalPath } from "./navigation.js";
import { ADMIN_RAIL_TONE_CLASS, adminRailSurface } from "./admin-rail-tone.js";
import type { AdminRailService } from "./admin-rail-tone.js";

export interface LoginCredentials { username: string; password: string }
export interface LoginSubmission { credentials: LoginCredentials; nextPath: string }
export interface LoginFormProps {
  onSubmit: (submission: LoginSubmission) => void | Promise<void>;
  nextPath?: string;
  pending?: boolean;
  error?: string | null;
  invalidField?: keyof LoginCredentials | null;
  onClearError?: () => void;
  defaultUsername?: string;
  usernameLabel?: string;
  brand?: string;
  description?: string;
  footer?: ReactNode;
  testId?: string;
}

const secretField = "password" as const;
const subscribeReady = () => () => {};
const clientReady = () => true;
const serverReady = () => false;

const inputClass = "min-h-11 w-full rounded-kt-control border border-kt-control-line bg-kt-surface-page px-3 py-2 text-kt-sm text-kt-text-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-kt-focus read-only:bg-kt-surface-subtle";

function fieldError(id: string, message: string | null | undefined,
  field: keyof LoginCredentials | null | undefined, name: keyof LoginCredentials) {
  return {
    "aria-invalid": field === name || undefined,
    "aria-describedby": message && (!field || field === name) ? `${id}-error` : undefined,
  };
}

export function LoginForm(props: LoginFormProps) {
  return <LoginFormView {...props} />;
}

/** `railService`가 있으면 단추를 그 서비스의 메뉴 색으로 칠하고, 이름은 메뉴 색 머리에 보이므로 뺀다. */
function LoginFormView({
  onSubmit, nextPath = "/", pending = false, error, invalidField, onClearError,
  defaultUsername = "", usernameLabel = "아이디", brand = "kor travel",
  description = "계정으로 로그인해 주세요.", footer, testId, railService,
}: LoginFormProps & { railService?: AdminRailService }) {
  const id = useId();
  const passwordRef = useRef<HTMLInputElement>(null);
  const inFlight = useRef(false);
  const ready = useSyncExternalStore(subscribeReady, clientReady, serverReady);
  const [localField, setLocalField] = useState<keyof LoginCredentials | null>(null);
  const [store] = useState(() => createStore<{ submitting: boolean; localError: string | null }>(() => ({ submitting: false, localError: null })));
  const { submitting, localError } = useStore(store);
  const setSubmitting = (submitting: boolean) => store.setState({ submitting });
  const setLocalError = (localError: string | null) => store.setState({ localError });
  const { register, handleSubmit, resetField, setFocus, setValue } = useForm<LoginCredentials>({ defaultValues: { username: defaultUsername, password: "" } });
  const schema = z.object({ username: z.string().trim().min(1), password: (z.string().min(1)) });
  const usernameField = register("username", { onChange: clearError });
  const passwordField = register("password", { onChange: clearError });
  const busy = pending || submitting;
  const message = localError || error;

  const field = localError ? localField : error ? invalidField : null;

  // 앱 검증 결과도 입력 참조로 처리해 폼 밖에서 DOM을 조작할 필요가 없다.
  useEffect(() => {
    if (ready && !busy && field) setFocus(field);
  }, [busy, field, ready, setFocus]);

  function clearError() {
    setLocalField(null);
    setLocalError(null);
    if (error) onClearError?.();
  }

  async function submit(credentials: LoginCredentials) {
    if (!ready || pending || inFlight.current) return;
    const parsed = schema.safeParse(credentials);
    const username = credentials.username.trim();
    if (!parsed.success) {
      setLocalField(username ? secretField : "username");
      setLocalError(username ? "비밀번호를 입력해 주세요." : `${usernameLabel}를 입력해 주세요.`);
      setFocus(username ? secretField : "username");
      return;
    }
    inFlight.current = true;
    setSubmitting(true);
    setLocalField(null);
    setLocalError(null);
    try {
      onClearError?.();
      await onSubmit({ credentials: parsed.data, nextPath: sanitizeLocalPath(nextPath) });
    } catch {
      // 콜백의 오류 원문(비밀·서버 상세 포함 가능)을 렌더링하거나 로그에 남기지 않는다.
      setLocalError("로그인하지 못했습니다. 잠시 후 다시 시도해 주세요.");
    } finally {
      resetField("password");
      if (passwordRef.current) passwordRef.current.value = "";
      inFlight.current = false;
      setSubmitting(false);
    }
  }

  function submitForm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!ready || pending || inFlight.current) return;
    // 자동완성이 change 이벤트 없이 바꾼 native 값도 RHF 검증 대상으로 동기화한다.
    const form = new FormData(event.currentTarget);
    for (const field of ["username", "password"] as const) {
      const value = form.get(field);
      setValue(field, typeof value === "string" ? value : "");
    }
    void handleSubmit(submit)(event);
  }

  return <form data-slot="login-form" data-testid={testId} aria-labelledby={`${id}-title`}
    aria-busy={busy} onSubmit={submitForm} method="post"
    className="mx-auto flex w-full max-w-sm flex-col gap-4 px-4 py-8 font-kt-sans text-kt-text-primary">
    <div className="space-y-2">
      {railService ? null : <p data-slot="login-brand" className="break-words text-kt-xl font-semibold">{brand}</p>}
      <h2 id={`${id}-title`} className="text-kt-lg font-semibold">로그인</h2>
      <p className="text-kt-sm text-kt-text-secondary">{description}</p>
    </div>
    <div className="space-y-2">
      <label htmlFor={`${id}-username`} className="text-kt-sm">{usernameLabel}</label>
      <input id={`${id}-username`} data-slot="login-username" defaultValue={defaultUsername} {...usernameField} type="text"
        autoComplete="username" autoCapitalize="none" spellCheck={false} required
        disabled={!ready} readOnly={busy} {...fieldError(id, message, field, "username")} className={inputClass} />
    </div>
    <div className="space-y-2">
      <label htmlFor={`${id}-password`} className="text-kt-sm">비밀번호</label>
      <input {...passwordField} ref={(element) => { passwordField.ref(element); passwordRef.current = element; }} id={`${id}-password`} data-slot="login-password" type="password"
        autoComplete="current-password" required disabled={!ready} readOnly={busy}
        {...fieldError(id, message, field, "password")} className={inputClass} />
    </div>
    <LoginError id={`${id}-error`} error={message} />
    <button data-slot="login-submit" type="submit" disabled={!ready} aria-disabled={!ready || busy} aria-busy={busy}
      {...(railService && adminRailSurface(railService))}
      className={`min-h-11 w-full rounded-kt-control px-4 py-2 text-kt-sm font-semibold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-kt-focus ${railService
        ? "bg-(--kt-rail-bg) text-(--kt-rail-fg) hover:bg-(--kt-rail-hover) active:bg-(--kt-rail-press)"
        : "bg-kt-brand text-kt-brand-foreground hover:bg-kt-brand-hover"}`}>
      {busy ? "로그인 중…" : "로그인"}
    </button>
    <p className="sr-only" role="status">{busy ? "로그인 중…" : ""}</p>
    {footer ? <div data-slot="login-footer" className="border-t border-kt-border pt-4 text-kt-sm text-kt-text-secondary">{footer}</div> : null}
  </form>;
}

export type AdminLoginResult =
  | { ok: true; next?: string }
  | {
      ok: false;
      status?: number;
      reason?: "forbidden" | "unverified" | "invalid" | "busy";
      field?: keyof LoginCredentials;
      /** 로컬 입력 검증에서 정한 문구만 허용한다. */
      message?: string;
    };

export interface AdminLoginPageProps extends Omit<LoginFormProps,
  "onSubmit" | "error" | "onClearError" | "invalidField" | "pending"> {
  brand: string;
  surfaceClassName?: string;
  /**
   * 메뉴 자리(PC는 왼쪽, 좁은 화면은 위쪽)와 로그인 단추에 이 서비스의 메뉴 색을 쓴다.
   * `AdminShell`의 `railService`와 같은 값을 넘긴다. 생략하면 메뉴 색을 쓰지 않는다.
   */
  railService?: AdminRailService;
  landmark?: "main" | "section";
  initialError?: string;
  timeoutMs?: number;
  authenticate?: (submission: LoginSubmission) => Promise<AdminLoginResult>;
  onAuthenticated?: (next: string) => void | Promise<void>;
}

function destination(path: string | undefined) {
  const local = sanitizeLocalPath(path);
  return /^\/(?:admin\/)?login\/?(?:[?#]|$)/i.test(local) ? "/" : local;
}

async function requestLogin(
  { credentials, nextPath }: LoginSubmission, signal: AbortSignal,
): Promise<AdminLoginResult> {
  const response = await fetch("/api/auth/login", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ ...credentials, next: nextPath }),
    redirect: "error",
    signal,
  });
  if (!response.ok) {
    const body: unknown = response.status === 429 ? await response.json().catch(() => null) : null;
    const busy = !!body && typeof body === "object" && "error" in body && body.error === "BUSY";
    return { ok: false, status: response.status, ...(busy && { reason: "busy" }) };
  }
  const data: unknown = await response.json();
  if (!data || typeof data !== "object" || !("next" in data) || typeof data.next !== "string"
    || ("ok" in data && data.ok !== true)) return { ok: false };
  return { ok: true, next: data.next };
}

function loginFailure(result: Extract<AdminLoginResult, { ok: false }>) {
  if (result.field && result.message) return result.message;
  if (result.reason === "forbidden") return "관리자 권한이 없는 계정입니다.";
  if (result.reason === "unverified") return "이메일 인증이 필요합니다.";
  if (result.reason === "busy") return "다른 로그인을 확인하고 있습니다. 잠시 후 다시 시도해 주세요.";
  return getLoginErrorMessage(result.reason === "invalid" ? 401 : result.status);
}

type FormFailure = { message: string; field?: keyof LoginCredentials };
const replaceLocation = (path: string) => window.location.replace(path);

/** 인증된 세션만 복귀 처리에 전달한다. 서비스의 사용자·권한 정책은 어댑터가 결정한다. */
export function AdminLoginPage({
  brand, surfaceClassName = "", railService, landmark: Surface = "main", initialError,
  description = "내부 전용 관리 콘솔", footer = <p>{brand} · 내부 전용 콘솔</p>,
  authenticate, timeoutMs = 15_000, onAuthenticated = replaceLocation, ...form
}: AdminLoginPageProps) {
  const [failure, setFailure] = useState<FormFailure | null>(initialError ? { message: initialError } : null);
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => active.current?.abort(), []);

  async function submit({ credentials, nextPath }: LoginSubmission) {
    const controller = new AbortController();
    active.current = controller;
    const submission = { credentials, nextPath: destination(nextPath) };
    const timer = authenticate ? undefined : setTimeout(() => {
      if (controller.signal.aborted) return;
      controller.abort();
      setFailure({ message: getLoginErrorMessage() });
    }, timeoutMs);
    try {
      const result = authenticate
        ? await authenticate(submission)
        : await requestLogin(submission, controller.signal);
      clearTimeout(timer);
      if (controller.signal.aborted) return;
      if (result.ok) {
        await onAuthenticated(destination(result.next ?? submission.nextPath));
      } else {
        const field = result.field ?? (result.reason === "invalid" || result.status === 401 ? secretField : undefined);
        setFailure({ message: loginFailure(result), field });
      }
    } catch {
      if (!controller.signal.aborted) setFailure({ message: getLoginErrorMessage() });
    } finally {
      clearTimeout(timer);
      if (active.current === controller) active.current = null;
    }
  }

  return (
    <Surface data-slot="admin-login" data-kt-surface="" aria-label="관리자 로그인"
      className={`flex min-h-dvh w-full min-w-0 flex-col bg-kt-surface-page text-kt-text-primary ${railService ? "lg:flex-row" : "justify-center"} ${surfaceClassName}`}>
      <h1 className="sr-only">관리자 로그인</h1>
      {railService ? <div data-slot="admin-login-rail" {...adminRailSurface(railService)}
        className={`${ADMIN_RAIL_TONE_CLASS} shrink-0 lg:w-64`}>
        <p data-slot="login-brand" className="flex min-h-14 items-center border-b border-kt-border px-5 py-2 text-kt-md font-semibold break-words lg:min-h-12 lg:text-kt-sm">{brand}</p>
      </div> : null}
      <div className={railService ? "flex min-w-0 flex-1 flex-col lg:justify-center" : "contents"}>
        <LoginFormView {...form} brand={brand} railService={railService} description={description} footer={footer}
          onSubmit={submit} error={failure?.message} invalidField={failure?.field}
          onClearError={() => setFailure(null)} />
      </div>
    </Surface>
  );
}
