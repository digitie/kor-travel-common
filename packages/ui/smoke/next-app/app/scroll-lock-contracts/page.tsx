// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useSyncExternalStore } from "react";
import { AlertDialog, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogTitle, AlertDialogTrigger } from "@kor-travel/ui/alert-dialog";
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from "@kor-travel/ui/dialog";

// 앱의 전역 규칙은 세 모양이다: html에만, html과 body에, body에만 가로 잘라내기를 건다.
const ROOTS = {
  html: "@layer base{html{overflow-x:clip}}", both: "html{overflow-x:clip}body{overflow-x:clip}", body: "body{overflow-x:clip}",
} as const;

const never = () => () => undefined;

export default function ScrollLockContracts() {
  const root = useSyncExternalStore(never, () => (new URLSearchParams(location.search).get("root") ?? "html") as keyof typeof ROOTS, () => null);
  if (!root) return null;
  return (
    <div className="flex">
      <style>{ROOTS[root] + "body{margin:0}"}</style>
      <nav data-testid="menu" className="sticky top-0 h-dvh w-16 shrink-0 bg-kt-surface-subtle">메뉴</nav>
      <div className="min-w-0 flex-1">
        <header data-testid="bar" className="sticky top-0 z-kt-nav flex flex-wrap gap-2 bg-kt-surface-card p-2">
          <AlertDialog>
            <AlertDialogTrigger asChild><button type="button">확인 창</button></AlertDialogTrigger>
            <AlertDialogContent><AlertDialogTitle>확인</AlertDialogTitle><AlertDialogDescription>보기</AlertDialogDescription><AlertDialogCancel>닫기</AlertDialogCancel></AlertDialogContent>
          </AlertDialog>
          <Dialog>
            <DialogTrigger asChild><button type="button">옆 창</button></DialogTrigger>
            <DialogContent unstyled className="fixed inset-y-0 right-0 z-kt-modal w-64 bg-kt-surface-card p-4"><DialogTitle>옆 창</DialogTitle><DialogDescription>보기</DialogDescription></DialogContent>
          </Dialog>
          <Dialog>
            <DialogTrigger asChild><button type="button">겹친 창</button></DialogTrigger>
            <DialogContent><DialogTitle>아래 창</DialogTitle><DialogDescription>보기</DialogDescription>
              <AlertDialog>
                <AlertDialogTrigger asChild><button type="button">위 창</button></AlertDialogTrigger>
                <AlertDialogContent><AlertDialogTitle>위 창</AlertDialogTitle><AlertDialogDescription>보기</AlertDialogDescription><AlertDialogCancel>닫기</AlertDialogCancel></AlertDialogContent>
              </AlertDialog>
            </DialogContent>
          </Dialog>
        </header>
        <main className="h-[3000px]"><div data-testid="wide" className="h-10 w-[2000px] bg-kt-info-tint">화면보다 넓은 내용</div></main>
      </div>
    </div>
  );
}
