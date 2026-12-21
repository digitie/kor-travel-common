// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 정적 로그 목록 — 서버가 한 번에 돌려준 로그 줄(예: 적재 작업 `log_tail`, 작업 상세의 마지막 출력)을 읽기 전용으로
// 보이고 전체를 한 번에 복사한다. 실시간 tail·필터·쪽 넘김은 `LogExplorer`·로그 콘솔이 맡는다.
"use client";

import * as React from "react";
import { useClipboardCopy } from "./copy-button.js";
import { redactText } from "./ops-redaction.js";
import { Button } from "./button.js";
import { cn } from "./utils.js";

/** 화면에 그릴 최대 줄 수 기본값. 넘는 줄은 앞쪽(오래된 줄)을 덜어 내고 몇 줄을 덜었는지 알린다. */
export const OPS_STATIC_LOG_MAX_LINES = 2000;

export type OpsStaticLogProps = {
  /** 로그 줄 목록 또는 줄바꿈으로 이어진 문자열. null이면 "로그 없음"이다. */
  lines: readonly string[] | string | null | undefined;
  /** 접근성 이름(예: "적재 작업 로그"). */
  label: string;
  /** 그릴 최대 줄 수(최신 줄 기준). 기본 2000. 복사는 덜어 낸 줄을 포함하지 않는다(보이는 것과 같은 값). */
  maxLines?: number;
  /** 줄 번호를 보인다. 기본 참. */
  lineNumbers?: boolean;
  /** 비었을 때 문구. */
  emptyText?: string;
  /** 스크롤 영역 최대 높이 class. 기본 `max-h-96`. */
  heightClassName?: string;
  className?: string;
  /** 바깥 `data-testid`. */
  testId?: string;
};

function toLines(lines: OpsStaticLogProps["lines"]): string[] {
  if (lines === null || lines === undefined) return [];
  if (typeof lines !== "string") return [...lines];
  const list = lines.split(/\r?\n/);
  // 문자열 끝의 줄바꿈 하나는 빈 줄로 세지 않는다(배열로 받은 빈 줄은 그대로 둔다).
  if (list.length > 0 && list[list.length - 1] === "") list.pop();
  return list;
}

/** 사용자 정의 로그와 작업 보고서도 같은 범위의 가린 행만 표시·복사하도록 한다. */
export function prepareOpsStaticLog(lines: OpsStaticLogProps["lines"], maxLines = OPS_STATIC_LOG_MAX_LINES) {
  const limit = Number.isInteger(maxLines) && maxLines > 0 ? maxLines : OPS_STATIC_LOG_MAX_LINES;
  const all = toLines(lines);
  const omitted = Math.max(0, all.length - limit);
  const shown = all.slice(omitted).map((line) => redactText(line));
  return { shown, omitted, firstNumber: omitted + 1, text: shown.join("\n") };
}

/**
 * 읽기 전용 로그 줄 목록과 "전체 복사". 줄은 React text로만 그리고(HTML 해석 없음) 비밀처럼 보이는 조각은
 * `redactText`로 한 번 더 가린다 — 서버가 이미 가렸다는 가정에 기대지 않는다. 복사 값도 가린 값이다.
 */
export function OpsStaticLog({ lines, label, maxLines = OPS_STATIC_LOG_MAX_LINES, lineNumbers = true,
  emptyText = "로그가 없습니다.", heightClassName = "max-h-96", className, testId }: OpsStaticLogProps) {
  const { shown, omitted, firstNumber, text } = React.useMemo(
    () => prepareOpsStaticLog(lines, maxLines), [lines, maxLines],
  );
  const [failure, setFailure] = React.useState<"unsupported" | "error" | null>(null);
  const { copied, copy } = useClipboardCopy(text, { onFailure: setFailure });
  const empty = shown.length === 0;
  return (
    <div data-slot="ops-static-log" data-testid={testId} className={cn("grid min-w-0 gap-2", className)}>
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
        <span data-slot="ops-static-log-count" className="tabular-nums">
          {empty ? "0줄" : `${shown.length.toLocaleString("ko-KR")}줄`}
          {omitted > 0 && ` (앞의 ${omitted.toLocaleString("ko-KR")}줄은 생략)`}
        </span>
        <Button variant="outline" size="sm" disabled={empty} data-slot="ops-static-log-copy"
          onClick={() => { setFailure(null); void copy(); }}>
          {copied ? "복사됨" : omitted > 0 ? "보이는 줄 복사" : "전체 복사"}
        </Button>
      </div>
      <span aria-live="polite" className="sr-only">
        {copied ? "로그를 복사했습니다." : ""}
      </span>
      {failure && (
        <p role="status" data-slot="ops-static-log-copy-failed" className="text-xs text-kt-warning">
          자동 복사를 사용할 수 없습니다. 로그를 직접 선택해 복사하세요.
        </p>
      )}
      {empty ? (
        <p data-slot="ops-static-log-empty" className="text-sm text-muted-foreground">{emptyText}</p>
      ) : (
        // 스크롤 영역은 키보드로 닿아야 한다(WCAG 2.1.1) — region + tabIndex.
        <div role="region" aria-label={label} tabIndex={0} data-slot="ops-static-log-body"
          className={cn("overflow-auto rounded-md border border-kt-border bg-muted/40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-kt-focus", heightClassName)}>
          <ol className="m-0 list-none p-2 font-mono text-xs leading-5 select-text">
            {shown.map((line, index) => (
              <li key={index} data-slot="ops-static-log-line" className="flex gap-3 whitespace-pre-wrap [overflow-wrap:anywhere]">
                {lineNumbers && (
                  <span aria-hidden="true" className="w-10 shrink-0 text-right text-muted-foreground tabular-nums select-none">
                    {firstNumber + index}
                  </span>
                )}
                <span className="min-w-0">{line === "" ? " " : line}</span>
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}
