// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useState } from "react";
import { providerKeyField, SecretSettingsForm, type ProviderKeyItem } from "@kor-travel/ui/settings";

// 모두 지어낸 값이다. 서버 대신 화면의 상태만 바꾼다.
const initial: ProviderKeyItem[] = [
  { key: "map_tile", label: "지도 타일", env_var: "EXAMPLE_MAP_TILE_API_KEY", source: "db",
    status: { configured: true, hint: "0001" }, updated_at: "2026-12-23T01:02:03Z", updated_by: "admin" },
  { key: "address", label: "주소 검색", env_var: "EXAMPLE_ADDRESS_API_KEY", source: "env", status: { configured: true, hint: "0002" } },
  { key: "collector", label: "수집 전용 자료", env_var: "EXAMPLE_COLLECTOR_SERVICE_KEY", env_visible: false, source: "none", status: { configured: false } },
  { key: "weather", label: "날씨", env_var: "EXAMPLE_WEATHER_API_KEY", source: "none", status: { configured: false } },
  { key: "transit", label: "대중교통", env_var: "EXAMPLE_TRANSIT_API_KEY", source: "db",
    status: { configured: true, hint: "0005", error: "SECRET_DECRYPT_FAILED" }, updated_at: "2026-11-02T05:06:07Z", updated_by: "a.very.long.administrator.name@example.test" },
];

export default function Page() {
  const [items, setItems] = useState(initial);
  const [missing, setMissing] = useState(false);
  const change = (key: string, next: Partial<ProviderKeyItem>) =>
    setItems(current => current.map(item => item.key === key ? { ...item, ...next } : item));
  const clear = async (key: string) => change(key, { source: "none", status: { configured: false }, updated_at: null, updated_by: null });
  const fields = items.map(item => providerKeyField(missing && item.source === "db"
    ? { ...item, status: { ...item.status, error: "SECRET_KEY_MISSING" } } : item));
  return (
    <main className="mx-auto grid w-full max-w-3xl gap-4 p-4">
      <h1 className="text-lg font-semibold">설정</h1>
      <label className="flex min-h-11 items-center gap-2 text-sm">
        <input type="checkbox" checked={missing} onChange={event => setMissing(event.target.checked)} />암호화 키 없음
      </label>
      <SecretSettingsForm title="외부 API 키" description="바꾼 키는 30초 안에 모든 작업에 쓰입니다. 비워 둔 칸은 그대로 둡니다."
        fields={fields} canEdit={!missing}
        readOnlyNotice="암호화 키가 없어 새 값을 저장할 수 없습니다. 저장한 값은 지울 수 있습니다."
        errorMessage={error => error instanceof Error && error.message === "INVALID" ? "날씨: 공백 없는 영문·숫자·기호 8~1024자로 입력하세요" : null}
        onClear={clear}
        onSave={async changed => {
          if (Object.values(changed).some(value => value.length < 8)) throw new Error("INVALID");
          for (const [key, value] of Object.entries(changed)) {
            change(key, { source: "db", status: { configured: true, hint: value.slice(-4) }, updated_at: "2026-12-23T03:04:05Z", updated_by: "admin" });
          }
        }} />
    </main>
  );
}
