# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
# Origin: kor-travel-map@125779d15c9a219ce9219f27db602ebe770714bc packages/kor-travel-map-api/src/kortravelmap/api/auth.py
# Derived-From: require_ops_operator, require_ops_scope, require_ops_fixture_principal, _require_scoped_service_principal
# Modified: 2026-12-23 — 관리 화면(BFF) 경로와 FastAPI를 빼고 판정(상태 코드, 오류 코드, 권한)만 남겼다.
"""Map이 지금 쓰는 판정. 공용 함수로 옮긴 판정이 이것과 같은지 대조할 때만 쓴다."""

from __future__ import annotations

import hashlib
import re

UUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
CANCEL = re.compile(rf"\A/v1/ops/pipeline/executions/import_job/{UUID}/cancel\Z")
LOGS = re.compile(
    r"\A/v1/ops/(?:logs|system-logs|timeline/[^/]+|calls/(?!outbound\Z|inbound\Z)[^/]+)\Z"
)
FIXTURE = re.compile(rf"\A/v1/ops/contract-fixtures/c6c-cancel-probe/{UUID}(?:/finalize)?\Z")


def is_logs(method: str, path: str) -> bool:
    return method == "GET" and LOGS.fullmatch(path) is not None


def is_cancel(method: str, path: str) -> bool:
    return method == "POST" and CANCEL.fullmatch(path) is not None


def is_fixture(method: str, path: str) -> bool:
    if FIXTURE.fullmatch(path) is None:
        return False
    base = path.removesuffix("/finalize")
    return (method in {"GET", "PUT"} and path == base) or (
        method == "POST" and path.endswith("/finalize")
    )


def ops(tokens: dict[str, str | None], method: str, path: str, token: str | None,
        scope: str | None, required: str | None) -> tuple[int, str]:
    if token is None or token == "":
        return 401, "OPS_TOKEN_REQUIRED"
    read = tokens["ops:read"] is not None and token == tokens["ops:read"]
    cancel = tokens["ops:cancel"] is not None and token == tokens["ops:cancel"]
    logs = tokens["ops:logs"] is not None and token == tokens["ops:logs"]
    if not read and not cancel and not logs:
        return 403, "OPS_TOKEN_INVALID"
    if scope is None or scope.strip() == "":
        return 422, "OPS_SCOPE_REQUIRED"
    if scope not in {"ops:read", "ops:cancel", "ops:logs"}:
        return 422, "OPS_SCOPE_INVALID"
    if not (
        (scope == "ops:read" and read and method == "GET")
        or (scope == "ops:cancel" and cancel and is_cancel(method, path))
        or (scope == "ops:logs" and logs and is_logs(method, path))
    ):
        return 403, "OPS_SCOPE_FORBIDDEN"
    if required is not None and required != scope:
        return 403, "OPS_SCOPE_FORBIDDEN"
    return 200, scope


def fixture(tokens: dict[str, str | None], method: str, path: str, token: str | None,
            scope: str | None) -> tuple[int, str]:
    if token is None or token == "":
        return 401, "OPS_TOKEN_REQUIRED"
    if tokens["ops:fixture"] is None or token != tokens["ops:fixture"]:
        return 403, "OPS_TOKEN_INVALID"
    if scope is None or scope.strip() == "":
        return 422, "OPS_SCOPE_REQUIRED"
    if scope != "ops:fixture":
        return 422, "OPS_SCOPE_INVALID"
    if not is_fixture(method, path):
        return 403, "OPS_SCOPE_FORBIDDEN"
    return 200, scope


def scoped(credentials: dict[str, str | None], token: str | None, scope: str) -> tuple[int, str]:
    """``credentials``는 권한마다의 SHA-256. 헤더가 없을 때 다른 종류의 키를 보는 부분은 뺐다."""
    if token is None or token == "":
        return 401, "SERVICE_TOKEN_REQUIRED"
    digest = hashlib.sha256(token.encode()).hexdigest()
    if credentials[scope] is not None and digest == credentials[scope]:
        return 200, scope
    if any(digest == value for name, value in credentials.items() if name != scope):
        return 403, "SERVICE_SCOPE_FORBIDDEN"
    return 401, "SERVICE_TOKEN_INVALID"
