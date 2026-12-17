# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-weather@b54d0535 packages/kor-travel-weather-dagster/src/kortravelweather_dagster/overlap.py
# 원천 경로를 정확히 보존하는 출처 주석은 한 줄 길이 예외다.
# ruff: noqa: E501
# Modified: 2026-12-17 — 앱 예외·지표를 주입받는 decorator factory와 결과 함수로 바꾸고 async compute를 지원했다.
"""살아 있는 앞 run과 겹친 수집 run을 실패가 아니라 기록된 skip으로 끝낸다.

schedule은 시계대로 발화하므로 느린 run이 아직 게시 중일 때 다음 tick이 온다. 앱의 수집 시작이
"앞 run이 lease 안에서 살아 있다"는 전용 예외(Weather ``SyncRunAlreadyActive``)를 던지면, 일은
앞 run이 하고 있으므로 새 run은 이유를 남기고 SUCCESS로 끝난다. lease가 만료된 앞 run 같은 다른
예외는 그대로 올라가 run을 실패시킨다.

판정(어느 예외가 "살아 있는 겹침"인가)과 skip 기록(metadata·지표)은 앱이 주입한다. Dagster를
import하지 않는다 — ``context``는 ``log.info``와 ``add_output_metadata``만 쓴다.

여러 dataset을 한 compute 안에서 도는 경로는 decorator 대신 ``overlap_skip_result``·
``log_overlap_skip``으로 dataset마다 skip을 기록한다.
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable, Mapping
from typing import Any, TypeVar

_F = TypeVar("_F", bound=Callable[..., Any])

OVERLAP_SKIP_REASON = "already_running"
#: decorator를 거친 compute 함수에 다는 표식. 앱 시험이 "모든 수집 asset이 이 경계를 지난다"를
#: 이 속성으로 확인한다.
OVERLAP_MARKER = "skips_live_overlap"


def _exceptions(
    overlap: type[BaseException] | tuple[type[BaseException], ...],
) -> tuple[type[BaseException], ...]:
    exceptions = overlap if isinstance(overlap, tuple) else (overlap,)
    if not exceptions or not all(
        isinstance(item, type) and issubclass(item, BaseException) for item in exceptions
    ):
        raise TypeError("overlap에는 예외 형식(또는 그 tuple)을 줍니다.")
    return exceptions


def overlap_skip_result(
    exc: BaseException,
    *,
    describe: Callable[[Any], Mapping[str, Any]],
    on_skip: Callable[[Any], None] | None = None,
) -> dict[str, Any]:
    """겹침 예외 하나의 skip 결과. ``describe(exc)``에 ``skipped=True``·``reason``을 덧붙인다.

    앱 값은 두 key를 덮지 못한다. ``on_skip(exc)``(지표 등)이 실패하면 그 예외가 올라간다 —
    기록 없이 조용히 성공하지 않는다.
    """
    described = describe(exc)
    if not isinstance(described, Mapping):
        raise TypeError("describe는 Mapping을 돌려줘야 합니다.") from exc
    result = {**described, "skipped": True, "reason": OVERLAP_SKIP_REASON}
    if on_skip is not None:
        on_skip(exc)
    return result


def log_overlap_skip(context: Any, result: Mapping[str, Any]) -> None:
    context.log.info(
        "앞 실행이 아직 진행 중이라 이번 실행은 건너뜁니다: %s",
        {key: value for key, value in result.items() if key != "skipped"},
    )


def overlap_skip(
    overlap: type[BaseException] | tuple[type[BaseException], ...],
    *,
    describe: Callable[[Any], Mapping[str, Any]],
    on_skip: Callable[[Any], None] | None = None,
) -> Callable[[_F], _F]:
    """``overlap`` 예외를 skip 결과(dict)로 바꾸는 decorator를 만든다.

    결과는 ``context.add_output_metadata``에 싣고 compute의 반환값으로 돌려준다. 동기·async
    compute를 받는다. event를 yield하는 generator compute는 반환값으로 skip을 낼 수 없어 거절한다.
    """
    exceptions = _exceptions(overlap)
    if not callable(describe) or (on_skip is not None and not callable(on_skip)):
        raise TypeError("describe·on_skip은 호출 가능해야 합니다.")

    def skip(context: Any, exc: BaseException) -> dict[str, Any]:
        result = overlap_skip_result(exc, describe=describe, on_skip=on_skip)
        log_overlap_skip(context, result)
        context.add_output_metadata(result)
        return result

    def decorate(compute: _F) -> _F:
        if inspect.isgeneratorfunction(compute) or inspect.isasyncgenfunction(compute):
            raise TypeError("generator compute에는 overlap_skip을 쓸 수 없습니다.")
        if inspect.iscoroutinefunction(compute):

            @functools.wraps(compute)
            async def async_wrapper(context: Any, *args: Any, **kwargs: Any) -> Any:
                try:
                    return await compute(context, *args, **kwargs)
                except exceptions as exc:
                    return skip(context, exc)

            wrapper: Any = async_wrapper
        else:

            @functools.wraps(compute)
            def sync_wrapper(context: Any, *args: Any, **kwargs: Any) -> Any:
                try:
                    return compute(context, *args, **kwargs)
                except exceptions as exc:
                    return skip(context, exc)

            wrapper = sync_wrapper
        setattr(wrapper, OVERLAP_MARKER, True)
        return wrapper  # type: ignore[no-any-return]

    return decorate


def has_overlap_skip(compute: Callable[..., Any]) -> bool:
    """``compute``가 ``overlap_skip`` 경계를 지나는가(앱 시험용)."""
    return getattr(compute, OVERLAP_MARKER, False) is True
