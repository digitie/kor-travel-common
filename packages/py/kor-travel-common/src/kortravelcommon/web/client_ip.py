# SPDX-License-Identifier: GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-geo@fa8f1e7b src/kortravelgeo/infra/geoip.py
# Modified: 2026-12-17 — client IP 해석을 분리하고 XFF 헤더 병합·해석 불가 값에서 멈춤을 더했다.
"""신뢰한 proxy 뒤의 실제 client IP와 경로 접두어 일치.

``X-Forwarded-For``는 직접 연결한 peer가 신뢰한 proxy일 때만 읽는다. 사슬을 오른쪽(가까운
쪽)부터 보며 신뢰한 proxy가 아닌 첫 주소를 client로 본다 — 왼쪽 끝 값은 client가 마음대로
적을 수 있다. 해석할 수 없는 값을 만나면 ``""``를 돌려 fail-closed로 판정하게 한다.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from ipaddress import IPv4Address, IPv4Network, IPv6Address, IPv6Network, ip_address, ip_network

from starlette.types import Scope

__all__ = [
    "IPAddress",
    "IPNetwork",
    "client_ip_from_forwarded",
    "client_ip_from_scope",
    "in_networks",
    "is_internal_ip",
    "is_open_path",
    "parse_ip",
    "parse_networks",
]

IPAddress = IPv4Address | IPv6Address
IPNetwork = IPv4Network | IPv6Network


def parse_ip(raw: str | None) -> IPAddress | None:
    """``1.2.3.4``·``1.2.3.4:80``·``[::1]:80``·``::1``을 주소로. 아니면 None."""
    if raw is None:
        return None
    value = raw.strip()
    if value.startswith("["):
        end = value.find("]")
        if end > 1:
            value = value[1:end]
    elif value.count(":") == 1:
        host, port = value.rsplit(":", 1)
        if port.isdigit():
            value = host
    try:
        return ip_address(value)
    except ValueError:
        return None


def parse_networks(values: Iterable[str]) -> tuple[IPNetwork, ...]:
    """설정 문자열 목록을 CIDR로. 잘못된 값은 ``ValueError``(조용히 버리지 않는다)."""
    return tuple(ip_network(value.strip(), strict=False) for value in values if value.strip())


def in_networks(ip: IPAddress, networks: Sequence[IPNetwork]) -> bool:
    return any(ip.version == network.version and ip in network for network in networks)


def is_internal_ip(ip: IPAddress) -> bool:
    return ip.is_loopback or ip.is_private or ip.is_link_local


def client_ip_from_forwarded(
    peer_host: str, x_forwarded_for: str | None, trusted_proxies: Sequence[IPNetwork],
) -> str:
    """peer가 신뢰한 proxy면 ``X-Forwarded-For`` 사슬에서 client를 고른다.

    사슬에 해석할 수 없는 값이 신뢰 proxy들 바로 왼쪽에 있으면 ``""``(판정 불가)다.
    """
    peer = parse_ip(peer_host)
    if peer is None or not in_networks(peer, trusted_proxies):
        return peer_host
    if not x_forwarded_for:
        return str(peer)
    chain = [part.strip() for part in x_forwarded_for.split(",") if part.strip()]
    chain.append(str(peer))
    for raw in reversed(chain):
        ip = parse_ip(raw)
        if ip is None:
            # 해석할 수 없는 값을 만나면 client를 정할 수 없다. 빈 값을 돌려 판정 쪽에서 거절하게
            # 한다(신뢰 proxy 자신을 돌려주면 사설 IP라 내부 허용으로 새 나간다).
            return ""
        if not in_networks(ip, trusted_proxies):
            return str(ip)
    return str(peer)


def client_ip_from_scope(scope: Scope, trusted_proxies: Sequence[IPNetwork]) -> str:
    """ASGI scope(HTTP·WebSocket)의 client IP."""
    client = scope.get("client")
    peer = str(client[0]) if isinstance(client, (tuple, list)) and client else ""
    forwarded = None
    for name, value in scope.get("headers") or ():
        if name == b"x-forwarded-for":
            forwarded = value.decode("latin-1") if forwarded is None else (
                forwarded + "," + value.decode("latin-1")
            )
    return client_ip_from_forwarded(peer, forwarded, trusted_proxies)


def is_open_path(path: str, open_paths: Iterable[str]) -> bool:
    """``path``가 ``open_paths`` 중 하나와 같거나 그 아래 경로면 참이다.

    ``/v1/health``는 ``/v1/healthz``와 일치하지 않는다. ``/``는 루트 경로 하나만 연다.
    """
    for open_path in open_paths:
        normalized = open_path.rstrip("/") or "/"
        if path == normalized or path.startswith(normalized + "/"):
            return True
    return False
