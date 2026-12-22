// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { StrictMode, Suspense, useState } from "react";
import { useBackDismiss } from "@kor-travel/ui/back-dismiss";

const names = ["A", "B", "C"];

function Panel({ name, onClose }: { name: string; onClose: () => void }) {
  useBackDismiss({ open: true, onDismiss: onClose });
  return <section aria-label={name}><button type="button" onClick={onClose}>{name} 닫기</button></section>;
}

/** 창을 여닫는 일, 주소를 바꾸는 일, 화면을 옮기는 일을 아무 순서로나 섞을 수 있는 화면. */
function Mixed() {
  const router = useRouter();
  const path = usePathname();
  const search = useSearchParams();
  const [open, setOpen] = useState<string[]>([]);
  const [view, setView] = useState(1);
  const change = (replace: (url: string) => void) => { setView(view + 1); replace(`${path}?v=${view}`); };
  return <main>
    <h1>지도</h1>
    <output>{search.toString()}</output>
    {names.map(name => <button type="button" key={name} onClick={() => setOpen(all => [...all, name])}>{name} 열기</button>)}
    <button type="button" onClick={() => change(url => router.replace(url, { scroll: false }))}>주소 바꾸기</button>
    <button type="button" onClick={() => change(url => window.history.replaceState(null, "", url))}>주소 직접 바꾸기</button>
    <button type="button" onClick={() => router.push(`${path}/next`)}>다음으로</button>
    <button type="button" onClick={() => { setOpen([]); router.push(`${path}/next`); }}>모두 닫고 다음으로</button>
    <Link href={`${path}/next`}>다음 링크</Link>
    <button type="button" onClick={() => router.replace(`${path}?panel=1`, { scroll: false })}>주소로 열기</button>
    {search.get("panel") ? <Panel name="주소 창" onClose={() => router.replace(path, { scroll: false })} /> : null}
    {open.map(name => <Panel key={name} name={name} onClose={() => setOpen(all => all.filter(item => item !== name))} />)}
  </main>;
}

export default function Page() {
  return <StrictMode><Suspense><Mixed /></Suspense></StrictMode>;
}

export function NextPage() {
  return <main><h1>다음</h1><Link href={usePathname().replace("/next", "")}>지도로</Link></main>;
}

/** 서버와 다른 글자를 그려 첫 화면의 hydration을 일부러 실패하게 한다. React가 문서 전체를 브라우저에서 다시 그린다. */
export function Mismatch() {
  return <p>{typeof window === "undefined" ? "서버" : "브라우저"}에서 그림</p>;
}
