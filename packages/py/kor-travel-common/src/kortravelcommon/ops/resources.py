# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Manager의 Prometheus 질의 경로에서 자원 화면에 필요한 표본만 가져온다(§7.1)."""

from __future__ import annotations

import math
import re
from datetime import UTC, datetime

import httpx

from ..http import bounded_request
from .models import OpsContainer, OpsDisk, OpsHost, OpsPressure, OpsSourceStatus

_NODE = '{job="kor-travel-node-exporter"}'
_ROOT = '{job="kor-travel-node-exporter",mountpoint="/",fstype!~"tmpfs|overlay|rootfs"}'
# node_exporter는 누적 대기 시간을 내보낸다. 변화율을 커널의 avg10으로 표시하지 않는다.
_HOST_QUERIES = {
    "sample": f"timestamp(up{_NODE}) and (up{_NODE} == 1)",
    "cpu": "100 * (1 - avg by(host)(rate(node_cpu_seconds_total"
    '{job="kor-travel-node-exporter",mode="idle"}[2m])))',
    "load": f"node_load1{_NODE}",
    "memory": f"node_memory_MemTotal_bytes{_NODE}",
    "available": f"node_memory_MemAvailable_bytes{_NODE}",
    "disk": f"node_filesystem_size_bytes{_ROOT}",
    "free": f"node_filesystem_free_bytes{_ROOT}",
    "cpu_wait": f"100 * rate(node_pressure_cpu_waiting_seconds_total{_NODE}[2m])",
    "mem_wait": f"100 * rate(node_pressure_memory_waiting_seconds_total{_NODE}[2m])",
    "io_wait": f"100 * rate(node_pressure_io_waiting_seconds_total{_NODE}[2m])",
    "io_full": f"100 * rate(node_pressure_io_stalled_seconds_total{_NODE}[2m])",
}
_CONTAINER_QUERIES = {
    "seen": "container_last_seen@",
    "cpu": "100 * sum by(host,name)(rate(container_cpu_usage_seconds_total@[2m]))",
    "working_set": "container_memory_working_set_bytes@",
    "limit": "container_spec_memory_limit_bytes@",
    "rx": "8 * sum by(host,name)(rate(container_network_receive_bytes_total@[2m]))",
    "tx": "8 * sum by(host,name)(rate(container_network_transmit_bytes_total@[2m]))",
}
_HOSTS = ("n150", "odroid")
Sample = dict[str, float]
Result = tuple[list[OpsHost] | None, list[OpsContainer] | None, OpsSourceStatus]


def _query(names: tuple[str, ...]) -> str:
    if len(names) > 32 or any(not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", n) for n in names):
        raise ValueError("컨테이너 이름 목록을 확인하세요.")
    expressions = [
        f'label_replace(max by(host)({expr}),"field","{key}","host",".*")'
        for key, expr in _HOST_QUERIES.items()
    ]
    if names:
        selector = '{job="cadvisor",name=~"' + "|".join(names) + '"}'
        expressions.extend(
            f"label_replace(max by(host,name)({expr.replace('@', selector)}),"
            f'"field","{key}","host",".*")'
            for key, expr in _CONTAINER_QUERIES.items()
        )
    return " or ".join(expressions)


def _integer(sample: Sample, key: str) -> int | None:
    value = sample.get(key)
    if value is None or not value.is_integer() or value >= 2**53:
        return None
    if key in {"memory", "disk"} and value == 0:
        return None
    return int(value)


def _used(sample: Sample, key: str, free: str) -> int | None:
    total, available = _integer(sample, key), _integer(sample, free)
    if total is None or available is None or available > total:
        return None
    return total - available


def _host(host: str, row: Sample) -> OpsHost:
    return OpsHost(
        host=host,
        sampled_at=datetime.fromtimestamp(row["sample"], UTC),
        cpu_pct=row.get("cpu"),
        load1=row.get("load"),
        mem_used_bytes=_used(row, "memory", "available"),
        mem_total_bytes=_integer(row, "memory"),
        psi=OpsPressure(
            cpu_some_pct_2m=row.get("cpu_wait"),
            mem_some_pct_2m=row.get("mem_wait"),
            io_some_pct_2m=row.get("io_wait"),
            io_full_pct_2m=row.get("io_full"),
        ),
        disks=[
            OpsDisk(
                mount="/", used_bytes=_used(row, "disk", "free"), total_bytes=_integer(row, "disk")
            )
        ]
        if "disk" in row
        else None,
    )


def _container(host: str, name: str, row: Sample) -> OpsContainer:
    # 최근 관측은 컨테이너의 자체 건강 검사 결과가 아니다.
    return OpsContainer(
        host=host,
        name=name,
        cpu_pct=row.get("cpu"),
        mem_bytes=_integer(row, "working_set"),
        mem_limit_bytes=_integer(row, "limit") or None,
        net_rx_bps=row.get("rx"),
        net_tx_bps=row.get("tx"),
        state=None,
        health=None,
    )


async def read_prometheus(
    client: httpx.AsyncClient,
    url: str,
    *,
    container_names: tuple[str, ...] = (),
) -> Result:
    """앱 설정의 고정 주소와 이름만 받는다. 인증·hook 없는 전용 클라이언트를 쓴다."""
    now = datetime.now(UTC)

    def unavailable(reason: str) -> Result:
        return (
            None,
            None,
            OpsSourceStatus(
                name="prometheus",
                status="unavailable",
                checked_at=now,
                reason=reason,
            ),
        )

    if not url:
        return unavailable("NOT_CONFIGURED")
    query = _query(container_names)
    try:
        origin = httpx.URL(url)
        if (
            origin.scheme not in ("http", "https")
            or not origin.host
            or origin.userinfo
            or origin.path != "/"
            or origin.query
            or origin.fragment
        ):
            return unavailable("INVALID_ORIGIN")
        response = await bounded_request(
            client,
            "POST",
            str(origin.copy_with(path="/api/v1/query")),
            data={"query": query, "timeout": "3s"},
            total_timeout_seconds=4,
            max_response_bytes=256 * 1024,
        )
        response.raise_for_status()
        body = response.json()
        if body["status"] != "success" or body["data"]["resultType"] != "vector":
            return unavailable("INVALID_RESPONSE")
        samples: dict[tuple[str, str], Sample] = {}
        seen: set[tuple[str, str, str]] = set()
        for entry in body["data"]["result"]:
            labels = entry["metric"]
            host, name, key = labels["host"], labels.get("name", ""), labels["field"]
            if (
                host not in _HOSTS
                or not isinstance(name, str)
                or (name and name not in container_names)
            ):
                continue
            if key not in (_CONTAINER_QUERIES if name else _HOST_QUERIES):
                continue
            identity = (host, name, key)
            sample = samples.setdefault((host, name), {})
            if identity in seen:
                # 중복일 때 응답 순서에 따라 다른 값이 선택되지 않도록 전부 무효화한다.
                sample.pop(key, None)
                continue
            seen.add(identity)
            pair = entry["value"]
            if not isinstance(pair, list) or len(pair) != 2 or not isinstance(pair[1], str):
                return unavailable("INVALID_RESPONSE")
            if type(pair[0]) not in (int, float) or not -5 <= now.timestamp() - pair[0] <= 90:
                continue
            value = float(pair[1])
            if not math.isfinite(value) or value < 0:
                continue
            if (
                not name
                and key in {"cpu", "cpu_wait", "mem_wait", "io_wait", "io_full"}
                and value > 100
            ):
                continue
            sample[key] = value
    except (TimeoutError, httpx.TimeoutException):
        return unavailable("TIMEOUT")
    except (
        httpx.HTTPError,
        httpx.InvalidURL,
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        AttributeError,
        OverflowError,
        RecursionError,
    ):
        return unavailable("QUERY_FAILED")

    hosts = []
    containers = []
    for (host, name), row in sorted(samples.items()):
        # Prometheus의 최근 표본 탐색 창은 실제 수집 주기보다 길다.
        age = now.timestamp() - row.get("seen" if name else "sample", 0)
        if -5 <= age <= 90:
            if name:
                containers.append(_container(host, name, row))
            else:
                hosts.append(_host(host, row))
    if not hosts and not containers:
        return unavailable("NO_RECENT_SAMPLES")
    complete = (
        not body.get("warnings")
        and len(hosts) == len(_HOSTS)
        and {c.name for c in containers} == set(container_names)
        and all(
            h.cpu_pct is not None
            and h.load1 is not None
            and h.mem_used_bytes is not None
            and h.disks
            and h.disks[0].used_bytes is not None
            and h.psi
            and h.psi.io_full_pct_2m is not None
            and h.psi.io_some_pct_2m is not None
            and h.psi.cpu_some_pct_2m is not None
            and h.psi.mem_some_pct_2m is not None
            for h in hosts
        )
        and all(
            c.cpu_pct is not None
            and c.mem_bytes is not None
            and c.net_rx_bps is not None
            and c.net_tx_bps is not None
            for c in containers
        )
    )
    return (
        hosts or None,
        containers or None,
        OpsSourceStatus(
            name="prometheus",
            checked_at=now,
            status="ok" if complete else "stale",
            reason=None if complete else "INCOMPLETE_SAMPLES",
        ),
    )
