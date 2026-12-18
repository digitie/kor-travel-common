// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 생성 파일 — 직접 고치지 않는다. scripts/gen-ops-redaction.mjs가
// packages/py/kor-travel-common/src/kortravelcommon/ops/redaction.json에서 만든다.

export type OpsRedactionPattern = { name: string; pattern: string; flags: string; replace?: string; requires?: readonly string[]; skip_infra_ipv4?: boolean; pre_url?: boolean; post_text?: boolean };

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
  "comment": "운영 콘솔 가림 규칙 정본(설계 ops-console.md §10). UI ops-redaction.gen.ts는 이 파일에서 생성한다. 앱은 규칙을 더할 수 있으나 뺄 수 없다. 정규식은 Python re와 JavaScript가 같은 뜻으로 읽는 부분 집합만 쓴다(\\b·\\d·\\w·인라인 flag 금지). `requires`가 있는 패턴은 그 문자열 중 하나가 텍스트에 있을 때만 적용한다(대소문자 무시 패턴은 소문자 비교). 반복은 모두 상한을 둔다(ReDoS 방지 — 64 KiB 입력 시험). URL은 따로 처리한다: 구조(scheme://authority)를 유지하고, userinfo는 `url_userinfo_placeholder`@로, 공인 IPv4 host는 `url_host_placeholder`로 바꾼다(괄호 텍스트를 넣지 않는다 — 가린 URL도 파싱된다). 전화번호 패턴은 앞뒤가 16진 글자(0-9·A-F·a-f)가 아닐 때만 맞는다 — UUID·hex 식별자 속 숫자 묶음(`…d068-5354-4051…`)을 가리지 않는다. 한글·밑줄·기호·escape(`\\n`)·16진이 아닌 영문자(`Tel`·`HP`·`x`) 옆은 그대로 가리고, 16진 글자에 붙은 번호(`ab02-…`·`…5678ef`·`%3A010…`·`…ext`)는 식별자로 보고 남긴다. `+82` 꼴은 앞 글자가 숫자일 때만 제외한다. `infra_ipv4_cidrs`(사설·loopback·link-local·CGNAT)는 기반 시설 주소라 개인정보로 보지 않는다. `pre_url` 패턴은 URL을 나누기 전에 전체 텍스트에 먼저 적용한다(값이 URL인 `token=https://…`도 가린다). `relative_url_pattern`은 scheme 없는 경로+query(`/v1/x?key=…`)를 찾아 query 매개변수 가림을 적용한다(값은 공백·따옴표·`<>`·backtick에서만 끝난다 — `)]}`에서 끊으면 꼬리가 샌다). 상대 URL 패턴은 반복 상한의 예외다: 경로 부분은 앞 글자(lookbehind)와 같은 RFC 3986 경로 집합이라 시작점이 토큰 머리뿐이고 값 부분은 `?` 뒤에서 실패하지 않아 둘 다 선형이다 — 상한을 두면 긴 경로·긴 토큰의 꼬리가 샌다. 경로 없는 맨 query(`?key=…`·`a?key=…`)도 같은 매개변수 규칙으로 가리고(매개변수 꼴 `이름=값`이 아니면 그대로 둔다), 첫 `?` 앞에 `/`가 없고 뒤에 경로가 붙은 토큰(`what?/v1/x?key=…`)은 첫 `?` 뒤를 경로+query로 다시 읽는다. 이름 끝말(`*key`) 규칙은 공용에 두지 않는다 — `target_key`·`job_key`·`sortKey`·`Idempotency-Key` 같은 비밀 아닌 식별자를 가리기 때문이다. 필요한 앱은 Python `Redactor(extra_query_suffixes=…)`로 더한다. 인증 scheme 뒤 값: `Bearer`·`KakaoAK`는 산문 낱말(`token`·`auth`·`missing`·`is`·`required`·`must` 등) 말고는 짧은 값도 가린다. 흔한 영어 낱말인 `Token`·`Basic`(대소문자 무관 — 키워드는 글자별 문자 집합으로 쓰고 `requires`를 두지 않는다)은 값이 자격 증명 꼴일 때만 가린다. 판정(값 = 공백 앞 토큰): ① 금지어(산문 낱말 목록, 끝 마침표 하나 허용)면 남긴다. ② 키워드 바로 뒤 `:`(공백 0~16)는 명시적 구분자라 금지어가 아닌 값을 모두 가린다(`Basic: abcd`). ③ 공백 구분이면 7자리 이하 10진수는 개수로 보고 남기고(`token 2개 남음`), 따옴표 값·16자 이상·숫자나 `_~+/=` 포함·첫 글자 뒤 대문자와 소문자가 섞임·8자 이상 16진수(`Token deadbeef`)면 가린다. `Token`만 8자 이상 소문자 낱말(`token abcdefgh`)도 가린다 — `Basic` 자격 증명은 base64라 소문자만 있는 낱말은 산문(`basic information`)으로 본다. 금지어에 없는 8자 이상 영어 낱말이 `token` 뒤에 오면 가려진다(알려진 오탐 — 목록에 더한다). `Token`·`Basic` 왼쪽 경계는 보지 않는다(`access_token abc123`도 가린다).",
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
    "confmkey",
    "sig",
    "licensekey",
    "clientkey",
    "consumerkey",
    "subscriptionkey",
    "masterkey",
    "signingkey",
    "encryptionkey"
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
      "name": "telegram_bot_token",
      "pattern": "((?<![0-9])[0-9]{6,12}(?::|%3[Aa]|%253[Aa])(?=AA)|(?<![A-Za-z0-9])bot[0-9]{6,12}(?::|%3[Aa]|%253[Aa]))[A-Za-z0-9_-]{30,256}(?![A-Za-z0-9_-])",
      "flags": "",
      "replace": "{1}[REDACTED]",
      "requires": [
        "AA",
        "bot"
      ]
    },
    {
      "name": "authorization_header",
      "pattern": "((?:proxy-)?authorization\\\\?[\"']?[ \\t]{0,16}:[ \\t]{0,16})(?:(\\\\?[\"'])(?!\\[REDACTED|(?:missing|required|invalid|expired|none|unset|denied|failed|empty|absent|present|forbidden|unauthorized|not|no|null|true|false|undefined|ok|error|redacted)(?![A-Za-z0-9._~+/=-]))((?:bearer|basic|digest|negotiate|ntlm|kerberos|token|kakaoak|api-?key|sharedkey(?:lite)?|aws4-hmac-sha256|aws|hmac(?:-sha256)?|mac|hoba|mutual|vapid|dpop|gosign|signature|oauth|sso)[ \\t  - 　]{1,16})?(?:(?!(?<!\\\\)\\2[ \\t]{0,16}(?:[,;})\\]\\r\\n]|$))[^\\r\\n])+|(?![ \\t\\\\\"'{\\[]|\\[REDACTED|(?:missing|required|invalid|expired|none|unset|denied|failed|empty|absent|present|forbidden|unauthorized|not|no|null|true|false|undefined|ok|error|redacted)(?![A-Za-z0-9._~+/=-]))((?:bearer|basic|digest|negotiate|ntlm|kerberos|token|kakaoak|api-?key|sharedkey(?:lite)?|aws4-hmac-sha256|aws|hmac(?:-sha256)?|mac|hoba|mutual|vapid|dpop|gosign|signature|oauth|sso)[ \\t  - 　]{1,16})?[^\\r\\n]+)",
      "flags": "i",
      "replace": "{1}{2}{3}{4}[REDACTED]",
      "requires": [
        "authorization"
      ]
    },
    {
      "name": "authorization_assign",
      "pattern": "((?:proxy-)?authorization\\\\?[\"']?[ \\t]{0,16}=[ \\t]{0,16}\\\\?[\"']?)(?!\\[REDACTED|[{\\[]|(?:missing|required|invalid|expired|none|unset|denied|failed|empty|absent|present|forbidden|unauthorized|not|no|null|true|false|undefined|ok|error|redacted)(?![A-Za-z0-9._~+/=-]))((?:bearer|basic|digest|negotiate|ntlm|kerberos|token|kakaoak|api-?key|sharedkey(?:lite)?|aws4-hmac-sha256|aws|hmac(?:-sha256)?|mac|hoba|mutual|vapid|dpop|gosign|signature|oauth|sso)(?:[ \\t  - 　]|%20|\\+){1,16})?[^\\s\"'&,;}\\])\\\\]+",
      "flags": "i",
      "replace": "{1}{2}[REDACTED]",
      "requires": [
        "authorization"
      ]
    },
    {
      "name": "cookie_header",
      "pattern": "((?:set-)?cookie\\\\?[\"']?[ \\t]{0,16}:[ \\t]{0,16})(?:(\\\\?[\"'])(?!\\[REDACTED)(?:(?!(?<!\\\\)\\2[ \\t]{0,16}(?:[,;})\\]\\r\\n]|$))[^\\r\\n])+|(?![ \\t\\\\\"'{\\[]|\\[REDACTED|null(?![A-Za-z0-9]))[^\\r\\n]+)",
      "flags": "i",
      "replace": "{1}{2}[REDACTED]",
      "requires": [
        "cookie"
      ]
    },
    {
      "name": "auth_scheme",
      "pattern": "(Bearer|KakaoAK)(:?[ \\t  - 　]{1,16})(?![=:])(?!(?:tokens?|auth|authentication|authorization|scheme|schemes|header|headers|prefix|type|format|realm|error|missing|required|invalid|expired|none|null|empty|unset|absent|present|value|string|based|only|is|are|was|were|be|been|being|not|no|must|should|will|can|cannot|may|and|or|the|a|an|for|with|without|in|on|of|to|from)\\.?(?![A-Za-z0-9._~+/=-]))(?:\"[^\"\\r\\n]{0,4096}\"|'[^'\\r\\n]{0,4096}'|[A-Za-z0-9._~+/=-]+)",
      "flags": "i",
      "replace": "{1}{2}[REDACTED]",
      "requires": [
        "bearer",
        "kakaoak"
      ]
    },
    {
      "name": "auth_scheme_word",
      "pattern": "([Tt][Oo][Kk][Ee][Nn])(?:(:[ \\t  - 　]{0,16})(?![=:])(?!(?:is|are|was|were|be|been|being|not|no|must|should|will|can|cannot|may|has|have|had|and|or|the|a|an|for|with|without|in|on|of|to|from|by|at|this|that|refresh|refreshed|refreshing|required|expired|expires|expiry|expiration|invalid|missing|rotation|rotated|rotating|bucket|buckets|limit|limits|limiter|exceeded|exhausted|remaining|count|counts|usage|budget|quota|exchange|exchanged|endpoint|endpoints|lifetime|lifecycle|response|request|requests|revocation|revoked|issuance|issued|issuer|validation|validated|verification|verified|introspection|generation|generated|generator|authentication|authorization|information|settings|configuration|permission|permissions|provider|providers|scheme|schemes|management|manager|storage|signature|signing|mismatch|malformed|rejected|accepted|received|returned|unavailable|available|failed|failure|error|errors|auth|type|format|prefix|header|value|string|based|only|none|null|empty|unset|absent|present|denied|ok|true|false|undefined|redacted|timeout|interval|schedule|scheduled|renewal|renewed|payload|metadata|ownership|transfer|transfers|standard|contract|balance|holder|holders|supported|unsupported|disabled|enabled|cache|cached|reuse|reused|leaked|stored|deleted)\\.?(?![A-Za-z0-9._~+/=-]))(?:\"[^\"\\r\\n]{0,4096}\"|'[^'\\r\\n]{0,4096}'|[A-Za-z0-9._~+/=-]+)|([ \\t  - 　]{1,16})(?![=:])(?!(?:is|are|was|were|be|been|being|not|no|must|should|will|can|cannot|may|has|have|had|and|or|the|a|an|for|with|without|in|on|of|to|from|by|at|this|that|refresh|refreshed|refreshing|required|expired|expires|expiry|expiration|invalid|missing|rotation|rotated|rotating|bucket|buckets|limit|limits|limiter|exceeded|exhausted|remaining|count|counts|usage|budget|quota|exchange|exchanged|endpoint|endpoints|lifetime|lifecycle|response|request|requests|revocation|revoked|issuance|issued|issuer|validation|validated|verification|verified|introspection|generation|generated|generator|authentication|authorization|information|settings|configuration|permission|permissions|provider|providers|scheme|schemes|management|manager|storage|signature|signing|mismatch|malformed|rejected|accepted|received|returned|unavailable|available|failed|failure|error|errors|auth|type|format|prefix|header|value|string|based|only|none|null|empty|unset|absent|present|denied|ok|true|false|undefined|redacted|timeout|interval|schedule|scheduled|renewal|renewed|payload|metadata|ownership|transfer|transfers|standard|contract|balance|holder|holders|supported|unsupported|disabled|enabled|cache|cached|reuse|reused|leaked|stored|deleted)\\.?(?![A-Za-z0-9._~+/=-]))(?![0-9]{1,7}\\.?(?![A-Za-z0-9._~+/=-]))(?:\"[^\"\\r\\n]{0,4096}\"|'[^'\\r\\n]{0,4096}'|(?=[A-Za-z0-9._~+/=-]{16}|[A-Za-z.-]{0,4096}[0-9_~+/=]|(?=[A-Za-z0-9._~+/=-][a-z0-9._~+/=-]{0,4096}[A-Z])[A-Z0-9._~+/=-]{0,4096}[a-z]|[0-9A-Fa-f]{8,4096}\\.?(?![A-Za-z0-9._~+/=-])|[a-z]{8,4096}\\.?(?![A-Za-z0-9._~+/=-]))[A-Za-z0-9._~+/=-]+))",
      "flags": "",
      "replace": "{1}{2}{3}[REDACTED]"
    },
    {
      "name": "auth_scheme_basic",
      "pattern": "([Bb][Aa][Ss][Ii][Cc])(?:(:[ \\t  - 　]{0,16})(?![=:])(?!(?:is|are|was|were|be|been|being|not|no|must|should|will|can|cannot|may|has|have|had|and|or|the|a|an|for|with|without|in|on|of|to|from|by|at|this|that|refresh|refreshed|refreshing|required|expired|expires|expiry|expiration|invalid|missing|rotation|rotated|rotating|bucket|buckets|limit|limits|limiter|exceeded|exhausted|remaining|count|counts|usage|budget|quota|exchange|exchanged|endpoint|endpoints|lifetime|lifecycle|response|request|requests|revocation|revoked|issuance|issued|issuer|validation|validated|verification|verified|introspection|generation|generated|generator|authentication|authorization|information|settings|configuration|permission|permissions|provider|providers|scheme|schemes|management|manager|storage|signature|signing|mismatch|malformed|rejected|accepted|received|returned|unavailable|available|failed|failure|error|errors|auth|type|format|prefix|header|value|string|based|only|none|null|empty|unset|absent|present|denied|ok|true|false|undefined|redacted|timeout|interval|schedule|scheduled|renewal|renewed|payload|metadata|ownership|transfer|transfers|standard|contract|balance|holder|holders|supported|unsupported|disabled|enabled|cache|cached|reuse|reused|leaked|stored|deleted)\\.?(?![A-Za-z0-9._~+/=-]))(?:\"[^\"\\r\\n]{0,4096}\"|'[^'\\r\\n]{0,4096}'|[A-Za-z0-9._~+/=-]+)|([ \\t  - 　]{1,16})(?![=:])(?!(?:is|are|was|were|be|been|being|not|no|must|should|will|can|cannot|may|has|have|had|and|or|the|a|an|for|with|without|in|on|of|to|from|by|at|this|that|refresh|refreshed|refreshing|required|expired|expires|expiry|expiration|invalid|missing|rotation|rotated|rotating|bucket|buckets|limit|limits|limiter|exceeded|exhausted|remaining|count|counts|usage|budget|quota|exchange|exchanged|endpoint|endpoints|lifetime|lifecycle|response|request|requests|revocation|revoked|issuance|issued|issuer|validation|validated|verification|verified|introspection|generation|generated|generator|authentication|authorization|information|settings|configuration|permission|permissions|provider|providers|scheme|schemes|management|manager|storage|signature|signing|mismatch|malformed|rejected|accepted|received|returned|unavailable|available|failed|failure|error|errors|auth|type|format|prefix|header|value|string|based|only|none|null|empty|unset|absent|present|denied|ok|true|false|undefined|redacted|timeout|interval|schedule|scheduled|renewal|renewed|payload|metadata|ownership|transfer|transfers|standard|contract|balance|holder|holders|supported|unsupported|disabled|enabled|cache|cached|reuse|reused|leaked|stored|deleted)\\.?(?![A-Za-z0-9._~+/=-]))(?![0-9]{1,7}\\.?(?![A-Za-z0-9._~+/=-]))(?:\"[^\"\\r\\n]{0,4096}\"|'[^'\\r\\n]{0,4096}'|(?=[A-Za-z0-9._~+/=-]{16}|[A-Za-z.-]{0,4096}[0-9_~+/=]|(?=[A-Za-z0-9._~+/=-][a-z0-9._~+/=-]{0,4096}[A-Z])[A-Z0-9._~+/=-]{0,4096}[a-z]|[0-9A-Fa-f]{8,4096}\\.?(?![A-Za-z0-9._~+/=-]))[A-Za-z0-9._~+/=-]+))",
      "flags": "",
      "replace": "{1}{2}{3}[REDACTED]"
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
      "name": "oauth_callback_state",
      "pattern": "((?:(?<![A-Za-z0-9])(?:oauth2?callback|callback|authorize|(?:oauth2?|sso|auth|login)/redirect|oauth2/code|oauth2?/(?:v[0-9]{1,2}/)?auth)(?:\\.[A-Za-z0-9]{1,8})?(?:/[A-Za-z0-9._~%-]{1,64}){0,4}/?[?#]|[?#&](?:amp;)?(?:code|id_token|access_token|error|session_state)=[^\\s\"'<>#?&]{0,4096}[&#])(?:[^\\s\"'<>#?&]{0,256}&){0,32}(?:amp;)?state=)(?!\\[REDACTED)[^&#\\s\"'<>]+",
      "flags": "i",
      "replace": "{1}[REDACTED]",
      "requires": [
        "callback",
        "authorize",
        "redirect",
        "oauth",
        "code=",
        "token=",
        "error=",
        "state="
      ]
    },
    {
      "name": "oauth_state_before_code",
      "pattern": "((?:[?#]|&(?:amp;)?)state=)(?!\\[REDACTED)[^&#?\\s\"'<>]+(?=&(?:[^\\s\"'<>#?&]{0,256}&){0,32}(?:amp;)?(?:code|id_token|access_token|error|session_state)=)",
      "flags": "i",
      "replace": "{1}[REDACTED]",
      "requires": [
        "code=",
        "token=",
        "error=",
        "session_state="
      ]
    },
    {
      "name": "session_id",
      "pattern": "((?<![A-Za-z0-9_.-])[A-Za-z0-9_.-]{0,64}(?:session(?:[_-]?id)?|sessid|\\.sid)\\\\?[\"']?[ \\t]{0,16}[=:][ \\t]{0,16}\\\\?[\"']?)(?!\\[REDACTED|[{\\[]|(?:closed|close|closing|open|opened|opening|expired|expire|expiring|rollback|rolled|commit|committed|active|inactive|idle|invalid|valid|none|null|nil|true|false|missing|required|unset|empty|new|created|started|start|ended|end|terminated|ok|error|errored|failed|failure|unknown|undefined|not|no|yes|begin|began|reset|timeout|lost|disconnected|connected|destroyed|refreshed|renewed|revoked|pending|done|absent|present|ready|busy|stale|dead|alive|in|out|nested|default)(?=(?:[.)\\]]|…)?(?![^;,&?#/\\s\"'<>\\\\])))[^;,&?#/\\s\"'<>\\\\]+",
      "flags": "i",
      "replace": "{1}[REDACTED]",
      "requires": [
        "sess",
        ".sid"
      ]
    },
    {
      "name": "matrix_param",
      "pattern": "([/?&][^/?&#;\\s\"'<>]{0,256};(?:sid|key)=)(?!\\[REDACTED)[^;/?#&,\\s\"'<>]+",
      "flags": "i",
      "replace": "{1}[REDACTED]",
      "requires": [
        ";"
      ]
    },
    {
      "name": "secret_assignment",
      "pattern": "((?:(?:password|passwd|passphrase|pwd|secret|token|api[_-]?key|service[_-]?key|private[_-]?key|auth[_-]?key|cert[_-]?key|access[_-]?key|app[_-]?key|crtfc[_-]?key|confm[_-]?key|subscription[_-]?key|license[_-]?key|client[_-]?key)[A-Za-z0-9_-]{0,40})\\\\?[\"']?[ \\t]*[=:][ \\t]*(?:\\\\\"|\"|\\\\'|')?)(?!\\[REDACTED)(?:(?<=\\\\\")(?:\\\\\\\\\\\\\"|[^\"\\\\\\r\\n])+|(?<=\\\\')(?:\\\\\\\\\\\\'|[^'\\\\\\r\\n])+|(?<=[^\\\\]\")(?:\\\\[^\\r\\n]|[^\"\\\\\\r\\n])+(?=[\"\\r\\n]|$)|(?<=[^\\\\]')(?:\\\\[^\\r\\n]|[^'\\\\\\r\\n])+(?=['\\r\\n]|$)|(?:\"\"|'')(?:\\\\\\\\|\\\\(?![\"'])|[^\\s\"'&,;}\\])\\\\])+|(?:\\\\\\\\|\\\\(?![\"'])|[^\\s\"'&,;}\\])\\\\])+)",
      "flags": "i",
      "replace": "{1}[REDACTED]",
      "requires": [
        "password",
        "passwd",
        "passphrase",
        "pwd",
        "secret",
        "token",
        "key"
      ],
      "pre_url": true
    },
    {
      "name": "bare_key_assignment",
      "pattern": "((?<![^\\s,\\[({:\"'])(?:key|sig)[ \\t]{0,16}=[ \\t]{0,16}(?:\\\\\"|\"|\\\\'|')?)(?!\\[REDACTED)(?:(?<=\\\\\")(?:\\\\\\\\\\\\\"|[^\"\\\\\\r\\n])+|(?<=\\\\')(?:\\\\\\\\\\\\'|[^'\\\\\\r\\n])+|(?<=[^\\\\]\")(?:\\\\[^\\r\\n]|[^\"\\\\\\r\\n])+(?=[\"\\r\\n]|$)|(?<=[^\\\\]')(?:\\\\[^\\r\\n]|[^'\\\\\\r\\n])+(?=['\\r\\n]|$)|(?:\"\"|'')(?:\\\\\\\\|\\\\(?![\"'])|[^\\s\"'&,;}\\])\\\\])+|[A-Za-z0-9_+/=.%~-]{16,4096}(?=[\\s\"'&,;}\\])]|$))",
      "flags": "i",
      "replace": "{1}[REDACTED]",
      "requires": [
        "key",
        "sig"
      ],
      "pre_url": true
    },
    {
      "name": "encoded_query_param",
      "pattern": "((?:%3[Ff]|%26|%3[Bb]|%253[Ff]|%2526|%253[Bb])(?:amp%3[Bb])?(?:[A-Za-z0-9_.~-]{0,40}(?:token|secret|passw(?:or)?d|passphrase|pwd|api[_-]?key|service[_-]?key|private[_-]?key|access[_-]?key|app[_-]?key|auth[_-]?key|cert[_-]?key|crtfc[_-]?key|confm[_-]?key|license[_-]?key|client[_-]?key|consumer[_-]?key|subscription[_-]?key|master[_-]?key|signing[_-]?key|encryption[_-]?key|signature|credential|authorization|session|ticket|cookie|dsn)[A-Za-z0-9_.~-]{0,40}|key|sig|code)(?:%3[Dd]|%253[Dd]))(?!\\[REDACTED)[^&\\s\"'<>#\\\\]+",
      "flags": "i",
      "replace": "{1}[REDACTED]",
      "requires": [
        "%3d",
        "%253d"
      ]
    },
    {
      "name": "query_value_tab_tail",
      "pattern": "((?:[?&;]|\\\\u0026)[^=&\\s\"'<>#?;]{1,64}=\\[REDACTED\\])(?:\\t{1,16}[^\\s\"'<>&#?:]{1,4096}){1,16}(?=&(?:amp;)?[^=&\\s\"'<>#?;]{1,64}=)",
      "flags": "",
      "replace": "{1}",
      "requires": [
        "=[REDACTED]\t"
      ],
      "post_text": true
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
      "pattern": "(?:(?<![0-9])\\+82[ -]?|(?<![0-9A-Fa-f])0)1[016789][ -]?[0-9]{3,4}[ -]?[0-9]{4}(?![0-9A-Fa-f])",
      "flags": ""
    },
    {
      "name": "phone_kr_landline",
      "pattern": "(?<![0-9A-Fa-f])0[2-6][0-9]?[ -][0-9]{3,4}[ -][0-9]{4}(?![0-9A-Fa-f])",
      "flags": ""
    },
    {
      "name": "ipv4",
      "pattern": "(?<![0-9.])(?!(?:[0-9]{1,3}\\.){3}0/[0-9])(?:(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])\\.){3}(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])(?![0-9.])",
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
  "relative_url_pattern": "(?<![A-Za-z0-9._~%!$&'()*+,;=:@/-])[A-Za-z0-9._~%!$&'()*+,;=:@/-]*\\?[^\\s\"'<>`]+"
};
