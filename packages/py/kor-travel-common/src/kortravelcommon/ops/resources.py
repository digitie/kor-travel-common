# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Manager의 Prometheus 질의 경로에서 자원 화면에 필요한 표본만 가져온다(§7.1)."""

from __future__ import annotations

import math
import re
from datetime import UTC, datetime
from urllib.parse import urlencode

import httpx

from ..http import bounded_request
from .models import OpsContainer, OpsDisk, OpsHost, OpsPressure, OpsSourceStatus

_NODE = '{job="kor-travel-node-exporter"}'
# node_exporter는 누적 대기 시간을 내보낸다. 변화율을 커널의 avg10으로 표시하지 않는다.
_HOST_QUERIES = {
    "sample": f"timestamp(up{_NODE}) and (up{_NODE} == 1)",
    "cpu": "100 * (1 - avg by(host)(rate(node_cpu_seconds_total"
    '{job="kor-travel-node-exporter",mode="idle"}[2m])))',
    "load": f"node_load1{_NODE}",
    "cpu_count": "count by(host)(node_cpu_seconds_total"
    '{job="kor-travel-node-exporter",mode="idle"})',
    "memory": f"node_memory_MemTotal_bytes{_NODE}",
    "available": f"node_memory_MemAvailable_bytes{_NODE}",
    "cpu_wait": f"100 * rate(node_pressure_cpu_waiting_seconds_total{_NODE}[2m])",
    "mem_wait": f"100 * rate(node_pressure_memory_waiting_seconds_total{_NODE}[2m])",
    "io_wait": f"100 * rate(node_pressure_io_waiting_seconds_total{_NODE}[2m])",
    "io_full": f"100 * rate(node_pressure_io_stalled_seconds_total{_NODE}[2m])",
}
_DISK_FIELDS = {"disk": "size", "free": "free", "avail": "avail"}
_CONTAINER_QUERIES = {
    "seen": "container_last_seen@",
    "cpu": "100 * sum by(host,name)(rate(container_cpu_usage_seconds_total@[2m]))",
    "working_set": "container_memory_working_set_bytes@",
    "limit": "container_spec_memory_limit_bytes@",
    "rx": "8 * sum by(host,name)(rate(container_network_receive_bytes_total@[2m]))",
    "tx": "8 * sum by(host,name)(rate(container_network_transmit_bytes_total@[2m]))",
}
_HOSTS = ("n150", "odroid")
Targets = tuple[tuple[str, str], ...]
ROOT_MOUNTS: Targets = tuple((host, "/") for host in _HOSTS)
Sample = dict[str, float]
Result = tuple[list[OpsHost] | None, list[OpsContainer] | None, OpsSourceStatus]


def _query(targets: Targets, shared: Targets, mounts: Targets) -> str:
    if len(targets) > 32 or any(
        host not in _HOSTS or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", name)
        for host, name in targets
    ):
        raise ValueError("호스트와 컨테이너 이름 쌍을 확인하세요.")
    if len(shared) > 32 or not set(shared).issubset(targets):
        raise ValueError("공유 네트워크 대상은 허용한 컨테이너여야 합니다.")
    if len(mounts) > 16 or any(
        host not in _HOSTS or len(path) > 128 or not re.fullmatch(r"/|(?:/[A-Za-z0-9_-]+)+", path)
        for host, path in mounts
    ):
        raise ValueError("호스트와 마운트 경로 쌍을 확인하세요.")
    expressions = [
        f'label_replace(max by(host)({expr}),"field","{key}","host",".*")'
        for key, expr in _HOST_QUERIES.items()
    ]
    for host in _HOSTS:
        paths = sorted({path for target, path in mounts if target == host})
        if paths:
            selector = (
                '{job="kor-travel-node-exporter",host="'
                + host
                + '",mountpoint=~"'
                + "|".join(paths)
                + '",fstype!~"tmpfs|overlay|rootfs"}'
            )
            expressions.extend(
                f"label_replace(max by(host,mountpoint)(node_filesystem_{field}_bytes{selector}),"
                f'"field","{key}","host",".*")'
                for key, field in _DISK_FIELDS.items()
            )
        for key, expr in _CONTAINER_QUERIES.items():
            # 호스트 인터페이스를 공유하면 해당 트래픽을 컨테이너별로 중복 집계하지 않는다.
            names = sorted(
                {
                    name
                    for target, name in targets
                    if target == host and (key not in ("rx", "tx") or (host, name) not in shared)
                }
            )
            if not names:
                continue
            selector = '{job="cadvisor",host="' + host + '",name=~"' + "|".join(names) + '"}'
            expressions.append(
                f"label_replace(max by(host,name)({expr.replace('@', selector)}),"
                f'"field","{key}","host",".*")'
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


def _disk(path: str, row: Sample) -> OpsDisk:
    free, avail = _integer(row, "free"), _integer(row, "avail")
    return OpsDisk(
        mount=path,
        total_bytes=_integer(row, "disk"),
        used_bytes=_used(row, "disk", "free"),
        avail_bytes=avail if free is not None and avail is not None and avail <= free else None,
    )


def _host(host: str, row: Sample, disks: list[OpsDisk], *, psi_supported: bool) -> OpsHost:
    return OpsHost(
        host=host,
        sampled_at=datetime.fromtimestamp(row["sample"], UTC),
        cpu_pct=row.get("cpu"),
        load1=row.get("load"),
        cpu_count=_integer(row, "cpu_count"),
        mem_used_bytes=_used(row, "memory", "available"),
        mem_total_bytes=_integer(row, "memory"),
        psi=OpsPressure(
            cpu_some_pct_2m=row.get("cpu_wait"),
            mem_some_pct_2m=row.get("mem_wait"),
            io_some_pct_2m=row.get("io_wait"),
            io_full_pct_2m=row.get("io_full"),
        )
        if psi_supported
        else None,
        disks=disks,
    )


def _container(host: str, name: str, row: Sample, shared: bool) -> OpsContainer:
    # 최근 관측은 컨테이너의 자체 건강 검사 결과가 아니다.
    return OpsContainer(
        sampled="seen" in row,
        shared_network=shared,
        host=host,
        name=name,
        cpu_pct=row.get("cpu"),
        mem_bytes=_integer(row, "working_set"),
        mem_limit_bytes=_integer(row, "limit") or None,
        net_rx_bps=None if shared else row.get("rx"),
        net_tx_bps=None if shared else row.get("tx"),
        state=None,
        health=None,
    )


async def read_prometheus(
    client: httpx.AsyncClient,
    url: str,
    *,
    container_targets: Targets = (),
    shared_network_targets: Targets = (),
    mount_targets: Targets = ROOT_MOUNTS,
    psi_unsupported_hosts: tuple[str, ...] = (),
) -> Result:
    """앱 설정의 고정 주소와 이름만 받는다. 인증·hook 없는 전용 클라이언트를 쓴다.

    psi_unsupported_hosts에는 커널이 PSI를 제공하지 않는다고 확인된 호스트만 지정한다.
    표본이 없다는 사실만으로 미지원이라고 추정하지 않는다.
    """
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
    if not isinstance(psi_unsupported_hosts, tuple) or any(
        host not in _HOSTS for host in psi_unsupported_hosts
    ):
        raise ValueError("PSI 미지원 호스트 목록을 확인하세요.")
    query = _query(container_targets, shared_network_targets, mount_targets)
    form = urlencode({"query": query, "timeout": "3s"}).encode("ascii")
    if len(form) > 16 * 1024:
        return unavailable("REQUEST_TOO_LARGE")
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
            content=form,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            total_timeout_seconds=4,
            max_response_bytes=256 * 1024,
        )
        gateway_errors = {429: "RATE_LIMITED", 403: "ACCESS_DENIED", 413: "REQUEST_TOO_LARGE"}
        if response.status_code in gateway_errors:
            return unavailable(gateway_errors[response.status_code])
        response.raise_for_status()
        body = response.json()
        if body["status"] != "success" or body["data"]["resultType"] != "vector":
            return unavailable("INVALID_RESPONSE")
        samples: dict[tuple[str, str], Sample] = {}
        seen: set[tuple[str, str, str]] = set()
        for entry in body["data"]["result"]:
            labels = entry["metric"]
            host, name, key = labels["host"], labels.get("name", ""), labels["field"]
            path = labels.get("mountpoint", "")
            if host not in _HOSTS or not isinstance(name, str) or not isinstance(path, str):
                continue
            if path:
                if name or (host, path) not in mount_targets or key not in _DISK_FIELDS:
                    continue
            elif name:
                if (host, name) not in container_targets or key not in _CONTAINER_QUERIES:
                    continue
            elif key not in _HOST_QUERIES:
                continue
            identity = (host, name or path, key)
            sample = samples.setdefault((host, name or path), {})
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
    for host in _HOSTS:
        row = samples.get((host, ""), {})
        if -5 <= now.timestamp() - row.get("sample", 0) <= 90:
            disks = [
                _disk(path, samples.get((host, path), {}))
                for target, path in sorted(set(mount_targets))
                if target == host
            ]
            hosts.append(_host(host, row, disks, psi_supported=host not in psi_unsupported_hosts))
    for host, name in sorted(set(container_targets)):
        row = samples.get((host, name), {})
        if not -5 <= now.timestamp() - row.get("seen", 0) <= 90:
            row = {}
        containers.append(_container(host, name, row, (host, name) in shared_network_targets))
    if not hosts and not any(c.sampled for c in containers):
        return unavailable("NO_RECENT_SAMPLES")
    complete = (
        not body.get("warnings")
        and len(hosts) == len(_HOSTS)
        and all(
            h.cpu_pct is not None
            and h.load1 is not None
            and h.mem_used_bytes is not None
            and all(d.used_bytes is not None and d.avail_bytes is not None for d in h.disks or [])
            and (
                h.host in psi_unsupported_hosts
                or (
                    h.psi is not None
                    and h.psi.io_full_pct_2m is not None
                    and h.psi.io_some_pct_2m is not None
                    and h.psi.cpu_some_pct_2m is not None
                    and h.psi.mem_some_pct_2m is not None
                )
            )
            for h in hosts
        )
        and all(
            c.cpu_pct is not None
            and c.mem_bytes is not None
            and (c.shared_network or (c.net_rx_bps is not None and c.net_tx_bps is not None))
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


async def read_available_memory(
    client: httpx.AsyncClient, url: str, host: str, *, days: int = 7
) -> list[tuple[datetime, int]]:
    """지난 며칠의 10분마다 가장 적었던 여유 메모리. 겹침 화면의 메모리 경고에 쓴다.

    읽지 못하면 빈 목록이다. 기록이 모자라면 경고하지 않으므로 오류로 다루지 않는다.
    """
    if host not in _HOSTS or not 1 <= days <= 30:
        raise ValueError("호스트와 기간을 확인하세요.")
    now = datetime.now(UTC)
    selector = '{job="kor-travel-node-exporter",host="' + host + '"}'
    form = urlencode({
        "query": f"min by(host)(min_over_time(node_memory_MemAvailable_bytes{selector}[10m]))",
        "start": int(now.timestamp()) - days * 86400, "end": int(now.timestamp()),
        "step": "600", "timeout": "5s",
    }).encode("ascii")
    try:
        origin = httpx.URL(url)
        response = await bounded_request(
            client, "POST", str(origin.copy_with(path="/api/v1/query_range")), content=form,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            total_timeout_seconds=6, max_response_bytes=512 * 1024,
        )
        response.raise_for_status()
        series = response.json()["data"]["result"]
        values = series[0]["values"] if len(series) == 1 else []
        return [
            (datetime.fromtimestamp(at, UTC), int(float(value)))
            for at, value in values if math.isfinite(float(value))
        ]
    except (
        httpx.HTTPError, httpx.InvalidURL, TimeoutError, ValueError, TypeError, KeyError,
        IndexError, OverflowError,
    ):
        return []
