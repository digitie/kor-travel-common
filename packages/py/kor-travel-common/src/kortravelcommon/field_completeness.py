# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-transport@2a85eb67 backend/app/services/field_completeness.py
# Modified: 2026-12-17 — DB·설정 의존을 걷어내고 순수 판정과 행 단위 측정만 남겼다.
"""수집 배치의 필드 채움률 품질 게이트(순수 판정, 표준 라이브러리만).

2026-12-02 data.go.kr가 휴게소 표준데이터 필드 이름을 바꾼 뒤 provider 라이브러리가
옛 이름을 읽어 ``None``을 돌려줬고, 약 6주 동안 215행 전부의 노선·방향·주유 여부가
null이었다. 수집은 매번 "성공"이었다. 행 수 검사(0건·급감)는 필드 단위 결측을 보지 못한다.

이번 배치가 저장한 행에서 "채워져 있어야 할" 필드마다 non-null 비율을 재고 직전 성공
실행의 기준선과 비교한다.

- ``all_null`` — 비어 있지 않은 배치에서 필드가 100% null. 이력 없이도(첫 실행)
  degraded이고 재기준선으로 풀리지 않는다. 운영자가 확인(``acknowledged``)할 때까지 남는다.
- ``collapsed`` — 기준선이 ``populated_ratio`` 이상이던 필드가 ``collapsed_ratio``
  이하로 떨어졌다.
- ``dropped`` — 기준선 대비 채움률이 ``max_drop``(절대 비율)보다 더 떨어졌다.

degraded 필드는 기준선을 바로 바꾸지 않는다 — 떨어진 값이 다음 실행의 새 기준이 되어
경보가 한 번 만에 조용히 풀리지 않게 한다. 같은 필드가 ``collapsed``/``dropped``로 연속
``rebaseline_runs``번이면 그 실행에서 기준선을 새 값으로 옮기고(``rebaselined``)
degraded에서 뺀다 — 원천이 정당하게 바뀐 경우 경보가 영원히 켜져 있지 않게 한다.

측정(SQL 집계 등)·보고서 저장·차단 여부·경보 전송은 소비자 몫이다. ``measure_rows``는
메모리 안 행 목록을 재는 기본 측정이다. 보고서에는 필드 이름·건수·비율만 있고 원천 값은 없다.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

#: 기준선이 이 이상이면 "채워지던 필드"로 본다(``collapsed`` 규칙의 전제).
POPULATED_RATIO = 0.5
#: 이 이하는 "거의 0"이다(``collapsed`` 규칙). 수백 행 배치에서 1~2행만 남은 경우도 붕괴로 본다.
COLLAPSED_RATIO = 0.01
RULES = ("all_null", "collapsed", "dropped")


def ratio(populated: int, total: int) -> float:
    """소수 넷째 자리로 반올림한 채움률. 분모 0은 0.0이다."""
    return round(populated / total, 4) if total else 0.0


@dataclass(frozen=True)
class FieldDegradation:
    field: str
    rule: str
    ratio: float
    baseline: float | None

    def as_json(self) -> dict[str, Any]:
        return {
            "field": self.field,
            "rule": self.rule,
            "ratio": self.ratio,
            "baseline": self.baseline,
        }

    def describe(self) -> str:
        baseline = "-" if self.baseline is None else f"{self.baseline:.0%}"
        return f"{self.field} {self.rule} {self.ratio:.0%} (baseline {baseline})"


@dataclass(frozen=True)
class Evaluation:
    """필드별 판정 결과와 다음 실행이 쓸 상태(기준선·연속 degraded 횟수)."""

    degraded: tuple[FieldDegradation, ...]
    baseline: dict[str, float]
    #: ``collapsed``/``dropped``가 연속된 횟수(필드 → 횟수). 재기준선·정상이면 빠진다.
    streaks: dict[str, int]
    #: 이번 실행에서 기준선을 새 값으로 옮긴 필드(필드 → (옛 기준선, 새 값)).
    rebaselined: dict[str, tuple[float, float]] = field(default_factory=dict)
    acknowledged: tuple[str, ...] = ()


def _probability(value: object, name: str) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or not 0 <= value <= 1
    ):
        raise ValueError(f"{name}는 0~1 사이 숫자여야 합니다.")
    return float(value)


def _counts(counts: Mapping[str, tuple[int, int]]) -> dict[str, tuple[int, int]]:
    result = {}
    for name, pair in counts.items():
        if not isinstance(name, str) or not name:
            raise ValueError("필드 이름은 비어 있지 않은 문자열이어야 합니다.")
        try:
            populated, total = pair
        except (TypeError, ValueError):
            raise ValueError(f"{name}: (채워진 행, 분모 행) 쌍이어야 합니다.") from None
        if (
            type(populated) is not int
            or type(total) is not int
            or populated < 0
            or total < 0
            or populated > total
        ):
            raise ValueError(f"{name}: 0 ≤ 채워진 행 ≤ 분모 행인 정수여야 합니다.")
        result[name] = (populated, total)
    return result


def _previous(value: object, kind: type) -> dict[str, Any]:
    """저장된 이전 상태(JSON)에서 형식이 맞는 항목만 받는다. 손상 항목은 이력 없음과 같다."""
    if not isinstance(value, Mapping):
        return {}
    result = {}
    for name, item in value.items():
        if not isinstance(name, str) or isinstance(item, bool):
            continue
        numeric = isinstance(item, (int, float)) and math.isfinite(item)
        if kind is float and numeric and 0 <= item <= 1:
            result[name] = float(item)
        elif kind is int and type(item) is int and item >= 0:
            result[name] = item
    return result


def evaluate(
    counts: Mapping[str, tuple[int, int]],
    previous_baseline: Mapping[str, float] | None,
    *,
    max_drop: float,
    previous_streaks: Mapping[str, int] | None = None,
    rebaseline_runs: int = 3,
    acknowledged: Iterable[str] = frozenset(),
    populated_ratio: float = POPULATED_RATIO,
    collapsed_ratio: float = COLLAPSED_RATIO,
) -> Evaluation:
    """필드별 판정과 다음 실행이 쓸 기준선·연속 횟수.

    분모가 0인 필드는 판정하지 않고 기준선·연속 횟수도 바꾸지 않는다(0건 배치는 소비자의 빈 집합
    검사가 실패시킨다). 확인된(``acknowledged``) 필드는 재기만 하고 판정하지 않는다. 이전 상태가
    손상됐으면(형식 오류 항목) 그 항목은 이력 없음으로 본다.
    """
    current = _counts(counts)
    max_drop = _probability(max_drop, "max_drop")
    populated_ratio = _probability(populated_ratio, "populated_ratio")
    collapsed_ratio = _probability(collapsed_ratio, "collapsed_ratio")
    if type(rebaseline_runs) is not int or rebaseline_runs < 1:
        raise ValueError("rebaseline_runs는 1 이상 정수여야 합니다.")
    if isinstance(acknowledged, str):
        raise ValueError("acknowledged는 필드 이름 목록이어야 합니다.")
    acknowledged = frozenset(acknowledged)
    baseline: dict[str, float] = _previous(previous_baseline, float)
    old_streaks: dict[str, int] = _previous(previous_streaks, int)
    streaks: dict[str, int] = {}
    degraded: list[FieldDegradation] = []
    rebaselined: dict[str, tuple[float, float]] = {}
    seen_acknowledged: list[str] = []
    for name, (populated, total) in current.items():
        if total == 0:
            if name in old_streaks:
                streaks[name] = old_streaks[name]
            continue
        value = ratio(populated, total)
        if name in acknowledged:
            seen_acknowledged.append(name)
            continue
        before = baseline.get(name)
        rule: str | None = None
        if populated == 0:
            rule = "all_null"
        elif before is not None and before >= populated_ratio and value <= collapsed_ratio:
            rule = "collapsed"
        elif before is not None and before - value > max_drop:
            rule = "dropped"
        if rule is None:
            baseline[name] = value
        elif rule != "all_null" and old_streaks.get(name, 0) + 1 >= rebaseline_runs:
            # 연속 N번째 같은 하락: 원천이 그 수준으로 바뀐 것으로 보고 기준선을 따라간다.
            rebaselined[name] = (before if before is not None else value, value)
            baseline[name] = value
        else:
            if rule != "all_null":
                streaks[name] = old_streaks.get(name, 0) + 1
            degraded.append(FieldDegradation(field=name, rule=rule, ratio=value, baseline=before))
    return Evaluation(
        degraded=tuple(degraded),
        baseline=baseline,
        streaks=streaks,
        rebaselined=rebaselined,
        acknowledged=tuple(seen_acknowledged),
    )


@dataclass(frozen=True)
class CompletenessReport:
    source: str
    #: 필드 이름 → (채워진 행, 분모 행).
    counts: dict[str, tuple[int, int]]
    evaluation: Evaluation
    baseline_run_id: int | str | None = None

    @property
    def degraded(self) -> tuple[FieldDegradation, ...]:
        return self.evaluation.degraded

    @property
    def status(self) -> str:
        return "degraded" if self.degraded else "ok"

    def summary(self) -> dict[str, Any]:
        """수집 결과·Dagster metadata에 싣는 작은 요약."""
        return {
            "field_completeness_status": self.status,
            "field_completeness_degraded": [f"{item.field}:{item.rule}" for item in self.degraded],
        }

    def as_json(self, *, checked_at: datetime) -> dict[str, Any]:
        """저장용 보고서. 다음 실행은 ``baseline``·``streaks``를 ``evaluate``에 넘긴다."""
        if checked_at.tzinfo is None or checked_at.utcoffset() is None:
            raise ValueError("checked_at에는 timezone이 필요합니다.")
        return {
            "status": self.status,
            "checked_at": checked_at.isoformat(),
            "fields": {
                name: {"populated": populated, "total": total, "ratio": ratio(populated, total)}
                for name, (populated, total) in self.counts.items()
            },
            "degraded": [item.as_json() for item in self.degraded],
            "baseline": self.evaluation.baseline,
            "streaks": self.evaluation.streaks,
            "rebaselined": {
                name: {"from": before, "to": after}
                for name, (before, after) in self.evaluation.rebaselined.items()
            },
            "acknowledged": list(self.evaluation.acknowledged),
            "baseline_run_id": self.baseline_run_id,
        }


def acknowledged_fields(csv: str, source: str) -> frozenset[str]:
    """``원천:필드`` 쉼표 목록(설정값)에서 이 원천의 확인된 필드."""
    result = set()
    for item in (csv or "").split(","):
        prefix, _, name = item.strip().partition(":")
        if prefix == source and name:
            result.add(name)
    return frozenset(result)


def measure_rows(
    rows: Iterable[Mapping[str, Any]],
    fields: Sequence[str],
    *,
    conditional: Mapping[str, str] | None = None,
    label: str | None = None,
) -> dict[str, tuple[int, int]]:
    """메모리 안 행 목록의 필드별 ``(non-null 행, 분모 행)``.

    ``conditional``은 ``필드 → 불리언 필드``: 그 값이 ``True``인 행만 분모로 잰다(예: LPG 가격은
    LPG 판매 행만). ``label``이 있으면 key가 ``"{label}.{field}"``다(한 원천이 표 둘을 쓸 때).
    """
    if isinstance(fields, str):
        raise ValueError("fields는 필드 이름 목록이어야 합니다.")
    conditional = dict(conditional or {})
    names = list(fields) + [name for name in conditional if name not in fields]
    totals = dict.fromkeys(names, 0)
    filled = dict.fromkeys(names, 0)
    for row in rows:
        for name in names:
            flag = conditional.get(name)
            if flag is not None and row.get(flag) is not True:
                continue
            totals[name] += 1
            if row.get(name) is not None:
                filled[name] += 1
    prefix = f"{label}." if label else ""
    return {f"{prefix}{name}": (filled[name], totals[name]) for name in names}
