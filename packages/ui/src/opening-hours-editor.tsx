// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useId, useRef, useState, type ChangeEvent } from "react";
import { ChevronDown, Clock3, Plus, Trash2 } from "lucide-react";
import { Button } from "./button.js";
import { Input } from "./input.js";
import {
  readWeek,
  writeWeek,
  type HoursValue,
  type WeeklySchedule,
} from "./weekly-schedule.js";
import { useTypedBeforeReady } from "./typed-before-ready.js";
import { cn } from "./utils.js";

export { readWeek, writeWeek, type HoursValue, type WeeklySchedule };
type Slot = WeeklySchedule[number]["slots"][number] & { id: string };
type Row = Omit<WeeklySchedule[number], "slots"> & { slots: Slot[] };
const name = (day: number) => "일월화수목금토"[day] + "요일";
const tomorrow = ({ start, end }: Slot) => start && end && end <= start;

function summary(row: Row, partial: boolean) {
  if (row.mode === "off") return partial ? "미확인" : "휴무";
  if (row.mode === "all") return "24시간 영업";
  return row.slots
    .map((slot) =>
      slot.start && slot.end
        ? slot.start + " – " + (tomorrow(slot) ? "다음 날 " : "") + slot.end
        : "시간 입력",
    )
    .join(" · ");
}

function PartialBox(props: {
  disabled: boolean;
  checked: boolean;
  onChange: (event: ChangeEvent<HTMLInputElement>) => void;
}) {
  const field = useRef<HTMLInputElement>(null);
  useTypedBeforeReady(field, props.checked, props.onChange);
  return (
    <label className="flex min-h-11 cursor-pointer items-center gap-2 text-kt-xs text-kt-text-secondary">
      <input
        ref={field}
        type="checkbox"
        className="size-4 shrink-0 accent-kt-brand"
        {...props}
      />
      시간이 없는 요일은 미확인으로 표시
    </label>
  );
}

export interface OpeningHoursEditorProps {
  /** 편집 원본. 다른 장소나 새 서버 버전으로 전환할 때 key를 변경한다. */
  defaultValue: HoursValue | null;
  onChange: (value: HoursValue | null) => void;
  /** 오류가 있을 때는 마지막 유효값을 저장하지 않도록 저장 버튼도 잠근다. */
  onErrorChange: (error: string | null) => void;
  disabled?: boolean;
  className?: string;
}

export function OpeningHoursEditor({
  defaultValue,
  onChange,
  onErrorChange,
  disabled,
  className,
}: OpeningHoursEditorProps) {
  const id = useId();
  const serial = useRef(0);
  const empty = (): Slot => ({
    start: "",
    end: "",
    id: "added-" + serial.current++,
  });
  const [week, setWeek] = useState<Row[] | null>(
    () =>
      readWeek(defaultValue)?.map((row) => ({
        ...row,
        slots: row.slots.map((s) => ({ ...s, id: s.start })),
      })) ?? null,
  );
  const [preferPartial, setPartial] = useState(
    !defaultValue?.periods?.length || (defaultValue.partial ?? false),
  );
  const [active, setActive] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  if (!week)
    return (
      <p role="status">
        이 운영시간은 요일별로 나눌 수 없어 원본을 유지합니다.
      </p>
    );
  function commit(next: Row[], unknown: boolean) {
    setWeek(next);
    setPartial(unknown || next.every((row) => row.mode === "off"));
    const result = writeWeek(
      next,
      defaultValue,
      unknown || next.every((row) => row.mode === "off"),
    );
    setError(result.error);
    onErrorChange(result.error);
    if (result.error === null) onChange(result.value);
  }
  const noHours = week.every((row) => row.mode === "off");
  const partial = noHours || preferPartial;
  const off = partial ? "미확인" : "휴무";
  return (
    <fieldset
      data-slot="opening-hours-editor"
      disabled={disabled}
      className={cn("min-w-0 text-[length:var(--text-kt-sm)] text-kt-text-primary", className)}
    >
      <legend className="flex items-center gap-2 font-semibold">
        <Clock3 aria-hidden className="size-4 text-kt-brand" />
        운영시간
      </legend>
      <PartialBox
        disabled={noHours}
        checked={partial}
        onChange={(e) => commit(week, e.target.checked)}
      />
      <div className="divide-y divide-kt-border rounded-kt-panel border border-kt-border">
        {week.map((row) => {
          const label = name(row.day);
          const previous = week.find(
            (other) => other.day === (row.day + 6) % 7,
          );
          const carry =
            previous?.mode === "hours"
              ? previous.slots.find(
                  (slot) => tomorrow(slot) && slot.end >= "06:00",
                )
              : null;
          const shown = summary(row, partial);
          const text = carry
            ? "전날부터 " +
              carry.end +
              "까지" +
              (row.mode === "off" ? "" : " · " + shown)
            : shown;

          const expanded = active === row.day;
          const change = (next: Partial<Row>) =>
            commit(
              week.map((r) => (r.day === row.day ? { ...r, ...next } : r)),
              preferPartial,
            );
          const target = id + "-" + row.day;
          return (
            <div
              key={row.day}
              className={
                expanded ? "rounded-kt-panel bg-kt-brand-tint" : undefined
              }
            >
              <button
                type="button"
                aria-label={label + " " + text}
                aria-expanded={expanded}
                aria-controls={target}
                onClick={() => setActive(expanded ? null : row.day)}
                className="grid min-h-12 w-full grid-cols-[auto_1fr_auto] items-center gap-3 rounded-kt-panel px-3 py-2 text-start hover:bg-kt-brand-tint focus-visible:outline-2 focus-visible:outline-kt-focus"
              >
                <span className="font-medium">{label}</span>
                <span
                  className={cn(
                    "min-w-0 text-end text-[length:var(--text-kt-sm)] tabular-nums [overflow-wrap:anywhere]",
                    row.mode === "off"
                      ? "text-kt-text-secondary"
                      : "font-medium",
                  )}
                >
                  {text}
                </span>
                <ChevronDown
                  aria-hidden
                  className={cn(
                    "size-4 text-kt-text-secondary",
                    expanded && "rotate-180",
                  )}
                />
              </button>
              <div id={target} hidden={!expanded} className="px-3 pb-3">
                <div
                  role="group"
                  aria-label={label + " 운영 방식"}
                  className="mb-2 grid grid-cols-3 gap-1"
                >
                  {(["off", "hours", "all"] as const).map((mode) => (
                    <Button
                      key={mode}
                      type="button"
                      variant={mode === row.mode ? "default" : "outline"}
                      className="min-h-11 min-w-0 px-1"
                      aria-pressed={mode === row.mode}
                      onClick={() =>
                        change({
                          mode,
                          slots:
                            mode === "hours" && !row.slots.length
                              ? [empty()]
                              : row.slots,
                        })
                      }
                    >
                      {mode === "off"
                        ? carry
                          ? "추가 없음"
                          : off
                        : mode === "all"
                          ? "24시간"
                          : "영업"}
                    </Button>
                  ))}
                </div>
                {row.mode === "hours" && (
                  <>
                    {row.slots.map((slot, index) => {
                      const prefix = label + " " + (index + 1) + "구간 ";
                      return (
                        <div
                          key={slot.id}
                          className="mb-1 grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] items-end gap-1.5"
                        >
                          {(["start", "end"] as const).map((k) => (
                            <label
                              key={k}
                              className="min-w-0 text-kt-xs text-kt-text-secondary"
                            >
                              {k === "start"
                                ? "시작"
                                : tomorrow(slot)
                                  ? "다음 날 종료"
                                  : "종료"}
                              <Input
                                type="time"
                                step={60}
                                aria-label={
                                  prefix + (k === "start" ? "시작" : "종료")
                                }
                                className="mt-1 min-h-11 bg-background px-1 text-foreground tabular-nums"
                                value={slot[k]}
                                onChange={(e) =>
                                  change({
                                    slots: row.slots.map((s, i) =>
                                      i === index
                                        ? { ...s, [k]: e.target.value }
                                        : s,
                                    ),
                                  })
                                }
                              />
                            </label>
                          ))}
                          <Button
                            type="button"
                            variant="ghost"
                            className="size-11"
                            aria-label={prefix + "삭제"}
                            onClick={() => {
                              const slots = row.slots.filter(
                                (_, i) => index !== i,
                              );
                              change({
                                slots,
                                mode: slots.length ? "hours" : "off",
                              });
                            }}
                          >
                            <Trash2 aria-hidden />
                          </Button>
                        </div>
                      );
                    })}
                    <Button
                      type="button"
                      variant="ghost"
                      className="min-h-11 px-1 text-kt-brand"
                      onClick={() => change({ slots: [...row.slots, empty()] })}
                    >
                      <Plus aria-hidden />
                      시간대 추가
                    </Button>
                  </>
                )}
              </div>
            </div>
          );
        })}
      </div>
      {error && (
        <p role="alert" className="mt-2 text-kt-sm text-destructive">
          {error}
        </p>
      )}
      <p className="mt-2 text-kt-xs text-kt-text-secondary">
        휴게 시간이 있으면 시간대를 나눠 입력하세요. 종료 시각이 더 이르면 다음
        날에 마감합니다.
      </p>
    </fieldset>
  );
}
