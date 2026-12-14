// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-weather@7e6d4bd0a7cdcc69d0c2787eebe66670a1590250 packages/kor-travel-weather-admin/frontend/components/status-badge.tsx (GPL-3.0-or-later)
// Derived-From: status-badge-variants.ts (toneBadgeVariant), StatusBadge, LevelBadge, SeverityBadge, HttpStatusBadge, LiveBadge
// Modified: 2026-12-14 — 상태 라벨·톤과 배지 렌더러를 앱에 남겼다
import * as React from "react";
import { cn as merge } from "./utils.js";
type StatusTone = "success" | "warning" | "destructive" | "info" | "neutral";
/** 같은 이름의 배지 variant를 쓰는 앱의 기본 매핑. */
export function toneBadgeVariant(tone: StatusTone): StatusTone {
  return tone;
}

type StatusBadgeProps = Omit<React.ComponentProps<"span">, "children"> & {
  status: string | null | undefined;
  /** tone 테이블 대신 강제할 tone(예: 도메인 규칙으로 이미 결정된 경우). */
  tone?: StatusTone;
  /** 표시 라벨을 직접 줄 때(기본은 statusLabel(status)). */
  label?: React.ReactNode;
  /** 앞의 상태 dot 숨김. */
  hideDot?: boolean;
};

export function StatusContent({
  hideDot,
  children,
}: {
  hideDot?: boolean;
  children: React.ReactNode;
}) {
  return (
    <>
      {hideDot ? null : (
        <span className="size-1.5 shrink-0 rounded-full bg-current" aria-hidden="true" />
      )}
      {children}
    </>
  );
}
export function createStatusBadges({
  Badge,
  NULL_GLYPH,
  toneFor,
  httpStatusTone,
  statusLabel,
  cn = merge,
}: {
  Badge: React.ComponentType<React.ComponentProps<"span"> & { statusTone: StatusTone }>;
  NULL_GLYPH: string;
  cn?: typeof merge;
  toneFor: (status: StatusBadgeProps["status"]) => StatusTone;
  statusLabel: (status: string) => React.ReactNode;
  httpStatusTone: (code: number | string | null | undefined) => StatusTone;
}) {
  function StatusBadge({
    status,
    tone,
    label,
    hideDot = false,
    className,
    ...props
  }: StatusBadgeProps) {
    const resolvedTone = tone ?? toneFor(status);
    const text = label ?? (status == null ? NULL_GLYPH : statusLabel(status));
    return (
      <Badge
        className={cn("gap-1.5", className)}
        data-tone={resolvedTone}
        statusTone={resolvedTone}
        {...props}
      >
        <StatusContent hideDot={hideDot}>{text}</StatusContent>
      </Badge>
    );
  }

  /** 로그 level / issue severity 배지 — 톤 테이블의 level 키(critical·error·warning·info·debug)를 읽는다. */
  function LevelBadge({
    level,
    ...props
  }: Omit<StatusBadgeProps, "status"> & { level: string | null | undefined }) {
    return <StatusBadge status={level} {...props} />;
  }

  /** severity 별칭 — LevelBadge와 동일 규칙. */
  const SeverityBadge = LevelBadge;

  /** HTTP status code 배지 — 코드 자체를 mono로 표기, 톤은 httpStatusTone. */
  function HttpStatusBadge({
    code,
    className,
    ...props
  }: Omit<StatusBadgeProps, "status" | "label" | "tone"> & {
    code: number | string | null | undefined;
  }) {
    const text = code === null || code === undefined || code === "" ? NULL_GLYPH : String(code);
    return (
      <StatusBadge
        className={cn("font-mono", className)}
        hideDot
        label={text}
        status={text === NULL_GLYPH ? null : text}
        tone={httpStatusTone(code)}
        {...props}
      />
    );
  }

  /**
   * live 연결/자동 갱신 상태 배지. 상태 문자열(live/connecting/reconnecting/polling/disabled/
   * unauthorized/unavailable …)로 톤을 정하고 라벨은 호출부의 사전(`label`)을 우선한다.
   * 갱신 시 재정렬·깜빡임 없이 텍스트만 바뀐다.
   */
  function LiveBadge({
    state,
    label,
    ...props
  }: Omit<StatusBadgeProps, "status"> & { state: string | null | undefined }) {
    return <StatusBadge aria-live="polite" label={label} role="status" status={state} {...props} />;
  }
  return { StatusBadge, LevelBadge, SeverityBadge, HttpStatusBadge, LiveBadge };
}
