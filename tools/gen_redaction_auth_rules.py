# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""가림 규칙 `redaction.json`의 인증 scheme·공급자 토큰 패턴을 만든다(생성기 정본).

대상 규칙: `auth_scheme`(Bearer·KakaoAK 바로 뒤), `auth_scheme_after_prose`(산문 낱말 뒤),
`auth_scheme_word`(Token), `auth_scheme_basic`(Basic), `provider_token_prefix`(공급자 접두 토큰).
금지어·어미 목록을 접두 트리 정규식으로 펼치므로 JSON을 손으로 고치지 않는다 — 목록을 여기서
고치고 `--write`로 다시 만든 뒤 `node packages/ui/scripts/gen-ops-redaction.mjs`로 UI 상수를
다시 만든다. Python 시험(`test_redaction_auth_rules_are_generated`)이 drift를 잡는다.

판정 규칙의 설명은 `redaction.json`의 `comment`가 정본이다. 정규식은 Python `re`와 JavaScript
`u` flag가 같은 뜻으로 읽는 부분 집합만 쓴다(`\\b`·`\\d`·`\\w`·인라인 flag 금지). 비 ASCII 글자는
`chr()`로 만든다.

    python -B -X utf8 tools/gen_redaction_auth_rules.py --check
    python -B -X utf8 tools/gen_redaction_auth_rules.py --write
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

RULES = (Path(__file__).resolve().parents[1] / "packages" / "py" / "kor-travel-common" / "src"
         / "kortravelcommon" / "ops" / "redaction.json")

BS = chr(92)
TAB = BS + "t"

# 구분 공백: 공백·TAB·NBSP·U+2000~200D(폭 없는 공백 포함)·줄/문단 구분자·좁은 NBSP·수학 공백·전각
# 공백·BOM.
WS = ("[ " + TAB + chr(0xA0) + chr(0x2000) + "-" + chr(0x200D) + chr(0x2028) + chr(0x2029)
      + chr(0x202F) + chr(0x205F) + chr(0x3000) + chr(0xFEFF) + "]")
COLON_CHARS = ":" + chr(0xFF1A) + chr(0xFE55)  # `:`·전각 `：`·작은 `﹕`
COLON = "[" + COLON_CHARS + "]"
V = "[A-Za-z0-9._~+/=-]"
END = BS + ".?(?![A-Za-z0-9._~+/=-])"  # 토큰 끝(문장 마침표 하나는 허용)
QUOTED = "\"[^\"" + BS + "r" + BS + "n]{0,4096}\"|'[^'" + BS + "r" + BS + "n]{0,4096}'"
# 값 앞 여는 기호 — 그대로 남기고 뒤를 판정·가린다.
OPEN = "([" + BS + "[(<`" + chr(0x201C) + chr(0x2018) + chr(0xAB) + "\"'$#@%*]?)"
HANGUL = chr(0xAC00) + "-" + chr(0xD7A3)
WORD = "[A-Za-z" + HANGUL + "][A-Za-z" + HANGUL + "-]{0,31}"
SPACE_TAB = "[ " + TAB + "]"
NOT_REDACTED = "(?!" + BS + "[REDACTED)"
SEP_CHARS = "(?![=" + COLON_CHARS + "])"

COMMON_STOP = (
    "is|are|was|were|be|been|being|not|no|must|should|will|would|can|cannot|could|may|might|"
    "has|have|had|does|did|do|and|or|but|if|then|else|the|a|an|this|that|these|those|it|its|"
    "none|null|nil|empty|unset|absent|present|ok|true|false|undefined|redacted|unknown|"
    "auth|type|format|prefix|header|headers|value|values|string|based|only"
)
#: 전치사 — 값으로 보지 않지만 건너뛰기를 끝낸다(`token for user123`의 `user123`은 식별자다).
PREPOSITIONS = "for|with|without|in|on|of|to|from|by|at|as|via|per|into|onto|over|under|about"
#: `Token`·`Basic` 뒤 산문 금지어(소문자, 전치사 제외). 새 오탐은 여기 더한다.
TOKEN_AUX = COMMON_STOP + (
    "|refresh|required|expired|expires|expiry|expiration|invalid|missing|rotation|bucket|buckets|"
    "limit|limits|limiter|remaining|count|counts|usage|budget|quota|exchange|endpoint|endpoints|"
    "lifetime|lifecycle|request|requests|response|responses|revocation|issuance|issuer|issuers|"
    "validation|verification|introspection|introspect|generation|generator|authentication|"
    "authorization|information|settings|configuration|permission|permissions|provider|"
    "providers|scheme|schemes|management|manager|storage|signature|signing|mismatch|malformed|"
    "unavailable|available|failure|error|errors|denied|timeout|timeouts|interval|schedule|"
    "renewal|payload|payloads|metadata|ownership|transfer|transfers|standard|contract|balance|"
    "holder|holders|cache|reuse|leak|leakage|exposure|fallback|fallbacks|override|overrides|"
    "threshold|thresholds|conflict|conflicts|overflow|underflow|callback|callbacks|handshake|"
    "workflow|workflows|database|keystore|keychain|vault|bootstrap|default|defaults|"
    "optional|mandatory|throughput|precision|overview|summary|details|analysis|admission|"
    "allowlist|denylist|whitelist|blacklist|readonly|writable|writeonly|obsolete|stale|"
    "fresh|unused|inactive|counter|counters|windowing|sliding|redaction|masking|hidden|"
    "duplicate|previous|original|replacement|approval|accounting|exception|exceptions|"
    "warning|warnings|handler|handlers|insecure|sensitive|ratelimit|metering|attempt|attempts|"
    "tokenizer|tokenizers|embedding|embeddings|context|window|input|output|prompt|prompts|"
    "completion|completions|stream|streaming|account|accounts|holdings|supply|network|"
    "address|wallet|platform|service|services|server|client|clients|upstream|downstream|"
    "lookup|status|health|state|store|source|target|length|size|version|"
    "rollover|rollback|cleanup|teardown|startup|shutdown|daemon|worker|workers|scheduler|"
    "pipeline|pipelines|backend|frontend|gateway|proxy|router|registry|migration|migrations|"
    "enabled|disabled|enable|disable|on|off|yes|placeholder|example|sample|dummy|test|demo"
)
TOKEN_STOP = TOKEN_AUX + "|" + PREPOSITIONS
#: `Bearer`·`KakaoAK` 뒤 산문 금지어(소문자 — 규칙이 첫 글자 대문자·전부 대문자도 받는다).
BEARER_AUX = TOKEN_AUX + (
    "|tokens?|realm|jwt|jwts|access|id|opaque|api|http|https|oauth|oauth2|"
    "credentials?|authenticate|challenge|unauthorized|forbidden|invalidtoken|invalid_token|"
    "invalid-token|missing-token|missing_token|expired_token|expired-token|insufficient_scope|"
    "InvalidToken|MissingToken|ExpiredToken|InvalidRequest|InsufficientScope"
)
BEARER_STOP = BEARER_AUX + "|" + PREPOSITIONS
#: 영어 굴절·파생 어미 — 소문자만 또는 대문자만의 낱말이 이것으로 끝나면 산문으로 본다.
SUFFIX = (
    "ed|ing|ings|tion|tions|sion|sions|ity|ities|ly|ment|ments|ness|able|ible|ive|ives|al|als|"
    "ous|ure|ures|ence|ences|ance|ances|ency|ancy|er|ers|or|ors|ic|ics|ism|isms|ist|ists|ize|"
    "izes|ise|ises|ful|less|age|ages|ate|ates|ty|cy|ry|ery|ary|ory|ies|es|ship|hood|ward|wards"
)
#: 5~7자리 수 바로 뒤(붙어서, 뒤에 한글이 더 없을 때)에 오면 개수로 보는 단위: 개 건 회 번 명 자 원
#: 초 분 시간 일.
KOREAN_UNITS = "|".join([
    chr(0xAC1C), chr(0xAC74), chr(0xD68C), chr(0xBC88), chr(0xBA85), chr(0xC790), chr(0xC6D0),
    chr(0xCD08), chr(0xBD84), chr(0xC2DC) + chr(0xAC04), chr(0xC77C),
])


def trie(words: str, *, fold_first: bool = False) -> str:
    """`a|b|…` 낱말 목록 → 접두 트리 정규식(대안 수를 줄여 비용 상수를 낮춘다).

    `fold_first`면 첫 글자만 대소문자 무관(`[aA]…`). `word?` 꼴은 두 낱말로 펼친다."""

    def build(items: list[str], top: bool) -> str:
        groups: dict[str, list[str]] = {}
        ends = False
        for item in items:
            if item:
                groups.setdefault(item[0], []).append(item[1:])
            else:
                ends = True
        alts = [("[" + k + k.upper() + "]" if top and fold_first and k.isalpha() else k)
                + build(rest, False) for k, rest in sorted(groups.items())]
        if not alts:
            return ""
        body = alts[0] if len(alts) == 1 and len(alts[0]) == 1 else "(?:" + "|".join(alts) + ")"
        return body + "?" if ends else body

    items: set[str] = set()
    for word in words.split("|"):
        if word.endswith("?"):
            items.update((word[:-2], word[:-1]))
        else:
            items.add(word)
    return build(sorted(items), True)


def stop(words: str) -> str:
    return "(?!" + trie(words) + END + ")"


def stop_any_case(words: str) -> str:
    """소문자·첫 글자 대문자·전부 대문자 금지어(대소문자를 가리는 규칙에서)."""
    upper = "|".join(w.upper() for w in words.split("|"))
    return "(?!(?:" + trie(words, fold_first=True) + "|" + trie(upper) + ")" + END + ")"


def skip(words: str, low: int, high: int) -> str:
    """값 앞 산문 낱말 `low`~`high`개를 건너뛴다(첫 글자는 대소문자 무관)."""
    return "(?:" + trie(words, fold_first=True) + WS + "{1,16}){" + f"{low},{high}" + "}"


PROSE = ("(?!(?=[a-z]{4,15}" + END + ")[a-z]{2,13}(?:" + SUFFIX + ")" + END + ")"
         + "(?!(?=[A-Z]{4,15}" + END + ")[A-Z]{2,13}(?:" + SUFFIX.upper() + ")" + END + ")")
# 수·버전·날짜·분수·비율·단위 붙은 수·짧은 16진 리터럴·지수는 자격 증명이 아니다. 5~7자리 수는 한국어
# 단위·`%`가 뒤따를 때만 남긴다(`token 482913` 같은 일회용 번호는 가린다).
NUMERIC = (
    "(?!(?:v?[0-9]{1,4}(?:" + BS + ".[0-9]{1,4}){0,3}(?:ms|[smhdkKMGx])?|[0-9]{1,2}[A-Za-z]{1,3}|"
    "0x[0-9A-Fa-f]{1,4}|[0-9]{1,2}e[0-9]{1,2}|[0-9]{4}-[0-9]{2}-[0-9]{2}(?:T[0-9]{2})?|"
    "[0-9]{1,7}/(?:[0-9]{1,4}|[A-Za-z]{1,4}))" + END
    + "|[0-9]{5,7}(?:" + KOREAN_UNITS + ")(?![" + HANGUL + "]))"
)
# 이름·값 쌍(`이름=값`·`이름: 값`).
# 이름이 비밀 조각(`key`·`secret`·`token`·`pass`·`auth`·`cred`·`sig`·`session`·`cookie`·`bearer`·`jwt`·
# `otp`·`pin`·`code`·`hash`·`nonce`·`csrf`·`sid`·`access`·`refresh`·`api` 등)으로 끝나면 명시적 할당이라 값을
# 모두 가린다(금지어·어미 낱말·자리표시자 제외). 그 밖의 이름은 값이 강한 꼴일 때만 가린다(`pair_shapes`) —
# `token pageSize=20`·`token requestId: req_123`은 남는다.
# `=`는 바로 뒤에 값 글자가 붙을 때만 쌍이다 — 자격 증명은 `=` 다음에 값이 붙지 않으므로(base64 패딩
# `…MQ= 확인`·`…ZXQ=,`은 쌍이 아니다) 이름은 아무 식별자다.
# `:`는 뒤에 공백이 있고 이름이 식별자 꼴일 때만 쌍이다 — 자격 증명 바로 뒤 `: Unauthorized`가 흔하다:
# snake·kebab(`kma_v2`·`run_id`), 전부 대문자(`API_KEY`), camel(`pageSize`·`clientId`), Pascal·Header
# (`AccessKey`·`X-Request-Id`, 4마디 이하), 한글 낱말. 각 꼴은 마디 경계가 하나로 정해져(대문자 또는
# `_`·`-`) 되돌아가기가 늘지 않는다. 무작위 값(`AbcDefGhIdXyz`·`riQTNTSom…`)은 이 꼴이 아니다.
#: 비밀 이름 조각. 흔한 낱말과 겹치는 `code`·`api`·`hash`·`sid`는 복합어로만(`auth_code`·`api_key`).
SECRET_PART = ("key|secret|token|pass|passwd|password|passcode|pwd|auth|cred|credential|sig|signature|"
               "session|cookie|bearer|jwt|otp|pin|tok|tkn|nonce|csrf|xsrf|private|priv|access|refresh|"
               "value|val|authcode|auth_code|auth-code|otpcode|otp_code|verificationcode|"
               "verification_code|accesscode|access_code|oauthcode|oauth_code|resetcode|reset_code")
#: 값이 숫자여도 비밀인 이름(일회용 번호·PIN) — 이 이름의 값에는 수 꼴 예외를 쓰지 않는다.
NUMERIC_SECRET_PART = "pin|otp|passcode|otpcode|otp_code|verificationcode|verification_code"
VALUE_START = "(?=[A-Za-z0-9_~+/" + BS + "[-])"  # `[`: 이미 가린 값. `.`은 빼 `…ZXQ=.`(문장 끝)은 값
ID_NAME = "[A-Za-z" + HANGUL + "][A-Za-z0-9_" + HANGUL + "-]{0,31}"
EQ_SEP = SPACE_TAB + "{0,4}=" + VALUE_START
COLON_SEP = SPACE_TAB + "{0,4}" + COLON + WS + "{1,16}"


def secret_ending(parts: str) -> str:
    """비밀 조각으로 끝나는 이름 — 조각은 이름 처음, `_`·`-` 뒤, 또는 camel 경계(대문자 시작)에서만
    시작한다(`monkey`·`barcode`·`spin`은 아니다). 전부 대문자 이름은 `_`·`-` 뒤 또는 처음만."""
    lower = "|".join(parts.split("|"))
    cap = "|".join(w[:1].upper() + w[1:] for w in parts.split("|"))
    upper = "|".join(w.upper() for w in parts.split("|"))
    return ("(?:(?:[A-Za-z0-9]{1,24}[_-]){0,3}(?:" + lower + "|" + upper + ")"
            "|[A-Za-z0-9]{1,24}(?:" + cap + ")"
            # 흔한 낱말과 겹치지 않는 조각은 낱말 안에서도 본다(`dbpassword`·`clientsecret`).
            "|[A-Za-z0-9_-]{0,24}(?:password|passwd|secret|Password|Passwd|Secret|PASSWORD|PASSWD|SECRET))"
            "[sS]?")


SECRET_ENDING = secret_ending(SECRET_PART)
NUMERIC_SECRET_ENDING = secret_ending(NUMERIC_SECRET_PART)
#: 쌍 이름 — 자격 증명 꼴이 아닌 식별자만(값 자체가 이름으로 읽히면 값이 샌다: `Token yUfQ17We=1`·
#: `token XekW9Lct: Unauthorized`). 마디 경계가 하나로 정해지는 꼴만 받는다(되돌아가기가 늘지 않는다):
#: `_`·`-`로 나눈 소문자·대문자(`kma_v2`·`API_KEY`·`x-api-key`), 글자만의 소문자·대문자 낱말, 4자 이하
#: 짧은 이름(`p50`·`v2`), 글자만의 camel·Pascal(마디 3자 이상, 끝 마디 `Id`·`In`·`At` 등 허용 —
#: `pageSize`·`requestId`·`AccessKey`), Header-Case(`X-Request-Id`), 한글 낱말.
NAME_OK = (
    "(?:[a-z][a-z0-9]{0,15}(?:[_-][a-z0-9]{1,15}){1,3}"
    "|[A-Z][A-Z0-9]{0,15}(?:[_-][A-Z0-9]{1,15}){1,3}"
    "|[a-z]{1,24}|[A-Z]{1,6}|[a-z][a-z0-9]{0,3}"
    "|[a-z]{2,12}(?:[A-Z][a-z]{2,12}){0,2}(?:[A-Z][a-z]{2,12}|Id|ID|In|At|By|Ms|Ok)"
    "|[A-Z][a-z]{2,12}(?:[A-Z][a-z]{2,12}){0,2}(?:[A-Z][a-z]{2,12}|Id|ID|In|At|By|Ms|Ok)?"
    "|(?:[A-Z][a-z]{1,15}|[A-Z]{1,8})(?:-(?:(?:[A-Z][a-z]{1,15}){1,3}|[A-Z]{2,8})){1,3}"
    # 약어로 시작하는 이름: 대문자 2자 이상(또는 대문자 하나 뒤 Pascal 마디·숫자)에 Pascal 마디, 그리고
    # 숫자 묶음은 하나만(2자리 이하 — 끝 또는 Pascal 마디 앞: `HTTP2`·`OAuth2`·`S3Bucket`·`IPv4`).
    # 대문자·숫자 섞인 자격 증명(`ABCD1234`·`AB12CD34EF`)은 이 꼴이 아니다.
    "|(?:[A-Z]{2,8}(?![0-9])|[A-Z]{2,4}(?=[0-9])|[A-Z](?=[A-Z][a-z]|[0-9]))"
    "(?:(?:[A-Z][a-z]{2,12}){1,3}(?:[a-z][0-9]{1,2}|[0-9]{1,2}(?:[A-Z][a-z]{2,12}){0,2})?"
    "|[a-z][0-9]{1,2}|[0-9]{1,2}(?:[A-Z][a-z]{2,12}){0,2})"
    "|[A-Z][A-Z0-9]{0,3}"
    "|[" + HANGUL + "][A-Za-z0-9_" + HANGUL + "-]{0,31})"
)
OTHER_PAIR = NAME_OK + "(?:" + EQ_SEP + "|" + COLON_SEP + ")"
#: 비밀 이름 쌍 — `OTHER_PAIR`의 부분 집합(이름이 비밀 조각으로 끝난다).
#: 비밀이 아닌 `*key` 이름(정렬·작업·캐시·분할·멱등 키 등).
NONSECRET_KEY = ("(?!(?:[a-z0-9]{0,24}[_-]?)?(?:sort|job|partition|primary|foreign|cache|idempotency|dedup|"
                 "group|routing|lookup|map|row|object|asset|feature|target|unique|composite|natural|"
                 "surrogate|kma|run|task|queue|bucket|index|shard|config|setting|i18n|translation|"
                 "Sort|Job|Partition|Primary|Foreign|Cache|Idempotency|Dedup|Group|Routing|Lookup|Map|"
                 "Row|Object|Asset|Feature|Target|Unique|Composite|Run|Task|Queue|Bucket|Index|Shard|"
                 "Config|Setting)[_-]?(?:key|Key|KEY)[sS]?(?:" + EQ_SEP + "|" + COLON_SEP + "))")
SECRET_PAIR = ("(?=" + SECRET_ENDING + "(?:" + EQ_SEP + "|" + COLON_SEP + "))" + NONSECRET_KEY
               + OTHER_PAIR)
NUMERIC_SECRET_PAIR = ("(?=" + NUMERIC_SECRET_ENDING + "(?:" + EQ_SEP + "|" + COLON_SEP + "))"
                       + OTHER_PAIR)
#: 이름 꼴이 아닌 `:` 앞 낱말(길이·`/` 무관, 공백·`:`·`=`·따옴표 전까지).
LOOSE_NAME = "[^" + BS + "s:=\"'<>" + BS + "[" + BS + "]" + COLON_CHARS[1:] + "]{1,64}"
#: 비밀 조각을 담은 `:` 앞 낱말(`APIKey`·`client/secret`·`x_token`) — 공백 없는 `:`에서도 이름·값을 함께 가린다.
SECRETISH = ("(?=" + LOOSE_NAME[:-6] + "{0,40}(?:[Kk]ey|KEY|[Ss]ecret|SECRET|[Tt]oken|TOKEN|[Pp]ass|PASS|"
             "[Aa]uth|AUTH|[Cc]red|CRED|[Pp]wd|PWD)" + LOOSE_NAME[:-6] + "{0,8}" + SPACE_TAB + "{0,4}" + COLON
             + ")")
#: 명시적 할당 값이 `:`를 담은 한 덩어리(`user:Pa55word`·`dXNlcjpw:YXNz`)면 상태 낱말 판정 없이 덩어리째
#: 가린다(앞 조각만 보면 뒤가 샌다). 뒤에 `(?:` 갈래를 연다 — 쓰는 쪽이 `)`로 닫는다.
COLON_RUN = ("(?:(?=[^" + BS + "s\"'<>,;" + BS + "[" + BS + "]]{1,4096}[" + COLON_CHARS + "])"
             "(?=[^" + BS + "s\"'<>,;" + BS + "[" + BS + "]]{0,4096}[A-Za-z])"
             "[^" + BS + "s\"'<>,;" + BS + "[" + BS + "]]{1,4096}|")
#: 값이 어떤 쌍의 이름도 아니다(공백 갈래가 `ttl=3600`·`pageSize: 20`을 한 토큰으로 읽지 않는다).
NOT_PAIR = "(?!" + OTHER_PAIR + ")"
#: 명시적 할당(`:` 구분자·비밀 이름 쌍) 값에서 남기는 상태 낱말.
ASSIGN_STOP = ("none|null|nil|empty|unset|absent|present|ok|true|false|undefined|redacted|unknown|"
               "required|missing|invalid|expired|enabled|disabled|on|off|yes|no|placeholder|example|"
               "sample|dummy|test|demo|is|are|not|the|a|an|sent|granted|denied|valid|verified|"
               "hs256|hs384|hs512|rs256|rs384|rs512|es256|es384|ps256|eddsa|sha1|sha256|sha512|md5|"
               "plain|basic|bearer|cookie|header|query|body|done|success|succeeded|pending|running|"
               "active|passed|free|paid")

# 자격 증명 꼴: 16자 이상 / 숫자·`_~+/=` 포함 / 첫 글자 뒤 대문자와 소문자가 섞임 / 8자 이상
# 16진수 / 8자 이상 소문자 낱말(Token만).
L16 = V + "{16}"
DIG = "[A-Za-z.-]{0,4096}[0-9_~+/=]"
MIX = "(?=" + V + "[a-z0-9._~+/=-]{0,4096}[A-Z])[A-Z0-9._~+/=-]{0,4096}[a-z]"
HEX = "[0-9A-Fa-f]{8,4096}" + END
LOW = "[a-z]{8,4096}" + END
#: 소문자 16진수 10자 이상(글자 하나 이상) — 대문자 행정 코드(`11B00000`)와 구분한다.
LHEX = "(?=[0-9a-f]{0,64}[a-f])[0-9a-f]{10,4096}" + END
def plain_value() -> str:
    """`:` 뒤 값이 비밀이 아닌 꼴(상태 낱말·수·어미 낱말·12자 이하 소문자 낱말) — 이름만 가리는 판정용."""
    return ("(?:" + stop_any_case(ASSIGN_STOP)[3:-1] + "|" + NUMERIC[3:-1] + "|[a-z]{2,12}" + END
            + "|(?=[a-z]{4,15}" + END + ")[a-z]{2,13}(?:" + SUFFIX + ")" + END + ")")


#: 다이제스트·추적 이름(값이 16진 식별자) — 공백 없는 덩어리에서 값 꼴로 가리지 않는다(`sha256:06b1…`).
DIGEST_NAME = ("(?:[A-Za-z0-9._/@-]{0,64}[@/])?(?:sha1|sha224|sha256|sha384|sha512|md5|digest|trace|"
               "span|commit|rev|etag)")
#: 글자와 숫자가 섞인 6자 이상 영숫자(`pa55word`·`Hunter22`).
WEAK6 = "(?=[A-Za-z]{0,64}[0-9])(?=[0-9]{0,64}[A-Za-z])[A-Za-z0-9]{6,4096}" + END
#: 무작위 영숫자(10자 이상, 소문자 있음, 글자↔숫자 바뀜 3번 이상, 소문자 4자 연속 없음 — `a1b2c3d4e5f6`).
#: 식별자(`kimhong12`·`n150worker01`·`20261218a`·`a1b2c3d4`)는 아니다.
ALNUM = ("(?=[A-Z0-9]{0,64}[a-z])(?![A-Za-z0-9]{0,64}[a-z]{4})"
         "(?=[A-Za-z]{0,12}[0-9]{1,12}[A-Za-z]{1,12}[0-9])[A-Za-z0-9]{10,4096}" + END)


#: 자리표시자 — 괄호·backtick 안 숫자 없는 한 꼴 낱말(`<token>`·`{API_KEY}`·`<your-token>`)과 `<base64>`,
#: 형식 문자열(`%s`·`{}`), 영숫자 없는 값(`-`·`...`), `N/A`·`TBD`. 숫자가 섞인 괄호 값(`<abc123def456>`)은
#: 값으로 판정한다.
PLACEHOLDER = ("(?![<{" + BS + "[`](?:[a-z][a-z_ -]{0,31}|[A-Z][A-Z_ -]{0,31}|base64(?:url)?)[>}"
               + BS + "]`])"
               + "(?!%[sdvqrfx]" + END + "|" + BS + "{" + BS + "}|[.-]{1,16}(?![A-Za-z0-9._~+/=-])"
               + "|(?:[Nn]/[Aa]|N/A|TBD|tbd|TBA|tba)" + END + ")")
QUOTED_VALUE = "(?![\"']" + BS + "[REDACTED)(?:" + QUOTED + ")"


def shaped(shapes: list[str], stops: str | None) -> str:
    guard = (stop(stops) if stops else "") + PROSE + NUMERIC
    return ("(?:" + QUOTED_VALUE + "|" + PLACEHOLDER + OPEN + guard + "(?=" + "|".join(shapes)
            + ")" + V + "+)")


#: 전치사 뒤 쌍 없는 값은 16자 이상이고 숫자가 있거나 대소문자가 섞여야 자격 증명으로 본다
#: (`token for kma_ultra_srt_fcst` 같은 식별자는 남긴다). 경로(`/v1/…`)와 g~z 글자가 있는 소문자 slug
#: (`kma-ultra-srt-fcst-2024-12-18`)도 남긴다 — 16진 UUID 꼴 API 키는 slug로 보지 않는다.
STRONG = ("(?!/)(?!(?=[a-z0-9-]{0,64}[g-z])[a-z0-9]{1,32}(?:-[a-z0-9]{1,32}){2,8}" + END + ")(?=" + V + "{16})"
          "(?=[A-Za-z._~+/=-]{0,4096}[0-9]|" + MIX + ")")


def after_preposition(aux: str) -> str:
    """전치사(+ 산문 낱말 0~1개) 뒤: `이름:`·`이름=` 쌍, 또는 (낱말 하나 건너) 강한 꼴 값일 때만."""
    return (trie(PREPOSITIONS, fold_first=True) + WS + "{1,16}" + skip(aux, 0, 1)
            + "(?:" + SECRET_PAIR + "|" + OTHER_PAIR + NOT_PAIR + "(?=" + STRONG + "|" + MIX + "|" + LHEX + ")|" + NOT_PAIR + STRONG + "|" + WORD + WS
            + "{1,16}" + NOT_PAIR + STRONG + ")")


#: 전치사 뒤 값의 꼴(8자 이상 소문자 낱말은 산문일 수 있어 뺀다 — 금지어 목록 없이 판정).
PREP_SHAPES = [L16, DIG, MIX, HEX]


def word_rule(keyword: str, shapes: list[str], pair_shapes: list[str], plain_pair: bool) -> str:
    """`Token`·`Basic` 뒤 세 갈래(대소문자를 가리는 규칙 — 키워드는 글자별 문자 집합).

    ① `:` 구분자(앞 공백 0~4): 금지어·영어 어미 낱말·자리표시자가 아닌 값은 모두 가린다.
    ② 공백(+ 산문 낱말 0~3개) 뒤: 비밀 이름의 `이름=값`은 금지어·어미 낱말·자리표시자가 아니면 값을
       모두 가리고, 그 밖의 `이름=값`은 `pair_shapes` 꼴 값만, `이름: 값`(좁은 이름)과 쌍 없는 값은
       자격 증명 꼴(`shapes`)만 가린다.
    ③ ②의 산문 낱말 뒤 전치사(+ 산문 낱말 0~1개): `이름:`·`이름=` 뒤 자격 증명 꼴, 또는 16자
       이상 값만 가린다(`token for user123`은 남는다).
    """
    # 공백 없는 `a:b` 덩어리를 가리는 조건. `Basic` 바로 뒤 덩어리는 평문 `user:password`라 시각·수 꼴이
    # 아니면 늘 가린다(`plain_pair`). `Token` 뒤는 이름이나 값이 자격 증명 꼴일 때만(값은 글자·숫자 섞인
    # 6자 이상 포함 — `db:pa55word`·`svc:Hunter22`, `localhost:12701`은 남는다).
    # `Basic` 뒤 평문 `user:password`의 값은 짧은 소문자 낱말도 비밀일 수 있어 상태 낱말·어미 낱말·한글만 뺀다.
    run_plain = ("(?!" + stop_any_case(ASSIGN_STOP)[3:-1] + "|(?=[a-z]{4,15}" + END + ")[a-z]{2,13}(?:"
                 + SUFFIX + ")" + END + "|[" + HANGUL + "]{1,32}(?![^" + BS + "s,;]))") if plain_pair         else "(?!" + plain_value() + ")"
    if plain_pair:
        run_guard = NUMERIC + "(?=" + LOOSE_NAME + COLON + run_plain + ")"
    else:
        run_guard = ("(?:(?=" + MIX + "|" + ALNUM + "|" + STRONG + ")|(?!" + DIGEST_NAME + COLON + ")(?="
                     + LOOSE_NAME + COLON + "(?![/" + BS + BS + "])(?:" + MIX + "|" + ALNUM + "|" + STRONG
                     + "|" + LHEX + "|" + WEAK6 + ")))")
    return (
        "(" + keyword + ")(?:"
        "(" + WS + "{0,4}" + COLON + WS + "{0,16})" + SEP_CHARS + NOT_REDACTED
        + "(?:" + QUOTED_VALUE + "|" + PLACEHOLDER + OPEN + COLON_RUN + stop(ASSIGN_STOP) + PROSE + V + "+))"
        "|(" + WS + "{1,16}" + skip(TOKEN_AUX, 0, 3) + ")" + SEP_CHARS + NOT_REDACTED + "(?:"
        "(" + after_preposition(TOKEN_AUX) + ")" + SEP_CHARS + NOT_REDACTED
        + shaped(PREP_SHAPES, None)
        # 숫자도 비밀인 이름(`pin`·`otp`)의 쌍: 상태 낱말·자리표시자가 아닌 값은 모두 가린다.
        + "|(" + NUMERIC_SECRET_PAIR + ")" + SEP_CHARS + NOT_REDACTED + "(?:" + QUOTED_VALUE + "|"
        + PLACEHOLDER + OPEN + COLON_RUN + stop_any_case(ASSIGN_STOP) + PROSE + V + "+))"
        # 비밀 이름의 쌍: 명시적 할당이라 상태 낱말·어미 낱말·수 꼴·자리표시자가 아닌 값은 모두 가린다.
        + "|(" + SECRET_PAIR + ")" + SEP_CHARS + NOT_REDACTED + "(?:" + QUOTED_VALUE + "|"
        + PLACEHOLDER + OPEN + COLON_RUN + stop_any_case(ASSIGN_STOP) + PROSE + NUMERIC + V + "+))"
        # 식별자 이름 쌍(`id`·`uid`·`user`·`username`·`login`·`account`·`sid`·`api`·`ref`): 6자 이상 글자·숫자
        # 섞인 값(`user=hunter22`·`sid=abc123def`)과 강한 꼴을 가린다(`user: kim01`은 남는다).
        + "|((?=(?:id|uid|user|username|userid|login|account|sid|ID|UID|USER|SID|Id|User|Sid)"
        "(?:" + EQ_SEP + "|" + COLON_SEP + "))" + OTHER_PAIR + ")" + SEP_CHARS + NOT_REDACTED + NOT_PAIR
        + "(?:" + QUOTED_VALUE + "|" + PLACEHOLDER + OPEN + NUMERIC + "(?=(?=[A-Za-z]{0,64}[0-9])"
        "(?=[0-9]{0,64}[A-Za-z])[A-Za-z0-9]{6,4096}" + END + "|" + STRONG + "|" + MIX + "|" + LHEX + ")"
        + V + "+)"
        # 맨 `code` 쌍: 5~8자리 수(일회용 번호·인가 코드)와 강한 꼴을 가린다(`code=200`은 상태 코드).
        + "|((?=(?:code|Code|CODE)(?:" + EQ_SEP + "|" + COLON_SEP + "))" + OTHER_PAIR + ")" + SEP_CHARS
        + NOT_REDACTED + NOT_PAIR + "(?:" + QUOTED_VALUE + "|" + PLACEHOLDER + OPEN
        + "(?=[0-9]{5,8}" + END + "|" + STRONG + "|" + MIX + "|" + LHEX + "|" + ALNUM + ")" + V + "+)"
        # 그 밖의 쌍: `pair_shapes` 꼴 값만 가린다(`pageSize=20`·`requestId: req_123`은 남는다).
        + "|(" + OTHER_PAIR + ")" + SEP_CHARS + NOT_REDACTED + NOT_PAIR + shaped(pair_shapes, None)
        # 쌍이 아닌 값: 이름 꼴이 아닌 낱말 뒤 `:`, 공백 없는 `a:b` 덩어리, 그 밖의 값(NOT_PAIR는 한 번만 본다).
        + "|" + NOT_PAIR
        # 이름 꼴이 아닌 낱말 뒤 `:`(`APIKey: …`·`AbcDefGhIdXyz: Unauthorized`): 낱말과 값을 함께 가린다
        # — 어느 쪽이 비밀인지 가를 수 없다.
        + "(?:(?!" + NAME_OK + SPACE_TAB + "{0,4}" + COLON + WS + ")" + NUMERIC
        # 비밀 조각 이름(`x_token:abc`·`APIKey: hunter`)은 값을 늘 가린다.
        + SECRETISH + "(?=" + LOOSE_NAME + SPACE_TAB + "{0,4}" + COLON + WS + "{0,16}" + NOT_REDACTED + ")"
        + LOOSE_NAME + "(?:" + SPACE_TAB + "{0,4}" + COLON + WS + "{0,16}" + "(?:" + QUOTED_VALUE + "|[^" + BS
        + "s\"'<>,;]{1,4096}))?"
        # 그 밖의 이름 꼴이 아닌 낱말 뒤 `: `: 값이 비밀 아닌 꼴이면 낱말만 가린다.
        + "|" + NUMERIC + "(?=" + LOOSE_NAME + SPACE_TAB + "{0,4}" + COLON + WS + ")"
        + "(?=" + LOOSE_NAME + SPACE_TAB + "{0,4}" + COLON + WS + "{0,16}" + NOT_REDACTED + ")" + LOOSE_NAME
        + "(?:" + SPACE_TAB + "{0,4}" + COLON + WS + "{0,16}" + "(?!" + plain_value() + ")"
        + "(?:" + QUOTED_VALUE + "|[^" + BS + "s\"'<>,;]{1,4096}))?"
        + "|(?=" + LOOSE_NAME + COLON + NOT_REDACTED + "[^" + BS + "s])" + run_guard + LOOSE_NAME
        + "(?:" + COLON + run_plain + "[^" + BS + "s\"'<>,;]{1,4096})?"
        + "|((?!" + LOOSE_NAME + COLON + "[^" + BS + "s]))" + SEP_CHARS + NOT_REDACTED
        + shaped(shapes, TOKEN_STOP) + ")))"
    )


# 예전 대소문자 무시 규칙이 받던 글자(`ı`·`İ`·`ſ`·Kelvin `K`)를 Bearer 값·KakaoAK 키워드에 받는다.
V_FOLD = "[A-Za-z0-9._~+/=" + chr(0x130) + chr(0x131) + chr(0x17F) + chr(0x212A) + "-]"
K = "[Kk" + chr(0x212A) + "]"
BEARER_KEYWORD = "[Bb][Ee][Aa][Rr][Ee][Rr]|" + K + "[Aa]" + K + "[Aa][Oo][Aa]" + K
CHALLENGE = ("(?!(?:realm|error|error_description|error_uri|scope|charset)" + SPACE_TAB
             + "{0,4}=)")


def bearer_rule() -> str:
    """Bearer·KakaoAK 바로 뒤 첫 토큰은 자격 증명이다(RFC 6750): 금지어·영어 어미 낱말·수·
    자리표시자·WWW-Authenticate 매개변수가 아니면 짧은 값도 가린다(`:` 앞뒤 공백 허용)."""
    return (
        "(" + BEARER_KEYWORD + ")((?:" + WS + "{0,4}" + COLON + WS + "{0,16}|" + WS + "{1,16}))"
        + SEP_CHARS + NOT_REDACTED + "(?:" + QUOTED_VALUE + "|" + PLACEHOLDER + OPEN
        + stop_any_case(BEARER_STOP) + PROSE + CHALLENGE + NUMERIC + V_FOLD + "+)"
    )


def bearer_prose_rule() -> str:
    """Bearer·KakaoAK 뒤 산문 낱말 0~3개를 건너뛴 값(`Bearer token is …`): 자격 증명 꼴만 가린다.

    0개는 `auth_scheme`가 남긴 값만 다시 본다(이 규칙의 판정이 더 좁다). 전치사 뒤
    (`Bearer token for user42`)는 `이름:`·`이름=` 뒤 꼴 또는 16자 이상 값만 가린다."""
    return (
        "((?:" + BEARER_KEYWORD + ")" + WS + "{1,16}" + skip(BEARER_AUX, 0, 3) + CHALLENGE
        + "(?:" + after_preposition(BEARER_AUX) + "|" + SECRET_PAIR + "|" + OTHER_PAIR + NOT_PAIR
        + STRONG + "|" + NOT_PAIR + "))"
        + SEP_CHARS + NOT_REDACTED + shaped(PREP_SHAPES, BEARER_STOP)
    )


#: 잘 알려진 공급자 접두 토큰(앞 낱말과 무관 — `foo_ghp_…`·`a-ghp_…`도). 왼쪽 경계는 영숫자와 `]`
#: (개인정보 표식 바로 뒤에서도 첫 가림과 재가림의 판정이 같다). Slack 꼴은 숫자를 요구한다.
PREFIX = (
    # 고유한 접두(앞에 `_`·`-`가 붙어도 가린다 — `foo_ghp_…`).
    "(?<![A-Za-z0-9" + BS + "]])(?:gh[pousr]_[A-Za-z0-9]{20,4096}|"
    "github_pat_[A-Za-z0-9_]{22,4096}|xox[abposre]-(?=[A-Za-z0-9-]{0,64}[0-9])[A-Za-z0-9-]{10,4096}|"
    "xapp-[0-9]-(?=[A-Za-z0-9-]{0,64}[0-9])[A-Za-z0-9-]{10,4096}|"
    "(?:AKIA|ASIA|AGPA|AIDA|AROA|ANPA)[0-9A-Z]{16}(?![0-9A-Za-z])|"
    "[sr]k_(?:live|test)_[A-Za-z0-9]{10,4096}|whsec_[A-Za-z0-9]{20,4096}|"
    "AIza[0-9A-Za-z_-]{30,4096}|ya29" + BS + ".[A-Za-z0-9_-]{10,4096}|"
    "glpat-[A-Za-z0-9_-]{20,4096}|pypi-[A-Za-z0-9_-]{50,4096}|"
    "sk-(?:proj|ant|svcacct|admin)-(?=[A-Za-z0-9_-]{0,64}[0-9])[A-Za-z0-9_-]{20,4096}|"
    "SG" + BS + ".[A-Za-z0-9_-]{16,64}" + BS + ".[A-Za-z0-9_-]{16,128})"
    # 흔한 접두(`sk-`·`npm_`·`hf_`)는 식별자 일부(`pinvi-sk-region-…`)일 수 있어 `_`·`-` 뒤는 남긴다.
    "|(?<![A-Za-z0-9_" + BS + "]-])(?:sk-(?:proj-|ant-|svcacct-|admin-)?(?=[A-Za-z0-9_-]{0,64}[0-9])"
    "[A-Za-z0-9_-]{20,4096}|npm_[A-Za-z0-9]{36,4096}|hf_[A-Za-z0-9]{30,4096})"
)
PREFIX_REQUIRES = [
    "ghp_", "gho_", "ghu_", "ghs_", "ghr_", "github_pat_", "xox", "xapp-", "AKIA", "ASIA",
    "AGPA", "AIDA", "AROA", "ANPA", "k_live_", "k_test_", "whsec_", "AIza", "ya29.", "glpat-",
    "sk-", "npm_", "pypi-", "hf_", "SG.",
]
WORD_REPLACE = "{1}{2}{3}{4}{5}{6}{7}{8}{9}{10}{11}{12}{13}{14}{15}{16}{17}{18}[REDACTED]"
GENERATED = ("auth_scheme", "auth_scheme_after_prose", "auth_scheme_word", "auth_scheme_basic",
             "provider_token_prefix")


def generated_patterns() -> dict[str, dict[str, Any]]:
    return {
        "auth_scheme": {"name": "auth_scheme", "pattern": bearer_rule(), "flags": "",
                        "replace": "{1}{2}{3}[REDACTED]"},
        "auth_scheme_after_prose": {"name": "auth_scheme_after_prose",
                                    "pattern": bearer_prose_rule(), "flags": "",
                                    "replace": "{1}{2}[REDACTED]"},
        "auth_scheme_word": {"name": "auth_scheme_word",
                             "pattern": word_rule("[Tt][Oo][Kk][Ee][Nn]", [L16, DIG, MIX, HEX, LOW],
                                                  [STRONG, MIX, LHEX, ALNUM], False),
                             "flags": "", "replace": WORD_REPLACE},
        "auth_scheme_basic": {"name": "auth_scheme_basic",
                              "pattern": word_rule("[Bb][Aa][Ss][Ii][Cc](?:[-_ ]?[Aa][Uu][Tt][Hh])?",
                                                   [L16, DIG, MIX, HEX], [L16, DIG, MIX, HEX], True),
                              "flags": "", "replace": WORD_REPLACE},
        "provider_token_prefix": {"name": "provider_token_prefix", "pattern": PREFIX, "flags": "",
                                  "replace": "[REDACTED]", "requires": PREFIX_REQUIRES},
    }


def apply(rules: dict[str, Any]) -> dict[str, Any]:
    """규칙의 생성 대상 패턴을 다시 만든 사본. 순서: Bearer 둘 → Token → Basic → (jwt 뒤) 접두 토큰."""
    made = generated_patterns()
    out: list[dict[str, Any]] = []
    for pattern in rules["value_patterns"]:
        name = pattern["name"]
        if name in ("auth_scheme_after_prose", "auth_scheme_basic", "provider_token_prefix"):
            continue
        if name == "auth_scheme":
            out += [made["auth_scheme"], made["auth_scheme_after_prose"]]
        elif name == "auth_scheme_word":
            out += [made["auth_scheme_word"], made["auth_scheme_basic"]]
        else:
            out.append(pattern)
            if name == "jwt":
                out.append(made["provider_token_prefix"])
    return {**rules, "value_patterns": out}


def render(rules: dict[str, Any]) -> str:
    return json.dumps(rules, ensure_ascii=False, indent=2) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="규칙 파일이 생성 결과와 같은지 검사")
    mode.add_argument("--write", action="store_true", help="규칙 파일을 다시 쓴다")
    args = parser.parse_args(argv)
    current = RULES.read_text("utf-8")
    expected = render(apply(json.loads(current)))
    if args.write:
        RULES.write_bytes(expected.encode("utf-8"))
        return 0
    if current != expected:
        print("redaction.json 인증 규칙이 생성기와 다르다 — --write로 다시 만든다", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
