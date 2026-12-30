// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import type { ReactNode } from "react";
import { Button } from "./button.js";

export interface RememberMeProps {
  checked: boolean;
  onChange: (checked: boolean) => void;
  disabled?: boolean;
  id?: string;
  label?: ReactNode;
  ariaLabel?: string;
  describedBy?: string;
  labelClassName?: string;
  inputClassName?: string;
}

/** 유지 기간과 기본 선택은 서비스가 결정한다. */
export function RememberMe({
  checked, onChange, disabled, id, label = "로그인 유지", ariaLabel,
  describedBy, labelClassName, inputClassName,
}: RememberMeProps) {
  return (
    <label data-slot="remember-me" className={labelClassName}>
      <input
        id={id}
        type="checkbox"
        className={inputClassName}
        aria-label={ariaLabel}
        aria-describedby={describedBy}
        checked={checked}
        disabled={disabled}
        onChange={event => onChange(event.currentTarget.checked)}
      />
      {label}
    </label>
  );
}

export interface GoogleLoginProps extends RememberMeProps {
  onLogin: (remember: boolean) => void;
  buttonLabel?: ReactNode;
  buttonClassName?: string;
  hint?: ReactNode;
}

/** 앱의 로그인 화면 안에서 사용한다. 이동·에러·진행 상태는 호출자가 관리한다. */
export function GoogleLogin({
  onLogin, buttonLabel = "Google로 로그인", buttonClassName, hint, ...remember
}: GoogleLoginProps) {
  return (
    <>
      <RememberMe {...remember} />
      <Button type="button" className={buttonClassName} disabled={remember.disabled}
        onClick={() => onLogin(remember.checked)}>
        {buttonLabel}
      </Button>
      {hint}
    </>
  );
}
