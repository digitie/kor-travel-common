// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { Activity, act, createRef, StrictMode, Suspense, use, useState, type ReactNode } from "react";
import { hydrateRoot } from "react-dom/client";
import { renderToString } from "react-dom/server";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeAll, expect, it, vi } from "vitest";
import { AdminInput, Input } from "../src/input";
import { NativeSelect } from "../src/native-select";
import { OpsLogConsole } from "../src/ops-log-console";
import { Textarea } from "../src/textarea";
import { useImeSearch } from "../src/use-ime-search";

beforeAll(() => { (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true; });
afterEach(() => { document.body.replaceChildren(); });

function Form({ onChange, type, start = "" }: { onChange: (text: string) => void; type?: string; start?: string }) {
  const [text, setText] = useState(start);
  return <><Input aria-label="칸" type={type} value={text} onChange={event => { setText(event.target.value); onChange(event.target.value); }} /><output>{text}</output></>;
}
async function attach(node: React.ReactElement, type: (field: HTMLInputElement) => void) {
  const box = document.body.appendChild(document.createElement("div"));
  box.innerHTML = renderToString(node);
  const field = box.querySelector("input")!;
  type(field);
  const error = vi.spyOn(console, "error");
  const root = await act(async () => hydrateRoot(box, node));
  expect(error).not.toHaveBeenCalled();
  error.mockRestore();
  return { box, field, root };
}

it("붙기 전에 적은 글자를 onChange로 한 번 알린다", async () => {
  const onChange = vi.fn();
  const { box, field, root } = await attach(<Form onChange={onChange} />, field => { field.value = "시청"; });
  expect(onChange.mock.calls).toEqual([["시청"]]);
  expect(field.value).toBe("시청");
  expect(box.querySelector("output")!.textContent).toBe("시청");
  await act(async () => root.unmount());
});

it("관리자 입력은 준비 전에 적은 글자를 한 번 알리고 ref를 실제 입력에 연결한다", async () => {
  const ref = createRef<HTMLInputElement>();
  const change = vi.fn();
  const { field, root } = await attach(
    <AdminInput size="sm" ref={ref} value="" onChange={event => change(event.target.value)} />,
    input => { input.value = "휴양림"; },
  );
  expect(change.mock.calls).toEqual([["휴양림"]]);
  expect(ref.current).toBe(field);
  await act(async () => root.unmount());
  expect(ref.current).toBeNull();
});

it("관리자 입력 크기는 글자·터치 높이를 보장하고 일반 입력의 숫자 size와 구분한다", () => {
  const { container } = render(<><AdminInput /><AdminInput size="sm" className="w-40" /><Input size={12} /></>);
  const regular = container.querySelector('input[data-size="default"]')!;
  const small = container.querySelector('input[data-size="sm"]')!;
  const native = container.querySelector('input[size="12"]')!;
  for (const field of [regular, small]) {
    expect(field).toHaveAttribute("data-slot", "input");
    expect(field).not.toHaveAttribute("size");
    expect(field).toHaveClass("pointer-coarse:min-h-11");
    expect([...field.classList].filter(name => name.startsWith("h-"))).toHaveLength(1);
  }
  expect(regular).toHaveAttribute("data-size", "default");
  expect(regular).toHaveClass("h-[max(var(--kt-control-h),1.5em+--spacing(2)+2px)]", "text-sm");
  expect(small).toHaveAttribute("data-size", "sm");
  expect(small).toHaveClass("h-[max(var(--kt-control-h-sm),1.5em+--spacing(2)+2px)]", "text-xs", "md:text-xs", "w-40");
  expect(native).toHaveAttribute("size", "12");
  expect(native).not.toHaveAttribute("data-size");
  expect(native).toHaveClass("h-[max(--spacing(8),1.5em+--spacing(2))]");
});

function Search({ onCommit }: { onCommit: (text: string) => void }) {
  const { inputKey, inputProps } = useImeSearch({ value: "", resetKey: 0, onCommit });
  return <Input key={inputKey} aria-label="검색" {...inputProps} />;
}
it.each([["개발 모드(StrictMode)", true], ["운영과 같은 모드", false]])("붙기 전에 적은 검색어를 %s에서 한 번 검색한다", async (_, strict) => {
  vi.useFakeTimers();
  try {
    const onCommit = vi.fn();
    const search = <Search onCommit={onCommit} />;
    const { field, root } = await attach(strict ? <StrictMode>{search}</StrictMode> : search, input => { input.value = "시청"; });
    expect(field.value).toBe("시청");
    await act(async () => { vi.advanceTimersByTime(1000); });
    expect(onCommit.mock.calls).toEqual([["시청"]]);
    await act(async () => root.unmount());
  } finally { vi.useRealTimers(); }
});

it("검색을 기다리다 숨긴 화면은 다시 보여도 그 검색을 이어 가지 않는다", async () => {
  vi.useFakeTimers();
  try {
    const onCommit = vi.fn();
    const view = (mode: "visible" | "hidden") => <Activity mode={mode}><Search onCommit={onCommit} /></Activity>;
    const { rerender } = render(view("visible"));
    fireEvent.change(screen.getByLabelText("검색"), { target: { value: "시청" } });
    await act(async () => rerender(view("hidden")));
    await act(async () => rerender(view("visible")));
    await act(async () => { vi.advanceTimersByTime(1000); });
    expect(onCommit).not.toHaveBeenCalled();
  } finally { vi.useRealTimers(); }
});

it("비밀번호 칸의 값은 옮기지 않는다", async () => {
  const onChange = vi.fn();
  const { root } = await attach(<Form type="password" onChange={onChange} />, field => { field.value = "sample"; });
  expect(onChange).not.toHaveBeenCalled();
  await act(async () => root.unmount());
});

it("적지 않았거나 브라우저가 값을 다듬기만 한 칸은 onChange를 부르지 않는다", async () => {
  const onChange = vi.fn();
  const { root } = await attach(<Form onChange={onChange} start="처음" />, () => {});
  await act(async () => root.unmount());
  render(<><Input type="number" value="abc" onChange={onChange} /><Input value={"a\nb"} onChange={onChange} /><Textarea value={"a\r\nb"} onChange={onChange} /></>);
  expect(onChange).not.toHaveBeenCalled();
});

const never = new Promise<void>(() => {});
function Wait({ on, children }: { on: boolean; children: ReactNode }) {
  if (on) use(never);
  return children;
}
it.each([
  ["Suspense", (hidden: boolean, form: ReactNode) => <Suspense fallback="기다림"><Wait on={hidden}>{form}</Wait></Suspense>],
  ["Activity", (hidden: boolean, form: ReactNode) => <Activity mode={hidden ? "hidden" : "visible"}>{form}</Activity>],
])("%s로 숨었다가 다시 보여도 적은 글자를 옛 처리기로 알리지 않는다", async (_, wrap) => {
  const calls = vi.fn();
  function Pair() {
    const [form, setForm] = useState({ a: "", b: "" });
    const change = (next: typeof form) => { calls(); setForm(next); };
    return <><Input aria-label="가" value={form.a} onChange={event => change({ ...form, a: event.target.value })} />
      <Textarea aria-label="나" value={form.b} onChange={event => change({ ...form, b: event.target.value })} /><output>{JSON.stringify(form)}</output></>;
  }
  const form = <Pair />;
  const view = render(wrap(false, form));
  fireEvent.change(screen.getByLabelText("가"), { target: { value: "AAA" } });
  fireEvent.change(screen.getByLabelText("나"), { target: { value: "BBB" } });
  await act(async () => view.rerender(wrap(true, form)));
  expect(view.container.querySelector("input")!.style.display).toBe("none");
  await act(async () => view.rerender(wrap(false, form)));
  expect(view.container.querySelector("output")!.textContent).toBe('{"a":"AAA","b":"BBB"}');
  expect(calls).toHaveBeenCalledTimes(2);
});

it("ref는 그대로 칸을 가리키고 떼면 비운다", () => {
  const ref = createRef<HTMLInputElement>();
  const calls: unknown[] = [];
  const view = render(<><Input ref={ref} aria-label="하나" /><Textarea ref={node => { calls.push(node); }} aria-label="둘" /></>);
  expect(ref.current).toBe(screen.getByLabelText("하나"));
  expect(calls).toEqual([screen.getByLabelText("둘")]);
  view.unmount();
  expect(ref.current).toBeNull();
  expect(calls.at(-1)).toBeNull();
});

async function hydrate(node: React.ReactElement, touch: (box: HTMLElement) => void) {
  const box = document.body.appendChild(document.createElement("div"));
  box.innerHTML = renderToString(node);
  touch(box);
  const root = await act(async () => hydrateRoot(box, node));
  return { box, root };
}

it("처음부터 글이 든 textarea에 고쳐 쓴 글과 커서 자리를 살린다", async () => {
  const onChange = vi.fn();
  function Memo() {
    const [text, setText] = useState("처음");
    return <><Textarea value={text} onChange={event => { setText(event.target.value); onChange(event.target.value); }} /><Textarea defaultValue="그대로" /><output>{text}</output></>;
  }
  const { box, root } = await hydrate(<Memo />, box => {
    const [memo, plain] = box.querySelectorAll("textarea");
    memo!.focus();
    memo!.value = "처음 고친 글";
    memo!.setSelectionRange(2, 2);
    plain!.value = "바꾼 글";
  });
  const [memo, plain] = box.querySelectorAll("textarea");
  expect(onChange.mock.calls).toEqual([["처음 고친 글"]]);
  expect([memo!.value, memo!.selectionStart, plain!.value, box.querySelector("output")!.textContent]).toEqual(["처음 고친 글", 2, "바꾼 글", "처음 고친 글"]);
  await act(async () => root.unmount());
});

it("고른 값을 한 번 알리고, 저장 중이거나 손대지 않은 칸은 알리지 않는다", async () => {
  const onChange = vi.fn();
  const options = <><option value="a">가</option><option value="b">나</option></>;
  const form = <>
    <NativeSelect value="a" onChange={event => onChange("바꿈", event.target.value)}>{options}</NativeSelect>
    <NativeSelect value="a" loading onChange={() => onChange("저장 중")}>{options}</NativeSelect>
    <NativeSelect value="b" onChange={() => onChange("그대로")}>{options}</NativeSelect>
    <NativeSelect value="없는 값" onChange={() => onChange("없는 값")}>{options}</NativeSelect>
    <NativeSelect multiple value={["a"]} onChange={event => onChange("여럿", [...event.target.selectedOptions].map(option => option.value))}>{options}</NativeSelect>
    <Input type="checkbox" value="v" checked={false} onChange={event => onChange("체크", event.target.checked)} />
    <Input type="radio" name="r" checked onChange={() => onChange("풀린 라디오")} />
  </>;
  const { root } = await hydrate(form, box => {
    const selects = box.querySelectorAll("select");
    selects[0]!.value = selects[1]!.value = "b";
    selects[4]!.options[1]!.selected = true;
    box.querySelector<HTMLInputElement>("[type=checkbox]")!.checked = true;
    box.querySelector<HTMLInputElement>("[type=radio]")!.checked = false;
  });
  expect(onChange.mock.calls).toEqual([["바꿈", "b"], ["여럿", ["a", "b"]], ["체크", true]]);
  await act(async () => root.unmount());
  onChange.mockClear();
  render(form);
  expect(onChange).not.toHaveBeenCalled();
});

it("로그 화면에서 검색과 조회 기간을 함께 먼저 바꿔도 둘 다 남는다", async () => {
  const loadLogs = vi.fn(() => new Promise<never>(() => {}));
  const { box, root } = await hydrate(<OpsLogConsole loadLogs={loadLogs} loadTimeline={() => new Promise<never>(() => {})} links={{} as never} />, box => {
    box.querySelector<HTMLInputElement>("input")!.value = "시청";
    box.querySelector<HTMLSelectElement>("select")!.value = "1440";
  });
  expect([box.querySelector("input")!.value, box.querySelector("select")!.value]).toEqual(["시청", "1440"]);
  await act(async () => root.unmount());
});
