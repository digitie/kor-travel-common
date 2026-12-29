# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# 원천 경로를 한 줄로 보존한다.
# ruff: noqa: E501
# Origin: kor-travel-map@9eb41158 packages/kor-travel-map-api/src/kortravelmap/api/routers/pinvi_enrichment.py
# Modified: 2026-12-30 — 공개 링크 검사와 정규화를 모델에서 분리했다.
"""공개 보강본의 표시용 링크만 정규화한다. 다운로드 허용 여부와는 별개다."""

import re
from urllib.parse import parse_qsl, urlencode, urlsplit


class NonPublicLink(ValueError):
    """허용된 공개 HTTPS 호스트가 아니다."""


class UnsafeQuery(ValueError):
    """민감 정보나 리다이렉트 쿼리를 포함한다."""


def normalize_public_link(url: str) -> str:
    if len(url) > 2048 or re.search(
        r'[\s\x00-\x1f\x7f-\x9f\\<>"\u200b-\u200f\u202a-\u202e\u2066-\u2069]|%(?![0-9a-fA-F]{2})',
        url,
    ):
        raise ValueError("올바르지 않은 주소입니다.")
    parts = urlsplit(url)
    host = parts.hostname or ""
    if (
        parts.scheme != "https"
        or parts.netloc.lower() not in (host, host + ":443")
        or len(host) > 253
        or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", host)
        or host.split(".")[-1]
        in [
            "alt",
            "arpa",
            "corp",
            "example",
            "home",
            "internal",
            "invalid",
            "intranet",
            "lan",
            "local",
            "localdomain",
            "localhost",
            "onion",
            "test",
        ]
        or host in {"bit.ly", "t.co", "tinyurl.com", "naver.me", "goo.gl"}
    ):
        raise NonPublicLink("공개 HTTPS 주소가 필요합니다.")
    query = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True, errors="strict"):
        if key.lower() in {
            "token",
            "access_token",
            "api_key",
            "apikey",
            "password",
            "secret",
            "signature",
            "redirect",
            "redirect_uri",
            "next",
            "url",
        }:
            raise UnsafeQuery("허용하지 않는 쿼리입니다.")
        if not key.lower().startswith("utm_") and key.lower() not in {"fbclid", "gclid"}:
            query.append((key, value))
    normalized = parts._replace(netloc=host, query=urlencode(query), fragment="").geturl()
    if len(normalized) > 2048:
        raise ValueError("정규화한 주소가 너무 깁니다.")
    return normalized
