# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""호스트와 컨테이너를 구분하고 비정상 응답의 외부 노출을 막는다."""

import time
from urllib.parse import parse_qs

import httpx
import pytest

from kortravelcommon.ops import resource_snapshot
from kortravelcommon.ops.models import OpsResources
from kortravelcommon.ops.resources import read_prometheus


def rows(host, name="", mount="/", **values):
    if "free" in values:
        values.setdefault("avail", values["free"])
    return [
        {
            "metric": {
                "host": host,
                "name": name,
                "field": key,
                "mountpoint": mount if key in {"free", "avail", "disk"} else "",
            },
            "value": [time.time(), str(v)],
        }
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
        assert 'name=~"dagster"' in query and 'mountpoint=~"/"' in query
        assert "node_pressure_io_stalled_seconds_total" in query
        return httpx.Response(200, json=vector(samples))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        hosts, containers, state = await read_prometheus(
            client,
            "http://gateway/",
            container_targets=(("n150", "dagster"),),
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
            container_targets=(("n150", "dagster"),),
        )
    assert state.status == "stale" and not containers[0].sampled
    assert containers[0].cpu_pct is None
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
            await read_prometheus(client, "http://gateway", container_targets=(("n150", ".*"),))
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
            container_targets=(("n150", "worker"),),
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


@pytest.mark.anyio
@pytest.mark.parametrize("include_local", [False, True])
async def test_same_container_name_on_another_host_cannot_substitute(include_local):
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
    sample = dict(seen=now, cpu=1, working_set=20, rx=0, tx=0)
    daemon = "kor-travel-dagster-daemon"
    values = [
        *rows("n150", **host),
        *rows("odroid", **host),
        *rows("n150", daemon, **sample),
        *rows("odroid", "geo-api", **sample),
    ]
    targets = (("odroid", daemon), ("odroid", "geo-api"))
    if include_local:
        targets += (("n150", daemon),)

    def handle(req):
        (query,) = parse_qs(req.content.decode())["query"]
        assert 'host="odroid",name=~"geo-api|kor-travel-dagster-daemon"' in query
        assert ('host="n150",name=~"kor-travel-dagster-daemon"' in query) == include_local
        return httpx.Response(200, json=vector(values))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        hosts, containers, status = await read_prometheus(
            client,
            "http://gateway",
            container_targets=targets,
        )
    assert {h.host for h in hosts} == {"n150", "odroid"}
    result = {(c.host, c.name): c for c in containers}
    assert set(result) == set(targets)
    assert result["odroid", "geo-api"].cpu_pct == 1
    assert not result["odroid", daemon].sampled
    assert result["odroid", daemon].mem_bytes is None
    assert status.status == "stale" and status.reason == "INCOMPLETE_SAMPLES"


@pytest.mark.anyio
@pytest.mark.parametrize("case", ["shared", "missing_disk", "missing_containers"])
async def test_mount_identity_free_space_and_shared_network(case):
    now = time.time()
    host = dict(
        sample=now,
        cpu=0,
        load=0,
        memory=10,
        available=2,
        disk=100,
        free=69,
        avail=65,
        cpu_wait=0,
        mem_wait=0,
        io_full=0,
        io_wait=0,
    )
    values = [
        *rows("n150", **host),
        *rows("odroid", **host),
        *rows("n150", mount="/mnt/media", disk=900, free=900),
        *rows("odroid", mount="/not-allowed", disk=300, free=300),
    ]
    if case != "missing_disk":
        values.extend(rows("odroid", mount="/mnt/media", disk=1000, free=170, avail=120))
    if case == "missing_containers":
        values.extend(rows("n150", seen=now, working_set=1))
    else:
        values.extend(rows("odroid", "worker", seen=now, cpu=18, working_set=14, rx=1, tx=1))

    def handle(req):
        (query,) = parse_qs(req.content.decode())["query"]
        assert "container_network" not in query
        assert "max by(host,mountpoint)" in query
        assert 'host="odroid",mountpoint=~"/|/mnt/media"' in query
        assert "node_filesystem_avail_bytes" in query
        return httpx.Response(200, json=vector(values))

    target = (("odroid", "worker"),)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        hosts, containers, status = await read_prometheus(
            client,
            "http://gateway",
            container_targets=target,
            shared_network_targets=target,
            mount_targets=(("n150", "/"), ("odroid", "/"), ("odroid", "/mnt/media")),
        )
    assert len(hosts[0].disks) == 1
    root, media = hosts[1].disks
    assert root.used_bytes == 31 and root.avail_bytes == 65
    assert media.mount == "/mnt/media"
    if case == "missing_disk":
        assert media.total_bytes is None and media.avail_bytes is None
    else:
        assert media.used_bytes == 830 and media.avail_bytes == 120
    (container,) = containers
    assert container.shared_network and container.net_rx_bps is container.net_tx_bps is None
    if case == "missing_containers":
        assert not container.sampled and container.mem_bytes is None
    else:
        assert container.sampled and container.mem_bytes == 14 and container.cpu_pct == 18
    assert status.status == ("ok" if case == "shared" else "stale")


@pytest.mark.anyio
async def test_invalid_target_configuration_never_reaches_gateway():
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: pytest.fail())) as client:
        for kwargs in (
            {"psi_unsupported_hosts": ("unknown",)},
            {"psi_unsupported_hosts": "odroid"},
            {"mount_targets": (("n150", "/.*"),)},
            {"mount_targets": (("other", "/"),)},
            {"container_targets": (("other", "worker"),)},
            {"shared_network_targets": (("odroid", "worker"),)},
        ):
            with pytest.raises(ValueError):
                await read_prometheus(client, "http://gateway", **kwargs)


@pytest.mark.anyio
async def test_gateway_size_limit_applies_to_encoded_form(monkeypatch):
    from urllib.parse import urlencode

    from kortravelcommon.ops import resources

    requests = []

    def reply(request):
        requests.append(request)
        return httpx.Response(200, json=vector([]))

    async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
        targets = tuple(("odroid", "a" * 126 + f"{i:02}") for i in range(32))
        assert (await read_prometheus(client, "http://gateway", container_targets=targets))[
            2
        ].reason == "REQUEST_TOO_LARGE"
        overhead = len(urlencode({"query": "{}", "timeout": "3s"}))
        query = "{}" + "a" * (16384 - overhead)
        monkeypatch.setattr(resources, "_query", lambda *_: query)
        await read_prometheus(client, "http://gateway")
        query += "a"
        assert (await read_prometheus(client, "http://gateway"))[2].reason == "REQUEST_TOO_LARGE"
    assert len(requests) == 1 and len(requests[0].content) == 16384
    assert requests[0].headers["content-type"] == "application/x-www-form-urlencoded"


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("code", "reason"),
    [
        (429, "RATE_LIMITED"),
        (403, "ACCESS_DENIED"),
        (413, "REQUEST_TOO_LARGE"),
        (500, "QUERY_FAILED"),
    ],
)
async def test_gateway_failure_is_classified_without_retry_or_sensitive_content(code, reason):
    requests = []

    def reply(request):
        requests.append(request)
        return httpx.Response(code, text="private-content")

    async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
        hosts, containers, status = await read_prometheus(client, "http://private-gateway.invalid")
    assert len(requests) == 1
    assert hosts is containers is None
    assert status.status == "unavailable" and status.reason == reason
    assert "private" not in status.model_dump_json()


@pytest.mark.anyio
@pytest.mark.parametrize(
    "case",
    [
        "unsupported",
        "default",
        "cpu_wait",
        "mem_wait",
        "io_wait",
        "io_full",
        "aggregate",
        "disk",
        "host",
        "unexpected_psi",
    ],
)
async def test_unavailable_psi_requires_explicit_host_configuration(case, monkeypatch):
    base = dict(sample=time.time(), cpu=20, load=1, memory=8, available=1, disk=20, free=8)
    pressure = dict(cpu_wait=0, mem_wait=0, io_wait=1, io_full=0)
    values = rows("n150", **base, **{k: v for k, v in pressure.items() if k != case})
    if case == "disk":
        del base["free"]
    if case != "host":
        values += rows("odroid", **base, **(pressure if case == "unexpected_psi" else {}))
    kwargs = {} if case == "default" else {"psi_unsupported_hosts": ("odroid",)}
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json=vector(values)))
    async with httpx.AsyncClient(transport=transport) as client:
        if case == "aggregate":

            async def offline(*args):
                raise RuntimeError("offline")

            monkeypatch.setattr(resource_snapshot, "read_database", offline)
            monkeypatch.setattr(resource_snapshot, "read_dagster", offline)
            data, sources = await resource_snapshot.read_resources(
                None, client, prometheus_url="http://gateway", dagster_url="", **kwargs
            )
            hosts = data.hosts
            state = next(source for source in sources if source.name == "prometheus")
            assert all(
                source.status == "unavailable" for source in sources if source.name != "prometheus"
            )
        else:
            hosts, _, state = await read_prometheus(client, "http://gateway", **kwargs)
    if case in {"unsupported", "unexpected_psi", "aggregate"}:
        assert state.status == "ok" and state.reason is None
        assert hosts[0].psi.cpu_some_pct_2m == 0
        assert hosts[1].psi is None and hosts[1].mem_used_bytes == 7
    else:
        assert (state.status, state.reason) == ("stale", "INCOMPLETE_SAMPLES")
