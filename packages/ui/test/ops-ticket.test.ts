// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
// TS 발급기는 Python 발급기와 같은 바이트를 만든다(공용 벡터).
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { issueOpsTicket } from "../src/ops-ticket";

type TicketCase = {
  key: string;
  input: { aud: string; sub: string; scopes: string[]; origin: string; now: number; nonce: string };
  ticket: string;
};
const { cases } = JSON.parse(readFileSync(
  new URL("../../py/kor-travel-common/tests/ops/ticket_vectors.json", import.meta.url), "utf8")) as { cases: TicketCase[] };

describe("운영 WS ticket 발급", () => {
  it("벡터가 비어 있지 않다", () => expect(cases.length).toBeGreaterThan(0));
  it.each(cases.map((c, i) => [i, c] as const))("공용 벡터 %i와 바이트 단위로 같다", async (_, vector) => {
    expect(await issueOpsTicket({ key: vector.key, ...vector.input })).toBe(vector.ticket);
  });
  it("문자열 키와 같은 UTF-8 바이트 키는 같은 ticket을 만든다", async () => {
    const vector = cases[0]!;
    const bytes = new TextEncoder().encode(vector.key);
    expect(await issueOpsTicket({ key: bytes, ...vector.input })).toBe(vector.ticket);
  });
  it("padding 없는 b64url 세 조각이고 기본 TTL은 30초, nonce는 무작위다", async () => {
    const base = { key: "k".repeat(32), aud: "map-ops-live", sub: "u1", scopes: ["ops:read"], origin: "https://a.test", now: 100 };
    const one = await issueOpsTicket(base);
    const two = await issueOpsTicket(base);
    expect(one).toMatch(/^kt1\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/);
    expect(one).not.toBe(two);
    const payload = JSON.parse(Buffer.from(one.split(".")[1]!, "base64url").toString("utf8"));
    expect(Object.keys(payload)).toEqual(["v", "aud", "sub", "scopes", "iat", "exp", "nonce", "origin"]);
    expect(payload.exp - payload.iat).toBe(30);
    expect(payload.nonce).toMatch(/^[A-Za-z0-9_-]{22}$/);
  });
  it("짧은 키·범위 밖 TTL을 거절한다", async () => {
    const base = { aud: "a", sub: "s", scopes: [], origin: "o", now: 1 };
    await expect(issueOpsTicket({ ...base, key: "short" })).rejects.toThrow(RangeError);
    await expect(issueOpsTicket({ ...base, key: "k".repeat(32), ttlSeconds: 0 })).rejects.toThrow(RangeError);
    await expect(issueOpsTicket({ ...base, key: "k".repeat(32), ttlSeconds: 61 })).rejects.toThrow(RangeError);
    await expect(issueOpsTicket({ ...base, key: "k".repeat(32), ttlSeconds: 1.5 })).rejects.toThrow(RangeError);
    await expect(issueOpsTicket({ ...base, key: "k".repeat(32), nonce: "A".repeat(15) })).rejects.toThrow(RangeError);
    await expect(issueOpsTicket({ ...base, key: "k".repeat(32), nonce: `${"A".repeat(15)}+` })).rejects.toThrow(RangeError);
    await expect(issueOpsTicket({ ...base, key: "k".repeat(32), nonce: "A".repeat(16) })).resolves.toMatch(/^kt1\./);
  });
});
