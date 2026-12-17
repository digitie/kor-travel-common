// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-geo@fa8f1e7b3bed32cb0712266b2ccbb2f51b10a2f4 kor-travel-geo-ui/components/admin/shared/IssueList.tsx
// Modified: 2026-12-17 — 앱 CSS 클래스 대신 data-slot·data-tone을 두고 같은 문구가 반복돼도 key가 겹치지 않게 했다.
import { AlertTriangleIcon, XCircleIcon } from "lucide-react";
import type * as React from "react";

import { withOccurrenceKeys } from "./admin-lists.js";
import { Alert, AlertDescription, AlertTitle } from "./alert.js";
import { cn } from "./utils.js";

export type IssueListProps = Omit<React.ComponentProps<"div">, "children" | "title" | "role"> & {
  /** `error`는 진행을 막는 항목(차단), `warn`은 확인 후 진행할 수 있는 항목이다. */
  tone: "error" | "warn";
  title: React.ReactNode;
  items: readonly string[];
};

/**
 * 차단·경고 목록. 항목이 없으면 그리지 않는다. 차단은 `role="alert"`로 즉시 알리고 경고는
 * `role="status"`로 조용히 알린다. 색만이 아니라 아이콘과 제목으로도 구분한다.
 */
export function IssueList({ tone, title, items, className, ...props }: IssueListProps) {
  if (!items.length) return null;
  const error = tone === "error";
  const Icon = error ? XCircleIcon : AlertTriangleIcon;
  return (
    <Alert
      variant={error ? "destructive" : "warning"}
      {...props}
      role={error ? "alert" : "status"}
      data-slot="issue-list"
      data-tone={tone}
      className={className}
    >
      <Icon aria-hidden="true" />
      <AlertTitle>{title}</AlertTitle>
      <AlertDescription className={cn(!error && "text-current")}>
        <ul data-slot="issue-list-items" className="m-0 list-disc pl-4">
          {withOccurrenceKeys(items, (item) => item).map(({ key, value }) => (
            <li key={key}>{value}</li>
          ))}
        </ul>
      </AlertDescription>
    </Alert>
  );
}
