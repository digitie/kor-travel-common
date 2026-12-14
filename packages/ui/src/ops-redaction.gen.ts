// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 생성 파일 — 직접 고치지 않는다. scripts/gen-ops-redaction.mjs가
// packages/py/kor-travel-common/src/kortravelcommon/ops/redaction.json에서 만든다.

export type OpsRedactionPattern = { name: string; pattern: string; flags: string; replace?: string; requires?: readonly string[]; skip_infra_ipv4?: boolean; pre_url?: boolean };

export type OpsRedactionRules = {
  schema: string;
  comment?: string;
  replacement: string;
  pii_replacement: string;
  key_substrings: readonly string[];
  key_exact: readonly string[];
  contract_allow_keys: readonly string[];
  query_param_exact: readonly string[];
  query_value_min_opaque_length: number;
  url_host_placeholder: string;
  url_userinfo_placeholder: string;
  infra_ipv4_cidrs: readonly string[];
  url_pattern: string;
  relative_url_pattern: string;
  value_patterns: readonly OpsRedactionPattern[];
  pii_patterns: readonly OpsRedactionPattern[];
};

export const OPS_REDACTION_RULES: OpsRedactionRules = {
  "schema": "kor-travel-common.ops-redaction.v1",
  "comment": "운영 콘솔 가림 규칙 정본(설계 ops-console.md §10). UI ops-redaction.gen.ts는 이 파일에서 생성한다. 앱은 규칙을 더할 수 있으나 뺄 수 없다. 정규식은 Python re와 JavaScript가 같은 뜻으로 읽는 부분 집합만 쓴다(\\b·\\d·\\w·인라인 flag 금지). `requires`가 있는 패턴은 그 문자열 중 하나가 텍스트에 있을 때만 적용한다(대소문자 무시 패턴은 소문자 비교). 반복은 모두 상한을 둔다(ReDoS 방지 — 64 KiB 입력 시험). URL은 따로 처리한다: 구조(scheme://authority)를 유지하고, userinfo는 `url_userinfo_placeholder`@로, 공인 IPv4 host는 `url_host_placeholder`로 바꾼다(괄호 텍스트를 넣지 않는다 — 가린 URL도 파싱된다). `infra_ipv4_cidrs`(사설·loopback·link-local·CGNAT)는 기반 시설 주소라 개인정보로 보지 않는다. `pre_url` 패턴은 URL을 나누기 전에 전체 텍스트에 먼저 적용한다(값이 URL인 `token=https://…`도 가린다). `relative_url_pattern`은 scheme 없는 경로+query(`/v1/x?key=…`)를 찾아 query 매개변수 가림을 적용한다. 상대 URL 패턴은 반복 상한의 예외다: 경로 부분은 앞 글자(lookbehind)와 같은 RFC 3986 경로 집합이라 시작점이 토큰 머리뿐이고 값 부분은 `?` 뒤에서 실패하지 않아 둘 다 선형이다 — 상한을 두면 긴 경로·긴 토큰의 꼬리가 샌다. `?` 앞에 `/`가 없는 일치(`a?b`)는 그대로 둔다.",
  "replacement": "[REDACTED]",
  "pii_replacement": "[REDACTED:pii]",
  "key_substrings": [
    "password",
    "passwd",
    "pwd",
    "secret",
    "token",
    "apikey",
    "servicekey",
    "authorization",
    "cookie",
    "privatekey",
    "dsn",
    "session",
    "ticket",
    "credential",
    "signature",
    "authkey",
    "certkey",
    "accesskey",
    "appkey"
  ],
  "key_exact": [
    "crtfckey",
    "confmkey"
  ],
  "contract_allow_keys": [
    "signature",
    "opensignatures",
    "samesignaturecount30d"
  ],
  "query_param_exact": [
    "key",
    "code",
    "crtfckey",
    "confmkey"
  ],
  "query_value_min_opaque_length": 40,
  "url_pattern": "[A-Za-z][A-Za-z0-9+.-]{0,31}://[^\\s\"'<>]+",
  "value_patterns": [
    {
      "name": "url_userinfo",
      "pattern": "([A-Za-z][A-Za-z0-9+.-]{0,31}://)[^/\\s:@\"'<>]*:[^/\\s\"'<>]*@",
      "flags": "",
      "replace": "{1}[REDACTED]@",
      "requires": [
        "://"
      ]
    },
    {
      "name": "auth_scheme",
      "pattern": "(Bearer|Basic|KakaoAK|Token)[ \\t\\u00a0]+[A-Za-z0-9._~+/=-]+",
      "flags": "i",
      "replace": "{1} [REDACTED]",
      "requires": [
        "bearer",
        "basic",
        "kakaoak",
        "token"
      ]
    },
    {
      "name": "jwt",
      "pattern": "(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{1,8192}\\.[A-Za-z0-9_-]{1,8192}\\.[A-Za-z0-9_-]{1,8192}",
      "flags": "",
      "replace": "[REDACTED]",
      "requires": [
        "eyJ"
      ]
    },
    {
      "name": "telegram_bot_path",
      "pattern": "(/bot)[0-9]+:[A-Za-z0-9_-]+",
      "flags": "",
      "replace": "{1}[REDACTED]",
      "requires": [
        "/bot"
      ]
    },
    {
      "name": "secret_assignment",
      "pattern": "((?:(?:password|passwd|pwd|secret|token|api[_-]?key|service[_-]?key|private[_-]?key|auth[_-]?key|cert[_-]?key|access[_-]?key|app[_-]?key)[A-Za-z0-9_-]{0,40})[\"']?[ \\t]*[=:][ \\t]*)(?!\\[REDACTED)(?:\"[^\"\\r\\n]*\"|'[^'\\r\\n]*'|[^\\s\"'&,;}\\])]+)",
      "flags": "i",
      "replace": "{1}[REDACTED]",
      "requires": [
        "password",
        "passwd",
        "pwd",
        "secret",
        "token",
        "key"
      ],
      "pre_url": true
    }
  ],
  "pii_patterns": [
    {
      "name": "email",
      "pattern": "[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(?:\\.[A-Za-z0-9-]{1,63}){0,8}\\.[A-Za-z]{2,24}",
      "flags": "",
      "requires": [
        "@"
      ]
    },
    {
      "name": "phone_kr_mobile",
      "pattern": "(?<![0-9])(?:\\+82[ -]?|0)1[016789][ -]?[0-9]{3,4}[ -]?[0-9]{4}(?![0-9])",
      "flags": ""
    },
    {
      "name": "phone_kr_landline",
      "pattern": "(?<![0-9])0[2-6][0-9]?[ -][0-9]{3,4}[ -][0-9]{4}(?![0-9])",
      "flags": ""
    },
    {
      "name": "ipv4",
      "pattern": "(?<![0-9.])(?:(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])\\.){3}(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])(?![0-9.])",
      "flags": "",
      "skip_infra_ipv4": true
    }
  ],
  "url_host_placeholder": "redacted.invalid",
  "url_userinfo_placeholder": "redacted",
  "infra_ipv4_cidrs": [
    "0.0.0.0/8",
    "10.0.0.0/8",
    "100.64.0.0/10",
    "127.0.0.0/8",
    "169.254.0.0/16",
    "172.16.0.0/12",
    "192.168.0.0/16"
  ],
  "relative_url_pattern": "(?<![A-Za-z0-9._~%!$&'()*+,;=:@/-])[A-Za-z0-9._~%!$&'()*+,;=:@/-]+\\?[^\\s\"'<>)\\]}`]+"
};
