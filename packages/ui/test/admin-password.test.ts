// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
import { pbkdf2Sync } from "node:crypto";
import { describe, expect, it, vi } from "vitest";
import { PasswordMisconfiguredError, verifyConfiguredPassword } from "../src/admin-auth.js";
import { hashAdminPassword, verifyAdminPassword } from "../src/admin-password.js";

// 각 앱 발급 형식을 Node의 독립 구현으로 재현한다. 저장소에 인증 문자열은 두지 않는다.
function fixture(app: string, iterations: number) {
  const salt = Buffer.from(Array.from({length: 16}, (_, n) => (37*n + app.length + 250) % 256));
  const digest = pbkdf2Sync(" 시험🔑 " + app + " ", salt, iterations, 32, "sha256");
  return ["pbkdf2_sha256", iterations, salt.toString("base64url"), digest.toString("base64url")].join("$");
}

// salt의 n번째 바이트는 (37*n + 앱 영문명 길이 + 250) % 256이며 총 16바이트다.
const vectors = [
  ["Map", "db8d4661", fixture("Map", 310000)],
  ["Concierge", "c016447", fixture("Concierge", 100000)],
  ["Weather", "5021589", fixture("Weather", 2000000)],
  ["Geo", "b2d3adb", fixture("Geo", 310000)],
] as const;

describe("서버 관리자 비밀번호", () => {
  it.each(vectors)("%s@%s의 발급 형식을 유지한다", async (app, _sha, encoded) => {
    expect(await verifyAdminPassword(" 시험🔑 " + app + " ", encoded)).toBe(true);
  });

  const encoded = vectors[0][2];
  const input = " 시험🔑 Map ";

  it("공백과 마지막 바이트의 차이를 무시하지 않는다", async () => {
    expect(await verifyAdminPassword(input.trim(), encoded)).toBe(false);
    expect(await verifyAdminPassword(input, encoded.slice(0, -1) + "k")).toBe(false);
  });

  it("형식 오류와 반복 횟수 위반은 키 파생 전에 거절한다", async () => {
    const derive = vi.spyOn(crypto.subtle, "deriveBits");
    try {
      for (const raw of [
        "", encoded.replaceAll("$", ":"), encoded + "$", encoded + "\n",
        encoded.replace("sha256", "sha1"), encoded.replace("_SJ", "+SJ"),
        encoded.replace("_SJHbJG22wAlSm-Uud4DKA", ""), encoded.slice(0, -1),
        encoded.slice(0, -1) + "h", encoded + "=",
        ...["99999", "2000001", "4294967296", "1e5", "310000.0", "-310000", " 310000"]
          .map((count) => encoded.replace("310000", count)),
      ]) {
        expect(await verifyAdminPassword(input, raw)).toBe(false);
      }
      for (const limit of [NaN, Infinity, 309999, 4294967296]) {
        expect(await verifyAdminPassword(input, encoded, limit)).toBe(false);
      }
      expect(derive).not.toHaveBeenCalled();
    } finally {
      derive.mockRestore();
    }
  });

  it("Weather의 기본 상한을 넘는 기존 Map 발급본은 상한을 명시해야 한다", async () => {
    const costly = fixture("Map", 2_000_001);
    expect(await verifyAdminPassword(input, costly)).toBe(false);
    expect(await verifyAdminPassword(input, costly, 2_000_001)).toBe(true);
  });

  it.each(["window", "importScripts"])("브라우저에서 검증을 거부한다 (%s)", async (name) => {
    vi.stubGlobal(name, {});
    try {
      expect(await verifyAdminPassword(input, encoded)).toBe(false);
    } finally {
      vi.unstubAllGlobals();
    }
  });
});

describe("설정한 비밀번호", () => {
  it("새 해시를 만들어 그대로 읽고, salt는 매번 다르다", async () => {
    const [first, second] = await Promise.all([hashAdminPassword("시험🔑", 100_000), hashAdminPassword("시험🔑", 100_000)]);
    expect(first).not.toBe(second);
    expect(await verifyAdminPassword("시험🔑", first)).toBe(true);
    await expect(hashAdminPassword("x", 1)).rejects.toThrow();
  });

  it("해시와 원문 설정을 모두 받되 손상된 해시를 원문으로 보지 않는다", async () => {
    const encoded = await hashAdminPassword("secret-value", 100_000);
    expect(await verifyConfiguredPassword("secret-value", encoded)).toBe(true);
    expect(await verifyConfiguredPassword(encoded, encoded)).toBe(false);
    expect(await verifyConfiguredPassword("secret-value", "secret-value")).toBe(true);
    expect(await verifyConfiguredPassword("secret-valuf", "secret-value")).toBe(false);
    expect(await verifyConfiguredPassword("", "secret-value")).toBe(false);
    await expect(verifyConfiguredPassword("", "")).rejects.toThrow(PasswordMisconfiguredError);
  });

  it("해시처럼 보이는데 읽을 수 없으면 설정 오류다", async () => {
    const encoded = await hashAdminPassword("secret-value", 100_000);
    const broken = [
      `"${encoded}"`, `'${encoded}'`, ` ${encoded}`, `${encoded}\n`, encoded.slice(0, -1), "pbkdf2_sha256$broken",
      encoded.replace("sha256", "sha512"), encoded.replace("$100000$", "$1$"), "$2b$12$abc", "$argon2id$v=19$abc",
    ];
    for (const value of broken) await expect(verifyConfiguredPassword(value, value), value.slice(0, 12)).rejects.toThrow(PasswordMisconfiguredError);
    await expect(verifyConfiguredPassword("secret-value", encoded, 99_999)).rejects.toThrow(PasswordMisconfiguredError);
  });

  it("원문의 따옴표, 공백, 기호는 비밀번호의 일부다", async () => {
    for (const value of ['"quoted value"', " spaced ", "$dollar$", "$2 for one", "pbkdf2", "비밀 번호🔑"]) {
      expect(await verifyConfiguredPassword(value, value), value).toBe(true);
      expect(await verifyConfiguredPassword(`${value}.`, value), value).toBe(false);
    }
    expect(await verifyConfiguredPassword("spaced", " spaced ")).toBe(false);
  });
});
