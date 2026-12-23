# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""저장한 수집 주기를 코드 위치의 일정에 싣는다(설계 `docs/architecture/schedule-settings.md`).

Dagster의 cron은 코드 위치를 읽을 때 정해진다. 그래서 읽을 때 앱 DB의 값을 한 번 읽어 일정을
만들고, 값이 바뀌면 API가 그 코드 위치만 다시 읽게 한다(`kortravelcommon.schedule_apply`)::

    settings = load_schedule_settings(read, catalog.specs)
    coalescing_schedule(
        job=job, name=name, cron_schedule=settings.cron(name, DEFAULT),
        metadata=settings.metadata(name), should_execute=settings.should_execute(name), ...
    )

- DB는 code server 프로세스에서만 읽는다. 실행 프로세스도 정의를 읽지만 cron은 필요 없다.
- DB를 읽지 못하면 기본값으로 싣는다. 바꿀 수 있는 일정은 실행하기 전에 DB 값을 다시 확인하고,
  확인할 수 없거나 실린 값과 다르면 그 회차를 건너뛴다. 바꿀 수 없는 일정은 그대로 돈다.
- 저장한 값이 잘못됐으면 그 일정만 기본값을 쓰고 metadata에 표시한다.

이 모듈은 Dagster를 import하지 않는다.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from .collection_spec import CollectionSpec, locked_reason
from .cron_period import cron_expressions, cron_key
from .process_role import is_code_server_process
from .schedule_settings import ScheduleSetting, effective_cron, stored_cron_problem

__all__ = [
    "CADENCE_KEY",
    "DEFAULT_CRON_KEY",
    "LABEL_KEY",
    "REGULAR_CRON_KEY",
    "REVISION_KEY",
    "SOURCE_KEY",
    "ScheduleSettingsLoad",
    "load_schedule_settings",
    "WORK_JOB_KEY",
]

_LOG = logging.getLogger(__name__)

DEFAULT_CRON_KEY = "kortravel/default_cron"
SOURCE_KEY = "kortravel/cron_source"
REVISION_KEY = "kortravel/cron_revision"
LABEL_KEY = "kortravel/label"
CADENCE_KEY = "kortravel/cadence"
REGULAR_CRON_KEY = "kortravel/regular_cron"
WORK_JOB_KEY = "kortravel/work_job"
"""이름, 정기로 도는 시각과 받는 방식. 같은 서버의 다른 앱 화면이 시간표에 쓴다."""

DEFAULT = "default"
SETTING = "setting"
INVALID = "invalid"
UNVERIFIED = "unverified"

ReadSettings = Callable[[], Mapping[str, ScheduleSetting]]


@dataclass(slots=True)
class ScheduleSettingsLoad:
    """코드 위치를 한 번 읽을 때의 저장 값."""

    specs: Mapping[str, CollectionSpec]
    read: ReadSettings
    settings: Mapping[str, ScheduleSetting] | None
    """저장한 값. 읽지 못했으면 ``None``이다."""
    collection_block: Callable[[str], str | None] | None = None
    _loaded: dict[str, tuple[str, str, str]] = field(default_factory=dict)

    def cron(self, schedule: str, default_cron: str | Sequence[str]) -> str | list[str]:
        """이 일정에 실을 cron. ``metadata``와 ``should_execute``보다 먼저 부른다."""
        spec = self.specs.get(schedule)
        default_cron = cron_key(default_cron)
        value, source = default_cron, DEFAULT
        if self.settings is None:
            if spec is not None and locked_reason(spec) is None:
                source = UNVERIFIED
        elif (setting := self.settings.get(schedule)) is not None and setting.cron is not None:
            problem = (
                "수집 설명이 없습니다." if spec is None
                else stored_cron_problem(spec, setting.cron, default_cron=default_cron)
            )
            if problem is None:
                value, source = setting.cron, SETTING
            else:
                source = INVALID
                _LOG.error("저장한 수집 주기를 쓸 수 없어 기본값을 씁니다: %s", schedule)
        self._loaded[schedule] = (value, default_cron, source)
        parts = cron_expressions(value)
        return value if len(parts) == 1 else parts

    def metadata(self, schedule: str) -> dict[str, str]:
        """API가 실린 값과 저장한 값을 견줄 수 있게 일정에 단다."""
        value, default_cron, source = self._loaded[schedule]
        found = {DEFAULT_CRON_KEY: default_cron, SOURCE_KEY: source}
        if self.settings is not None:
            setting = self.settings.get(schedule)
            found[REVISION_KEY] = str(0 if setting is None else setting.revision)
        if (spec := self.specs.get(schedule)) is not None:
            found[LABEL_KEY] = spec.label
            if spec.cadence is not None:
                found[CADENCE_KEY] = spec.cadence.mode
            if spec.work_job is not None:
                found[WORK_JOB_KEY] = spec.work_job
            if spec.regular_cron is not None and value == default_cron:
                found[REGULAR_CRON_KEY] = cron_key(spec.regular_cron)
        return found

    def should_execute(
        self, schedule: str, also: Callable[[Any], bool] | None = None
    ) -> Callable[[Any], bool]:
        """실행 직전 확인. ``also``는 앱이 이미 쓰던 조건이다."""

        def check(context: Any) -> bool:
            if self.collection_block is not None:
                try:
                    blocked = self.collection_block(schedule)
                except Exception as error:  # noqa: BLE001 - 정책을 모르면 수집하지 않는다.
                    blocked = f"갱신 정책을 확인하지 못했습니다({type(error).__name__})."
                if blocked is not None:
                    context.log.info("이번 회차를 건너뜁니다: %s", blocked)
                    return False
            loaded, default_cron, source = self._loaded[schedule]
            if source == UNVERIFIED:
                try:
                    stored = self.read().get(schedule)
                except Exception as error:  # noqa: BLE001 - 저장한 값을 모르면 실행하지 않는다.
                    context.log.warning(
                        "저장한 수집 주기를 확인하지 못해 이번 회차를 건너뜁니다(%s).",
                        type(error).__name__,
                    )
                    return False
                if effective_cron(stored, default_cron) != loaded:
                    context.log.warning("저장한 수집 주기가 아직 실리지 않아 건너뜁니다.")
                    return False
            return also(context) if also is not None else True

        return check


def load_schedule_settings(
    read: ReadSettings,
    specs: Sequence[CollectionSpec],
    *,
    collection_block: Callable[[str], str | None] | None = None,
    attempts: int = 3,
    pause_seconds: float = 1.0,
    sleep: Callable[[float], None] = time.sleep,
    is_code_server: Callable[[], bool] = is_code_server_process,
) -> ScheduleSettingsLoad:
    """``read``는 자체 연결·문장 제한 시간을 둔다. 여기서는 짧게 몇 번 다시 시도만 한다.

    ``collection_block``은 앱의 갱신 정책이 막은 일정이면 이유를, 아니면 ``None``을 돌려준다.
    """
    if attempts < 1:
        raise ValueError("attempts는 1 이상이어야 합니다.")
    by_name = {spec.schedule: spec for spec in specs}
    settings: Mapping[str, ScheduleSetting] | None = {}
    if is_code_server():
        settings = None
        for attempt in range(attempts):
            try:
                settings = dict(read())
                break
            except Exception as error:  # noqa: BLE001 - 접속 정보가 섞일 수 있어 원문은 남기지 않는다.
                _LOG.warning("저장한 수집 주기를 읽지 못했습니다(%s).", type(error).__name__)
                if attempt + 1 < attempts:
                    sleep(pause_seconds)
    return ScheduleSettingsLoad(by_name, read, settings, collection_block)
