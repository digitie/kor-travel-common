// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { ExternalKeysScreen, type ExternalKey } from "@kor-travel/ui/public-api-keys";

// 모두 지어낸 값이다. 서버 대신 화면의 상태만 바꾼다.
const NOW = Date.parse("2026-12-23T18:00:00+09:00");
const base: ExternalKey = {
  id: "1", label: "일정 앱", key_hint: "aaaa01", status: "active", scopes: ["public:read"], created_at: "2026-11-01T00:00:00+09:00", created_by: "admin",
  expires_at: null, revoked_at: null, revoked_by: null, per_minute: 60, per_day: 10_000, sites: [], last_used_at: "2026-12-23T17:48:00+09:00",
  today_requests: 10_000, today_limited: 214,
};
const initial: ExternalKey[] = [
  base,
  { ...base, id: "2", label: "여행 지도", key_hint: "aaaa02", sites: ["https://map.example", "https://a-very-long-subdomain-name.travel-map.example"], per_minute: 300, per_day: 20_000, today_requests: 12, today_limited: 0 },
  { ...base, id: "3", label: null, key_hint: "aaaa03", status: "revoked" },
];
const usage = Array.from({ length: 30 }, (_, back) => ({
  day: new Date(NOW + 9 * 3_600_000 - back * 86_400_000).toISOString().slice(0, 10), operation: "/v1/places/{place_id}/nearby/recommendations",
  requests: 10_000 - back * 200, limited: back < 2 ? 214 : 0,
}));

export default function Page() {
  return <Suspense><Fixture /></Suspense>;
}

function Fixture() {
  const profile = useSearchParams().get("profile");
  const serverOnly = profile === "map";
  const [keys, setKeys] = useState<ExternalKey[]>(() => profile ? initial.map((item) => ({ ...item, sites: [] as string[] })) : initial);
  const change = (id: string, next: Partial<ExternalKey>) => setKeys((current) => current.map((item) => (item.id === id ? { ...item, ...next } : item)));
  return (
    <main className="mx-auto grid w-full max-w-6xl gap-4 p-4">
      <h1 className="text-lg font-semibold">외부 키</h1>
      <ExternalKeysScreen places={serverOnly ? ["server"] : ["server", "browser"]} keys={keys} now={NOW} loadUsage={async () => usage} onRefresh={() => undefined}
        onIssue={async (input) => {
          if (serverOnly && input.sites.length) throw new Error("서버 전용 화면에서 사이트 전송");
          const item: ExternalKey = { ...base, ...input, id: "9", key_hint: "aaaa09", last_used_at: null, today_requests: 0, today_limited: 0 };
          setKeys((current) => [item, ...current]);
          return { api_key: ["Example", "Only", "aaaa09"].join("-"), item };
        }}
        onChange={async (id, changes) => change(id, changes)}
        onRevoke={async (id) => change(id, { status: "revoked" })} />
    </main>
  );
}
