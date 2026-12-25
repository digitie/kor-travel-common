// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useState } from "react";
import { AdminButton } from "@kor-travel/ui/admin-feedback";
import { Button } from "@kor-travel/ui/button";
import { NativeSelect, NativeSelectOption } from "@kor-travel/ui/native-select";
import { pendingFormProps, pendingProps, useSingleRun } from "@kor-travel/ui/pending";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@kor-travel/ui/select";
import { Switch } from "@kor-travel/ui/switch";

// 누르면 1.5초 걸리는 일. 그동안 어떤 방법으로 눌러도 횟수가 늘지 않아야 한다.
export default function PendingContracts() {
  const [count, setCount] = useState(0);
  const [on, setOn] = useState(false);
  const [run, busy] = useSingleRun(async () => {
    setCount((value) => value + 1);
    await new Promise((resolve) => setTimeout(resolve, 1500));
  });
  const start = () => void run();
  return (
    <main className="grid max-w-80 justify-items-start gap-4 p-4">
      <output data-testid="count" data-busy={busy}>{count}</output>
      <form onSubmit={(event) => { event.preventDefault(); start(); }} {...pendingFormProps(busy)} className="flex gap-2">
        <input aria-label="이름" className="w-24 border" /><Button type="submit" loading={busy}>저장</Button>
      </form>
      <AdminButton loading={busy} onClick={start}>실행</AdminButton>
      <button type="button" onClick={start} {...pendingProps(busy)}>지우기</button>
      <Switch aria-label="켜기" checked={on} loading={busy} onCheckedChange={(next) => { setOn(next); start(); }} />
      <NativeSelect aria-label="간격" value="a" loading={busy} onChange={start}>
        <NativeSelectOption value="a">1시간</NativeSelectOption><NativeSelectOption value="b">2시간</NativeSelectOption>
      </NativeSelect>
      <Select value="a" onValueChange={start}>
        <SelectTrigger aria-label="상태" loading={busy}><SelectValue /></SelectTrigger>
        <SelectContent><SelectItem value="a">전체</SelectItem><SelectItem value="b">실패</SelectItem></SelectContent>
      </Select>
    </main>
  );
}
