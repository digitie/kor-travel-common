# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""problem 본문·Retry-After와 일시 DB 오류 분류."""

from __future__ import annotations

import pytest

pytest.importorskip("fastapi")

from fastapi import FastAPI, HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.exc import DBAPIError, OperationalError, ProgrammingError  # noqa: E402
from sqlalchemy.exc import TimeoutError as PoolTimeoutError  # noqa: E402

from kortravelcommon.web.db_errors import (  # noqa: E402
    is_connection_loss,
    is_transient_db_error,
    sqlstate,
    transient_cause,
)
from kortravelcommon.web.problems import (  # noqa: E402
    ProblemException,
    problem_body,
    problem_exception_handler,
    retry_after_seconds,
    unavailable,
)


class _Driver(Exception):
    def __init__(self, message: str = "driver", sqlstate: str | None = None) -> None:
        super().__init__(message)
        self.sqlstate = sqlstate


def _db(cls: type[DBAPIError], state: str | None, *, message: str = "x", invalidated=False):
    orig = _Driver(message, state)
    return cls("SELECT secret", {"p": 1}, orig, connection_invalidated=invalidated)


def test_problem_body_without_code_is_unchanged_and_extra_cannot_override() -> None:
    assert problem_body(status=503, detail="d", instance="/x") == {
        "type": "about:blank", "title": "Service Unavailable", "status": 503, "detail": "d",
        "instance": "/x",
    }
    assert problem_body(status=503, detail="d", instance="/x", code="BUSY")["code"] == "BUSY"
    with pytest.raises(ValueError):
        problem_body(status=503, detail="d", instance="/x", extra={"status": 200})
    with pytest.raises(ValueError):
        problem_body(status=503, detail="d", instance="/x", extra={"code": "X"})


@pytest.mark.parametrize(
    ("value", "expected"), [(0, 1), (-5, 1), (0.2, 1), (1.0, 1), (1.2, 2), (15, 15)]
)
def test_retry_after_is_positive_integer(value: float, expected: int) -> None:
    assert retry_after_seconds(value) == expected


def test_problem_exception_handler_renders_code_and_retry_after() -> None:
    app = FastAPI()
    app.add_exception_handler(HTTPException, problem_exception_handler)

    @app.get("/busy")
    async def busy() -> None:
        raise unavailable("EXPORT_BUSY", "잠시 뒤", retry_after=9.5)

    @app.get("/plain")
    async def plain() -> None:
        raise HTTPException(404, "없음")

    @app.get("/nm")
    async def not_modified() -> None:
        raise HTTPException(304, headers={"ETag": 'W/"x"'})

    @app.get("/odd")
    async def odd() -> None:
        raise HTTPException(499, "client closed")

    client = TestClient(app)
    response = client.get("/busy")
    assert response.status_code == 503
    assert response.headers["content-type"] == "application/problem+json"
    assert response.headers["retry-after"] == "10"
    assert response.json() == {
        "type": "about:blank", "title": "Service Unavailable", "status": 503, "detail": "잠시 뒤",
        "instance": "/busy", "code": "EXPORT_BUSY",
    }
    plain_body = client.get("/plain").json()
    assert client.get("/nm").status_code == 304 and client.get("/nm").content == b""
    odd_response = client.get("/odd")
    assert odd_response.status_code == 499 and odd_response.json()["title"] == "Error"
    assert "code" not in plain_body and plain_body["detail"] == "없음"


def test_problem_exception_keeps_caller_headers() -> None:
    exc = ProblemException(429, "x", code="RATE", retry_after=3, headers={"X-A": "1"})
    assert exc.headers == {"X-A": "1", "Retry-After": "3"}
    assert (exc.code, exc.retry_after) == ("RATE", 3)


@pytest.mark.parametrize("state", ["08006", "08001", "57P01", "57P02", "57P03", "53300"])
def test_connection_loss_states_are_transient(state: str) -> None:
    exc = _db(DBAPIError, state)
    assert is_connection_loss(exc)
    assert is_transient_db_error(exc, contention=False)


def test_protocol_violation_is_not_transient_even_if_invalidated() -> None:
    assert not is_transient_db_error(_db(DBAPIError, "08P01", invalidated=True))


@pytest.mark.parametrize("state", ["57014", "55P03", "40P01", "40001"])
def test_contention_is_opt_out(state: str) -> None:
    exc = _db(DBAPIError, state)
    assert is_transient_db_error(exc)
    assert not is_transient_db_error(exc, contention=False)


def test_operational_error_without_state_uses_permanent_markers() -> None:
    assert is_transient_db_error(_db(OperationalError, None, message="connection refused"))
    assert not is_transient_db_error(
        _db(OperationalError, None, message='password authentication failed for user "x"')
    )
    assert not is_transient_db_error(_db(ProgrammingError, "42P01"))
    assert is_transient_db_error(_db(ProgrammingError, None, invalidated=True))


def test_pool_timeout_and_app_types() -> None:
    class DatabaseConnectError(ConnectionError):
        pass

    assert is_transient_db_error(PoolTimeoutError("pool"))
    assert not is_transient_db_error(DatabaseConnectError())
    assert is_transient_db_error(DatabaseConnectError(), extra_types=(DatabaseConnectError,))
    assert not is_transient_db_error(RuntimeError("x"))


def test_sqlstate_ignores_implicit_context() -> None:
    exc = _db(DBAPIError, None)
    try:
        try:
            raise _Driver("other", "57P01")
        except _Driver:
            raise exc from None
    except DBAPIError as caught:
        assert sqlstate(caught) is None
    exc.orig.__cause__ = _Driver("cause", "40001")  # asyncpg adapter → 원래 asyncpg 예외
    assert sqlstate(exc) == "40001"
    assert sqlstate(_db(DBAPIError, "not-a-state")) is None


def test_transient_cause_hides_messages() -> None:
    cause = transient_cause(_db(OperationalError, "08006", message="host=198.51.100.1 password=x"))
    assert cause == "_Driver"
    wrapped = RuntimeError("dsn")
    wrapped.__cause__ = ConnectionRefusedError(111, "refused 198.51.100.1")
    assert transient_cause(wrapped) == "ConnectionRefusedError(errno=111)"
