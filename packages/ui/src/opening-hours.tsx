// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { Clock3Icon } from "lucide-react";
import { DetailPair } from "./detail-list.js";
import { HelpTip } from "./help-tip.js";
import { cn } from "./utils.js";

/** 표시용 한 행. 일부 시각만 있으면 제공된 원문을 그대로 전달한다. */
export type OpeningHoursRow = {
  /** 같은 안내가 반복되면 고유 식별자를 전달한다. */
  id?: string;
  label: string;
  value: string | null;
  source?: string | null;
};

export type OpeningHoursListProps = {
  /** 현재 상태와 주간 영업일은 서로 다를 수 있다. 두 값 모두 서버 판정을 사용한다. */
  today?: OpeningHoursRow | null;
  week?: readonly OpeningHoursRow[];
  exceptions?: readonly OpeningHoursRow[];
  /** 주간 표에 배정할 수 없는 출처별 원문이나 부분 정보. */
  sources?: readonly OpeningHoursRow[];
  /** 같은 화면에 여러 장소가 있을 때 장소명을 포함한 접근성 이름. */
  label?: string;
  className?: string;
};

const titles = {
  today: undefined,
  week: "주간 영업시간",
  exceptions: "예외일",
  sources: "출처별 안내",
};

function HoursRows({ kind, rows }: { kind: keyof typeof titles; rows: readonly OpeningHoursRow[] }) {
  if (!rows.length) return null;
  const title = titles[kind];
  const today = kind === "today";
  const notes = kind === "sources";
  return (
    <div
      data-slot={`opening-hours-${kind}`}
      className={cn(
        "min-w-0 text-kt-sm",
        today && "flex items-start gap-2.5 rounded-kt-panel bg-kt-brand-tint p-3",
        kind === "exceptions" && "border-s-2 border-kt-control-line ps-3",
        notes && "not-first:border-t not-first:border-kt-border not-first:pt-3",
      )}
    >
      {today && <Clock3Icon aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-kt-brand" />}
      {title && (
        <p className={notes ? "mb-2 text-kt-xs font-medium text-kt-text-secondary" : "mb-1.5 font-semibold"}>
          {title}
        </p>
      )}
      <dl
        aria-label={title}
        className={notes ? "grid min-w-0 gap-3" : "grid min-w-0 gap-1.5"}
        data-slot="detail-list"
      >
        {rows.map(({ id, label, value, source }) => (
          <DetailPair
            key={id ?? JSON.stringify([label, value, source])}
            label={label}
            HelpTip={HelpTip}
            groupClassName={cn(
              "grid min-w-0 items-baseline gap-x-3 gap-y-0.5",
              kind === "week" && "grid-cols-[min(4em,30%)_minmax(0,1fr)]",
              kind === "exceptions" && "grid-cols-[min(6em,35%)_minmax(0,1fr)]",
            )}
            titleClassName={today || notes
              ? "min-w-0 text-kt-xs font-medium text-kt-text-secondary"
              : "min-w-0 text-kt-text-secondary"}
            valueClassName={cn(
              "min-w-0 whitespace-pre-wrap tabular-nums",
              today && "text-kt-lg font-semibold",
              kind === "week" && "font-medium",
              notes && "text-kt-xs",
            )}
          >
            {value === null || value === "" ? "미제공" : value}
            {source && (
              <span className="mt-0.5 block text-kt-xs font-normal text-kt-text-secondary">출처 {source}</span>
            )}
          </DetailPair>
        ))}
      </dl>
    </div>
  );
}

/** 제공된 행 순서를 보존한다. 휴무·익일 경계·예외일을 표시 문자열로 추론하지 않는다. */
export function OpeningHoursList({
  today,
  week = [],
  exceptions = [],
  sources = [],
  label = "영업시간",
  className,
}: OpeningHoursListProps) {
  if (!today && !week.length && !exceptions.length && !sources.length) return null;
  return (
    <section
      aria-label={label}
      data-slot="opening-hours-list"
      className={cn("grid min-w-0 gap-4 break-keep text-kt-text-primary [overflow-wrap:anywhere]", className)}
    >
      {today && <HoursRows kind="today" rows={[today]} />}
      <HoursRows kind="week" rows={week} />
      <HoursRows kind="exceptions" rows={exceptions} />
      <HoursRows kind="sources" rows={sources} />
    </section>
  );
}
