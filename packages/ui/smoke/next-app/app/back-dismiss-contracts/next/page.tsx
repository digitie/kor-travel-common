// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect } from "react";

/** 날짜 없이 열리면 첫날 주소로 바꾸는 화면. */
function Day() {
  const router = useRouter();
  const day = useSearchParams().get("day");
  useEffect(() => { if (day === "") router.replace("/back-dismiss-contracts/next?day=1"); }, [day, router]);
  return day ? <p>{day}일차</p> : null;
}

export default function Page() {
  return <main><h1>다음 페이지</h1><Suspense><Day /></Suspense><Link href="/back-dismiss-contracts">지도로</Link></main>;
}
