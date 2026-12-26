// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-weather@7e6d4bd0a7cdcc69d0c2787eebe66670a1590250 packages/kor-travel-weather-admin/frontend/components/app-error-panel.tsx (GPL-3.0-or-later)
// Derived-From: AppErrorPanel
// Modified: 2026-12-14 — 복구 상태와 오류 문구를 공유하고 셸별 표현을 보존한다
"use client";
import type * as React from "react";
import { ArrowLeftIcon, RefreshCwIcon } from "lucide-react";
import { cn } from "./utils.js";
type AppErrorPanelProps = {
  error: Error & { digest?: string };
  reset?: () => void;
  standalone?: boolean;
  inShell?: boolean;
};

/**
 * 런타임 오류 패널 — 3부(무엇이 · 왜 · 무엇을 할까 — M18) 구조는 그대로, chrome 만 재설계:
 * 그림자 카드 대신 단일 가운데 열 + hairline (design.md §Depth, M8). 상세 정보는 hairline
 * 아래 접힘 영역의 mono 블록 하나(containment 1층).
 */
type Recovery = { recoverable: boolean; details: string; retry: () => void; goBack: () => void };
type RenderOptions = Recovery & {
  standalone: boolean;
  inShell: boolean;
  title: string;
  message: string;
};
export function createAppErrorPanel({
  useRecovery,
  Button,
  render,
}: {
  useRecovery: (error: AppErrorPanelProps["error"], reset: AppErrorPanelProps["reset"]) => Recovery;
  Button: React.ComponentType<React.ComponentProps<"button"> & { variant?: "outline" }>;
  render?: (options: RenderOptions) => React.ReactElement;
}) {
  return function AppErrorPanel({
    error,
    reset,
    standalone = false,
    inShell = false,
  }: AppErrorPanelProps) {
    const recovery = useRecovery(error, reset);
    const { recoverable, details, retry, goBack } = recovery;
    const title = "페이지를 다시 불러오지 못했습니다";
    const message = recoverable
      ? "현재 탭의 화면 런타임 상태가 서버와 맞지 않아 새로고침이 필요합니다."
      : "현재 탭의 UI 상태가 서버와 맞지 않거나, 화면 렌더링 중 오류가 발생했습니다.";
    if (render) return render({ ...recovery, standalone, inShell, title, message });

    return (
      <section
        className={cn(
          "flex items-center justify-center bg-surface-page px-6 py-10 text-text-primary",
          standalone ? "min-h-dvh" : "min-h-[min(640px,calc(100dvh-80px))]",
        )}
        role="alert"
      >
        <div className="flex w-full max-w-2xl flex-col gap-4">
          {/* 분류 라벨 12px/500 — uppercase/tracking 없음(m3). */}
          <p className="text-2xs font-medium text-text-secondary">UI 런타임 오류</p>
          <h1 className="text-xl leading-tight font-bold tracking-tight text-text-primary">
            {title}
          </h1>
          <p className="max-w-prose text-sm text-text-secondary">{message}</p>
          <div className="flex flex-wrap gap-2">
            <Button onClick={retry} type="button">
              <RefreshCwIcon aria-hidden="true" data-icon="inline-start" />
              다시 시도
            </Button>
            <Button onClick={goBack} type="button" variant="outline">
              <ArrowLeftIcon aria-hidden="true" data-icon="inline-start" />
              이전 화면
            </Button>
          </div>
          <details className="group/details mt-2 border-t border-border pt-3">
            <summary className="inline-flex min-h-control-sm max-md:min-h-11 pointer-coarse:min-h-11 cursor-pointer list-none items-center rounded-control px-1 text-xs font-medium text-text-secondary transition-[color,background-color] duration-fast ease-out hover:bg-surface-subtle hover:text-text-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus active:bg-surface-muted [&::-webkit-details-marker]:hidden">
              <span className="group-open/details:hidden">오류 정보 보기</span>
              <span className="hidden group-open/details:inline">오류 정보 닫기</span>
            </summary>
            <pre className="mt-2 max-h-48 overflow-auto rounded-control border border-border bg-surface-subtle p-3 font-mono text-2xs leading-normal break-words whitespace-pre-wrap text-text-primary">
              {details || "—"}
            </pre>
          </details>
        </div>
      </section>
    );
  };
}
