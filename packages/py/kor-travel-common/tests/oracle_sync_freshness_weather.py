# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""weather 원본 노출 함수를 실행해 `tests/fixtures/sync_freshness_metrics_weather_oracle.txt`를 만든다.

원본을 복사하지 않는다 — weather checkout의 `src/kortravelweather/metrics.py`에서 두 함수와 상수를 AST로
뽑아 필요한 이름만 주입해 실행한다. 재생성(필요할 때만, 결과는 사람이 diff로 읽는다):

    python tests/oracle_sync_freshness_weather.py <weather metrics.py> > tests/fixtures/sync_freshness_metrics_weather_oracle.txt

기준: kor-travel-weather@fe1e0dcf787e16ebe5da237d35fcf4754089ebd3. 입력은 `sync_metrics_oracle_inputs.py`.
"""

from __future__ import annotations

import ast
import sys
from collections.abc import Iterable, Iterator
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import sync_metrics_oracle_inputs as inputs  # noqa: E402
from prometheus_client import CollectorRegistry, generate_latest  # noqa: E402
from prometheus_client.core import GaugeMetricFamily  # noqa: E402

from kortravelcommon.failure_cause import CAUSE_NONE, DEFAULT_LABELER  # noqa: E402
from kortravelcommon.sync_freshness import (  # noqa: E402
    ScheduledDataset,
    SyncFreshness,
    last_alive_age_seconds,
    skipping_reason,
)

WANTED_ASSIGNS = {
    "SYNC_FAILING_METRIC", "SYNC_STATE_PAIRS_METRIC", "_FAILING_STATUSES", "SYNC_LAST_SUCCESS_AGE_METRIC",
    "SYNC_STALL_THRESHOLD_METRIC", "SYNC_SKIPPED_METRIC",
}
WANTED_FUNCTIONS = {"sync_failing_exposition", "sync_freshness_exposition"}


class _Causes:
    @staticmethod
    def failing_cause(error: str | None, *, partial: bool = False) -> str:
        return DEFAULT_LABELER.failing_cause(error, partial=partial)


def load(metrics_path: Path) -> dict:
    tree = ast.parse(metrics_path.read_text(encoding="utf-8"))
    body = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id in WANTED_ASSIGNS for t in node.targets
        ):
            body.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name in WANTED_FUNCTIONS:
            body.append(node)
    names = {getattr(n, "name", None) for n in body}
    assert WANTED_FUNCTIONS <= names, names
    namespace = {
        "Iterable": Iterable, "Iterator": Iterator, "datetime": datetime, "ScheduledDataset": ScheduledDataset,
        "SyncFreshness": SyncFreshness, "last_alive_age_seconds": last_alive_age_seconds,
        "skipping_reason": skipping_reason, "CollectorRegistry": CollectorRegistry,
        "GaugeMetricFamily": GaugeMetricFamily, "generate_latest": generate_latest, "CAUSE_NONE": CAUSE_NONE,
        "WEATHER_CAUSES": _Causes, "SKIP_REASONS": inputs.SKIP_REASONS,
        "provider_label": str, "dataset_label": str,
    }
    module = ast.Module(body=body, type_ignores=[])
    exec(compile(ast.fix_missing_locations(module), str(metrics_path), "exec"), namespace)  # noqa: S102
    return namespace


def render(metrics_path: Path) -> str:
    ns = load(metrics_path)
    parts = {
        "freshness": ns["sync_freshness_exposition"](
            inputs.scheduled(), inputs.rows(), now=inputs.NOW, window_start=inputs.WINDOW_START,
            observed_since=inputs.OBSERVED_SINCE),
        "failing": ns["sync_failing_exposition"](inputs.states()),
    }
    return "".join(f"### {name}\n{text.decode()}" for name, text in parts.items())


if __name__ == "__main__":
    sys.stdout.write(render(Path(sys.argv[1])))
