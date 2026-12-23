# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
# Origin: kor-travel-transport@da17d77fb857def4430e476983ec271418eb0658 backend/app/core/http_metrics.py
# Derived-From: _secret_gauges
# Modified: 2026-12-23 — 접두를 인자로 받고 "아직 읽지 못함"을 더했다. scrape 때 DB를 읽지 않는다.
"""풀 수 없는 외부 API 키가 있는지를 사유별로 내는 지표.

이름은 앱들이 이미 쓰는 ``{prefix}_secret_unreadable{code}``다. 값은 0이나 1이고, 이름표에 키 이름을
넣지 않는다. 경보 예시는 ``docs/runbooks/provider-keys-adoption.md``에 있다.
"""

from __future__ import annotations

import re
from typing import Final

from ..secrets import SECRET_DECRYPT_FAILED, SECRET_KEY_MISSING
from ._rules import PROVIDER_KEYS_NOT_LOADED
from ._runtime import AsyncProviderKeys, ProviderKeys

__all__ = ["UNREADABLE_CODES", "provider_keys_exposition"]

UNREADABLE_CODES: Final = (SECRET_KEY_MISSING, SECRET_DECRYPT_FAILED, PROVIDER_KEYS_NOT_LOADED)
_PREFIX = re.compile(r"[a-z][a-z0-9_]*")


def provider_keys_exposition(prefix: str, keys: ProviderKeys | AsyncProviderKeys) -> bytes:
    """scrape 한 번분의 노출 텍스트. 앱의 지표 뒤에 이어 붙인다.

    메모리에 있는 상태만 본다. 요청이 없어도 값이 맞으려면 ``watch``를 띄운 프로세스에서 쓴다.
    한 번도 읽어 보지 않은 것은 고장이 아니므로 읽기가 실패한 뒤에만 ``PROVIDER_KEYS_NOT_LOADED``가
    1이 된다.
    """
    if not isinstance(prefix, str) or _PREFIX.fullmatch(prefix) is None:
        raise ValueError("prefix는 ^[a-z][a-z0-9_]*$ 형식이어야 합니다")
    codes = set(keys.blocked().values())
    if not keys.read_failed:
        codes.discard(PROVIDER_KEYS_NOT_LOADED)
    name = f"{prefix}_secret_unreadable"
    lines = [
        f"# HELP {name} 1 if a stored provider API key cannot be used, by reason.",
        f"# TYPE {name} gauge",
        *(f'{name}{{code="{code}"}} {int(code in codes)}' for code in UNREADABLE_CODES),
    ]
    return ("\n".join(lines) + "\n").encode()
