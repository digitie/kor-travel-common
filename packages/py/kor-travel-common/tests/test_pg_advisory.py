# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""advisory lock 키 규약(Map·Geo와 같은 값)과 인자 검증.

DB 동작은 tests/ops/test_pg_advisory_pg.py가 본다.
"""

from __future__ import annotations

import enum
import hashlib
import zlib

import pytest

pytest.importorskip("sqlalchemy")

from kortravelcommon.pg_advisory import (  # noqa: E402
    LockBusy,
    _fn,
    _lock_id,
    advisory_lock_key,
    mutex_key,
    namespaced_lock_key,
)


def _map_key(key: str) -> int:
    # Map src/kortravelmap/infra/advisory_lock.py 원식 그대로
    digest = hashlib.blake2b(key.encode("utf-8"), digest_size=8).digest()
    return (int.from_bytes(digest, "big") % 2**64) - 2**63


@pytest.mark.parametrize("key", ["import:python-mois-api:bulk", "alembic-upgrade", "한글:키"])
def test_string_key_matches_map(key: str) -> None:
    assert advisory_lock_key(key) == _map_key(key)
    assert -(2**63) <= advisory_lock_key(key) < 2**63


def test_namespaced_key_matches_geo() -> None:
    namespace = 0x4B47_0010
    assert namespaced_lock_key(namespace) == namespace << 32
    expected = (namespace << 32) | (zlib.crc32(b"set-7") & 0xFFFF_FFFF)
    assert namespaced_lock_key(namespace, "set-7") == expected
    assert 0 < namespaced_lock_key(2**31 - 1, "x") < 2**63

    class Namespace(enum.IntEnum):
        LOAD_FULL_BATCH = 0x4B47_0010

    assert namespaced_lock_key(Namespace.LOAD_FULL_BATCH, "set-7") == expected
    assert type(namespaced_lock_key(Namespace.LOAD_FULL_BATCH)) is int
    for bad in (-1, 2**31, True, 1.0, "1"):
        with pytest.raises(ValueError):
            namespaced_lock_key(bad)  # type: ignore[arg-type]


def test_mutex_key_and_lock_id_validation() -> None:
    assert mutex_key("import", "python-mois-api", "bulk") == "import:python-mois-api:bulk"
    assert mutex_key("alembic-upgrade") == "alembic-upgrade"
    with pytest.raises(ValueError):
        mutex_key("import", "")
    with pytest.raises(ValueError):
        advisory_lock_key("")
    assert _lock_id(5) == 5 and _lock_id("a") == advisory_lock_key("a")
    with pytest.raises(ValueError):
        _lock_id(2**63)
    with pytest.raises(TypeError):
        _lock_id(True)
    with pytest.raises(TypeError):
        _lock_id(1.5)  # type: ignore[arg-type]
    busy = LockBusy(7, "import:x")
    assert busy.key == 7 and "import:x" in str(busy)


def test_shared_lock_sql_and_validation() -> None:
    assert _fn("pg_advisory_lock", False) == "SELECT pg_advisory_lock(:lock_id)"
    assert _fn("pg_advisory_lock", True) == "SELECT pg_advisory_lock_shared(:lock_id)"
    assert (
        _fn("pg_try_advisory_xact_lock", True)
        == "SELECT pg_try_advisory_xact_lock_shared(:lock_id)"
    )
    assert _fn("pg_advisory_unlock", True) == "SELECT pg_advisory_unlock_shared(:lock_id)"
    with pytest.raises(TypeError):
        _fn("pg_advisory_lock", 1)  # type: ignore[arg-type]
