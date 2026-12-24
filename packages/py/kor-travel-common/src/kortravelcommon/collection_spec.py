# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""수집 설명의 형식과 검사. 앱의 일정 정의 옆에 두는 정본이며 화면과 문서가 이것을 읽는다.

일정 하나에 `CollectionSpec` 하나를 둔다. 화면용 사본을 따로 만들지 않는다. 앱의 CI는
`check_collections`로 빠진 일정, 빈 칸, 잘못된 주소를 막는다::

    python -m kortravelcommon.collection_spec app.dagster.collections:catalog
    python -m kortravelcommon.collection_spec app.dagster.collections:catalog --markdown

모르는 값은 비우지 않고 `TO_CONFIRM`으로 적는다. 그 목록(`CollectionCatalog.to_confirm`)에 없는
항목이 확인 필요면 CI가 실패하고, 확인이 끝났는데 목록에 남아 있어도 실패한다. 그래서 목록은
줄어들기만 한다. 주소가 살아 있는지는 `kortravelcommon.collection_links`가 따로 본다.
"""

from __future__ import annotations

import enum
import importlib
import ipaddress
import math
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Literal
from urllib.parse import parse_qsl, urlsplit

from .cron_period import cron_fires, cron_key, cron_period
from .cron_text import describe_cron, describe_seasons

__all__ = [
    "INTERNAL",
    "KINDS",
    "NOT_REQUIRED",
    "TO_CONFIRM",
    "Cadence",
    "CollectionCatalog",
    "CollectionSpec",
    "CollectionTargets",
    "EditRule",
    "LoopCollection",
    "LoopRun",
    "LoopState",
    "Marker",
    "Quota",
    "Recommendation",
    "SensorCollection",
    "SpecProblem",
    "check_collections",
    "collections_markdown",
    "cron_said",
    "cron_text",
    "cron_view",
    "locked_reason",
    "main",
    "span_text",
    "spec_payload",
    "url_problem",
]


class Marker(enum.Enum):
    """값 대신 적는 표시."""

    NOT_REQUIRED = "not_required"
    TO_CONFIRM = "to_confirm"


NOT_REQUIRED = Marker.NOT_REQUIRED
"""필요 없음. 이용 신청 없이 받는 자료와 호출 한도가 없는 자료에 쓴다."""
TO_CONFIRM = Marker.TO_CONFIRM
"""확인 필요. 추측한 값을 적지 않는다."""

INTERNAL = "internal"
KINDS: Mapping[str, str] = {
    "realtime": "실시간",
    "timetable": "시간표",
    "price": "가격",
    "weather": "날씨",
    "place": "장소",
    "event": "행사",
    "reference": "기준정보",
    "forecast": "예측",
    INTERNAL: "운영 작업",
}
"""종류와 화면 이름. 정리, 백업, 점검처럼 밖에서 받지 않는 일정은 `internal`이다."""

EDITS = frozenset({"interval", "time", "switch"})


@dataclass(frozen=True, slots=True, kw_only=True)
class Quota:
    """원천의 하루 호출 한도와 이 수집이 쓰기로 한 몫.

    한도를 이미 앱 설정에 두었으면 숫자를 옮겨 적지 말고 그 설정을 읽는 함수를 준다.
    """

    daily_limit: int | Callable[[], int | None] | Marker
    daily_share: int | Callable[[], int | None] | None = None

    def limit_value(self) -> int | None:
        value = self.daily_limit
        return None if isinstance(value, Marker) else value() if callable(value) else value

    def share_value(self) -> int | None:
        return self.daily_share() if callable(self.daily_share) else self.daily_share


@dataclass(frozen=True, slots=True, kw_only=True)
class Recommendation:
    """추천 간격과 시각. ``reason``은 갱신 주기, 호출 한도, 걸리는 시간에서 온 한 줄 근거다."""

    cron: str | Sequence[str]
    """계절마다 주기가 다르면 cron을 여러 개 준다."""
    reason: str
    text: str | None = None
    """화면에 보일 말. `describe_cron`이 풀어 쓰지 못하는 cron에만 적는다."""
    decided_by_owner: bool = False
    """소유자가 정한 주기면 참이다. 화면과 API가 모두 바꾸지 못하게 막는다."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Cadence:
    """실제로 받는 주기가 cron과 다를 때 적는다. cron이 며칠에 걸쳐도 받는 것은 한 번일 수 있다."""

    every: str
    """받는 주기. 예: ``6개월에 한 번``, ``역마다 7일에 한 번``."""
    mode: str
    """``retry``: 받으면 남은 날은 건너뛴다. ``resume``: 며칠에 나눠 받고 다 받으면 건너뛴다.
    ``check``: 회차마다 확인해 때가 된 것만 받는다."""


@dataclass(frozen=True, slots=True, kw_only=True)
class EditRule:
    """화면에서 바꿀 수 있는 범위. 기본은 아무것도 바꿀 수 없다."""

    editable: frozenset[str] = frozenset()
    """``interval``, ``time``, ``switch`` 가운데 허용하는 것."""
    locked_reason: str | None = None
    min_interval: timedelta | None = None
    max_interval: timedelta | None = None
    calls_per_run: int | None = None
    """한 번 실행할 때 쓰는 호출 수의 상한. 모르면 비우며, 그러면 더 자주 돌릴 수 없다."""
    budget_group: str | None = None
    """하루 호출 한도를 함께 쓰는 일정의 묶음."""


@dataclass(frozen=True, slots=True, kw_only=True)
class _Described:
    """일정과 감지기가 함께 쓰는 수집 설명."""

    label: str
    kind: str
    provides: str
    """무엇을 받거나 하는지."""
    source: str | Marker | None = None
    source_update: str | Marker | None = None
    terms: str | Marker | None = None
    quota: Quota | None = None
    apply_url: str | Marker | None = None
    docs_url: str | Marker | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class CollectionSpec(_Described):
    schedule: str
    recommended: Recommendation
    cadence: Cadence | None = None
    regular_cron: str | Sequence[str] | None = None
    """정기로 도는 시각이 기본 cron의 일부일 때 적는다. 예: cron은 하루 18번이고, 정기는 3번이며
    나머지는 앞 회차가 실패했을 때만 받는다. 겹침은 정기 시각만 센다. 화면에서 주기를 바꾸면
    기본 cron이 아니므로 쓰지 않는다."""
    work_job: str | None = None
    """일정은 때만 확인하고 실제 일은 다른 job이 할 때 그 job의 이름. 최근 실행, 부하, 겹침,
    실시간을 이 job으로 본다. 실제로 일하는 시각이 정해져 있으면 ``regular_cron``에 적는다. 적지
    않으면 언제 일할지 모르므로 겹침 예상에서 뺀다."""
    edit: EditRule = field(default_factory=EditRule)


@dataclass(frozen=True, slots=True, kw_only=True)
class SensorCollection(_Described):
    """일정 없이 감지기로 도는 수집. 간격의 정본은 앱의 DB나 설정이고 화면은 읽기만 한다."""

    name: str
    """이 수집의 이름. 감지기 하나가 여러 수집을 띄울 수 있어 감지기 이름과 따로 둔다. 일정이나
    다른 수집과 겹치지 않아야 하고, 주소에 쓰므로 바꾸지 않는다."""
    sensor: str
    job: str
    """실제로 받는 job. 최근 실행과 부하를 이 job으로 본다. 다른 일도 하는 job이면 그 실행도
    보인다."""
    interval: timedelta | None = None
    """간격이 코드나 설정에 하나로 정해져 있을 때 적는다. 화면에 "10분마다"로 보인다. 적으면 대상을
    읽는 함수를 주지 않아도 된다. 대상마다 다르면 비워 둔다."""


@dataclass(frozen=True, slots=True, kw_only=True)
class CollectionTargets:
    """감지기 수집의 대상 요약. 앱이 자기 DB에서 읽어 준다. 대상의 이름과 주소는 넣지 않는다."""

    count: int
    """켜진 대상의 수."""
    due: int
    """이미 확인할 때가 된 대상의 수."""
    min_interval: timedelta | None = None
    max_interval: timedelta | None = None
    next_check_at: datetime | None = None
    """아직 때가 되지 않은 대상 가운데 가장 이른 확인 시각. 시간대를 함께 준다. 없으면 화면은
    "확인 시각 모름"으로 보인다."""
    none_reason: str | None = None
    """대상이 없는 까닭. 화면에 "대상 없음" 대신 보인다. 예: "인증키를 넣지 않음", "설정에서 꺼 둠".
    ``count``가 0일 때만 적는다. 운영자도 보므로 키의 이름과 값, 주소를 적지 않는다."""

    def __post_init__(self) -> None:
        for name in ("count", "due"):
            if type(value := getattr(self, name)) is not int or value < 0:
                raise ValueError(f"{name}은 0 이상의 정수여야 합니다.")
        for name in ("min_interval", "max_interval"):
            value = getattr(self, name)
            if value is not None and not (isinstance(value, timedelta) and value > timedelta(0)):
                raise ValueError(f"{name}은 0보다 긴 timedelta여야 합니다.")
        if self.next_check_at is not None and not isinstance(self.next_check_at, datetime):
            raise ValueError("next_check_at은 datetime이어야 합니다.")
        if (reason := self.none_reason) is not None:
            _check_line("none_reason", reason)
            if self.count:
                raise ValueError("none_reason은 count가 0일 때만 적습니다.")


@dataclass(frozen=True, slots=True, kw_only=True)
class LoopCollection(_Described):
    """Dagster가 아니라 앱의 프로세스 안에서 일정한 간격으로 도는 수집. 화면은 보기만 한다.

    Dagster의 자리를 쓰지 않으므로 겹침을 계산하지 않고 부하도 재지 않는다.
    """

    name: str
    """이 수집의 이름. 일정이나 다른 수집과 겹치지 않아야 하고, 주소에 쓰므로 바꾸지 않는다."""
    interval: timedelta
    """평소 간격. 화면에 "5분마다"로 보인다. 지금 다르면 `LoopState.interval`로 준다."""


@dataclass(frozen=True, slots=True, kw_only=True)
class LoopRun:
    """반복 수집의 실행 하나. 앱이 자기 DB에 남긴 기록에서 만든다.

    한 수집은 한 번에 하나만 돈다. 새 실행보다 앞선 ``running``은 도는 중에 앱이 꺼져 끝을
    적지 못한 것이므로 화면에 "중단됨"으로 보인다.
    """

    started_at: datetime
    """시간대를 함께 준다."""
    result: Literal["success", "failure", "skipped", "running"]
    seconds: float | None = None
    """걸린 시간. 아직 돌거나 모르면 비운다."""
    note: str | None = None
    """실패하거나 건너뛴 까닭. 운영자도 보므로 오류 원문, 키, 주소를 적지 않는다."""

    def __post_init__(self) -> None:
        if not isinstance(self.started_at, datetime) or self.started_at.utcoffset() is None:
            raise ValueError("started_at은 시간대가 있는 datetime이어야 합니다.")
        if self.result not in ("success", "failure", "skipped", "running"):
            raise ValueError("result는 success, failure, skipped, running 가운데 하나입니다.")
        if self.seconds is not None and not 0 <= self.seconds < math.inf:
            raise ValueError("seconds는 0 이상이어야 합니다.")
        if self.note is not None:
            _check_line("note", self.note)


@dataclass(frozen=True, slots=True, kw_only=True)
class LoopState:
    """반복 수집의 지금 상태. 앱이 자기 DB에서 읽어 준다."""

    enabled: bool
    interval: timedelta | None = None
    """지금의 실제 간격. 앱이 간격을 스스로 늘리고 줄일 때만 준다. 비우면 평소 간격을 보인다."""
    next_run_at: datetime | None = None
    """다음에 돌 시각. 시간대를 함께 준다. 꺼 두었거나 모르면 비운다."""
    calls_today: int | None = None
    calls_limit: int | None = None
    """앱이 스스로 정한 하루 호출 상한. 없으면 비운다."""
    runs: Sequence[LoopRun] = ()
    """최근 실행. 30개까지 보인다. 순서는 상관없다."""

    def __post_init__(self) -> None:
        if not isinstance(self.enabled, bool):
            raise ValueError("enabled는 참이나 거짓이어야 합니다.")
        if not interval_ok(self.interval):
            raise ValueError("interval은 1초 이상의 timedelta여야 합니다.")
        if self.next_run_at is not None and (
            not isinstance(self.next_run_at, datetime) or self.next_run_at.utcoffset() is None
        ):
            raise ValueError("next_run_at은 시간대가 있는 datetime이어야 합니다.")
        for name in ("calls_today", "calls_limit"):
            value = getattr(self, name)
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError(f"{name}은 0 이상의 정수여야 합니다.")


def _check_line(name: str, value: object) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name}은 빈 문장일 수 없습니다.")
    if len(value) > 60 or not value.isprintable():
        raise ValueError(f"{name}은 60자 이하의 한 줄이어야 합니다.")


@dataclass(frozen=True, slots=True)
class CollectionCatalog:
    """앱이 CI와 화면에 넘기는 묶음. ``schedules``는 코드에 적힌 일정 이름과 기본 cron이다.
    cron이 여럿인 일정은 목록을 준다."""

    specs: tuple[CollectionSpec, ...]
    schedules: Mapping[str, str | Sequence[str]]
    to_confirm: frozenset[tuple[str, str]] = frozenset()
    """아직 확인하지 못한 (일정 이름, 칸 이름)."""
    jobs: frozenset[str] = frozenset()
    """코드 위치에 있는 job 이름. ``work_job``을 적었거나 감지기 수집이 있을 때만 필요하다."""
    sensors: tuple[SensorCollection, ...] = ()
    sensor_names: frozenset[str] = frozenset()
    """코드 위치에 있는 감지기 이름. ``sensors``가 있을 때만 필요하다."""
    loops: tuple[LoopCollection, ...] = ()
    """앱의 프로세스 안에서 도는 수집."""


@dataclass(frozen=True, slots=True, order=True)
class SpecProblem:
    schedule: str
    field: str
    message: str


_SECRET_NAME = re.compile(
    r"(?i)(key|token|secret|passw|credential|auth|session|signature|applyno|reqno)"
)
_SECRET_VALUE = re.compile(r"[A-Za-z0-9+/=_-]{32,}")
_HOST = re.compile(r"(?=.{4,253}\Z)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}")


def url_problem(url: str) -> str | None:
    """공개해도 되는 https 주소인지 본다. 문제가 있으면 이유를 돌려준다.

    공식 페이지인지, 그 자료의 페이지인지는 사람이 열어 확인한다.
    """
    if not url.isascii() or any(c.isspace() or ord(c) < 33 for c in url) or len(url) > 500:
        return "주소에 빈칸이나 쓸 수 없는 글자가 있거나 너무 깁니다."
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return "주소 형식이 틀렸습니다."
    if parts.scheme != "https":
        return "https 주소만 받습니다."
    if parts.username is not None or parts.password is not None or port is not None:
        return "주소에 사용자 정보나 포트를 넣을 수 없습니다."
    host = parts.hostname or ""
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        return "IP 주소는 받지 않습니다."
    if not _HOST.fullmatch(host):
        return "공개 도메인 주소가 아닙니다."
    for name, value in (*parse_qsl(parts.query), *parse_qsl(parts.fragment)):
        if _SECRET_NAME.search(name) or _SECRET_VALUE.fullmatch(value):
            return "주소에 키나 신청 번호로 보이는 값이 있습니다."
    return None


_TEXT_FIELDS = ("source", "source_update", "terms")
_EXTERNAL_FIELDS = (*_TEXT_FIELDS, "quota", "apply_url", "docs_url")


def _check_external(spec: _Described) -> list[tuple[str, str]]:
    found = []
    for name in _TEXT_FIELDS:
        value = getattr(spec, name)
        if value is NOT_REQUIRED or not (value is TO_CONFIRM or (value or "").strip()):
            found.append((name, "비어 있습니다. 모르면 확인 필요로 적습니다."))
    if spec.quota is None:
        found.append(("quota", "호출 한도가 없습니다. 한도가 없는 자료면 필요 없음으로 적습니다."))
    for name in ("apply_url", "docs_url"):
        value = getattr(spec, name)
        if value is None:
            found.append((name, "비어 있습니다. 모르면 확인 필요로 적습니다."))
        elif value is NOT_REQUIRED and name == "docs_url":
            found.append((name, "설명 주소는 필요 없음으로 둘 수 없습니다."))
        elif isinstance(value, str) and (problem := url_problem(value)):
            found.append((name, problem))
    return found


CADENCES: Mapping[str, str] = {
    "retry": "받으면 남은 날은 건너뜀",
    "resume": "나눠 받고, 다 받으면 건너뜀",
    "check": "확인해 때가 된 것만 받음",
}
_INTERNAL_CADENCES: Mapping[str, str] = {
    "retry": "하면 남은 날은 건너뜀",
    "resume": "나눠 하고, 다 하면 건너뜀",
    "check": "확인해 때가 되면 함",
}
_LOCK_BY_OWNER = "소유자가 정한 주기"


def locked_reason(spec: CollectionSpec) -> str | None:
    """주기를 바꿀 수 없으면 그 이유. 화면 표시와 저장할 때의 검사가 함께 쓴다."""
    if spec.recommended.decided_by_owner:
        return spec.edit.locked_reason or _LOCK_BY_OWNER
    if spec.edit.editable & {"interval", "time"}:
        return None
    return spec.edit.locked_reason or "바꿀 수 없는 일정"


def _check_edit(spec: CollectionSpec) -> list[tuple[str, str]]:
    rule, found = spec.edit, []
    decided = spec.recommended.decided_by_owner
    recommended = cron_key(spec.recommended.cron)
    if decided and rule.editable & {"interval", "time"}:
        found.append(("edit", "소유자가 정한 주기는 바꿀 수 있게 둘 수 없습니다."))
    if spec.cadence is not None and (
        spec.cadence.mode not in CADENCES or not spec.cadence.every.strip()
    ):
        found.append(("cadence", f"받는 주기와 {', '.join(CADENCES)} 가운데 하나를 적습니다."))
    if unknown := rule.editable - EDITS:
        found.append(("edit", f"모르는 허용 항목입니다: {sorted(unknown)}"))
    if not decided and not rule.editable & {"interval", "time"} and (
        not (rule.locked_reason or "").strip()
    ):
        found.append(("edit", "주기를 바꿀 수 없는 일정에는 이유를 적습니다."))
    if "interval" in rule.editable:
        if rule.min_interval is None or rule.max_interval is None:
            found.append(("edit", "간격을 바꾸려면 최소와 최대 간격이 필요합니다."))
        elif not timedelta(0) < rule.min_interval <= rule.max_interval:
            found.append(("edit", "최소 간격은 0보다 크고 최대 간격 이하여야 합니다."))
    if rule.calls_per_run is not None and rule.calls_per_run < 0:
        found.append(("edit", "호출 수는 0 이상이어야 합니다."))
    period = cron_period(recommended)
    if period is None:
        found.append(("recommended", "추천 cron을 해석할 수 없습니다."))
    if period and "interval" in rule.editable and rule.min_interval and rule.max_interval:
        low, high = rule.min_interval.total_seconds(), rule.max_interval.total_seconds()
        if period.min_gap_seconds < low or period.max_gap_seconds > high:
            found.append(("recommended", "추천 간격이 허용 범위를 벗어납니다."))
    said = spec.recommended.text or describe_cron(recommended)
    if period and said.startswith("cron"):
        found.append(("recommended", "말로 풀 수 없는 주기입니다. 화면에 보일 말을 적습니다."))
    if not spec.recommended.reason.strip():
        found.append(("recommended", "추천 근거가 없습니다."))
    return found


def _check_regular(spec: CollectionSpec, default: str | Sequence[str]) -> str | None:
    if spec.regular_cron is None:
        return None
    start = datetime(2027, 1, 1)
    end = start + timedelta(days=366)
    try:
        regular = set(cron_fires(cron_key(spec.regular_cron), start, end))
        every = set(cron_fires(cron_key(default), start, end))
    except ValueError:
        return "정기 실행 cron을 해석할 수 없습니다."
    if not regular or not regular < every:
        return "정기 실행 시각은 코드의 기본 cron에 있는 시각의 일부여야 합니다."
    return None


def _unconfirmed(spec: _Described) -> set[str]:
    found = {name for name in _EXTERNAL_FIELDS if getattr(spec, name) is TO_CONFIRM}
    if spec.quota is not None and spec.quota.daily_limit is TO_CONFIRM:
        found.add("quota")
    return found


def _check_described(spec: _Described) -> list[tuple[str, str]]:
    found = [(name, "비어 있습니다.") for name in ("label", "provides")
             if not getattr(spec, name).strip()]
    if spec.kind not in KINDS:
        found.append(("kind", f"모르는 종류입니다. {', '.join(KINDS)} 가운데 고릅니다."))
    if spec.kind != INTERNAL:
        return found + _check_external(spec)
    return found + [
        (name, "운영 작업에는 적지 않습니다.") for name in _EXTERNAL_FIELDS
        if getattr(spec, name) is not None
    ]


def interval_ok(value: object) -> bool:
    """`SensorCollection.interval`에 적을 수 있는 값인지."""
    return value is None or (isinstance(value, timedelta) and value >= timedelta(seconds=1))


def _check_sensors(catalog: CollectionCatalog) -> list[SpecProblem]:
    found = []
    taken = {*catalog.schedules, *(spec.schedule for spec in catalog.specs)}
    for spec in catalog.sensors:
        problems = _check_described(spec)
        if not spec.name.strip():
            problems.append(("name", "비어 있습니다."))
        elif spec.name in taken:
            problems.append(("name", "일정이나 다른 감지기 수집이 쓰는 이름입니다."))
        taken.add(spec.name)
        if spec.sensor not in catalog.sensor_names:
            problems.append((
                "sensor",
                "코드 위치에 없는 감지기입니다. 이름과 CollectionCatalog.sensor_names를 봅니다.",
            ))
        if spec.job not in catalog.jobs:
            problems.append((
                "job", "코드 위치에 없는 job입니다. 이름과 CollectionCatalog.jobs를 봅니다.",
            ))
        if not interval_ok(spec.interval):
            problems.append(("interval", "1초 이상의 timedelta여야 합니다."))
        found += [SpecProblem(spec.name, name, message) for name, message in problems]
    return found


def _check_loops(catalog: CollectionCatalog) -> list[SpecProblem]:
    found = []
    taken = {
        *catalog.schedules, *(spec.schedule for spec in catalog.specs),
        *(spec.name for spec in catalog.sensors),
    }
    for spec in catalog.loops:
        problems = _check_described(spec)
        if not spec.name.strip():
            problems.append(("name", "비어 있습니다."))
        elif spec.name in taken:
            problems.append(("name", "일정이나 다른 수집이 쓰는 이름입니다."))
        taken.add(spec.name)
        if spec.interval is None or not interval_ok(spec.interval):
            problems.append(("interval", "1초 이상의 timedelta여야 합니다."))
        found += [SpecProblem(spec.name, name, message) for name, message in problems]
    return found


def check_collections(catalog: CollectionCatalog) -> list[SpecProblem]:
    """문제를 모두 모아 돌려준다. 비어 있으면 통과다."""
    problems: set[SpecProblem] = {*_check_sensors(catalog), *_check_loops(catalog)}
    seen: set[str] = set()
    pending = {
        (spec.name, name) for spec in (*catalog.sensors, *catalog.loops)
        for name in _unconfirmed(spec)
    }
    for spec in catalog.specs:
        def add(name: str, message: str, schedule: str = spec.schedule) -> None:
            problems.add(SpecProblem(schedule, name, message))

        if spec.schedule in seen:
            add("schedule", "설명이 두 개입니다.")
        seen.add(spec.schedule)
        if spec.schedule not in catalog.schedules:
            add("schedule", "코드에 없는 일정입니다.")
        for name, message in _check_described(spec):
            add(name, message)
        if spec.kind == INTERNAL and spec.edit.editable:
            add("edit", "운영 작업은 화면에서 바꿀 수 없습니다.")
        for name, message in _check_edit(spec):
            add(name, message)
        if spec.schedule in catalog.schedules:
            if problem := _check_regular(spec, catalog.schedules[spec.schedule]):
                add("regular_cron", problem)
        if spec.work_job is not None and spec.work_job not in catalog.jobs:
            add("work_job", "코드 위치에 없는 job입니다. 이름과 CollectionCatalog.jobs를 봅니다.")
        pending |= {(spec.schedule, name) for name in _unconfirmed(spec)}
    for name in catalog.schedules.keys() - seen:
        problems.add(SpecProblem(name, "schedule", "설명이 없습니다."))
    for schedule, name in pending - catalog.to_confirm:
        problems.add(SpecProblem(schedule, name, "확인 필요로 새로 적은 칸입니다."))
    for schedule, name in catalog.to_confirm - pending:
        problems.add(SpecProblem(schedule, name, "확인이 끝났으니 확인 필요 목록에서 지웁니다."))
    return sorted(problems)


def cron_text(spec: CollectionSpec, cron: str | Sequence[str]) -> str:
    """이 수집의 cron을 말로 바꾼다. 여러 주기는 쉼표로 잇는다."""
    recommended, key = spec.recommended, cron_key(cron)
    if recommended.text is not None and key == cron_key(recommended.cron):
        return recommended.text
    return describe_cron(key)


def span_text(value: timedelta) -> str:
    """``6시간``, ``7일``, ``90분``, ``1분 30초``, ``30초``. 한 시간이 넘으면 초는 적지 않는다."""
    minutes, seconds = divmod(max(1, round(value.total_seconds())), 60)
    if not minutes:
        return f"{seconds}초"
    if seconds and minutes < 60:
        return f"{minutes}분 {seconds}초"
    minutes = round(value.total_seconds() / 60)
    for size, unit in ((1440, "일"), (60, "시간")):
        if minutes >= size and minutes % size == 0:
            return f"{minutes // size}{unit}"
    return f"{minutes}분"


def cron_said(spec: CollectionSpec, cron: str | Sequence[str]) -> str:
    """주기와 시각을 한 줄로 적는다. 받는 주기가 따로 있으면 실제 시각을 괄호에 넣는다."""
    text = cron_text(spec, cron)
    return text if spec.cadence is None else f"{spec.cadence.every} ({text})"


def cron_view(
    spec: CollectionSpec, cron: str | Sequence[str], *, today: date | None = None
) -> dict[str, object]:
    """화면에 보일 주기. ``text``를 크게, ``notes``를 아래 줄에 적는다.

    계절별 주기는 ``today``가 든 계절이 ``text``다. 받는 주기가 따로 있으면 그것이 ``text``이고
    실제 실행 시각은 아래 줄로 간다.
    """
    key = cron_key(cron)
    text, notes = cron_text(spec, key), []
    seasons = describe_seasons(key)
    if seasons and today is not None:
        now = [said for months, said in seasons if today.month in months]
        text = now[0] if now else "이번 달에는 돌지 않음"
        notes = [said for months, said in seasons if today.month not in months]
    if spec.cadence is not None:
        modes = _INTERNAL_CADENCES if spec.kind == INTERNAL else CADENCES
        notes = [f"{text}, {modes[spec.cadence.mode]}", *notes]
        text = spec.cadence.every
    return {"cron": key, "text": text, "notes": notes}


def spec_payload(spec: _Described) -> dict[str, object]:
    """관리 API가 수집 설명으로 보낼 모양(`ops.models.OpsCollectionAbout`)."""

    def text(value: str | Marker | None) -> str | None:
        return value if isinstance(value, str) else None

    def link(value: str | Marker | None) -> dict[str, str | None]:
        if isinstance(value, str):
            return {"state": "url", "url": value}
        return {"state": "none" if value is None else value.value, "url": None}

    quota = spec.quota
    limit_state = "none"
    if quota is not None:
        limit = quota.daily_limit
        limit_state = limit.value if isinstance(limit, Marker) else "known"
        if limit_state == "known" and quota.limit_value() is None:
            limit_state = "to_confirm"
    return {
        "source": text(spec.source),
        "source_update": text(spec.source_update),
        "terms": text(spec.terms),
        "to_confirm": sorted(_unconfirmed(spec)),
        "apply": link(spec.apply_url),
        "docs": link(spec.docs_url),
        "quota": {
            "state": limit_state,
            "daily_limit": quota.limit_value() if quota else None,
            "daily_share": quota.share_value() if quota else None,
        },
    }


def _cell(value: str | Marker | None) -> str:
    if value is TO_CONFIRM:
        return "확인 필요"
    if value is NOT_REQUIRED:
        return "필요 없음"
    return (value or "-").replace("|", "\\|").replace("\n", " ")


def collections_markdown(catalog: CollectionCatalog) -> str:
    """문서에 넣을 표. 호출 한도의 숫자는 싣지 않는다."""
    rows = [
        "| 수집 | 종류 | 출처 | 원천 갱신 | 이용 조건 | 기본 주기 | 추천 주기 | 근거 | 이용 신청 "
        "| 자료 설명 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]


    def link(value: str | Marker | None, name: str) -> str:
        return f"[{name}]({value})" if isinstance(value, str) else _cell(value)

    for spec in sorted(catalog.specs, key=lambda s: (s.kind == INTERNAL, s.kind, s.schedule)):
        rows.append(
            f"| {_cell(spec.label)}<br>`{spec.schedule}` | {KINDS[spec.kind]} "
            f"| {_cell(spec.source)} | {_cell(spec.source_update)} | {_cell(spec.terms)} "
            f"| {_cell(cron_said(spec, catalog.schedules[spec.schedule]))} "
            f"| {_cell(cron_said(spec, spec.recommended.cron))} | {_cell(spec.recommended.reason)} "
            f"| {link(spec.apply_url, '신청')} | {link(spec.docs_url, '설명')} |"
        )
    unscheduled = (*catalog.sensors, *catalog.loops)
    for sensor in sorted(unscheduled, key=lambda s: (s.kind == INTERNAL, s.kind, s.name)):
        every = f"{span_text(sensor.interval)}마다" if sensor.interval else "대상마다 다름"
        rows.append(
            f"| {_cell(sensor.label)}<br>`{sensor.name}` | {KINDS[sensor.kind]} "
            f"| {_cell(sensor.source)} | {_cell(sensor.source_update)} | {_cell(sensor.terms)} "
            f"| {every} | {every} | - "
            f"| {link(sensor.apply_url, '신청')} | {link(sensor.docs_url, '설명')} |"
        )
    return "\n".join(rows) + "\n"


def load_catalog(target: str) -> CollectionCatalog:
    """``module:attr``. attr는 `CollectionCatalog`이거나 그것을 돌려주는 함수다."""
    module, sep, name = target.partition(":")
    if not sep or not name:
        raise SystemExit("대상은 module:이름 형식입니다.")
    value = getattr(importlib.import_module(module), name)
    value = value() if callable(value) else value
    if not isinstance(value, CollectionCatalog):
        raise SystemExit("대상이 CollectionCatalog가 아닙니다.")
    return value


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    markdown = "--markdown" in args
    targets = [a for a in args if a != "--markdown"]
    if len(targets) != 1 or targets[0].startswith("-"):
        print("사용법: python -m kortravelcommon.collection_spec module:이름 [--markdown]",
              file=sys.stderr)
        return 2
    catalog = load_catalog(targets[0])
    problems = check_collections(catalog)
    for problem in problems:
        print(f"{problem.schedule}: {problem.field}: {problem.message}", file=sys.stderr)
    if problems:
        return 1
    if markdown:
        print(collections_markdown(catalog), end="")
    else:
        count = len(catalog.specs) + len(catalog.sensors) + len(catalog.loops)
        print(f"수집 설명 {count}개, 확인 필요 {len(catalog.to_confirm)}칸")
    return 0


if __name__ == "__main__":  # pragma: no cover
    # `python -m`은 이 파일을 `__main__`으로 읽는다. 앱의 카탈로그는 정식 이름의 클래스이므로
    # 여기 있는 `main`을 부르면 언제나 "CollectionCatalog가 아닙니다"가 된다.
    from kortravelcommon import collection_spec

    raise SystemExit(collection_spec.main())
