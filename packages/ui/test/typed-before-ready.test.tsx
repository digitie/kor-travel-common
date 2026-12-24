// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { Activity, act, createRef, Suspense, use, useState, type ReactNode } from "react";
import { hydrateRoot } from "react-dom/client";
import { renderToString } from "react-dom/server";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeAll, expect, it, vi } from "vitest";
import { Input } from "../src/input";
import { Textarea } from "../src/textarea";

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
