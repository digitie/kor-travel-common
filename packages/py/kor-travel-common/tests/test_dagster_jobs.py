# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""프로젝트 경계, 대기 정책, asset graph 공유를 실제 Dagster 정의로 확인한다."""

from unittest.mock import patch

import pytest
from dagster import Definitions, RetryPolicy, asset, graph, op
from dagster._core.storage.defs_state.base import set_defs_state_storage

from kortravelcommon.dagster import JOB_TAG, PROJECT_TAG, RecoveryPolicy
from kortravelcommon.dagster_jobs import JobFactory, asset_job_resolver
from kortravelcommon.dagster_runtime import RETRY_WAIT_EXECUTOR, SINGLE_PROCESS_EXECUTOR


@pytest.fixture(autouse=True)
def isolated_definitions():
    # 앞선 임시 인스턴스의 저장소가 context에 남아 있어도 등록 시험은 독립 실행한다.
    with set_defs_state_storage(None):
        yield


@op
def immediate():
    pass


@op(retry_policy=RetryPolicy(max_retries=1, delay=5))
def delayed():
    pass


@graph
def nested():
    delayed()


def test_policy_wins_over_project_and_job_tags():
    policy = RecoveryPolicy(42)
    jobs = JobFactory(
        "example",
        policy,
        extra_tags=lambda name: {PROJECT_TAG: "other", "queue": name, "dagster/max_retries": "9"},
    )

    @jobs.job(
        name="published",
        tags={
            JOB_TAG: "other/name",
            "dagster/max_runtime": "99",
            "dagster/retry_on_asset_or_op_failure": "true",
            "custom": "kept",
        },
    )
    def internal():
        immediate()

    assert internal.name == "published"
    assert internal.executor_def is SINGLE_PROCESS_EXECUTOR
    assert (
        internal.tags
        == internal.run_tags
        == {
            **policy.tags(project="example", job_name="published"),
            "queue": "published",
            "custom": "kept",
        }
    )


@pytest.mark.parametrize("options", [{"run_tags": {}}, {"executor_def": SINGLE_PROCESS_EXECUTOR}])
def test_policy_cannot_be_bypassed(options):
    jobs = JobFactory("example", RecoveryPolicy(10))
    with pytest.raises(TypeError, match="JobFactory"):
        jobs.job(**options)(lambda: immediate())
    with pytest.raises(TypeError, match="JobFactory"):
        jobs.asset_job("one", selection=["item"], **options)


def test_graph_and_default_retry_waits_are_detected():
    jobs = JobFactory("example", RecoveryPolicy(10))

    @jobs.job()
    def waiting():
        immediate()
        nested()

    @jobs.job(op_retry_policy=RetryPolicy(max_retries=1, delay=5))
    def default_wait():
        immediate()

    assert waiting.name == "waiting"
    assert waiting.executor_def is default_wait.executor_def is RETRY_WAIT_EXECUTOR


def test_project_executor_and_recovery_use_registered_name():
    jobs = JobFactory(
        "example",
        lambda name: RecoveryPolicy(
            30, idempotent=True, infrastructure_retries=int(name == "safe")
        ),
        executor_for_job=lambda name: {"safe": RETRY_WAIT_EXECUTOR}[name],
    )

    @jobs.job(name="safe")
    def isolated():
        immediate()

    assert isolated.executor_def is RETRY_WAIT_EXECUTOR
    assert isolated.run_tags["dagster/max_retries"] == "1"
    assert jobs.tags("unsafe")["dagster/max_retries"] == "0"


@asset(required_resource_keys={"client"}, key_prefix="source")
def first():
    pass


@asset(retry_policy=RetryPolicy(max_retries=1, delay=3))
def second():
    pass


def test_one_resolution_context_keeps_resource_selection_and_executor():
    jobs = JobFactory("example", RecoveryPolicy(12))
    with patch("kortravelcommon.dagster_jobs.Definitions", wraps=Definitions) as definitions:
        resolve = asset_job_resolver(assets=[first, second], resources={"client": "local"})
        single = resolve(jobs.asset_job("one", selection=[first], description="one asset"))
        both = resolve(jobs.asset_job("pair", assets=[first, second]))
        definitions.assert_called_once()
    assert single.description == "one asset"
    assert single.executor_def is SINGLE_PROCESS_EXECUTOR
    assert single.asset_layer.executable_asset_keys == {first.key}
    assert both.asset_layer.executable_asset_keys == {first.key, second.key}
    assert "client" in both.resource_defs
    assert both.executor_def is RETRY_WAIT_EXECUTOR
    assert both.run_tags == jobs.tags("pair")


def test_explicit_asset_executor_overrides_location_default():
    jobs = JobFactory("example", RecoveryPolicy(10))
    resolve = asset_job_resolver(
        assets=[first], resources={"client": "local"}, executor_def=RETRY_WAIT_EXECUTOR
    )
    assert resolve(jobs.asset_job("auto", assets=[first])).executor_def is SINGLE_PROCESS_EXECUTOR
    assert resolve(jobs.asset_job("inherit", selection=[first])).executor_def is RETRY_WAIT_EXECUTOR


@pytest.mark.parametrize(
    "options", [{}, {"assets": []}, {"assets": [first], "selection": [second]}]
)
def test_ambiguous_or_missing_selection_fails_closed(options):
    with pytest.raises(ValueError):
        JobFactory("example", RecoveryPolicy(10)).asset_job("invalid", **options)
