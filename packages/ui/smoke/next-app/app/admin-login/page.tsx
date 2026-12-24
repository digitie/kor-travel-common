// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { AdminLoginPage } from "@kor-travel/ui/login-form";

export default function Page() {
  return <AdminLoginPage brand="Geocoder Admin UI" railService="geo" defaultUsername="admin"
    authenticate={async () => ({ ok: false, status: 401 })} />;
}
