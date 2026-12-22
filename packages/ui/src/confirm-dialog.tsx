// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-weather@7e6d4bd0a7cdcc69d0c2787eebe66670a1590250 packages/kor-travel-weather-admin/frontend/components/confirm-dialog.tsx (GPL-3.0-or-later)
// Derived-From: ConfirmDialogProvider, useConfirm
// Modified: 2026-12-14 — 동사 검증·대기 중 약속의 취소와 트리거 확인창을 분리한다; 2026-12-18 — 패널 묶음 확인(usePanelConfirm); 2026-12-22 — 뒤로 가기 닫기 opt-in
"use client";

import * as React from "react";

import { Button as CommonButton } from "./button.js";
import { useDialogFocusReturn } from "./dialog-focus-return.js";
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogHeader,
  AlertDialogTrigger,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogTitle,
} from "./alert-dialog.js";

/**
 * Generic "OK" labels are rejected: a confirm names the action (`삭제`, `보관`, `취소 요청`,
 * `즉시 실행`) so the operator reads what the primary button will do (design.md §Copy: "No `확인`
 * on a confirm — name the action"). Literal labels are checked at the type level; runtime values
 * (`string`) are checked in {@link resolveConfirmLabel} (throws in development).
 */
type GenericConfirmLabel =
  | "확인"
  | "예"
  | "네"
  | "OK"
  | "Ok"
  | "ok"
  | "Okay"
  | "okay"
  | "Yes"
  | "yes"
  | "Confirm"
  | "confirm";

/** `L` unless it is a generic OK label — then `never`, so the call site fails to type-check. */
type ConfirmVerbLabel<L extends string> = L extends GenericConfirmLabel ? never : L;

interface ConfirmOptions<L extends string = string> {
  /** 질문형 제목 — 무엇을 하려는지 (`'{key}' 대상을 삭제할까요?`). alertdialog의 접근성 이름이 된다. */
  title: string;
  /** 결과 한 줄 — 무엇이 어떻게 되는지·되돌릴 수 있는지 (design.md §Microinteractions). */
  description: React.ReactNode;
  /** 행동을 이름 짓는 동사 라벨 (`삭제` · `보관` · `취소 요청`). `확인`/`OK` 계열은 타입·런타임에서 거부. */
  confirmLabel: ConfirmVerbLabel<L>;
  /** 기본 `취소`. */
  cancelLabel?: string;
  /** true면 확인 버튼이 destructive 스타일 (비가역 행동). */
  destructive?: boolean;
}

type ConfirmFn = <L extends string>(options: ConfirmOptions<L>) => Promise<boolean>;

/** 다이얼로그가 그리는 내용. 닫힘 애니메이션 동안에도 마지막 값이 남아 있어야 한다(P2-3). */
type ConfirmView = {
  title: string;
  description: React.ReactNode;
  confirmLabel: string;
  cancelLabel: string;
  destructive: boolean;
};

const GENERIC_CONFIRM_LABELS: ReadonlySet<string> = new Set([
  "확인",
  "예",
  "네",
  "ok",
  "okay",
  "yes",
  "confirm",
]);

/**
 * Runtime twin of {@link ConfirmVerbLabel} for labels that reach us as plain `string`
 * (lookup tables, props). Development: throw so the call site is fixed. Production: fall back
 * to a neutral verb rather than rendering `확인`.
 */
function resolveVerbLabel(label: string | undefined, production: boolean): string {
  const trimmed = label?.trim() ?? "";
  const isGeneric = trimmed.length === 0 || GENERIC_CONFIRM_LABELS.has(trimmed.toLowerCase());
  if (!isGeneric) return trimmed;
  if (!production) {
    throw new Error(
      `useConfirm: confirmLabel은 행동을 이름 짓는 동사여야 합니다 (예: 삭제 · 보관 · 취소 요청). ` +
        `받은 값: ${JSON.stringify(label)}`,
    );
  }
  return "진행";
}

export function createConfirmDialog(
  Button: React.ComponentType<
    React.ComponentProps<"button"> & {
      size: "sm";
      variant: "destructive-solid" | "default" | "outline";
    }
  >,
  production: boolean,
) {
  const ConfirmContext = React.createContext<ConfirmFn | null>(null);
  const resolveConfirmLabel = (label: string | undefined) => resolveVerbLabel(label, production);

  /**
   * `window.confirm` 대체 (§3). 루트에 한 번 마운트하고, 호출부는
   * `const confirm = useConfirm(); if (!(await confirm({...}))) return;`.
   *
   * 비가역·파괴적 행동에만 쓴다(가역 행동은 optimistic + Undo, design.md §Microinteractions).
   * 첫 포커스는 `취소`(안전한 기본값); Escape / backdrop은 `false`로 settle된다. 실행 중 loading은
   * dialog가 아니라 호출한 트리거(`Button loading`)가 보인다 — 여기서는 즉시 닫힌다.
   */
  function ConfirmDialogProvider({ children, backDismiss }: { children: React.ReactNode; backDismiss?: boolean }) {
    // 열림 여부와 내용을 분리한다: settle 은 `open` 만 내리고 `view` 는 그대로 두므로
    // 닫힘 트랜지션(180ms) 동안 제목/설명/버튼 라벨이 빈칸으로 깜빡이지 않는다(P2-3).
    const [view, setView] = React.useState<ConfirmView | null>(null);
    const [open, setOpen] = React.useState(false);
    const resolveRef = React.useRef<((confirmed: boolean) => void) | null>(null);

    const confirm = React.useCallback<ConfirmFn>((options) => {
      const confirmLabel = resolveConfirmLabel(options.confirmLabel);
      return new Promise<boolean>((resolve) => {
        // 앞선 confirm 이 아직 살아 있으면(연속 호출) 안전한 기본값으로 먼저 정리한다.
        resolveRef.current?.(false);
        resolveRef.current = resolve;
        setView({
          title: options.title,
          description: options.description,
          confirmLabel,
          cancelLabel: options.cancelLabel?.trim() || "취소",
          destructive: options.destructive === true,
        });
        setOpen(true);
      });
    }, []);

    const settle = React.useCallback((confirmed: boolean) => {
      const resolve = resolveRef.current;
      resolveRef.current = null;
      setOpen(false);
      resolve?.(confirmed);
    }, []);

    return (
      <ConfirmContext value={confirm}>
        {children}
        <ControlledConfirm open={open} backDismiss={backDismiss} onCancel={() => settle(false)}>
          <AlertDialogTitle>{view?.title}</AlertDialogTitle>
          {view?.description ? (
            <AlertDialogDescription>{view.description}</AlertDialogDescription>
          ) : null}
          <AlertDialogFooter>
            <AlertDialogCancel size="sm" variant="outline">
              {view?.cancelLabel ?? "취소"}
            </AlertDialogCancel>
            {/* design.md §CTA voice: the destructive FILL exists only inside confirm dialogs. */}
            <Button
              size="sm"
              type="button"
              variant={view?.destructive ? "destructive-solid" : "default"}
              onClick={() => settle(true)}
            >
              {view?.confirmLabel}
            </Button>
          </AlertDialogFooter>
        </ControlledConfirm>
      </ConfirmContext>
    );
  }

  function useConfirm(): ConfirmFn {
    const confirm = React.use(ConfirmContext);
    if (confirm === null) {
      throw new Error("useConfirm은 ConfirmDialogProvider 아래에서만 사용할 수 있습니다.");
    }
    return confirm;
  }

  return { ConfirmDialogProvider, useConfirm };
}
export type PanelConfirmOptions = {
  /**
   * 거짓이면 새 확인 요청을 곧바로 `false`로 끝내고, 참 → 거짓으로 바뀌는 순간 대기 중인 확인도 `false`로 끝낸다
   * (패널이 닫히거나 인증 관측이 끊긴 경우). 기본 참.
   */
  enabled?: boolean;
  /** 참이면 일반 "확인" 라벨을 throw 대신 "진행"으로 바꾼다. 기본은 `NODE_ENV === "production"`(개발 중에는 throw). */
  production?: boolean;
  /** 닫힌 뒤 초점을 돌려줄 곳이 사라졌을 때의 대체 대상(예: 패널 제목). */
  fallbackFocus?: () => HTMLElement | null;
  /** 뒤로 가기를 취소로 처리한다. 기본은 끔이고 마운트한 뒤 바꾸지 않는다. */
  backDismiss?: boolean;
};

/**
 * 확인창을 그것을 연 패널에 묶는다. 루트 `ConfirmDialogProvider`(뒤 요청이 앞 요청을 밀어냄)와 달리
 * - 이미 열린 확인이 있으면 새 요청은 열지 않고 곧바로 `false`다(동시 요청 거부).
 * - `enabled`가 거짓이 되거나 패널이 unmount되면 대기 중인 확인은 `false`로 끝난다.
 *
 * ```tsx
 * const { confirm, confirmation } = usePanelConfirm({ enabled: authenticated });
 * if (!(await confirm({ title: "…을 다시 시작할까요?", description: "…", confirmLabel: "다시 시작" }))) return;
 * return <section>…{confirmation}</section>;
 * ```
 */
declare const process: { env: { NODE_ENV?: string } } | undefined;

function isProductionBuild(): boolean {
  // 번들러가 상수로 바꾼다. process가 없는 브라우저는 운영으로 본다(사용자 화면에서 throw하지 않는다).
  return typeof process === "undefined" || process.env.NODE_ENV === "production";
}

export function usePanelConfirm({ enabled = true, production = isProductionBuild(), fallbackFocus, backDismiss }: PanelConfirmOptions = {}): {
  confirm: ConfirmFn;
  confirmation: React.ReactNode;
  pending: boolean;
} {
  const [view, setView] = React.useState<ConfirmView | null>(null);
  const [open, setOpen] = React.useState(false);
  const pending = React.useRef<((accepted: boolean) => void) | null>(null);
  const focus = useDialogFocusReturn({ fallbackFocus });
  // 이전 렌더의 confirm을 await 너머로 들고 있어도 지금의 enabled를 읽는다.
  const enabledRef = React.useRef(enabled);
  React.useLayoutEffect(() => {
    enabledRef.current = enabled;
  }, [enabled]);
  const finish = React.useCallback((accepted: boolean) => {
    const resolve = pending.current;
    pending.current = null;
    setOpen(false);
    resolve?.(accepted);
  }, []);
  React.useEffect(() => () => {
    pending.current?.(false);
    pending.current = null;
  }, []);
  React.useEffect(() => {
    if (enabled) return () => finish(false);
    return undefined;
  }, [enabled, finish]);
  const confirm = React.useCallback<ConfirmFn>((options) => {
    if (!enabledRef.current || pending.current) return Promise.resolve(false);
    const confirmLabel = resolveVerbLabel(options.confirmLabel, production);
    return new Promise<boolean>((resolve) => {
      pending.current = resolve;
      setView({
        title: options.title,
        description: options.description,
        confirmLabel,
        cancelLabel: options.cancelLabel?.trim() || "취소",
        destructive: options.destructive === true,
      });
      setOpen(true);
    });
  }, [production]);
  const confirmation = (
    <ControlledConfirm open={open} backDismiss={backDismiss} onCancel={() => finish(false)} {...focus}>
      <AlertDialogTitle>{view?.title}</AlertDialogTitle>
      {view?.description ? <AlertDialogDescription>{view.description}</AlertDialogDescription> : null}
      <AlertDialogFooter>
        <AlertDialogCancel size="sm" variant="outline">{view?.cancelLabel ?? "취소"}</AlertDialogCancel>
        <CommonButton size="sm" type="button" variant={view?.destructive ? "destructive-solid" : "default"}
          data-slot="panel-confirm-action" onClick={() => finish(true)}>
          {view?.confirmLabel}
        </CommonButton>
      </AlertDialogFooter>
    </ControlledConfirm>
  );
  return { confirm, confirmation, pending: open };
}

/** 트리거를 가진 확인창. 권한 안내·입력 조건·버튼과 포커스 복원은 호출자가 정한다. */
export function TriggerConfirm({
  trigger,
  title,
  description,
  children,
  footer,
  onOpenChange,
  Content = AlertDialogContent,
}: {
  trigger: React.ReactNode;
  title: string;
  description?: React.ReactNode;
  children?: React.ReactNode;
  footer: (close: () => void) => React.ReactNode;
  onOpenChange?: (open: boolean) => void;
  Content?: typeof AlertDialogContent;
}) {
  const [open, setOpen] = React.useState(false);
  const change = (next: boolean) => {
    setOpen(next);
    onOpenChange?.(next);
  };
  return (
    <AlertDialog open={open} onOpenChange={change}>
      <AlertDialogTrigger asChild>{trigger}</AlertDialogTrigger>
      <Content>
        <AlertDialogHeader>
          <AlertDialogTitle>{title}</AlertDialogTitle>
          {description ? <AlertDialogDescription>{description}</AlertDialogDescription> : null}
        </AlertDialogHeader>
        {children}
        <AlertDialogFooter>{footer(() => change(false))}</AlertDialogFooter>
      </Content>
    </AlertDialog>
  );
}
export type { ConfirmFn, ConfirmOptions, ConfirmVerbLabel };

/** 외부에서 열림을 관리한다. 처리 중에는 대화상자 자체의 닫기 요청도 무시한다. */
export function ControlledConfirm({
  open,
  busy = false,
  backDismiss,
  onCancel,
  children,
  ...content
}: React.ComponentProps<typeof AlertDialogContent> & {
  open: boolean;
  busy?: boolean;
  /** 뒤로 가기를 취소로 처리한다. 처리 중에는 닫지 않는다. 기본은 끔이고 마운트한 뒤 바꾸지 않는다. */
  backDismiss?: boolean;
  onCancel: () => void;
}) {
  return (
    <AlertDialog
      open={open}
      backDismiss={backDismiss}
      onOpenChange={(next) => {
        if (!next && !busy) onCancel();
      }}
    >
      <AlertDialogContent
        {...content}
        onEscapeKeyDown={(event) => {
          if (busy) event.preventDefault();
          content.onEscapeKeyDown?.(event);
        }}
      >
        {children}
      </AlertDialogContent>
    </AlertDialog>
  );
}
