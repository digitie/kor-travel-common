# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-map@b4489a1d7 packages/kor-travel-map-dagster/src/kortravelmap/dagster/run_heartbeat.py
# 원천 경로를 정확히 보존하는 출처 주석은 한 줄 길이 예외다.
# ruff: noqa: E501
# Modified: 2026-12-17 — Map 고정 이름·tag를 인자로 받는 factory로 바꿨다.
"""run 완주 게이트(``kortravelcommon.dagster_run_completion``)의 탐침 job — 아무것도 하지 않고 끝나는 run.

게이트가 재는 것은 launch → 큐 → launcher → worker → step → 종결 이벤트라는 **경로**이고 job 내용이
아니다. 그래서 탐침은 resource·run config·상류 호출·DB 쓰기·pool·retry가 없는 in-process job이다.
남는 쓰기는 Dagster 자신의 run·event 행과 기본 ``io_manager``가 ``local_artifact_storage`` 아래에
남기는 작은 pickle뿐이며, 그 로컬 쓰기 축을 실측하는 것이 의도다.

이 모듈은 ``dagster``·``collections``·``typing`` 밖을 import하지 않는다(Map lint 시험이 op 모듈의
import를 허용 목록으로 결박한다 — DB driver·HTTP client가 닿을 이름이 없어야 한다).
"""

from collections.abc import Mapping
from typing import Any

from dagster import MAX_RUNTIME_SECONDS_TAG, in_process_executor, job, op

#: 회수 상한. 수 초면 끝나는 run이 5분을 넘기면 그것 자체가 고장이고 run monitoring이 이 상한으로
#: 슬롯을 돌려준다.
PROBE_MAX_RUNTIME_SECONDS = 300


def heartbeat_probe_job(name: str, *, tags: Mapping[str, str] | None = None) -> Any:
    """아무것도 읽거나 쓰지 않고 run id만 출력하는 탐침 job. schedule을 두지 않는다.

    ``tags``는 앱의 범위 tag(``dagster/priority`` 등)다. ``dagster/max_runtime``은 고정이다.
    """
    if (
        not isinstance(name, str)
        or not name.isascii()
        or not name.isidentifier()
        or len(name) > 128
    ):
        raise ValueError("탐침 job 이름이 올바르지 않습니다.")
    merged = dict(tags or {})
    if MAX_RUNTIME_SECONDS_TAG in merged:
        raise ValueError("탐침 run 상한은 고정이다.")
    merged[MAX_RUNTIME_SECONDS_TAG] = str(PROBE_MAX_RUNTIME_SECONDS)

    @op(
        name=f"{name}_emit",
        description="아무것도 읽거나 쓰지 않고 run id만 출력한다 — run 실행 경로 탐침.",
    )
    def emit(context) -> dict[str, str]:
        context.log.info("run heartbeat: run_id=%s", context.run_id)
        return {"run_id": context.run_id}

    @job(
        name=name,
        executor_def=in_process_executor,
        tags=merged,
        description=(
            "run 완주 게이트 탐침. resource·run config·상류 호출·DB 쓰기 없이 수 초 안에 끝나며 "
            "launch부터 종결 이벤트까지 run 실행 경로만 지난다. schedule이 없다."
        ),
    )
    def probe() -> None:
        emit()

    return probe
