# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Original implementation for kor-travel-common.
"""자원 권한, 캐시 경계, 실패 격리 검증."""

import asyncio

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kortravelcommon.ops import resource_snapshot
from kortravelcommon.ops.context import writing_var
from kortravelcommon.ops.live import Principal
from kortravelcommon.ops.resource_reader import ResourceReader, resource_client
from kortravelcommon.ops.resource_router import build_resource_router

FULL = frozenset({"ops:read", "ops:metrics"})


def reader(**kwargs):
    return ResourceReader(object, prometheus_url="", dagster_url="", container_targets=(), **kwargs)


@pytest.mark.parametrize("denial", [403, 404])
def test_auth_before_cache_and_request_local_metadata(monkeypatch, denial):
    calls = []

    async def db(_engine):
        calls.append(writing_var.get())
        raise RuntimeError("private-db")

    monkeypatch.setattr(resource_snapshot, "read_database", db)
    app = FastAPI()
    scopes = FULL
    app.include_router(
        build_resource_router(
            reader(),
            authenticate=lambda: Principal(sub="actor", scopes=scopes),
            request_id=lambda req: req.headers["x-id"],
            denied_status=denial,
        )
    )
    with TestClient(app, headers={"x-id": "first"}) as client:
        assert client.get("/resources?url=ignored").status_code == 422
        assert not calls
        first = client.get("/resources")
        assert first.status_code == 200 and first.headers["cache-control"] == "no-store"
        assert "private-db" not in first.text
        assert first.json()["meta"]["request_id"] == "first"
        for limited in (frozenset({"ops:read"}), frozenset({"ops:metrics"}), frozenset()):
            scopes = limited
            denied = client.get("/resources")
            assert denied.status_code == denial and "data" not in denied.json()
            assert denied.headers["content-type"] == "application/problem+json"
        scopes = FULL
        second = client.get("/resources", headers={"x-id": "next"}).json()["meta"]
        assert second["request_id"] == "next"
        assert second["generated_at"] == first.json()["meta"]["generated_at"]
        assert calls == [True]


@pytest.mark.anyio
async def test_concurrent_reads_and_optional_source_failure():
    calls = 0

    async def valkey():
        nonlocal calls
        calls += 1
        await asyncio.sleep(0)
        raise RuntimeError("private-valkey")

    snapshot = reader(valkey=valkey)
    results = await asyncio.gather(*(snapshot.read() for _ in range(4)))
    assert calls == 1 and all(r == results[0] for r in results)
    data, sources, _ = results[0]
    assert data.valkey is None and sources[-1].name == "valkey"
    assert sources[-1].reason == "UPSTREAM_UNAVAILABLE"
    assert "private-valkey" not in repr(results)
    assert not writing_var.get()


@pytest.mark.anyio
async def test_deadline_does_not_poison_cache(monkeypatch):
    async def blocked(*args, **kwargs):
        await asyncio.Event().wait()

    async with resource_client() as client:
        snapshot = reader(client=client, timeout_seconds=0.1)
        with monkeypatch.context() as patch:
            patch.setattr(resource_snapshot, "read_resources", blocked)
            with pytest.raises(TimeoutError):
                await snapshot.read()
        assert not writing_var.get()
        _, sources, _ = await snapshot.read()
        assert {s.name for s in sources} == {"postgres", "dagster", "prometheus"}


@pytest.mark.anyio
async def test_resource_client_does_not_share_cookies():
    async with resource_client() as client:
        request = client.build_request("GET", "https://ops.test/prometheus")
        client.cookies.extract_cookies(
            httpx.Response(200, request=request, headers={"set-cookie": "secret=private; Path=/"})
        )
        assert "cookie" not in client.build_request("POST", "https://ops.test/graphql").headers
        assert not client.follow_redirects
