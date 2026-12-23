// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)

import { constantTimeEqual } from "./admin-session.js";

// 네 프로젝트의 발급기가 쓰는 패딩 없는 Base64URL만 받는다.
function decode(value: string) {
  const binary = atob(value.replaceAll("-", "+").replaceAll("_", "/"));
  const canonical = btoa(binary).replaceAll("+", "-").replaceAll("/", "_").replaceAll("=", "");
  if (canonical !== value) return null;
  return Uint8Array.from(binary, (char) => char.charCodeAt(0));
}

/**
 * 서버 전용. 신뢰한 설정의 pbkdf2_sha256 해시를 검증한다.
 * 기본 상한은 Weather와 같다. 다른 앱의 기존 고비용 해시는 검토한 상한을 지정한다.
 * 사용자명 비교, 평문 설정의 허용 여부, 세션과 시도 횟수 제한은 앱이 담당한다.
 */
export async function verifyAdminPassword(
  password: string,
  encoded: string,
  maxIterations = 2_000_000,
): Promise<boolean> {
  if (typeof window !== "undefined" || "importScripts" in globalThis) return false;
  if (typeof password !== "string" || typeof encoded !== "string") return false;
  const fields = /^pbkdf2_sha256\$([1-9][0-9]{0,9})\$([\w-]+)\$([\w-]{43})$/.exec(encoded);
  if (!fields || !Number.isSafeInteger(maxIterations) || maxIterations > 0xffff_ffff) return false;
  const iterations = Number(fields[1]);
  if (iterations < 100_000 || iterations > maxIterations) return false;

  try {
    const salt = decode(fields[2]!);
    const digest = decode(fields[3]!);
    if (!salt || !digest) return false;
    const key = await crypto.subtle.importKey(
      "raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveBits"],
    );
    const bits = await crypto.subtle.deriveBits(
      { name: "PBKDF2", salt, iterations, hash: "SHA-256" }, key, 256,
    );
    // 불일치 위치에 관계없이 32바이트를 모두 비교한다.
    const derived = new Uint8Array(bits);
    if (derived.length !== 32 || digest.length !== 32) return false;
    return derived.reduce((diff, byte, i) => diff | (byte ^ digest[i]!), 0) === 0;
  } catch {
    return false;
  }
}

const HASH_PREFIX = "pbkdf2_sha256$";

/**
 * 서버 전용. 설정한 비밀번호와 맞는지 본다. 설정이 해시면 해시로, 아니면 원문으로 비교한다. 손상된 해시를 원문으로
 * 받아들이지 않는다. 빈 설정은 늘 틀리다.
 */
export async function verifyConfiguredPassword(password: string, configured: string, maxIterations?: number): Promise<boolean> {
  if (!password || !configured) return false;
  return configured.startsWith(HASH_PREFIX)
    ? verifyAdminPassword(password, configured, maxIterations)
    : constantTimeEqual(password, configured);
}

function encode(bytes: Uint8Array) {
  return btoa(String.fromCharCode(...bytes)).replaceAll("+", "-").replaceAll("/", "_").replaceAll("=", "");
}

/** 서버 전용. `verifyAdminPassword`가 읽는 해시를 만든다. salt는 부를 때마다 새로 뽑는다. */
export async function hashAdminPassword(password: string, iterations = 600_000): Promise<string> {
  if (!Number.isSafeInteger(iterations) || iterations < 100_000 || iterations > 0xffff_ffff) {
    throw new Error("PBKDF2 반복 횟수가 허용 범위를 벗어났습니다.");
  }
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt, iterations }, key, 256);
  return `${HASH_PREFIX}${iterations}$${encode(salt)}$${encode(new Uint8Array(bits))}`;
}
