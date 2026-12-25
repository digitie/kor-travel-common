// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useRef, useState, useSyncExternalStore, type ChangeEvent, type ComponentProps } from "react";
import { Checkbox } from "@kor-travel/ui/checkbox";
import { NativeSelect, NativeSelectOption } from "@kor-travel/ui/native-select";
import { Textarea } from "@kor-travel/ui/textarea";
import { useTypedBeforeReady } from "@kor-travel/ui/typed-before-ready";

const never = () => () => {};

/** 앱이 직접 그린 고르는 칸. */
function Box({ label, checked, onChange, ...props }: ComponentProps<"input"> & { label: string; checked: boolean; onChange: (event: ChangeEvent<HTMLInputElement>) => void }) {
  const field = useRef<HTMLInputElement>(null);
  useTypedBeforeReady(field, checked, onChange);
  return <label><input {...props} ref={field} checked={checked} onChange={onChange} /> {label}</label>;
}
function Sort({ value, onChange }: { value: string; onChange: (event: ChangeEvent<HTMLSelectElement>) => void }) {
  const field = useRef<HTMLSelectElement>(null);
  useTypedBeforeReady(field, value, onChange);
  return <label>정렬 <select ref={field} value={value} onChange={onChange}><option value="">가까운 순</option><option value="name">이름 순</option></select></label>;
}

/** 준비되기 전에 바꾼 값이 남는지 본다. 값을 한 상태에 모아 두어 여러 칸을 바꿔도 서로 지우지 않는지도 본다. */
export default function Page() {
  const ready = useSyncExternalStore(never, () => true, () => false);
  const [form, setForm] = useState({ memo: "처음 설명", region: "seoul", sort: "", alert: false, open: true, ride: "train", calls: 0 });
  const [shared, setShared] = useState(false);
  const put = (change: Partial<typeof form>) => setForm(form => ({ ...form, ...change, calls: form.calls + 1 }));
  return <main className="grid gap-4 p-4" data-ready={ready || undefined}>
    <label>설명 <Textarea value={form.memo} onChange={event => put({ memo: event.target.value })} /></label>
    <label>처음 글 <Textarea defaultValue="처음 글" /></label>
    <label>지역 <NativeSelect value={form.region} onChange={event => put({ region: event.target.value })}><NativeSelectOption value="seoul">서울</NativeSelectOption><NativeSelectOption value="busan">부산</NativeSelectOption></NativeSelect></label>
    <Sort value={form.sort} onChange={event => put({ sort: event.target.value })} />
    <Box label="알림" type="checkbox" checked={form.alert} onChange={event => put({ alert: event.target.checked })} />
    <Box label="공개" type="checkbox" checked={form.open} onChange={event => put({ open: event.target.checked })} />
    {[["train", "기차"], ["bus", "버스"]].map(([key, name]) => <Box key={key} label={name!} type="radio" name="ride" value={key} checked={form.ride === key} onChange={() => put({ ride: key! })} />)}
    <label><Checkbox checked={shared} onCheckedChange={next => setShared(next === true)} /> 공용</label>
    <output data-testid="state">{JSON.stringify(form)}</output>
  </main>;
}
