// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { RequestTimeline } from "@kor-travel/ui/ops";

const at = "2026-12-16T02:30:00Z";
const id = "12e45678-1234-4234-9234-123456789012";
const ref = "call_" + "transport".repeat(10);

export default function TimelineContracts() {
  return (
    <main data-kt-surface="admin" className="p-6">
      <RequestTimeline
        sources={[
          { name: "transport", status: "ok", checked_at: at },
          { name: "weather", status: "stale", checked_at: at, reason: "TIMELINE_TRUNCATED" },
        ]}
        data={{ request_id: id, items: [
          { app: "transport", at, kind: "request", level: "INFO", ref: id,
            summary: "GET /v1/transport/rail/stations/central/timetable" },
          { app: "transport-operations-".repeat(6), at, kind: "call", level: "WARNING", ref,
            summary: "POST /교통/실시간열차출발도착예정시간/환승역별운행상세정보/" + id },
          { app: "weather", at, kind: "log", level: "ERROR", ref: "log_" + id,
            summary: "응답 지연 " + "upstream".repeat(32) },
        ] }}
        refHref={item => item.kind === "call" ? "/calls/" + item.ref : null}
      />
    </main>
  );
}
