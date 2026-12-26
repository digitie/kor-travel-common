// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { ChevronDownIcon, ChevronUpIcon, XIcon } from "lucide-react";
import {
  createContext, use, useCallback, useEffect, useEffectEvent, useId, useLayoutEffect, useRef, useState,
  type ComponentProps, type MouseEvent, type PointerEvent, type Ref, type RefObject,
} from "react";
import { dismissTopLayer, useBackDismiss } from "./back-dismiss.js";
import { useDialogFocusReturn } from "./dialog-focus-return.js";
import { useMediaQuery } from "./use-media-query.js";
import { cn } from "./utils.js";

type SheetContext = {
  panel: RefObject<HTMLElement | null>;
  titleId: string;
  bodyId: string;
  contentKey?: string;
  docked: boolean;
  expanded: boolean;
  setExpanded: (expanded: boolean) => void;
  close: () => void;
};
const DetailSheetContext = createContext<SheetContext | null>(null);

function useDetailSheet() {
  const sheet = use(DetailSheetContext);
  if (!sheet) throw new Error("DetailSheet 안에서만 사용할 수 있습니다.");
  return sheet;
}

/** 앱이 넘긴 ref와 함께 쓴다. 폭을 재는 콜백 ref가 렌더할 때마다 떨어졌다 붙지 않게 한다. */
function useSharedRef<T>(own: RefObject<T | null>, ref: Ref<T> | undefined) {
  return useCallback((node: T | null) => {
    own.current = node;
    if (typeof ref === "function") return ref(node);
    if (ref) ref.current = node;
    return undefined;
  }, [own, ref]);
}

export interface DetailSheetProps extends ComponentProps<"section"> {
  open: boolean;
  /** 닫기 버튼, 뒤로 가기, Escape, 아래로 끌기가 모두 부른다. 닫지 않으려면 `open`을 그대로 둔다. */
  onClose: () => void;
  /** 보고 있는 대상의 ID. 열린 채 바뀌면 본문을 맨 위로 올리고 초점을 다시 옮긴다. */
  contentKey?: string;
  /** 모바일의 전체 높이 여부. 생략하면 열 때마다 `defaultExpanded`에서 시작한다. */
  expanded?: boolean;
  defaultExpanded?: boolean;
  onExpandedChange?: (expanded: boolean) => void;
  /** 이 조건에서는 지도 옆에 붙인다. 높이 단계와 끌기가 없다. */
  dockedQuery?: string;
  /** 열 때와 대상이 바뀔 때 초점을 받을 곳. 생략하면 패널 자체다. */
  initialFocus?: RefObject<HTMLElement | null>;
  /** 닫은 뒤 초점을 받을 곳. 생략하면 마지막으로 연 요소다. 초점을 받지 못하는 지도 마커나 주소로 바로 열면 지정한다. 함수는 닫은 뒤에 부른다. */
  finalFocus?: RefObject<HTMLElement | null> | (() => HTMLElement | null);
}

/** 지도를 막지 않는 상세 패널. 좁은 화면은 아래에서 올라오고 넓은 화면은 지도 영역 왼쪽에 붙는다. */
export function DetailSheet({ open, ...props }: DetailSheetProps) {
  // 닫힌 동안에도 새로 고침 뒤 남은 방문 기록을 치운다.
  useBackDismiss({ open, onDismiss: props.onClose });
  return open ? <OpenSheet {...props} /> : null;
}

function OpenSheet({
  onClose, contentKey, expanded: controlled, defaultExpanded = false, onExpandedChange, dockedQuery = "(min-width: 64rem)",
  initialFocus, finalFocus, className, children, ref, ...props
}: Omit<DetailSheetProps, "open">) {
  const [local, setLocal] = useState(defaultExpanded);
  const docked = useMediaQuery(dockedQuery);
  const expanded = controlled ?? local;
  const panel = useRef<HTMLElement>(null);
  const titleId = useId();
  const bodyId = useId();
  const setExpanded = (next: boolean) => {
    setLocal(next);
    onExpandedChange?.(next);
  };
  useBackDismiss({ open: expanded && !docked, onDismiss: () => setExpanded(false) });
  const attach = useSharedRef(panel, ref);
  usePanelFocus(panel, contentKey, initialFocus, finalFocus);
  usePanelEscape(panel);
  return (
    // react-doctor-disable-next-line react-doctor/jsx-no-constructed-context-values -- 값이 바뀌지 않는 렌더는 부모가 넘긴 children도 새로 그리는 렌더라 묶어도 줄지 않는다.
    <DetailSheetContext value={{ panel, titleId, bodyId, contentKey, docked, expanded, setExpanded, close: onClose }}>
      {/* react-doctor-disable-next-line react-doctor/prefer-html-dialog -- 지도를 막지 않는 비모달 패널이라 초점을 가두거나 바깥을 끄지 않는다. */}
      <section
        role="dialog"
        aria-labelledby={props["aria-label"] ? undefined : titleId}
        tabIndex={-1}
        data-slot="detail-sheet"
        {...props}
        data-docked={docked}
        data-expanded={docked || expanded}
        ref={attach}
        className={cn("kt-detail-sheet", className)}
      >
        {children}
      </section>
    </DetailSheetContext>
  );
}

/** 열거나 대상을 바꾸면 패널로, 닫으면 연 곳으로 초점을 옮긴다. 사용자가 이미 다른 곳을 쓰고 있으면 두지 않는다. */
function usePanelFocus(
  panel: RefObject<HTMLElement | null>, contentKey: string | undefined,
  initialFocus: DetailSheetProps["initialFocus"], finalFocus: DetailSheetProps["finalFocus"],
) {
  const focus = useDialogFocusReturn({ initialFocus, finalFocus });
  const enter = useEffectEvent(() => {
    const event = new Event("focus", { cancelable: true });
    // 패널 안에서 대상을 바꿨으면 처음 연 곳을 그대로 기억한다.
    if (!panel.current?.contains(document.activeElement)) focus.onOpenAutoFocus(event);
    if (!event.defaultPrevented) (initialFocus?.current ?? panel.current)?.focus({ preventScroll: true });
  });
  const leave = useEffectEvent(() => focus.onCloseAutoFocus(new Event("focus", { cancelable: true })));
  useLayoutEffect(() => enter(), [contentKey]);
  useLayoutEffect(() => {
    const node = panel.current;
    // 패널이 문서에서 빠져 초점이 사라진 다음에 돌려준다. Strict Mode의 재실행은 패널이 남아 있다.
    return () => queueMicrotask(() => { if (!node?.isConnected) leave(); });
  }, [panel]);
}

/** Escape는 뒤로 가기와 같은 한 단계를 닫는다. 위에 뜬 창과 패널 밖의 입력칸이 쓰는 Escape는 건드리지 않는다. */
function usePanelEscape(panel: RefObject<HTMLElement | null>) {
  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key !== "Escape" || event.defaultPrevented || event.isComposing) return;
      const target = event.target instanceof Element ? event.target : null;
      if (!panel.current?.contains(target) &&
        target?.closest("input, textarea, select, [contenteditable], dialog, [role=dialog], [role=alertdialog], [role=menu], [role=listbox]")) return;
      event.preventDefault();
      dismissTopLayer();
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [panel]);
}

const DRAG_START = 8;
/** 이보다 적게 움직이고 놓으면 누른 것이다. 브라우저도 손가락이 이만큼은 흔들려도 클릭으로 본다. */
const TAP_SLOP = 15;
const DRAG_STEP = 48;
const FLING = 0.5;

/** 손잡이와 머리글을 끌면 높이가 따라오고, 놓으면 한 단계만 바뀐다. 다시 렌더하지 않고 CSS 변수로만 움직인다. */
function useSheetDrag() {
  const { panel, docked, expanded, setExpanded, close } = useDetailSheet();
  const listening = useRef<AbortController>(undefined);
  /** 누른 자리에서 가장 멀리 끈 거리. */
  const dragged = useRef(0);
  useEffect(() => () => listening.current?.abort(), []);
  if (docked) return {};
  return {
    onPointerDown(event: PointerEvent<HTMLElement>) {
      dragged.current = 0;
      const sheet = panel.current;
      if (!event.isPrimary || event.button !== 0 || !sheet) return;
      // 스크롤되는 이름은 손가락으로 끌면 브라우저가 스크롤한다. 그 전에 시트를 움직이면 이름이 손가락에서 벗어나 스크롤되지 않는다.
      if (event.pointerType !== "mouse" && event.target instanceof Element && event.target.closest("[data-scrolls]")) return;
      const from = event.clientY;
      const height = sheet.offsetHeight;
      let last = { y: from, at: event.timeStamp, speed: 0 };
      listening.current?.abort();
      const { signal } = (listening.current = new AbortController());
      const finish = () => {
        listening.current?.abort();
        sheet.removeAttribute("data-dragging");
        sheet.style.removeProperty("--kt-detail-drag");
      };
      // 마우스는 첫 움직임에 머리글을 벗어날 수 있어 창 전체에서 따라간다.
      window.addEventListener("pointermove", (move) => {
        const distance = Math.abs(move.clientY - from);
        if (move.pointerId !== event.pointerId || (!dragged.current && distance < DRAG_START)) return;
        dragged.current = Math.max(dragged.current, distance);
        last = { y: move.clientY, at: move.timeStamp, speed: (move.clientY - last.y) / Math.max(1, move.timeStamp - last.at) };
        sheet.setAttribute("data-dragging", "");
        sheet.style.setProperty("--kt-detail-drag", `${Math.max(0, height + from - move.clientY)}px`);
      }, { signal });
      window.addEventListener("pointerup", (up) => {
        if (up.pointerId !== event.pointerId) return;
        finish();
        if (dragged.current < TAP_SLOP) return;
        // 멈춘 채 놓으면 마지막 속도를 쓰지 않는다. 빠르게 튕기면 거리보다 방향을 따른다.
        const speed = up.timeStamp - last.at < 100 ? last.speed : 0;
        const moved = Math.abs(speed) > FLING ? speed * DRAG_STEP / FLING : up.clientY - from;
        if (moved > DRAG_STEP && !expanded) close();
        else if (moved > DRAG_STEP || (moved < -DRAG_STEP && !expanded)) setExpanded(!expanded);
      }, { signal });
      window.addEventListener("pointercancel", finish, { signal });
    },
    // 끌기를 끝낸 자리의 버튼이 눌리지 않게 한다. 키보드로 누른 클릭(detail 0)은 그대로 둔다.
    onClickCapture(event: MouseEvent<HTMLElement>) {
      if (dragged.current < TAP_SLOP || event.detail === 0) return;
      dragged.current = 0;
      event.preventDefault();
      event.stopPropagation();
    },
  };
}

/** 요약 높이와 전체 높이를 오가는 손잡이. 넓은 화면에서는 그리지 않는다. 머리글 안에 두지 않는다. */
export function DetailSheetHandle({ className, children, ...props }: ComponentProps<"button">) {
  const { docked, expanded, setExpanded, bodyId } = useDetailSheet();
  const drag = useSheetDrag();
  if (docked) return null;
  return (
    <button type="button" data-slot="detail-sheet-handle" aria-label={expanded ? "상세 줄이기" : "상세 크게 보기"}
      aria-expanded={expanded} aria-controls={bodyId} {...props} {...drag} className={cn("kt-detail-sheet-handle", className)}
      onClick={(event) => {
        props.onClick?.(event);
        if (!event.defaultPrevented) setExpanded(!expanded);
      }}>
      {children ?? (expanded ? <ChevronDownIcon aria-hidden="true" /> : <ChevronUpIcon aria-hidden="true" />)}
    </button>
  );
}

/** 이름, 날씨, 닫기를 두는 줄. 좁은 화면에서는 이 줄을 끌어도 높이가 바뀐다. */
export function DetailSheetHeader({ className, ...props }: ComponentProps<"div">) {
  return <div data-slot="detail-sheet-header" {...props} {...useSheetDrag()} className={cn("kt-detail-sheet-header", className)} />;
}

/** 칸이 스크롤되는지 지금 한 번, 그리고 칸의 크기나 안의 내용이 바뀔 때마다 알린다. 돌려주는 함수로 그만둔다. */
function watchScrolls(node: HTMLElement, report: (scrolls: boolean) => void) {
  if (typeof ResizeObserver === "undefined") return undefined;
  const measure = () => report(node.scrollHeight > node.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(node).overflowY));
  const sizes = new ResizeObserver(measure);
  // 새로 보기 시작하면 배치가 끝난 뒤 한 번 알려 주므로, 내용이 바뀔 때 직접 재지 않는다.
  const watch = () => {
    sizes.disconnect();
    sizes.observe(node);
    for (const child of node.children) sizes.observe(child);
  };
  const changes = new MutationObserver(watch);
  changes.observe(node, { childList: true, characterData: true, subtree: true });
  watch();
  measure();
  return () => {
    sizes.disconnect();
    changes.disconnect();
    report(false);
  };
}

/** 이 칸이 지금 스크롤되는지 본다. 스크롤될 때만 키보드 초점을 받아야 한다(Safari는 스스로 주지 않는다). */
function useScrolls(box: RefObject<HTMLElement | null>, active = true) {
  const { panel } = useDetailSheet();
  const [scrolls, setScrolls] = useState(false);
  useLayoutEffect(() => (active && box.current ? watchScrolls(box.current, setScrolls) : undefined), [box, active]);
  useLayoutEffect(() => {
    const node = box.current, sheet = panel.current;
    if (!scrolls) return;
    // 초점이 있는 채 스크롤이 필요 없어지면 초점이 문서로 사라지지 않게 패널로 옮긴다.
    return () => { if (document.activeElement === node) sheet?.focus({ preventScroll: true }); };
  }, [box, panel, scrolls]);
  return scrolls;
}

/** 펼친 시트에서 이름이 넘칠 때만 `data-scrolls`를 단다. 넘치지 않는 이름은 잡아 끌면 시트가 움직여야 한다. */
export function DetailSheetTitle({ className, ref, ...props }: ComponentProps<"h2">) {
  const { titleId, docked, expanded } = useDetailSheet();
  const title = useRef<HTMLHeadingElement>(null);
  const scrolls = useScrolls(title, !docked && expanded);
  return <h2 data-slot="detail-sheet-title" data-scrolls={scrolls ? "" : undefined} tabIndex={scrolls ? 0 : undefined} {...props}
    ref={useSharedRef(title, ref)} id={titleId} className={cn("kt-detail-sheet-title", className)} />;
}

export function DetailSheetClose({ className, children, labeled = false, onClick, ...props }: ComponentProps<"button"> & {
  /** X 옆에 "닫기"를 적은 테두리 단추. 처음 온 사람이 많은 공개 화면에 쓴다. 머리글이 좁으면 X만 보인다. */
  labeled?: boolean;
}) {
  const { close } = useDetailSheet();
  return (
    <button type="button" data-slot="detail-sheet-close" aria-label="닫기" data-labeled={labeled ? "" : undefined} {...props} className={cn("kt-detail-sheet-close", className)}
      onClick={(event) => {
        onClick?.(event);
        if (!event.defaultPrevented) close();
      }}>
      {children ?? <><XIcon aria-hidden="true" />{labeled && <span data-word="">닫기</span>}</>}
    </button>
  );
}

/** 넘치는 내용은 이 안에서만 스크롤한다. 본문 안의 위치로 옮기려면 `ref`로 이 요소를 스크롤한다. */
export function DetailSheetBody({ className, ref, ...props }: ComponentProps<"div">) {
  const { bodyId, contentKey } = useDetailSheet();
  const body = useRef<HTMLDivElement>(null);
  const scrolls = useScrolls(body);
  useLayoutEffect(() => { if (body.current) body.current.scrollTop = 0; }, [contentKey]);
  return <div data-slot="detail-sheet-body" {...(scrolls && { tabIndex: 0, role: "group", "aria-label": "상세 내용" })} {...props} ref={useSharedRef(body, ref)} id={bodyId} className={cn("kt-detail-sheet-body", className)} />;
}
