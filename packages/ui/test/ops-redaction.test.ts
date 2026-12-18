// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
// 가림 규칙: Python 참조 구현과 같은 공용 벡터로 동등성을, 생성 상수와 정본 JSON으로 drift를 시험한다.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { OPS_REDACTION_RULES, isSensitiveKey, redactObservation, redactText, redactUrl, redactValue, toJsonValue } from "../src/ops-redaction";
import { readOpsRedactionRules, renderOpsRedaction } from "../scripts/gen-ops-redaction.mjs";

type Vectors = { texts: { input: string; expected: string }[]; values: { input: unknown; expected: unknown }[] };
const vectors = JSON.parse(readFileSync(
  new URL("../../py/kor-travel-common/tests/ops/redaction_vectors.json", import.meta.url), "utf8")) as Vectors;

describe("가림 동등성(공용 벡터)", () => {
  it("벡터가 비어 있지 않다", () => {
    expect(vectors.texts.length).toBeGreaterThan(0);
    expect(vectors.values.length).toBeGreaterThan(0);
  });
  it.each(vectors.texts.map((v, i) => [i, v] as const))("텍스트 %i", (_, vector) => {
    expect(redactText(vector.input)).toBe(vector.expected);
  });
  it.each(vectors.values.map((v, i) => [i, v] as const))("값 %i", (_, vector) => {
    expect(redactValue(vector.input)).toEqual(vector.expected);
  });
});

// Python `test_redaction_is_idempotent`와 같은 조각·같은 xorshift32 순서.
const IDEOGRAPHIC_SPACE = String.fromCharCode(0x3000);
const idempotenceParts = [
  "Token", "token", "tOKEN", "Basic", "basic", "BASIC", "Bearer", "KakaoAK", "Authorization:",
  ":", " ", "  ", "\t", "=", "2개", "남음", "필요", "만료", "is", "required", "refresh",
  "rotation", "deadbeef", "deadbeefcafe", "abcdefgh", "abcd", "YTpi", "dXNlcjpwYXNz",
  "ghp_abcdEFGH1234", "12", "1234567", "123456789", "\"q\"", "'x'", ".", ",", "[REDACTED]",
  "token=", "password:", "https://h.test/?token=a", "a@b.co", "010-1234-5678", "eyJa.b.c",
  "&key=", "?code=", IDEOGRAPHIC_SPACE,
];

function idempotenceCases(count = 3000): string[] {
  let state = 0x2545f491;
  const next = (): number => {
    state = (state ^ (state << 13)) >>> 0;
    state = (state ^ (state >>> 17)) >>> 0;
    state = (state ^ (state << 5)) >>> 0;
    return state;
  };
  const cases: string[] = [];
  for (let n = 0; n < count; n += 1) {
    const parts: string[] = [];
    for (let k = 1 + (next() % 12); k > 0; k -= 1) {
      parts.push(idempotenceParts[next() % idempotenceParts.length] ?? "");
    }
    cases.push(parts.join(""));
  }
  return cases;
}

describe("가림 멱등(다시 가려도 같다)", () => {
  it("공용 벡터 입력·출력과 경계 조각 조합", () => {
    const texts = [...vectors.texts.map((v) => v.input), ...vectors.texts.map((v) => v.expected), ...idempotenceCases()];
    for (const text of texts) {
      const once = redactText(text);
      expect(redactText(once), text).toBe(once);
    }
  });
});

describe("가림 세부 동작", () => {
  it("행에서도 잘못된 ID, 다른 키, 중첩 객체와 직렬화로 바뀐 ID는 예외가 아니다", () => {
    const id = "00000a02-1234-4123-8123-abcdefabcdef";
    const invalid = id.replace("4123", "5123");
    const row = { request_id: invalid, ref: id, detail: [{ request_id: id }], pwd: id, message: "pwd=hidden" };
    expect(redactObservation(row)).toEqual({ ok: true, value: redactValue(row) });
    expect(redactObservation({ ...row, toJSON: () => ({ request_id: id }) }))
      .toEqual({ ok: true, value: redactValue({ request_id: id }) });
    expect(redactObservation({ request_id: "pwd=hidden" })).toEqual({ ok: true, value: { request_id: "pwd=[REDACTED]" } });
  });

  it("키 정규화·계약 허용 키·정확 일치", () => {
    expect(isSensitiveKey("X-Api-Key")).toBe(true);
    expect(isSensitiveKey("open_signatures")).toBe(false);
    expect(isSensitiveKey("signature_hmac")).toBe(true);
    expect(isSensitiveKey("crtfc_key")).toBe(true);
    expect(isSensitiveKey("job_key")).toBe(false);
  });
  it("비밀 키 아래 null은 null로 두고 undefined도 값으로 치환하지 않는다", () => {
    expect(redactValue({ token: null, secret: undefined })).toEqual({ token: null, secret: undefined });
  });
  it("fragment만 있는 URL과 잘못된 % 표기를 Python처럼 다룬다", () => {
    expect(redactUrl("https://x.test/#access_token=abc&y=1")).toBe("https://x.test/#access_token=[REDACTED]&y=1");
    expect(redactUrl("https://x.test/#section")).toBe("https://x.test/#section");
    expect(redactUrl("https://x.test/?%zz=1&api%5Fkey=2")).toBe("https://x.test/?%zz=1&api%5Fkey=[REDACTED]");
  });
  // 기대값은 Python 참조 구현 출력으로 확인했다(\s 문자 집합 차이: \x1c는 공백, \ufeff는 공백 아님).
  it("Python \\s와 같은 공백 집합으로 URL 끝을 정한다", () => {
    expect(redactText("https://x.test/?token=abc\u001cdef more")).toBe("https://x.test/?token=[REDACTED]\u001cdef more");
    expect(redactText("x\ufeffhttps://h.test/?token=1\ufeffz")).toBe("x\ufeffhttps://h.test/?token=[REDACTED]");
  });
  it("일반 객체가 아닌 값은 JSON 출력 모양으로 바꿔 가리고, 바꿀 수 없으면 통째로 가린다", () => {
    class Secretive { token = "t"; constructor(public name: string) {} }
    expect(redactValue(new Secretive("a"))).toEqual({ token: "[REDACTED]", name: "a" });
    expect(redactValue([new Secretive("b")])).toEqual([{ token: "[REDACTED]", name: "b" }]);
    const circular: Record<string, unknown> = {};
    circular.self = circular;
    expect(redactValue({ nested: Object.assign(Object.create({ inherited: 1 }) as object, { loop: circular }) }))
      .toEqual({ nested: "[REDACTED]" });
    expect(toJsonValue(1n)).toEqual({ ok: false });
  });
  it("query 매개변수에는 계약 허용 키를 적용하지 않는다", () => {
    expect(redactUrl("https://h.test/o?signature=abc&x=1")).toBe("https://h.test/o?signature=[REDACTED]&x=1");
    expect(redactValue({ signature: "v1:abc" })).toEqual({ signature: "v1:abc" });
  });
  it("원문을 바꾸지 않는다", () => {
    const input = { password: "p", list: ["Bearer abc"] };
    redactValue(input);
    expect(input).toEqual({ password: "p", list: ["Bearer abc"] });
  });
});

describe("생성 상수 drift", () => {
  it("생성 상수는 정본 JSON과 같다", () => {
    expect(OPS_REDACTION_RULES).toEqual(readOpsRedactionRules());
  });
  it("생성기를 다시 돌리면 커밋된 파일과 바이트 단위로 같다", () => {
    const committed = readFileSync(new URL("../src/ops-redaction.gen.ts", import.meta.url), "utf8");
    expect(renderOpsRedaction(readOpsRedactionRules())).toBe(committed);
  });
});

describe("중첩 query 깊이(Python과 같다)", () => {
  it("상한까지 다시 읽고 넘으면 값을 통째로 가린다", () => {
    expect(redactText("/p?a=" + "x?a=".repeat(3) + "x?key=S").endsWith("key=[REDACTED]")).toBe(true);
    const out = redactText("/p?a=" + "x?a=".repeat(20) + "x?key=S");
    expect(out.includes("key=S")).toBe(false);
    expect(out.endsWith("[REDACTED]")).toBe(true);
  });
});

describe("ReDoS 방지(리뷰 N-1)", () => {
  const inputs = [
    "a".repeat(65536), "1".repeat(65536), "a.".repeat(32768), "https://h.test/" + "a".repeat(65536),
    "secret".repeat(10922), "token_".repeat(10922), "a".repeat(65535) + "@", "a@".repeat(32768),
    "key=".repeat(16384), "bearer ".repeat(9362), "x://" + "a:".repeat(30000), "eyJ".repeat(21845),
    "!/".repeat(32768) + " ?", "+/".repeat(32768) + " ?", "(/".repeat(32768) + "?", "/a?".repeat(21845),
    ":/".repeat(32768) + "?", "a".repeat(65535) + "?", "a?".repeat(32768), "=/".repeat(32768) + "?k=1",
    "?".repeat(65536), "a?/".repeat(21845) + "?k=1", "/callback?" + "&".repeat(65526), "/callback?".repeat(6553),
    ";sid=".repeat(13107), "authorization: ".repeat(4369), "authorization:" + " ".repeat(65522),
    "1234567:".repeat(8192), "123456789:" + "a".repeat(65526), "123456789%3A".repeat(5461),
    "Authorization: " + "a ".repeat(32760), "authorization: '" + "a".repeat(65000),
    "authorization: '" + "x', ".repeat(16000), 'cookie: "' + 'a", '.repeat(16000), "a_session=".repeat(6500),
    "x".repeat(64) + "session=".repeat(8000), "oauth".repeat(13000) + "?state=1", "#".repeat(65536),
    "#&".repeat(32768) + "state=1", "&amp;key=".repeat(7000), "\\u0026key=".repeat(6000), "?a=".repeat(21845),
    "?next=".repeat(10922), "a=1;".repeat(16384), "/x" + ";sid=".repeat(13000), 'password: \\"' + "a".repeat(65000),
    "AA".repeat(32768), "bot".repeat(21845), "?state=a".repeat(8192), "&state=a".repeat(8192) + "&code=1",
    "?code=x&" + "a=1&".repeat(16000) + "state=1", "&code=".repeat(10922), "a=1&code=1 ".repeat(5957),
    "session: ".repeat(7281), "session=closed ".repeat(4369), "/callback/".repeat(6553) + "?state=1",
    "#state=".repeat(9362), "code=1&state=".repeat(5041), "code= " + "`?state=".repeat(9400),
    "code= " + "`?state=x".repeat(8300), "token ".repeat(10922), "Token: ".repeat(9362), "basic: ".repeat(9362),
    "Token " + "a".repeat(65530), "token " + "a.".repeat(32765), "tOkEn " + "deadbeef".repeat(8190),
    "Token " + "a".repeat(4090) + "G".repeat(16), "basic " + "A".repeat(65530), "token 1234567개".repeat(4369),
    "Bearer is ".repeat(6553), ("token " + IDEOGRAPHIC_SPACE).repeat(9362),
  ];
  it.each(inputs.map((text, i) => [i, text] as const))("64 KiB 입력 %i도 빠르게 끝난다", (_i, text) => {
    const started = performance.now();
    redactText(text);
    expect(performance.now() - started).toBeLessThan(500);
  });
});
