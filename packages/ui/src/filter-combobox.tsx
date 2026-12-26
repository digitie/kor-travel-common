// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-map@9911f3a670854cbab08d71cc58947b42dc7a4759 packages/kor-travel-map-admin/frontend/src/components/multi-filter-combobox.tsx (GPL-3.0-or-later)
// Derived-From: MultiFilterCombobox
// Modified: 2026-12-14 — 직접 추가와 목록 선택의 검색·키보드·포커스 처리를 분리해 공유한다.
"use client";

import * as React from "react";
import { XIcon } from "lucide-react";
import { Popover, PopoverAnchor, PopoverContent } from "./popover.js";
import { cn } from "./utils.js";

type Option = { label: string; value: string };
export type FilterComboboxOptions = {
  id: string;
  options: readonly Option[];
  value: string[];
  onChange: (values: string[]) => void;
  mode?: "single" | "multiple";
  disabled?: boolean;
  inputValue?: string;
  onInputValueChange?: (query: string) => void;
  maxSelected?: number;
};

type CreateOptions = {
  normalize: (values: readonly string[]) => string[];
  limit: number;
};

/** 직접 추가는 선택한 값을 후보에서 빼고, 목록 선택은 선택 상태를 표시해 다시 해제할 수 있다. */
function candidates(options: readonly Option[], selected: Set<string>, query: string, create?: CreateOptions) {
  const text = create ? query.trim() : query;
  const search = text.toLocaleLowerCase();
  const matches = options.filter(item =>
    (!create || !selected.has(item.value)) && item.label.toLocaleLowerCase().includes(search));
  if (!create) return matches;
  const items = matches.slice(0, create.limit);
  if (text && !selected.has(text) && !matches.some(item => item.value === text)) {
    items.unshift({ value: text, label: "추가: " + text });
  }
  return items;
}

export function useFilterCombobox({
  id, options, value, onChange, mode = "multiple", disabled = false,
  inputValue, onInputValueChange, maxSelected, create,
}: FilterComboboxOptions & { create?: CreateOptions }) {
  const anchor = React.useRef<HTMLDivElement>(null);
  const input = React.useRef<HTMLInputElement>(null);
  const [open, setOpen] = React.useState(false);
  const [local, setLocal] = React.useState("");
  const query = inputValue ?? local;
  const expanded = open && !disabled;
  const single = mode === "single";
  const initial = create ? -1 : 0;
  const [highlight, setHighlight] = React.useState({ query, index: initial });
  const selected = React.useMemo(() => new Set(value), [value]);
  const filtered = React.useMemo(() => candidates(options, selected, query, create), [options, selected, query, create]);
  const active = highlight.query === query && highlight.index < filtered.length ? highlight.index : initial;
  const optionId = (index: number) => id + "-option-" + index;
  const activeId = expanded && filtered[active] ? optionId(active) : undefined;
  const listId = id + "-listbox";
  const label = (key: string) => options.find(item => item.value === key)?.label ?? key;
  const atLimit = !single && maxSelected !== undefined && value.length >= maxSelected;
  const unavailable = (key: string) => disabled || (atLimit && !selected.has(key));

  React.useEffect(() => {
    if (activeId) document.getElementById(activeId)?.scrollIntoView?.({ block: "nearest" });
  }, [activeId]);

  function changeQuery(text: string) {
    setLocal(text);
    onInputValueChange?.(text);
    setHighlight({ query: text, index: initial });
  }
  const changeOpen = React.useCallback((next: boolean) => {
    setOpen(next);
    if (!next) setHighlight({ query: "", index: initial });
  }, [initial]);
  function remove(key: string) {
    if (disabled) return;
    if (single && inputValue === undefined) setLocal("");
    onChange(value.filter(item => item !== key));
    input.current?.focus();
  }
  function choose(key: string) {
    if (unavailable(key)) return;
    if (single) {
      if (inputValue === undefined) setLocal(label(key));
      onChange([key]);
      changeOpen(false);
    } else if (create) {
      if (!key || selected.has(key)) return;
      onChange(create.normalize([...value, key]));
      changeQuery("");
      changeOpen(false);
    } else if (selected.has(key)) {
      remove(key);
    } else {
      onChange([...value, key]);
    }
  }
  function escape(event: React.KeyboardEvent | KeyboardEvent) {
    if (!expanded) return;
    event.preventDefault();
    event.stopPropagation();
    if (!single && !create) changeQuery("");
    input.current?.focus();
    changeOpen(false);
  }
  function onKeyDown(event: React.KeyboardEvent<HTMLInputElement>) {
    if (disabled || event.nativeEvent.isComposing) return;
    const key = event.key;
    const count = filtered.length;
    if (key === "ArrowDown" || key === "ArrowUp") {
      event.preventDefault();
      setOpen(true);
      if (!count) return;
      const down = key === "ArrowDown";
      const next = active + (down ? 1 : -1);
      // 직접 추가는 양 끝에서 멈추고, 목록 선택은 순환한다.
      const index = create
        ? (active < 0 ? (down ? 0 : count - 1) : Math.max(0, Math.min(next, count - 1)))
        : (expanded ? (next + count) % count : 0);
      setHighlight({ query, index });
    } else if (create && expanded && count && (key === "Home" || key === "End")) {
      event.preventDefault();
      setHighlight({ query, index: key === "Home" ? 0 : count - 1 });
    } else if (key === "Enter" && (expanded || create)) {
      event.preventDefault();
      const item = filtered[active];
      if (item) choose(item.value);
      else if (create) choose(query.trim());
    } else if (key === "Escape") {
      escape(event);
    } else if (create && key === "Backspace" && !query && value.length) {
      remove(value[value.length - 1]!);
    }
  }

  return {
    anchor, active, selected, filtered, label, remove, choose, unavailable, optionId, listId,
    setActive: (index: number) => setHighlight({ query, index }),
    popover: { open: expanded, onOpenChange: changeOpen },
    content: {
      onOpenAutoFocus: (event: Event) => event.preventDefault(),
      onCloseAutoFocus: (event: Event) => event.preventDefault(),
      onInteractOutside: (event: Event) => {
        if (event.target instanceof Node && anchor.current?.contains(event.target)) event.preventDefault();
      },
      onEscapeKeyDown: (event: KeyboardEvent) => {
        if (event.isComposing) event.preventDefault();
        else escape(event);
      },
    },
    inputProps: {
      ref: input, role: "combobox", disabled, value: query, "aria-autocomplete": "list" as const,
      "aria-expanded": expanded, "aria-activedescendant": activeId,
      "aria-controls": expanded && (!create || filtered.length) ? listId : undefined,
      onClick: () => setOpen(true),
      onFocus: () => setOpen(true),
      onChange: (event: React.ChangeEvent<HTMLInputElement>) => {
        changeQuery(event.target.value);
        setOpen(true);
      },
      onKeyDown,
    },
  };
}

export type MultiFilterComboboxProps = {
  ariaLabel: string;
  className?: string;
  options: string[];
  values: string[];
  onChange: (values: string[]) => void;
  placeholder: string;
};

/** 직접 입력을 허용하는 필터. 입력 크기와 값 정규화는 각 앱의 기존 규칙을 쓴다. */
export function MultiFilterCombobox({
  ariaLabel, className, options, values, onChange, placeholder, Input, normalize,
}: MultiFilterComboboxProps & {
  Input: React.ComponentType<Omit<React.ComponentProps<"input">, "size"> & { size?: "sm" }>;
  normalize: CreateOptions["normalize"];
}) {
  const id = React.useId();
  const selected = React.useMemo(() => normalize(values), [normalize, values]);
  const choices = React.useMemo(() => normalize(options).map(value => ({ value, label: value })), [normalize, options]);
  const create = React.useMemo(() => ({ normalize, limit: 12 }), [normalize]);
  const box = useFilterCombobox({ id, value: selected, options: choices, onChange, create });
  return (
    <Popover {...box.popover}>
      <PopoverAnchor asChild>
        <div ref={box.anchor} className={cn("relative flex min-w-0 flex-col gap-1", className)}
          onFocus={() => box.popover.onOpenChange(true)}
          onBlur={event => {
            if (!event.currentTarget.contains(event.relatedTarget)) box.popover.onOpenChange(false);
          }}>
          <div className="flex min-h-control flex-wrap items-center gap-1 pointer-coarse:gap-2 pointer-coarse:py-1 rounded-control border border-input bg-card px-2 py-0.5 transition-[border-color,background-color] duration-fast ease-out has-[input:focus-visible]:outline-2 has-[input:focus-visible]:outline-offset-2 has-[input:focus-visible]:outline-focus">
            {/* 터치 화면은 칩(36px)과 간격(8px)을 더해 44px이다. 넓힌 × 자리가 옆이나 아래 칩에 닿지 않는다. */}
            {selected.map(value => (
              <span key={value} className="inline-flex h-[max(--spacing(6),1.5em+--spacing(1))] pointer-coarse:h-9 max-w-full items-center gap-0.5 rounded-control border border-border bg-surface-subtle pl-2 pr-0.5 pointer-coarse:pr-1 text-2xs text-text-primary">
                <span className="max-w-36 truncate">{value}</span>
                <button type="button" aria-label={value + " 제거"} className="relative inline-flex size-5 shrink-0 items-center justify-center rounded-control text-text-secondary transition-[color,background-color] duration-fast ease-out before:absolute before:-inset-1 pointer-coarse:before:-inset-3 hover:bg-surface-muted hover:text-text-primary focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-focus active:bg-surface-muted"
                  onClick={() => box.remove(value)}>
                  <XIcon aria-hidden="true" className="size-3" />
                </button>
              </span>
            ))}
            <Input {...box.inputProps} aria-label={ariaLabel} size="sm"
              className="min-w-28 flex-1 border-0 bg-transparent px-1 shadow-none data-[size=sm]:px-1 hover:bg-transparent focus-visible:border-transparent focus-visible:bg-transparent focus-visible:outline-0" placeholder={selected.length ? "추가" : placeholder} />
          </div>
        </div>
      </PopoverAnchor>
      {box.popover.open && (
        <PopoverContent {...box.content} role="presentation" align="start" sideOffset={4} className="w-[var(--radix-popover-trigger-width)] max-h-56 overflow-auto rounded-panel border border-border bg-card p-1 shadow-elevated">
          {box.filtered.length ? (
            <div id={box.listId} role="listbox">
              {box.filtered.map((item, index) => (
                <div key={item.value} role="option" id={box.optionId(index)} data-index={index}
                  aria-selected={index === box.active} className="flex min-h-control-sm w-full [overflow-wrap:anywhere] cursor-pointer items-center rounded-control px-2 text-left text-xs text-text-primary transition-[color,background-color] duration-fast ease-out hover:bg-surface-subtle aria-selected:bg-surface-subtle active:bg-surface-muted"
                  onMouseDown={event => event.preventDefault()} onClick={() => box.choose(item.value)}>
                  {item.label}
                </div>
              ))}
            </div>
          ) : (
            <p className="px-2 py-1.5 text-xs text-text-secondary">선택지가 없습니다.</p>
          )}
        </PopoverContent>
      )}
    </Popover>
  );
}
