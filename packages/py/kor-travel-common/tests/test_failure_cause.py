# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""실패 원인 라벨: 신호별 판정·확장 검증·저장 태그·어휘/기수 속성 시험."""

from __future__ import annotations

import asyncio
import errno
import json
import random
import string
import time
from typing import Any

import httpx
import pytest

from kortravelcommon.failure_cause import (
    BUILTIN_CAUSE_LABELS,
    DEFAULT_KIND_LABELS,
    DEFAULT_LABELER,
    LABEL_PATTERN,
    MAX_EXTRA_LABELS,
    MAX_VOCABULARY,
    STATE_LABELS,
    CauseLabeler,
    cause_prefix_of,
    failing_cause,
    failure_cause_label,
    with_cause_prefix,
)
from kortravelcommon.provider_errors import DEFAULT_POLICY


class LibError(Exception):
    def __init__(self, msg: str = "", **attrs: object) -> None:
        super().__init__(msg)
        for key, value in attrs.items():
            setattr(self, key, value)


def _in_module(module: str, name: str, base: type = LibError) -> type:
    return type(name, (base,), {"__module__": module})


def _status_error(status: int) -> httpx.HTTPStatusError:
    request = httpx.Request("GET", "https://api.test/x")
    return httpx.HTTPStatusError(
        "x", request=request, response=httpx.Response(status, request=request)
    )


def _chained(outer: BaseException, cause: BaseException) -> BaseException:
    outer.__cause__ = cause
    return outer


# ── 어휘 ────────────────────────────────────────────────────────────────


def test_vocabulary_is_closed_and_well_formed() -> None:
    assert len(BUILTIN_CAUSE_LABELS) == 17
    assert STATE_LABELS == {"none", "partial", "unclassified"}
    assert not BUILTIN_CAUSE_LABELS & STATE_LABELS
    for label in BUILTIN_CAUSE_LABELS | STATE_LABELS:
        assert LABEL_PATTERN.fullmatch(label)
    assert set(DEFAULT_KIND_LABELS.values()) <= BUILTIN_CAUSE_LABELS
    assert DEFAULT_LABELER.vocabulary == BUILTIN_CAUSE_LABELS | STATE_LABELS
    assert MAX_VOCABULARY == 17 + 3 + MAX_EXTRA_LABELS


# ── 신호별 판정 ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("status", "label"),
    [
        (400, "http_4xx"), (404, "http_4xx"), (401, "auth"), (403, "auth"), (407, "auth"),
        (408, "timeout"), (429, "rate_limited"), (500, "http_5xx"), (502, "http_5xx"),
        (503, "http_5xx"), (504, "timeout"), (599, "http_5xx"),
    ],
)
def test_http_status(status: int, label: str) -> None:
    assert failure_cause_label(_status_error(status)) == label
    assert failure_cause_label(LibError(status_code=status, failure_kind="parse")) == label
    assert failure_cause_label(LibError(http_status=status)) == label


def test_non_error_status_is_ignored() -> None:
    # 200 본문 결과 코드 오류의 status_code=200, 범위 밖 값, bool은 상태가 아니다.
    assert failure_cause_label(LibError(status_code=200, failure_kind="server")) == (
        "upstream_error"
    )
    assert failure_cause_label(LibError(status_code=700)) == "unknown"
    assert failure_cause_label(LibError(status_code=True)) == "unknown"


@pytest.mark.parametrize(("kind", "label"), sorted(DEFAULT_KIND_LABELS.items()))
def test_failure_kind_table(kind: str, label: str) -> None:
    # quota·rate_limit은 provider_errors 한도 판정과 같은 결론이다.
    assert failure_cause_label(LibError(failure_kind=kind)) == label
    assert failure_cause_label(LibError(failure_kind=f"  {kind} ")) == label


def test_unknown_failure_kind_falls_through() -> None:
    assert failure_cause_label(LibError(failure_kind="mystery")) == "unknown"
    assert failure_cause_label(LibError(failure_kind="mystery", result_code="99")) == (
        "upstream_error"
    )
    assert failure_cause_label(LibError(failure_kind=42)) == "unknown"


@pytest.mark.parametrize(
    ("exc", "label"),
    [
        (httpx.ConnectTimeout("t"), "timeout"),
        (httpx.ReadTimeout("t"), "timeout"),
        (httpx.PoolTimeout("t"), "timeout"),
        (httpx.ConnectError("c"), "network"),
        (httpx.ReadError("r"), "network"),
        (httpx.RemoteProtocolError("p"), "parse"),
        (httpx.DecodingError("d"), "parse"),
        (httpx.UnsupportedProtocol("ftp"), "config"),
        (httpx.InvalidURL("u"), "config"),
        (TimeoutError(), "timeout"),
        (ConnectionRefusedError(), "network"),
        (ConnectionResetError(), "network"),
        (OSError(errno.ETIMEDOUT, "t"), "timeout"),
        (OSError(errno.EHOSTUNREACH, "h"), "network"),
        (OSError(errno.ENOENT, "f"), "unknown"),
        (json.JSONDecodeError("x", "doc", 0), "parse"),
        (UnicodeDecodeError("utf-8", b"\xff", 0, 1, "bad"), "parse"),
        (asyncio.CancelledError(), "canceled"),
        (KeyboardInterrupt(), "canceled"),
        (ValueError("x"), "unknown"),
        (RuntimeError("x"), "unknown"),
    ],
)
def test_transport_and_builtin_exceptions(exc: BaseException, label: str) -> None:
    assert failure_cause_label(exc) == label


def test_xml_parse_errors() -> None:
    import xml.etree.ElementTree as ElementTree

    with pytest.raises(ElementTree.ParseError) as caught:
        ElementTree.fromstring("<a>")
    assert failure_cause_label(caught.value) == "parse"


def test_dagster_interrupt_is_canceled() -> None:
    interrupted = _in_module("dagster._core.errors", "DagsterExecutionInterruptedError")
    assert failure_cause_label(interrupted()) == "canceled"


def test_result_code_without_kind_is_upstream_error() -> None:
    assert failure_cause_label(LibError(result_code="03")) == "upstream_error"
    assert failure_cause_label(LibError(code=30)) == "upstream_error"
    assert failure_cause_label(LibError(code="  ")) == "unknown"
    assert failure_cause_label(LibError(code=False)) == "unknown"


def test_quota_and_schema_drift_win_anywhere_in_the_chain() -> None:
    quota = LibError(failure_kind="quota")
    assert failure_cause_label(_chained(RuntimeError("wrap"), quota)) == "quota"
    # __context__(처리 중 난 다른 실패)에 있어도 이긴다 — provider_errors.classify와 같다.
    outer = RuntimeError("wrap")
    outer.__context__ = LibError(failure_kind="quota")
    assert failure_cause_label(outer) == "quota"
    drift = _in_module("krforest.exceptions", "ForestSchemaDriftError")("drift")
    assert failure_cause_label(_chained(httpx.ReadTimeout("t"), drift)) == "schema_drift"
    assert failure_cause_label(LibError(result_code="SCHEMA_DRIFT")) == "schema_drift"
    # retryable=True인 SchemaDriftError는 형식 변경이 아니다(provider_errors와 같다).
    retry_drift = _in_module("x", "XSchemaDriftError")("d", retryable=True)
    assert failure_cause_label(retry_drift) == "unknown"
    # 429는 일일 한도가 아니다.
    assert failure_cause_label(LibError(failure_kind="rate_limit", status_code=429)) == (
        "rate_limited"
    )


def test_data_go_kr_quota_through_policy() -> None:
    gateway = _in_module("pydatagokr", "GatewayError")
    labeler = CauseLabeler(policy=DEFAULT_POLICY.extend(quota_result_codes={"pydatagokr": "code"}))
    assert labeler.label(gateway(code="22")) == "quota"
    assert labeler.label(gateway(code="30")) == "upstream_error"
    assert failure_cause_label(gateway(code="22")) == "upstream_error"


def test_explicit_cause_chain_outer_first() -> None:
    # 바깥 예외에 신호가 없으면 명시적 원인을 본다.
    assert failure_cause_label(_chained(RuntimeError("wrap"), httpx.ReadTimeout("t"))) == (
        "timeout"
    )
    # 바깥 신호가 이긴다.
    assert failure_cause_label(_chained(_status_error(503), httpx.ReadTimeout("t"))) == (
        "http_5xx"
    )
    # __context__만 있는 것은 원인이 아니다.
    outer = RuntimeError("wrap")
    outer.__context__ = httpx.ReadTimeout("t")
    assert failure_cause_label(outer) == "unknown"


def test_cycles_and_deep_chains_terminate() -> None:
    first, second = RuntimeError("a"), RuntimeError("b")
    first.__cause__, second.__cause__ = second, first
    assert failure_cause_label(first) == "unknown"
    deep: BaseException = httpx.ReadTimeout("t")
    for _ in range(20):
        deep = _chained(RuntimeError("wrap"), deep)
    assert failure_cause_label(deep) == "unknown"  # 8단계 너머는 보지 않는다


def test_exception_groups() -> None:
    same = ExceptionGroup("g", [httpx.ReadTimeout("a"), httpx.ConnectTimeout("b")])
    assert failure_cause_label(same) == "timeout"
    mixed = ExceptionGroup("g", [httpx.ReadTimeout("a"), _status_error(500)])
    assert failure_cause_label(mixed) == "unknown"
    nested = ExceptionGroup("g", [ExceptionGroup("h", [httpx.ConnectError("c")]), ValueError()])
    assert failure_cause_label(nested) == "network"
    wrapped = ExceptionGroup("g", [_chained(RuntimeError("w"), _status_error(404))])
    assert failure_cause_label(wrapped) == "http_4xx"


# ── DB ──────────────────────────────────────────────────────────────────


class _Driver(Exception):
    def __init__(self, sqlstate: str) -> None:
        super().__init__("driver")
        self.sqlstate = sqlstate


def _sqlalchemy(name: str, orig: BaseException | None = None) -> BaseException:
    klass = type(name, (Exception,), {"__module__": "sqlalchemy.exc"})
    exc = klass("db")
    exc.orig = orig  # type: ignore[attr-defined]
    return exc


@pytest.mark.parametrize(
    ("sqlstate", "label"),
    [
        ("08006", "db_transient"), ("57P01", "db_transient"), ("53300", "db_transient"),
        ("40001", "db_transient"), ("40P01", "db_transient"), ("55P03", "db_transient"),
        ("57014", "db_transient"), ("08P01", "db_error"), ("23505", "db_error"),
        ("42P01", "db_error"), ("XX000", "db_error"),
    ],
)
def test_db_sqlstate(sqlstate: str, label: str) -> None:
    assert failure_cause_label(_Driver(sqlstate)) == label
    assert failure_cause_label(_sqlalchemy("DBAPIError", _Driver(sqlstate))) == label
    psycopg2_style = LibError(pgcode=sqlstate)
    assert failure_cause_label(psycopg2_style) == label


def test_db_errors_without_sqlstate() -> None:
    assert failure_cause_label(_sqlalchemy("OperationalError")) == "db_transient"
    assert failure_cause_label(_sqlalchemy("IntegrityError")) == "db_error"
    pending = _sqlalchemy("PendingRollbackError")
    pending.__context__ = _Driver("40001")
    assert failure_cause_label(pending) == "db_transient"
    # sqlstate 형식이 아닌 값은 SQLSTATE가 아니다.
    assert failure_cause_label(LibError(sqlstate="nope")) == "unknown"


def test_db_error_wrapped_by_app_error() -> None:
    assert failure_cause_label(_chained(RuntimeError("load"), _Driver("23505"))) == "db_error"


# ── 확장 ────────────────────────────────────────────────────────────────


def test_type_labels_win_and_follow_mro() -> None:
    base = _in_module("pykma", "KmaError")
    child = type("KmaGridError", (base,), {"__module__": "pykma.errors"})
    labeler = DEFAULT_LABELER.extend(
        labels=["grid_missing"], type_labels={("pykma", "KmaError"): "grid_missing"}
    )
    assert labeler.label(child(status_code=500)) == "grid_missing"
    assert labeler.label(_chained(RuntimeError("w"), child())) == "grid_missing"
    assert "grid_missing" in labeler.vocabulary
    # 기본 판정기에는 영향이 없다(불변).
    assert DEFAULT_LABELER.label(child(status_code=500)) == "http_5xx"
    # 기본 원인으로 선언할 수도 있다.
    parse = DEFAULT_LABELER.extend(type_labels={("pykma", "KmaError"): "parse"})
    assert parse.label(child()) == "parse"


def test_declarations_that_could_never_apply_are_rejected() -> None:
    # 한도 소진·형식 변경은 앱 선언보다 먼저 판정되므로, 그 키를 다른 라벨로 선언할 수 없다.
    for kind in ("rate_limit", "quota"):
        with pytest.raises(ValueError):
            DEFAULT_LABELER.extend(kind_labels={kind: "rate_limited"})
    with pytest.raises(ValueError):
        DEFAULT_LABELER.extend(type_labels={("krex", "KrexSchemaDriftError"): "parse"})


def test_kind_labels_override_defaults() -> None:
    labeler = DEFAULT_LABELER.extend(
        labels=["maintenance"], kind_labels={"maintenance": "maintenance", "server": "http_5xx"}
    )
    assert labeler.label(LibError(failure_kind="maintenance")) == "maintenance"
    assert labeler.label(LibError(failure_kind="server")) == "http_5xx"
    assert DEFAULT_LABELER.label(LibError(failure_kind="server")) == "upstream_error"


@pytest.mark.parametrize(
    "bad",
    ["", "Upper", "has-dash", "x" * 33, "공백", "a b", "timeout", "none", "partial", 7],
)
def test_extra_label_validation(bad: Any) -> None:
    with pytest.raises(ValueError):
        DEFAULT_LABELER.extend(labels=[bad])


def test_extension_limits_and_conflicts() -> None:
    ok = DEFAULT_LABELER.extend(labels=[f"x{i}" for i in range(MAX_EXTRA_LABELS)])
    assert len(ok.vocabulary) == MAX_VOCABULARY
    with pytest.raises(ValueError):
        ok.extend(labels=["one_more"])
    with pytest.raises(ValueError):
        DEFAULT_LABELER.extend(type_labels={("m", "E"): "not_registered"})
    with pytest.raises(ValueError):
        DEFAULT_LABELER.extend(type_labels={("m", "E"): "partial"})  # 상태 라벨은 원인이 아니다
    with pytest.raises(ValueError):
        DEFAULT_LABELER.extend(kind_labels={"k": "unclassified"})
    with pytest.raises(ValueError):
        DEFAULT_LABELER.extend(type_labels={("m",): "parse"})  # type: ignore[dict-item]
    with pytest.raises(ValueError):
        DEFAULT_LABELER.extend(type_labels={("m", ""): "parse"})
    with pytest.raises(ValueError):
        DEFAULT_LABELER.extend(kind_labels={"": "parse"})
    first = DEFAULT_LABELER.extend(type_labels={("m", "E"): "parse"})
    assert first.extend(type_labels={("m", "E"): "parse"}).declarations() == first.declarations()
    with pytest.raises(ValueError):
        first.extend(type_labels={("m", "E"): "timeout"})
    kinds = DEFAULT_LABELER.extend(kind_labels={"k": "parse"})
    with pytest.raises(ValueError):
        kinds.extend(kind_labels={"k": "auth"})
    with pytest.raises(ValueError):
        CauseLabeler(type_labels={("m", f"E{i}"): "parse" for i in range(300)})


def test_direct_construction_is_validated_and_frozen() -> None:
    with pytest.raises(ValueError):
        CauseLabeler(extra_labels=frozenset({"Bad"}))
    declared = {("m", "E"): "parse"}
    labeler = CauseLabeler(type_labels=declared)
    declared[("m", "F")] = "auth"  # 호출자 dict를 바꿔도 판정기는 그대로다
    assert ("m", "F") not in labeler.type_labels
    with pytest.raises(TypeError):
        labeler.type_labels[("m", "G")] = "auth"  # type: ignore[index]


# ── 저장 태그 ───────────────────────────────────────────────────────────


def test_prefix_round_trip() -> None:
    error = with_cause_prefix(httpx.ReadTimeout("t"), "read timed out after 10s")
    assert error == "[timeout] read timed out after 10s"
    assert cause_prefix_of(error) == "timeout"
    assert with_cause_prefix("schema_drift", "m") == "[schema_drift] m"
    assert cause_prefix_of("plain message") is None
    assert cause_prefix_of(None) is None
    assert cause_prefix_of("") is None
    with pytest.raises(ValueError):
        with_cause_prefix("not_a_label", "m")


def test_legacy_and_foreign_prefixes_are_not_labels() -> None:
    # Weather 옛 서명 형식과 어휘 밖 값은 라벨이 아니다(기수가 열리지 않는다).
    assert cause_prefix_of("[ForestParseError:envelope] totalCount=40") is None
    assert cause_prefix_of("[KrexSchemaDriftError:ENVELOPE_DRIFT] x") is None
    assert cause_prefix_of("[made_up_label] x") is None
    assert cause_prefix_of("[timeout]x") is None
    assert cause_prefix_of(" [timeout] x") is None
    extended = DEFAULT_LABELER.extend(labels=["made_up_label"])
    assert extended.prefix_of("[made_up_label] x") == "made_up_label"


def test_failing_cause() -> None:
    assert failing_cause("[http_5xx] boom") == "http_5xx"
    assert failing_cause("[http_5xx] boom", partial=True) == "partial"
    assert failing_cause("legacy text") == "unclassified"
    assert failing_cause(None) == "unclassified"


# ── 속성(property) 시험: 어휘·길이·기수 ─────────────────────────────────


class _Hostile(Exception):
    """속성 접근이 터지는 예외 — 판정이 원래 실패를 가리면 안 된다."""

    def __getattribute__(self, name: str) -> Any:
        if name in {"failure_kind", "status_code", "code", "result_code", "sqlstate", "orig",
                    "retryable", "response", "http_status", "pgcode", "status", "reason",
                    "__cause__", "exceptions"}:
            raise RuntimeError("boom")
        return super().__getattribute__(name)


class _EvilStr(str):
    """비교·hash를 속이는 str 하위 클래스 — 어휘 검사를 통과하면 자유 문구가 샌다."""

    def __eq__(self, other: object) -> bool:
        return True

    def __hash__(self) -> int:
        return hash("timeout")


_KINDS = [*DEFAULT_KIND_LABELS, "mystery", "", " ", None, 3, "parse\x00", "Ｐａｒｓｅ"]
_ATTRS = ("failure_kind", "status_code", "http_status", "code", "result_code", "sqlstate",
          "pgcode", "retryable")


def _random_text(rng: random.Random) -> str:
    alphabet = string.printable + "가나다‍\U0001f600"
    return "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 60)))


def _random_exception(rng: random.Random, depth: int = 0) -> BaseException:
    roll = rng.random()
    if depth < 3 and roll < 0.1:
        members = [_random_exception(rng, depth + 1) for _ in range(rng.randint(1, 4))]
        members *= rng.choice([1, 1, 8])  # 같은 하위 예외를 여러 번(비용 상한)
        if all(isinstance(member, Exception) for member in members):
            return ExceptionGroup("g", members)  # type: ignore[arg-type]
        return BaseExceptionGroup("g", members)
    if roll < 0.15:
        return _Hostile(_random_text(rng))
    if roll < 0.25:
        return rng.choice(
            [httpx.ReadTimeout("t"), httpx.ConnectError("c"), _status_error(rng.randint(400, 599)),
             TimeoutError(), ConnectionResetError(), OSError(rng.randint(0, 200), "x"),
             asyncio.CancelledError(), ValueError(_random_text(rng))]
        )
    module = rng.choice(["krforest.exceptions", "pykma", "sqlalchemy.exc", "asyncpg", "x.y", ""])
    name = rng.choice(["E", "ForestParseError", "KrexSchemaDriftError", "OperationalError",
                       "Thing" + "".join(rng.choices(string.ascii_letters, k=8))])
    klass = type(name, (LibError,), {"__module__": module})
    attrs: dict[str, object] = {}
    for attribute in _ATTRS:
        if rng.random() < 0.3:
            attrs[attribute] = rng.choice(
                [_random_text(rng), rng.randint(-1, 1000), True, None, rng.choice(_KINDS),
                 rng.choice(["08006", "23505", "57014", "40001", "ZZZZZ"])]
            )
    exc: BaseException = klass(_random_text(rng), **attrs)
    if depth < 6 and rng.random() < 0.4:
        exc.__cause__ = _random_exception(rng, depth + 1)
    if depth < 6 and rng.random() < 0.2:
        exc.__context__ = _random_exception(rng, depth + 1)
    if rng.random() < 0.05:
        exc.__cause__ = exc  # 자기 순환
    return exc


def _random_labeler(rng: random.Random) -> CauseLabeler:
    extras = [f"app_{i}" for i in range(rng.randint(0, MAX_EXTRA_LABELS))]
    vocabulary = sorted(BUILTIN_CAUSE_LABELS | set(extras))
    outputs = [*vocabulary, "none", "NOT ok", _EvilStr("leak"), None, 7]
    picked = rng.choice(outputs)

    def rule(exc: BaseException) -> Any:
        if isinstance(exc, _Hostile):
            raise RuntimeError("rule bug")
        return picked

    return DEFAULT_LABELER.extend(
        labels=extras,
        type_labels={("pykma", "E"): rng.choice(vocabulary)} if rng.random() < 0.5 else None,
        kind_labels={"mystery": rng.choice(vocabulary)} if rng.random() < 0.5 else None,
        sqlstate_labels={"23": rng.choice(vocabulary)} if rng.random() < 0.3 else None,
        rules=[rule] if rng.random() < 0.3 else (),
    )


@pytest.mark.parametrize("seed", range(8))
def test_property_label_always_in_vocabulary(seed: int) -> None:
    rng = random.Random(seed)
    labelers = [DEFAULT_LABELER, *(_random_labeler(rng) for _ in range(4))]
    seen: set[str] = set()
    for _ in range(400):
        exc = _random_exception(rng)
        for labeler in labelers:
            started = time.perf_counter()
            label = labeler.label(exc)
            assert time.perf_counter() - started < 0.5
            assert type(label) is str
            assert label in labeler.causes
            assert label not in STATE_LABELS  # 예외에서는 상태 라벨이 나오지 않는다
            assert LABEL_PATTERN.fullmatch(label) and len(label) <= 32
            # 메시지와 무관하다: 같은 예외는 같은 라벨(결정적)
            assert labeler.label(exc) == label
            seen.add(label)
    assert len(seen) <= MAX_VOCABULARY


@pytest.mark.parametrize("seed", range(4))
def test_property_message_never_changes_the_label(seed: int) -> None:
    rng = random.Random(1000 + seed)
    for _ in range(300):
        kind = rng.choice(_KINDS)
        status = rng.choice([None, 200, 404, 429, 503])
        attrs = {"failure_kind": kind, "status_code": status}
        first = LibError(_random_text(rng), **attrs)
        second = LibError(_random_text(rng), **attrs)
        assert failure_cause_label(first) == failure_cause_label(second)


@pytest.mark.parametrize("seed", range(4))
def test_property_stored_prefix_is_bounded(seed: int) -> None:
    rng = random.Random(2000 + seed)
    labeler = DEFAULT_LABELER.extend(labels=["app_x"])
    for _ in range(2000):
        text = _random_text(rng)
        if rng.random() < 0.3:
            text = f"[{rng.choice(sorted(labeler.vocabulary) + ['Bad', 'x:y', ''])}] {text}"
        found = labeler.prefix_of(text)
        assert found is None or found in labeler.vocabulary
        assert labeler.failing_cause(text) in labeler.vocabulary


# ── 리뷰 회귀: 비용 상한·순서·적대적 입력 ───────────────────────────────


def _timed_label(exc: BaseException, labeler: CauseLabeler = DEFAULT_LABELER) -> str:
    started = time.perf_counter()
    label = labeler.label(exc)
    assert time.perf_counter() - started < 1.0, "판정이 예산 안에서 끝나야 한다"
    return label


def test_group_fan_out_and_cycles_are_bounded() -> None:
    leaf = ValueError()
    group: BaseException = leaf
    for _ in range(8):
        group = ExceptionGroup("g", [group] * 32)  # type: ignore[list-item]
    assert _timed_label(group) == "unknown"
    member = ValueError()
    cyclic = ExceptionGroup("g", [member] * 8)
    member.__cause__ = cyclic
    assert _timed_label(cyclic) == "unknown"
    wide = ExceptionGroup("g", [httpx.ReadTimeout(str(i)) for i in range(1000)])
    assert _timed_label(wide) == "timeout"
    labeler = DEFAULT_LABELER.extend(type_labels={("builtins", "ValueError"): "parse"})
    assert _timed_label(group, labeler) == "parse"


def test_cancellation_wins_over_context_quota() -> None:
    for cancel in (asyncio.CancelledError(), KeyboardInterrupt(), SystemExit(1)):
        cancel.__context__ = LibError(failure_kind="quota")
        assert failure_cause_label(cancel) == "canceled"


def test_drift_and_quota_beat_parent_declarations() -> None:
    parse = _in_module("krex", "KrexParseError")
    drift = type("KrexSchemaDriftError", (parse,), {"__module__": "krex.exceptions"})
    labeler = DEFAULT_LABELER.extend(type_labels={("krex", "KrexParseError"): "parse"})
    assert labeler.label(drift("d", code="SCHEMA_DRIFT")) == "schema_drift"
    assert labeler.label(parse("p")) == "parse"
    module = LibError.__module__.split(".", 1)[0]
    quota_parent = DEFAULT_LABELER.extend(type_labels={(module, "LibError"): "parse"})
    assert quota_parent.label(LibError(failure_kind="timeout")) == "parse"
    assert quota_parent.label(LibError(failure_kind="quota")) == "quota"


def test_outer_signal_beats_inner_declaration() -> None:
    inner = _in_module("pykrex", "KrexError")
    labeler = DEFAULT_LABELER.extend(type_labels={("pykrex", "KrexError"): "parse"})
    assert labeler.label(_chained(httpx.ReadTimeout("t"), inner())) == "timeout"
    assert labeler.label(_chained(RuntimeError("w"), inner())) == "parse"
    # 같은 예외에서는 선언이 그 예외의 HTTP 상태보다 먼저다(UpstreamBlocked 403 ≠ 인증 실패).
    blocked = _in_module("kortravelweather", "UpstreamBlocked", RuntimeError)
    weather = DEFAULT_LABELER.extend(
        labels=["upstream_blocked"],
        type_labels={("kortravelweather", "UpstreamBlocked"): "upstream_blocked"},
    )
    exc = blocked("blocked")
    exc.failure_kind, exc.http_status = "upstream_blocked", 403  # type: ignore[attr-defined]
    assert weather.label(exc) == "upstream_blocked"
    assert DEFAULT_LABELER.label(exc) == "auth"
    # 그룹 안에서도 같은 규칙이다.
    assert labeler.label(ExceptionGroup("g", [_chained(RuntimeError("w"), inner())])) == "parse"


def test_one_bad_link_does_not_spoil_the_answer() -> None:
    class BadCode(Exception):
        @property
        def result_code(self) -> object:
            raise RuntimeError("boom")

    outer = TimeoutError()
    outer.__context__ = BadCode()
    assert failure_cause_label(outer) == "timeout"
    weird = type("Weird", (Exception,), {})
    weird.__module__ = None  # type: ignore[assignment]
    chained = _chained(TimeoutError(), weird())
    labeler = DEFAULT_LABELER.extend(type_labels={("m", "E"): "parse"})
    assert labeler.label(chained) == "timeout"
    assert labeler.label(_chained(RuntimeError("w"), _chained(weird(), httpx.ReadTimeout("t")))) \
        == "timeout"


def test_rules() -> None:
    labeler = DEFAULT_LABELER.extend(
        labels=["maintenance"],
        rules=[lambda exc: "maintenance" if "점검" in str(exc) else None],
    )
    assert labeler.label(RuntimeError("시스템 점검 중")) == "maintenance"
    assert labeler.label(RuntimeError("x")) == "unknown"
    bad = DEFAULT_LABELER.extend(rules=[lambda exc: "not_registered"])
    assert bad.label(RuntimeError("x")) == "unknown"
    state = DEFAULT_LABELER.extend(rules=[lambda exc: "none"])
    assert state.label(RuntimeError("x")) == "unknown"  # 상태 라벨은 원인이 아니다
    evil = DEFAULT_LABELER.extend(rules=[lambda exc: _EvilStr("SECRET https://x?key=abc")])
    label = evil.label(RuntimeError("x"))
    assert type(label) is str and label == "unknown" and "SECRET" not in label

    def raising(exc: BaseException) -> str:
        raise ValueError("rule bug")

    def cancelling(exc: BaseException) -> str:
        raise asyncio.CancelledError

    assert DEFAULT_LABELER.extend(rules=[raising, cancelling]).label(TimeoutError()) == "timeout"

    def interrupting(exc: BaseException) -> str:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):  # 진짜 중단 신호는 삼키지 않는다
        DEFAULT_LABELER.extend(rules=[interrupting]).label(TimeoutError())
    assert labeler.extend(rules=labeler.rules).rules == labeler.rules  # 같은 함수는 멱등
    with pytest.raises(ValueError):
        DEFAULT_LABELER.extend(rules=raising)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        DEFAULT_LABELER.extend(rules=[1])  # type: ignore[list-item]
    with pytest.raises(ValueError):
        DEFAULT_LABELER.extend(rules=[(lambda e: None) for _ in range(17)])


def test_str_subclasses_are_rejected_in_declarations() -> None:
    with pytest.raises(ValueError):
        DEFAULT_LABELER.extend(labels=[_EvilStr("leak")])
    with pytest.raises(ValueError):
        DEFAULT_LABELER.extend(type_labels={("builtins", "ValueError"): _EvilStr("LEAKED")})
    with pytest.raises(ValueError):
        with_cause_prefix(_EvilStr("LEAK"), "m")
    with pytest.raises(ValueError):
        DEFAULT_LABELER.extend(type_labels={("httpx.x", "Foo"): "parse"})  # 점 있는 모듈
    with pytest.raises(ValueError):
        DEFAULT_LABELER.extend(type_labels={("m", "Foo Bar"): "parse"})
    with pytest.raises(ValueError):
        DEFAULT_LABELER.extend(labels="timeout_x")  # 문자열 하나


def test_more_transport_shapes() -> None:
    import socket
    import urllib.error

    assert failure_cause_label(socket.gaierror(-2, "Name or service not known")) == "network"
    assert failure_cause_label(OSError(errno.EHOSTDOWN, "down")) == "network"
    assert failure_cause_label(
        urllib.error.URLError(socket.gaierror(-2, "x"))
    ) == "network"
    http_error = urllib.error.HTTPError("https://x", 503, "unavailable", {}, None)  # type: ignore[arg-type]
    assert failure_cause_label(http_error) == "http_5xx"
    assert failure_cause_label(SystemExit(0)) == "canceled"
    # `status` 속성은 HTTP 상태로 읽지 않는다(provider_errors와 같게) — urllib HTTPError만 `code`.
    assert failure_cause_label(LibError(status=503)) == "unknown"
    # URLError reason 순환은 깊이 상한에서 멈춘다.
    first = urllib.error.URLError("a")
    second = urllib.error.URLError(first)
    first.reason = second  # type: ignore[attr-defined]
    assert _timed_label(second) == "unknown"
    wrapped = urllib.error.URLError(
        urllib.error.HTTPError("https://x", 503, "unavailable", {}, None)  # type: ignore[arg-type]
    )
    assert failure_cause_label(wrapped) == "http_5xx"
    # 표준 라이브러리 예외의 `code`는 원천 결과 코드가 아니다.
    stdlib_code = type("Err", (Exception,), {"__module__": "builtins"})("x")
    stdlib_code.code = "E1"  # type: ignore[attr-defined]
    assert failure_cause_label(stdlib_code) == "unknown"


def test_state_labels_are_not_storage_labels() -> None:
    for state in ("none", "partial", "unclassified"):
        with pytest.raises(ValueError):
            with_cause_prefix(state, "m")
        assert cause_prefix_of(f"[{state}] m") is None
        assert failing_cause(f"[{state}] m") == "unclassified"


def test_legacy_prefix() -> None:
    def legacy(signature: str) -> str | None:
        name, _, kind = signature.partition(":")
        if name.endswith("SchemaDriftError"):
            return "schema_drift"
        return {"envelope": "parse"}.get(kind)

    labeler = DEFAULT_LABELER.extend(legacy_prefix=legacy)
    assert labeler.prefix_of("[ForestSchemaDriftError:schema_drift] x") == "schema_drift"
    assert labeler.prefix_of("[ForestParseError:envelope] x") == "parse"
    assert labeler.prefix_of("[ValueError] x") is None
    assert labeler.failing_cause("[ValueError] x") == "unclassified"
    assert labeler.prefix_of("[timeout] x") == "timeout"  # 새 형식이 먼저
    # 새 형식 태그는 옛 해석으로 넘기지 않는다(상태 라벨이 원인으로 바뀌지 않게).
    always = DEFAULT_LABELER.extend(legacy_prefix=lambda sig: "timeout")
    assert always.prefix_of("[none] m") is None
    assert always.prefix_of("[Old:x] m") == "timeout"
    assert always.prefix_of("[gaierror] m") == "timeout"  # 소문자 옛 서명도 옛 해석으로
    assert DEFAULT_LABELER.prefix_of("[gaierror] m") is None
    leaky = DEFAULT_LABELER.extend(legacy_prefix=lambda sig: sig)
    assert leaky.prefix_of("[SomeSecret] x") is None  # 원인 라벨이 아닌 값은 버린다
    assert leaky.prefix_of("[timeout_x] x") is None
    boom = DEFAULT_LABELER.extend(legacy_prefix=lambda sig: 1 / 0)  # type: ignore[arg-type,return-value]
    assert boom.prefix_of("[Old] x") is None
    assert DEFAULT_LABELER.prefix_of("[ForestSchemaDriftError:schema_drift] x") is None
    with pytest.raises(ValueError):
        DEFAULT_LABELER.extend(legacy_prefix="nope")  # type: ignore[arg-type]


def test_labeler_identity_hash_and_pickle() -> None:
    import pickle

    labeler = DEFAULT_LABELER.extend(labels=["app_x"], type_labels={("m", "E"): "app_x"},
                                     sqlstate_labels={"57014": "timeout"})
    assert {labeler: 1}[labeler] == 1
    restored = pickle.loads(pickle.dumps(labeler))
    assert restored.declarations() == labeler.declarations()
    assert restored.label(_Driver("57014")) == "timeout"


def test_sqlstate_labels() -> None:
    labeler = DEFAULT_LABELER.extend(
        labels=["lock_timeout", "serialization"],
        sqlstate_labels={"55P03": "lock_timeout", "40": "serialization", "40P01": "db_transient"},
    )
    assert labeler.label(_Driver("55P03")) == "lock_timeout"
    assert labeler.label(_Driver("40001")) == "serialization"  # class 2자
    assert labeler.label(_Driver("40P01")) == "db_transient"  # 5자가 2자보다 먼저
    assert labeler.label(_Driver("23505")) == "db_error"
    for bad in ("5", "5700", "57p01", "570141"):
        with pytest.raises(ValueError):
            DEFAULT_LABELER.extend(sqlstate_labels={bad: "timeout"})
