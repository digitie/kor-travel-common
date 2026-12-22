// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { connection } from "next/server";

/** 이동을 시작한 뒤 화면이 늦게 오는 페이지. */
export default async function Page() {
  await connection();
  await new Promise(resolve => setTimeout(resolve, 600));
  return <h1>느린 페이지</h1>;
}
