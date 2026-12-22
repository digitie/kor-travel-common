// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect } from "react";

/** 날짜 없이 열리면 첫날 주소로 바꾸는 화면. */
function Day() {
  const router = useRouter();
  const path = usePathname();
  const day = useSearchParams().get("day");
  useEffect(() => { if (day === "") router.replace(`${path}?day=1`); }, [day, path, router]);
  return day ? <p>{day}일차</p> : null;
}

export default function Page() {
  const path = usePathname();
  return <main><h1>다음 페이지</h1><Suspense><Day /></Suspense><Link href={path.replace("/next", "")}>지도로</Link></main>;
}
