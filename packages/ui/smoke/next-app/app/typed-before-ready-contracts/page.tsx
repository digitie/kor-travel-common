// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useRef, useState, useSyncExternalStore } from "react";
import { Input } from "@kor-travel/ui/input";
import { LoginForm } from "@kor-travel/ui/login-form";
import { Textarea } from "@kor-travel/ui/textarea";
import { useImeSearch } from "@kor-travel/ui/use-ime-search";
import { useTypedBeforeReady } from "@kor-travel/ui/typed-before-ready";

const never = () => () => {};

/** 공용 Input을 쓰지 않는 앱의 검색 칸. */
function Search({ onCommit }: { onCommit: (text: string) => void }) {
  const field = useRef<HTMLInputElement>(null);
  const { inputKey, inputProps } = useImeSearch({ value: "", resetKey: 0, onCommit });
  useTypedBeforeReady(field, inputProps.value, inputProps.onChange);
  return <label>검색 <input key={inputKey} ref={field} {...inputProps} /></label>;
}

/** 스크립트가 늦게 온 화면에 먼저 적은 글자가 남는지 본다. 붙자마자 화면을 한 번 더 그린다. */
export default function Page() {
  const ready = useSyncExternalStore(never, () => true, () => false);
  const [name, setName] = useState("");
  const [memo, setMemo] = useState("");
  const [town, setTown] = useState("종로");
  const [masked, setMasked] = useState("");
  const [found, setFound] = useState("");
  const [login, setLogin] = useState("");
  return <main className="grid gap-4 p-4" data-ready={ready || undefined}>
    <label>이름 <Input value={name} onChange={event => setName(event.target.value)} /></label>
    <label>메모 <Textarea value={memo} onChange={event => setMemo(event.target.value)} /></label>
    <label>동네 <Input value={town} onChange={event => setTown(event.target.value)} /></label>
    <label>열쇠 <Input type="password" value={masked} onChange={event => setMasked(event.target.value)} /></label>
    <label>안내 <Input defaultValue="" /></label>
    <Search onCommit={setFound} />
    <LoginForm onSubmit={({ credentials }) => setLogin(`${credentials.username} ${credentials.password.length}자`)} />
    <output data-testid="state">{JSON.stringify({ name, memo, town, found, masked: masked.length })}</output>
    <output data-testid="login">{login}</output>
  </main>;
}
