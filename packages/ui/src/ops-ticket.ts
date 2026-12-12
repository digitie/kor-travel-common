// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 운영 WS 1회용 ticket 발급기(설계 §5.2, ADR-022). 세션을 가진 Next BFF route handler가 서버 쪽에서
// 부른다. WebCrypto(`crypto.subtle`)만 쓰므로 Node·Edge 런타임 모두에서 돈다. 형식·바이트는
// Python 검증기(kortravelcommon.ops.ticket)와 같고 공용 벡터로 시험한다.
//   kt1.<b64url(payload)>.<b64url(HMAC-SHA256(key, "kt1." + b64url(payload)))>  (padding 없음)
// 키는 BFF와 API가 공유하는 앱 비밀이다 — 브라우저 번들에 넣지 않는다.

export const OPS_TICKET_PREFIX = "kt1";
export const OPS_TICKET_TTL_SECONDS = 30;
const MAX_TTL_SECONDS = 60;
const MIN_KEY_BYTES = 32;

export type IssueOpsTicketInput = {
  /** 공유 비밀. 문자열이면 UTF-8 바이트로 쓴다. 32바이트 이상. */
  key: string | Uint8Array;
  /** `<app>-ops-live` */
  aud: string;
  /** 앱의 불투명 사용자 id(이메일 금지). */
  sub: string;
  scopes: readonly string[];
  /** 관리자 화면 origin(서버가 WS `Origin`과 비교한다). */
  origin: string;
  /** 발급 시각(초). 기본은 현재 시각. */
  now?: number;
  /** b64url 문자 16자 이상. 기본은 무작위 16바이트 b64url(22자). */
  nonce?: string;
  /** 1~60초, 기본 30. */
  ttlSeconds?: number;
};

function b64url(bytes: Uint8Array): string {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "");
}

function keyBytes(key: string | Uint8Array): Uint8Array<ArrayBuffer> {
  const raw = typeof key === "string" ? new TextEncoder().encode(key) : Uint8Array.from(key);
  if (raw.length < MIN_KEY_BYTES) throw new RangeError(`ticket 키는 ${MIN_KEY_BYTES}바이트 이상이어야 합니다.`);
  return raw;
}

/** ticket을 발급한다. payload 키 순서는 `v,aud,sub,scopes,iat,exp,nonce,origin`(공백 없음)으로 고정이다. */
export async function issueOpsTicket(input: IssueOpsTicketInput): Promise<string> {
  const ttl = input.ttlSeconds ?? OPS_TICKET_TTL_SECONDS;
  if (!Number.isInteger(ttl) || ttl <= 0 || ttl > MAX_TTL_SECONDS) throw new RangeError("ticket TTL은 1~60초다.");
  const now = input.now ?? Date.now() / 1000;
  if (!Number.isFinite(now)) throw new RangeError("발급 시각이 올바르지 않습니다.");
  const iat = Math.trunc(now);
  const rawKey = keyBytes(input.key);
  if (input.nonce !== undefined && !/^[A-Za-z0-9_-]{16,}$/.test(input.nonce)) {
    throw new RangeError("nonce는 b64url 문자 16자 이상이어야 합니다.");
  }
  const payload = {
    v: 1,
    aud: input.aud,
    sub: input.sub,
    scopes: [...input.scopes],
    iat,
    exp: iat + ttl,
    nonce: input.nonce ?? b64url(crypto.getRandomValues(new Uint8Array(16))),
    origin: input.origin,
  };
  const payloadB64 = b64url(new TextEncoder().encode(JSON.stringify(payload)));
  const signingInput = `${OPS_TICKET_PREFIX}.${payloadB64}`;
  const cryptoKey = await crypto.subtle.importKey("raw", rawKey, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const signature = new Uint8Array(await crypto.subtle.sign("HMAC", cryptoKey, new TextEncoder().encode(signingInput)));
  return `${signingInput}.${b64url(signature)}`;
}
