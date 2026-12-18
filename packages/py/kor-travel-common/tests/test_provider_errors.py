# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""provider 실패 판정: 상태·lib 속성·전송 예외·선언 목록·한도·형식 변경·DB SQLSTATE."""

from __future__ import annotations

import errno
from datetime import UTC, datetime

import httpx
import pytest

from kortravelcommon.provider_errors import (
    DEFAULT_POLICY,
    ProviderErrorPolicy,
    Verdict,
    classify,
    find_schema_drift,
    is_transient,
    pg_verdict,
    retry_after,
)


def _status_error(status: int, headers: dict[str, str] | None = None) -> httpx.HTTPStatusError:
    request = httpx.Request("GET", "https://api.test/x")
    response = httpx.Response(status, headers=headers or {}, request=request)
    return httpx.HTTPStatusError("x", request=request, response=response)


class LibError(Exception):
    def __init__(self, msg: str = "", **attrs: object) -> None:
        super().__init__(msg)
        for key, value in attrs.items():
            setattr(self, key, value)


def _in_module(module: str, name: str, base: type = Exception) -> type:
    return type(name, (base,), {"__module__": module})


@pytest.mark.parametrize(
    ("status", "verdict"),
    [(408, Verdict.TRANSIENT), (429, Verdict.TRANSIENT), (503, Verdict.TRANSIENT),
     (501, Verdict.DETERMINISTIC), (404, Verdict.DETERMINISTIC), (401, Verdict.DETERMINISTIC)],
)
def test_http_status_wins(status: int, verdict: Verdict) -> None:
    assert classify(_status_error(status)) is verdict
    assert classify(LibError(status_code=status, retryable=True)) is verdict


def test_lib_attributes_and_transport_errors() -> None:
    assert classify(LibError(retryable=True)) is Verdict.TRANSIENT
    assert classify(LibError(retryable=False)) is Verdict.DETERMINISTIC
    assert classify(LibError(failure_kind="network")) is Verdict.TRANSIENT
    assert classify(LibError(failure_kind="parse")) is Verdict.DETERMINISTIC
    # 200 본문 결과 코드 오류의 status_code=200은 판정에 쓰지 않는다
    assert classify(LibError(status_code=200, failure_kind="server")) is Verdict.TRANSIENT
    assert classify(httpx.ConnectTimeout("t")) is Verdict.TRANSIENT
    assert classify(httpx.UnsupportedProtocol("ftp")) is Verdict.DETERMINISTIC
    assert classify(TimeoutError()) is Verdict.TRANSIENT
    assert classify(ValueError("unknown")) is Verdict.DETERMINISTIC  # fail-closed
    assert is_transient(ConnectionResetError()) is True


def test_explicit_cause_only_and_wrapper_classification_wins() -> None:
    wrapped = RuntimeError("wrapped")
    wrapped.__cause__ = httpx.ReadTimeout("t")
    assert classify(wrapped) is Verdict.TRANSIENT
    implicit = RuntimeError("other")
    implicit.__context__ = httpx.ReadTimeout("t")
    assert classify(implicit) is Verdict.DETERMINISTIC
    decided = LibError(retryable=False)
    decided.__cause__ = httpx.ReadTimeout("t")
    assert classify(decided) is Verdict.DETERMINISTIC


def test_cycle_does_not_hang() -> None:
    a, b = RuntimeError("a"), RuntimeError("b")
    a.__cause__, b.__cause__ = b, a
    a.__context__, b.__context__ = b, a
    assert classify(a) is Verdict.DETERMINISTIC


def test_policy_declarations_extend() -> None:
    server = _in_module("mois.errors", "MoisServerError")
    sub = type("Sub", (server,), {"__module__": "app"})
    meta = _in_module("datagokr.errors", "ApiErrorResponse")
    assert classify(server()) is Verdict.DETERMINISTIC
    policy = DEFAULT_POLICY.extend(
        transient_types=[("mois", "MoisServerError")],
        transient_result_codes={"datagokr": ("code", ["FILE_METADATA_CHANGED"])},
    )
    assert policy.classify(server()) is Verdict.TRANSIENT
    assert policy.classify(sub()) is Verdict.TRANSIENT  # MRO
    error = meta()
    error.code = "FILE_METADATA_CHANGED"
    assert policy.classify(error) is Verdict.TRANSIENT
    with pytest.raises(ValueError):
        policy.extend(transient_result_codes={"datagokr": ("result_code", ["X"])})
    with pytest.raises(ValueError):
        DEFAULT_POLICY.extend(quota_result_codes={"m": "a"}).extend(quota_result_codes={"m": "b"})


def test_quota_beats_transient_but_429_is_not_quota() -> None:
    assert classify(LibError(failure_kind="quota")) is Verdict.QUOTA
    assert classify(LibError(failure_kind="rate_limit", status_code=429)) is Verdict.TRANSIENT
    mois = _in_module("mois.errors", "MoisRequestError")
    policy = ProviderErrorPolicy(quota_result_codes={"mois": "result_code"})
    error = mois("x")
    error.result_code = "22"
    assert policy.classify(error) is Verdict.QUOTA
    assert classify(error) is Verdict.DETERMINISTIC  # 선언하지 않으면 모른다
    by_message = mois("LIMITED_NUMBER_OF_SERVICE_REQUESTS_EXCEEDS_ERROR")
    assert policy.classify(by_message) is Verdict.QUOTA
    # 일시 오류가 한도 소진을 감싸도(암묵 연쇄 포함) 한도가 이긴다
    outer = httpx.ReadTimeout("t")
    outer.__context__ = LibError(failure_kind="quota")
    assert classify(outer) is Verdict.QUOTA
    declared = _in_module("krex", "KrexQuotaExceededError")
    krex = ProviderErrorPolicy(quota_types=frozenset({("krex", "KrexQuotaExceededError")}))
    assert krex.classify(declared()) is Verdict.QUOTA


def test_schema_drift_in_groups_and_context() -> None:
    drift = _in_module("kma", "KmaSchemaDriftError")()
    drift.retryable = False
    group = ExceptionGroup("many", [ValueError("x"), drift])
    outer = RuntimeError("outer")
    outer.__context__ = group
    assert find_schema_drift(outer) is drift
    assert classify(outer) is Verdict.SCHEMA_DRIFT
    coded = LibError(retryable=False, result_code="SCHEMA_DRIFT")
    assert classify(coded) is Verdict.SCHEMA_DRIFT
    # 결과 코드는 retryable과 무관하게 형식 변경이다(Map 원식)
    assert find_schema_drift(LibError(retryable=True, result_code="SCHEMA_DRIFT")) is not None
    assert not Verdict.SCHEMA_DRIFT.retryable and Verdict.TRANSIENT.retryable


def test_retry_after_from_header_attribute_and_cause() -> None:
    assert retry_after(_status_error(429, {"Retry-After": "7"})) == 7
    now = datetime(2026, 12, 17, 0, 0, 0, tzinfo=UTC)
    dated = _status_error(503, {"Retry-After": "Thu, 17 Dec 2026 00:00:30 GMT"})
    assert retry_after(dated, now=now) == 30
    assert retry_after(LibError(retry_after=2.5)) == 2.5
    wrapper = RuntimeError("w")
    wrapper.__cause__ = LibError(retry_after_seconds=4)
    assert retry_after(wrapper) == 4
    assert retry_after(LibError(retry_after="nan")) is None
    assert retry_after(LibError(retry_after=-1)) is None
    assert retry_after(ValueError()) is None


class PgDriverError(Exception):
    def __init__(self, sqlstate: str) -> None:
        super().__init__(sqlstate)
        self.sqlstate = sqlstate


def _sqlalchemy_like(name: str, orig: BaseException | None = None) -> BaseException:
    error = _in_module("sqlalchemy.exc", name)("db")
    error.orig = orig
    return error


@pytest.mark.parametrize(
    ("code", "extra", "verdict"),
    [("08006", (), Verdict.TRANSIENT), ("40P01", (), Verdict.TRANSIENT),
     ("55P03", (), Verdict.TRANSIENT), ("23505", (), Verdict.DETERMINISTIC),
     ("42P01", (), Verdict.DETERMINISTIC), ("57014", (), None),
     ("57014", ("57014",), Verdict.TRANSIENT), ("53300", ("53",), Verdict.TRANSIENT),
     ("XX000", (), None), ("bogus", (), None),
     # pg_errors 정본 표(web.db_errors와 같다): 접속 수 초과는 일시, protocol 위반은 판정 없음.
     ("53300", (), Verdict.TRANSIENT), ("08P01", (), None), ("57P03", (), Verdict.TRANSIENT)],
)
def test_pg_verdict_sqlstate(code: str, extra: tuple, verdict: Verdict | None) -> None:
    error = _sqlalchemy_like("DBAPIError", PgDriverError(code))
    assert pg_verdict(error, also_transient=extra) is verdict


def test_pg_verdict_without_sqlstate() -> None:
    assert pg_verdict(_sqlalchemy_like("OperationalError")) is Verdict.TRANSIENT
    invalidated = _sqlalchemy_like("DBAPIError")
    invalidated.connection_invalidated = True
    assert pg_verdict(invalidated) is Verdict.TRANSIENT
    assert pg_verdict(OSError(errno.ENOENT, "x")) is None
    assert pg_verdict(ValueError()) is None
    pending = _sqlalchemy_like("PendingRollbackError")
    pending.__context__ = _sqlalchemy_like("DBAPIError", PgDriverError("40001"))
    assert pg_verdict(pending) is Verdict.TRANSIENT


def test_schema_drift_without_retryable_attribute_and_result_code() -> None:
    no_attr = _in_module("datagokr.exceptions", "SchemaDriftError")()
    assert find_schema_drift(no_attr) is no_attr
    assert classify(no_attr) is Verdict.SCHEMA_DRIFT
    retryable = _in_module("x", "XSchemaDriftError")()
    retryable.retryable = True
    assert find_schema_drift(retryable) is None
    coded = LibError(result_code="SCHEMA_DRIFT")  # retryable 없이도 결과 코드면 형식 변경
    assert classify(coded) is Verdict.SCHEMA_DRIFT


def test_hostile_attributes_do_not_escape_classification() -> None:
    class Hostile(Exception):
        retryable = property(lambda self: 1 / 0)
        failure_kind = property(lambda self: 1 / 0)
        status_code = property(lambda self: 1 / 0)

        def __str__(self) -> str:
            raise RuntimeError("str")

    assert classify(Hostile()) is Verdict.DETERMINISTIC
    wrapped = RuntimeError("w")
    wrapped.__cause__ = Hostile()
    assert classify(wrapped) is Verdict.DETERMINISTIC
    mod = _in_module("mois.errors", "MoisRequestError", Hostile)
    policy = ProviderErrorPolicy(quota_result_codes={"mois": "result_code"})
    assert policy.classify(mod()) is Verdict.DETERMINISTIC
    assert retry_after(Hostile()) is None


def test_pg_verdict_pool_timeout_and_errno() -> None:
    assert pg_verdict(_sqlalchemy_like("TimeoutError")) is Verdict.TRANSIENT
    assert pg_verdict(OSError(errno.ENETUNREACH, "x")) is Verdict.TRANSIENT
    assert pg_verdict(OSError(errno.EHOSTUNREACH, "x")) is Verdict.TRANSIENT
    pending = _sqlalchemy_like("PendingRollbackError")
    pending.__context__ = OSError(errno.ETIMEDOUT, "x")
    assert pg_verdict(pending) is Verdict.TRANSIENT


def test_pg_sqlstate_tables_are_shared_with_web_db_errors() -> None:
    from kortravelcommon import pg_errors, provider_errors

    assert provider_errors.TRANSIENT_SQLSTATES == (
        pg_errors.CONNECTION_LOSS_SQLSTATES | pg_errors.RETRYABLE_CONTENTION_SQLSTATES
    )
    assert pg_errors.is_transient_sqlstate("08006")
    assert not pg_errors.is_transient_sqlstate("08P01")
    assert not pg_errors.is_transient_sqlstate("57014")
    assert pg_errors.is_transient_sqlstate("57014", statement_timeout=True)
    assert not pg_errors.is_transient_sqlstate(None)
    assert not pg_errors.is_transient_sqlstate("bogus")
    try:
        from kortravelcommon.web import db_errors
    except ImportError:  # pragma: no cover - sqlalchemy 없음
        return
    assert db_errors.CONNECTION_LOSS_SQLSTATES is pg_errors.CONNECTION_LOSS_SQLSTATES
    assert db_errors.CONTENTION_SQLSTATES == frozenset({"57014", "55P03", "40P01", "40001"})
