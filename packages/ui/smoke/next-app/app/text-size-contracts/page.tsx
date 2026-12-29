// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { Badge } from "@kor-travel/ui/badge";
import { Button } from "@kor-travel/ui/button";
import { AdminInput, Input } from "@kor-travel/ui/input";
import { NativeSelect, NativeSelectOption } from "@kor-travel/ui/native-select";
import { Select, SelectTrigger, SelectValue } from "@kor-travel/ui/select";
import { Tabs, TabsList, TabsTrigger } from "@kor-travel/ui/tabs";

/** 높이를 정해 둔 입력 부품. `data-h`는 보통 글자에서의 높이(px)다. */
export default function TextSizeContracts() {
  return <main className="grid justify-items-start gap-3 p-4">
    <h1>글자 크기</h1>
    {([["default", 32], ["xs", 24], ["sm", 28], ["lg", 36]] as const).map(([size, h]) => <Button key={size} size={size} data-h={h} variant="outline">추가 필터</Button>)}
    <NativeSelect data-h={32} aria-label="선택"><NativeSelectOption>여행 필터 없음</NativeSelectOption></NativeSelect>
    <NativeSelect data-h={28} size="sm" aria-label="작은 선택"><NativeSelectOption>여행 필터 없음</NativeSelectOption></NativeSelect>
    <AdminInput data-h={36} aria-label="관리자 입력" />
    <AdminInput data-h={30} size="sm" aria-label="관리자 작은 입력" />
    {(["text", "search", "date", "datetime-local", "number"] as const).map((type) => <Input key={type} data-h={32} type={type} aria-label={type} placeholder="여행 검색" />)}
    {([["default", 32], ["sm", 28]] as const).map(([size, h]) => <Select key={size} value="a"><SelectTrigger size={size} data-h={h} aria-label={`목록 ${size}`}><SelectValue>여행 필터 없음</SelectValue></SelectTrigger></Select>)}
    <Tabs defaultValue="a"><TabsList data-h={32}><TabsTrigger data-h={25} value="a">지도</TabsTrigger><TabsTrigger data-h={25} value="b">테이블</TabsTrigger></TabsList></Tabs>
    {([["sm", 20], ["md", 24]] as const).map(([size, h]) => <Badge key={size} size={size} data-h={h} variant="success">갱신 완료</Badge>)}
  </main>;
}
