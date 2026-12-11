# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""run 하나 = 프로세스 하나 executor·통합 job 계약(Transport·Weather 시험에서 옮김).

- 단일 프로세스 executor와 재시도 대기가 있는 job의 executor 선택(op·job 수준 정책).
- 독립 사슬의 실패 격리·실행 순서·별칭 충돌, job 인자 전달.
- run 요약 태그의 단조 상향.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from dagster import (
    DagsterEventType,
    Failure,
    Field,
    ResourceDefinition,
    RetryPolicy,
    op,
    success_hook,
)

from kortravelcommon.dagster_runtime import (
    RETRY_WAIT_EXECUTOR,
    SINGLE_PROCESS_EXECUTOR,
    STEP_PRIORITY_TAG,
    consolidated_job,
    escalate_run_tag,
    executor_for,
    policy_waits,
    single_process_job,
)

ORDER: list[str] = []


# 이름 순서(aa < mm < zz)가 기대 실행 순서(zz → mm → aa)와 반대가 되게 지었다 — 순서가 우선순위
# 태그에서 나오는지 본다.
@op(config_schema={"fail": Field(bool, default_value=False, is_required=False)})
def zz_head(context) -> str:
    ORDER.append("zz_head")
    if context.op_config["fail"]:
        raise Failure(description="zz failed", allow_retries=False)
    return "z"


@op
def aa_tail(_context, upstream: str) -> str:
    ORDER.append(f"aa_tail:{upstream}")
    return upstream + "!"


@op
def mm_head(_context) -> str:
    ORDER.append("mm_head")
    return "m"


@op
def relay(_context, upstream: str) -> str:
    ORDER.append(f"relay:{upstream}")
    return upstream + "+"


@op(name="relay_1")
def relay_named_like_an_alias(_context, upstream: str) -> str:
    ORDER.append(f"relay_1:{upstream}")
    return upstream + "#"


@op(retry_policy=RetryPolicy(max_retries=1, delay=60))
def waits_before_retry(_context) -> None:
    return None


@op(retry_policy=RetryPolicy(max_retries=2))
def retries_immediately(_context) -> None:
    return None


def _started(result) -> list[str]:
    return [
        event.step_key
        for event in result.all_events
        if event.event_type == DagsterEventType.STEP_START
    ]


def test_consolidated_job_runs_heads_in_declared_order_before_tails_in_one_process():
    ORDER.clear()
    combined = consolidated_job(
        name="combined", chains=[(zz_head, aa_tail), (mm_head,)], tags={"x": "1"}
    )
    assert combined.executor_def is SINGLE_PROCESS_EXECUTOR
    assert combined.tags["x"] == "1"
    result = combined.execute_in_process()
    assert result.success
    # 첫 op들이 선언 순서대로 먼저, 꼬리는 그 뒤. 이름 순서와 반대다.
    assert ORDER == ["zz_head", "mm_head", "aa_tail:z"]
    assert _started(result) == ["zz_head", "mm_head", "aa_tail"]
    assert combined.graph.node_named("zz_head").tags[STEP_PRIORITY_TAG] == "3"
    # 선언 순서를 바꾸면 실행 순서도 바뀐다.
    ORDER.clear()
    swapped = consolidated_job(name="swapped", chains=[(mm_head,), (zz_head, aa_tail)])
    assert _started(swapped.execute_in_process()) == ["mm_head", "zz_head", "aa_tail"]


def test_consolidated_job_isolates_an_exception_in_one_chain():
    ORDER.clear()
    combined = consolidated_job(name="isolated", chains=[(zz_head, aa_tail), (mm_head,)])
    result = combined.execute_in_process(
        run_config={"ops": {"zz_head": {"config": {"fail": True}}}}, raise_on_error=False
    )
    assert not result.success
    # 실패한 사슬의 꼬리만 건너뛰고 다른 사슬은 실행된다.
    assert ORDER == ["zz_head", "mm_head"]
    assert _started(result) == ["zz_head", "mm_head"]
    assert result.output_for_node("mm_head") == "m"


def test_consolidated_job_aliases_repeated_ops_without_colliding_with_other_names():
    ORDER.clear()
    # 같은 op가 한 사슬에 세 번 + 다른 op가 이미 `relay_1`이라는 이름을 쓴다.
    combined = consolidated_job(
        name="repeated",
        chains=[(zz_head, relay, relay, relay), (mm_head, relay_named_like_an_alias)],
    )
    assert set(combined.graph.node_names()) == {
        "zz_head", "relay", "relay_2", "relay_3", "mm_head", "relay_1",
    }
    assert combined.execute_in_process().success
    assert ORDER[:2] == ["zz_head", "mm_head"]
    assert sorted(ORDER[2:]) == ["relay:z", "relay:z+", "relay:z++", "relay_1:m"]
    assert ORDER.index("relay:z") < ORDER.index("relay:z+") < ORDER.index("relay:z++")


def test_consolidated_job_passes_other_job_arguments_through():
    hook_calls: list[str] = []

    @success_hook
    def record(context) -> None:
        hook_calls.append(context.op.name)

    combined = consolidated_job(
        name="passthrough",
        chains=[(mm_head,)],
        resource_defs={"marker": ResourceDefinition.hardcoded_resource(1)},
        hooks={record},
        op_retry_policy=RetryPolicy(max_retries=2),
    )
    assert "marker" in combined.resource_defs
    assert combined.op_retry_policy.max_retries == 2
    # 대기 없는 job 수준 재시도는 in-process를 유지한다.
    assert combined.executor_def is SINGLE_PROCESS_EXECUTOR
    assert combined.execute_in_process().success
    assert hook_calls == ["mm_head"]
    with pytest.raises(TypeError):
        consolidated_job(name="bad", chains=[(mm_head,)], executor_def=SINGLE_PROCESS_EXECUTOR)


def test_consolidated_job_with_a_waiting_job_retry_policy_keeps_an_interruptible_executor():
    """job 수준 `op_retry_policy`의 대기도 in-process에서 종료 요청을 막는다."""
    combined = consolidated_job(
        name="job_policy_waits",
        chains=[(mm_head,)],
        op_retry_policy=RetryPolicy(max_retries=2, delay=30),
    )
    assert combined.executor_def is RETRY_WAIT_EXECUTOR


def test_ops_that_wait_before_retry_keep_an_interruptible_executor():
    # in-process executor의 재시도 대기는 막힌 sleep이라 그동안 종료 요청을 못 본다.
    assert executor_for(mm_head) is SINGLE_PROCESS_EXECUTOR
    assert executor_for(mm_head, retries_immediately) is SINGLE_PROCESS_EXECUTOR
    assert executor_for(mm_head, waits_before_retry) is RETRY_WAIT_EXECUTOR
    assert consolidated_job(
        name="waits", chains=[(waits_before_retry,)]
    ).executor_def is RETRY_WAIT_EXECUTOR
    waiting = RetryPolicy(max_retries=2, delay=30)
    assert executor_for(mm_head, op_retry_policy=waiting) is RETRY_WAIT_EXECUTOR
    assert executor_for(mm_head, op_retry_policy=RetryPolicy(max_retries=2)) is (
        SINGLE_PROCESS_EXECUTOR
    )
    # 재시도 0회면 delay가 있어도 기다리지 않는다.
    assert not policy_waits(RetryPolicy(max_retries=0, delay=30))
    assert not policy_waits(None)
    assert RETRY_WAIT_EXECUTOR.name == "retry_wait_multiprocess"
    assert SINGLE_PROCESS_EXECUTOR.name == "in_process"


@pytest.mark.parametrize("chains", [[], [()]])
def test_consolidated_job_rejects_empty_chains(chains):
    with pytest.raises(ValueError):
        consolidated_job(name="empty", chains=chains)


def test_consolidated_job_rejects_non_ops():
    with pytest.raises(TypeError):
        consolidated_job(name="not_op", chains=[(lambda: None,)])


def test_single_process_job_fixes_the_executor():
    @single_process_job(name="single")
    def single() -> None:
        mm_head()

    assert single.executor_def is SINGLE_PROCESS_EXECUTOR
    with pytest.raises(TypeError):
        single_process_job(name="other", executor_def=SINGLE_PROCESS_EXECUTOR)
    # job 수준 기본 재시도의 대기도 막는다. 대기 없는 재시도는 허용한다.
    with pytest.raises(TypeError):
        single_process_job(name="y", op_retry_policy=RetryPolicy(max_retries=2, delay=30))

    @single_process_job(name="immediate", op_retry_policy=RetryPolicy(max_retries=2))
    def immediate() -> None:
        mm_head()

    assert immediate.executor_def is SINGLE_PROCESS_EXECUTOR


class _Instance:
    def __init__(self, tags=None, fail=False):
        self.tags = dict(tags or {})
        self.fail = fail

    def get_run_by_id(self, _run_id):
        if self.fail:
            raise ConnectionError("metadata offline")
        return SimpleNamespace(tags=dict(self.tags))

    def add_run_tags(self, _run_id, tags):
        self.tags.update(tags)


RANKS = {"success": 0, "deferred": 1, "partial": 2}


@pytest.mark.parametrize(
    ("previous", "value", "expected", "changed"),
    [
        (None, "deferred", "deferred", True),
        ("deferred", "partial", "partial", True),
        ("partial", "deferred", "partial", False),  # 나중 op가 앞 op의 더 나쁜 결과를 덮지 않는다
        ("partial", "partial", "partial", False),
        (None, "unknown", None, False),
    ],
)
def test_escalate_run_tag_only_moves_to_a_worse_value(previous, value, expected, changed):
    instance = _Instance({"k": previous} if previous else {})
    context = SimpleNamespace(
        instance=instance, run_id="r", log=SimpleNamespace(warning=lambda _m: None)
    )
    assert escalate_run_tag(context, "k", value, RANKS) is changed
    assert instance.tags.get("k") == expected


def test_escalate_run_tag_failure_only_warns():
    messages: list[str] = []
    context = SimpleNamespace(
        instance=_Instance(fail=True), run_id="r", log=SimpleNamespace(warning=messages.append)
    )
    assert escalate_run_tag(context, "k", "partial", RANKS, deferred_warning="DEFERRED") is False
    assert messages == ["DEFERRED"]
    default: list[str] = []
    context = SimpleNamespace(
        instance=_Instance(fail=True), run_id="r", log=SimpleNamespace(warning=default.append)
    )
    assert escalate_run_tag(context, "k", "partial", RANKS) is False
    assert default == ["RUN_TAG_DEFERRED key=k"]


def test_escalate_run_tag_without_a_run_does_nothing():
    assert escalate_run_tag(
        SimpleNamespace(instance=None, run_id="r"), "k", "partial", RANKS
    ) is False
    assert escalate_run_tag(
        SimpleNamespace(instance=_Instance(), run_id=""), "k", "partial", RANKS
    ) is False
