# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""발화 보류는 작업 단위이며 조회 장애를 빈 큐로 해석하지 않는다."""

from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from kortravelcommon.dagster import ACTIVE_STATUSES, PROJECT_TAG
from kortravelcommon.dagster_active import active_or_unknown


def check(context, warning, *, location=lambda: "here", timeout=1):
    return active_or_unknown(
        context,
        job_name="same",
        project="sample",
        location_name=location,
        timeout_seconds=timeout,
        on_unknown=warning,
    )


def test_filter_and_ownership_across_pages():
    other = SimpleNamespace(
        run_id="last",
        remote_job_origin=SimpleNamespace(
            repository_origin=SimpleNamespace(
                code_location_origin=SimpleNamespace(location_name="other")
            )
        ),
        tags={PROJECT_TAG: "sample"},
    )
    owned = SimpleNamespace(remote_job_origin=None, tags={PROJECT_TAG: "sample"})
    store = Mock()
    store.get_runs.side_effect = [[other] * 100, [owned], [other]]
    context, warning = SimpleNamespace(instance=store), Mock()
    assert check(context, warning)
    assert not check(context, warning)
    queries = [call.kwargs for call in store.get_runs.call_args_list]
    assert [q["cursor"] for q in queries] == [None, "last", None]
    assert all(q["filters"].job_name == "same" for q in queries)
    assert all(q["filters"].statuses == ACTIVE_STATUSES for q in queries)
    warning.assert_not_called()


def test_timeout_covers_location_and_next_check_can_run():
    release = Event()
    store, warning = Mock(), Mock()
    store.get_runs.return_value = []
    context = SimpleNamespace(instance=store)

    def blocked_location():
        release.wait(2)
        return "here"

    try:
        assert check(context, warning, location=blocked_location, timeout=0.05)
        warning.assert_called_once_with("DeadlineExceeded")
        store.get_runs.assert_not_called()
        assert not check(context, warning)
    finally:
        release.set()


def test_failure_reports_type_only_and_does_not_swallow_interruption():
    store, warning = Mock(), Mock()
    store.get_runs.side_effect = [RuntimeError("private connection details"), KeyboardInterrupt()]
    context = SimpleNamespace(instance=store)
    assert check(context, warning)
    with pytest.raises(KeyboardInterrupt):
        check(context, warning)
    warning.assert_called_once_with("RuntimeError")
