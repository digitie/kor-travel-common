# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
from datetime import timedelta
from pathlib import Path

import pytest

pytest.importorskip("prometheus_client")

from prometheus_client import CollectorRegistry, generate_latest  # noqa: E402
from sync_metrics_oracle_inputs import (  # noqa: E402
    NOW,
    OBSERVED_SINCE,
    SKIP_REASONS,
    WINDOW_START,
    rows,
    scheduled,
    states,
)

from kortravelcommon.sync_freshness_metrics import (  # noqa: E402
    metrics_errors_counter,
    sync_failing_exposition,
    sync_freshness_exposition,
)
from kortravelcommon.testing.prometheus import parse_exposition  # noqa: E402

ORACLE = Path(__file__).parent / "fixtures" / "sync_freshness_metrics_weather_oracle.txt"


def _oracle() -> dict[str, str]:
    """`### 이름` 줄로 나뉜 weather 원본 코드의 실제 출력(생성: tests/oracle_sync_freshness_weather.py)."""
    parts: dict[str, str] = {}
    name = ""
    for line in ORACLE.read_text(encoding="utf-8").splitlines(keepends=True):
        if line.startswith("### "):
            name = line[4:].strip()
            parts[name] = ""
        else:
            parts[name] += line
    return parts


def _freshness(**extra) -> bytes:
    return sync_freshness_exposition(
        "ktw", scheduled(), rows(), now=NOW, window_start=WINDOW_START,
        observed_since=OBSERVED_SINCE, skip_reasons=SKIP_REASONS, **extra)


def test_freshness_is_byte_identical_to_the_weather_original():
    assert _freshness().decode() == _oracle()["freshness"]


def test_failing_is_byte_identical_to_the_weather_original():
    assert sync_failing_exposition("ktw", states()).decode() == _oracle()["failing"]


def test_prefix_renames_every_metric_and_nothing_else():
    expected = _oracle()["freshness"].replace("ktw_", "app_")
    actual = sync_freshness_exposition(
        "app", scheduled(), rows(), now=NOW, window_start=WINDOW_START,
        observed_since=OBSERVED_SINCE, skip_reasons=SKIP_REASONS).decode()
    assert actual == expected
    failing = sync_failing_exposition("app", states()).decode()
    assert failing == _oracle()["failing"].replace("ktw_", "app_")


@pytest.mark.parametrize("prefix", ["", "Ktw", "1x", "k-w", "k w"])
def test_prefix_must_be_a_metric_name_prefix(prefix):
    with pytest.raises(ValueError):
        sync_freshness_exposition(prefix, [], [], now=NOW, window_start=WINDOW_START,
                                  observed_since=OBSERVED_SINCE)
    with pytest.raises(ValueError):
        sync_failing_exposition(prefix, [])


def test_timestamp_gauge_is_opt_in_and_matches_the_age():
    assert b"last_alive_timestamp" not in _freshness()
    parsed = parse_exposition(_freshness(include_timestamp=True).decode())
    ages = {(s["provider"], s["dataset"]): v for s, v in parsed.samples["ktw_sync_last_success_age_seconds"]}
    stamps = {(s["provider"], s["dataset"]): v for s, v in parsed.samples["ktw_sync_last_alive_timestamp_seconds"]}
    assert stamps.keys() == ages.keys()
    for key, age in ages.items():
        assert stamps[key] == pytest.approx(NOW.timestamp() - age)
    # time() - ts가 갱신이 멈춘 뒤에도 오른다(보존 gauge와 달리).
    later = NOW + timedelta(hours=1)
    assert later.timestamp() - stamps[("khoa_beach_index", "beach_index")] == pytest.approx(7200 + 3600)


def test_unlisted_provider_and_dataset_labels_pass_through_the_label_functions():
    text = sync_freshness_exposition(
        "ktw", scheduled(), rows(), now=NOW, window_start=WINDOW_START, observed_since=OBSERVED_SINCE,
        skip_reasons=SKIP_REASONS, provider_label=lambda v: "p", dataset_label=lambda v: "d").decode()
    parsed = parse_exposition(text)
    assert {tuple(sorted(s.items())) for s, _ in parsed.samples["ktw_sync_stall_threshold_seconds"]} == {
        (("dataset", "d"), ("provider", "p"))}


def test_failing_state_pairs_counts_every_read_row_and_none_means_zero_pairs():
    parsed = parse_exposition(sync_failing_exposition("ktw", states()).decode())
    assert parsed.samples["ktw_sync_state_pairs"] == [({}, 7.0)]
    empty = parse_exposition(sync_failing_exposition("ktw", []).decode())
    assert empty.samples["ktw_sync_state_pairs"] == [({}, 0.0)]
    assert "ktw_sync_failing" not in empty.samples


def test_each_scrape_is_independent_of_the_shared_registry():
    # 공유 registry에 아무것도 등록하지 않는다 — 두 번 불러도 같은 출력.
    assert _freshness() == _freshness()


def test_metrics_errors_counter_matches_the_weather_metric():
    registry = CollectorRegistry()
    counter = metrics_errors_counter("ktw", registry)
    counter.labels("sync_state").inc()
    text = generate_latest(registry).decode()
    assert "# TYPE ktw_metrics_errors_total counter" in text
    assert 'ktw_metrics_errors_total{operation="sync_state"} 1.0' in text
