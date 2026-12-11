# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Dagster run 하나가 띄우는 Python 프로세스와 run 수를 줄이는 executor·job 도구.

Weather(`kortravelweather_dagster.runtime`)와 Transport(`app.dagster.runtime`)가 같은 이름·의미로
따로 두던 것을 합쳤다. Dagster와 표준 라이브러리만 쓰고 소비자의 설정·태그 이름을 모른다.

배경(2026-12-11 odroid 실측): 공용 instance는 `DefaultRunLauncher`라 run마다 code server가 run
worker 프로세스를 새로 띄워 code location 전체를 다시 import한다(import CPU 약 15~26초).
`multiprocess_executor`는 여기에 **step마다** 자식 프로세스를 하나 더 띄워 같은 import를 반복한다.

- `SINGLE_PROCESS_EXECUTOR`: step을 run worker 안에서 차례로 실행한다. run 하나 = 프로세스 하나.
  run 종료 요청은 op 본문 안에서 `DagsterExecutionInterruptedError`로 받는다. 단 op `RetryPolicy`의
  대기(`delay`)와 `RetryRequested(seconds_to_wait=...)`의 대기는 op 밖 실행 loop의 `time.sleep`이라
  종료 요청·`dagster/max_runtime`·배포 drain을 그 대기가 끝날 때까지 보지 않는다(2026-12-11
  Transport 적대 리뷰 재현: 종료까지 40초 vs 8초).
- `RETRY_WAIT_EXECUTOR`: op `RetryPolicy` 대기가 있는 job용. step마다 자식 프로세스를 띄우지만
  재시도 대기 중에도 종료 요청을 바로 처리한다.
- `executor_for(*ops, op_retry_policy=None)`: 위 둘 중 하나를 고른다. 재시도 대기가 있는 op가
  하나라도 있거나 job 수준 기본 재시도(`op_retry_policy`)에 대기가 있으면 `RETRY_WAIT_EXECUTOR`다.
- `single_process_job`: `@job`과 같되 executor를 `SINGLE_PROCESS_EXECUTOR`로 고정한다.
- `consolidated_job`: 같은 주기의 독립 사슬 여러 개를 run 하나에 담는다.
- `escalate_run_tag`: 여러 op가 한 run의 요약 태그를 나눠 쓸 때 더 나쁜 값으로만 올린다.

재시도 대기의 두 전략: (1) `RetryPolicy(delay=...)`를 쓰는 job은 `executor_for`가
`RETRY_WAIT_EXECUTOR`를 고른다. (2) in-process를 유지하려면 대기를 op 안에서 끝내고
`seconds_to_wait=0`으로 재시도를 요청한다(`kortravelcommon.dagster_retry.retry_in_op`).

**step 여러 개를 한 run에 담을 때의 대가**(한 프로세스에서 직렬이다):

- 느림을 격리하지 않는다. op 안의 재시도 대기나 느린 step이 독립된 다른 step도 막는다.
  multiprocess executor는 재시도 대기 중인 step을 두고 다른 준비된 step을 돌린다
  (Weather 리뷰 재현: 7.9초 → 12.9초).
- 프로세스 장애를 격리하지 않는다. 한 step의 OOM·segfault가 run worker를 죽이면 같은 run의
  모든 step을 잃는다. 무거운 step을 차례로 돌리면 RSS가 step 사이에 쌓인다.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from dagster import (
    ExecutorDefinition,
    JobDefinition,
    OpDefinition,
    RetryPolicy,
    in_process_executor,
    job,
    multiprocess_executor,
)

__all__ = [
    "RETRY_WAIT_EXECUTOR",
    "SINGLE_PROCESS_EXECUTOR",
    "STEP_PRIORITY_TAG",
    "consolidated_job",
    "escalate_run_tag",
    "executor_for",
    "policy_waits",
    "single_process_job",
]

#: step을 run worker 프로세스 안에서 차례로 실행한다. `multiprocess_executor.configured(
#: {"max_concurrent": 1})`와 실행 순서·직렬성은 같고 step마다 자식 프로세스를 띄우지 않는다.
SINGLE_PROCESS_EXECUTOR = in_process_executor
#: 재시도 대기가 있는 job의 executor. 재시도 대기 중에도 종료 요청을 바로 처리한다.
RETRY_WAIT_EXECUTOR = multiprocess_executor.configured(
    {"max_concurrent": 1}, name="retry_wait_multiprocess"
)

#: 실행 계획이 같은 차례에 실행할 수 있는 step을 고르는 우선순위 op 태그(클수록 먼저). run 큐의
#: `dagster/priority`(job 태그)와 이름은 같지만 op 호출 태그라 run 순서에는 영향이 없다.
STEP_PRIORITY_TAG = "dagster/priority"
#: consolidated_job이 정하는 인자 — `job_kwargs`로 덮지 않는다.
_RESERVED_JOB_KWARGS = frozenset({"name", "tags", "description", "executor_def"})


def policy_waits(policy: RetryPolicy | None) -> bool:
    """재시도 전에 executor가 기다리는 정책인가(재시도가 있고 `delay`가 0이 아니다)."""
    return policy is not None and policy.max_retries > 0 and bool(policy.delay)


def executor_for(
    *ops: OpDefinition, op_retry_policy: RetryPolicy | None = None
) -> ExecutorDefinition:
    """op들에 맞는 executor.

    재시도 대기가 있는 op가 하나라도 있거나, job 수준 `op_retry_policy`(모든 op의 기본 재시도)에
    대기가 있으면 `RETRY_WAIT_EXECUTOR`, 아니면 `SINGLE_PROCESS_EXECUTOR`다.
    """
    if policy_waits(op_retry_policy) or any(policy_waits(node.retry_policy) for node in ops):
        return RETRY_WAIT_EXECUTOR
    return SINGLE_PROCESS_EXECUTOR


def single_process_job(**job_kwargs: Any) -> Callable[[Callable[..., Any]], JobDefinition]:
    """`@job`과 같되 executor를 `SINGLE_PROCESS_EXECUTOR`로 고정한다.

    재시도 대기(`RetryPolicy.delay`)가 있는 op는 넣지 않는다(`executor_for`). 대기가 있는 job 수준
    `op_retry_policy`는 거절한다.
    """
    if "executor_def" in job_kwargs:
        raise TypeError("single_process_job은 executor를 고정한다(executor_def를 넘기지 않는다).")
    if policy_waits(job_kwargs.get("op_retry_policy")):
        raise TypeError(
            "재시도 대기가 있는 op_retry_policy는 in-process에서 종료 요청을 막는다"
            "(executor_for로 RETRY_WAIT_EXECUTOR를 고른다)."
        )
    return job(executor_def=SINGLE_PROCESS_EXECUTOR, **job_kwargs)


def _aliases(chains: Sequence[tuple[OpDefinition, ...]]) -> list[list[str]]:
    """같은 op의 둘째 등장부터 `<op 이름>_<n>`(다른 op 이름·앞 별칭과 겹치지 않는 가장 작은 n)."""
    taken = {node.name for chain in chains for node in chain}
    seen: set[str] = set()
    names: list[list[str]] = []
    for chain in chains:
        chain_names = []
        for node in chain:
            if node.name not in seen:
                seen.add(node.name)
                chain_names.append(node.name)
                continue
            suffix = 1
            while f"{node.name}_{suffix}" in taken:
                suffix += 1
            alias = f"{node.name}_{suffix}"
            taken.add(alias)
            chain_names.append(alias)
        names.append(chain_names)
    return names


def consolidated_job(
    *,
    name: str,
    chains: Sequence[Sequence[OpDefinition]],
    tags: Mapping[str, str] | None = None,
    description: str | None = None,
    **job_kwargs: Any,
) -> JobDefinition:
    """독립 사슬 여러 개를 run 하나로 실행하는 job.

    `chains`의 각 항목은 op의 사슬이다. 사슬의 첫 op는 입력이 없고, 다음 op는 앞 op의 출력을 첫
    입력으로 받는다(`prepare(collect())`). 사슬끼리는 의존하지 않는다 — 한 사슬의 op가 예외로
    실패하면 그 사슬의 뒤 op만 건너뛰고 다른 사슬은 실행된다. run 상태는 실패한 op가 하나라도
    있으면 FAILURE다. 느림·프로세스 장애는 격리하지 않는다(모듈 설명).

    실행 순서(직렬): 모든 사슬의 **첫 op**를 선언 순서대로 먼저, 그다음 꼬리 op들을 선언
    순서대로(op 호출 태그 `STEP_PRIORITY_TAG`로 고정한다 — 이름 순서와 무관).

    같은 op가 여러 번 나오면 둘째부터 `<op 이름>_<n>` 별칭을 붙인다. executor는 `executor_for`가
    op들과 `op_retry_policy`로 고른다. 나머지 `@job` 인자(`resource_defs`, `config`, `hooks`,
    `op_retry_policy` 등)는 `job_kwargs`로 넘긴다.
    """
    reserved = _RESERVED_JOB_KWARGS & set(job_kwargs)
    if reserved:
        raise TypeError(f"consolidated_job이 정하는 인자는 넘기지 않는다: {sorted(reserved)}")
    normalized = [tuple(chain) for chain in chains]
    if not normalized or any(not chain for chain in normalized):
        raise ValueError("consolidated_job에는 비어 있지 않은 사슬이 하나 이상 필요합니다.")
    for chain in normalized:
        for node in chain:
            if not isinstance(node, OpDefinition):
                raise TypeError(f"사슬의 항목은 op여야 합니다: {node!r}")
    head_count = len(normalized)
    tail_count = sum(len(chain) - 1 for chain in normalized)
    # 별칭은 정의 시점에 한 번 정한다(사슬 순서대로 결정적이다).
    names = _aliases(normalized)

    def body() -> None:
        tail_rank = 0
        for index, chain in enumerate(normalized):
            output = None
            for position, node in enumerate(chain):
                alias = names[index][position]
                invocation = node.alias(alias) if alias != node.name else node
                if position == 0:
                    priority = tail_count + head_count - index
                    output = invocation.tag({STEP_PRIORITY_TAG: str(priority)})()
                else:
                    tail_rank += 1
                    output = invocation.tag(
                        {STEP_PRIORITY_TAG: str(tail_count - tail_rank)}
                    )(output)

    body.__name__ = name
    executor = executor_for(
        *(node for chain in normalized for node in chain),
        op_retry_policy=job_kwargs.get("op_retry_policy"),
    )
    return job(
        name=name,
        tags=dict(tags or {}),
        description=description,
        executor_def=executor,
        **job_kwargs,
    )(body)


def escalate_run_tag(
    context: Any,
    key: str,
    value: str,
    ranks: Mapping[str, int],
    *,
    deferred_warning: str | None = None,
) -> bool:
    """자기 run의 요약 태그 `key`를 `ranks`상 더 나쁜(큰) 값으로만 올린다.

    부가 기록 장애로 op를 실패시키지 않는다. `ranks`에 없는 값이나 이미 같거나 더 나쁜 값이 있으면
    아무것도 하지 않는다. 바꿨으면 True. 한 run의 op는 직렬 executor에서 차례로 돌므로 읽고-쓰기
    사이에 다른 op가 끼지 않는다. 기록이 실패하면 `deferred_warning`(기본
    `RUN_TAG_DEFERRED key=<key>`) 한 줄을 op 로그에 남긴다.
    """
    if value not in ranks:
        return False
    try:
        instance = getattr(context, "instance", None)
        run_id = getattr(context, "run_id", None)
        if instance is None or not run_id:
            return False
        run = instance.get_run_by_id(run_id)
        if run is None:
            return False
        previous = (getattr(run, "tags", None) or {}).get(key)
        if previous in ranks and ranks[previous] >= ranks[value]:
            return False
        instance.add_run_tags(run_id, {key: value})
        return True
    except Exception:  # noqa: BLE001 — 요약 태그는 관측 보조다.
        with contextlib.suppress(Exception):
            context.log.warning(deferred_warning or f"RUN_TAG_DEFERRED key={key}")
        return False
