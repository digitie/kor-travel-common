# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""실패 원인 라벨: 신호별 판정·확장 검증·저장 태그·어휘/기수 속성 시험."""

from __future__ import annotations

import asyncio
import errno
import json
import random
import string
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
    assert first.extend(type_labels={("m", "E"): "parse"}) == first  # 같은 선언은 멱등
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
                    "retryable", "response", "http_status", "pgcode"}:
            raise RuntimeError("boom")
        return super().__getattribute__(name)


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
    return DEFAULT_LABELER.extend(
        labels=extras,
        type_labels={("pykma", "E"): rng.choice(vocabulary)} if rng.random() < 0.5 else None,
        kind_labels={"mystery": rng.choice(vocabulary)} if rng.random() < 0.5 else None,
    )


@pytest.mark.parametrize("seed", range(8))
def test_property_label_always_in_vocabulary(seed: int) -> None:
    rng = random.Random(seed)
    labelers = [DEFAULT_LABELER, *(_random_labeler(rng) for _ in range(4))]
    seen: set[str] = set()
    for _ in range(400):
        exc = _random_exception(rng)
        for labeler in labelers:
            label = labeler.label(exc)
            assert label in labeler.vocabulary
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
