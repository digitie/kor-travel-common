# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Map·Geo·Concierge·Manager의 공개 키 형식과 저장 지문 호환성."""

import string
from unittest.mock import patch

from kortravelcommon.public_api_keys import generate_public_api_key, hash_public_api_key


def test_each_character_uses_the_consumer_alphabet_and_secure_generator():
    alphabet = string.ascii_letters + string.digits
    sample = "AbcDef0123456789" * 2
    with patch("secrets.choice", side_effect=sample) as choose:
        assert generate_public_api_key() == sample
    assert len(choose.call_args_list) == 32
    assert all(call.args == (alphabet,) for call in choose.call_args_list)


def test_stored_digest_preserves_case_and_strips_outer_whitespace():
    sample = "AbcDef0123456789" * 2
    expected = "7493cecc630c21eacc64f97673f07f8648ba3d094610c379c9c4fd4042e29679"
    assert hash_public_api_key(" \t" + sample + "\n") == hash_public_api_key(sample) == expected
    assert hash_public_api_key(sample.lower()) != expected
    assert hash_public_api_key(sample[:16] + " " + sample[16:]) != expected
