# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""DB가 필요 없는 운영 프리미티브 단위 시험: 가림·ticket·cursor·서명·동작·계약 모델."""

from __future__ import annotations

import importlib.util
import json
import time
from datetime import UTC, datetime
from pathlib import Path

import pytest

from kortravelcommon.ops import actions, signature
from kortravelcommon.ops.cursor import CursorCodec, CursorTampered, query_fingerprint
from kortravelcommon.ops.redaction import Redactor, load_rules, redact_text, redact_value
from kortravelcommon.ops.ticket import (
    TicketExpired,
    TicketInvalid,
    issue_ticket,
    nonce_digest,
    verify_ticket,
)

HERE = Path(__file__).parent
UI_SCHEMA = HERE.parents[4] / "packages" / "ui" / "src" / "ops-contract.schema.json"


# 가림 ---------------------------------------------------------------------------
def test_redaction_shared_vectors() -> None:
    vectors = json.loads((HERE / "redaction_vectors.json").read_text("utf-8"))
    for case in vectors["texts"]:
        assert redact_text(case["input"]) == case["expected"], case["input"]
    for case in vectors["values"]:
        assert redact_value(case["input"]) == case["expected"]


class _Rng:
    """결정적 xorshift32 — UI 시험(`ops-redaction.test.ts`)이 같은 seed·같은 순서를 쓴다."""

    def __init__(self, seed: int) -> None:
        self.state = seed

    def next(self) -> int:
        mask = 0xFFFFFFFF
        self.state ^= (self.state << 13) & mask
        self.state ^= self.state >> 17
        self.state ^= (self.state << 5) & mask
        return self.state

    def pick(self, items: list[str]) -> str:
        return items[self.next() % len(items)]


#: 멱등·ReDoS 퍼즈 조각 — 경계 사례(인증 scheme·구분자·짧은 값·한국어 산문·이미 가린 표식).
_FUZZ_PARTS = [
    "Token", "token", "tOKEN", "Basic", "basic", "BASIC", "Bearer", "KakaoAK", "Authorization:",
    ":", " ", "  ", "\t", "=", "2개", "남음", "필요", "만료", "is", "required", "refresh",
    "rotation", "deadbeef", "deadbeefcafe", "abcdefgh", "abcd", "YTpi", "dXNlcjpwYXNz",
    "ghp_abcdEFGH1234", "12", "1234567", "123456789", "\"q\"", "'x'", ".", ",", "[REDACTED]",
    "token=", "password:", "https://h.test/?token=a", "a@b.co", "010-1234-5678", "eyJa.b.c",
    "&key=", "?code=", "\N{IDEOGRAPHIC SPACE}", "\N{FULLWIDTH COLON}", "value", "for", "svc:",
    "auth", "(", "\N{LEFT DOUBLE QUOTATION MARK}", "v2", "1000/min", "retrieved", "realm=",
]
#: 자격 증명 꼴 값을 만드는 글자 집합.
_HEX = "0123456789abcdef"
_B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
_KEYWORDS = ["Token", "token", "TOKEN", "tOkEn", "Basic", "basic", "BASIC", "Bearer", "bearer",
             "KakaoAK", "Basic auth"]
_SEPARATORS = [" ", ": ", ":", "\t", " : ", "\N{NO-BREAK SPACE}", "\N{IDEOGRAPHIC SPACE}",
               "\N{FULLWIDTH COLON}", "  "]
_LEADS = ["", "is ", "value ", "token is ", "for api_key: ", "key="]
_TAILS = ["", " 실패", ".", ",", " 만료", " failed", "\n다음 줄"]
#: 산문 — 인증 키워드 뒤 공백 다음에 와도 남아야 하는 낱말·수.
_PROSE = ["is", "required", "expired", "invalid", "refresh", "bucket", "rotation", "missing",
          "retrieved", "expiring", "validation", "2개", "12", "1.5", "v2", "1000/min", "85%",
          "필요", "만료", "남음", "갱신", "실패", "2026-12-18", "30ms", "endpoint", "exchange"]


def _credential(rng: _Rng) -> str:
    """자격 증명 꼴 값 하나(16진 8~40·base64 12~40·10진 8~12·대소문자 섞인 영문 8~24)."""
    kind = rng.next() % 4
    if kind == 0:
        return "".join(_HEX[rng.next() % 16] for _ in range(8 + rng.next() % 33))
    if kind == 1:
        body = "".join(_B64[rng.next() % 64] for _ in range(11 + rng.next() % 30))
        return body + "7"
    if kind == 2:
        head = str(1 + rng.next() % 9)
        return head + "".join(str(rng.next() % 10) for _ in range(7 + rng.next() % 5))
    letters = "".join(chr(97 + rng.next() % 26) for _ in range(7 + rng.next() % 17))
    return letters[0] + "Q" + letters[1:]


def _fuzz_cases(seed: int, count: int) -> list[str]:
    rng, cases = _Rng(seed), []
    for _ in range(count):
        cases.append("".join(rng.pick(_FUZZ_PARTS) for _ in range(1 + rng.next() % 12)))
    return cases


def test_redaction_is_idempotent() -> None:
    """가린 결과를 다시 가려도 같다(공용 벡터 입력·출력과 경계 조각 조합).

    ShortText 재검증 안정성의 바탕이다."""
    vectors = json.loads((HERE / "redaction_vectors.json").read_text("utf-8"))
    texts = [c["input"] for c in vectors["texts"]] + [c["expected"] for c in vectors["texts"]]
    for text in texts + _fuzz_cases(0x2545F491, 4000):
        once = redact_text(text)
        assert redact_text(once) == once, (text, once)


def test_redaction_masks_generated_credentials() -> None:
    """키워드 × 구분자 × 앞 산문 × 자격 증명 꼴 × 뒤 문맥 조합에서 값이 남지 않는다(성질 시험)."""
    rng = _Rng(0x1B873593)
    for _ in range(3000):
        secret = _credential(rng)
        keyword, separator = rng.pick(_KEYWORDS), rng.pick(_SEPARATORS)
        lead, tail = rng.pick(_LEADS), rng.pick(_TAILS)
        if lead and separator.strip():
            separator = " "  # 앞 산문은 공백 갈래에서만 건너뛴다
        text = keyword + separator + lead + secret + tail
        out = redact_text(text)
        assert secret not in out, (text, out)
        assert redact_text(out) == out, (text, out)


def test_redaction_keeps_generated_prose() -> None:
    """인증 키워드 뒤 공백 + 산문 낱말·수 1~3개는 그대로다(오탐 성질 시험)."""
    rng = _Rng(0x85EBCA6B)
    for _ in range(3000):
        words = [rng.pick(_PROSE) for _ in range(1 + rng.next() % 3)]
        keyword = rng.pick(_KEYWORDS)
        text = keyword + " " + " ".join(words) + rng.pick(["", ".", " 확인", ", 재시도"])
        assert redact_text(text) == text, text


def test_redaction_masks_runtime_assembled_provider_tokens() -> None:
    """비밀 검사기·push protection이 잡는 꼴(AWS·GitHub 36자·Stripe)은 실행 때 조립한다."""
    aws = "AKI" + "A" + "IOSFODNN7" + "EXAMPLE"
    github = "gh" + "p_" + "a1B2" * 9
    pat = "github" + "_pat_" + "11ABCDEFG0" + "a1b2C3d4E5" * 5
    stripe = "sk" + "_live_" + "a1" * 12
    for secret in (aws, github, pat, stripe):
        for text in (secret, f"key {secret} 사용", f"token is {secret}", f"x={secret}&y=1"):
            out = redact_text(text)
            assert secret not in out and "[REDACTED]" in out, (text, out)


def test_redaction_fuzz_inputs_stay_linear() -> None:
    """퍼즈 조각을 64 KiB까지 반복한 입력도 빠르게 끝난다(ReDoS 퍼즈)."""
    rng = _Rng(0xC2B2AE35)
    for _ in range(24):
        chunk = "".join(rng.pick(_FUZZ_PARTS) for _ in range(1 + rng.next() % 6))
        chunk += rng.pick(["", " ", _credential(rng), rng.pick(_PROSE) + " "])
        text = (chunk * (65536 // len(chunk) + 1))[:65536]
        started = time.perf_counter()
        redact_text(text)
        assert time.perf_counter() - started < 0.5, chunk


def test_redaction_auth_rules_are_generated() -> None:
    """인증 scheme·공급자 토큰 패턴은 `tools/gen_redaction_auth_rules.py`가 만든다.

    JSON을 손으로 고치면 생성 결과와 갈라져 실패한다."""
    tool = HERE.parents[4] / "tools" / "gen_redaction_auth_rules.py"
    if not tool.exists():
        pytest.skip("저장소 checkout 밖(배포 패키지)에서는 생성기가 없다")
    spec = importlib.util.spec_from_file_location("gen_redaction_auth_rules", tool)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    current = module.RULES.read_text("utf-8")
    assert module.render(module.apply(json.loads(current))) == current


def test_redaction_rules_are_js_compatible_subset() -> None:
    rules = load_rules()
    patterns = [rules["url_pattern"], rules["relative_url_pattern"]] + [
        p["pattern"] for p in rules["value_patterns"] + rules["pii_patterns"]
    ]
    for pattern in patterns:  # Python·JS가 다르게 읽는 구문을 금지한다
        for banned in ("\\b", "\\d", "\\w", "\\S", "(?i", "(?P<"):
            assert banned not in pattern, (banned, pattern)
    assert set(rules["contract_allow_keys"]).isdisjoint(rules["key_exact"])


@pytest.mark.parametrize(
    "text",
    ["a" * 65536, "1" * 65536, "a." * 32768, "https://h.test/" + "a" * 65536,
     "secret" * 10922, "token_" * 10922, "a" * 65535 + "@", "a@" * 32768, "key=" * 16384,
     "bearer " * 9362, "x://" + "a:" * 30000, "eyJ" * 21845,
     "!/" * 32768 + " ?", "+/" * 32768 + " ?", "(/" * 32768 + "?", "/a?" * 21845,
     ":/" * 32768 + "?", "a" * 65535 + "?", "a?" * 32768, "=/" * 32768 + "?k=1",
     "?" * 65536, "a?/" * 21845 + "?k=1", "/callback?" + "&" * 65526, "/callback?" * 6553,
     ";sid=" * 13107, "authorization: " * 4369, "authorization:" + " " * 65522,
     "1234567:" * 8192, "123456789:" + "a" * 65526, "123456789%3A" * 5461,
     "Authorization: " + "a " * 32760, "authorization: '" + "a" * 65000,
     "authorization: '" + "x', " * 16000, 'cookie: "' + 'a", ' * 16000, "a_session=" * 6500,
     "x" * 64 + "session=" * 8000, "oauth" * 13000 + "?state=1", "#" * 65536,
     "#&" * 32768 + "state=1", "&amp;key=" * 7000, "\\u0026key=" * 6000, "?a=" * 21845,
     "?next=" * 10922, "a=1;" * 16384, "/x" + ";sid=" * 13000, 'password: \\"' + "a" * 65000,
     "AA" * 32768, "bot" * 21845, "?state=a" * 8192, "&state=a" * 8192 + "&code=1",
     "?code=x&" + "a=1&" * 16000 + "state=1", "&code=" * 10922, "a=1&code=1 " * 5957,
     "session: " * 7281, "session=closed " * 4369, "/callback/" * 6553 + "?state=1",
     "#state=" * 9362, "code=1&state=" * 5041, "code= " + "`?state=" * 9400,
     "code= " + "`?state=x" * 8300, "token " * 10922, "Token: " * 9362, "basic: " * 9362,
     "Token " + "a" * 65530, "token " + "a." * 32765, "tOkEn " + "deadbeef" * 8190,
     "Token " + "a" * 4090 + "G" * 16, "basic " + "A" * 65530, "token 1234567개" * 4369,
     "Bearer is " * 6553, "token \N{IDEOGRAPHIC SPACE}" * 9362, "a'" * 32767 + "?",
     "Bearer is is " * 5041, "token is is " * 5461, "Basic auth value " * 3855,
     "token for svc: " * 4369, "ghp_" * 16384, "sk-" * 21845, "AKIA" * 16384, "xox" * 21845,
     "Bearer key=" * 5957, "token key=" * 6553, "Bearer " + "a" * 4090 + "es" * 30000,
     "token " + "abcdefgh" * 8000 + "ed", "token " + "9" * 65530, "token 12345 " * 5461,
     "Bearer \N{FULLWIDTH COLON}" * 8192, "token " + "a-" * 32765,
     "token AAAAAAAAbbb111: " * 3449, "token ABCDEFGH1ABCDEFGH1ABCDEFGH= " * 2048,
     "Bearer token for " + ("a" * 30 + " ") * 2100, "token " + "a:" * 32765,
     "token APIKey:" + "x" * 65500, "Token Abc1:" * 5957, "token x=" * 8192,
     "Token " + "aB" * 32765],
)
def test_redaction_is_linear_on_64kib_inputs(text) -> None:
    """리뷰 N-1(ReDoS): 64 KiB 입력도 빠르게 끝난다(반복 상한 + requires 사전 검사)."""
    started = time.perf_counter()
    redact_text(text)
    assert time.perf_counter() - started < 0.5  # 실측 5~70 ms, CI 편차 여유


def test_query_suffix_rule_is_app_opt_in() -> None:
    """공용 규칙은 `*key` 끝말로 가리지 않는다(비밀 아닌 식별자). Geo처럼 필요한 앱만 더한다."""
    url = "https://g.test/v?clientKey=C&sortKey=S&job_key=J&q=1"
    assert redact_text(url) == "https://g.test/v?clientKey=[REDACTED]&sortKey=S&job_key=J&q=1"
    geo = Redactor(extra_query_suffixes=["key"])
    assert geo.redact_url(url) == (
        "https://g.test/v?clientKey=[REDACTED]&sortKey=[REDACTED]&job_key=[REDACTED]&q=1"
    )


def test_nested_query_depth_fails_closed() -> None:
    """값 안의 중첩 query는 깊이 상한까지 다시 읽고, 넘으면 값을 통째로 가린다(재귀 한도 방지)."""
    shallow = "/p?a=" + "x?a=" * 3 + "x?key=S"
    assert redact_text(shallow).endswith("key=[REDACTED]")
    deep = "/p?a=" + "x?a=" * 20 + "x?key=S"
    out = redact_text(deep)
    assert "key=S" not in out and out.endswith("[REDACTED]")


def test_redactor_is_add_only() -> None:
    extended = Redactor(extra_key_substrings=["Internal-Note"], extra_query_params=["sid"])
    assert extended.is_sensitive_key("internal_note_v2")
    assert extended.redact_url("https://h.test/?sid=1&q=2") == "https://h.test/?sid=[REDACTED]&q=2"
    # 기본 규칙은 그대로 남는다(뺄 수 없다)
    assert extended.redact_value({"password": "x"}) == {"password": "[REDACTED]"}
    assert extended.redact_value({"signature": "v1:abc"}) == {"signature": "v1:abc"}


# ticket -------------------------------------------------------------------------
def test_ticket_shared_vectors_and_roundtrip() -> None:
    vectors = json.loads((HERE / "ticket_vectors.json").read_text("utf-8"))
    for case in vectors["cases"]:
        assert issue_ticket(case["key"], **case["input"]) == case["ticket"]
        claims = verify_ticket(
            case["ticket"], case["key"], aud=case["input"]["aud"],
            origin=case["input"]["origin"], now=case["input"]["now"] + 1,
        )
        assert claims.sub == case["input"]["sub"]
        assert claims.scopes == tuple(case["input"]["scopes"])
    tkt = vectors["cases"][0]["ticket"]
    assert "=" not in tkt and all(c.isalnum() or c in "-_." for c in tkt)


def test_ticket_rejections() -> None:
    key, now = "k" * 32, int(time.time())
    good = issue_ticket(key, aud="a", sub="s", scopes=["ops:read"], origin="https://o", now=now)
    with pytest.raises(TicketInvalid):
        verify_ticket(good, "z" * 32, aud="a", origin="https://o")
    with pytest.raises(TicketInvalid):
        verify_ticket(good, key, aud="b", origin="https://o")
    with pytest.raises(TicketInvalid):
        verify_ticket(good, key, aud="a", origin="https://x")
    with pytest.raises(TicketExpired) as info:
        verify_ticket(good, key, aud="a", origin="https://o", now=now + 36)
    assert info.value.close_code == 4408
    assert verify_ticket(good, key, aud="a", origin="https://o", now=now + 34).sub == "s"
    with pytest.raises(TicketInvalid):  # 미래 발급(시계 오차 5초 초과)
        verify_ticket(good, key, aud="a", origin="https://o", now=now - 10)
    with pytest.raises(TicketInvalid):
        verify_ticket("kt1." + "A" * 3000, key, aud="a", origin="https://o")
    with pytest.raises(TicketInvalid):  # 리뷰 B-13: 비 ASCII payload
        verify_ticket("kt1.페이로드.abc", key, aud="a", origin="https://o")
    payload, sig = good.split(".")[1:]
    with pytest.raises(TicketInvalid):
        verify_ticket(f"kt1.{payload}x.{sig}", key, aud="a", origin="https://o", now=now)
    # 키 교체: 옛 키로 서명된 ticket도 검증 목록에 있으면 통과
    assert verify_ticket(good, ["n" * 32, key], aud="a", origin="https://o", now=now).sub == "s"
    with pytest.raises(ValueError):
        issue_ticket("short", aud="a", sub="s", scopes=[], origin="o")
    with pytest.raises(ValueError):
        issue_ticket(key, aud="a", sub="s", scopes=[], origin="o", ttl_seconds=120)
    assert len(nonce_digest("abc")) == 32


# cursor -------------------------------------------------------------------------
def test_cursor_roundtrip_tamper_and_rotation() -> None:
    fp = query_fingerprint(["at:desc", "id:desc"], {"level": "ERROR", "q": None})
    assert fp == query_fingerprint(["at:desc", "id:desc"], {"level": "ERROR"})
    old = CursorCodec({"k1": "a" * 32}, "k1")
    cur = old.encode(kind="logs", fingerprint=fp, key=["2026-12-12T10:00:00+09:00", 42])
    assert old.decode(cur, kind="logs", fingerprint=fp) == ["2026-12-12T10:00:00+09:00", 42]
    rotated = CursorCodec({"k1": "a" * 32, "k2": "b" * 32}, "k2")
    assert rotated.decode(cur, kind="logs", fingerprint=fp)[1] == 42  # 옛 키는 검증만
    assert json.loads(
        __import__("base64").urlsafe_b64decode(rotated.encode(kind="logs", fingerprint=fp, key=1)
                                               .split(".")[0] + "==")
    )["kid"] == "k2"
    for bad, kw in [
        (cur[:-2] + "AA", {"kind": "logs", "fingerprint": fp}),
        (cur, {"kind": "runs", "fingerprint": fp}),
        (cur, {"kind": "logs", "fingerprint": "0" * 16}),
        ("nodot", {"kind": "logs", "fingerprint": fp}),
        ("@@@.@@@", {"kind": "logs", "fingerprint": fp}),
    ]:
        with pytest.raises(CursorTampered) as info:
            old.decode(bad, **kw)
        assert info.value.code == "CURSOR_TAMPERED" and info.value.status == 422
    with pytest.raises(CursorTampered):
        CursorCodec({"k3": "c" * 32}, "k3").decode(cur, kind="logs", fingerprint=fp)
    with pytest.raises(CursorTampered):  # 리뷰 B-12: 비 ASCII 서명은 500이 아니라 422
        old.decode(cur.split(".")[0] + ".서명", kind="logs", fingerprint=fp)


def test_cursor_per_kind_max_lengths() -> None:
    fp = query_fingerprint(["at:desc"], {})
    codec = CursorCodec({"k1": "a" * 32}, "k1", max_lengths={"app.dagster": 4096})
    assert codec.max_length("app.dagster") == 4096
    assert codec.max_length("ops.logs") == 5120  # 내장 상한은 그대로
    assert codec.max_length("runs") == 2048
    long_key = "x" * 2500
    cur = codec.encode(kind="app.dagster", fingerprint=fp, key=long_key)
    assert 2048 < len(cur) <= 4096
    assert codec.decode(cur, kind="app.dagster", fingerprint=fp) == long_key
    # 상한을 정하지 않은 코덱은 같은 cursor를 거절한다(예전 동작).
    plain = CursorCodec({"k1": "a" * 32}, "k1")
    with pytest.raises(CursorTampered):
        plain.decode(cur, kind="app.dagster", fingerprint=fp)
    # 상한을 정하지 않은 종류의 encode는 예전처럼 길이를 보지 않는다.
    assert len(plain.encode(kind="runs", fingerprint=fp, key=long_key)) > 2048
    with pytest.raises(ValueError, match="cursor 크기 초과"):
        codec.encode(kind="app.dagster", fingerprint=fp, key="x" * 4000)
    for bad in ({"": 100}, {"k": 10}, {"k": 10**6}, {"k": True}, {"k": 100.0}):
        with pytest.raises(ValueError):
            CursorCodec({"k1": "a" * 32}, "k1", max_lengths=bad)  # type: ignore[arg-type]


# 실패 서명 ----------------------------------------------------------------------
def test_signature_fixed_vectors() -> None:
    components = signature.failure_components(
        code_location="kor_travel_map",
        job_name="feature_sync",
        failure_reason="STEP_FAILURE",
        step_key="fetch[region_07].3",
        error={
            "className": "DagsterExecutionStepExecutionError",
            "cause": {"className": "httpx.HTTPStatusError"},
            "stack": [
                '  File "/app/src/kortravelmap/providers/kma.py", line 12, in fetch_forecast\n',
                '  File "/usr/lib/python3/site-packages/httpx/_models.py", line 9, in raise_\n',
            ],
        },
        upstream=signature.upstream_component("data-go-kr", status=429),
        app_prefixes=("kortravelmap",),
    )
    assert components.step_key_normalized == "fetch"
    assert components.root_error_class == "httpx.HTTPStatusError"
    assert components.upstream == "data-go-kr:4xx"
    assert components.app_frame == "kortravelmap.providers.kma:fetch_forecast"
    assert signature.signature_v1(components) == "v1:340e5b0a2271"
    assert signature.signature_v1(signature.FailureComponents("a", "b", "RUN_FAILURE")) == (
        "v1:a5bdd9856a1c"
    )
    # message·시각은 구성 요소가 아니다: 같은 원인은 같은 서명
    again = signature.failure_components(
        code_location="kor_travel_map", job_name="feature_sync", failure_reason="STEP_FAILURE",
        step_key="fetch[region_99].7",
        error={"className": "DagsterExecutionStepExecutionError",
               "message": "다른 message 12:34", "cause": {"className": "httpx.HTTPStatusError"},
               "stack": ['File "/srv/kortravelmap/providers/kma.py", line 99, in fetch_forecast']},
        upstream="data-go-kr:4xx", app_prefixes=("kortravelmap",),
    )
    assert signature.signature_v1(again) == "v1:340e5b0a2271"


@pytest.mark.parametrize(
    "raw,expected",
    [("fetch[region_07].3", "fetch"), ("load_12", "load"), ("chunk.0.part", "chunk.part"),
     ("step_v2", "step_v2"), (None, ""), ("3", "")],
)
def test_normalize_step_key(raw, expected) -> None:
    assert signature.normalize_step_key(raw) == expected


def test_signature_classes() -> None:
    base = signature.FailureComponents("loc", "job", "UNEXPECTED_TERMINATION")
    assert signature.classify_signature(base) == "infra:UNEXPECTED_TERMINATION"
    run_failure = signature.FailureComponents("loc", "job", "RUN_FAILURE")
    assert signature.classify_signature(run_failure, canceled=True, by_max_runtime=True) == (
        "CANCELED:max_runtime:loc:job"
    )
    assert signature.classify_signature(run_failure, canceled=True) == "CANCELED:manual:loc:job"
    assert signature.upstream_component("t", result_code="22") == "t:rc=22"
    assert signature.upstream_component(None) == ""
    deep = {"className": "DagsterExecutionStepExecutionError"}
    node = deep
    for _ in range(20):
        node["cause"] = {"className": "DagsterExecutionStepExecutionError"}
        node = node["cause"]
    assert signature.root_error_class(deep) == "DagsterExecutionStepExecutionError"  # 8단계 상한


# 동작 ---------------------------------------------------------------------------
def test_action_contract_helpers() -> None:
    assert actions.DEFAULT_ACTION_TIERS["run.force_terminate"] == 3
    assert actions.check_confirmation(0, reason=None, confirm_text=None) is None
    assert actions.check_confirmation(2, reason=" 짧음 ", confirm_text=None) == "REASON_REQUIRED"
    assert actions.check_confirmation(2, reason="상위 API 복구", confirm_text=None) is None
    phrase = actions.force_terminate_phrase("5f0c1a2b-9999")
    assert phrase == "5f0c1a2b"
    assert actions.check_confirmation(
        3, reason="오래 걸린 run 정리", confirm_text="5f0c1a2", confirm_phrase=phrase
    ) == "CONFIRM_TEXT_MISMATCH"
    assert actions.check_confirmation(
        3, reason="오래 걸린 run 정리", confirm_text=phrase, confirm_phrase=phrase
    ) is None
    assert actions.check_confirmation(2, reason=None, confirm_text=None, dry_run=True,
                                      dry_run_supported=True) is None
    # 리뷰 B-7: dry-run을 지원하지 않는 동작은 확인 우회가 아니라 거절
    assert actions.check_confirmation(3, reason=None, confirm_text=None, dry_run=True,
                                      confirm_phrase="x") == "DRY_RUN_UNSUPPORTED"
    assert [actions.result_http_status(r, asynchronous=True) for r in actions.ACTION_RESULTS] == [
        202, 200, 409, 202, 422]
    assert actions.result_http_status("accepted") == 200
    assert actions.result_http_status("rejected", rejected_status=404) == 404
    with pytest.raises(ValueError):
        actions.result_http_status("rejected", rejected_status=500)
    assert "rejected" not in actions.RESULTS_STORED
    key = actions.parse_idempotency_key(" 018F6B2E-7C1A-7D3E-9A4B-2F1C0E5D8A77 ")
    assert key == "018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a77"
    for bad in [None, "", "not-a-uuid", "018f6b2e-7c1a-1d3e-9a4b-2f1c0e5d8a77"]:
        with pytest.raises(ValueError):
            actions.parse_idempotency_key(bad)
    assert actions.dagster_submission_key("kor_travel_map", "admin-01", key) == (
        "79606b69-cc0c-5679-8180-c8b7b483ae43"
    )
    assert actions.dagster_submission_key("kor_travel_map", "other", key) != (
        "79606b69-cc0c-5679-8180-c8b7b483ae43"
    )
    assert actions.request_fingerprint({"b": 1, "a": [1]}) == actions.request_fingerprint(
        {"a": [1], "b": 1})
    problem = actions.action_problem(result="blocked", code="RUN_NOT_FINISHED", status=409,
                                     title="Conflict", request_id="r", action_id=key)
    assert problem["result"] == "blocked" and problem["action_id"] == key
    assert actions.run_tags(action_id=key, actor="a", request_id=None) == {
        "kortravel/action_id": key, "kortravel/actor": "a"}


# 계약 모델 ----------------------------------------------------------------------
def test_contract_schema_snapshot_matches_ui() -> None:
    from kortravelcommon.ops.models import ops_contract_schema_text

    assert UI_SCHEMA.read_text("utf-8") == ops_contract_schema_text(), (
        "UI 스냅샷이 낡았다: python -m kortravelcommon.ops.models > packages/ui/src/ops-contract.schema.json"  # noqa: E501
    )


def test_models_kst_and_validation() -> None:
    from pydantic import ValidationError

    from kortravelcommon.ops.models import OpsAllowedAction, OpsLiveEvent, OpsMeta, OpsSourceStatus

    status = OpsSourceStatus(name="dagster", status="ok",
                          checked_at=datetime(2026, 12, 12, 1, 15, 2, 114000, tzinfo=UTC))
    assert status.model_dump(mode="json")["checked_at"] == "2026-12-12T10:15:02.114+09:00"
    with pytest.raises(ValidationError):
        OpsSourceStatus(name="x", status="ok", checked_at=datetime(2026, 1, 1))  # offset 없음
    with pytest.raises(ValidationError):
        OpsSourceStatus(name="x", status="ok", checked_at=datetime.now(UTC), reason="raw message")
    with pytest.raises(ValidationError):
        OpsMeta(request_id="r", duration_ms=1, live_cursor="-1")
    with pytest.raises(ValidationError):  # bigint 초과(리뷰 A-13)
        OpsMeta(request_id="r", duration_ms=1, live_cursor="9223372036854775808")
    assert OpsMeta(request_id="r", duration_ms=1, live_cursor="9223372036854775807")
    with pytest.raises(ValidationError):
        OpsAllowedAction(action="run.cancel", tier=4)
    with pytest.raises(ValidationError):
        OpsAllowedAction(action="run.cancel", tier=1, extra=1)
    event = OpsLiveEvent(sub_ids=["a"], topic="t", key="k", seq=None, ts=datetime.now(UTC),
                      kind="k", data={})
    assert event.model_dump(mode="json")["seq"] is None


def test_models_logs_calls_timeline() -> None:
    """로그·요청·호출 화면 모델(§4.8·§9.2·§9.3) — 추가만, KST 직렬화·수준 5단계·quota 범위."""
    from pydantic import ValidationError

    from kortravelcommon.ops.models import (
        OpsDependencyStatus,
        OpsInboundRequestRecord,
        OpsLogRecord,
        OpsOutboundCallsData,
        OpsOutboundTargetStats,
        OpsQuotaUsage,
        OpsTimelineData,
        OpsTimelineItem,
    )

    at = datetime(2026, 12, 12, 1, 15, 2, 114000, tzinfo=UTC)
    log = OpsLogRecord(log_id="l_1", source="system", level="ERROR", at=at, message="x")
    dumped = log.model_dump(mode="json")
    assert dumped["at"] == "2026-12-12T10:15:02.114+09:00"
    assert dumped["detail"] is None and dumped["request_id"] is None
    with pytest.raises(ValidationError):  # Python logging 이름 5단계만(WARN 등 별칭 없음)
        OpsLogRecord(log_id="l", source="system", level="WARN", at=at, message="x")
    with pytest.raises(ValidationError):
        OpsLogRecord(log_id="l", source="dagster", level="INFO", at=at, message="x")

    item = OpsTimelineItem(at=at, app="map", kind="call", ref="c_1", summary="GET data-go-kr")
    assert item.level is None
    with pytest.raises(ValidationError):
        OpsTimelineItem(at=at, app="map", kind="metric", ref="r", summary="s")
    timeline = OpsTimelineData(request_id="r", items=[item]).model_dump(mode="json")
    assert timeline["items"][0]["kind"] == "call"

    with pytest.raises(ValidationError):  # 한도 0은 비율을 정의할 수 없다
        OpsQuotaUsage(used=0, limit=0)
    with pytest.raises(ValidationError):
        OpsQuotaUsage(used=-1, limit=10)
    stats = OpsOutboundTargetStats(target="data-go-kr", calls=10, errors=1,
                                quota=OpsQuotaUsage(used=1000, limit=1000), quota_exhausted=True)
    assert stats.p95_ms is None and stats.last_call_at is None
    data = OpsOutboundCallsData(window_from=at, window_to=at, targets=[stats])
    quota = data.model_dump(mode="json")["targets"][0]["quota"]
    assert quota == {"used": 1000, "limit": 1000, "resets_at": None}

    inbound = OpsInboundRequestRecord(request_log_id="q_1", request_id="r", at=at, method="GET",
                                   route="/v1/ops/logs", status=200, duration_ms=3)
    assert inbound.error_code is None
    with pytest.raises(ValidationError):  # error_code는 분류 코드뿐
        OpsInboundRequestRecord(request_log_id="q", request_id="r", at=at, method="GET", route="/",
                             status=500, duration_ms=1, error_code="boom happened")

    from kortravelcommon.ops.request_log import _code

    assert _code("TIMEOUT") == "TIMEOUT" and _code("TIMEOUT\n") is None  # 모델과 같은 판정

    dep = OpsDependencyStatus(name="kor-travel-geo", status="unavailable", checked_at=at,
                           reason="TIMEOUT")
    assert dep.model_dump(mode="json")["status"] == "unavailable"
    with pytest.raises(ValidationError):  # source domain 밖 값(예: unknown)은 받지 않는다
        OpsDependencyStatus(name="x", status="unknown", checked_at=at)


def test_trusted_observation_ids_survive_only_in_structured_log_fields() -> None:
    from kortravelcommon.ops.events import _emit_params
    from kortravelcommon.ops.redaction import redact_observation

    rid = "00000a02-1234-4123-8123-abcdefabcdef"
    assert redact_text(rid) == rid  # UUID 속 숫자 묶음은 전화번호가 아니다(영숫자 경계)
    for value in (rid, rid.replace("4123", "7123"), "00000002-1234-4123-8123-abcdefabcdef",
                  "01ARZ3NDEKTSV4RRFFQ69G5FAV"):
        assert redact_observation({"request_id": value})["request_id"] == value
    row = {"request_id": rid, "ref": rid, "message": rid, "detail": {"request_id": rid}}
    event = {"topic": "log.tail", "kind": "log.line", "key": "k", "data": row}
    safe = json.loads(_emit_params(event, Redactor())["data"])
    assert safe == {**redact_value(row), "request_id": rid, "ref": rid}
    assert row["detail"] == {"request_id": rid}
    for other in ({"topic": "other"}, {"kind": "other"}):
        assert json.loads(_emit_params({**event, **other}, Redactor())["data"]) == redact_value(row)
    for bad in ("02-1234-4123", rid + "\n", "x" + rid, rid.replace("4123", "3123"),
                rid + " 02-1234-4123"):
        assert redact_observation({"request_id": bad})["request_id"] == redact_text(bad)
    for bad in ("02-1234-4123", rid + " 02-1234-4123"):  # 형식이 틀린 값은 일반 가림을 거친다
        assert redact_observation({"request_id": bad})["request_id"] != bad
    # 앱 추가 패턴: 올바른 ID는 통째로, 형식이 틀린 값은 일반 가림(부분 치환)을 거친다(gate 구별).
    marker = Redactor(extra_value_patterns=[("abcdef", "[MASK]")])
    assert marker.redact_observation({"request_id": rid})["request_id"] == "[REDACTED]"
    for bad in (rid + "\n", "x" + rid, rid.replace("4123", "3123")):
        masked = marker.redact_observation({"request_id": bad})["request_id"]
        assert masked == marker.redact_text(bad) and "[MASK]" in masked
    for guard in (Redactor(extra_key_exact=["request_id"]),
                  Redactor(extra_value_patterns=[("abcdef", "[MASK]")])):
        assert guard.redact_observation(row)["request_id"] == "[REDACTED]"


def test_observation_id_checks_field_and_format_together() -> None:
    from kortravelcommon.ops.redaction import is_observation_id

    rid = "00000a02-1234-4123-8123-abcdefabcdef"
    for prefix in ("r_", "l_", "c_"):
        ref = prefix + rid.replace("-", "")
        assert is_observation_id("ref", ref)
        assert not is_observation_id("request_id", ref)
        assert not is_observation_id("ref", ref + "x")
    assert not is_observation_id("message", rid)
    assert not is_observation_id("run_id", None)


def test_encoded_query_names_cover_the_canonical_name_lists() -> None:
    """`encoded_query_param` 이름 목록이 정본 이름 목록과 어긋나지 않는다."""
    rules = load_rules()
    names = (
        set(rules["query_param_exact"]) | set(rules["key_exact"]) | set(rules["key_substrings"])
    )
    for name in sorted(names):
        text = f"next=%2Fv%3F{name}%3Dzz9val"
        assert redact_text(text) == f"next=%2Fv%3F{name}%3D[REDACTED]", name
