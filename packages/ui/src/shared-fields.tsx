// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-map@9911f3a670854cbab08d71cc58947b42dc7a4759 packages/kor-travel-map-admin/frontend/src/components/ui (GPL-3.0-or-later)
// Derived-From: form-field-shared.ts, form-field-input.tsx, form-select.tsx, form-textarea.tsx
// Modified: 2026-12-14 — 컨트롤의 접근성 속성을 한 곳에서 만들고 앱별 입력과 도움말·메시지 슬롯을 주입한다.
"use client";

import * as React from "react";
import { Field, FieldDescription, FieldError, FieldLabel } from "./field.js";
import { NativeSelect } from "./native-select.js";
import { Textarea } from "./textarea.js";

export type FieldShellProps = {
  label: React.ReactNode;
  hint?: React.ReactNode;
  help?: React.ReactNode;
  error?: string | null;
  required?: boolean;
  className?: string;
  labelClassName?: string;
};

export function useFieldIds(id?: string) {
  const generated = React.useId();
  const fieldId = id ?? generated;
  return { fieldId, hintId: fieldId + "-hint", errorId: fieldId + "-error" };
}

export function describedBy(...ids: (string | undefined)[]) {
  return ids.filter(Boolean).join(" ") || undefined;
}

// 별표와 도움말 버튼이 문자열 라벨의 접근성 이름에 섞이지 않게 한다.
export function requiredFieldAriaLabel(label: React.ReactNode, required?: boolean, help?: React.ReactNode) {
  return (required || help !== undefined) && typeof label === "string" ? label : undefined;
}

type ControlProps = FieldShellProps & {
  id?: string;
  reserveMessage?: boolean;
  "aria-describedby"?: string;
  disabled?: boolean;
  readOnly?: boolean;
};
type WithField<P> = Omit<P, "aria-invalid"> & FieldShellProps & { reserveMessage?: boolean };
type InputProps<Size> = Omit<React.ComponentProps<"input">, "size"> & { size?: Size };
type Caption = Pick<FieldShellProps, "label" | "required" | "help" | "labelClassName"> & { fieldId: string };
type Feedback = Pick<FieldShellProps, "hint" | "error"> & {
  showMessage: boolean;
  showHint: boolean;
  errorId: string;
  hintId: string;
};

function useControl<P extends ControlProps>(props: P) {
  const {
    label, hint, help, error, className, labelClassName, id, required,
    reserveMessage = true, "aria-describedby": external, ...native
  } = props;
  const { fieldId, hintId, errorId } = useFieldIds(id);
  const showHint = !error && Boolean(hint);
  const showMessage = reserveMessage || showHint || Boolean(error);
  return {
    frame: {
      className, unavailable: props.disabled || props.readOnly,
      caption: { label, help, required, fieldId, labelClassName },
      feedback: { hint, error, showMessage, showHint, hintId, errorId },
    },
    control: {
      id: fieldId,
      "aria-invalid": error ? true : undefined,
      "aria-describedby": describedBy(external, error ? errorId : showHint ? hintId : undefined),
      "aria-label": requiredFieldAriaLabel(label, required, help),
      "aria-required": required || undefined,
      ...native,
    },
  };
}

/** 모듈 단위로 한 번 연결한다. 앱마다 다른 입력 크기 타입과 ref를 그대로 보존한다. */
export function createFormFields<Size extends string | number>({
  Input, HelpTip, FieldMessage,
}: {
  Input: React.ComponentType<InputProps<Size>>;
  HelpTip: React.ComponentType<{ label: string; children: React.ReactNode }>;
  FieldMessage: React.ComponentType<{ children: React.ReactNode }>;
}) {
  function FieldCaption({ fieldId, labelClassName, label, required, help }: Caption) {
    return (
      <FieldLabel htmlFor={fieldId} className={labelClassName}>
        {label}
        {required && <span aria-hidden="true"> *</span>}
        {help !== undefined && <HelpTip label={typeof label === "string" ? label : "이 필드"}>{help}</HelpTip>}
      </FieldLabel>
    );
  }

  function FieldFeedback({ showMessage, error, errorId, hint, showHint, hintId }: Feedback) {
    if (!showMessage) return null;
    return (
      <FieldMessage>
        {error ? <FieldError id={errorId}>{error}</FieldError>
          : showHint ? <FieldDescription id={hintId}>{hint}</FieldDescription> : null}
      </FieldMessage>
    );
  }

  function Frame({ className, unavailable, caption, feedback, children }:
    React.PropsWithChildren<ReturnType<typeof useControl>["frame"]>) {
    return (
      <Field className={className} data-disabled={unavailable || undefined} data-invalid={feedback.error ? true : undefined}>
        <FieldCaption {...caption} />
        {children}
        <FieldFeedback {...feedback} />
      </Field>
    );
  }

  function FormField(props: WithField<InputProps<Size>>) {
    const { frame, control } = useControl(props);
    return <Frame {...frame}><Input {...control} /></Frame>;
  }

  function FormSelect(props: WithField<React.ComponentProps<typeof NativeSelect>>) {
    const { frame, control } = useControl(props);
    return <Frame {...frame}><NativeSelect className="w-full" {...control} /></Frame>;
  }

  function FormTextArea(props: WithField<React.ComponentProps<typeof Textarea>>) {
    const { frame, control } = useControl(props);
    return <Frame {...frame}><Textarea {...control} /></Frame>;
  }

  return { FormField, FormSelect, FormTextArea, FieldCaption, FieldFeedback };
}
