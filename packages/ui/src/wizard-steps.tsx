// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-geo@fa8f1e7b3bed32cb0712266b2ccbb2f51b10a2f4 kor-travel-geo-ui/components/admin/shared/WizardSteps.tsx
// Modified: 2026-12-17 — 앱 CSS 클래스 대신 공용 토큰으로 그리고 단계 상태를 data-state와 숨김 문구로 알린다.
import type * as React from "react";

import { cn } from "./utils.js";

export type WizardStepsProps = Omit<React.ComponentProps<"ol">, "children"> & {
  steps: readonly React.ReactNode[];
  /** 0부터 세는 현재 단계. 단계 수 이상이면 모두 완료, 음수면 모두 남은 단계로 표시한다. */
  current: number;
  /** 목록의 접근성 이름. */
  ariaLabel?: string;
};

type StepState = "complete" | "current" | "upcoming";

/** 단계 이름이 같아도 위치가 정체성이므로 위치로 만든 식별자를 붙인다. */
function stepEntries(steps: readonly React.ReactNode[]) {
  return steps.map((step, index) => ({ id: `wizard-step-${index}`, step, index }));
}

/**
 * 여러 단계 작업의 진행 표시. 현재 단계는 `aria-current="step"`으로, 완료 단계는 숨김 문구 "(완료)"로
 * 알린다. `list-none`에서 목록 의미를 잃는 브라우저(Safari)를 위해 `role="list"`를 명시한다.
 */
export function WizardSteps({ steps, current, ariaLabel = "진행 단계", className, ...props }: WizardStepsProps) {
  return (
    <ol role="list" aria-label={ariaLabel} {...props} data-slot="wizard-steps"
      className={cn("m-0 flex list-none flex-wrap items-center gap-x-3 gap-y-2 p-0 text-kt-sm", className)}>
      {stepEntries(steps).map(({ id, step, index }) => {
        const state: StepState = index < current ? "complete" : index === current ? "current" : "upcoming";
        return (
          <li key={id} data-slot="wizard-step" data-state={state}
            aria-current={state === "current" ? "step" : undefined}
            className={cn(
              "inline-flex items-center gap-1.5",
              state === "current" ? "font-semibold text-kt-text-primary" : "text-kt-text-secondary",
            )}>
            <span aria-hidden="true" data-slot="wizard-step-index"
              className={cn(
                "inline-flex size-6 shrink-0 items-center justify-center rounded-full border text-kt-xs tabular-nums",
                state === "current" ? "border-kt-brand bg-kt-brand text-kt-brand-foreground"
                  : state === "complete" ? "border-kt-success bg-kt-success-tint text-kt-success"
                    : "border-kt-border bg-kt-surface-card",
              )}>
              {state === "complete" ? "✓" : index + 1}
            </span>
            <span>{step}</span>
            {state === "complete" ? <span className="sr-only"> (완료)</span> : null}
          </li>
        );
      })}
    </ol>
  );
}
