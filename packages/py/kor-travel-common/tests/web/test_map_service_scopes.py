# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""Map의 용도별 권한을 공용 함수로 옮겨도 판정이 하나도 바뀌지 않는지 모든 조합으로 대조한다.

``ops_verdict``와 ``scoped_verdict``가 Map이 채택할 때 쓸 모양이다.
"""

from __future__ import annotations

import hashlib
import itertools
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))

import oracle_map_service_auth as oracle  # noqa: E402

from kortravelcommon.service_tokens import (  # noqa: E402
    ServiceKey,
    ServiceTokenRejected,
    match_service_token,
)

ID = "0a1b2c3d-0a1b-2c3d-4e5f-0a1b2c3d4e5f"
OPS = ("ops:read", "ops:cancel", "ops:logs")
OPS_TOKENS = {name: f"{name}-0123456789abcdef0123456789abcdef"
              for name in (*OPS, "ops:fixture")}
NEXT_TOKENS = {name: value[::-1] for name, value in OPS_TOKENS.items()}
PATHS = [
    "/v1/ops/overview", "/v1/ops/logs", "/v1/ops/logs/", "/v1/ops/logsx", "/v1/ops/system-logs",
    "/v1/ops/timeline/abc", "/v1/ops/timeline/a/b", "/v1/ops/calls/outbound", "/v1/ops/calls/inbound",
    "/v1/ops/calls/77", "/v1/ops/pipeline/executions/dagster_run/" + ID + "/cancel",
    f"/v1/ops/pipeline/executions/import_job/{ID}/cancel",
    f"/v1/ops/pipeline/executions/import_job/{ID}/cancel\n",
    f"/v1/ops/contract-fixtures/c6c-cancel-probe/{ID}",
    f"/v1/ops/contract-fixtures/c6c-cancel-probe/{ID}/finalize",
]
METHODS = ("GET", "POST", "PUT", "DELETE", "HEAD")
SCOPES = (None, "", " ", "ops:read", "ops:cancel", "ops:logs", "ops:fixture", "ops:metrics", "OPS:READ",
          "ops:read ", "public:read")
BOUND = {
    "ops:read": lambda method, path: method == "GET", "ops:cancel": oracle.is_cancel,
    "ops:logs": oracle.is_logs, "ops:fixture": oracle.is_fixture,
}


def ops_verdict(keys, scopes, method, path, token, scope, required=None):
    presented = [] if token is None else [token]
    try:
        match_service_token(keys, presented)
        if scope is None or not scope.strip():
            return 422, "OPS_SCOPE_REQUIRED"
        if scope not in scopes:
            return 422, "OPS_SCOPE_INVALID"
        caller = match_service_token(keys, presented, scope=scope)
    except ServiceTokenRejected as rejected:
        if not any(presented):
            return 401, "OPS_TOKEN_REQUIRED"
        return 403, "OPS_SCOPE_FORBIDDEN" if rejected.reason == "scope" else "OPS_TOKEN_INVALID"
    if not BOUND[scope](method, path) or required not in (None, scope):
        return 403, "OPS_SCOPE_FORBIDDEN"
    assert caller.scopes == {scope}
    return 200, scope


def scoped_verdict(keys, token, scope):
    try:
        caller = match_service_token(keys, [] if token is None else [token], scope=scope)
    except ServiceTokenRejected as rejected:
        if not token:
            return 401, "SERVICE_TOKEN_REQUIRED"
        if rejected.reason == "scope":
            return 403, "SERVICE_SCOPE_FORBIDDEN"
        return 401, "SERVICE_TOKEN_INVALID"
    assert caller.scopes == {scope}
    return 200, scope


@pytest.mark.parametrize("missing", [(), ("ops:read",), ("ops:logs", "ops:cancel"), tuple(OPS_TOKENS)])
@pytest.mark.parametrize("rotating", [False, True])
def test_ops_scopes_decide_exactly_as_map_does_today(missing, rotating):
    tokens = {name: None if name in missing else value for name, value in OPS_TOKENS.items()}
    keys = {name: ServiceKey(name, value, NEXT_TOKENS[name] if rotating and value else None,
                             scopes=[name], actor="service:pinvi")
            for name, value in tokens.items()}
    # 다음 키는 지금 키와 똑같은 판정을 받아야 한다. oracle에는 같은 권한의 지금 키를 넣는다.
    tried = [(token, token) for token in (None, "", "wrong", *OPS_TOKENS.values())]
    if rotating:
        tried += [(NEXT_TOKENS[name], OPS_TOKENS[name]) for name in OPS_TOKENS]
    seen = set()
    for (token, same_as), scope, method, path, required in itertools.product(
        tried, SCOPES, METHODS, PATHS, (None, "ops:read", "ops:logs")
    ):
        case = (method, path, token, scope, required)
        got = ops_verdict([keys[name] for name in OPS], OPS, *case)
        assert got == oracle.ops(tokens, method, path, same_as, scope, required), case
        seen.add(got)
        if required is None:
            got = ops_verdict([keys["ops:fixture"]], ("ops:fixture",), *case)
            assert got == oracle.fixture(tokens, method, path, same_as, scope), case
            seen.add(got)
    if not missing:  # 대조가 한쪽으로만 치우치지 않았다
        assert {code for code, _ in seen} == {200, 401, 403, 422}
        assert {name for code, name in seen if code == 200} == set(OPS_TOKENS)


SCOPED = (
    "pinvi:ai-research:submit", "pinvi:admin-features:read", "pinvi:curation-snapshot:read",
    "pinvi:curation-cutover:read", "feature-request:submit",
    "feature-reference-reconciliation:read", "feature-reference-reconciliation:ack",
    "service:generic",
)


@pytest.mark.parametrize("missing", [(), SCOPED[:1], SCOPED[1:4], SCOPED])
def test_digest_only_service_keys_decide_exactly_as_map_does_today(missing):
    raw = {name: f"{name}-0123456789abcdef0123456789" for name in SCOPED}
    credentials = {name: None if name in missing else hashlib.sha256(value.encode()).hexdigest()
                   for name, value in raw.items()}
    keys = [ServiceKey(name, current_sha256=digest, scopes=[name])
            for name, digest in credentials.items()]
    for token, scope in itertools.product((None, "", "wrong", *raw.values()), SCOPED):
        assert scoped_verdict(keys, token, scope) == oracle.scoped(credentials, token, scope)


CACHE = ("command", "read", "restore-fence", "claim", "ack", "nack", "recovery-replay", "recovery",
         "snapshot")


def test_cache_target_principals_keep_their_own_scope_sets():
    """한 키에 권한이 여럿인 경우. 소비자와 외부 시스템 결박은 이름으로 앱의 목록에서 찾는다."""
    granted = {"consumer-a": {"cache-target:read", "cache-target:ack"},
               "consumer-b": {f"cache-target:{name}" for name in CACHE}}
    raw = {name: f"{name}-0123456789abcdef0123456789" for name in granted}
    keys = [ServiceKey(name, current_sha256=hashlib.sha256(raw[name].encode()).hexdigest(), scopes=scopes)
            for name, scopes in granted.items()]
    for name, scope in itertools.product(granted, (f"cache-target:{item}" for item in CACHE)):
        assert match_service_token(keys, [raw[name]]).name == name
        if scope in granted[name]:
            assert match_service_token(keys, [raw[name]], scope=scope).name == name
        else:
            with pytest.raises(ServiceTokenRejected) as caught:
                match_service_token(keys, [raw[name]], scope=scope)
            assert caught.value.reason == "scope"
