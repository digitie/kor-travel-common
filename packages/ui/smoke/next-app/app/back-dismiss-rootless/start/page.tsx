// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import Link from "next/link";

/** 공통 코드가 없는 화면. 여기서 링크로 옮기면 루트와 훅도 그때 처음 연결된다. */
export default function Page() {
  return <main><h1>시작 페이지</h1><Link href="/back-dismiss-contracts">지도로</Link></main>;
}
