# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from kortravelcommon.pool_status import PoolStatus, read_pool_status


@pytest.mark.parametrize("pool,reason", [(None, "uninitialized"), (object(), "unsupported")])
def test_absent_and_methodless_pools_are_not_empty_pools(pool, reason):
    assert read_pool_status(pool) == PoolStatus(
        None,
        None,
        None,
        None,
        {key: reason for key in ("size", "checkedin", "checkedout", "overflow")},
    )


def test_read_only_observers_preserve_zero_and_negative_overflow():
    pool = SimpleNamespace(
        size=Mock(return_value=5),
        checkedin=Mock(return_value=0),
        checkedout=Mock(return_value=0),
        overflow=Mock(return_value=-5),
        connect=Mock(),
        checkout=Mock(),
        status=Mock(),
    )
    assert read_pool_status(pool) == PoolStatus(5, 0, 0, -5, {})
    for method in (pool.size, pool.checkedin, pool.checkedout, pool.overflow):
        method.assert_called_once_with()
    for method in (pool.connect, pool.checkout, pool.status):
        method.assert_not_called()


def test_partial_failure_does_not_disclose_exception_or_erase_other_values():
    class PartialPool:
        @property
        def size(self):
            raise RuntimeError("private")

        def checkedin(self):
            raise ValueError("private")

        def checkedout(self):
            return 2

        overflow = None

    result = read_pool_status(PartialPool())
    assert result == PoolStatus(
        None, None, 2, None, {"size": "error", "checkedin": "error", "overflow": "unsupported"}
    )
    assert "private" not in repr(result)


@pytest.mark.parametrize("value", [False, -1, 1.5, None, "2"])
def test_invalid_count_is_not_coerced(value):
    result = read_pool_status(SimpleNamespace(size=lambda: value))
    assert result.size is None
    assert result.unavailable["size"] == "invalid"
