# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""살아 있는 앞 run과 겹친 run은 기록된 skip으로 끝나고, 다른 예외는 그대로 실패한다."""

import asyncio
from types import SimpleNamespace

import pytest

from kortravelcommon.dagster_overlap import (
    OVERLAP_SKIP_REASON,
    has_overlap_skip,
    log_overlap_skip,
    overlap_skip,
    overlap_skip_result,
)


class AlreadyActive(RuntimeError):
    def __init__(self, run_id: str) -> None:
        super().__init__(run_id)
        self.run_id = run_id


class Expired(RuntimeError):
    pass


def _context():
    seen = SimpleNamespace(logs=[], metadata=[])
    context = SimpleNamespace(
        log=SimpleNamespace(info=lambda *args: seen.logs.append(args)),
        add_output_metadata=seen.metadata.append,
    )
    return context, seen


def test_overlap_becomes_recorded_skip() -> None:
    counted = []

    @overlap_skip(
        AlreadyActive,
        describe=lambda exc: {"active_run_id": exc.run_id, "reason": "overwrite", "skipped": 0},
        on_skip=lambda exc: counted.append(exc.run_id),
    )
    def collect(context, value):
        raise AlreadyActive("r-1")

    context, seen = _context()
    result = collect(context, 3)
    assert result == {"active_run_id": "r-1", "skipped": True, "reason": OVERLAP_SKIP_REASON}
    assert seen.metadata == [result]
    assert counted == ["r-1"]
    assert seen.logs
    assert has_overlap_skip(collect)
    assert collect.__name__ == "collect"


def test_other_errors_and_normal_returns_pass_through() -> None:
    @overlap_skip((AlreadyActive,), describe=lambda exc: {})
    def collect(context, fail):
        if fail:
            raise Expired("lease expired")
        return {"rows": 1}

    context, seen = _context()
    assert collect(context, False) == {"rows": 1}
    with pytest.raises(Expired):
        collect(context, True)
    assert seen.metadata == []


def test_failed_metric_fails_the_run_instead_of_silent_success() -> None:
    def broken(exc):
        raise OSError("metrics down")

    @overlap_skip(AlreadyActive, describe=lambda exc: {}, on_skip=broken)
    def collect(context):
        raise AlreadyActive("r")

    context, seen = _context()
    with pytest.raises(OSError):
        collect(context)
    assert seen.metadata == []


def test_describe_must_return_mapping() -> None:
    @overlap_skip(AlreadyActive, describe=lambda exc: ["x"])
    def collect(context):
        raise AlreadyActive("r")

    with pytest.raises(TypeError):
        collect(_context()[0])


@pytest.mark.parametrize("bad", [(), "x", ValueError("x"), (int,), None])
def test_rejects_non_exception_types(bad) -> None:
    with pytest.raises(TypeError):
        overlap_skip(bad, describe=lambda exc: {})


def test_unmarked_function() -> None:
    assert not has_overlap_skip(lambda context: None)


def test_async_compute_is_awaited_and_skipped() -> None:
    @overlap_skip(AlreadyActive, describe=lambda exc: {"active_run_id": exc.run_id})
    async def collect(context, fail):
        if fail:
            raise AlreadyActive("r-2")
        return {"rows": 2}

    context, seen = _context()
    assert asyncio.run(collect(context, False)) == {"rows": 2}
    result = asyncio.run(collect(context, True))
    assert result["skipped"] is True and seen.metadata == [result]
    assert has_overlap_skip(collect)


def test_generator_compute_is_rejected() -> None:
    def events(context):
        yield 1

    with pytest.raises(TypeError):
        overlap_skip(AlreadyActive, describe=lambda exc: {})(events)


def test_inline_result_for_per_dataset_loops() -> None:
    context, seen = _context()
    result = overlap_skip_result(AlreadyActive("r-3"), describe=lambda exc: {"id": exc.run_id})
    log_overlap_skip(context, result)
    assert result == {"id": "r-3", "skipped": True, "reason": OVERLAP_SKIP_REASON}
    assert seen.logs and seen.metadata == []
