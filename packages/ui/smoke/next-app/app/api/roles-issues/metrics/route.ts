// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { PROMETHEUS_CONTENT_TYPE } from "@kor-travel/ui/admin-metrics";
import { rolesIssues } from "../state";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

export function GET() {
  return new Response(rolesIssues.render(), { headers: { "content-type": PROMETHEUS_CONTENT_TYPE, "cache-control": "no-store" } });
}
