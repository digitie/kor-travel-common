// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { AdminFirstPasswordPage } from "@kor-travel/ui/settings-accounts";

/** 띄어쓰기 없는 긴 이름도 넘치지 않아야 한다. */
export default function Page() {
  return <AdminFirstPasswordPage brand="GeocoderAdministrationConsoleForOperators" railService="geo" />;
}
