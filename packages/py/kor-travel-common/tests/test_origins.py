# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""운영 콘솔 허용 목록의 공통 형식과 앱별 HTTP 경계를 확인한다."""

import pytest

from kortravelcommon.origins import normalize_origin


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (" HTTPS://ExAmPle.org:443/ ", "https://example.org"),
        ("https://Example.org:65535", "https://example.org:65535"),
        ("https://[2001:DB8::a]:443", "https://[2001:db8::a]"),
        ("https://[::1]:9001/", "https://[::1]:9001"),
        ("https://192.0.2.7:80", "https://192.0.2.7:80"),
        ("https://xn--3e0b707e.example", "https://xn--3e0b707e.example"),
    ],
)
def test_weather_geo_and_transport_origin(raw, expected):
    assert normalize_origin(raw) == expected
    assert normalize_origin(expected) == expected


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1", "[::1]"])
def test_transport_loopback_opt_in(host):
    raw = f"http://{host}:80/"
    assert normalize_origin(raw) is None
    assert normalize_origin(raw, http="loopback") == f"http://{host}"


@pytest.mark.parametrize("host", ["localhost.example", "127.0.0.2", "example.org", "[::2]"])
def test_concierge_local_http_is_separate_from_transport(host):
    raw = f"http://{host}:8080"
    assert normalize_origin(raw) is None
    assert normalize_origin(raw, http="loopback") is None
    assert normalize_origin(raw, http="allow") == raw


@pytest.mark.parametrize(
    "raw",
    [
        "", "null", "*", "https://*", "https://*.example", "https://", "//host", "ws://host",
        "https://@host", "https://user@host", "https://host/path", "https://host//",
        "https://host?", "https://host#", "https://host:0", "https://host:", "https://host:+80",
        "https://host:65536", "https://host\\other", "https://h\tost", "https://host\n",
        "https://h\x00ost", "https://host,https://other", "https://[::1]other", "https://[::1",
        "https://[2001:db8::1%25eth0]", "https://host%40other", "https://a..b", "https://127.1",
        "http://0x7f000001", "http://0177.0.0.1", "http://2130706433", "https://ſite.example",
    ],
)
def test_reject_ambiguous_or_non_origin_values_even_in_development(raw):
    assert normalize_origin(raw, http="allow") is None
