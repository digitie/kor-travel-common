# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""역할 형식 오류 보고 라우터(web.admin_roles_issues): 검사 순서·Origin·본문·상한·로그 비반사."""

from __future__ import annotations

import json
import logging
import sys
from typing import Any

import pytest
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from kortravelcommon.admin_roles import ADMIN_ROLES_ISSUES
from kortravelcommon.web.admin_roles_issues import (
    ERROR_ORIGIN_NOT_ALLOWED,
    ERROR_REPORT_INVALID,
    ERROR_SUBJECT_REQUIRED,
    MAX_REPORT_BYTES,
    MAX_REPORT_ENTRIES,
    AdminRolesIssueLimiter,
    Admission,
    make_admin_roles_issue_router,
    parse_admin_roles_issue_report,
)

PATH = "/auth/me/roles-issues"
WEB = "https://web.example.com"


class Harness:
    def __init__(self, **overrides: Any) -> None:
        self.guard_calls = 0
        self.reports: list[tuple[str, ...]] = []
        self.drops: list[int] = []
        self.origins: list[Any] = overrides.pop("origins", [WEB])

        async def guard(request: Request) -> Any:
            self.guard_calls += 1
            subject = request.headers.get("x-subject")
            if not subject:
                raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
            return subject

        kwargs: dict[str, Any] = {
            "path": PATH,
            "operation_id": "report_admin_roles_issues",
            "subject_guard": guard,
            "allowed_origins": lambda: self.origins,
            "on_report": self.reports.append,
            "on_dropped": self.drops.append,
        }
        kwargs.update(overrides)
        self.app = FastAPI()
        self.app.include_router(make_admin_roles_issue_router(**kwargs))
        self.client = TestClient(self.app)

    def post(self, body: Any = None, *, origin: str | None = WEB, subject: str | None = "u1",
             raw: bytes | None = None, headers: dict[str, str] | None = None) -> Any:
        merged = {"content-type": "text/plain;charset=UTF-8"}
        if origin is not None:
            merged["origin"] = origin
        if subject is not None:
            merged["x-subject"] = subject
        merged.update(headers or {})
        content = raw if raw is not None else json.dumps(body).encode()
        return self.client.post(PATH, content=content, headers=merged)


def test_accepts_known_issues_with_beacon_text_plain_and_no_store() -> None:
    h = Harness()
    response = h.post({"issues": ["unknown-role", "missing", "missing"], "who": "x", "status": "malformed"})
    assert response.status_code == 204
    assert response.content == b""
    assert response.headers["cache-control"] == "no-store"
    assert h.reports == [("missing", "unknown-role")]  # 어휘 순서, 중복 접힘, 여분 키 무시
    assert h.drops == []


def test_body_limit_512_accepted_513_rejected_including_lying_content_length() -> None:
    h = Harness()

    def frame(pad: int) -> bytes:
        return json.dumps({"issues": ["missing"], "pad": "x" * pad}, separators=(",", ":")).encode()

    fill = MAX_REPORT_BYTES - len(frame(0))
    assert len(frame(fill)) == 512
    assert h.post(raw=frame(fill)).status_code == 204
    over = h.post(raw=frame(fill + 1), subject="u2")
    assert over.status_code == 400
    # 작게 속인 선언 길이는 실제 바이트로 거절, 크게 선언한 경우는 읽기 전에 거절, 숫자가 아니면 거절
    assert h.post(raw=frame(600), subject="u3", headers={"content-length": "10"}).status_code == 400
    assert h.post(raw=b'{"issues":["not-array"]}', subject="u4", headers={"content-length": "99999"}).status_code == 400
    assert h.post(raw=b'{"issues":["not-array"]}', subject="u5", headers={"content-length": "abc"}).status_code == 400
    assert h.post(raw=b'{"issues":["not-array"]}', subject="u6", headers={"content-length": "-1"}).status_code == 400
    assert h.reports == [("missing",)]


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"{",
        b"null",
        b"[]",
        b'"x"',
        b'{"issues":[]}',
        b'{"issues":"missing"}',
        b'{"issues":[1]}',
        b'{"issues":[null]}',
        b'{"issues":["Missing"]}',
        b'{"issues":["missing "]}',
        b'{"issues":["a_b"]}',
        b'{"issues":["__proto__"]}',
        b'{"issues":["' + b"a" * 33 + b'"]}',
        b'{"issues":["\xff"]}',
        b"[" * 400,
        json.dumps({"issues": ["missing"] * (MAX_REPORT_ENTRIES + 1)}).encode(),
    ],
)
def test_malformed_reports_are_400_without_echo(raw: bytes) -> None:
    h = Harness()
    response = h.post(raw=raw)
    assert response.status_code == 400
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == ERROR_REPORT_INVALID
    assert raw.decode("latin-1") not in response.text or len(raw) <= 2  # 입력을 되돌려 주지 않는다
    assert h.reports == [] and h.drops == []


def test_unknown_well_formed_values_drop_only_that_entry() -> None:
    h = Harness()
    assert h.post({"issues": ["unknown-role", "future-kind"]}).status_code == 204
    assert h.reports == [("unknown-role",)]
    assert h.drops == [1]
    assert h.post({"issues": ["another-future", "future-kind"]}, subject="u2").status_code == 204
    assert h.reports == [("unknown-role",)]
    assert h.drops == [1, 2]


@pytest.mark.parametrize(
    "origin",
    [
        None,
        "",
        "null",
        "*",
        "https://evil.example",
        "https://web.example.com/",
        "https://web.example.com/path",
        "https://WEB.example.com",
        "https://web.example.com:443",
        "http://web.example.com",
        "https://web.example.com.evil.example",
        "https://web.example.com@evil.example",
    ],
)
def test_origin_must_be_exactly_an_allowed_origin_before_the_guard_runs(origin: str | None) -> None:
    h = Harness()
    response = h.post({"issues": ["missing"]}, origin=origin)
    assert response.status_code == 403
    assert response.json()["code"] == ERROR_ORIGIN_NOT_ALLOWED
    assert response.headers["cache-control"] == "no-store"
    assert h.guard_calls == 0  # 인증·DB 의존은 허용되지 않은 Origin에서 실행되지 않는다
    assert h.reports == [] and h.drops == []


def test_two_origin_headers_are_rejected() -> None:
    h = Harness()
    response = h.client.post(
        PATH, content=b'{"issues":["missing"]}',
        headers=[("origin", WEB), ("origin", WEB), ("x-subject", "u1")],
    )
    assert response.status_code == 403
    assert h.guard_calls == 0


def test_cross_site_text_plain_form_post_is_rejected() -> None:
    h = Harness()
    # <form method=post enctype="text/plain">는 브라우저가 Origin을 붙인다 — 다른 사이트의 Origin이라 거절된다.
    response = h.client.post(
        PATH, content=b'{"issues":["missing"],"x":"="}',
        headers={"origin": "https://evil.example", "content-type": "text/plain", "x-subject": "u1"},
    )
    assert response.status_code == 403
    assert h.guard_calls == 0 and h.reports == []


def test_allowed_origin_list_is_normalized_and_garbage_entries_are_skipped() -> None:
    h = Harness(origins=["*", "null", "https://web.example.com/path", 5, None, "https://Web.Example.com:443/"])
    assert h.post({"issues": ["missing"]}).status_code == 204
    assert h.post({"issues": ["missing"]}, origin="*", subject="u2").status_code == 403
    only_garbage = Harness(origins=["*", "null", "", "https://x.example.com/p"])
    assert only_garbage.post({"issues": ["missing"]}).status_code == 403


def test_http_dev_origin_is_allowed_when_configured_and_allowlist_errors_fail_closed() -> None:
    dev = Harness(origins=["http://localhost:3000"])
    assert dev.post({"issues": ["missing"]}, origin="http://localhost:3000").status_code == 204

    def boom() -> list[str]:
        raise RuntimeError("settings unavailable")

    broken = Harness(allowed_origins=boom)
    assert broken.post({"issues": ["missing"]}).status_code == 403
    assert broken.guard_calls == 0


def test_subject_guard_refusals_are_not_counted_or_dropped() -> None:
    h = Harness()
    response = h.post({"issues": ["missing"]}, subject=None)
    assert response.status_code == 401
    assert h.guard_calls == 1
    assert h.reports == [] and h.drops == []
    custom = Harness(subject_guard=lambda: "")
    assert custom.post({"issues": ["missing"]}).status_code == 401
    assert custom.reports == [] and custom.drops == []
    non_str = Harness(subject_guard=lambda: 5)
    assert non_str.post({"issues": ["missing"]}).status_code == 401


def test_custom_error_renderer_shapes_all_own_refusals() -> None:
    def render(status: int, code: str, message: str) -> JSONResponse:
        return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)

    h = Harness(render_error=render)
    forbidden = h.post({"issues": ["missing"]}, origin="https://evil.example")
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == ERROR_ORIGIN_NOT_ALLOWED
    assert forbidden.headers["cache-control"] == "no-store"
    invalid = h.post(raw=b"{")
    assert invalid.status_code == 400 and invalid.json()["error"]["code"] == ERROR_REPORT_INVALID
    custom = Harness(subject_guard=lambda: "", render_error=render)
    assert custom.post({"issues": ["missing"]}).json()["error"]["code"] == ERROR_SUBJECT_REQUIRED


def test_openapi_pins_path_operation_id_and_has_no_422() -> None:
    h = Harness(tags=["auth"])
    spec = h.app.openapi()
    operation = spec["paths"][PATH]["post"]
    assert operation["operationId"] == "report_admin_roles_issues"
    assert operation["tags"] == ["auth"]
    assert "204" in operation["responses"] and "422" not in operation["responses"]
    assert "requestBody" not in operation


def test_router_prefix_keeps_the_origin_guard() -> None:
    h = Harness()
    app = FastAPI()
    app.include_router(
        make_admin_roles_issue_router(
            path="/me/roles-issues", operation_id="x", subject_guard=lambda: "u",
            allowed_origins=lambda: [WEB], on_report=h.reports.append,
        ),
        prefix="/auth",
    )
    client = TestClient(app)
    assert client.post("/auth/me/roles-issues", content=b'{"issues":["missing"]}', headers={"origin": "https://e.example"}).status_code == 403
    assert client.post("/auth/me/roles-issues", content=b'{"issues":["missing"]}', headers={"origin": WEB}).status_code == 204


@pytest.mark.parametrize(
    "kwargs",
    [
        {"path": "no-slash"},
        {"path": "//double"},
        {"operation_id": ""},
        {"subject_guard": None},
        {"allowed_origins": "https://x"},
        {"on_report": None},
    ],
)
def test_factory_rejects_bad_configuration(kwargs: dict[str, Any]) -> None:
    base: dict[str, Any] = {
        "path": PATH, "operation_id": "op", "subject_guard": lambda: "u",
        "allowed_origins": lambda: [WEB], "on_report": lambda issues: None,
    }
    base.update(kwargs)
    with pytest.raises((ValueError, TypeError)):
        make_admin_roles_issue_router(**base)


def test_sink_failures_do_not_break_the_response_and_log_no_request_data(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def broken(_: Any) -> None:
        raise RuntimeError("sink down")

    h = Harness(on_report=broken, on_dropped=broken)
    with caplog.at_level(logging.DEBUG):
        assert h.post({"issues": ["missing", "future-kind"]}).status_code == 204
    assert any("sink failed" in record.getMessage() for record in caplog.records)


def test_hostile_request_values_are_never_logged(caplog: pytest.LogCaptureFixture) -> None:
    h = Harness()
    markers = ("ORIGIN-SECRET-9", "UA-SECRET-9", "BODY-SECRET-9", "SUBJECT-SECRET-9")
    with caplog.at_level(logging.DEBUG):
        h.post({"issues": ["missing"]}, origin=f"https://{markers[0]}.example", headers={"user-agent": markers[1]})
        h.post({"issues": ["missing"], "note": markers[2]}, headers={"user-agent": markers[1]})
        h.post(raw=markers[2].encode(), headers={"user-agent": markers[1]})
        h.post({"issues": [markers[2]]}, headers={"user-agent": markers[1]})
        h.post({"issues": ["future-kind"]}, subject=markers[3], headers={"user-agent": markers[1]})
    logged = "\n".join(f"{r.getMessage()} {r.exc_text or ''} {r.args}" for r in caplog.records)
    for marker in markers:
        assert marker not in logged


def test_limiter_integrates_per_subject_and_total_and_dedup() -> None:
    clock = [0.0]
    limiter = AdminRolesIssueLimiter(per_subject=2, total=3, now=lambda: clock[0])
    h = Harness(limiter=limiter)
    # 같은 (주체, 종류)는 조용히 한 번만, dropped도 아니다.
    assert h.post({"issues": ["missing"]}).status_code == 204
    assert h.post({"issues": ["missing"]}).status_code == 204
    assert h.reports == [("missing",)] and h.drops == []
    # 주체 상한 2건 → 세 번째 종류는 204 + dropped(1)
    h.post({"issues": ["not-array"]})
    h.post({"issues": ["too-many"]})
    assert h.reports == [("missing",), ("not-array",)]
    assert h.drops == [1]
    # 프로세스 상한 3건
    h.post({"issues": ["missing"]}, subject="u2")
    assert h.reports[-1] == ("missing",)
    h.post({"issues": ["missing"]}, subject="u3")
    assert h.drops == [1, 1]


def test_limiter_window_rollover_clock_backwards_and_dedup_expiry() -> None:
    clock = [1000.0]
    limiter = AdminRolesIssueLimiter(window_seconds=60, total=1, dedup_seconds=3600, now=lambda: clock[0])
    assert limiter.admit("a", ["missing"]) == Admission(("missing",), 0)
    assert limiter.admit("b", ["missing"]) == Admission((), 1)  # 프로세스 상한
    clock[0] = 1060.0
    assert limiter.admit("b", ["missing"]) == Admission(("missing",), 0)  # 새 창
    assert limiter.admit("a", ["missing"]) == Admission((), 0)  # 중복(1시간) — 조용히 건너뜀
    clock[0] = 10.0  # 단조 시계가 거꾸로: 창을 새로 열고 미래 기록은 만료로 본다
    assert limiter.admit("a", ["missing"]) == Admission(("missing",), 0)
    clock[0] = 10.0 + 3600.0
    assert limiter.admit("a", ["missing"]) == Admission(("missing",), 0)


def test_limiter_tables_are_bounded() -> None:
    limiter = AdminRolesIssueLimiter(total=100, per_subject=100, max_subjects=2, max_dedup=3, now=lambda: 0.0)
    assert limiter.admit("a", ["missing"]).accepted == ("missing",)
    assert limiter.admit("b", ["missing"]).accepted == ("missing",)
    assert limiter.admit("c", ["missing"]) == Admission((), 1)  # 주체 수 상한
    assert limiter.admit("a", ["not-array", "too-many"]) == Admission(("not-array",), 1)  # 중복 표 가득
    assert limiter.admit("a", ["too-many"]) == Admission((), 1)


def test_limiter_rejects_non_positive_settings() -> None:
    for name in ("window_seconds", "total", "per_subject", "max_subjects", "dedup_seconds", "max_dedup"):
        with pytest.raises(ValueError):
            AdminRolesIssueLimiter(**{name: 0})


def test_parse_orders_by_vocabulary_and_counts_unknown() -> None:
    parsed = parse_admin_roles_issue_report(
        json.dumps({"issues": ["too-many", "missing", "future", "future"]}).encode()
    )
    assert parsed is not None
    assert parsed.issues == tuple(i for i in ADMIN_ROLES_ISSUES if i in {"too-many", "missing"})
    assert parsed.unknown == 2
    assert parse_admin_roles_issue_report(b"x" * (MAX_REPORT_BYTES + 1)) is None


def test_core_module_does_not_import_prometheus() -> None:
    import importlib

    sys.modules.pop("prometheus_client", None)
    for name in [n for n in sys.modules if n.startswith("kortravelcommon.web.admin_roles_issues")]:
        del sys.modules[name]
    module = importlib.import_module("kortravelcommon.web.admin_roles_issues")
    assert module.MAX_REPORT_BYTES == 512
    assert "prometheus_client" not in sys.modules
