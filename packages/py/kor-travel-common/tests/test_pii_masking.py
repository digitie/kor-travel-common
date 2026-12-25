# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""개인정보 가림 규칙."""

import logging

import pytest

from kortravelcommon.pii_masking import (
    MASKED_IP,
    AccessLogIpMaskingFilter,
    mask_email,
    mask_emails_in_text,
    mask_ip,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("alice@example.com", "a***@example.com"), ("a@x.io", "a***@x.io"),
     ("@x.io", "***@x.io"), ("nobody", "***")],
)
def test_mask_email(value, expected):
    assert mask_email(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("203.0.113.77", "203.0.113.0"),
        ("203.0.113.77:51234", "203.0.113.0"),
        ("2001:db8:abcd:12::1", "2001:db8:abcd::"),
        ("[2001:db8:abcd:12::1]:443", "2001:db8:abcd::"),
        ("::ffff:198.51.100.9", "198.51.100.0"),
        ("testclient", MASKED_IP),
        ("", MASKED_IP),
    ],
)
def test_mask_ip(value, expected):
    assert mask_ip(value) == expected


def test_mask_emails_in_text():
    assert (
        mask_emails_in_text("/admin/users?q=alice%40example.com&x=bob@corp.co.kr")
        == "/admin/users?q=a***%40example.com&x=b***@corp.co.kr"
    )
    assert mask_emails_in_text("/plain") == "/plain"


def _record(name, args, msg="%s"):
    return logging.LogRecord(name, logging.INFO, __file__, 1, msg, args, None)


def test_access_record_masks_client_and_path():
    record = _record(
        "uvicorn.access",
        ("203.0.113.77:5000", "GET", "/u?e=alice@example.com", "1.1", 200),
        '%s - "%s %s HTTP/%s" %d',
    )
    assert AccessLogIpMaskingFilter().filter(record)
    assert record.getMessage() == '203.0.113.0 - "GET /u?e=a***@example.com HTTP/1.1" 200'


def test_access_client_is_masked_even_if_not_an_address():
    record = _record("uvicorn.access", ("weird", "GET", "/", "1.1", 200), "%s %s %s %s %d")
    AccessLogIpMaskingFilter().filter(record)
    assert record.args[0] == MASKED_IP


def test_other_records_only_mask_address_like_args():
    record = _record("uvicorn.error", ("198.51.100.4:1", "1.1", "v2"), "%s %s %s")
    AccessLogIpMaskingFilter().filter(record)
    assert record.args == ("198.51.100.0", "1.1", "v2")


def test_custom_access_logger_name():
    record = _record("gunicorn.access", ("x", "GET", "/", "1.1", 200), "%s %s %s %s %d")
    AccessLogIpMaskingFilter(access_loggers=("gunicorn.access",)).filter(record)
    assert record.args[0] == MASKED_IP


def test_masking_failure_falls_back(monkeypatch):
    import kortravelcommon.pii_masking as module

    def boom(_value):
        raise RuntimeError("x")

    monkeypatch.setattr(module, "mask_ip", boom)
    record = _record("uvicorn.error", ("198.51.100.4", "keep"), "%s %s")
    assert AccessLogIpMaskingFilter().filter(record)
    assert record.args == (MASKED_IP, "keep")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("/u?e=홍길동@example.com", "/u?e=홍***@example.com"),
        ("/u?e=o'brien@example.com", "/u?e=o***@example.com"),
        ("/u?e=user@예시.한국", "/u?e=u***@예시.한국"),
        ("/u?e=alice%2540example.com", "/u?e=a***%2540example.com"),
        ("/pkg/react@18.2.0", "/pkg/react@18.2.0"),
    ],
)
def test_mask_emails_in_text_edge_cases(value, expected):
    assert mask_emails_in_text(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "a" * 16000 + "@",
        "@" + "a" * 16000,
        "a@" + "a-" * 8000 + ".",
        "a@" + "a." * 8000,
        ("a" * 70 + "@") * 300,
        "%40" + "a" * 16000 + "%2540",
        "a@" * 8000,
        "a@" + "a." * 8000 + "1",
        "a." * 8000 + "@",
    ],
)
def test_mask_emails_in_text_is_linear(value):
    import time

    # 함께 도는 다른 시험에 밀린 시간은 빼고 CPU 시간만 잰다.
    started = time.process_time()
    mask_emails_in_text(value)
    assert time.process_time() - started < 0.5  # 실측 2~90 ms. 제곱으로 늘면 넘는다.


def test_mask_emails_in_text_long_local_part_still_masked():
    # 64자를 넘는 로컬 부분도 @ 앞 64자 범위는 가려진다(앞부분은 이메일 형식 밖이라 남는다).
    masked = mask_emails_in_text("x" * 100 + "@example.com")
    assert masked.endswith("***@example.com") and "x" * 100 not in masked
