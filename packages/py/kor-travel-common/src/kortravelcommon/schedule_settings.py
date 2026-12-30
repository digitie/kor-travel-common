# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""관리 화면에서 바꾼 수집 주기의 검사와 저장(설계 `docs/architecture/schedule-settings.md`).

Dagster 없이 API에서 쓴다. 코드 위치에서 읽어 실제 일정으로 만드는 쪽은
`kortravelcommon.dagster_schedule_settings`다.

- 바꿀 수 있는 범위의 정본은 `collection_spec.EditRule`이다. 저장할 때와 읽을 때 같은 검사를 한다.
- 표는 앱마다 두고 migration은 앱이 소유한다. 열은 같고 이름은 앱이 정한다.
- 되돌려도 행을 지우지 않고 `cron`만 비운다. 번호가 1부터 다시 시작하면 동시 수정을 가려낼 수 없다.
- 저장 함수는 연결을 받는다. 앱이 변경 기록을 같은 transaction에 넣을 수 있다. 비동기 앱은
  ``await conn.run_sync(lambda c: save_setting(c, table, ...))``로 같은 함수를 쓴다.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any

from .collection_spec import CollectionSpec, locked_reason
from .cron_period import cron_period, max_daily_runs
from .dagster_cron import CronInterpreterMissing, reads_like_dagster

if TYPE_CHECKING:  # pragma: no cover
    from sqlalchemy import Connection, MetaData, Table

__all__ = [
    "Blocker",
    "RevisionConflict",
    "ScheduleSetting",
    "check_change",
    "daily_calls",
    "effective_cron",
    "mark_applied",
    "read_settings",
    "save_setting",
    "schedule_settings_table",
    "stored_cron_problem",
]

SCHEDULE_LOCKED = "SCHEDULE_LOCKED"
INVALID_CRON = "PARAM_INVALID_CRON"
INTERVAL_OUT_OF_RANGE = "INTERVAL_OUT_OF_RANGE"
DAILY_BUDGET_EXCEEDED = "DAILY_BUDGET_EXCEEDED"
DAILY_BUDGET_UNKNOWN = "DAILY_BUDGET_UNKNOWN"
COLLECTION_POLICY_OFF = "COLLECTION_POLICY_OFF"
REVISION_CONFLICT = "REVISION_CONFLICT"

_MAX_CRON = 120


@dataclass(frozen=True, slots=True)
class Blocker:
    """저장을 막는 이유. ``message``는 화면에 그대로 보인다."""

    code: str
    message: str


@dataclass(frozen=True, slots=True)
class ScheduleSetting:
    schedule: str
    cron: str | None
    base_cron: str
    revision: int
    applied_cron: str | None
    applied_revision: int | None
    applied_at: datetime | None
    updated_at: datetime
    updated_by: str
    reason: str

    @property
    def applied(self) -> bool:
        return (
            self.applied_revision == self.revision
            and self.applied_cron == effective_cron(self, self.base_cron)
        )


class RevisionConflict(Exception):
    """다른 사람이 먼저 바꿨다. ``current``는 지금 저장된 값이다."""

    code = REVISION_CONFLICT

    def __init__(self, current: ScheduleSetting | None) -> None:
        super().__init__("다른 사람이 먼저 이 일정을 바꿨습니다.")
        self.current = current


# 검사 ----------------------------------------------------------------------------
def _interval_text(seconds: float) -> str:
    minutes = round(seconds / 60)
    if minutes < 60:
        return f"{minutes}분"
    if minutes < 60 * 24:
        hours, rest = divmod(minutes, 60)
        return f"{hours}시간" + (f" {rest}분" if rest else "")
    days, rest = divmod(minutes, 60 * 24)
    return f"{days}일" + (f" {round(rest / 60)}시간" if rest >= 60 else "")


def stored_cron_problem(spec: CollectionSpec, cron: str, *, default_cron: str) -> Blocker | None:
    """한 일정만 보고 판단할 수 있는 검사. 저장할 때와 코드 위치를 읽을 때 함께 쓴다."""
    rule = spec.edit
    if (locked := locked_reason(spec)) is not None:
        return Blocker(SCHEDULE_LOCKED, f"화면에서 주기를 바꿀 수 없습니다: {locked}")
    fields = cron.split() if isinstance(cron, str) and len(cron) <= _MAX_CRON else []
    period = cron_period(cron) if len(fields) == 5 and "[" not in cron else None
    if period is None:
        return Blocker(INVALID_CRON, "실행 시각을 정할 수 없는 주기입니다.")
    try:
        same = reads_like_dagster(cron)
    except CronInterpreterMissing:  # 보기만 하는 앱의 미리 보기. 바꾸는 앱은 뜰 때 실패한다.
        return Blocker(INVALID_CRON, "이 앱에는 주기를 확인하는 해석기가 없습니다.")
    if not same:
        return Blocker(INVALID_CRON, "Dagster가 받지 않거나 다르게 읽는 주기입니다.")
    if "interval" in rule.editable:
        if rule.min_interval is not None and (
            period.min_gap_seconds < rule.min_interval.total_seconds()
        ):
            text = _interval_text(rule.min_interval.total_seconds())
            return Blocker(INTERVAL_OUT_OF_RANGE, f"이 수집은 {text}보다 자주 돌릴 수 없습니다.")
        if rule.max_interval is not None and (
            period.max_gap_seconds > rule.max_interval.total_seconds()
        ):
            text = _interval_text(rule.max_interval.total_seconds())
            return Blocker(INTERVAL_OUT_OF_RANGE, f"이 수집은 {text}보다 드물게 돌릴 수 없습니다.")
        if "time" not in rule.editable and _same_rhythm(cron, default_cron):
            if cron.split() != default_cron.split():
                return Blocker(SCHEDULE_LOCKED, "이 수집은 시각을 바꿀 수 없습니다.")
    elif not _same_rhythm(cron, default_cron):
        return Blocker(SCHEDULE_LOCKED, "이 수집은 시각만 바꿀 수 있고 간격은 바꿀 수 없습니다.")
    return None


def _same_rhythm(left: str, right: str) -> bool:
    return cron_period(left) == cron_period(right) and max_daily_runs(left) == max_daily_runs(right)


def daily_calls(
    specs: Sequence[CollectionSpec], crons: Mapping[str, str], group: str
) -> tuple[int, tuple[str, ...]]:
    """묶음의 하루 최대 호출 수와, 한 번에 쓰는 호출 수를 몰라 뺀 일정."""
    total, unknown = 0, []
    for spec in specs:
        if spec.edit.budget_group != group or spec.schedule not in crons:
            continue
        if spec.edit.calls_per_run is None:
            unknown.append(spec.schedule)
        else:
            total += spec.edit.calls_per_run * max_daily_runs(crons[spec.schedule])
    return total, tuple(sorted(unknown))


def check_change(
    spec: CollectionSpec,
    new_cron: str,
    *,
    default_cron: str,
    current: Mapping[str, str],
    specs: Sequence[CollectionSpec],
    budgets: Mapping[str, int],
    policy_block: str | None = None,
    restoring: bool = False,
) -> list[Blocker]:
    """저장을 막을 이유를 모두 돌려준다. 겹침과 부하는 경고이므로 여기서 보지 않는다.

    ``current``는 모든 일정의 지금 cron, ``budgets``는 묶음마다 앱이 쓰기로 한 하루 호출 수다.
    켜짐 여부는 따지지 않는다. 꺼 둔 일정을 켜는 것만으로 한도를 넘지 않게 하려는 것이다.
    저장값을 지울 때만 기본값과 함께 ``restoring=True``를 넘긴다.
    """
    found: list[Blocker] = []
    if policy_block is not None:
        found.append(Blocker(COLLECTION_POLICY_OFF, policy_block))
    # 명시한 기본값도 코드 서버에서 저장값으로 검증한다. 복구도 정책과 예산은 지킨다.
    if not (restoring and new_cron == default_cron) and (
        problem := stored_cron_problem(spec, new_cron, default_cron=default_cron)
    ):
        found.append(problem)
        if problem.code in (INVALID_CRON, SCHEDULE_LOCKED):
            return found
    before = current.get(spec.schedule, default_cron)
    more = max_daily_runs(new_cron) > max_daily_runs(before)
    if not more:
        return found
    group = spec.edit.budget_group
    if spec.edit.calls_per_run is None:
        if new_cron != default_cron:
            found.append(Blocker(
                DAILY_BUDGET_UNKNOWN,
                "한 번에 호출하는 수를 몰라 지금보다 자주 돌릴 수 없습니다.",
            ))
        return found
    if group is None:
        return found
    limit = budgets.get(group)
    total, unknown = daily_calls(specs, {**current, spec.schedule: new_cron}, group)
    if limit is None or unknown:
        found.append(Blocker(
            DAILY_BUDGET_UNKNOWN,
            "호출 한도를 함께 쓰는 수집의 호출 수를 몰라 지금보다 자주 돌릴 수 없습니다.",
        ))
    elif total > limit:
        found.append(Blocker(
            DAILY_BUDGET_EXCEEDED,
            f"하루 {max_daily_runs(new_cron)}번이면 이 원천에서 쓰기로 한 하루 호출 수를 넘습니다.",
        ))
    return found


def effective_cron(setting: ScheduleSetting | None, default_cron: str) -> str:
    return default_cron if setting is None or setting.cron is None else setting.cron


# 저장 ----------------------------------------------------------------------------
def schedule_settings_table(
    metadata: MetaData, name: str = "dagster_schedule_settings", *, schema: str | None = None
) -> Table:
    """앱 migration이 소유하는 표의 선언."""
    from sqlalchemy import CheckConstraint, Column, DateTime, Integer, String, Table, func

    key = name if schema is None else f"{schema}.{name}"
    if key in metadata.tables:
        return metadata.tables[key]
    return Table(
        name,
        metadata,
        Column("schedule_name", String(200), primary_key=True),
        Column("cron", String(_MAX_CRON)),
        # 기본값은 계절별로 cron이 여럿일 수 있어 길다.
        Column("base_cron", String(500), nullable=False),
        Column("revision", Integer, nullable=False),
        Column("applied_cron", String(500)),
        Column("applied_revision", Integer),
        Column("applied_at", DateTime(timezone=True)),
        Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
        Column("updated_by", String(200), nullable=False),
        Column("reason", String(500), nullable=False),
        CheckConstraint("revision >= 1", name=f"{name}_revision_check"),
        CheckConstraint(
            "applied_revision IS NULL OR applied_revision <= revision",
            name=f"{name}_applied_revision_check",
        ),
        CheckConstraint(
            "(applied_revision IS NULL) = (applied_at IS NULL)"
            " AND (applied_revision IS NULL) = (applied_cron IS NULL)",
            name=f"{name}_applied_shape_check",
        ),
        schema=schema,
    )


def _setting(row: Mapping[str, Any]) -> ScheduleSetting:
    values = dict(row)
    return ScheduleSetting(schedule=values.pop("schedule_name"), **values)


def read_settings(conn: Connection, table: Table) -> dict[str, ScheduleSetting]:
    from sqlalchemy import select

    rows = conn.execute(select(table)).mappings()
    return {row["schedule_name"]: _setting(row) for row in rows}


def save_setting(
    conn: Connection,
    table: Table,
    *,
    schedule: str,
    cron: str | None,
    base_cron: str,
    expected_revision: int,
    actor: str,
    reason: str,
) -> ScheduleSetting:
    """주기를 저장한다. ``cron``이 ``None``이면 기본값으로 되돌린다.

    ``expected_revision``은 화면이 읽은 번호다. 저장한 적이 없으면 0이다. 다르면
    `RevisionConflict`이고 아무것도 바꾸지 않는다. transaction은 부르는 쪽이 연다.
    """
    from sqlalchemy import func, select, update
    from sqlalchemy.dialects.postgresql import insert

    if expected_revision < 0:
        raise ValueError("expected_revision은 0 이상이어야 합니다.")
    values = {
        "cron": cron, "base_cron": base_cron, "updated_by": actor, "reason": reason,
        "updated_at": func.now(),
    }
    if expected_revision == 0:
        statement = (
            insert(table)
            .values(schedule_name=schedule, revision=1, **values)
            .on_conflict_do_nothing(index_elements=[table.c.schedule_name])
            .returning(table)
        )
    else:
        statement = (
            update(table)
            .where(table.c.schedule_name == schedule, table.c.revision == expected_revision)
            .values(revision=table.c.revision + 1, **values)
            .returning(table)
        )
    row = conn.execute(statement).mappings().first()
    if row is None:
        now = conn.execute(select(table).where(table.c.schedule_name == schedule)).mappings()
        found = now.first()
        raise RevisionConflict(None if found is None else _setting(found))
    return _setting(row)


def mark_applied(
    conn: Connection, table: Table, *, schedule: str, revision: int, cron: str
) -> bool:
    """실제 일정에 반영된 것을 적는다. 이미 적었거나 더 새로운 번호가 저장됐으면 바꾸지 않는다."""
    from sqlalchemy import func, or_, update

    result = conn.execute(
        update(table)
        .where(
            table.c.schedule_name == schedule,
            table.c.revision == revision,
            func.coalesce(table.c.cron, table.c.base_cron) == cron,
            or_(
                table.c.applied_revision.is_(None), table.c.applied_revision < revision,
                table.c.applied_cron != cron,  # 같은 번호에 잘못 기록한 과거 값도 바로잡는다.
            ),
        )
        .values(applied_revision=revision, applied_cron=cron, applied_at=func.now())
    )
    return result.rowcount == 1
