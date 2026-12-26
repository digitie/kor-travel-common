// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { CheckIcon, CopyIcon } from "lucide-react";
import { useState, type ComponentProps } from "react";
import { createPortal } from "react-dom";

import { useClipboardCopy } from "./copy-button.js";
import { splitRequestId } from "./request-id.js";
import { cn } from "./utils.js";

/** 요청 번호 한 줄. 작은 보조 글이고 누르면 복사한다. 복사할 수 없는 곳에서는 한 번 눌러 번호 전체를 고를 수 있다. */
export function RequestIdNote({ id, className, ...props }: Omit<ComponentProps<"span">, "children" | "id"> & { id: string }) {
  const { state, copy } = useClipboardCopy(id, { failureDuration: 4000 });
  const [label, setLabel] = useState<HTMLElement | null>(null);
  const place = label && (label.closest("dialog, [role=dialog], [role=alertdialog]") ?? document.body);
  const failed = state === "unsupported" || state === "error";
  const result = state === "copied" ? "복사했습니다" : failed ? "복사하지 못했습니다. 번호를 골라 복사하세요." : "";
  // 이 줄은 대개 `role="alert"` 안에 있다. 그 안에서 글이 바뀌면 오류 전체를 다시 읽을 수 있어, 읽어 줄 글은 밖에 두고 보이는 글은 감춘다.
  // 창 안의 오류면 그 창에 둔다. 모달 창이 열린 동안 창 밖의 글은 읽히지 않는다.
  // `text-kt-2xs`는 cn이 글자색과 같은 갈래로 보고 지운다. 크기는 변수로 적는다.
  return (
    <span data-slot="request-id-note" className={cn("flex max-w-full flex-wrap items-center gap-x-1.5 text-[length:var(--text-kt-2xs)] leading-normal text-kt-text-secondary", className)} {...props}>
      <span ref={setLabel}>요청 번호</span>
      <button type="button" aria-label="요청 번호 복사" onClick={() => void copy()}
        className="relative inline-flex size-6 shrink-0 cursor-pointer items-center justify-center rounded-kt-control before:absolute before:-inset-2 pointer-coarse:before:-inset-2.5 hover:bg-kt-surface-subtle hover:text-kt-text-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-kt-focus">
        {state === "copied" ? <CheckIcon aria-hidden="true" className="size-3.5 text-kt-success" /> : <CopyIcon aria-hidden="true" className="size-3.5" />}
      </button>
      <code className="min-w-0 font-mono break-all select-all">{id}</code>
      {failed && <span aria-hidden="true">{result}</span>}
      {place && createPortal(<span role="status" className="sr-only">{result}</span>, place)}
    </span>
  );
}

/** `withRequestId`로 만든 오류 문구를 그린다. 번호가 있으면 문구 아래에 작게 나눠 보인다. */
export function ErrorText({ children, className, messageId, ...props }: Omit<ComponentProps<"span">, "children"> & {
  children: string;
  /** 문구에만 붙이는 id. `aria-describedby`로 이으면 번호와 복사 단추는 읽지 않는다. */
  messageId?: string;
}) {
  const { message, requestId } = splitRequestId(children);
  return (
    <span data-slot="error-text" className={cn("break-keep wrap-anywhere", className)} {...props}>
      {messageId ? <span id={messageId}>{message}</span> : message}
      {requestId && <RequestIdNote id={requestId} className="mt-0.5" />}
    </span>
  );
}
