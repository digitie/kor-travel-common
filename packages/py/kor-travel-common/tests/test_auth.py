# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""프록시 주소와 인증 값 비교의 경계 조건."""

import hmac
from ipaddress import ip_address, ip_network
from unittest.mock import patch

import pytest

from kortravelcommon.auth import constant_time_equal, is_loopback_peer, peer_in_networks


def test_loopback_peer_preserves_ipaddress_semantics():
    assert is_loopback_peer("::1")
    assert is_loopback_peer("127.0.0.2")
    mapped = "::ffff:127.0.0.1"
    assert is_loopback_peer(mapped) == ip_address(mapped).is_loopback
    for peer in (None, "localhost", "127.0.0.1:80", "192.0.2.10", "127.0.0.1, ::1"):
        assert not is_loopback_peer(peer)


def test_peer_accepts_parsed_addresses_and_cidrs_without_widening_trust():
    networks = [ip_network("192.0.2.0/24"), "2001:db8::1/64"]
    assert peer_in_networks(ip_address("192.0.2.255"), networks)
    assert peer_in_networks("2001:db8::2", networks)
    assert not peer_in_networks("2001:db8:1::1", networks)
    assert not peer_in_networks("::ffff:192.0.2.1", networks)
    assert not peer_in_networks("192.0.2.1", [])


@pytest.mark.parametrize("peer", [None, "", "localhost", "127.0.0.1:80", "192.0.2.1, 127.0.0.1"])
def test_invalid_peer_never_matches(peer):
    assert not peer_in_networks(peer, ["0.0.0.0/0", "::/0"])


def test_bad_cidr_skips_only_that_entry_and_can_be_reported():
    invalid = []
    assert not peer_in_networks("127.0.0.1", ["invalid"])
    assert peer_in_networks(
        "127.0.0.1", ["bad", "127.0.0.1/8", "unused"], on_invalid_cidr=invalid.append
    )
    assert invalid == ["bad"]


@pytest.mark.parametrize("value", ["token", b"\xfftoken"])
def test_comparison_uses_digest_for_text_and_bytes(value):
    with patch("hmac.compare_digest", wraps=hmac.compare_digest) as compare:
        assert constant_time_equal(value, value)
        assert not constant_time_equal(value, value[:-1])
        assert compare.call_count == 2


def test_comparison_does_not_normalize_or_coerce_headers():
    assert not constant_time_equal(" token ", "token")
    assert not constant_time_equal("TOKEN", "token")
    assert not constant_time_equal("token", b"token")
    assert not constant_time_equal("tökén", "token")
    assert not constant_time_equal("tökén", "tökén")
