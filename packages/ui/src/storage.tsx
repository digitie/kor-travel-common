// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { FileIcon, FolderIcon } from "lucide-react";
import type { ReactNode } from "react";
import { Button } from "./button.js";
import { Field, FieldDescription, FieldLabel } from "./field.js";
import { Input } from "./input.js";

export type StorageListState = "loading" | "inaccessible" | "error" | "ready";

export function storageListState(loading: boolean, error: unknown): StorageListState {
  if (error && typeof error === "object" && "status" in error &&
      (error.status === 401 || error.status === 403)) return "inaccessible";
  if (loading) return "loading";
  return error == null ? "ready" : "error";
}

type StorageObjectListProps<T> = {
  state: StorageListState;
  rows: readonly T[];
  empty: ReactNode;
  onRetry?: () => void;
  size?: { bytes: (row: T) => number | null | undefined; format: (bytes: number) => string };
  children: ReactNode;
};

// 일부 크기가 미상인 경우 부분합을 전체 용량으로 안내하지 않는다.
function visibleSize<T>(rows: readonly T[], size: StorageObjectListProps<T>["size"]) {
  if (!size) return null;
  let sum = 0;
  for (const row of rows) {
    const bytes = size.bytes(row);
    if (bytes == null || bytes < 0 || !Number.isSafeInteger(sum + bytes)) return "크기 미상";
    sum += bytes;
  }
  return size.format(sum);
}

/** 앱이 가상화·선택·권한별 작업과 확인 대화상자를 소유한다. */
export function StorageObjectList<T>({ state, rows, empty, onRetry, size, children }: StorageObjectListProps<T>) {
  if (state === "loading") return <p role="status">파일 목록을 불러오는 중…</p>;
  if (state !== "ready") {
    return (
      <div role="alert" className="flex flex-wrap items-center gap-2">
        {state === "inaccessible" ? "파일 목록에 접근할 권한이 없습니다." : "파일 목록을 불러오지 못했습니다."}
        {onRetry && <Button type="button" variant="outline" size="sm" onClick={onRetry}>다시 시도</Button>}
      </div>
    );
  }
  if (!rows.length) return <div role="status">{empty}</div>;
  return (
    <>
      <p role="status" className="mb-2 text-sm tabular-nums">
        현재 목록 {rows.length.toLocaleString("ko-KR")}건{size ? <> · {visibleSize(rows, size)}</> : null}
      </p>
      {children}
    </>
  );
}

/** 파일명은 앱이 공개한 표시명만 받는다. 경로와 다운로드 주소를 유추하지 않는다. */
export function StorageObjectName({ name, kind, detail, title }: {
  name: string;
  kind: "file" | "directory" | "group";
  detail?: ReactNode;
  title?: string;
}) {
  const Icon = kind === "file" ? FileIcon : FolderIcon;
  return (
    <span className="flex min-w-0 items-center gap-1.5">
      <Icon aria-hidden="true" className="size-3.5 shrink-0" />
      <span className="min-w-0">
        <bdi className="block break-all font-medium" title={title}>{name}</bdi>
        {detail != null && <span className="block text-xs">{detail}</span>}
      </span>
    </span>
  );
}

export function RetentionSummary({ items }: { items: readonly { label: string; value: ReactNode }[] }) {
  return (
    <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      {items.map(({ label, value }) => (
        <div key={label}>
          <dt className="text-sm">{label}</dt>
          <dd className="font-semibold tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function RetentionDaysField({ id, value, max, disabled, onChange }: {
  id: string;
  value: number | null;
  max: number;
  disabled: boolean;
  onChange: (days: number | null) => void;
}) {
  return (
    <Field>
      <FieldLabel htmlFor={id}>보존 기간</FieldLabel>
      <span className="flex items-center gap-2">
        <Input id={id} type="number" inputMode="numeric" min={0} max={max} step={1}
          aria-describedby={id + "-hint"} disabled={disabled} value={value ?? ""}
          onChange={(event) => {
            const days = event.currentTarget.valueAsNumber;
            onChange(Number.isFinite(days) ? days : null);
          }}
          onBlur={() => {
            if (value == null) return;
            const days = Math.min(max, Math.max(0, Math.round(value)));
            if (days !== value) onChange(days);
          }}
        />
        <span className="text-sm">일</span>
      </span>
      <FieldDescription id={id + "-hint"}>0 = 무기한 보존</FieldDescription>
    </Field>
  );
}
