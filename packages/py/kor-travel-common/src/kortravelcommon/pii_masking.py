# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: pinvi@d64c3fe apps/api/app/core/pii_masking.py
# Derived-From: mask_email, mask_ip, mask_emails_in_text, AccessLogIpMaskingFilter
# Modified: 2026-12-17 — 앱 ADR 참조를 걷어내고 접근 로그 logger 이름을 주입 가능하게 했다.
"""로그·관리 화면에 남기는 개인정보를 필요한 만큼만 남기는 가림 규칙(표준 라이브러리만).

- 이메일: 로컬 부분의 첫 글자와 도메인만 남긴다(`a***@example.com`). `@`가 없으면 `***`.
- IP: IPv4는 `/24`(마지막 옥텟 0), IPv6는 `/48`(앞 3그룹), IPv4-mapped IPv6는 IPv4 규칙.
  포트는 버린다. 접속 대역 단위의 장애·남용 분석은 되고 단말 하나를 가리키지 않는다.
  IP로 읽히지 않는 값은 `MASKED_IP`로 바꾼다(fail-closed).

비밀값(토큰·키·URL 자격증명)의 가림은 `kortravelcommon.ops.redaction`이 맡는다. 이 모듈은
개인정보(이메일·주소)만 다룬다.
"""

from __future__ import annotations

import ipaddress
import logging
import re
from collections.abc import Iterable
from typing import Any

__all__ = [
    "MASKED_IP",
    "AccessLogIpMaskingFilter",
    "mask_email",
    "mask_emails_in_text",
    "mask_ip",
]

MASKED_IP = "0.0.0.0"  # noqa: S104 - 가린 값 표기일 뿐 bind 주소가 아니다


def mask_email(email: str) -> str:
    """`a***@domain` — 로컬 부분은 첫 글자만 남긴다. `@`가 없으면 전부 가린다."""
    if "@" not in email:
        return "***"
    local, domain = email.split("@", 1)
    if len(local) <= 1:
        return f"{local}***@{domain}"
    return f"{local[0]}***@{domain}"


def _host(value: str) -> str:
    host = value.strip()
    if host.startswith("["):
        return host[1:].split("]", 1)[0]
    if host.count(":") == 1:
        return host.rsplit(":", 1)[0]
    return host


def mask_ip(value: str) -> str:
    """IP(또는 `ip:port`·`[v6]:port`)를 대역까지만 남긴다. IP가 아니면 `MASKED_IP`."""
    try:
        address = ipaddress.ip_address(_host(value))
    except ValueError:
        return MASKED_IP
    if isinstance(address, ipaddress.IPv4Address):
        return str(ipaddress.ip_network(f"{address}/24", strict=False).network_address)
    if address.ipv4_mapped is not None:
        mapped = address.ipv4_mapped
        return str(ipaddress.ip_network(f"{mapped}/24", strict=False).network_address)
    return str(ipaddress.ip_network(f"{address}/48", strict=False).network_address)


#: 경로·쿼리에 실린 이메일. `@`·`%40`·이중 인코딩 `%2540`을 본다. 로컬 부분은 한글 등 비ASCII와
#: 아포스트로피(`o'brien`)를 포함해 첫 글자만 남긴다. 도메인은 IDN(비ASCII)도 받되 마지막 label이
#: 글자로 시작해야 한다 — `react@18.2.0` 같은 버전 표기는 이메일로 보지 않는다.
#: 잡지 못하는 것: 따옴표로 감싼 로컬 부분, `[IP]` 도메인, 세 번 이상 인코딩한 `@`.
#: 반복 횟수는 RFC 5321 상한으로 묶는다(로컬 부분 64자, label 63자, 도메인 255자 → label 127개).
#: 묶지 않으면 시작 위치마다 끝까지 훑어 긴 입력에서 O(n²)이다(`"a"*16000 + "@"` 2.6초).
_EMAIL_IN_TEXT = re.compile(
    r"(?P<first>[\w.%+'-])[\w.%+'-]{0,63}?(?P<at>@|%40|%2540)"
    r"(?P<domain>[\w-]{1,63}(?:\.[\w-]{1,63}){0,125}\.[^\W\d_][\w-]{0,62})",
    re.IGNORECASE,
)


def mask_emails_in_text(value: str) -> str:
    """자유 텍스트(접근 로그의 경로·쿼리)의 이메일을 `a***@domain`으로 바꾼다."""
    if "@" not in value and "%40" not in value and "%2540" not in value:
        return value
    return _EMAIL_IN_TEXT.sub(
        lambda m: f"{m.group('first')}***{m.group('at')}{m.group('domain')}", value
    )


_ADDRESS_LIKE = re.compile(r"^\[?[0-9A-Fa-f:.]+\]?(?::\d{1,5})?$")


def _looks_like_address(value: object) -> bool:
    """IP 또는 `ip:port`·`[v6]:port`로 읽히는 문자열인가(`1.1` 같은 버전 문자열은 아니다)."""
    if not isinstance(value, str) or not _ADDRESS_LIKE.fullmatch(value.strip()):
        return False
    try:
        ipaddress.ip_address(_host(value))
    except ValueError:
        return False
    return True


class AccessLogIpMaskingFilter(logging.Filter):
    """uvicorn 로그 record의 클라이언트 주소를 대역까지만 남긴다.

    - 접근 logger(`access_loggers`, 기본 `uvicorn.access`): `AccessFormatter`가 args를
      `(client_addr, method, path, http_version, status)`로 풀어 쓴다. 첫 원소는 **무조건**
      가리고(주소로 읽히지 않으면 `MASKED_IP`), 경로·쿼리의 이메일도 가린다.
    - 그 밖의 record(`uvicorn.error`의 WebSocket 줄 등): 주소처럼 생긴 문자열 원소만 가린다.

    가림이 실패하면 주소처럼 보이는 원소를 모두 `MASKED_IP`로 바꾸고, 그것도 실패하면 message를
    버린다. record는 항상 통과시킨다(로그를 지우지 않는다). handler에 붙여야 자식 logger의
    record까지 거친다.
    """

    def __init__(self, name: str = "", *, access_loggers: Iterable[str] = ("uvicorn.access",)):
        super().__init__(name)
        self._access_loggers = frozenset(access_loggers)

    def filter(self, record: logging.LogRecord) -> bool:
        args: Any = record.args
        if not isinstance(args, tuple) or not args:
            return True
        try:
            if record.name in self._access_loggers and len(args) == 5:
                record.args = (
                    mask_ip(str(args[0])),
                    args[1],
                    mask_emails_in_text(str(args[2])),
                    *args[3:],
                )
            else:
                record.args = tuple(
                    mask_ip(arg) if _looks_like_address(arg) else arg for arg in args
                )
        except Exception:
            try:
                record.args = tuple(MASKED_IP if _looks_like_address(arg) else arg for arg in args)
            except Exception:
                record.msg = "[log message dropped: address masking failed]"
                record.args = None
        return True
