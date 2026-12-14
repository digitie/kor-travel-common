# SPDX-License-Identifier: GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-geo@bd558ad3 kor-travel-geo-dagster/src/kortravelgeo_dagster/recovery.py
# Derived-From: kor-travel-weather@49547bc3
#   packages/kor-travel-weather-dagster/src/kortravelweather_dagster/definitions.py
# Derived-From: kor-travel-transport@25415235 backend/app/dagster/definitions.py
# Derived-From: geo_job, _job_tags, _job_resolution_context, _resolve_job
# Modified: 2026-12-14 — 작업 등록, 실행 정책 적용, asset graph 재사용을 통합했다.
"""Dagster 작업 등록. 프로젝트는 복구 정책과 도메인 태그만 정한다."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from dagster import (
    AssetsDefinition,
    Definitions,
    ExecutorDefinition,
    JobDefinition,
    define_asset_job,
    job,
)

from .dagster import RecoveryPolicy
from .dagster_runtime import SINGLE_PROCESS_EXECUTOR, executor_for


@dataclass(frozen=True)
class JobFactory:
    """작업 이름을 기준으로 직접 실행과 예약 실행에 같은 정책을 부여한다."""

    project: str
    policy: RecoveryPolicy | Callable[[str], RecoveryPolicy]
    extra_tags: Callable[[str], Mapping[str, str]] | None = None
    executor_for_job: Callable[[str], ExecutorDefinition] | None = None

    def tags(self, job_name: str, tags: Mapping[str, str] | None = None) -> dict[str, str]:
        policy = self.policy(job_name) if callable(self.policy) else self.policy
        return {
            **(self.extra_tags(job_name) if self.extra_tags else {}),
            **(tags or {}),
            **policy.tags(project=self.project, job_name=job_name),
        }

    def _options(self, name: str, options: dict[str, Any]) -> dict[str, Any]:
        # run_tags를 따로 지정하면 Dagster가 작업의 정책 태그를 상속하지 않는다.
        if "run_tags" in options or "executor_def" in options:
            raise TypeError("실행 태그와 executor는 JobFactory가 정합니다.")
        return {**options, "tags": self.tags(name, options.get("tags"))}

    def job(self, *, name: str | None = None, **kwargs: Any) -> Callable[..., JobDefinition]:
        """실제 구성된 graph에서 대기하는 op를 찾아 executor를 고른다."""

        def register(compose: Callable[..., Any]) -> JobDefinition:
            key = compose.__name__ if name is None else name
            definition = job(name=key, **self._options(key, kwargs))(compose)
            executor = (
                self.executor_for_job(key)
                if self.executor_for_job
                else executor_for(
                    *definition.graph.iterate_op_defs(),
                    op_retry_policy=kwargs.get("op_retry_policy"),
                )
            )
            return definition.with_executor_def(executor)

        return register

    def asset_job(
        self,
        name: str,
        *,
        selection: Any = None,
        assets: Sequence[AssetsDefinition] | None = None,
        **kwargs: Any,
    ) -> Any:
        """selection은 location executor를 상속하고 assets는 단일 키 op별 대기를 반영한다."""
        if (selection is None) == (assets is None):
            raise ValueError("selection 또는 assets 중 하나만 지정합니다.")
        options = self._options(name, kwargs)
        if assets is not None:
            if not assets:
                raise ValueError("assets가 비어 있습니다.")
            selection = [asset.key for asset in assets]
            if not self.executor_for_job:
                options["executor_def"] = executor_for(
                    *(asset.op for asset in assets), op_retry_policy=kwargs.get("op_retry_policy")
                )
        if self.executor_for_job:
            options["executor_def"] = self.executor_for_job(name)
        return define_asset_job(name, selection=selection, **options)


def asset_job_resolver(
    *,
    assets: Sequence[AssetsDefinition],
    resources: Mapping[str, Any],
    executor_def: ExecutorDefinition = SINGLE_PROCESS_EXECUTOR,
) -> Callable[[Any], JobDefinition]:
    """한 location의 graph와 리소스를 한 번만 구성하고 Definitions를 외부에 노출하지 않는다."""
    definitions = Definitions(assets=assets, resources=resources, executor=executor_def)
    graph = definitions.resolve_asset_graph()
    resource_defs = definitions.get_repository_def().get_top_level_resources()

    def resolve(unresolved: Any) -> JobDefinition:
        return unresolved.resolve(
            graph, default_executor_def=executor_def, resource_defs=resource_defs
        )

    return resolve
