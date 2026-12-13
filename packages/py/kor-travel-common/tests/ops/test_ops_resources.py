# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""호스트와 컨테이너를 구분하고 비정상 응답의 외부 노출을 막는다."""

import time
from urllib.parse import parse_qs

import httpx
import pytest

from kortravelcommon.ops.models import OpsResources
from kortravelcommon.ops.resources import read_prometheus


def rows(host, name="", **values):
    return [
        {"metric": {"host": host, "name": name, "field": key}, "value": [time.time(), str(v)]}
        for key, v in values.items()
    ]


def vector(result):
    return {"status": "success", "data": {"resultType": "vector", "result": result}}


@pytest.mark.anyio
async def test_sample_sources_and_query():
    now = time.time()
    samples = [
        *rows(
            "n150",
            sample=now,
            cpu=0,
            memory=10,
            available=3,
            disk=20,
            free=8,
            io_full=4.5,
            io_wait=7,
            cpu_wait=1,
            mem_wait=0,
            load=0.2,
        ),
        *rows(
            "odroid",
            sample=now,
            cpu=1,
            memory=8,
            available=0,
            disk=5,
            free=0,
            io_full=0,
            io_wait=0,
            cpu_wait=0,
            mem_wait=0,
            load=0,
        ),
        *rows("n150", "dagster", seen=now, cpu=123, working_set=0, limit=0, rx=0, tx=0),
        *rows("n150", "other", seen=now, cpu=1),
        *rows("unknown", sample=now),
    ]

    def handle(req):
        assert req.method == "POST" and req.url.path == "/api/v1/query"
        params = parse_qs(req.content.decode())
        assert set(params) == {"query", "timeout"}
        (query,) = params["query"]
        assert 'name=~"dagster"' in query and 'mountpoint="/"' in query
        assert "node_pressure_io_stalled_seconds_total" in query
        return httpx.Response(200, json=vector(samples))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        hosts, containers, state = await read_prometheus(
            client,
            "http://gateway/",
            container_names=("dagster",),
        )
    assert state.status == "ok"
    assert [host.host for host in hosts] == ["n150", "odroid"]
    assert hosts[0].cpu_pct == 0 and hosts[0].mem_used_bytes == 7
    assert hosts[0].psi.io_full_pct_2m == 4.5 and hosts[0].psi.io_full_avg10 is None
    assert hosts[0].disks[0].used_bytes == 12
    assert len(containers) == 1 and containers[0].cpu_pct == 123
    assert containers[0].mem_bytes == 0
    assert containers[0].mem_limit_bytes is None and containers[0].health is None
    snapshot = OpsResources(
        hosts=hosts,
        containers=containers,
        db=None,
        concurrency=None,
        run_queue=None,
        valkey=None,
    )
    assert snapshot.model_dump(mode="json")["hosts"][0]["sampled_at"].endswith("+09:00")


@pytest.mark.anyio
async def test_partial_samples_do_not_become_zero_or_current():
    samples = [
        *rows("n150", sample=time.time(), cpu="NaN", disk=1, free=3, memory="Inf"),
        *rows("odroid", sample=time.time() - 300),
        *rows("n150", "dagster", seen=time.time() - 300),
    ]
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json=vector(samples)))
    async with httpx.AsyncClient(transport=transport) as client:
        hosts, containers, state = await read_prometheus(
            client,
            "http://gateway",
            container_names=("dagster",),
        )
    assert state.status == "stale" and containers is None
    assert len(hosts) == 1 and hosts[0].cpu_pct is None and hosts[0].mem_total_bytes is None
    assert hosts[0].disks[0].used_bytes is None


@pytest.mark.anyio
@pytest.mark.parametrize("body", [vector([]), {"error": "sensitive"}, vector([{}])])
async def test_empty_or_invalid_response(body):
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json=body))
    async with httpx.AsyncClient(transport=transport) as client:
        hosts, containers, state = await read_prometheus(client, "http://gateway")
    assert hosts is containers is None and state.status == "unavailable"
    assert "sensitive" not in state.model_dump_json()


@pytest.mark.anyio
async def test_budget_and_allowlist():
    calls = []

    def handle(req):
        calls.append(req)
        if len(calls) == 1:
            raise httpx.ReadTimeout("sensitive")
        return httpx.Response(200, content=b" " * 262144 + b"{}")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        for url in ("", "http://user@gateway", "http://gateway/not-allowed"):
            assert (await read_prometheus(client, url))[2].status == "unavailable"
        with pytest.raises(ValueError):
            await read_prometheus(client, "http://gateway", container_names=(".*",))
        assert not calls
        assert (await read_prometheus(client, "http://gateway"))[2].reason == "TIMEOUT"
        assert (await read_prometheus(client, "http://gateway"))[2].reason == "QUERY_FAILED"
    assert len(calls) == 2


@pytest.mark.anyio
@pytest.mark.parametrize(
    "case",
    [
        "old",
        "future",
        "invalid",
        "duplicate",
        "warnings",
        "cpu",
        "pressure",
        "fraction",
        "zero",
        "net",
    ],
)
async def test_incomplete_sample_is_not_healthy(case):
    now = time.time()
    host = dict(
        sample=now,
        cpu=0,
        load=0,
        memory=10,
        available=2,
        disk=16,
        free=8,
        cpu_wait=0,
        mem_wait=0,
        io_full=0,
        io_wait=0,
    )
    other = rows("odroid", **host)
    if case == "cpu":
        host["cpu"] = 888
    if case == "pressure":
        host["io_wait"] = 1000
    if case == "fraction":
        host["available"] = 0.2
    if case == "zero":
        host["memory"] = host["available"] = 0
    local = rows("n150", **host)
    cpu = next(row for row in local if row["metric"]["field"] == "cpu")
    if case in ("old", "future", "invalid"):
        cpu["value"][0] = {"old": now - 600, "future": now + 300, "invalid": None}[case]
    if case == "duplicate":
        local.extend(rows("n150", cpu=11))
    worker = rows("n150", "worker", seen=now, cpu=123, working_set=14, tx=3, rx=5)
    if case == "net":
        worker.pop()
    body = vector(local + other + worker)
    if case == "warnings":
        body["warnings"] = ["sensitive"]
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json=body))
    async with httpx.AsyncClient(transport=transport) as client:
        hosts, containers, status = await read_prometheus(
            client,
            "http://gateway",
            container_names=("worker",),
        )
    assert status.status == "stale" and status.reason == "INCOMPLETE_SAMPLES"
    assert "sensitive" not in status.model_dump_json()
    assert hosts[1].cpu_pct == 0 and containers[0].cpu_pct == 123
    if case in {"old", "future", "invalid", "duplicate", "cpu"}:
        assert hosts[0].cpu_pct is None
    if case == "pressure":
        assert hosts[0].psi.io_some_pct_2m is None
    if case in {"fraction", "zero"}:
        assert hosts[0].mem_used_bytes is None
    if case == "net":
        assert containers[0].net_rx_bps is None
